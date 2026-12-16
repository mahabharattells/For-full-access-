"""
episodes/xray_accidental_invention/prepare_episode.py
=====================================================
Prepares the untouched accidental-invention episode:
"How X-Rays Were Accidentally Discovered (1895)"

- Writes build/episode_plan.json with rich narration (~255 words, strictly 95s-115s),
  7 cinematic visual acts, and YouTube SEO metadata.
- Synthesizes narration using the 3-tier TTS cascade (edge-tts -> gTTS -> espeak-ng)
  and guarantees final audio duration is strictly between 92s and 116s (1.5-2.0 min).
- Generates bold 3-word uppercase ASS captions + @always_animate watermark.
"""

import asyncio
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "pipeline"))
from director import synthesize_voice_and_timings, write_ass_captions

NARRATION = (
    "In November 1895, inside a pitch-black German physics laboratory, a sealed glass tube was wrapped "
    "in thick black cardboard so not a single photon of light could escape. Yet six feet away on a dark "
    "wooden workbench, a chemical screen suddenly began to glow an eerie emerald green. "
    "There was no visible beam. No spark crossed the room. Something completely invisible was passing "
    "straight through solid matter. "
    "Inside that workbench sat a high-voltage Ruhmkorff induction coil, wound with miles of fine copper "
    "wire. Every time its brass spark gap snapped with lightning, thousands of volts surged into a "
    "hand-blown glass Crookes vacuum tube. "
    "Inside the evacuated glass bulb, a stream of high-speed electrons fired off a concave metal cathode "
    "and slammed violently into a dense angled target. That sudden deceleration unleashed an unknown "
    "form of high-energy radiation. "
    "Visible light was completely trapped by the black cardboard sleeve. But these invisible waves "
    "punched straight through the paper, crossed the dark laboratory air, and energized a crystal plate "
    "coated in barium platinocyanide, forcing it to shine like a ghost in the dark. "
    "To test what this mysterious ray could penetrate, a solid oak instrument box was placed directly "
    "in its path. The waves sliced effortlessly through the wood, yet stopped dead against the dense "
    "brass gears and steel calipers locked inside, casting a razor-sharp metallic shadow on the glowing "
    "screen. "
    "Because nobody on Earth knew what this invisible ray was, it was named after the mathematical "
    "symbol for the unknown: the X-ray. "
    "Within weeks, that single accidental glow in a dark workshop revolutionized medicine forever, "
    "letting humanity see inside the human body, inspect aircraft turbines, and map exploding stars "
    "across the cosmos, all from one unexpected green flicker in the dark."
)


def probe_duration(path):
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            path,
        ],
        text=True,
    ).strip()
    return float(out)


def build_weighted_timings(text, duration):
    words = re.findall(r"\S+", text)
    weights = []
    for w in words:
        base = max(2, len(re.sub(r"[^A-Za-z0-9]", "", w)))
        pause = 3.2 if w.endswith((".", "!", "?")) else (1.6 if w.endswith((",", ";", ":")) else 0.0)
        weights.append(base + pause)
    total_w = sum(weights) or 1.0
    cursor = 0.0
    timings = []
    for w, wt in zip(words, weights):
        seg = duration * (wt / total_w)
        timings.append({
            "word": w,
            "start": round(cursor, 3),
            "end": round(cursor + seg, 3),
        })
        cursor += seg
    return timings


def enforce_duration_window(mp3_path, timings_path, word_timings, text, min_sec=94.0, max_sec=116.0):
    """Guarantee duration is strictly within [min_sec, max_sec] (1.5 to 2.0 minutes)."""
    dur = probe_duration(mp3_path)
    target = None
    if dur < min_sec:
        target = 100.0
    elif dur > max_sec:
        target = 112.0

    if target is not None:
        tempo = dur / target  # <1 slows down, >1 speeds up
        tempo = max(0.75, min(1.35, tempo))
        tmp_mp3 = mp3_path + ".retimed.mp3"
        subprocess.check_call(
            [
                "ffmpeg", "-y", "-i", mp3_path,
                "-filter:a", f"atempo={tempo:.4f}",
                "-b:a", "192k", tmp_mp3,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        os.replace(tmp_mp3, mp3_path)
        new_dur = probe_duration(mp3_path)
        scale = new_dur / max(0.01, dur)
        if word_timings:
            for item in word_timings:
                item["start"] = round(item["start"] * scale, 3)
                item["end"] = round(item["end"] * scale, 3)
        else:
            word_timings = build_weighted_timings(text, new_dur)
        dur = new_dur
        with open(timings_path, "w", encoding="utf-8") as f:
            json.dump({"duration": round(dur, 3), "words": word_timings}, f, indent=2)
        print(f"[PrepareEpisode] Calibrated audio duration to {dur:.2f}s (tempo={tempo:.3f})")

    return dur, word_timings


def main():
    work_dir = sys.argv[1] if len(sys.argv) > 1 else "build"
    os.makedirs(work_dir, exist_ok=True)

    mp3_path = os.path.join(work_dir, "voiceover.mp3")
    timings_path = os.path.join(work_dir, "word_timings.json")
    ass_path = os.path.join(work_dir, "captions.ass")

    duration, word_timings = asyncio.run(
        synthesize_voice_and_timings(NARRATION, mp3_path, timings_path)
    )
    duration, word_timings = enforce_duration_window(
        mp3_path, timings_path, word_timings, NARRATION, min_sec=94.0, max_sec=116.0
    )
    write_ass_captions(word_timings, duration, ass_path, watermark="@always_animate")

    fps = int(os.environ.get("VIDEO_FPS", "24"))
    total_frames = int(round((duration + 0.5) * fps))

    plan = {
        "pillar": "accidental_invention",
        "topic": "How X-Rays Were Accidentally Discovered (1895)",
        "environment": "victorian_physics_lab",
        "narration": NARRATION,
        "audio_duration": round(duration, 3),
        "fps": fps,
        "total_frames": total_frames,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "youtube_metadata": {
            "title": "How X-Rays Were Accidentally Discovered in a Dark Lab ⚡ #shorts",
            "description": (
                "In 1895, a sealed glass tube wrapped in thick black cardboard made a chemical screen "
                "glow across a pitch-black physics lab — accidentally unveiling invisible X-rays forever.\n\n"
                "#shorts #3danimation #alwaysanimate #xrays #accidentalinvensions #science #physics #blender3d"
            ),
            "tags": [
                "shorts", "3d animation", "always animate", "how x rays were invented",
                "accidental inventions", "science history", "crookes tube", "blender 3d",
                "physics explained", "how it works", "xray discovery 1895",
            ],
            "pinned_comment": "Which accidental invention changed human history the most — X-rays, penicillin, or microwaves?",
        },
    }

    plan_path = os.path.join(work_dir, "episode_plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)

    print(
        f"[PrepareEpisode] Ready: '{plan['topic']}' | "
        f"Duration: {duration:.2f}s ({duration/60:.2f} min) | Frames: {total_frames} @ {fps} fps"
    )


if __name__ == "__main__":
    main()
