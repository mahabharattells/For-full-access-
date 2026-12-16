"""
pipeline/youtube_upload.py — YouTube Data API v3 Auto-Uploader & Performance Feedback
====================================================================================
- Exchanges YT_CLIENT_ID + YT_CLIENT_SECRET + YT_REFRESH_TOKEN for a fresh access token.
- Uploads the finished 1080x1920 Short via resumable upload with SEO title, #shorts
  description, tags, and configurable privacy status (public | unlisted | private).
- Updates state/published_history.json so no topic ever repeats.
- Optionally queries YouTube video statistics for prior uploads to update
  state/performance.json (closing the self-improvement feedback loop).
"""

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta


def get_access_token(client_id, client_secret, refresh_token):
    data = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }).encode("utf-8")
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))["access_token"]


def compute_publish_at_utc(publish_at_ist):
    """Return ISO-8601 UTC timestamp for today's target IST time (e.g. '18:30') if still in the future."""
    if not publish_at_ist or ":" not in publish_at_ist:
        return None
    ist = timezone(timedelta(hours=5, minutes=30))
    now_ist = datetime.now(ist)
    hh, mm = [int(x) for x in publish_at_ist.split(":", 1)]
    target_ist = now_ist.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if target_ist > now_ist + timedelta(minutes=2):
        return target_ist.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return None


def upload_short(mp4_path, metadata, access_token, privacy="public", publish_at_utc=None):
    status_obj = {
        "privacyStatus": "private" if (privacy == "public" and publish_at_utc) else privacy,
        "selfDeclaredMadeForKids": False,
    }
    if privacy == "public" and publish_at_utc:
        status_obj["publishAt"] = publish_at_utc
        print(f"[YouTube] Scheduled to drop publicly at {publish_at_utc} (6:30 PM IST)")

    body = {
        "snippet": {
            "title": metadata["title"][:98],
            "description": metadata["description"][:4900],
            "tags": metadata.get("tags", ["shorts", "3d animation", "always animate"])[:25],
            "categoryId": "27",  # Education / Science Explainer
            "defaultLanguage": "en",
        },
        "status": status_obj,
    }
    init_req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(os.path.getsize(mp4_path)),
            "X-Upload-Content-Type": "video/mp4",
        },
        method="POST",
    )
    with urllib.request.urlopen(init_req, timeout=60) as resp:
        upload_url = resp.headers["Location"]

    with open(mp4_path, "rb") as f:
        video_bytes = f.read()

    put_req = urllib.request.Request(
        upload_url,
        data=video_bytes,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "video/mp4",
            "Content-Length": str(len(video_bytes)),
        },
        method="PUT",
    )
    with urllib.request.urlopen(put_req, timeout=300) as resp:
        result = json.loads(resp.read().decode("utf-8"))
    return result.get("id", "")


def refresh_performance_stats(history, access_token):
    """Best-effort fetch of views/likes for prior uploaded videos (if youtube.readonly scope is granted)."""
    ids = [h["youtube_id"] for h in history if h.get("youtube_id")][-20:]
    if not ids:
        return
    try:
        url = (
            "https://www.googleapis.com/youtube/v3/videos?part=statistics,snippet&id="
            + urllib.parse.quote(",".join(ids))
        )
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {access_token}"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        videos = []
        for item in data.get("items", []):
            stats = item.get("statistics", {})
            videos.append({
                "youtube_id": item["id"],
                "title": item.get("snippet", {}).get("title", ""),
                "views": int(stats.get("viewCount", 0)),
                "likes": int(stats.get("likeCount", 0)),
                "comments": int(stats.get("commentCount", 0)),
            })
        with open("state/performance.json", "w", encoding="utf-8") as f:
            json.dump({"updated_at_utc": datetime.now(timezone.utc).isoformat(), "videos": videos}, f, indent=2)
        print(f"[Performance] Refreshed stats for {len(videos)} past videos.")
    except Exception as e:
        print(f"[Performance] Skipped stats refresh (optional scope): {e}")


def main():
    work_dir = sys.argv[1] if len(sys.argv) > 1 else "build"
    mp4_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(work_dir, "final_short.mp4")

    with open(os.path.join(work_dir, "episode_plan.json"), "r", encoding="utf-8") as f:
        plan = json.load(f)

    history = []
    if os.path.exists("state/published_history.json"):
        with open("state/published_history.json", "r", encoding="utf-8") as f:
            history = json.load(f)

    client_id = os.environ.get("YT_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YT_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("YT_REFRESH_TOKEN", "").strip()
    webhook_url = os.environ.get("YT_WEBHOOK_URL", "").strip()
    webhook_secret = os.environ.get("YT_WEBHOOK_SECRET", "").strip()
    release_mp4_url = os.environ.get("RELEASE_MP4_URL", "").strip()
    privacy = os.environ.get("YT_PRIVACY_STATUS", "public").strip() or "public"
    publish_at_ist = os.environ.get("PUBLISH_AT_IST", "18:30").strip()
    publish_at_utc = compute_publish_at_utc(publish_at_ist)

    video_id = ""
    if webhook_url and release_mp4_url:
        print(f"[YouTube Webhook] Triggering zero-card upload for '{plan['youtube_metadata']['title']}'...")
        hook_payload = {
            "secret": webhook_secret,
            "mp4_url": release_mp4_url,
            "title": plan["youtube_metadata"]["title"],
            "description": plan["youtube_metadata"]["description"],
            "tags": plan["youtube_metadata"].get("tags", []),
            "privacy_status": privacy,
            "publish_at_utc": publish_at_utc,
            "pinned_comment": plan["youtube_metadata"].get("pinned_comment", ""),
        }
        req = urllib.request.Request(
            webhook_url,
            data=json.dumps(hook_payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=240) as resp:
            res_text = resp.read().decode("utf-8")
        try:
            res_json = json.loads(res_text)
            video_id = res_json.get("youtube_id", "")
            if not res_json.get("ok", True):
                raise RuntimeError(f"Webhook returned error: {res_json}")
        except json.JSONDecodeError:
            print("[YouTube Webhook] Response:", res_text[:300])
        if video_id:
            print(f"[YouTube Webhook] Uploaded successfully: https://youtube.com/shorts/{video_id}")
    elif client_id and client_secret and refresh_token:
        print(f"[YouTube] Uploading '{plan['youtube_metadata']['title']}' ({privacy})...")
        token = get_access_token(client_id, client_secret, refresh_token)
        video_id = upload_short(mp4_path, plan["youtube_metadata"], token, privacy=privacy, publish_at_utc=publish_at_utc)
        print(f"[YouTube] Uploaded successfully: https://youtube.com/shorts/{video_id}")
        refresh_performance_stats(history, token)
    else:
        print("[YouTube] Neither YT_WEBHOOK_URL nor OAuth secrets set — skipping YouTube upload (MP4 still saved to GitHub Releases).")

    history.append({
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "pillar": plan["pillar"],
        "topic": plan["topic"],
        "title": plan["youtube_metadata"]["title"],
        "youtube_id": video_id,
    })
    with open("state/published_history.json", "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)
    print(f"[History] Logged '{plan['topic']}' ({plan['pillar']}).")


if __name__ == "__main__":
    main()
