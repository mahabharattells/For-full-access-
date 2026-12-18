"""
episodes/mechanical_cash_register/prepare_episode.py
====================================================
Prepares the hybrid Zack D. Films Realism x Accidental Build-Up episode:
"How You Accidentally Invented the Mechanical Cash Register"

- 12 chained Problem -> Invention beats (~115-128s at 1.0x, ~100-112s at 1.15x).
- Synthesizes narration via 3-tier TTS cascade (edge-tts -> gTTS -> espeak-ng).
- Synthesizes synchronized procedural mechanical foley SFX (key clicks, domino pops,
  gear ratchet ticks, coiled-spring drawer slide, authentic resonant brass "CHA-CHING!"
  bell, and a subtle rhythmic synth pulse bed) in pure NumPy + wave, then mixes them
  cleanly under the voiceover into build/audio_mix.mp3.
- Generates bold 3-word uppercase ASS captions + @always_animate watermark.
"""

import asyncio
import json
import math
import os
import re
import subprocess
import sys
import wave
from datetime import datetime, timezone

import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "pipeline"))
from director import synthesize_voice_and_timings, write_ass_captions

# 12 chained Problem -> Invention beats (Video 2 storytelling style, zero humans)
NARRATION = (
    # Beat 1 (0.00 - 0.08): Hook & Open Cash Box Problem (funny 1879 shopkeeper)
    "Picture this: you run a busy shop in 1879. Customers toss shiny coins into your open wooden box all day, "
    "yet by closing time, half your profits vanish and your cashier suddenly walks with suspiciously jingling pockets. "
    # Beat 2 (0.08 - 0.16): Key & Steel Lever
    "Time to outsmart sticky fingers. First, you bolt down a spring-loaded ivory key linked to a pivoted steel lever. "
    "Now nobody touches a single dime without punching the sale in. "
    # Beat 3 (0.16 - 0.24): Push Rod & $5 Pop-Up Flag
    "Still too sneaky? Attach a vertical steel rod topped with a gleaming brass price flag. "
    "Smack the five-dollar key, and boom — the flag rockets up so the entire shop sees the exact price. "
    # Beat 4 (0.24 - 0.32): Full Keyboard & Flag Bank (Domino Pop)
    "Unless every single item costs five bucks, you need options — so you line up a full bank of engraved keys, "
    "each snapping up its own matching price flag like mechanical dominoes. "
    # Beat 5 (0.32 - 0.41): Stepped Sector Gear
    "Great, everyone saw the flags — then they dropped back down and you still forgot your daily total. "
    "Slide a curved brass sector gear underneath: bigger keys swing it farther, turning every tap into exact rotation. "
    # Beat 6 (0.41 - 0.50): Engraved Brass Adding Wheels
    "Mesh that sector with a row of numbered brass counting wheels. "
    "Every single sale clicks the wheels forward, silently tallying every dollar while you actually run your store. "
    # Beat 7 (0.50 - 0.58): Carry Tooth & Pawl
    "When the ones wheel rolls past nine, a tiny spring-loaded carry pawl hooks the next wheel and nudges it forward by one. "
    "Boom — you just built a brass calculator without a drop of electricity. "
    # Beat 8 (0.58 - 0.67): Spring-Loaded Cash Drawer & Steel Latch
    "Next, lock the oak cash drawer behind a steel latch and a beefy coiled spring. "
    "No keypress, no cash — until a button trips the release bar and launches the drawer straight open. "
    # Beat 9 (0.67 - 0.75): Brass Dome Bell & Clapper Hammer
    "Now for the ultimate anti-theft alarm: wire a polished brass dome bell and striker hammer to that latch. "
    "Every sale blasts a loud cha-ching across the room — good luck sneaking money out quietly now. "
    # Beat 10 (0.75 - 0.84): Tabletop Receipt Bill & Heavy Mechanical Stamp
    "Want ironclad proof? Slide the paper receipt flat onto the counter and slam a heavy brass stamp straight down — "
    "shaking the whole desk and locking a crisp red paid seal onto the bill. "
    # Beat 11 (0.84 - 0.93): Full Chain-Reaction Recap
    "Hit five dollars now: key, lever, flag, sector gear, counting wheels, bell, drawer, and desk stamp all fire in one wildly satisfying chain reaction. "
    # Beat 12 (0.93 - 1.00): Ornate Cast-Brass Housing Drop
    "Drop an ornate Victorian brass shell over the gears, and congratulations — you just accidentally invented the mechanical cash register."
))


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
        pause = 3.0 if w.endswith((".", "!", "?")) else (1.5 if w.endswith((",", ";", ":")) else 0.0)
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


def enforce_duration_window(mp3_path, timings_path, word_timings, text, min_sec=106.0, max_sec=130.0):
    dur = probe_duration(mp3_path)
    target = None
    if dur < min_sec:
        target = 114.0
    elif dur > max_sec:
        target = 124.0

    if target is not None:
        tempo = max(0.78, min(1.32, dur / target))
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
        print(f"[PrepareCashRegister] Calibrated audio duration to {dur:.2f}s (tempo={tempo:.3f})")

    return dur, word_timings


# ==============================================================================
# PROCEDURAL MECHANICAL FOLEY & BRASS "CHA-CHING!" BELL SYNTHESIZER
# ==============================================================================

def _add_at(buf, sig, t_sec, sr, gain=1.0):
    idx = int(round(t_sec * sr))
    if idx < 0 or idx >= len(buf):
        return
    n = min(len(sig), len(buf) - idx)
    buf[idx:idx + n] += sig[:n] * gain


def _synth_click(sr, freq=1850.0, dur=0.045, metallic=True):
    n = int(sr * dur)
    t = np.arange(n, dtype=np.float32) / sr
    rng = np.random.default_rng(int(freq))
    env = np.exp(-t * 95.0)
    noise = rng.standard_normal(n).astype(np.float32) * 0.45
    tone = np.sin(2.0 * math.pi * freq * t) + 0.55 * np.sin(2.0 * math.pi * (freq * 1.62) * t)
    if metallic:
        tone += 0.35 * np.sin(2.0 * math.pi * (freq * 2.85) * t)
    return (tone * 0.65 + noise) * env


def _synth_domino_pop(sr, pitch_idx=0):
    freq = 480.0 + pitch_idx * 55.0
    n = int(sr * 0.065)
    t = np.arange(n, dtype=np.float32) / sr
    sweep = np.sin(2.0 * math.pi * (freq * (1.0 + 0.45 * np.exp(-t * 45.0))) * t)
    env = np.exp(-t * 58.0)
    return sweep * env * 0.7


def _synth_ratchet_tick(sr, freq=1200.0):
    n = int(sr * 0.032)
    t = np.arange(n, dtype=np.float32) / sr
    env = np.exp(-t * 130.0)
    return (np.sin(2.0 * math.pi * freq * t) * 0.6 + np.sin(2.0 * math.pi * (freq * 2.4) * t) * 0.4) * env


def _synth_drawer_slide(sr, dur=0.42):
    n = int(sr * dur)
    t = np.arange(n, dtype=np.float32) / sr
    rng = np.random.default_rng(4242)
    noise = rng.standard_normal(n).astype(np.float32)
    # Simple moving average low-pass for wooden/steel rail whoosh
    kernel = np.ones(18, dtype=np.float32) / 18.0
    smooth = np.convolve(noise, kernel, mode="same")
    env = np.sin(math.pi * np.clip(t / dur, 0.0, 1.0)) ** 0.7
    thud_t = np.maximum(0.0, t - (dur - 0.09))
    thud = np.sin(2.0 * math.pi * 105.0 * thud_t) * np.exp(-thud_t * 36.0) * (t >= (dur - 0.09))
    return smooth * env * 0.55 + thud * 0.85


def _synth_brass_bell(sr, dur=1.85):
    """Authentic antique cash register brass dome bell ('CHA-CHING!')."""
    n = int(sr * dur)
    t = np.arange(n, dtype=np.float32) / sr
    # Inharmonic brass dome bell partials
    f0 = 1640.0
    partials = [
        (1.00, 1.00, 1.8),
        (2.00, 0.55, 2.7),
        (2.76, 0.42, 3.8),
        (4.07, 0.28, 5.2),
        (5.43, 0.16, 7.5),
    ]
    sig = np.zeros(n, dtype=np.float32)
    for mult, amp, decay in partials:
        sig += amp * np.sin(2.0 * math.pi * (f0 * mult) * t) * np.exp(-t * decay)
    # Sharp brass hammer strike transient at t=0
    strike = _synth_click(sr, freq=3400.0, dur=0.025, metallic=True)
    sig[:len(strike)] += strike * 0.8
    # Gentle shimmer vibrato
    sig *= (1.0 + 0.04 * np.sin(2.0 * math.pi * 6.5 * t))
    return sig * 0.55


def _synth_heavy_drop(sr, dur=0.55):
    n = int(sr * dur)
    t = np.arange(n, dtype=np.float32) / sr
    thud = np.sin(2.0 * math.pi * (78.0 * np.exp(-t * 4.0) + 42.0) * t) * np.exp(-t * 11.0)
    clank = np.sin(2.0 * math.pi * 620.0 * t) * np.exp(-t * 28.0) * 0.35
    return (thud * 0.85 + clank)


def _synth_table_stamp(sr, dur=0.45):
    """Heavy mechanical brass stamp slamming onto a solid walnut counter + subtle coin rattle."""
    n = int(sr * dur)
    t = np.arange(n, dtype=np.float32) / sr
    wood_thud = np.sin(2.0 * math.pi * (92.0 * np.exp(-t * 6.0) + 48.0) * t) * np.exp(-t * 14.0) * 0.95
    slap = _synth_click(sr, freq=1450.0, dur=0.038, metallic=True)
    sig = wood_thud.copy()
    sig[:len(slap)] += slap * 0.75
    for dt_c, cf in ((0.035, 3900.0), (0.068, 4450.0), (0.105, 3650.0)):
        c_sig = _synth_click(sr, freq=cf, dur=0.030, metallic=True) * 0.28
        idx = int(dt_c * sr)
        m = min(len(c_sig), n - idx)
        if m > 0:
            sig[idx:idx + m] += c_sig[:m]
    return sig


def synthesize_foley_track(duration, wav_path, sr=44100):
    total_samples = int(math.ceil((duration + 0.6) * sr))
    buf = np.zeros(total_samples, dtype=np.float32)
    t_arr = np.arange(total_samples, dtype=np.float32) / sr

    # 1. Subtle upbeat engineering pulse bed (like Video 2, very clean & non-intrusive)
    bpm = 118.0
    beat_sec = 60.0 / bpm
    n_beats = int(duration / beat_sec)
    for b in range(n_beats):
        tb = b * beat_sec
        # Soft bass pulse on downbeats, light tick on offbeats
        if b % 2 == 0:
            n_p = int(sr * 0.14)
            tp = np.arange(n_p, dtype=np.float32) / sr
            note = 110.0 if (b // 4) % 2 == 0 else 130.81
            pulse = np.sin(2.0 * math.pi * note * tp) * np.exp(-tp * 18.0) * 0.09
            _add_at(buf, pulse, tb, sr)
        else:
            tick = _synth_ratchet_tick(sr, freq=2600.0) * 0.035
            _add_at(buf, tick, tb, sr)

    # 2. Beat-synced mechanical foley SFX (aligned to exact normalized scene fractions!)
    # Beat 1: Coins clinking into wooden box (0.02 - 0.06)
    for i in range(5):
        _add_at(buf, _synth_click(sr, freq=2900.0 + i * 240.0, dur=0.07), duration * (0.022 + i * 0.008), sr, 0.35)

    # Beat 2: Hero key pop-in + crisp key press (0.085, 0.115, 0.135)
    _add_at(buf, _synth_domino_pop(sr, 2), duration * 0.085, sr, 0.45)
    _add_at(buf, _synth_click(sr, freq=1750.0), duration * 0.115, sr, 0.65)
    _add_at(buf, _synth_click(sr, freq=1550.0), duration * 0.138, sr, 0.55)

    # Beat 3: Push rod & $5 flag shoot-up snap (0.17, 0.195)
    _add_at(buf, _synth_domino_pop(sr, 5), duration * 0.170, sr, 0.48)
    _add_at(buf, _synth_click(sr, freq=2200.0, dur=0.06), duration * 0.195, sr, 0.70)

    # Beat 4: Domino-pop spawn of full 12-key keyboard + 12 flags! (0.245 - 0.305)
    for i in range(12):
        _add_at(buf, _synth_domino_pop(sr, i), duration * (0.245 + i * 0.0045), sr, 0.42)

    # Beat 5: Sector gear spawn + 5 ratchet tooth clicks (0.335 - 0.395)
    _add_at(buf, _synth_domino_pop(sr, 4), duration * 0.330, sr, 0.45)
    for i in range(6):
        _add_at(buf, _synth_ratchet_tick(sr, freq=1150.0 + i * 65.0), duration * (0.355 + i * 0.007), sr, 0.58)

    # Beat 6: Brass adding wheels clicking forward (0.42 - 0.485)
    for i in range(7):
        _add_at(buf, _synth_ratchet_tick(sr, freq=1420.0 + (i % 3) * 110.0), duration * (0.425 + i * 0.0085), sr, 0.55)

    # Beat 7: Macro carry pawl tick (09 -> 10) (0.525, 0.545)
    _add_at(buf, _synth_ratchet_tick(sr, freq=1680.0), duration * 0.525, sr, 0.68)
    _add_at(buf, _synth_click(sr, freq=2150.0, dur=0.055), duration * 0.545, sr, 0.78)

    # Beat 8: Latch lift + coiled spring + cash drawer rockets open! (0.615, 0.625)
    _add_at(buf, _synth_click(sr, freq=1600.0, dur=0.05), duration * 0.612, sr, 0.72)
    _add_at(buf, _synth_drawer_slide(sr, dur=0.45), duration * 0.618, sr, 0.85)

    # Beat 9: BRASS DOME BELL "CHA-CHING!" (0.705)
    _add_at(buf, _synth_brass_bell(sr, dur=1.9), duration * 0.705, sr, 0.92)

    # Beat 10: Receipt paper stamp & ratchet advance (0.78 - 0.82)
    _add_at(buf, _synth_click(sr, freq=1350.0, dur=0.055), duration * 0.785, sr, 0.65)
    for i in range(4):
        _add_at(buf, _synth_ratchet_tick(sr, freq=1800.0), duration * (0.798 + i * 0.006), sr, 0.45)

    # Beat 11: Full Chain-Reaction Sale! Key -> Gears -> Latch -> BELL -> Drawer! (0.855 - 0.91)
    _add_at(buf, _synth_click(sr, freq=1850.0), duration * 0.855, sr, 0.72)
    for i in range(5):
        _add_at(buf, _synth_ratchet_tick(sr, freq=1300.0 + i * 90.0), duration * (0.862 + i * 0.0055), sr, 0.58)
    _add_at(buf, _synth_brass_bell(sr, dur=2.1), duration * 0.892, sr, 0.98)
    _add_at(buf, _synth_drawer_slide(sr, dur=0.42), duration * 0.895, sr, 0.82)

    # Beat 12: Ornate brass outer housing descends & locks solid (0.955)
    _add_at(buf, _synth_heavy_drop(sr, dur=0.55), duration * 0.955, sr, 0.82)

    # Soft limiter & write 16-bit PCM WAV
    buf = np.tanh(buf * 1.15) * 0.92
    pcm = (np.clip(buf, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print(f"[PrepareCashRegister] Synthesized mechanical foley + brass bell -> {wav_path} ({duration:.2f}s)")


def mix_voice_and_foley(voice_mp3, foley_wav, out_mp3):
    subprocess.check_call(
        [
            "ffmpeg", "-y",
            "-i", voice_mp3,
            "-i", foley_wav,
            "-filter_complex",
            "[0:a]volume=1.05[v];[1:a]volume=0.38[fx];[v][fx]amix=inputs=2:duration=first:dropout_transition=1.5[out]",
            "-map", "[out]",
            "-c:a", "libmp3lame", "-b:a", "192k",
            out_mp3,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print(f"[PrepareCashRegister] Mixed narration + mechanical foley -> {out_mp3}")


def main():
    work_dir = sys.argv[1] if len(sys.argv) > 1 else "build"
    os.makedirs(work_dir, exist_ok=True)

    voice_mp3 = os.path.join(work_dir, "voiceover_raw.mp3")
    foley_wav = os.path.join(work_dir, "foley_sfx.wav")
    final_mp3 = os.path.join(work_dir, "voiceover.mp3")
    timings_path = os.path.join(work_dir, "word_timings.json")
    ass_path = os.path.join(work_dir, "captions.ass")

    duration, word_timings = asyncio.run(
        synthesize_voice_and_timings(NARRATION, voice_mp3, timings_path)
    )
    duration, word_timings = enforce_duration_window(
        voice_mp3, timings_path, word_timings, NARRATION, min_sec=106.0, max_sec=130.0
    )
    synthesize_foley_track(duration, foley_wav)
    mix_voice_and_foley(voice_mp3, foley_wav, final_mp3)
    write_ass_captions(word_timings, duration, ass_path, watermark="")
    with open(ass_path, "r", encoding="utf-8") as _af:
        _ass_txt = _af.read()
    _ass_txt = re.sub(r"(Style:\s*Default,[^\n]*,)\d+(,\d+\s*$)", r"\g<1>155\g<2>", _ass_txt, flags=re.MULTILINE)
    with open(ass_path, "w", encoding="utf-8") as _af:
        _af.write(_ass_txt)

    fps = int(os.environ.get("VIDEO_FPS", "30"))
    total_frames = int(round((duration + 0.5) * fps))

    plan = {
        "pillar": "accidental_invention_hybrid",
        "topic": "How You Accidentally Invented the Mechanical Cash Register",
        "environment": "zack_studio_walnut_desk",
        "narration": NARRATION,
        "audio_duration": round(duration, 3),
        "fps": fps,
        "total_frames": total_frames,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "youtube_metadata": {
            "title": "How You Accidentally Invented the Mechanical Cash Register ⚙️🔔 #shorts",
            "description": (
                "Start with an open wooden cash box in 1879 — add a key, price flag, stepped sector gear, "
                "brass adding wheels, carry pawl, coiled drawer latch, brass dome bell, and receipt printer — "
                "and watch how you accidentally invent the mechanical cash register piece by piece!\n\n"
                "#shorts #3danimation #alwaysanimate #engineering #mechanical #cashregister #howitworks #blender3d"
            ),
            "tags": [
                "shorts", "3d animation", "always animate", "how you accidentally invented",
                "mechanical cash register", "how cash register works", "engineering explained",
                "blender 3d", "mechanical engineering", "zack d films style", "gears animation",
            ],
            "pinned_comment": "Which mechanical invention should we build piece-by-piece next — Vintage Film Camera Shutter, Curta Calculator, or Pin Tumbler Lock?",
        },
    }

    plan_path = os.path.join(work_dir, "episode_plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)

    print(
        f"[PrepareCashRegister] Ready: '{plan['topic']}' | "
        f"Duration: {duration:.2f}s ({duration/60:.2f} min) | Frames: {total_frames} @ {fps} fps"
    )


if __name__ == "__main__":
    main()
