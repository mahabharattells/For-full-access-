"""
pipeline/director.py — Stage 1: Daily AI Story & Shot Director + Voiceover + Captions
=====================================================================================
- Rotates daily across 3 Always Animate pillars:
    1. real_life_incident
    2. what_if_imagination
    3. accidental_invention
- Reads state/published_history.json (never repeats a topic), state/learnings.json,
  and state/performance.json (biases hooks toward top-performing videos).
- Calls Gemini API (REST, zero fragile SDK pin) to generate a 45-55s zero-human narration
  script, 6-8 timed visual beats, SEO title, #shorts description, tags, and pinned comment.
- Synthesizes narration with edge-tts (en-US-AndrewMultilingualNeural) and generates
  bold 3-word uppercase ASS captions + @always_animate watermark.
"""

import asyncio
import json
import os
import re
import subprocess
import sys
import urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from datetime import datetime, timezone

PILLARS = [
    "real_life_incident",
    "what_if_imagination",
    "accidental_invention",
]

PILLAR_GUIDES = {
    "real_life_incident": (
        "A jaw-dropping true real-life engineering, aviation, maritime, or historical incident "
        "told through 3D machines, cutaways, gauges, bolts, maps, and miniature dioramas (ZERO humans)."
    ),
    "what_if_imagination": (
        "A mind-bending 'What If' physics, planetary, or cosmic thought experiment "
        "told through layered 3D planets, cutaway physics rigs, orbital telemetry rings, and dramatic energy effects (ZERO humans)."
    ),
    "accidental_invention": (
        "How an everyday world-changing invention was accidentally discovered, "
        "told through warm macro workshop/lab cutaways, glowing x-ray mechanisms, and animated energy waves (ZERO humans)."
    ),
}


def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


from gemini_client import generate_content


def call_gemini_text(prompt, api_key, model=None, temperature=0.8):
    text = generate_content([{"text": prompt}], api_key=api_key, json_mode=True, temperature=temperature, timeout=90)
    return json.loads(text)


def pick_next_pillar(history, override=""):
    if override and override in PILLARS:
        return override
    if not history:
        return PILLARS[0]
    last_pillar = history[-1].get("pillar", PILLARS[-1])
    if last_pillar in PILLARS:
        return PILLARS[(PILLARS.index(last_pillar) + 1) % len(PILLARS)]
    return PILLARS[len(history) % len(PILLARS)]


def build_director_prompt(pillar, history, learnings, performance, topic_override=""):
    used_topics = [item.get("topic", "") for item in history[-60:]]
    recent_lessons = learnings.get("rules", [])[-12:]
    top_videos = sorted(
        performance.get("videos", []),
        key=lambda v: v.get("views", 0),
        reverse=True,
    )[:5]

    topic_clause = (
        f"MANDATORY TOPIC OVERRIDE: Use this exact topic: '{topic_override}'."
        if topic_override
        else "Choose a fresh, high-retention topic NEVER used before."
    )

    return f"""You are the Head Director for the faceless 3D YouTube Shorts channel "Always Animate" (@always_animate).

PILLAR FOR TODAY: {pillar}
PILLAR BRIEF: {PILLAR_GUIDES[pillar]}
{topic_clause}

STRICT RULES:
1. ZERO HUMANS ANYWHERE: Never include people, faces, hands, pilots, scientists, or silhouettes. Every visual beat must be pure ultra-high-detail 3D machinery, cutaway housings, precision gauges, laboratory glassware, miniature dioramas, or planetary spectacles.
2. LENGTH: 110 to 135 words of punchy spoken narration (~45 to 52 seconds at natural Shorts pace).
3. HOOK: The first sentence (0-3s) must be an instant visual & curiosity hook (no "Hey guys", no "In this video").
4. VISUAL BEATS: Break the script into 6 to 7 visual beats (~6-8 seconds each) with specific ultra-high-detail 3D hero props, cutaway/x-ray reveals, camera moves (dolly push-in, orbit reveal, whip-pan, rack focus), and environment choice (`diorama`, `space`, or `workshop`).
5. ALREADY PUBLISHED TOPICS (DO NOT REPEAT): {json.dumps(used_topics)}
6. PAST VISUAL LEARNINGS TO RESPECT: {json.dumps(recent_lessons)}
7. TOP PERFORMING PAST VIDEOS (BIAS HOOK STYLE TOWARD THESE): {json.dumps(top_videos)}

Return STRICT JSON matching this schema:
{{
  "pillar": "{pillar}",
  "topic": "Short canonical topic title",
  "environment": "diorama | space | workshop",
  "narration": "Full 110-135 word spoken script with clean punctuation.",
  "hero_props": [
    {{
      "name": "SnakeCasePropName",
      "description": "Ultra-high-detail multi-pass bmesh spec: machined bevels, rivets, vents, seams, Fresnel glass/x-ray cutaway, moving parts."
    }}
  ],
  "beats": [
    {{
      "index": 1,
      "narration_excerpt": "First 1-2 sentences...",
      "visual_action": "Exact 3D mechanical/physics animation happening on screen",
      "camera_move": "dolly_push_in | orbit_reveal | whip_pan | rack_focus",
      "lighting_mood": "Warm tungsten macro | High-contrast cyan rim | Dramatic space terminator"
    }}
  ],
  "youtube_metadata": {{
    "title": "High-CTR Shorts title under 75 chars #shorts",
    "description": "2-3 punchy SEO lines + hashtags including #shorts #3danimation #alwaysanimate",
    "tags": ["shorts", "3d animation", "always animate", "...8-12 relevant tags"],
    "pinned_comment": "Engaging question to spark comments"
  }}
}}
"""


async def synthesize_voice_and_timings(text, mp3_path, timings_path, voice="en-US-AndrewMultilingualNeural"):
    word_timings = []
    synthesized = False

    # Tier 1: edge-tts across multiple neural voices (gives exact WordBoundary timings)
    candidate_voices = [voice, "en-US-GuyNeural", "en-US-ChristopherNeural"]
    seen_v = []
    for v in candidate_voices:
        if v not in seen_v:
            seen_v.append(v)

    try:
        import edge_tts
        for v in seen_v:
            try:
                communicate = edge_tts.Communicate(text, voice=v, rate="+6%")
                tmp_timings = []
                with open(mp3_path, "wb") as audio_file:
                    async for chunk in communicate.stream():
                        if chunk["type"] == "audio":
                            audio_file.write(chunk["data"])
                        elif chunk["type"] == "WordBoundary":
                            start_s = chunk["offset"] / 10_000_000.0
                            dur_s = chunk["duration"] / 10_000_000.0
                            tmp_timings.append({
                                "word": chunk["text"],
                                "start": round(start_s, 3),
                                "end": round(start_s + dur_s, 3),
                            })
                if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 1024:
                    word_timings = tmp_timings
                    synthesized = True
                    print(f"[Director] Voice synthesized via edge-tts ({v})")
                    break
            except Exception as exc:
                print(f"[Director] edge-tts ({v}) failed: {exc}")
                await asyncio.sleep(1.5)
    except Exception as exc:
        print(f"[Director] edge-tts unavailable: {exc}")

    # Tier 2: gTTS fallback (reliable on GitHub Actions IPs when Edge TTS blocks/rate-limits)
    if not synthesized:
        try:
            try:
                from gtts import gTTS
            except ImportError:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "gTTS"])
                from gtts import gTTS
            raw_mp3 = mp3_path + ".raw.mp3"
            gTTS(text=text, lang="en", tld="com", slow=False).save(raw_mp3)
            # Slightly speed up gTTS (+10%) for crisp Shorts narration pacing
            subprocess.check_call(
                [
                    "ffmpeg", "-y", "-i", raw_mp3,
                    "-filter:a", "atempo=1.10",
                    "-b:a", "192k", mp3_path,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if os.path.exists(raw_mp3):
                os.remove(raw_mp3)
            if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 1024:
                synthesized = True
                print("[Director] Voice synthesized via gTTS fallback (+10% Shorts pace)")
        except Exception as exc:
            print(f"[Director] gTTS fallback failed: {exc}")

    # Tier 3: offline espeak-ng fallback
    if not synthesized:
        wav_path = mp3_path + ".wav"
        subprocess.check_call(["espeak-ng", "-s", "165", "-w", wav_path, text])
        subprocess.check_call(
            ["ffmpeg", "-y", "-i", wav_path, "-b:a", "192k", mp3_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if os.path.exists(wav_path):
            os.remove(wav_path)
        synthesized = True
        print("[Director] Voice synthesized via offline espeak-ng fallback")

    # Probe exact audio duration via ffprobe
    duration = 48.0
    try:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                mp3_path,
            ],
            text=True,
        ).strip()
        duration = float(out)
    except Exception:
        if word_timings:
            duration = word_timings[-1]["end"] + 0.5

    # Weighted proportional word timing distribution if WordBoundary wasn't emitted
    if not word_timings:
        words = re.findall(r"\S+", text)
        weights = []
        for w in words:
            base = max(2, len(re.sub(r"[^A-Za-z0-9]", "", w)))
            pause = 3.0 if w.endswith((".", "!", "?")) else (1.5 if w.endswith((",", ";", ":")) else 0.0)
            weights.append(base + pause)
        total_w = sum(weights) or 1.0
        cursor = 0.0
        for w, wt in zip(words, weights):
            seg = duration * (wt / total_w)
            word_timings.append({
                "word": w,
                "start": round(cursor, 3),
                "end": round(cursor + seg, 3),
            })
            cursor += seg

    with open(timings_path, "w", encoding="utf-8") as f:
        json.dump({"duration": round(duration, 3), "words": word_timings}, f, indent=2)
    return duration, word_timings


def _fmt_ass_time(sec):
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def write_ass_captions(word_timings, duration, ass_path, watermark="@always_animate"):
    """Generate bold 3-word uppercase YouTube Shorts captions + persistent watermark."""
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,DejaVu Sans,78,&H00FFFFFF,&H0000D7FF,&H00000000,&H90000000,-1,0,0,0,100,100,2,0,1,6,3,2,60,60,340,1
Style: Watermark,DejaVu Sans,34,&H88FFFFFF,&H00FFFFFF,&H88000000,&H00000000,-1,0,0,0,100,100,1,0,1,2,1,9,40,48,72,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    # Persistent top-right watermark
    lines.append(f"Dialogue: 1,0:00:00.00,{_fmt_ass_time(duration)},Watermark,,0,0,0,,{watermark}\n")

    # Group into punchy 3-word uppercase chunks
    chunk_size = 3
    for i in range(0, len(word_timings), chunk_size):
        group = word_timings[i : i + chunk_size]
        if not group:
            continue
        t_start = group[0]["start"]
        t_end = group[-1]["end"]
        if i + chunk_size < len(word_timings):
            next_start = word_timings[i + chunk_size]["start"]
            t_end = min(max(t_end + 0.08, t_start + 0.25), next_start)
        else:
            t_end = min(duration, t_end + 0.25)

        words_upper = [re.sub(r"[{}\\]", "", w["word"]).upper() for w in group]
        # Highlight the punchiest/last word in warm gold (&H0038D9FF&)
        if len(words_upper) >= 2:
            styled = " ".join(words_upper[:-1]) + r" {\c&H0038D9FF&}" + words_upper[-1] + r"{\c&H00FFFFFF&}"
        else:
            styled = r"{\c&H0038D9FF&}" + words_upper[0] + r"{\c&H00FFFFFF&}"
        lines.append(f"Dialogue: 2,{_fmt_ass_time(t_start)},{_fmt_ass_time(t_end)},Caption,,0,0,0,,{styled}\n")

    with open(ass_path, "w", encoding="utf-8") as f:
        f.writelines(lines)


def main():
    work_dir = sys.argv[1] if len(sys.argv) > 1 else "build"
    os.makedirs(work_dir, exist_ok=True)

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("ERROR: GEMINI_API_KEY environment variable is required.")

    pillar_override = os.environ.get("PILLAR_OVERRIDE", "").strip()
    topic_override = os.environ.get("TOPIC_OVERRIDE", "").strip()
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()

    history = load_json("state/published_history.json", [])
    learnings = load_json("state/learnings.json", {"rules": [], "episodes": []})
    performance = load_json("state/performance.json", {"videos": []})

    pillar = pick_next_pillar(history, override=pillar_override)
    print(f"[Director] Selected pillar: {pillar}")

    prompt = build_director_prompt(pillar, history, learnings, performance, topic_override=topic_override)
    plan = call_gemini_text(prompt, api_key=api_key, model=model)
    plan["pillar"] = pillar
    plan["generated_at_utc"] = datetime.now(timezone.utc).isoformat()

    mp3_path = os.path.join(work_dir, "voiceover.mp3")
    timings_path = os.path.join(work_dir, "word_timings.json")
    ass_path = os.path.join(work_dir, "captions.ass")

    duration, word_timings = asyncio.run(
        synthesize_voice_and_timings(plan["narration"], mp3_path, timings_path)
    )
    write_ass_captions(word_timings, duration, ass_path)

    fps = int(os.environ.get("VIDEO_FPS", "24"))
    total_frames = max(240, int(round((duration + 0.6) * fps)))
    plan["audio_duration"] = round(duration, 3)
    plan["fps"] = fps
    plan["total_frames"] = total_frames

    plan_path = os.path.join(work_dir, "episode_plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)

    print(f"[Director] Topic: {plan['topic']} | Duration: {duration:.2f}s | Frames: {total_frames}")


if __name__ == "__main__":
    main()
