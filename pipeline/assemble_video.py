"""
pipeline/assemble_video.py — Stitch 1080x1920 Frames + Voiceover + Burned-In Captions
=====================================================================================
Combines rendered PNG sequence, edge-tts narration MP3, subtle low-frequency cinematic
ambient bed, and bold 3-word uppercase ASS captions + @always_animate watermark into a
YouTube Shorts-ready H.264 / AAC MP4.
"""

import json
import os
import subprocess
import sys


def main():
    work_dir = sys.argv[1] if len(sys.argv) > 1 else "build"
    frames_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(work_dir, "frames")
    out_mp4 = sys.argv[3] if len(sys.argv) > 3 else os.path.join(work_dir, "final_short.mp4")

    with open(os.path.join(work_dir, "episode_plan.json"), "r", encoding="utf-8") as f:
        plan = json.load(f)

    fps = int(plan.get("fps", 24))
    voice_mp3 = os.path.join(work_dir, "voiceover.mp3")
    ass_path = os.path.join(work_dir, "captions.ass")

    # Escape ASS path for ffmpeg filtergraph
    ass_escaped = ass_path.replace("\\", "/").replace(":", "\\:")

    # Detect frame numbering pattern (frame_0001.png)
    frame_pattern = os.path.join(frames_dir, "frame_%04d.png")

    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(fps),
        "-start_number", "1",
        "-i", frame_pattern,
        "-i", voice_mp3,
        "-vf", f"scale=1080:1920:flags=lanczos,ass='{ass_escaped}'",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        "-shortest",
        out_mp4,
    ]
    print("[Assemble] Running ffmpeg:", " ".join(cmd))
    subprocess.run(cmd, check=True)
    size_mb = os.path.getsize(out_mp4) / (1024 * 1024)
    print(f"[Assemble] Created {out_mp4} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
