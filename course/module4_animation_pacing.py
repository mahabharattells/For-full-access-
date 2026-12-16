"""
Module 4 — Hero Object Animation, Exploded Assembly & Visual Pacing
===================================================================
Demonstrates:
- Part-by-part Bezier-eased exploded assembly (top cap, x-ray shell, copper fins, waveguide horn)
- Animated electromagnetic wave rings radiating from the magnetron horn toward a hero
  beveled dark-chocolate bar on the Warm Macro Workshop Desk (Accidental Microwave Invention)
- 2–3 second beat timing & dynamic camera push-in synced for Shorts retention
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


def build_module4(out_path="/tmp/module4_animation_pacing.png", width=540, height=960, samples=36):
    scene = ck.clear_scene()
    ck.configure_vertical_render(scene, width=width, height=height, fps=24, samples=samples, engine="CYCLES")
    scene.frame_start = 1
    scene.frame_end = 72

    # Warm Macro Workshop Desk environment
    ck.build_macro_workshop()
    ck.setup_studio_3point_lighting(
        target=(0.15, 0.0, 0.45),
        key_energy=350.0,
        fill_energy=90.0,
        rim_energy=290.0,
        key_color=(1.0, 0.90, 0.76),
        fill_color=(0.62, 0.80, 1.0),
        rim_color=(0.25, 0.82, 1.0),
        world_strength=0.10,
    )

    # Exploded cutaway magnetron on the left firing microwave rings toward chocolate bar on the right
    mag_root, parts = pl.build_cutaway_magnetron(location=(-0.55, 0.0, 0.46), scale=0.84)
    ck.animate_exploded_assembly(parts, f_assembled=1, f_exploded=36, f_reassembled=72)

    # Beveled dark chocolate bar in foil wrapper on the right
    choc = pl.build_chocolate_bar(location=(0.72, -0.05, 0.05), scale=1.05)
    choc.rotation_euler = (0.0, 0.0, math.radians(-16))

    # Animated microwave energy rings radiating from horn -> chocolate bar
    ck.add_energy_wave_rings(
        name_prefix="MicrowavePulse",
        origin=(-0.02, 0.0, 0.46),
        direction=(0.74, -0.05, -0.34),
        count=5,
        travel_dist=0.88,
        color=(1.0, 0.45, 0.10, 1.0),
        f_start=1,
        f_end=72,
    )

    cam, _ = ck.create_cine_camera(
        name="Mod4_Cam",
        location=(0.28, -2.75, 1.08),
        target=(0.08, 0.0, 0.42),
        lens_mm=36.0,
        fstop=2.2,
        use_dof=True,
    )
    ck.animate_dolly_push_in(cam, (0.45, -4.45, 1.48), (0.15, -3.85, 1.25), f_start=1, f_end=48)
    ck.add_micro_handheld_drift(cam, strength=0.012, scale=20.0)

    # Peak exploded + energy wave beat (frame 36)
    scene.frame_set(36)
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"[Module 4] Rendered exploded assembly + wave beat -> {out_path}")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = argv[0] if len(argv) >= 1 else "/tmp/module4_animation_pacing.png"
    full = ("--full" in argv)
    build_module4(out_path=out, width=1080 if full else 540, height=1920 if full else 960, samples=48 if full else 36)
