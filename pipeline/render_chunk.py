"""
pipeline/render_chunk.py — Parallel Matrix Frame-Chunk Renderer for GitHub Actions
==================================================================================
Usage:
  blender -b build/episode.blend -P pipeline/render_chunk.py -- <chunk_idx> <total_chunks> <out_dir> [samples]
"""

import os
import sys
import bpy


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(argv) < 3:
        raise SystemExit("Usage: render_chunk.py -- <chunk_idx> <total_chunks> <out_dir> [samples]")

    chunk_idx = int(argv[0])
    total_chunks = int(argv[1])
    out_dir = argv[2]
    samples = int(argv[3]) if len(argv) >= 4 else 32

    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    f_start = scene.frame_start
    f_end = scene.frame_end
    total_frames = f_end - f_start + 1

    per_chunk = (total_frames + total_chunks - 1) // total_chunks
    my_start = f_start + chunk_idx * per_chunk
    my_end = min(f_end, my_start + per_chunk - 1)

    if my_start > f_end:
        print(f"[Chunk {chunk_idx}] No frames assigned (start {my_start} > end {f_end}). Skipping.")
        return

    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.join(out_dir, "frame_")
    scene.render.use_file_extension = True

    if scene.render.engine == "CYCLES":
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.035
        has_oidn = bool(getattr(bpy.app.build_options, "openimagedenoise", False))
        scene.cycles.use_denoising = has_oidn

    scene.frame_start = my_start
    scene.frame_end = my_end
    print(f"[Chunk {chunk_idx}/{total_chunks}] Rendering frames {my_start}..{my_end} ({samples} samples) -> {out_dir}")
    bpy.ops.render.render(animation=True)
    print(f"[Chunk {chunk_idx}] Done.")


if __name__ == "__main__":
    main()
