"""
pipeline/scene_coder.py — Stage 2: Dynamic Ultra-High-Detail Blender bpy Coder
+ 3-Retry Self-Repair Loop + Gemini Vision Pre-Render Critic + Learning Memory
==============================================================================
1. Feeds episode_plan.json + cine_kit.py API + prop_library.py + state/learnings.json
   to Gemini API to write a brand-new custom build_episode_scene.py for today's story.
2. Runs Blender headless to build episode.blend and render 4 sample keyframes
   (intro, hook, climax, reveal). If Blender throws any Python error, sends the
   traceback back to Gemini (up to 3 retries) to self-repair automatically.
3. Sends the 4 rendered sample keyframes to Gemini Vision to score (1-10) on:
   - Asset Detail & Zero Blockiness
   - Lighting & Contrast
   - Background Depth
   - 9:16 Framing & Caption Clearance
   - Zero-Human Compliance
   If overall < 8.0 or any metric < 7.0, sends the exact visual critique back to
   Gemini to upgrade build_episode_scene.py and re-verify (up to 2 upgrade passes).
4. Logs lessons into state/learnings.json and promotes >= 8.5 hero prop functions
   into prop_library.py so every episode improves video by video.
"""

import base64
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone


def call_gemini(parts, api_key, model="gemini-2.5-flash", json_mode=False, temperature=0.35):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    cfg = {"temperature": temperature}
    if json_mode:
        cfg["responseMimeType"] = "application/json"
    payload = {"contents": [{"parts": parts}], "generationConfig": cfg}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["candidates"][0]["content"]["parts"][0]["text"]


def strip_code_fences(text):
    m = re.search(r"```(?:python)?\s*\n(.*?)```", text, flags=re.DOTALL)
    return m.group(1).strip() if m else text.strip()


def load_text(path, max_chars=9000):
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()[:max_chars]


def build_coder_prompt(plan, learnings):
    cine_api = load_text("cine_kit.py", max_chars=8500)
    prop_catalog = load_text("prop_library.py", max_chars=4500)
    rules = learnings.get("rules", [])[-15:]

    return f"""You are a Senior Technical Director and Blender `bpy` Python Engineer for "Always Animate" (@always_animate).

Write a COMPLETE, standalone Python script `build_episode_scene.py` that builds today's animated 9:16 vertical 3D YouTube Short in Blender and saves it to the `.blend` path passed as `sys.argv` after `--`.

EPISODE PLAN:
{json.dumps(plan, indent=2)}

NON-NEGOTIABLE ULTRA-HIGH-DETAIL & ZERO-HUMAN STANDARDS:
1. ZERO HUMANS: Never create people, faces, hands, stick figures, or humanoid silhouettes.
2. ZERO BLOCKY PRIMITIVES: Every hero prop must be multi-pass `bmesh` geometry with:
   - `ck.finalize_mesh(obj, bevel_width=..., bevel_segments=3, subsurf_levels=...)`
   - Mechanical micro-details: `ck.add_rivet_ring`, `ck.add_knurled_ring`, `ck.add_cooling_fins`, panel seams, bolts, gauges, glass lenses, or multi-part assemblies.
   - Real procedural or Poly Haven CC0 PBR materials (`ck.make_pbr_metal`, `ck.make_pbr_surface`, `ck.make_fresnel_glass`, `ck.make_xray_cutaway`, `ck.make_emissive_callout`).
3. 9:16 SAFE-ZONE FRAMING: Keep hero subjects centered in the middle 55% of the vertical frame (never clipped at left/right edges, leaving clean breathing room at top for Shorts HUD and bottom 22% for bold 3-word captions).
4. CONTINUOUS CINEMATIC MOTION: Animate camera across all {plan['total_frames']} frames ({plan['fps']} fps) using `ck.animate_dolly_push_in`, `ck.animate_orbit_reveal`, `ck.animate_whip_pan`, `ck.add_micro_handheld_drift`, plus hero mechanical motion (`ck.animate_exploded_assembly`, `ck.add_callout_ring`, `ck.add_energy_wave_rings`, rotating parts, glowing reveals).
5. BLENDER 3.4+ & 4.x COMPATIBILITY: Always use `ck.set_bsdf(...)` instead of raw socket names like `"Specular"` or `"Emission"`. Always use `ck.configure_vertical_render(...)`.
6. CLI CONTRACT:
   - The script is run as: `blender -b -P build_episode_scene.py -- <out_blend_path> [preview_dir]`
   - It MUST call `bpy.ops.wm.save_as_mainfile(filepath=out_blend_path)`.
   - If `preview_dir` is provided, render 4 fast 432x768 preview PNGs at 24 samples for frames `[int(total*0.08), int(total*0.35), int(total*0.65), int(total*0.88)]` saved as `preview_0.png` .. `preview_3.png` inside `preview_dir` (and restore resolution to 1080x1920 before saving `out_blend_path`!).
7. REUSABLE HERO PROP FUNCTION: Define at least one clean self-contained function named `build_episode_hero_prop(name="EpisodeHero", location=(0, 0, 0.55), scale=1.0)` so our self-improvement loop can promote it to `prop_library.py` if it scores >= 8.5/10!

ACCUMULATED VISUAL LEARNINGS FROM PAST EPISODES:
{json.dumps(rules, indent=2)}

AVAILABLE `cine_kit.py` API (import with `import cine_kit as ck`):
```python
{cine_api}
```

AVAILABLE `prop_library.py` CATALOG (import with `import prop_library as pl`):
```python
{prop_catalog}
```

Output ONLY valid Python code (no markdown commentary outside the code fence).
"""


def run_blender_build(script_path, blend_path, preview_dir):
    os.makedirs(preview_dir, exist_ok=True)
    cmd = ["blender", "-b", "-P", script_path, "--", blend_path, preview_dir]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    ok = (proc.returncode == 0) and os.path.exists(blend_path)
    previews = sorted(
        os.path.join(preview_dir, f)
        for f in os.listdir(preview_dir)
        if f.startswith("preview_") and f.endswith(".png")
    )
    if ok and len(previews) < 4:
        ok = False
    return ok, proc.stdout + "\n" + proc.stderr, previews


def evaluate_previews_with_vision(previews, plan, api_key, model="gemini-2.5-flash"):
    parts = [
        {
            "text": f"""You are a strict Hollywood 3D Visual Director auditing 4 rendered 9:16 sample keyframes for the zero-human YouTube Short: "{plan['topic']}" (Pillar: {plan['pillar']}).

Score each criterion from 1 to 10 (be strict — reject blocky primitives, clipped edges, dark/muddy lighting, or empty backgrounds):
1. asset_detail: Multi-pass bmesh richness, bevels, rivets/seams/fins, zero blocky cubes/cylinders.
2. lighting_contrast: Strong 3-point rim separation, glowing callouts, crisp metallic/glass highlights.
3. background_depth: Layered 3D environment with atmospheric depth and bokeh, not a flat void.
4. framing_safe_zone: Hero subject fully inside left/right edges with clean bottom 22% caption clearance.
5. zero_human_compliance: 10 if strictly zero human characters/faces/silhouettes, else 0.

Return STRICT JSON:
{{
  "scores": {{
    "asset_detail": 8.5,
    "lighting_contrast": 8.0,
    "background_depth": 8.0,
    "framing_safe_zone": 8.5,
    "zero_human_compliance": 10.0
  }},
  "overall": 8.6,
  "verdict": "PASS | UPGRADE",
  "specific_fixes": ["Exact actionable Blender bpy fix 1", "Exact fix 2"],
  "reusable_lesson": "One concise permanent rule to add to learnings.json for future videos"
}}
"""
        }
    ]
    for p in previews[:4]:
        with open(p, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        parts.append({"inline_data": {"mime_type": "image/png", "data": b64}})

    raw = call_gemini(parts, api_key=api_key, model=model, json_mode=True, temperature=0.2)
    return json.loads(raw)


def promote_hero_prop_if_worthy(script_code, topic, overall_score):
    """Extract build_episode_hero_prop() and append to prop_library.py when score >= 8.5."""
    if overall_score < 8.5:
        return False
    m = re.search(
        r"(def build_episode_hero_prop\(.*?\n(?:(?:    .*|)\n)+)",
        script_code,
    )
    if not m:
        return False
    slug = re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")[:36]
    fn_name = f"build_hero_{slug}"
    with open("prop_library.py", "r", encoding="utf-8") as f:
        existing = f.read()
    if f"def {fn_name}(" in existing:
        return False
    fn_code = m.group(1).replace("def build_episode_hero_prop(", f"def {fn_name}(", 1)
    with open("prop_library.py", "a", encoding="utf-8") as f:
        f.write(f"\n\n# Auto-promoted by Visual Critic (Score {overall_score:.1f}/10 — {topic})\n")
        f.write(fn_code)
    print(f"[Self-Improve] Promoted {fn_name}() into prop_library.py (score {overall_score:.1f}/10)")
    return True


def main():
    work_dir = sys.argv[1] if len(sys.argv) > 1 else "build"
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("ERROR: GEMINI_API_KEY is required.")
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()

    with open(os.path.join(work_dir, "episode_plan.json"), "r", encoding="utf-8") as f:
        plan = json.load(f)
    learnings = {"rules": [], "episodes": []}
    if os.path.exists("state/learnings.json"):
        with open("state/learnings.json", "r", encoding="utf-8") as f:
            learnings = json.load(f)

    script_path = os.path.join(work_dir, "build_episode_scene.py")
    blend_path = os.path.join(work_dir, "episode.blend")
    preview_dir = os.path.join(work_dir, "previews")

    # Initial generation
    print("[SceneCoder] Generating custom ultra-high-detail Blender bpy scene script...")
    code = strip_code_fences(
        call_gemini([{"text": build_coder_prompt(plan, learnings)}], api_key=api_key, model=model, temperature=0.35)
    )
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(code)

    # Outer loop: up to 2 visual critic upgrade passes
    best_critique = None
    for upgrade_pass in range(3):
        # Inner loop: up to 3 Blender traceback self-repair retries
        built = False
        for attempt in range(1, 4):
            print(f"[SceneCoder] Pass {upgrade_pass + 1} | Blender build attempt {attempt}/3...")
            ok, logs, previews = run_blender_build(script_path, blend_path, preview_dir)
            if ok:
                built = True
                break
            print(f"[Self-Repair] Blender failed on attempt {attempt}; sending traceback to Gemini...")
            tail = logs[-3500:]
            repair_prompt = f"""Your Blender script `build_episode_scene.py` failed to build or render 4 previews.
Fix ALL errors and return the complete corrected Python script ONLY.

TRACEBACK / LOGS:
{tail}

CURRENT SCRIPT:
```python
{code}
```"""
            code = strip_code_fences(
                call_gemini([{"text": repair_prompt}], api_key=api_key, model=model, temperature=0.2)
            )
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(code)

        if not built:
            raise SystemExit("ERROR: Blender scene script failed after 3 self-repair retries.")

        # Visual Critic inspection
        print(f"[VisualCritic] Auditing 4 sample keyframes (Pass {upgrade_pass + 1})...")
        critique = evaluate_previews_with_vision(previews, plan, api_key=api_key, model=model)
        best_critique = critique
        scores = critique.get("scores", {})
        overall = float(critique.get("overall", 0.0))
        min_score = min([float(v) for v in scores.values()] or [0.0])
        print(f"[VisualCritic] Overall: {overall:.1f}/10 | Scores: {scores}")

        if overall >= 8.0 and min_score >= 7.0 and scores.get("zero_human_compliance", 0) >= 9:
            print("[VisualCritic] PASSED quality gate!")
            break

        if upgrade_pass < 2:
            print(f"[VisualCritic] Below 8.0 gate — upgrading scene with critique: {critique.get('specific_fixes')}")
            upgrade_prompt = f"""Upgrade `build_episode_scene.py` to fix EVERY flaw identified by our Visual Director Critic.
Keep zero humans, increase bmesh micro-detail (bevels, rivets, fins, Fresnel glass/x-ray cutaway), fix camera framing/safe-zone clearance, and boost lighting contrast.

CRITIQUE SCORES: {json.dumps(scores)}
REQUIRED FIXES: {json.dumps(critique.get('specific_fixes', []))}

CURRENT SCRIPT:
```python
{code}
```
Return ONLY the complete upgraded Python script."""
            code = strip_code_fences(
                call_gemini([{"text": upgrade_prompt}], api_key=api_key, model=model, temperature=0.3)
            )
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(code)

    # Save learnings & promote top hero prop
    if best_critique:
        lesson = best_critique.get("reusable_lesson", "").strip()
        if lesson and lesson not in learnings["rules"]:
            learnings["rules"].append(lesson)
            learnings["rules"] = learnings["rules"][-30:]
        learnings["episodes"].append({
            "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "topic": plan["topic"],
            "pillar": plan["pillar"],
            "overall_score": best_critique.get("overall", 0),
            "scores": best_critique.get("scores", {}),
        })
        learnings["episodes"] = learnings["episodes"][-50:]
        with open("state/learnings.json", "w", encoding="utf-8") as f:
            json.dump(learnings, f, indent=2)

        promote_hero_prop_if_worthy(code, plan["topic"], float(best_critique.get("overall", 0.0)))

        with open(os.path.join(work_dir, "critic_report.json"), "w", encoding="utf-8") as f:
            json.dump(best_critique, f, indent=2)


if __name__ == "__main__":
    main()
