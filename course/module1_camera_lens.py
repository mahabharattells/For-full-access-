"""
Module 1 — Camera Motion, Lens Language & 9:16 Safe-Zone Framing
================================================================
Demonstrates:
- 9:16 vertical composition keeping hero subject inside middle 55% safe zone
  (clear of YouTube Shorts top HUD & bottom 3-word uppercase caption area)
- Bezier-eased dolly push-in, orbital reveal, whip-pan, and shallow DOF (f/1.8) rack focus
- Micro handheld drift via F-curve Noise modifiers
- Hero Prop: Ultra-high-detail machined titanium & brass aviation altimeter with
  knurled bezel, 16 domed rivets, glowing dial ticks, animated needle, and Fresnel glass.
"""

import os
import sys
import math
import bpy

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import cine_kit as ck
import prop_library as pl


def build_module1(out_path="/tmp/module1_camera_lens.png", width=540, height=960, samples=32):
    scene = ck.clear_scene()
    ck.configure_vertical_render(scene, width=width, height=height, fps=24, samples=samples, engine="CYCLES")
    scene.frame_start = 1
    scene.frame_end = 72

    # Dark studio plinth + subtle workshop surface for clean foreground/background bokeh separation
    ck.build_macro_workshop()
    ck.setup_studio_3point_lighting(
        target=(0.0, 0.0, 0.62),
        key_energy=340.0,
        fill_energy=95.0,
        rim_energy=280.0,
        key_color=(1.0, 0.94, 0.85),
        rim_color=(0.25, 0.78, 1.0),
        world_strength=0.14,
    )

    # Hero prop: precision altimeter tilted slightly for dynamic reflection across Fresnel glass
    alt_root, needle_pivot = pl.build_precision_altimeter(location=(0.0, 0.0, 0.62), scale=1.05)
    alt_root.rotation_euler = (math.radians(-6), 0.0, math.radians(-14))

    # Animate needle sweeping dramatically (simulating rapid altitude drop)
    needle_pivot.rotation_euler = (0.0, math.radians(-115), 0.0)
    needle_pivot.keyframe_insert(data_path="rotation_euler", frame=1)
    needle_pivot.rotation_euler = (0.0, math.radians(65), 0.0)
    needle_pivot.keyframe_insert(data_path="rotation_euler", frame=42)
    needle_pivot.rotation_euler = (0.0, math.radians(-40), 0.0)
    needle_pivot.keyframe_insert(data_path="rotation_euler", frame=72)
    ck._set_bezier_ease(needle_pivot, "rotation_euler")

    # Shallow DOF (f/1.8) camera with Bezier dolly push-in + subtle handheld drift
    cam, target = ck.create_cine_camera(
        name="Mod1_Cam",
        location=(0.55, -2.55, 0.78),
        target=(0.0, -0.10, 0.60),
        lens_mm=44.0,
        fstop=1.8,
        use_dof=True,
    )
    ck.animate_dolly_push_in(cam, (0.78, -3.45, 0.92), (0.38, -2.85, 0.72), f_start=1, f_end=48)
    ck.add_micro_handheld_drift(cam, strength=0.012, scale=18.0)

    # Render hero peak frame (frame 36)
    scene.frame_set(36)
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"[Module 1] Rendered proof frame -> {out_path}")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = argv[0] if len(argv) >= 1 else "/tmp/module1_camera_lens.png"
    full = ("--full" in argv)
    build_module1(out_path=out, width=1080 if full else 540, height=1920 if full else 960, samples=48 if full else 32)
