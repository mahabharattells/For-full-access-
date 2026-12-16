/**
 * Google Apps Script — Free Zero-Card YouTube Shorts Uploader
 * ============================================================
 * Runs on script.google.com with ZERO Google Cloud billing or credit card.
 *
 * Setup (2 minutes):
 * 1. Open https://script.google.com -> New project.
 * 2. Left sidebar: Services (+) -> select "YouTube Data API v3" -> Add.
 * 3. Paste this entire script and replace SHARED_SECRET with any random word/code
 *    (or leave blank if you don't set YT_WEBHOOK_SECRET in GitHub).
 * 4. Click Deploy -> New deployment -> Type: Web app
 *      - Execute as: Me
 *      - Who has access: Anyone
 * 5. Authorize with your YouTube channel Gmail -> copy the Web app URL.
 * 6. In GitHub repo Settings -> Secrets -> Actions, add:
 *      - YT_WEBHOOK_URL = <your Web app URL>
 *      - (optional) YT_WEBHOOK_SECRET = <same SHARED_SECRET>
 */

const SHARED_SECRET = ""; // Optional: match YT_WEBHOOK_SECRET in GitHub Secrets

function doPost(e) {
  try {
    const payload = JSON.parse(e.postData.contents);
    if (SHARED_SECRET && payload.secret !== SHARED_SECRET) {
      return ContentService.createTextOutput(
        JSON.stringify({ ok: false, error: "Unauthorized" })
      ).setMimeType(ContentService.MimeType.JSON);
    }

    const mp4Resp = UrlFetchApp.fetch(payload.mp4_url, { followRedirects: true });
    const blob = mp4Resp.getBlob().setName("short.mp4").setContentType("video/mp4");

    const statusObj = {
      privacyStatus:
        payload.privacy_status === "public" && payload.publish_at_utc
          ? "private"
          : payload.privacy_status || "public",
      selfDeclaredMadeForKids: false,
    };
    if (payload.privacy_status === "public" && payload.publish_at_utc) {
      statusObj.publishAt = payload.publish_at_utc;
    }

    const resource = {
      snippet: {
        title: (payload.title || "Always Animate #shorts").slice(0, 98),
        description: (payload.description || "#shorts #3danimation").slice(0, 4900),
        tags: payload.tags || ["shorts", "3d animation", "always animate"],
        categoryId: "27",
        defaultLanguage: "en",
      },
      status: statusObj,
    };

    const uploaded = YouTube.Videos.insert(resource, "snippet,status", blob);
    return ContentService.createTextOutput(
      JSON.stringify({ ok: true, youtube_id: uploaded.id })
    ).setMimeType(ContentService.MimeType.JSON);
  } catch (err) {
    return ContentService.createTextOutput(
      JSON.stringify({ ok: false, error: String(err) })
    ).setMimeType(ContentService.MimeType.JSON);
  }
}
