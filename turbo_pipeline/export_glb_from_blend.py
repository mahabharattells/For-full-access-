"""
turbo_pipeline/export_glb_from_blend.py
=======================================
Exports a finished Blender .blend scene into:
  1. <out_glb>          — Binary GLB with all high-detail meshes, PBR materials,
                          and keyframed object animations.
  2. <out_track_json>   — Exact per-frame Blender camera poses (position, quaternion,
                          vertical FOV) + dynamic practical light energies so Three.js
                          reproduces Blender's cinematography 1-to-1.

Usage:
  blender -b build/episode.blend -P turbo_pipeline/export_glb_from_blend.py -- build/scene_turbo.glb build/camera_track.json
"""

import json
import math
import os
import sys
import bpy


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(argv) < 2:
        raise SystemExit("Usage: export_glb_from_blend.py -- <out_glb> <out_track_json>")

    out_glb = os.path.abspath(argv[0])
    out_track = os.path.abspath(argv[1])
    os.makedirs(os.path.dirname(out_glb), exist_ok=True)
    os.makedirs(os.path.dirname(out_track), exist_ok=True)

    scene = bpy.context.scene
    f_start = scene.frame_start
    f_end = scene.frame_end
    fps = scene.render.fps
    cam = scene.camera

    # 1. Sample exact evaluated camera & dynamic light track per frame
    frames_data = []
    em_light = bpy.data.objects.get("Practical_EmeraldScreenGlow")
    screen_mat = bpy.data.materials.get("Mat_BariumFluorescent")
    screen_bsdf = screen_mat.node_tree.nodes.get("Principled BSDF") if (screen_mat and screen_mat.use_nodes) else None

    for f in range(f_start, f_end + 1):
        scene.frame_set(f)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        cam_eval = cam.evaluated_get(depsgraph)
        mw = cam_eval.matrix_world
        loc = mw.to_translation()
        quat = mw.to_quaternion()

        # Compute exact vertical FOV for 9:16 portrait camera
        aspect = scene.render.resolution_y / max(1, scene.render.resolution_x)
        sensor_w = cam_eval.data.sensor_width
        lens = cam_eval.data.lens
        # In Blender AUTO sensor fit on portrait (h > w), sensor_width maps to height
        vfov_rad = 2.0 * math.atan(sensor_w / (2.0 * lens))
        vfov_deg = math.degrees(vfov_rad)

        em_energy = float(em_light.data.energy) if em_light else 35.0
        scr_emit = 2.0
        if screen_bsdf and "Emission Strength" in screen_bsdf.inputs:
            scr_emit = float(screen_bsdf.inputs["Emission Strength"].default_value)

        # Convert Blender Z-up (x, y, z) to glTF/Three.js Y-up (x, z, -y)
        frames_data.append({
            "f": f,
            "pos": [round(loc.x, 5), round(loc.z, 5), round(-loc.y, 5)],
            "b_pos": [round(loc.x, 5), round(loc.y, 5), round(loc.z, 5)],
            "b_quat": [round(quat.x, 6), round(quat.y, 6), round(quat.z, 6), round(quat.w, 6)],
            "vfov": round(vfov_deg, 3),
            "em_energy": round(em_energy, 2),
            "scr_emit": round(scr_emit, 3),
        })

    # Also sample target empty if present so Three.js camera.lookAt is rock-solid
    target_obj = bpy.data.objects.get("CineCam_Target")
    if target_obj:
        for idx, f in enumerate(range(f_start, f_end + 1)):
            scene.frame_set(f)
            depsgraph = bpy.context.evaluated_depsgraph_get()
            t_loc = target_obj.evaluated_get(depsgraph).matrix_world.to_translation()
            frames_data[idx]["target"] = [round(t_loc.x, 5), round(t_loc.z, 5), round(-t_loc.y, 5)]

    with open(out_track, "w", encoding="utf-8") as fp:
        json.dump(
            {
                "frame_start": f_start,
                "frame_end": f_end,
                "fps": fps,
                "width": scene.render.resolution_x,
                "height": scene.render.resolution_y,
                "frames": frames_data,
            },
            fp,
        )
    print(f"[GLBExport] Wrote camera track ({len(frames_data)} frames) -> {out_track}")

    # 2. Export full animated scene to GLB
    scene.frame_set(f_start)
    bpy.ops.export_scene.gltf(
        filepath=out_glb,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_animations=True,
        export_frame_range=True,
        export_frame_step=1,
        export_force_sampling=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
    )
    size_mb = os.path.getsize(out_glb) / (1024 * 1024)
    print(f"[GLBExport] Exported {out_glb} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
