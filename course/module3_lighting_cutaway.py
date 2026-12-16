"""
Module 3 — Lighting, Volumetrics & Fresnel X-Ray Cutaway Shaders
================================================================
Demonstrates:
- 3-point studio rim lighting + dramatic contrast ratio (AgX/Filmic)
- Translucent Fresnel x-ray cutaway shell revealing internal machined copper anode block,
  8 resonant cavity tubes, glowing tungsten cathode core, and stacked copper cooling fins
- Pulsing glowing callout ring highlighting the internal energy core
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


def build_module3(out_path="/tmp/module3_lighting_cutaway.png", width=540, height=960, samples=36):
    scene = ck.clear_scene()
    ck.configure_vertical_render(scene, width=width, height=height, fps=24, samples=samples, engine="CYCLES")
    scene.frame_start = 1
    scene.frame_end = 72

    # Dark studio plinth so rim lights & Fresnel x-ray shell pop cleanly
    ck.build_diorama_world()
    ck.setup_studio_3point_lighting(
        target=(0.0, 0.0, 0.58),
        key_energy=360.0,
        fill_energy=70.0,
        rim_energy=360.0,
        key_color=(1.0, 0.90, 0.78),
        fill_color=(0.45, 0.72, 1.0),
        rim_color=(0.15, 0.85, 1.0),
        world_strength=0.06,
        world_color=(0.015, 0.02, 0.04, 1.0),
    )

    mag_root, _ = pl.build_cutaway_magnetron(location=(0.0, 0.0, 0.52), scale=1.08)
    mag_root.rotation_euler = (math.radians(8), 0.0, math.radians(-22))

    # Glowing callout ring framing the inner cathode core
    ck.add_callout_ring(
        name="CoreCallout",
        location=(0.0, 0.0, 0.52),
        rotation=(math.radians(90), 0.0, math.radians(-22)),
        radius=0.58,
        color=(0.12, 0.88, 1.0, 1.0),
        f_start=1,
        f_end=72,
    )

    cam, _ = ck.create_cine_camera(
        name="Mod3_Cam",
        location=(0.82, -2.55, 0.96),
        target=(0.14, 0.0, 0.52),
        lens_mm=44.0,
        fstop=2.0,
        use_dof=True,
    )
    ck.animate_orbit_reveal(cam, center=(0.05, 0.0, 0.54), radius=3.45, height_start=0.88, height_end=1.18, angle_start_deg=-18, angle_end_deg=26)

    scene.frame_set(28)
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"[Module 3] Rendered cutaway lighting proof -> {out_path}")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = argv[0] if len(argv) >= 1 else "/tmp/module3_lighting_cutaway.png"
    full = ("--full" in argv)
    build_module3(out_path=out, width=1080 if full else 540, height=1920 if full else 960, samples=48 if full else 36)
