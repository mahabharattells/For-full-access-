"""
turbo_pipeline/export_glb_from_blend.py
=======================================
Exports a finished Blender .blend scene into a movie-grade textured GLB + camera track:
  1. Generates crisp 1024px/512px procedural PBR texture maps (Albedo + Tangent-Space
     Normal Map + Roughness Variation Map) in pure NumPy (+ optional PIL for razor-sharp
     vintage serif typography on $5 price flag, $5 hero keycap, 0-9 adding wheels, and
     printed receipt ledger) and packs them into Blender Image Textures so glTF/GLB
     preserves full photorealistic micro-detail.
  2. Computes clean world-scale box-projection UVs (and planar fit for signs/charts/
     dials/keycaps/receipts) on every mesh so textures never stretch.
  3. Exports with export_apply=True so every Bevel & Subsurf modifier is baked into smooth,
     ultra-detailed geometry while keeping all keyframed object animations intact.
  4. Samples exact per-frame Blender camera poses (position, target, vertical FOV) + dynamic
     light energies + optional beat_highlights.json into camera_track.json.

Usage:
  blender -b build/episode.blend -P turbo_pipeline/export_glb_from_blend.py -- build/scene_turbo.glb build/camera_track.json
"""

import json
import math
import os
import sys
import bpy
import numpy as np

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except Exception:
    HAS_PIL = False


# ==============================================================================
# PURE-NUMPY + OPTIONAL PIL PROCEDURAL PBR TEXTURE & NORMAL MAP GENERATOR
# ==============================================================================

def _hash_noise(w, h, freq_x, freq_y, seed=0):
    rng = np.random.default_rng(seed)
    gx = max(2, int(freq_x))
    gy = max(2, int(freq_y))
    grid = rng.random((gy + 1, gx + 1), dtype=np.float32)
    grid[-1, :] = grid[0, :]
    grid[:, -1] = grid[:, 0]

    ys = np.linspace(0, gy, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, gx, w, endpoint=False, dtype=np.float32)
    x0 = np.floor(xs).astype(np.int32)
    y0 = np.floor(ys).astype(np.int32)
    fx = xs - x0
    fy = ys - y0
    fx = fx * fx * (3.0 - 2.0 * fx)
    fy = fy * fy * (3.0 - 2.0 * fy)

    v00 = grid[y0[:, None], x0[None, :]]
    v10 = grid[y0[:, None], (x0 + 1)[None, :]]
    v01 = grid[(y0 + 1)[:, None], x0[None, :]]
    v11 = grid[(y0 + 1)[:, None], (x0 + 1)[None, :]]
    top = v00 * (1.0 - fx[None, :]) + v10 * fx[None, :]
    bot = v01 * (1.0 - fx[None, :]) + v11 * fx[None, :]
    return top * (1.0 - fy[:, None]) + bot * fy[:, None]


def _fbm(w, h, base_freq=8, octaves=4, seed=1):
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    total_amp = 0.0
    freq = base_freq
    for o in range(octaves):
        acc += amp * _hash_noise(w, h, freq, freq, seed=seed + o * 17)
        total_amp += amp
        amp *= 0.5
        freq *= 2
    return acc / max(1e-6, total_amp)


def _make_blender_image(name, rgb_float, colorspace="sRGB"):
    h, w, _ = rgb_float.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(rgb_float, 0.0, 1.0)
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def _height_to_normal_image(name, height_2d, strength=2.2):
    """Converts a 2D heightfield [0..1] into a packed tangent-space Normal Map."""
    dx = np.roll(height_2d, -1, axis=1) - np.roll(height_2d, 1, axis=1)
    dy = np.roll(height_2d, -1, axis=0) - np.roll(height_2d, 1, axis=0)
    nx = -dx * strength
    ny = -dy * strength
    nz = np.ones_like(height_2d, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([
        nx * inv_len * 0.5 + 0.5,
        ny * inv_len * 0.5 + 0.5,
        nz * inv_len * 0.5 + 0.5,
    ], axis=-1)
    return _make_blender_image(name, rgb, colorspace="Non-Color")


def _rough_to_image(name, rough_2d):
    r = np.clip(rough_2d, 0.04, 0.96)
    rgb = np.stack([r, r, r], axis=-1)
    return _make_blender_image(name, rgb, colorspace="Non-Color")


def _load_serif_font(px_size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, px_size)
            except Exception:
                pass
    return ImageFont.load_default()


def _pil_to_blender_image(name, pil_img, colorspace="sRGB"):
    # Flip vertically so PIL top-left origin matches Blender bottom-left UV origin
    arr = np.asarray(pil_img.convert("RGB"), dtype=np.float32) / 255.0
    arr = np.flipud(arr)
    return _make_blender_image(name, arr, colorspace=colorspace)


def _make_wood_pbr(name, c_dark, c_light, base_rough=0.36, size=512, seed=11, ring_scale=18.0, plank_seams=False, painted_bead=False):
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    if painted_bead:
        # Matte heritage-teal painted vertical beadboard wainscoting (contrasts cleanly with brass & oak!)
        fine = _fbm(size, size, base_freq=18, octaves=4, seed=seed) * 0.18
        grooves = np.power(0.5 + 0.5 * np.cos(x * 12.0 * math.pi * 2.0), 16.0)
        h_field = np.clip(0.65 + fine - 0.55 * grooves, 0.0, 1.0)
        c0 = np.array(c_dark, dtype=np.float32)
        c1 = np.array(c_light, dtype=np.float32)
        rgb = c0[None, None, :] * (1.0 - h_field[:, :, None]) + c1[None, None, :] * h_field[:, :, None]
        albedo = _make_blender_image(name, rgb)
        normal = _height_to_normal_image(name + "_NRM", h_field, strength=0.55)
        rough = _rough_to_image(name + "_RGH", base_rough + 0.12 * grooves + fine * 0.08)
        return {"albedo": albedo, "normal": normal, "rough": rough}

    # Natural straight-grain hardwood (subtle organic cathedral variation, zero fake zebra waves!)
    warp = _fbm(size, size, base_freq=3, octaves=3, seed=seed) * 0.032
    fine_fibers = _hash_noise(size, size, 12, 220, seed=seed + 33)
    macro_tone = _fbm(size, size, base_freq=4, octaves=3, seed=seed + 71)
    grain = 0.5 + 0.5 * np.sin((y * ring_scale + warp * 6.0) * math.pi * 2.0)
    h_field = np.clip(0.45 * grain + 0.35 * fine_fibers + 0.20 * macro_tone, 0.0, 1.0)
    if plank_seams:
        seam = (np.abs((y * 4.0) % 1.0 - 0.5) > 0.485).astype(np.float32)
        h_field = np.clip(h_field - 0.42 * seam, 0.0, 1.0)

    c0 = np.array(c_dark, dtype=np.float32)
    c1 = np.array(c_light, dtype=np.float32)
    rgb = c0[None, None, :] * (1.0 - h_field[:, :, None]) + c1[None, None, :] * h_field[:, :, None]

    albedo = _make_blender_image(name, rgb)
    normal = _height_to_normal_image(name + "_NRM", h_field, strength=0.38)
    rough = _rough_to_image(name + "_RGH", base_rough + (0.5 - fine_fibers) * 0.10)
    return {"albedo": albedo, "normal": normal, "rough": rough}


def _make_stamped_coin_pbr(name, base_rgb, hi_rgb, denom="$1", base_rough=0.16, size=256):
    """High-detail stamped antique 1884 coin face with reeded rim, star ring & raised relief normal map."""
    if HAS_PIL:
        im = Image.new("RGB", (size, size), base_rgb)
        dr = ImageDraw.Draw(im)
        cx, cy = size // 2, size // 2
        # Outer milled/reeded rim
        for a in range(0, 360, 6):
            rad = math.radians(a)
            x0, y0 = cx + int(size * 0.44 * math.cos(rad)), cy + int(size * 0.44 * math.sin(rad))
            x1, y1 = cx + int(size * 0.49 * math.cos(rad)), cy + int(size * 0.49 * math.sin(rad))
            dr.line([(x0, y0), (x1, y1)], fill=hi_rgb, width=2)
        dr.ellipse([size * 0.07, size * 0.07, size * 0.93, size * 0.93], outline=hi_rgb, width=4)
        dr.ellipse([size * 0.14, size * 0.14, size * 0.86, size * 0.86], outline=hi_rgb, width=2)
        # 12 tiny heritage stars around the ring
        for a in range(0, 360, 30):
            rad = math.radians(a)
            sx, sy = cx + int(size * 0.38 * math.cos(rad)), cy + int(size * 0.38 * math.sin(rad))
            dr.ellipse([sx - 3, sy - 3, sx + 3, sy + 3], fill=hi_rgb)
        f_big = _load_serif_font(int(size * 0.28))
        f_yr = _load_serif_font(int(size * 0.11))
        bb = dr.textbbox((0, 0), denom, font=f_big)
        dr.text((cx - (bb[2] - bb[0]) // 2 - bb[0], cy - (bb[3] - bb[1]) // 2 - bb[1] - 10), denom, fill=hi_rgb, font=f_big)
        bb2 = dr.textbbox((0, 0), "1884", font=f_yr)
        dr.text((cx - (bb2[2] - bb2[0]) // 2 - bb2[0], int(size * 0.68)), "1884", fill=hi_rgb, font=f_yr)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        rgb = np.flipud(arr)
        gray = rgb.mean(axis=2)
        return {
            "albedo": _make_blender_image(name, rgb),
            "normal": _height_to_normal_image(name + "_NRM", gray, strength=1.5),
            "rough": _rough_to_image(name + "_RGH", base_rough + (1.0 - gray) * 0.12),
        }
    return _make_metal_pbr(name, tuple(c / 255.0 for c in base_rgb), tuple(c / 255.0 for c in hi_rgb), base_rough=base_rough, size=size, brushed=False)


def _make_stamp_paid_pbr(name, size=512):
    """Crisp crimson-red vintage 'PAID $5.00 / @always_animate' ink seal stamped onto the tabletop receipt."""
    if HAS_PIL:
        w, h = size, size // 2
        im = Image.new("RGB", (w, h), (242, 236, 222))
        dr = ImageDraw.Draw(im)
        red = (178, 28, 28)
        dr.rectangle([14, 14, w - 14, h - 14], outline=red, width=9)
        dr.rectangle([28, 28, w - 28, h - 28], outline=red, width=3)
        f_big = _load_serif_font(78)
        f_sub = _load_serif_font(30)
        t1 = "PAID  $5.00"
        bb1 = dr.textbbox((0, 0), t1, font=f_big)
        dr.text(((w - (bb1[2] - bb1[0])) // 2 - bb1[0], 42), t1, fill=red, font=f_big)
        t2 = "@always_animate • 1884"
        bb2 = dr.textbbox((0, 0), t2, font=f_sub)
        dr.text(((w - (bb2[2] - bb2[0])) // 2 - bb2[0], 154), t2, fill=red, font=f_sub)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        rgb = np.flipud(arr)
        return {"albedo": _make_blender_image(name, rgb), "normal": None, "rough": None}
    return _make_plaster_pbr(name, (0.72, 0.18, 0.16), (0.88, 0.28, 0.24), size=size)


def _make_metal_pbr(name, c_dark, c_light, base_rough=0.22, size=512, seed=21, brushed=True, strength=0.45):
    n_macro = _fbm(size, size, base_freq=8, octaves=4, seed=seed)
    if brushed:
        n_brush = _hash_noise(size, size, 28, 256, seed=seed + 7)
        pat = np.clip(0.68 * n_macro + 0.32 * n_brush, 0.0, 1.0)
    else:
        n_fine = _fbm(size, size, base_freq=40, octaves=3, seed=seed + 13)
        pat = np.clip(0.60 * n_macro + 0.40 * n_fine, 0.0, 1.0)
    c0 = np.array(c_dark, dtype=np.float32)
    c1 = np.array(c_light, dtype=np.float32)
    rgb = c0[None, None, :] * (1.0 - pat[:, :, None]) + c1[None, None, :] * pat[:, :, None]

    albedo = _make_blender_image(name, rgb)
    normal = _height_to_normal_image(name + "_NRM", pat, strength=min(strength, 0.50))
    rough = _rough_to_image(name + "_RGH", base_rough + (0.5 - pat) * 0.14)
    return {"albedo": albedo, "normal": normal, "rough": rough}


def _make_brass_relief_pbr(name, size=512, seed=29):
    """Art-Nouveau embossed antique Victorian brass scroll relief for housing panels."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    base = _fbm(size, size, base_freq=10, octaves=4, seed=seed)
    # Embossed floral/scroll geometric medallion pattern
    sx = np.sin(x * math.pi * 8.0)
    sy = np.sin(y * math.pi * 8.0)
    scroll = np.abs(np.sin((x * 4.0 + sy * 0.35) * math.pi) * np.cos((y * 4.0 + sx * 0.35) * math.pi))
    scroll = np.power(scroll, 0.65)
    # Raised panel border bead
    bx = np.minimum(x, 1.0 - x)
    by = np.minimum(y, 1.0 - y)
    edge = np.minimum(bx, by)
    bead = ((edge > 0.04) & (edge < 0.075)).astype(np.float32) * 0.85
    h_field = np.clip(0.25 * base + 0.55 * scroll + bead, 0.0, 1.0)

    # Dark antique patina in recesses, bright burnished gold-brass on raised relief!
    c_patina = np.array([0.42, 0.31, 0.11], dtype=np.float32)
    c_gold = np.array([0.92, 0.74, 0.30], dtype=np.float32)
    rgb = c_patina[None, None, :] * (1.0 - h_field[:, :, None]) + c_gold[None, None, :] * h_field[:, :, None]

    albedo = _make_blender_image(name, rgb)
    normal = _height_to_normal_image(name + "_NRM", h_field, strength=4.2)
    rough = _rough_to_image(name + "_RGH", 0.34 - 0.18 * h_field)
    return {"albedo": albedo, "normal": normal, "rough": rough}


def _make_marble_pbr(name, size=512, seed=41):
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    warp = _fbm(size, size, base_freq=5, octaves=5, seed=seed)
    veins = np.abs(np.sin((x * 3.5 + y * 2.2 + warp * 4.8) * math.pi))
    veins = np.power(veins, 0.24)
    c_vein = np.array([0.44, 0.47, 0.50], dtype=np.float32)
    c_base = np.array([0.92, 0.90, 0.86], dtype=np.float32)
    rgb = c_vein[None, None, :] * (1.0 - veins[:, :, None]) + c_base[None, None, :] * veins[:, :, None]

    albedo = _make_blender_image(name, rgb)
    normal = _height_to_normal_image(name + "_NRM", veins, strength=0.6)
    rough = _rough_to_image(name + "_RGH", 0.12 + 0.08 * (1.0 - veins))
    return {"albedo": albedo, "normal": normal, "rough": rough}


def _make_woven_ribbon_pbr(name, size=512):
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    wx = 0.5 + 0.5 * np.sin(x * 180.0 * math.pi)
    wy = 0.5 + 0.5 * np.sin(y * 180.0 * math.pi)
    weave = np.clip(0.45 * wx + 0.45 * wy + 0.15 * _fbm(size, size, 16, 3, seed=61), 0.0, 1.0)
    c0 = np.array([0.025, 0.028, 0.036], dtype=np.float32)
    c1 = np.array([0.12, 0.13, 0.155], dtype=np.float32)
    rgb = c0[None, None, :] * (1.0 - weave[:, :, None]) + c1[None, None, :] * weave[:, :, None]
    red_band = (y < 0.28).astype(np.float32)
    rgb = rgb * (1.0 - 0.72 * red_band[:, :, None]) + np.array([0.46, 0.06, 0.05], dtype=np.float32) * (0.72 * red_band[:, :, None])
    albedo = _make_blender_image(name, rgb)
    normal = _height_to_normal_image(name + "_NRM", weave, strength=3.4)
    return {"albedo": albedo, "normal": normal, "rough": None}


def _make_receipt_paper_pbr(name, size=1024):
    if HAS_PIL:
        img = Image.new("RGB", (size, size), (242, 235, 218))
        draw = ImageDraw.Draw(img)
        f_hdr = _load_serif_font(56)
        f_row = _load_serif_font(44)
        f_tot = _load_serif_font(52)
        draw.text((130, 55), "@always_animate", fill=(28, 30, 38), font=f_hdr)
        draw.line((70, 138, size - 70, 138), fill=(40, 42, 50), width=5)
        rows = [
            ("CASH SALE", "$5.00"),
            ("LEDGER #04", "$5.00"),
            ("REGISTER", "PAID"),
            ("CASH SALE", "$5.00"),
            ("SUBTOTAL", "$10.00"),
        ]
        y_pos = 180
        for lhs, rhs in rows:
            draw.text((85, y_pos), lhs, fill=(32, 34, 42), font=f_row)
            draw.text((685, y_pos), rhs, fill=(32, 34, 42), font=f_row)
            y_pos += 108
        draw.line((70, y_pos + 10, size - 70, y_pos + 10), fill=(40, 42, 50), width=5)
        draw.text((85, y_pos + 45), "TOTAL", fill=(18, 20, 26), font=f_tot)
        draw.text((645, y_pos + 45), "$5.00", fill=(165, 26, 22), font=f_tot)
        draw.text((235, y_pos + 145), "THANK YOU", fill=(36, 38, 46), font=f_row)
        albedo = _pil_to_blender_image(name, img)
        return {"albedo": albedo, "normal": None, "rough": None}

    # Pure-NumPy fallback
    s = 512
    y, x = np.mgrid[0:s, 0:s].astype(np.float32) / s
    paper = _fbm(s, s, base_freq=14, octaves=3, seed=81)
    rgb = np.zeros((s, s, 3), dtype=np.float32)
    rgb[:, :, 0] = 0.94 - 0.04 * paper
    rgb[:, :, 1] = 0.91 - 0.04 * paper
    rgb[:, :, 2] = 0.84 - 0.05 * paper
    row_band = (np.abs((y * 14.0) % 1.0 - 0.5) < 0.11).astype(np.float32)
    left_txt = ((x > 0.10) & (x < 0.52) & (row_band > 0.5)).astype(np.float32)
    right_amt = ((x > 0.66) & (x < 0.88) & (row_band > 0.5)).astype(np.float32)
    char_gap = (np.sin(x * 110.0) > -0.35).astype(np.float32)
    ink = np.clip((left_txt + right_amt) * char_gap, 0.0, 1.0)
    rgb = rgb * (1.0 - 0.82 * ink[:, :, None]) + np.array([0.08, 0.09, 0.12], dtype=np.float32) * (0.82 * ink[:, :, None])
    return {"albedo": _make_blender_image(name, rgb), "normal": None, "rough": None}


def _make_price_flag_pbr(name, size=1024):
    """Crisp vintage Victorian antique enamel price flag showing bold serif '$5'."""
    if HAS_PIL:
        img = Image.new("RGB", (size, size), (14, 34, 30))
        draw = ImageDraw.Draw(img)
        # Double gold-brass filigree border & corner rosettes
        draw.rectangle((18, 18, size - 18, size - 18), outline=(224, 180, 74), width=26)
        draw.rectangle((66, 66, size - 66, size - 66), outline=(212, 168, 66), width=10)
        for cx, cy in [(66, 66), (size - 66, 66), (66, size - 66), (size - 66, size - 66)]:
            draw.ellipse((cx - 24, cy - 24, cx + 24, cy + 24), fill=(230, 188, 82))
        font = _load_serif_font(510)
        text = "$5"
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        tx = (size - tw) // 2 - bbox[0]
        ty = (size - th) // 2 - bbox[1] - 12
        # Subtle drop shadow + crisp warm cream-ivory serif lettering
        draw.text((tx + 12, ty + 14), text, fill=(6, 12, 10), font=font)
        draw.text((tx, ty), text, fill=(250, 242, 218), font=font)
        return {"albedo": _pil_to_blender_image(name, img), "normal": None, "rough": None}

    s = 512
    y, x = np.mgrid[0:s, 0:s].astype(np.float32) / s
    rgb = np.zeros((s, s, 3), dtype=np.float32)
    rgb[:, :, 0] = 0.05
    rgb[:, :, 1] = 0.12
    rgb[:, :, 2] = 0.11
    return {"albedo": _make_blender_image(name, rgb), "normal": None, "rough": None}


def _make_hero_keycap5_pbr(name, size=512):
    """Warm ivory vintage cash-register keycap face with recessed gold ring & crisp serif '$5'."""
    if HAS_PIL:
        img = Image.new("RGB", (size, size), (242, 233, 208))
        draw = ImageDraw.Draw(img)
        draw.ellipse((34, 34, size - 34, size - 34), outline=(206, 162, 62), width=16)
        draw.ellipse((58, 58, size - 58, size - 58), outline=(145, 118, 56), width=5)
        font = _load_serif_font(215)
        text = "$5"
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        tx = (size - tw) // 2 - bbox[0]
        ty = (size - th) // 2 - bbox[1] - 6
        draw.text((tx, ty), text, fill=(24, 22, 20), font=font)
        return {"albedo": _pil_to_blender_image(name, img), "normal": None, "rough": None}

    return _make_metal_pbr(name, (0.86, 0.81, 0.69), (0.96, 0.93, 0.84), base_rough=0.20, size=512, seed=45, brushed=False, strength=0.6)


def _make_denom_flag_pbr(name, label="$5", bg_rgb=(16, 46, 42), size=512):
    """Crisp serif vintage price flag with double gold filigree border for any denomination."""
    if HAS_PIL:
        im = Image.new("RGB", (size, size), bg_rgb)
        dr = ImageDraw.Draw(im)
        m1 = int(size * 0.045)
        m2 = int(size * 0.095)
        dr.rectangle([m1, m1, size - m1, size - m1], outline=(228, 186, 74), width=max(4, size // 56))
        dr.rectangle([m2, m2, size - m2, size - m2], outline=(196, 152, 52), width=max(2, size // 128))
        r = max(5, size // 42)
        for cx in (m2, size - m2):
            for cy in (m2, size - m2):
                dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(238, 198, 86))
        fsize = int(size * (0.44 if len(label) <= 2 else (0.35 if len(label) <= 3 else 0.22)))
        f_big = _load_serif_font(fsize)
        bb = dr.textbbox((0, 0), label, font=f_big)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (size - tw) // 2 - bb[0]
        ty = (size - th) // 2 - bb[1]
        dr.text((tx + 3, ty + 3), label, fill=(8, 18, 16), font=f_big)
        dr.text((tx, ty), label, fill=(252, 246, 224), font=f_big)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        rgb = np.flipud(arr)
        return {"albedo": _make_blender_image(name, rgb), "normal": None, "rough": None}
    return _make_price_flag_pbr(name, size=size)


def _make_denom_keycap_pbr(name, label="$5", ivory=True, size=256):
    """Vintage ivory or teal-enamel keycap face with gold ring & crisp serif denomination."""
    if HAS_PIL:
        bg = (242, 234, 210) if ivory else (18, 92, 102)
        fg = (24, 20, 16) if ivory else (248, 242, 222)
        ring = (212, 168, 56)
        im = Image.new("RGB", (size, size), bg)
        dr = ImageDraw.Draw(im)
        pad = int(size * 0.08)
        dr.ellipse([pad, pad, size - pad, size - pad], outline=ring, width=max(4, size // 32))
        fsize = int(size * (0.44 if len(label) <= 2 else (0.34 if len(label) <= 3 else 0.21)))
        f_big = _load_serif_font(fsize)
        bb = dr.textbbox((0, 0), label, font=f_big)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        dr.text(((size - tw) // 2 - bb[0], (size - th) // 2 - bb[1]), label, fill=fg, font=f_big)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        rgb = np.flipud(arr)
        return {"albedo": _make_blender_image(name, rgb), "normal": None, "rough": None}
    return _make_hero_keycap5_pbr(name, size=size)


def _make_national_plaque_pbr(name, size=512):
    """Embossed Victorian brass 'NATIONAL' crown nameplate for Beat 12 housing."""
    if HAS_PIL:
        im = Image.new("RGB", (size, size // 2), (24, 20, 14))
        dr = ImageDraw.Draw(im)
        w, h = size, size // 2
        dr.rectangle([10, 10, w - 10, h - 10], outline=(232, 188, 72), width=7)
        dr.rectangle([22, 22, w - 22, h - 22], outline=(188, 146, 48), width=3)
        f_main = _load_serif_font(74)
        f_sub = _load_serif_font(28)
        txt = "NATIONAL"
        bb = dr.textbbox((0, 0), txt, font=f_main)
        dr.text(((w - (bb[2] - bb[0])) // 2 - bb[0], 48), txt, fill=(246, 212, 108), font=f_main)
        sub = "@always_animate"
        bb2 = dr.textbbox((0, 0), sub, font=f_sub)
        dr.text(((w - (bb2[2] - bb2[0])) // 2 - bb2[0], 158), sub, fill=(214, 178, 86), font=f_sub)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        rgb = np.flipud(arr)
        gray = rgb.mean(axis=2)
        return {
            "albedo": _make_blender_image(name, rgb),
            "normal": _height_to_normal_image(name + "_NRM", gray, strength=1.4),
            "rough": None,
        }
    return _make_brass_relief_pbr(name, size=size)


def _make_drawer_plaque_pbr(name, size=512):
    """Diegetic engraved antique brass escutcheon plate with @always_animate."""
    if HAS_PIL:
        w, h = size, size // 3
        im = Image.new("RGB", (w, h), (196, 152, 54))
        dr = ImageDraw.Draw(im)
        dr.rectangle([6, 6, w - 6, h - 6], outline=(112, 82, 24), width=5)
        dr.rectangle([14, 14, w - 14, h - 14], outline=(238, 202, 102), width=2)
        f_txt = _load_serif_font(42)
        txt = "@always_animate"
        bb = dr.textbbox((0, 0), txt, font=f_txt)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (w - tw) // 2 - bb[0]
        ty = (h - th) // 2 - bb[1]
        # Subtle recessed shadow + highlight for stamped brass relief
        dr.text((tx + 2, ty + 2), txt, fill=(244, 212, 118), font=f_txt)
        dr.text((tx, ty), txt, fill=(64, 44, 12), font=f_txt)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        rgb = np.flipud(arr)
        gray = rgb.mean(axis=2)
        return {
            "albedo": _make_blender_image(name, rgb),
            "normal": _height_to_normal_image(name + "_NRM", gray, strength=1.2),
            "rough": _rough_to_image(name + "_RGH", 0.20 + (1.0 - gray) * 0.14),
        }
    return _make_brass_relief_pbr(name, size=size)


def _make_dollar_bill_pbr(name, size=512):
    """Vintage engraved greenback banknote texture for cash drawer bill stacks."""
    if HAS_PIL:
        im = Image.new("RGB", (size, size // 2), (204, 216, 186))
        dr = ImageDraw.Draw(im)
        w, h = size, size // 2
        dr.rectangle([12, 12, w - 12, h - 12], outline=(42, 86, 52), width=10)
        dr.rectangle([28, 28, w - 28, h - 28], outline=(56, 108, 66), width=3)
        # Center portrait medallion
        dr.ellipse([w // 2 - 58, h // 2 - 68, w // 2 + 58, h // 2 + 68], fill=(176, 194, 160), outline=(42, 86, 52), width=5)
        f_num = _load_serif_font(44)
        f_sm = _load_serif_font(22)
        for cx, cy in ((54, 38), (w - 92, 38), (54, h - 88), (w - 92, h - 88)):
            dr.text((cx, cy), "5", fill=(36, 78, 46), font=f_num)
        dr.text((w // 2 - 18, h // 2 - 24), "$5", fill=(36, 78, 46), font=f_num)
        dr.text((w // 2 - 120, 34), "FIVE DOLLARS", fill=(42, 86, 52), font=f_sm)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        rgb = np.flipud(arr)
        return {"albedo": _make_blender_image(name, rgb), "normal": None, "rough": None}
    return _make_plaster_pbr(name, (0.45, 0.56, 0.42), (0.72, 0.80, 0.66), size=size)


def _make_patent_frame_pbr(name, size=512):
    """Framed 1884 Cash Register technical blueprint patent poster for studio background."""
    if HAS_PIL:
        im = Image.new("RGB", (size, size), (22, 52, 74))
        dr = ImageDraw.Draw(im)
        # Technical blueprint grid
        for g in range(0, size, 32):
            dr.line([(g, 0), (g, size)], fill=(32, 72, 98), width=1)
            dr.line([(0, g), (size, g)], fill=(32, 72, 98), width=1)
        dr.rectangle([18, 18, size - 18, size - 18], outline=(215, 235, 248), width=4)
        dr.rectangle([28, 28, size - 28, size - 28], outline=(160, 200, 224), width=2)
        # Mechanical gear & register schematic drawing
        cx, cy = size // 2, size // 2 + 12
        dr.ellipse([cx - 110, cy - 110, cx + 110, cy + 110], outline=(228, 244, 255), width=4)
        dr.ellipse([cx - 72, cy - 72, cx + 72, cy + 72], outline=(190, 222, 242), width=3)
        dr.ellipse([cx - 24, cy - 24, cx + 24, cy + 24], outline=(228, 244, 255), width=3)
        for a in range(0, 360, 30):
            rad = math.radians(a)
            x0, y0 = cx + int(106 * math.cos(rad)), cy + int(106 * math.sin(rad))
            x1, y1 = cx + int(132 * math.cos(rad)), cy + int(132 * math.sin(rad))
            dr.line([(x0, y0), (x1, y1)], fill=(228, 244, 255), width=5)
        dr.rectangle([90, size - 118, size - 90, size - 54], outline=(215, 235, 248), width=3)
        f_t = _load_serif_font(30)
        f_s = _load_serif_font(18)
        dr.text((78, 44), "U.S. PATENT NO. 271,363", fill=(235, 246, 255), font=f_t)
        dr.text((112, 82), "@always_animate • EST. 1884", fill=(185, 218, 238), font=f_s)
        dr.text((134, size - 98), "FIG. 1 — ESCAPEMENT & BELL", fill=(220, 238, 250), font=f_s)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        rgb = np.flipud(arr)
        return {"albedo": _make_blender_image(name, rgb), "normal": None, "rough": None}
    return _make_blueprint_chart_tex(name, size=size)


def _make_wheel_digits_pbr(name, size=1024):
    """Engraved brass adding-wheel perimeter band with crisp 0-9 serif numerals & ticks."""
    if HAS_PIL:
        img = Image.new("RGB", (size, size), (208, 166, 68))
        draw = ImageDraw.Draw(img)
        font = _load_serif_font(86)
        # Draw 4 repeating rows so box-projection UVs always catch crisp digits!
        for row_y in (90, 340, 590, 840):
            draw.line((0, row_y - 26, size, row_y - 26), fill=(62, 46, 18), width=5)
            draw.line((0, row_y + 112, size, row_y + 112), fill=(62, 46, 18), width=5)
            for d in range(10):
                cx = int((d + 0.5) * (size / 10.0))
                draw.line((int(d * size / 10.0), row_y - 24, int(d * size / 10.0), row_y + 110), fill=(48, 36, 16), width=4)
                txt = str(d)
                bbox = draw.textbbox((0, 0), txt, font=font)
                tw = bbox[2] - bbox[0]
                draw.text((cx - tw // 2, row_y - 6), txt, fill=(22, 16, 10), font=font)
        albedo = _pil_to_blender_image(name, img)
        return {"albedo": albedo, "normal": None, "rough": None}

    s = 512
    y, x = np.mgrid[0:s, 0:s].astype(np.float32) / s
    base = _fbm(s, s, base_freq=10, octaves=3, seed=95)
    rgb = np.zeros((s, s, 3), dtype=np.float32)
    rgb[:, :, 0] = 0.78 + 0.12 * base
    rgb[:, :, 1] = 0.62 + 0.10 * base
    rgb[:, :, 2] = 0.26 + 0.07 * base
    ticks = (np.abs((x * 10.0) % 1.0 - 0.5) > 0.45).astype(np.float32)
    rgb = rgb * (1.0 - 0.82 * ticks[:, :, None]) + np.array([0.07, 0.05, 0.03], dtype=np.float32) * (0.82 * ticks[:, :, None])
    return {"albedo": _make_blender_image(name, rgb), "normal": None, "rough": None}


def _make_plaster_pbr(name, c_dark, c_light, size=512, seed=31):
    n1 = _fbm(size, size, base_freq=6, octaves=5, seed=seed)
    n2 = _fbm(size, size, base_freq=28, octaves=3, seed=seed + 55)
    pat = np.clip(0.65 * n1 + 0.35 * n2, 0.0, 1.0)
    c0 = np.array(c_dark, dtype=np.float32)
    c1 = np.array(c_light, dtype=np.float32)
    rgb = c0[None, None, :] * (1.0 - pat[:, :, None]) + c1[None, None, :] * pat[:, :, None]
    return {"albedo": _make_blender_image(name, rgb), "normal": _height_to_normal_image(name + "_NRM", pat, strength=1.2), "rough": None}


def _make_marble_tex(name, size=512, seed=41):
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    warp = _fbm(size, size, base_freq=5, octaves=5, seed=seed)
    veins = np.abs(np.sin((x * 3.5 + y * 2.2 + warp * 4.5) * math.pi))
    veins = np.power(veins, 0.25)
    c_vein = np.array([0.48, 0.50, 0.52], dtype=np.float32)
    c_base = np.array([0.90, 0.88, 0.84], dtype=np.float32)
    rgb = c_vein[None, None, :] * (1.0 - veins[:, :, None]) + c_base[None, None, :] * veins[:, :, None]
    return _make_blender_image(name, rgb)


def _make_woven_ribbon_tex(name, size=512):
    """Woven carbon-cloth ink ribbon texture (inspired by Zack D. Films macro ribbon)."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    wx = 0.5 + 0.5 * np.sin(x * 160.0 * math.pi)
    wy = 0.5 + 0.5 * np.sin(y * 160.0 * math.pi)
    weave = np.clip(0.45 * wx + 0.45 * wy + 0.15 * _fbm(size, size, 16, 3, seed=61), 0.0, 1.0)
    c0 = np.array([0.025, 0.028, 0.036], dtype=np.float32)
    c1 = np.array([0.11, 0.12, 0.145], dtype=np.float32)
    rgb = c0[None, None, :] * (1.0 - weave[:, :, None]) + c1[None, None, :] * weave[:, :, None]
    # Classic vintage red bottom stripe along lower 25% of ribbon
    red_band = (y < 0.28).astype(np.float32)
    rgb = rgb * (1.0 - 0.72 * red_band[:, :, None]) + np.array([0.42, 0.06, 0.05], dtype=np.float32) * (0.72 * red_band[:, :, None])
    return _make_blender_image(name, rgb)


def _make_receipt_paper_tex(name, size=512):
    """Crisp printed receipt roll paper with stamped ledger rows."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    paper = _fbm(size, size, base_freq=14, octaves=3, seed=81)
    rgb = np.zeros((size, size, 3), dtype=np.float32)
    rgb[:, :, 0] = 0.94 - 0.04 * paper
    rgb[:, :, 1] = 0.91 - 0.04 * paper
    rgb[:, :, 2] = 0.84 - 0.05 * paper
    # Printed dark ledger lines & price blocks
    row_band = (np.abs((y * 14.0) % 1.0 - 0.5) < 0.11).astype(np.float32)
    left_txt = ((x > 0.10) & (x < 0.52) & (row_band > 0.5)).astype(np.float32)
    right_amt = ((x > 0.66) & (x < 0.88) & (row_band > 0.5)).astype(np.float32)
    # Dashed break per character
    char_gap = (np.sin(x * 110.0) > -0.35).astype(np.float32)
    ink = np.clip((left_txt + right_amt) * char_gap, 0.0, 1.0)
    # Divider line near top
    div = ((np.abs(y - 0.82) < 0.008) & (x > 0.08) & (x < 0.92)).astype(np.float32)
    ink = np.clip(ink + div, 0.0, 1.0)
    rgb = rgb * (1.0 - 0.82 * ink[:, :, None]) + np.array([0.08, 0.09, 0.12], dtype=np.float32) * (0.82 * ink[:, :, None])
    return _make_blender_image(name, rgb)


def _make_price_flag_tex(name, size=512):
    """Vintage antique brass-bordered enamel price flag showing bold '$5'."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    pat = _fbm(size, size, base_freq=10, octaves=3, seed=91)
    # Deep forest-charcoal enamel plate
    rgb = np.zeros((size, size, 3), dtype=np.float32)
    rgb[:, :, 0] = 0.05 + 0.03 * pat
    rgb[:, :, 1] = 0.11 + 0.04 * pat
    rgb[:, :, 2] = 0.10 + 0.03 * pat

    # Brass decorative border
    border = (
        (x < 0.06) | (x > 0.94) | (y < 0.08) | (y > 0.92)
        | ((x > 0.09) & (x < 0.11) & (y > 0.11) & (y < 0.89))
        | ((x > 0.89) & (x < 0.91) & (y > 0.11) & (y < 0.89))
        | ((y > 0.11) & (y < 0.13) & (x > 0.09) & (x < 0.91))
        | ((y > 0.87) & (y < 0.89) & (x > 0.09) & (x < 0.91))
    ).astype(np.float32)
    rgb = rgb * (1.0 - border[:, :, None]) + np.array([0.85, 0.68, 0.28], dtype=np.float32) * border[:, :, None]

    # Crisp '$' symbol on left (x in 0.22..0.44)
    s_bar = ((np.abs(x - 0.33) < 0.022) & (y > 0.22) & (y < 0.78)).astype(np.float32)
    s_top = ((x > 0.23) & (x < 0.43) & (y > 0.65) & (y < 0.72)).astype(np.float32)
    s_mid = ((x > 0.23) & (x < 0.43) & (y > 0.47) & (y < 0.53)).astype(np.float32)
    s_bot = ((x > 0.23) & (x < 0.43) & (y > 0.28) & (y < 0.35)).astype(np.float32)
    s_ul = ((x > 0.23) & (x < 0.29) & (y > 0.47) & (y < 0.72)).astype(np.float32)
    s_lr = ((x > 0.37) & (x < 0.43) & (y > 0.28) & (y < 0.53)).astype(np.float32)

    # Crisp '5' numeral on right (x in 0.52..0.78)
    n_top = ((x > 0.52) & (x < 0.78) & (y > 0.68) & (y < 0.76)).astype(np.float32)
    n_ul = ((x > 0.52) & (x < 0.59) & (y > 0.48) & (y < 0.76)).astype(np.float32)
    n_mid = ((x > 0.52) & (x < 0.78) & (y > 0.47) & (y < 0.55)).astype(np.float32)
    n_lr = ((x > 0.71) & (x < 0.78) & (y > 0.24) & (y < 0.55)).astype(np.float32)
    n_bot = ((x > 0.52) & (x < 0.78) & (y > 0.24) & (y < 0.32)).astype(np.float32)

    glyph = np.clip(s_bar + s_top + s_mid + s_bot + s_ul + s_lr + n_top + n_ul + n_mid + n_lr + n_bot, 0.0, 1.0)
    rgb = rgb * (1.0 - glyph[:, :, None]) + np.array([0.97, 0.94, 0.84], dtype=np.float32) * glyph[:, :, None]
    return _make_blender_image(name, rgb)


def _make_wheel_digits_tex(name, size=512):
    """Engraved brass adding-wheel perimeter band with 10 crisp division ticks."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    base = _fbm(size, size, base_freq=10, octaves=3, seed=95)
    rgb = np.zeros((size, size, 3), dtype=np.float32)
    rgb[:, :, 0] = 0.78 + 0.12 * base
    rgb[:, :, 1] = 0.62 + 0.10 * base
    rgb[:, :, 2] = 0.26 + 0.07 * base
    # 10 dark engraved tick grooves & numeral blocks
    ticks = (np.abs((x * 10.0) % 1.0 - 0.5) > 0.45).astype(np.float32)
    center_band = ((y > 0.28) & (y < 0.72) & (np.abs((x * 10.0) % 1.0 - 0.5) < 0.18)).astype(np.float32)
    ink = np.clip(ticks + 0.85 * center_band, 0.0, 1.0)
    rgb = rgb * (1.0 - 0.82 * ink[:, :, None]) + np.array([0.07, 0.05, 0.03], dtype=np.float32) * (0.82 * ink[:, :, None])
    return _make_blender_image(name, rgb)


def _make_blueprint_chart_tex(name, size=512):
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    paper = _fbm(size, size, base_freq=10, octaves=4, seed=1895)
    bg = np.zeros((size, size, 3), dtype=np.float32)
    bg[:, :, 0] = 0.07 + 0.04 * paper
    bg[:, :, 1] = 0.14 + 0.05 * paper
    bg[:, :, 2] = 0.24 + 0.07 * paper
    gx = (np.abs((x * 24.0) % 1.0 - 0.5) > 0.47).astype(np.float32)
    gy = (np.abs((y * 24.0) % 1.0 - 0.5) > 0.47).astype(np.float32)
    bg += np.clip(gx + gy, 0.0, 1.0)[:, :, None] * 0.22 * np.array([0.45, 0.72, 0.95], dtype=np.float32)
    return {"albedo": _make_blender_image(name, bg), "normal": None, "rough": None}


def _make_dial_face_tex(name, size=512):
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size
    dx = x - 0.5
    dy = y - 0.5
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    rgb = np.ones((size, size, 3), dtype=np.float32) * np.array([0.93, 0.89, 0.79], dtype=np.float32)
    ring = (np.abs(r - 0.42) < 0.015).astype(np.float32)
    ticks = ((r > 0.30) & (r < 0.41) & (np.abs(np.sin(ang * 12.0)) < 0.06)).astype(np.float32)
    ink = np.clip(ring + ticks, 0.0, 1.0)
    rgb = rgb * (1.0 - ink[:, :, None]) + np.array([0.08, 0.07, 0.06], dtype=np.float32) * ink[:, :, None]
    return {"albedo": _make_blender_image(name, rgb), "normal": None, "rough": None}


def build_pbr_texture_bank():
    return {
        "walnut": _make_wood_pbr("Tex_Walnut", (0.075, 0.042, 0.022), (0.165, 0.095, 0.052), base_rough=0.38, seed=11, ring_scale=14.0, plank_seams=True),
        "mahogany": _make_wood_pbr("Tex_Mahogany", (0.16, 0.04, 0.025), (0.36, 0.11, 0.065), base_rough=0.24, seed=12, ring_scale=26.0),
        "oak": _make_wood_pbr("Tex_Oak", (0.25, 0.15, 0.068), (0.44, 0.29, 0.145), base_rough=0.34, seed=13, ring_scale=22.0, plank_seams=False),
        "wainscot": _make_wood_pbr("Tex_Wainscot", (0.032, 0.125, 0.155), (0.068, 0.195, 0.228), base_rough=0.66, seed=14, painted_bead=True),
        "brass": _make_metal_pbr("Tex_Brass", (0.64, 0.47, 0.16), (0.94, 0.78, 0.34), base_rough=0.22, seed=21, brushed=True, strength=1.6),
        "brass_bright": _make_metal_pbr("Tex_BrassBright", (0.80, 0.64, 0.22), (0.99, 0.87, 0.44), base_rough=0.14, seed=28, brushed=True, strength=1.1),
        "brass_relief": _make_brass_relief_pbr("Tex_BrassRelief", size=512, seed=29),
        "copper": _make_stamped_coin_pbr("Tex_Copper", (148, 66, 34), (236, 134, 78), denom="5¢", base_rough=0.22, size=256),
        "steel": _make_metal_pbr("Tex_Steel", (0.52, 0.56, 0.62), (0.88, 0.91, 0.95), base_rough=0.22, seed=23, brushed=True, strength=2.2),
        "cast_iron": _make_metal_pbr("Tex_CastIron", (0.08, 0.09, 0.11), (0.22, 0.23, 0.26), base_rough=0.44, seed=24, brushed=False, strength=2.8),
        "gold_coin": _make_stamped_coin_pbr("Tex_GoldCoin", (184, 134, 30), (255, 224, 108), denom="$5", base_rough=0.15, size=256),
        "silver_coin": _make_stamped_coin_pbr("Tex_SilverCoin", (156, 166, 178), (242, 248, 255), denom="25¢", base_rough=0.16, size=256),
        "ebonite": _make_metal_pbr("Tex_Ebonite", (0.03, 0.03, 0.035), (0.10, 0.10, 0.11), base_rough=0.20, seed=27, brushed=False),
        "teal_enamel": _make_metal_pbr("Tex_TealEnamel", (0.04, 0.28, 0.34), (0.12, 0.49, 0.55), base_rough=0.15, seed=44, brushed=False, strength=0.6),
        "ivory_keycap": _make_metal_pbr("Tex_IvoryKeycap", (0.86, 0.81, 0.69), (0.96, 0.93, 0.84), base_rough=0.18, seed=45, brushed=False, strength=0.4),
        "hero_keycap_5": _make_hero_keycap5_pbr("Tex_HeroKeycap5", size=512),
        "marble": _make_marble_pbr("Tex_Marble", size=512, seed=41),
        "ink_ribbon": _make_woven_ribbon_pbr("Tex_InkRibbon", size=512),
        "receipt_paper": _make_receipt_paper_pbr("Tex_ReceiptPaper", size=1024),
        "price_flag_5": _make_price_flag_pbr("Tex_PriceFlag5", size=1024),
        "wheel_digits": _make_wheel_digits_pbr("Tex_WheelDigits", size=1024),
        "plaster": _make_plaster_pbr("Tex_Plaster", (0.34, 0.32, 0.28), (0.58, 0.54, 0.47), seed=31),
        "cardboard": _make_plaster_pbr("Tex_Cardboard", (0.16, 0.12, 0.09), (0.28, 0.22, 0.17), seed=32),
        "ceramic": _make_plaster_pbr("Tex_Ceramic", (0.78, 0.76, 0.72), (0.94, 0.92, 0.88), seed=33),
        "enamel_green": _make_plaster_pbr("Tex_EnamelGreen", (0.04, 0.24, 0.12), (0.12, 0.44, 0.24), seed=34),
        "leather_red": _make_plaster_pbr("Tex_LeatherRed", (0.24, 0.04, 0.04), (0.44, 0.10, 0.09), seed=35),
        "leather_navy": _make_plaster_pbr("Tex_LeatherNavy", (0.05, 0.08, 0.18), (0.12, 0.18, 0.34), seed=36),
        "cork": _make_plaster_pbr("Tex_Cork", (0.36, 0.24, 0.13), (0.56, 0.40, 0.24), seed=37),
        "blueprint": _make_blueprint_chart_tex("Tex_BlueprintChart", size=512),
        "dial": _make_dial_face_tex("Tex_DialFace", size=512),
        "flag_5c": _make_denom_flag_pbr("Tex_Flag_5c", "5¢", bg_rgb=(20, 56, 62), size=512),
        "flag_25c": _make_denom_flag_pbr("Tex_Flag_25c", "25¢", bg_rgb=(20, 56, 62), size=512),
        "flag_1d": _make_denom_flag_pbr("Tex_Flag_1d", "$1", bg_rgb=(20, 56, 62), size=512),
        "flag_2d": _make_denom_flag_pbr("Tex_Flag_2d", "$2", bg_rgb=(20, 56, 62), size=512),
        "flag_10d": _make_denom_flag_pbr("Tex_Flag_10d", "$10", bg_rgb=(20, 56, 62), size=512),
        "key_5c": _make_denom_keycap_pbr("Tex_Key_5c", "5¢", ivory=True, size=256),
        "key_25c": _make_denom_keycap_pbr("Tex_Key_25c", "25¢", ivory=True, size=256),
        "key_1d": _make_denom_keycap_pbr("Tex_Key_1d", "$1", ivory=True, size=256),
        "key_2d": _make_denom_keycap_pbr("Tex_Key_2d", "$2", ivory=True, size=256),
        "key_10d": _make_denom_keycap_pbr("Tex_Key_10d", "$10", ivory=False, size=256),
        "key_nosale": _make_denom_keycap_pbr("Tex_Key_NoSale", "SALE", ivory=False, size=256),
        "national_plaque": _make_national_plaque_pbr("Tex_NationalPlaque", size=512),
        "drawer_plaque": _make_drawer_plaque_pbr("Tex_DrawerPlaque", size=512),
        "dollar_bill": _make_dollar_bill_pbr("Tex_DollarBill", size=512),
        "patent_frame": _make_patent_frame_pbr("Tex_PatentFrame", size=512),
        "stamp_paid": _make_stamp_paid_pbr("Tex_StampPaid", size=512),
    }


def _rewrite_material_for_gltf(mat, tex_bank):
    if not mat or not mat.use_nodes:
        return
    mname = mat.name.lower()

    if any(k in mname for k in ("glass", "cathode", "phosphor", "barium", "spark", "flame", "xray", "bellring", "shockwave")):
        return

    spec = None
    if "blueprint" in mname or "wallchart" in mname:
        spec = ("blueprint", 0.0, 0.78)
    elif "dialface" in mname:
        spec = ("dial", 0.0, 0.40)
    elif "flag_5c" in mname:
        spec = ("flag_5c", 0.18, 0.22)
    elif "flag_25c" in mname:
        spec = ("flag_25c", 0.18, 0.22)
    elif "flag_1d" in mname:
        spec = ("flag_1d", 0.18, 0.22)
    elif "flag_2d" in mname:
        spec = ("flag_2d", 0.18, 0.22)
    elif "flag_10d" in mname:
        spec = ("flag_10d", 0.18, 0.22)
    elif "priceflag" in mname:
        spec = ("price_flag_5", 0.18, 0.22)
    elif "keycap_5c" in mname:
        spec = ("key_5c", 0.02, 0.18)
    elif "keycap_25c" in mname:
        spec = ("key_25c", 0.02, 0.18)
    elif "keycap_1d" in mname:
        spec = ("key_1d", 0.02, 0.18)
    elif "keycap_2d" in mname:
        spec = ("key_2d", 0.02, 0.18)
    elif "keycap_10d" in mname:
        spec = ("key_10d", 0.15, 0.18)
    elif "keycap_nosale" in mname:
        spec = ("key_nosale", 0.15, 0.18)
    elif "drawerplaque" in mname:
        spec = ("drawer_plaque", 0.92, 0.22)
    elif "nationalplaque" in mname:
        spec = ("national_plaque", 0.88, 0.22)
    elif "dollarbill" in mname:
        spec = ("dollar_bill", 0.0, 0.78)
    elif "stamppaid" in mname:
        spec = ("stamp_paid", 0.0, 0.78)
    elif "patentframe" in mname:
        spec = ("patent_frame", 0.0, 0.65)
    elif "__never_match__" in mname:
        spec = ("price_flag_5", 0.18, 0.22)
    elif "herokeycap5" in mname:
        spec = ("hero_keycap_5", 0.02, 0.18)
    elif "wheeldigit" in mname:
        spec = ("wheel_digits", 0.86, 0.24)
    elif "receipt" in mname:
        spec = ("receipt_paper", 0.0, 0.78)
    elif "inkribbon" in mname:
        spec = ("ink_ribbon", 0.05, 0.72)
    elif "marble" in mname:
        spec = ("marble", 0.0, 0.14)
    elif "tealenamel" in mname:
        spec = ("teal_enamel", 0.22, 0.16)
    elif "ivorykey" in mname:
        spec = ("ivory_keycap", 0.02, 0.20)
    elif "goldcoin" in mname:
        spec = ("gold_coin", 0.96, 0.15)
    elif "silvercoin" in mname:
        spec = ("silver_coin", 0.96, 0.17)
    elif "walnut" in mname:
        spec = ("walnut", 0.0, 0.30)
    elif "mahogany" in mname:
        spec = ("mahogany", 0.0, 0.24)
    elif "oakbox" in mname or "oak" in mname:
        spec = ("oak", 0.0, 0.36)
    elif "wainscot" in mname:
        spec = ("wainscot", 0.0, 0.40)
    elif "brassrelief" in mname:
        spec = ("brass_relief", 0.92, 0.24)
    elif "brassbright" in mname or "brass_bright" in mname:
        spec = ("brass_bright", 0.96, 0.14)
    elif "brass" in mname:
        spec = ("brass", 0.92, 0.22)
    elif "copper" in mname:
        spec = ("copper", 0.92, 0.26)
    elif "steel" in mname:
        spec = ("steel", 0.93, 0.22)
    elif "castiron" in mname:
        spec = ("cast_iron", 0.72, 0.42)
    elif "ebonite" in mname:
        spec = ("ebonite", 0.10, 0.20)
    elif "plaster" in mname:
        spec = ("plaster", 0.0, 0.78)
    elif "cardboard" in mname:
        spec = ("cardboard", 0.0, 0.85)
    elif "ceramic" in mname:
        spec = ("ceramic", 0.0, 0.22)
    elif "enamelgreen" in mname:
        spec = ("enamel_green", 0.25, 0.16)
    elif "leatherred" in mname:
        spec = ("leather_red", 0.0, 0.52)
    elif "leathernavy" in mname:
        spec = ("leather_navy", 0.0, 0.52)
    elif "cork" in mname:
        spec = ("cork", 0.0, 0.82)
    elif "radiographshadow" in mname:
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (0.01, 0.04, 0.02, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.92
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return

    if not spec:
        return

    tex_key, metallic, roughness = spec
    pbr = tex_bank[tex_key]
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness

    tex_albedo = nt.nodes.new("ShaderNodeTexImage")
    tex_albedo.image = pbr["albedo"]
    nt.links.new(tex_albedo.outputs["Color"], bsdf.inputs["Base Color"])

    if pbr.get("rough") is not None:
        tex_rgh = nt.nodes.new("ShaderNodeTexImage")
        tex_rgh.image = pbr["rough"]
        nt.links.new(tex_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    if pbr.get("normal") is not None:
        tex_nrm = nt.nodes.new("ShaderNodeTexImage")
        tex_nrm.image = pbr["normal"]
        nrm_node = nt.nodes.new("ShaderNodeNormalMap")
        nrm_node.inputs["Strength"].default_value = 0.75
        nt.links.new(tex_nrm.outputs["Color"], nrm_node.inputs["Color"])
        nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def apply_box_uvs_to_mesh(obj):
    """Deterministic box-projection + planar-fit UV unwrap for every mesh."""
    mesh = obj.data
    if not mesh or not hasattr(mesh, "polygons") or len(mesh.polygons) == 0:
        return

    oname = obj.name.lower()
    is_planar_fit = any(k in oname for k in ("blueprint", "wallchart", "dialface", "priceflag", "flag_", "receipt_strip", "keycap", "nameplate", "billstack", "patentframe", "drawer_brassplate", "coin", "tablereceipt", "stampseal"))

    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    uv_layer = mesh.uv_layers.active.data

    verts = mesh.vertices
    if is_planar_fit:
        xs = [v.co.x for v in verts]
        ys = [v.co.y for v in verts]
        zs = [v.co.z for v in verts]
        rx = max(1e-4, max(xs) - min(xs))
        ry = max(1e-4, max(ys) - min(ys))
        rz = max(1e-4, max(zs) - min(zs))
        min_x, min_y, min_z = min(xs), min(ys), min(zs)
        for poly in mesh.polygons:
            for li in poly.loop_indices:
                co = verts[mesh.loops[li].vertex_index].co
                if "keycap" in oname or "billstack" in oname or "coin" in oname or "tablereceipt" in oname or "stampseal" in oname:
                    uv_layer[li].uv = ((co.x - min_x) / rx, (co.y - min_y) / ry)
                elif ry <= rx and ry <= rz:
                    uv_layer[li].uv = ((co.x - min_x) / rx, (co.z - min_z) / rz)
                elif rx <= ry and rx <= rz:
                    uv_layer[li].uv = ((co.y - min_y) / ry, (co.z - min_z) / rz)
                else:
                    uv_layer[li].uv = ((co.x - min_x) / rx, (co.y - min_y) / ry)
        return

    scale = 2.0
    for poly in mesh.polygons:
        nx, ny, nz = abs(poly.normal.x), abs(poly.normal.y), abs(poly.normal.z)
        for li in poly.loop_indices:
            co = verts[mesh.loops[li].vertex_index].co
            if nz >= nx and nz >= ny:
                uv_layer[li].uv = (co.x * scale, co.y * scale)
            elif ny >= nx and ny >= nz:
                uv_layer[li].uv = (co.x * scale, co.z * scale)
            else:
                uv_layer[li].uv = (co.y * scale, co.z * scale)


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

    frames_data = []
    em_light = bpy.data.objects.get("Practical_EmeraldScreenGlow")
    screen_mat = bpy.data.materials.get("Mat_BariumFluorescent")
    screen_bsdf = screen_mat.node_tree.nodes.get("Principled BSDF") if (screen_mat and screen_mat.use_nodes) else None
    target_obj = bpy.data.objects.get("CineCam_Target")

    for f in range(f_start, f_end + 1):
        scene.frame_set(f)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        cam_eval = cam.evaluated_get(depsgraph)
        mw = cam_eval.matrix_world
        loc = mw.to_translation()

        sensor_w = cam_eval.data.sensor_width
        lens = cam_eval.data.lens
        vfov_rad = 2.0 * math.atan(sensor_w / (2.0 * lens))
        vfov_deg = math.degrees(vfov_rad)

        em_energy = float(em_light.data.energy) if em_light else 35.0
        scr_emit = 2.0
        if screen_bsdf and "Emission Strength" in screen_bsdf.inputs:
            scr_emit = float(screen_bsdf.inputs["Emission Strength"].default_value)

        entry = {
            "f": f,
            "pos": [round(loc.x, 5), round(loc.z, 5), round(-loc.y, 5)],
            "vfov": round(vfov_deg, 3),
            "em_energy": round(em_energy, 2),
            "scr_emit": round(scr_emit, 3),
        }
        if target_obj:
            t_loc = target_obj.evaluated_get(depsgraph).matrix_world.to_translation()
            entry["target"] = [round(t_loc.x, 5), round(t_loc.z, 5), round(-t_loc.y, 5)]
        frames_data.append(entry)

    payload = {
        "frame_start": f_start,
        "frame_end": f_end,
        "fps": fps,
        "width": scene.render.resolution_x,
        "height": scene.render.resolution_y,
        "frames": frames_data,
    }

    hl_path = os.path.join(os.path.dirname(out_track), "beat_highlights.json")
    if os.path.exists(hl_path):
        with open(hl_path, "r", encoding="utf-8") as hfp:
            hl_data = json.load(hfp)
        payload["highlights"] = hl_data.get("highlights", [])
        if "housing_cutaway" in hl_data:
            payload["housing_cutaway"] = hl_data["housing_cutaway"]
        print(f"[GLBExport] Merged {len(payload['highlights'])} active-part highlight beats from {hl_path}")

    with open(out_track, "w", encoding="utf-8") as fp:
        json.dump(payload, fp)
    print(f"[GLBExport] Wrote camera track ({len(frames_data)} frames) -> {out_track}")

    tex_bank = build_pbr_texture_bank()
    for mat in bpy.data.materials:
        _rewrite_material_for_gltf(mat, tex_bank)
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            apply_box_uvs_to_mesh(obj)
    print(f"[GLBExport] Packed {len(tex_bank)} full PBR material sets (albedo+normal+roughness, PIL={HAS_PIL}).")

    scene.frame_set(f_start)
    bpy.ops.export_scene.gltf(
        filepath=out_glb,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_animations=True,
        export_frame_range=True,
        export_frame_step=1,
        export_force_sampling=True,
        export_materials="EXPORT",
        export_image_format="JPEG",
        export_cameras=False,
        export_lights=False,
    )
    size_mb = os.path.getsize(out_glb) / (1024 * 1024)
    print(f"[GLBExport] Exported cinema PBR {out_glb} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
