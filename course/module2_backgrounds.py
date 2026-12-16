"""
Module 2 — Background & World Making (Zero-Human 3D Environments)
=================================================================
Demonstrates the 3 reusable zero-human production environments:
1. Miniature Diorama World (Real-Life Incidents) — runway tarmac, edge lights, radar dome
2. Volumetric Sci-Fi / Space Stage ("What If" Incidents) — layered Earth, atmosphere shell, starfield
3. Warm Macro Workshop Desk (Accidental Inventions) — beveled oak planks, glassware, brass tools

By default renders the Volumetric Space Stage + Layered Planet hero proof frame
(and supports --env diorama|space|workshop to test all 3 environments).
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


def build_module2(out_path="/tmp/module2_backgrounds.png", env="space", width=540, height=960, samples=32):
    scene = ck.clear_scene()
    ck.configure_vertical_render(scene, width=width, height=height, fps=24, samples=samples, engine="CYCLES")
    scene.frame_start = 1
    scene.frame_end = 72

    if env == "diorama":
        ck.build_diorama_world()
        ck.setup_studio_3point_lighting(
            target=(0.0, 0.5, 0.4),
            key_energy=280.0,
            fill_energy=80.0,
            rim_energy=240.0,
            world_strength=0.10,
            world_color=(0.02, 0.03, 0.06, 1.0),
        )
        cam, _ = ck.create_cine_camera(
            name="Mod2_DioramaCam",
            location=(2.1, -3.4, 1.85),
            target=(0.0, 0.6, 0.35),
            lens_mm=42.0,
            fstop=2.4,
            use_dof=True,
        )
    elif env == "workshop":
        ck.build_macro_workshop()
        ck.setup_studio_3point_lighting(target=(0.0, 0.0, 0.45), key_energy=320.0, rim_energy=220.0)
        cam, _ = ck.create_cine_camera(
            name="Mod2_WorkshopCam",
            location=(1.4, -2.7, 1.15),
            target=(0.0, 0.1, 0.35),
            lens_mm=50.0,
            fstop=2.0,
            use_dof=True,
        )
    else:
        # Volumetric Sci-Fi / Space Stage + Layered Planet
        ck.build_space_stage()
        ck.setup_studio_3point_lighting(
            target=(0.0, 0.0, 0.78),
            key_energy=420.0,
            fill_energy=14.0,
            rim_energy=340.0,
            key_color=(1.0, 0.96, 0.88),
            rim_color=(0.20, 0.68, 1.0),
            world_strength=0.05,
            world_color=(0.008, 0.012, 0.028, 1.0),
        )
        planet_root, globe = pl.build_layered_planet(location=(0.0, 0.0, 0.78), radius=0.72)
        # Slow cinematic spin
        globe.rotation_euler = (0.0, 0.0, 0.0)
        globe.keyframe_insert(data_path="rotation_euler", frame=1)
        globe.rotation_euler = (0.0, 0.0, math.radians(65))
        globe.keyframe_insert(data_path="rotation_euler", frame=72)
        ck._set_bezier_ease(globe, "rotation_euler")

        # Glowing red anomaly callout ring orbiting the planet
        ck.add_callout_ring(
            name="AnomalyRing",
            location=(0.0, 0.0, 0.78),
            rotation=(math.radians(72), math.radians(18), 0.0),
            radius=0.98,
            color=(1.0, 0.32, 0.12, 1.0),
            f_start=1,
            f_end=72,
        )

        cam, _ = ck.create_cine_camera(
            name="Mod2_SpaceCam",
            location=(0.95, -3.25, 1.35),
            target=(0.0, 0.0, 0.72),
            lens_mm=40.0,
            fstop=2.2,
            use_dof=True,
        )
        ck.animate_orbit_reveal(cam, center=(0.0, 0.0, 0.72), radius=4.35, height_start=1.1, height_end=1.6, angle_start_deg=-25, angle_end_deg=35)

    scene.frame_set(36)
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"[Module 2] Rendered environment ({env}) -> {out_path}")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = argv[0] if len(argv) >= 1 else "/tmp/module2_backgrounds.png"
    env = "space"
    if "--env" in argv:
        idx = argv.index("--env")
        if idx + 1 < len(argv):
            env = argv[idx + 1]
    full = ("--full" in argv)
    build_module2(out_path=out, env=env, width=1080 if full else 540, height=1920 if full else 960, samples=48 if full else 32)
