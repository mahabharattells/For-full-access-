"""
episodes/xray_accidental_invention/build_xray_scene.py
======================================================
Ultra-High-Detail Zero-Human 9:16 3D Blender Scene:
"How X-Rays Were Accidentally Discovered (1895)"

Hero Assets (Multi-Pass bmesh + Bevel/Subsurf + Rivets/Knurling + Fresnel/X-Ray):
  1. 1895 Crookes Vacuum Cathode-Ray Tube on articulated walnut & brass gimbal stand,
     with concave aluminum cathode, angled incandescent tungsten anode, ceramic ribs,
     riveted brass end-caps, knurled binding posts, and animated Black Cardboard /
     X-Ray Cutaway Light-Shield Sleeve.
  2. Ruhmkorff High-Voltage Induction Coil on beveled mahogany plinth with 42 dense
     copper winding rings, riveted brass flanges, brass interrupter, braided copper
     high-voltage leads, and animated twin-sphere cyan-white spark-gap arc.
  3. Fluorescent Barium Platinocyanide Screen on turned brass easel stand with dynamic
     emerald luminescence + Mystery Locked Oak Instrument Box with brass clasps that
     slides into the X-ray beam and turns translucent X-ray cutaway revealing a
     spinning precision brass gear & steel caliper inside.

Ultra-Detailed 1895 Victorian Physics Laboratory Background:
  - Chamfered walnut plank workbench with inlaid brass ruler & iron bolts
  - Paneled oak wainscoting, dado rail, textured plaster wall & recessed arched
    multi-pane laboratory window with cool moonlight rim glow
  - 3-tier oak laboratory shelving stocked with custom-lathed Fresnel glass reagent
    flasks & glowing liquids, antique brass compound microscope, copper vacuum pump
    with pressure dial, glass bell jar, leather-bound physics journals, and copper spools
  - Overhead hanging green-enamel & brass pendant lamp with warm tungsten Edison bulb
  - Soft atmospheric bokeh dust motes

CLI:
  blender -b -P build_xray_scene.py -- <out_blend_path> [preview_dir] [total_frames] [fps]
"""

import json
import math
import os
import random
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
for p in (REPO_ROOT, os.getcwd()):
    if p and p not in sys.path:
        sys.path.insert(0, p)

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

import cine_kit as ck


# ==============================================================================
# LATHE & BMESH GEOMETRY HELPERS
# ==============================================================================

def build_lathe_object(name, profile_rz, segments=48, mat=None, location=(0, 0, 0), rotation=(0, 0, 0), parent=None, subsurf=1):
    """Revolve a list of (radius, z) points around the Z axis into a smooth watertight mesh."""
    bm = bmesh.new()
    rings = []
    for r, z in profile_rz:
        ring = []
        r_safe = max(0.0004, float(r))
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            v = bm.verts.new((r_safe * math.cos(ang), r_safe * math.sin(ang), float(z)))
            ring.append(v)
        rings.append(ring)

    bm.verts.ensure_lookup_table()
    for j in range(len(rings) - 1):
        r0 = rings[j]
        r1 = rings[j + 1]
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))

    # Cap ends cleanly
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    obj = ck.add_mesh_object(name, bm, mat=mat, location=location, rotation=rotation, parent=parent)
    ck.finalize_mesh(obj, bevel_width=0.0, subsurf_levels=subsurf, smooth=True)
    return obj


def build_gear_mesh(name, teeth=16, pitch_r=0.11, thickness=0.026, bore_r=0.032, mat=None, location=(0, 0, 0), rotation=(0, 0, 0), parent=None):
    """Build a crisp machined brass spur gear using bmesh."""
    bm = bmesh.new()
    pts = []
    addendum = pitch_r * 0.14
    dedendum = pitch_r * 0.12
    r_out = pitch_r + addendum
    r_in = pitch_r - dedendum
    step = 2.0 * math.pi / teeth

    for t in range(teeth):
        a0 = t * step
        a1 = a0 + step * 0.22
        a2 = a0 + step * 0.30
        a3 = a0 + step * 0.56
        a4 = a0 + step * 0.64
        for r, a in ((r_in, a0), (r_in, a1), (r_out, a2), (r_out, a3), (r_in, a4)):
            pts.append((r * math.cos(a), r * math.sin(a)))

    n = len(pts)
    bot_out = [bm.verts.new((x, y, -thickness / 2)) for x, y in pts]
    top_out = [bm.verts.new((x, y, thickness / 2)) for x, y in pts]
    bot_in = [bm.verts.new((bore_r * math.cos(2 * math.pi * i / n), bore_r * math.sin(2 * math.pi * i / n), -thickness / 2)) for i in range(n)]
    top_in = [bm.verts.new((bore_r * math.cos(2 * math.pi * i / n), bore_r * math.sin(2 * math.pi * i / n), thickness / 2)) for i in range(n)]

    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((bot_out[i], bot_out[ni], top_out[ni], top_out[i]))
        bm.faces.new((top_in[i], top_in[ni], bot_in[ni], bot_in[i]))
        bm.faces.new((top_in[i], top_out[i], top_out[ni], top_in[ni]))
        bm.faces.new((bot_out[i], bot_in[i], bot_in[ni], bot_out[ni]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = ck.add_mesh_object(name, bm, mat=mat, location=location, rotation=rotation, parent=parent)
    ck.finalize_mesh(obj, bevel_width=0.0022, bevel_segments=2, subsurf_levels=0, smooth=True)
    return obj


def build_curved_cable(name, points, radius=0.014, mat=None, parent=None):
    """Create a smooth 3D braided cable following control points."""
    curve_data = bpy.data.curves.new(name=name, type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 6
    spline = curve_data.splines.new(type="NURBS")
    spline.points.add(len(points) - 1)
    for i, pt in enumerate(points):
        spline.points[i].co = (pt[0], pt[1], pt[2], 1.0)
    spline.use_endpoint_u = True

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.scene.collection.objects.link(obj)
    if mat:
        obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj


def make_dynamic_glow_material(name, base_color, emit_color, init_strength=0.2, roughness=0.25):
    """Material whose Emission Strength socket can be keyframed cleanly in Blender 3.4 & 4.x."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    ck.set_bsdf(bsdf, "Base Color", base_color)
    ck.set_bsdf(bsdf, "Roughness", roughness)
    ck.set_bsdf(bsdf, "Metallic", 0.08)
    ck.set_bsdf(bsdf, "Emission Color", emit_color)
    ck.set_bsdf(bsdf, "Emission Strength", init_strength)
    return mat, bsdf


def keyframe_bsdf_emission(bsdf, strength, frame):
    sock = bsdf.inputs.get("Emission Strength")
    if sock is not None:
        sock.default_value = float(strength)
        sock.keyframe_insert(data_path="default_value", frame=frame)


# ==============================================================================
# MATERIAL PALETTE (1895 VICTORIAN PHYSICS LAB)
# ==============================================================================

def create_lab_materials():
    mats = {}
    mats["walnut"] = ck.make_pbr_surface(
        "Mat_AgedWalnut", base_color=(0.14, 0.075, 0.038, 1.0), dark_color=(0.055, 0.028, 0.014, 1.0),
        roughness=0.38, scale=14.0, bump_strength=0.14, stretch=(1.0, 9.0, 1.0),
    )
    mats["mahogany"] = ck.make_pbr_surface(
        "Mat_Mahogany", base_color=(0.18, 0.048, 0.028, 1.0), dark_color=(0.07, 0.018, 0.010, 1.0),
        roughness=0.28, scale=18.0, bump_strength=0.10, stretch=(8.0, 1.0, 1.0),
    )
    mats["oak_box"] = ck.make_pbr_surface(
        "Mat_OakBox", base_color=(0.24, 0.14, 0.065, 1.0), dark_color=(0.10, 0.055, 0.024, 1.0),
        roughness=0.42, scale=16.0, bump_strength=0.16, stretch=(6.0, 1.0, 1.0),
    )
    mats["plaster_wall"] = ck.make_pbr_surface(
        "Mat_PlasterWall", base_color=(0.065, 0.072, 0.088, 1.0), dark_color=(0.028, 0.032, 0.042, 1.0),
        roughness=0.82, scale=8.0, bump_strength=0.22,
    )
    mats["wainscot"] = ck.make_pbr_surface(
        "Mat_Wainscot", base_color=(0.085, 0.048, 0.026, 1.0), dark_color=(0.038, 0.020, 0.010, 1.0),
        roughness=0.46, scale=12.0, bump_strength=0.12, stretch=(1.0, 1.0, 7.0),
    )
    mats["brass"] = ck.make_pbr_metal(
        "Mat_AgedBrass", base_color=(0.76, 0.56, 0.21, 1.0), metallic=0.96, roughness=0.24, noise_scale=28.0, bump_strength=0.05
    )
    mats["brass_bright"] = ck.make_pbr_metal(
        "Mat_PolishedBrass", base_color=(0.88, 0.68, 0.26, 1.0), metallic=0.98, roughness=0.14, noise_scale=35.0, bump_strength=0.03
    )
    mats["copper"] = ck.make_pbr_metal(
        "Mat_WoundCopper", base_color=(0.82, 0.36, 0.17, 1.0), metallic=0.97, roughness=0.22, noise_scale=42.0, bump_strength=0.06
    )
    mats["cast_iron"] = ck.make_pbr_metal(
        "Mat_CastIron", base_color=(0.09, 0.095, 0.105, 1.0), metallic=0.88, roughness=0.46, noise_scale=32.0, bump_strength=0.14
    )
    mats["steel"] = ck.make_pbr_metal(
        "Mat_MachinedSteel", base_color=(0.56, 0.59, 0.63, 1.0), metallic=0.95, roughness=0.20, noise_scale=40.0, bump_strength=0.04
    )
    mats["ebonite"] = ck.make_pbr_surface(
        "Mat_Ebonite", base_color=(0.03, 0.03, 0.035, 1.0), dark_color=(0.012, 0.012, 0.015, 1.0),
        roughness=0.16, scale=24.0, bump_strength=0.03,
    )
    mats["ceramic"] = ck.make_pbr_surface(
        "Mat_Porcelain", base_color=(0.86, 0.84, 0.78, 1.0), dark_color=(0.74, 0.71, 0.65, 1.0),
        roughness=0.15, scale=20.0, bump_strength=0.02,
    )
    mats["enamel_green"] = ck.make_pbr_surface(
        "Mat_EnamelGreen", base_color=(0.035, 0.19, 0.10, 1.0), dark_color=(0.02, 0.11, 0.055, 1.0),
        roughness=0.18, scale=18.0, bump_strength=0.03,
    )
    mats["cardboard"] = ck.make_pbr_surface(
        "Mat_BlackCardboard", base_color=(0.025, 0.025, 0.028, 1.0), dark_color=(0.012, 0.012, 0.015, 1.0),
        roughness=0.88, scale=35.0, bump_strength=0.18,
    )
    mats["cork"] = ck.make_pbr_surface(
        "Mat_Cork", base_color=(0.45, 0.30, 0.16, 1.0), dark_color=(0.24, 0.15, 0.08, 1.0),
        roughness=0.85, scale=45.0, bump_strength=0.25,
    )
    mats["glass_clear"] = ck.make_fresnel_glass("Mat_BorosilicateGlass", tint=(0.86, 0.96, 1.0, 1.0), ior=1.47, roughness=0.035)
    mats["glass_amber"] = ck.make_fresnel_glass("Mat_AmberGlass", tint=(0.95, 0.56, 0.16, 1.0), ior=1.50, roughness=0.05)
    mats["glass_emerald"] = ck.make_fresnel_glass("Mat_EmeraldGlass", tint=(0.24, 0.90, 0.58, 1.0), ior=1.50, roughness=0.05)
    mats["glass_cobalt"] = ck.make_fresnel_glass("Mat_CobaltGlass", tint=(0.20, 0.48, 0.98, 1.0), ior=1.50, roughness=0.05)
    mats["xray_shell"] = ck.make_xray_cutaway("Mat_XRayCutaway", edge_color=(0.14, 0.88, 1.0, 1.0), strength=4.2, fresnel_blend=0.22)
    mats["xray_box_shell"] = ck.make_xray_cutaway("Mat_XRayBox", edge_color=(0.22, 0.95, 0.72, 1.0), strength=3.4, fresnel_blend=0.20)
    mats["plasma_glow"] = ck.make_emissive_callout("Mat_CathodePlasma", color=(0.25, 0.75, 1.0, 1.0), strength=5.5)
    mats["anode_hot"] = ck.make_emissive_callout("Mat_AnodeHotspot", color=(1.0, 0.72, 0.25, 1.0), strength=10.0)
    mats["spark_arc"] = ck.make_emissive_callout("Mat_SparkArc", color=(0.72, 0.94, 1.0, 1.0), strength=18.0)
    mats["edison_bulb"] = ck.make_emissive_callout("Mat_EdisonFilament", color=(1.0, 0.68, 0.28, 1.0), strength=14.0)
    mats["moon_pane"] = ck.make_emissive_callout("Mat_MoonlightWindow", color=(0.24, 0.44, 0.78, 1.0), strength=1.8)
    mats["dust_mote"] = ck.make_emissive_callout("Mat_DustMote", color=(0.82, 0.92, 1.0, 1.0), strength=1.4)
    mats["leather_red"] = ck.make_pbr_surface(
        "Mat_LeatherRed", base_color=(0.24, 0.045, 0.04, 1.0), dark_color=(0.10, 0.018, 0.016, 1.0),
        roughness=0.52, scale=28.0, bump_strength=0.14,
    )
    mats["leather_navy"] = ck.make_pbr_surface(
        "Mat_LeatherNavy", base_color=(0.045, 0.075, 0.16, 1.0), dark_color=(0.02, 0.032, 0.07, 1.0),
        roughness=0.50, scale=28.0, bump_strength=0.14,
    )
    mats["liq_amber"] = ck.make_emissive_callout("Mat_LiquidAmber", color=(1.0, 0.52, 0.10, 1.0), strength=1.2)
    mats["liq_cyan"] = ck.make_emissive_callout("Mat_LiquidCyan", color=(0.15, 0.78, 0.95, 1.0), strength=1.3)
    mats["liq_green"] = ck.make_emissive_callout("Mat_LiquidGreen", color=(0.18, 0.92, 0.48, 1.0), strength=1.3)
    mats["blueprint"] = ck.make_pbr_surface("Mat_BlueprintChart", base_color=(0.08, 0.16, 0.28, 1.0), dark_color=(0.05, 0.10, 0.18, 1.0), roughness=0.55)
    mats["galvo_dial"] = ck.make_pbr_surface("Mat_GalvoDial", base_color=(0.86, 0.80, 0.66, 1.0), dark_color=(0.76, 0.70, 0.56, 1.0), roughness=0.35)
    mats["godray"] = ck.make_emissive_callout("Mat_GodRay", color=(0.45, 0.78, 1.0, 1.0), strength=0.35)
    mats["bunsen_flame"] = ck.make_emissive_callout("Mat_BunsenFlame", color=(0.25, 0.82, 1.0, 1.0), strength=6.5)
    return mats


# ==============================================================================
# ULTRA-DETAILED 1895 VICTORIAN PHYSICS LABORATORY BACKGROUND
# ==============================================================================

def build_antique_microscope(mats, location, rotation=(0, 0, 0), scale=1.0, parent=None):
    root = bpy.data.objects.new("Bg_AntiqueMicroscope", None)
    root.location = Vector(location)
    root.rotation_euler = Euler(rotation)
    root.scale = (scale, scale, scale)
    bpy.context.scene.collection.objects.link(root)
    if parent:
        root.parent = parent

    # Horseshoe cast-iron base
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.24, 0.28, 0.045), verts=bm.verts)
    base = ck.add_mesh_object("Micro_Base", bm, mat=mats["cast_iron"], location=(0, 0, 0.022), parent=root)
    ck.finalize_mesh(base, bevel_width=0.010, bevel_segments=3, subsurf_levels=1)

    # Brass pillar & curved arm
    pillar = build_lathe_object(
        "Micro_Pillar",
        [(0.032, 0.0), (0.036, 0.04), (0.024, 0.08), (0.022, 0.28), (0.030, 0.30)],
        segments=24, mat=mats["brass"], location=(0, 0.06, 0.04), parent=root, subsurf=1,
    )
    # Stage plate
    bm_st = bmesh.new()
    bmesh.ops.create_cube(bm_st, size=1.0)
    bmesh.ops.scale(bm_st, vec=(0.18, 0.18, 0.016), verts=bm_st.verts)
    st = ck.add_mesh_object("Micro_Stage", bm_st, mat=mats["cast_iron"], location=(0, -0.02, 0.19), parent=root)
    ck.finalize_mesh(st, bevel_width=0.004, bevel_segments=2, subsurf_levels=0)

    # Tilted brass optical tube + eyepiece
    tube = build_lathe_object(
        "Micro_Tube",
        [(0.018, 0.0), (0.026, 0.03), (0.028, 0.28), (0.034, 0.30), (0.024, 0.31), (0.024, 0.39), (0.032, 0.40)],
        segments=28, mat=mats["brass_bright"], location=(0, -0.02, 0.24),
        rotation=(math.radians(-16), 0, 0), parent=root, subsurf=1,
    )
    ck.add_knurled_ring(
        "Micro_FocusKnobL", inner_r=0.010, outer_r=0.032, depth=0.020, teeth=18,
        mat=mats["brass"], location=(-0.045, 0.055, 0.27), rotation=(0, math.radians(90), 0), parent=root,
    )
    ck.add_knurled_ring(
        "Micro_FocusKnobR", inner_r=0.010, outer_r=0.032, depth=0.020, teeth=18,
        mat=mats["brass"], location=(0.045, 0.055, 0.27), rotation=(0, math.radians(90), 0), parent=root,
    )
    return root


def build_reagent_bottle(name, mats, glass_mat, liq_mat, location, scale=1.0, parent=None):
    root = bpy.data.objects.new(name, None)
    root.location = Vector(location)
    root.scale = (scale, scale, scale)
    bpy.context.scene.collection.objects.link(root)
    if parent:
        root.parent = parent

    profile = [
        (0.004, 0.0), (0.105, 0.005), (0.112, 0.02), (0.108, 0.22),
        (0.088, 0.27), (0.038, 0.31), (0.036, 0.37), (0.048, 0.39), (0.038, 0.40),
    ]
    build_lathe_object(f"{name}_Glass", profile, segments=28, mat=glass_mat, parent=root, subsurf=1)
    # Glowing liquid core
    liq_prof = [(0.004, 0.015), (0.094, 0.02), (0.094, 0.17), (0.004, 0.175)]
    build_lathe_object(f"{name}_Liquid", liq_prof, segments=24, mat=liq_mat, parent=root, subsurf=0)
    # Cork stopper
    cork_prof = [(0.028, 0.37), (0.036, 0.44), (0.004, 0.445)]
    build_lathe_object(f"{name}_Cork", cork_prof, segments=20, mat=mats["cork"], parent=root, subsurf=0)
    return root


def build_victorian_physics_lab(mats):
    """Build a deeply layered, cinematic 1895 physics lab backdrop + workbench."""
    root = bpy.data.objects.new("Env_VictorianLab", None)
    bpy.context.scene.collection.objects.link(root)

    # 1. Multi-plank beveled walnut workbench
    plank_w = 0.56
    for i in range(-4, 5):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(6.4, plank_w - 0.010, 0.14), verts=bm.verts)
        plank = ck.add_mesh_object(f"Bench_Plank_{i+4}", bm, mat=mats["walnut"], location=(0.0, i * plank_w, -0.07), parent=root)
        ck.finalize_mesh(plank, bevel_width=0.007, bevel_segments=2, subsurf_levels=0)

    # Inlaid brass measurement ruler along front edge of workbench
    bm_r = bmesh.new()
    bmesh.ops.create_cube(bm_r, size=1.0)
    bmesh.ops.scale(bm_r, vec=(2.6, 0.075, 0.008), verts=bm_r.verts)
    ruler = ck.add_mesh_object("Bench_BrassRuler", bm_r, mat=mats["brass"], location=(0.0, -0.92, 0.004), parent=root)
    ck.finalize_mesh(ruler, bevel_width=0.002, bevel_segments=2, subsurf_levels=0)

    # 2. Architectural Back Wall + Oak Wainscoting + Molded Dado Rail
    bm_wall = bmesh.new()
    bmesh.ops.create_cube(bm_wall, size=1.0)
    bmesh.ops.scale(bm_wall, vec=(11.0, 0.25, 6.2), verts=bm_wall.verts)
    ck.add_mesh_object("Lab_BackWall", bm_wall, mat=mats["plaster_wall"], location=(0.0, 2.55, 2.4), parent=root)

    # Side walls to enclose room reflections
    for sx, sname in ((-4.2, "LeftWall"), (4.2, "RightWall")):
        bm_sw = bmesh.new()
        bmesh.ops.create_cube(bm_sw, size=1.0)
        bmesh.ops.scale(bm_sw, vec=(0.25, 8.0, 6.2), verts=bm_sw.verts)
        ck.add_mesh_object(f"Lab_{sname}", bm_sw, mat=mats["plaster_wall"], location=(sx, 0.2, 2.4), parent=root)

    # Oak wainscoting panels along back wall
    for px in (-3.2, -2.2, -1.2, -0.2, 0.8, 1.8, 2.8):
        bm_p = bmesh.new()
        bmesh.ops.create_cube(bm_p, size=1.0)
        bmesh.ops.scale(bm_p, vec=(0.90, 0.08, 1.45), verts=bm_p.verts)
        pnl = ck.add_mesh_object(f"Wainscot_{px:.1f}", bm_p, mat=mats["wainscot"], location=(px, 2.38, 0.55), parent=root)
        ck.finalize_mesh(pnl, bevel_width=0.012, bevel_segments=2, subsurf_levels=0)

    # Molded Dado Rail
    bm_dado = bmesh.new()
    bmesh.ops.create_cube(bm_dado, size=1.0)
    bmesh.ops.scale(bm_dado, vec=(10.5, 0.14, 0.11), verts=bm_dado.verts)
    dado = ck.add_mesh_object("Lab_DadoRail", bm_dado, mat=mats["walnut"], location=(0.0, 2.36, 1.32), parent=root)
    ck.finalize_mesh(dado, bevel_width=0.014, bevel_segments=3, subsurf_levels=0)

    # 3. Recessed Arched Multi-Pane Industrial Laboratory Window (left-center back wall)
    win_x, win_y, win_z = -1.25, 2.38, 2.55
    # Glowing moonlit glass pane
    bm_wp = bmesh.new()
    bmesh.ops.create_cube(bm_wp, size=1.0)
    bmesh.ops.scale(bm_wp, vec=(1.42, 0.04, 1.95), verts=bm_wp.verts)
    ck.add_mesh_object("Window_MoonPane", bm_wp, mat=mats["moon_pane"], location=(win_x, win_y + 0.02, win_z), parent=root)
    # Dark wrought-iron outer frame & mullions
    frame_specs = [
        ("Win_Left", (0.09, 0.12, 2.08), (win_x - 0.72, win_y - 0.02, win_z)),
        ("Win_Right", (0.09, 0.12, 2.08), (win_x + 0.72, win_y - 0.02, win_z)),
        ("Win_Bot", (1.56, 0.16, 0.10), (win_x, win_y - 0.03, win_z - 1.00)),
        ("Win_Top", (1.56, 0.14, 0.10), (win_x, win_y - 0.02, win_z + 1.00)),
        ("Win_MullionV1", (0.045, 0.08, 1.96), (win_x - 0.24, win_y - 0.02, win_z)),
        ("Win_MullionV2", (0.045, 0.08, 1.96), (win_x + 0.24, win_y - 0.02, win_z)),
        ("Win_MullionH1", (1.42, 0.08, 0.045), (win_x, win_y - 0.02, win_z - 0.34)),
        ("Win_MullionH2", (1.42, 0.08, 0.045), (win_x, win_y - 0.02, win_z + 0.34)),
    ]
    for fname, dims, loc in frame_specs:
        bm_f = bmesh.new()
        bmesh.ops.create_cube(bm_f, size=1.0)
        bmesh.ops.scale(bm_f, vec=dims, verts=bm_f.verts)
        fo = ck.add_mesh_object(fname, bm_f, mat=mats["cast_iron"], location=loc, parent=root)
        ck.finalize_mesh(fo, bevel_width=0.006, bevel_segments=2, subsurf_levels=0)

    # 4. 3-Tier Oak Laboratory Shelving Unit (right-center back wall, visible in bokeh)
    shelf_x, shelf_y = 1.15, 2.05
    for sx in (shelf_x - 1.15, shelf_x, shelf_x + 1.15):
        bm_u = bmesh.new()
        bmesh.ops.create_cube(bm_u, size=1.0)
        bmesh.ops.scale(bm_u, vec=(0.075, 0.36, 2.45), verts=bm_u.verts)
        uo = ck.add_mesh_object(f"Shelf_Post_{sx:.2f}", bm_u, mat=mats["walnut"], location=(sx, shelf_y, 1.55), parent=root)
        ck.finalize_mesh(uo, bevel_width=0.008, bevel_segments=2, subsurf_levels=0)

    shelf_zs = (0.78, 1.48, 2.18)
    for idx, sz in enumerate(shelf_zs):
        bm_s = bmesh.new()
        bmesh.ops.create_cube(bm_s, size=1.0)
        bmesh.ops.scale(bm_s, vec=(2.48, 0.40, 0.055), verts=bm_s.verts)
        so = ck.add_mesh_object(f"Shelf_Board_{idx}", bm_s, mat=mats["walnut"], location=(shelf_x, shelf_y, sz), parent=root)
        ck.finalize_mesh(so, bevel_width=0.007, bevel_segments=2, subsurf_levels=0)

    # Populate shelves with ultra-detailed lab props
    # Row 1 (z=0.81): Reagent bottles + antique brass microscope
    build_reagent_bottle("Shelf_Bottle_1", mats, mats["glass_amber"], mats["liq_amber"], (shelf_x - 0.85, shelf_y, 0.81), scale=0.95, parent=root)
    build_reagent_bottle("Shelf_Bottle_2", mats, mats["glass_cobalt"], mats["liq_cyan"], (shelf_x - 0.52, shelf_y + 0.02, 0.81), scale=0.82, parent=root)
    build_antique_microscope(mats, location=(shelf_x + 0.55, shelf_y - 0.02, 0.81), rotation=(0, 0, math.radians(-22)), scale=1.18, parent=root)

    # Row 2 (z=1.51): Emerald bottle + Glass Bell Jar + Copper Vacuum Pump Cylinder
    build_reagent_bottle("Shelf_Bottle_3", mats, mats["glass_emerald"], mats["liq_green"], (shelf_x - 0.82, shelf_y, 1.51), scale=0.92, parent=root)
    # Glass Bell Jar with brass finial
    bell_prof = [(0.004, 0.0), (0.19, 0.005), (0.19, 0.36), (0.17, 0.44), (0.10, 0.50), (0.025, 0.52), (0.04, 0.55), (0.004, 0.57)]
    build_lathe_object("Shelf_BellJar", bell_prof, segments=32, mat=mats["glass_clear"], location=(shelf_x - 0.35, shelf_y, 1.51), parent=root, subsurf=1)
    # Copper vacuum pump cylinder
    pump_prof = [(0.004, 0.0), (0.14, 0.005), (0.14, 0.04), (0.11, 0.05), (0.11, 0.42), (0.135, 0.44), (0.135, 0.47), (0.004, 0.475)]
    build_lathe_object("Shelf_VacuumPump", pump_prof, segments=28, mat=mats["copper"], location=(shelf_x + 0.42, shelf_y, 1.51), parent=root, subsurf=1)
    ck.add_rivet_ring("Shelf_PumpRivets", radius=0.122, count=10, rivet_radius=0.009, z_offset=1.96, axis="Z", mat=mats["brass_bright"], parent=root)
    build_reagent_bottle("Shelf_Bottle_4", mats, mats["glass_amber"], mats["liq_amber"], (shelf_x + 0.86, shelf_y, 1.51), scale=0.78, parent=root)

    # Row 3 (z=2.21): Stacked antique leather-bound physics journals + copper wire spool
    book_specs = [
        (shelf_x - 0.85, 2.21, 0.0, mats["leather_red"], (0.34, 0.24, 0.065)),
        (shelf_x - 0.83, 2.275, 0.06, mats["leather_navy"], (0.32, 0.23, 0.060)),
        (shelf_x - 0.86, 2.335, -0.05, mats["leather_red"], (0.30, 0.22, 0.055)),
    ]
    for bi, (bx, bz, rotz, bmat, dims) in enumerate(book_specs):
        bm_b = bmesh.new()
        bmesh.ops.create_cube(bm_b, size=1.0)
        bmesh.ops.scale(bm_b, vec=dims, verts=bm_b.verts)
        bo = ck.add_mesh_object(f"Shelf_Journal_{bi}", bm_b, mat=bmat, location=(bx, shelf_y, bz + dims[2] / 2), rotation=(0, 0, rotz), parent=root)
        ck.finalize_mesh(bo, bevel_width=0.006, bevel_segments=2, subsurf_levels=0)

    # Copper wire spool on top shelf
    spool_prof = [(0.004, 0.0), (0.15, 0.005), (0.15, 0.03), (0.10, 0.035), (0.10, 0.22), (0.15, 0.225), (0.15, 0.25), (0.004, 0.255)]
    build_lathe_object("Shelf_CopperSpool", spool_prof, segments=28, mat=mats["copper"], location=(shelf_x + 0.50, shelf_y, 2.21), parent=root, subsurf=1)
    build_reagent_bottle("Shelf_Bottle_5", mats, mats["glass_cobalt"], mats["liq_cyan"], (shelf_x - 0.20, shelf_y, 2.21), scale=0.85, parent=root)

    # Bench-side secondary glassware (background depth)
    build_reagent_bottle("Bench_Flask_BackL", mats, mats["glass_amber"], mats["liq_amber"], (-1.55, 0.85, 0.0), scale=1.05, parent=root)
    build_reagent_bottle("Bench_Flask_BackR", mats, mats["glass_emerald"], mats["liq_green"], (1.68, 0.92, 0.0), scale=0.92, parent=root)

    # 5. Overhead Hanging Green-Enamel & Brass Industrial Pendant Lamp
    lamp_x, lamp_y, lamp_z = 0.0, 0.15, 2.75
    # Cord
    build_lathe_object("Lamp_Cord", [(0.012, 0.0), (0.012, 1.4)], segments=12, mat=mats["cast_iron"], location=(lamp_x, lamp_y, lamp_z + 0.25), parent=root, subsurf=0)
    # Green enamel bell shade
    shade_prof = [(0.06, 0.28), (0.08, 0.22), (0.18, 0.12), (0.42, 0.0), (0.40, -0.01), (0.16, 0.10), (0.06, 0.22)]
    build_lathe_object("Lamp_Shade", shade_prof, segments=36, mat=mats["enamel_green"], location=(lamp_x, lamp_y, lamp_z), parent=root, subsurf=1)
    # Brass socket cap
    build_lathe_object("Lamp_BrassCap", [(0.04, 0.24), (0.075, 0.28), (0.055, 0.36), (0.025, 0.38)], segments=24, mat=mats["brass_bright"], location=(lamp_x, lamp_y, lamp_z), parent=root, subsurf=1)
    # Glowing Edison bulb
    bulb_prof = [(0.004, -0.08), (0.055, -0.04), (0.068, 0.04), (0.045, 0.12), (0.035, 0.18)]
    build_lathe_object("Lamp_EdisonBulb", bulb_prof, segments=24, mat=mats["edison_bulb"], location=(lamp_x, lamp_y, lamp_z + 0.02), parent=root, subsurf=1)

    # 6. Soft Atmospheric Bokeh Dust Motes in mid-air
    rng = random.Random(1895)
    for di in range(28):
        bm_d = bmesh.new()
        bmesh.ops.create_icosphere(bm_d, subdivisions=1, radius=rng.uniform(0.005, 0.012))
        ck.add_mesh_object(
            f"Lab_Dust_{di}", bm_d, mat=mats["dust_mote"],
            location=(rng.uniform(-2.0, 2.0), rng.uniform(0.6, 2.0), rng.uniform(0.35, 2.2)),
            parent=root,
        )

    # 7. Framed 1895 X-Ray & Crookes Tube Technical Blueprint Wall Chart (crisp back-wall focal detail!)
    bm_cf = bmesh.new()
    bmesh.ops.create_cube(bm_cf, size=1.0)
    bmesh.ops.scale(bm_cf, vec=(1.32, 0.06, 1.02), verts=bm_cf.verts)
    chart_frame = ck.add_mesh_object("Wall_BlueprintFrame", bm_cf, mat=mats["walnut"], location=(-0.05, 2.38, 2.15), parent=root)
    ck.finalize_mesh(chart_frame, bevel_width=0.012, bevel_segments=2, subsurf_levels=0)
    bm_cp = bmesh.new()
    bmesh.ops.create_cube(bm_cp, size=1.0)
    bmesh.ops.scale(bm_cp, vec=(1.20, 0.02, 0.90), verts=bm_cp.verts)
    ck.add_mesh_object("Wall_BlueprintChart", bm_cp, mat=mats["blueprint"], location=(-0.05, 2.34, 2.15), parent=root)

    # 8. Workbench Front Apron + 3 Recessed Drawers with Brass Cup Pulls
    for dx in (-1.35, 0.0, 1.35):
        bm_dr = bmesh.new()
        bmesh.ops.create_cube(bm_dr, size=1.0)
        bmesh.ops.scale(bm_dr, vec=(1.18, 0.06, 0.24), verts=bm_dr.verts)
        dr = ck.add_mesh_object(f"Bench_Drawer_{dx:.1f}", bm_dr, mat=mats["mahogany"], location=(dx, -1.42, -0.24), parent=root)
        ck.finalize_mesh(dr, bevel_width=0.008, bevel_segments=2, subsurf_levels=0)
        bm_pl = bmesh.new()
        bmesh.ops.create_cube(bm_pl, size=1.0)
        bmesh.ops.scale(bm_pl, vec=(0.24, 0.045, 0.045), verts=bm_pl.verts)
        pl = ck.add_mesh_object(f"Bench_DrawerPull_{dx:.1f}", bm_pl, mat=mats["brass_bright"], location=(dx, -1.46, -0.24), parent=root)
        ck.finalize_mesh(pl, bevel_width=0.006, bevel_segments=2, subsurf_levels=0)

    # 9. Soft Volumetric Moonlight Window Shafts slanting across lab
    for gi, gx in enumerate((-1.45, -0.95)):
        bm_gr = bmesh.new()
        bmesh.ops.create_cone(bm_gr, cap_ends=False, cap_tris=False, segments=20, radius1=0.35, radius2=0.85, depth=3.6)
        ck.add_mesh_object(
            f"Window_GodRay_{gi}", bm_gr, mat=mats["godray"],
            location=(gx + 0.55, 1.05, 1.55), rotation=(math.radians(52), math.radians(-18), 0), parent=root,
        )

    # 10. Antique Brass Galvanometer / Voltmeter on front-left of workbench (needle animated in build_scene!)
    galvo = bpy.data.objects.new("Hero_Galvanometer", None)
    galvo.location = Vector((-0.62, -0.58, 0.0))
    galvo.rotation_euler = Euler((0, 0, math.radians(-22)))
    bpy.context.scene.collection.objects.link(galvo)
    galvo.parent = root
    build_lathe_object("Galvo_Base", [(0.004, 0.0), (0.16, 0.006), (0.15, 0.04), (0.12, 0.055)], segments=32, mat=mats["mahogany"], parent=galvo, subsurf=1)
    build_lathe_object("Galvo_Case", [(0.004, -0.05), (0.135, -0.045), (0.135, 0.045), (0.004, 0.05)], segments=36, mat=mats["brass"], location=(0, 0, 0.18), rotation=(math.radians(90), 0, 0), parent=galvo, subsurf=1)
    bm_df = bmesh.new()
    bmesh.ops.create_cone(bm_df, cap_ends=True, cap_tris=False, segments=32, radius1=0.118, radius2=0.118, depth=0.008)
    ck.add_mesh_object("Galvo_DialFace", bm_df, mat=mats["galvo_dial"], location=(0, -0.046, 0.18), rotation=(math.radians(90), 0, 0), parent=galvo)
    bm_nd = bmesh.new()
    bmesh.ops.create_cube(bm_nd, size=1.0)
    bmesh.ops.scale(bm_nd, vec=(0.008, 0.006, 0.095), verts=bm_nd.verts)
    bmesh.ops.translate(bm_nd, vec=(0.0, 0.0, 0.042), verts=bm_nd.verts)
    ck.add_mesh_object("Galvo_Needle", bm_nd, mat=mats["cast_iron"], location=(0, -0.054, 0.17), parent=galvo)

    # 11. Brass Bunsen Burner with Flickering Cyan-Blue Flame (right-front foreground interest!)
    bunsen = bpy.data.objects.new("Lab_BunsenBurner", None)
    bunsen.location = Vector((1.42, -0.62, 0.0))
    bpy.context.scene.collection.objects.link(bunsen)
    bunsen.parent = root
    build_lathe_object("Bunsen_Base", [(0.004, 0.0), (0.11, 0.005), (0.10, 0.025), (0.032, 0.045), (0.024, 0.24)], segments=28, mat=mats["brass"], parent=bunsen, subsurf=1)
    build_lathe_object("Bunsen_Flame", [(0.004, 0.0), (0.024, 0.03), (0.028, 0.08), (0.015, 0.15), (0.002, 0.20)], segments=20, mat=mats["bunsen_flame"], location=(0, 0, 0.24), parent=bunsen, subsurf=1)

    return root


# ==============================================================================
# HERO 1: 1895 CROOKES VACUUM CATHODE-RAY TUBE + BLACK SHIELD / X-RAY CUTAWAY
# ==============================================================================

def build_crookes_tube(mats, location=(0.0, 0.0, 0.0)):
    root = bpy.data.objects.new("Hero_CrookesTube", None)
    root.location = Vector(location)
    bpy.context.scene.collection.objects.link(root)

    # Turned walnut weighted stand base + brass leveling ring
    base_prof = [(0.004, 0.0), (0.32, 0.005), (0.33, 0.035), (0.28, 0.065), (0.22, 0.085), (0.09, 0.105), (0.004, 0.11)]
    build_lathe_object("Crookes_WoodBase", base_prof, segments=48, mat=mats["walnut"], parent=root, subsurf=1)
    ck.add_rivet_ring("Crookes_BaseRivets", radius=0.255, count=12, rivet_radius=0.011, z_offset=0.072, axis="Z", mat=mats["brass_bright"], parent=root)

    # Brass articulated pillar + knurled locking wheel
    pillar_prof = [(0.055, 0.09), (0.048, 0.14), (0.034, 0.18), (0.034, 0.56), (0.052, 0.58), (0.048, 0.62)]
    build_lathe_object("Crookes_Pillar", pillar_prof, segments=32, mat=mats["brass"], parent=root, subsurf=1)
    ck.add_knurled_ring(
        "Crookes_LockWheel", inner_r=0.018, outer_r=0.065, depth=0.026, teeth=24,
        mat=mats["brass_bright"], location=(0.0, -0.052, 0.48), rotation=(math.radians(90), 0, 0), parent=root,
    )

    # Brass cradle collar holding the glass neck
    ck.add_knurled_ring(
        "Crookes_CradleCollar", inner_r=0.092, outer_r=0.118, depth=0.085, teeth=28,
        mat=mats["brass"], location=(0.0, 0.0, 0.68), rotation=(0, math.radians(90), 0), parent=root,
    )

    # Glass tube assembly (oriented horizontally along X axis at z=0.68)
    tube_root = bpy.data.objects.new("Crookes_TubeAssembly", None)
    tube_root.location = Vector((0.0, 0.0, 0.68))
    bpy.context.scene.collection.objects.link(tube_root)
    tube_root.parent = root

    # Pear-shaped borosilicate glass bulb (lathed along Z then rotated 90 deg around Y -> X axis)
    bulb_prof = [
        (0.004, -0.46), (0.062, -0.45), (0.068, -0.32), (0.076, -0.18),
        (0.115, -0.06), (0.175, 0.08), (0.205, 0.22), (0.185, 0.34),
        (0.115, 0.42), (0.035, 0.455), (0.010, 0.485), (0.004, 0.495),
    ]
    build_lathe_object(
        "Crookes_GlassBulb", bulb_prof, segments=48, mat=mats["glass_clear"],
        rotation=(0, math.radians(90), 0), parent=tube_root, subsurf=1,
    )

    # Machined brass cathode end-cap (left, x=-0.46) + ceramic insulator ribs + binding post
    cap_prof = [(0.004, -0.54), (0.076, -0.535), (0.082, -0.46), (0.074, -0.42), (0.066, -0.41)]
    build_lathe_object(
        "Crookes_CathodeCap", cap_prof, segments=36, mat=mats["brass"],
        rotation=(0, math.radians(90), 0), parent=tube_root, subsurf=1,
    )
    ck.add_rivet_ring("Crookes_CapRivets", radius=0.081, count=12, rivet_radius=0.007, z_offset=-0.47, axis="X", mat=mats["brass_bright"], parent=tube_root)
    ck.add_knurled_ring(
        "Crookes_CathodePost", inner_r=0.010, outer_r=0.028, depth=0.032, teeth=18,
        mat=mats["brass_bright"], location=(-0.56, 0.0, 0.0), rotation=(0, math.radians(90), 0), parent=tube_root,
    )

    # Internal concave aluminum cathode mirror cup + platinum stalk
    cathode_prof = [(0.008, -0.42), (0.010, -0.24), (0.048, -0.22), (0.054, -0.19), (0.045, -0.195), (0.008, -0.22)]
    build_lathe_object(
        "Crookes_CathodeCup", cathode_prof, segments=32, mat=mats["steel"],
        rotation=(0, math.radians(90), 0), parent=tube_root, subsurf=1,
    )

    # Angled 45-degree tungsten anode target plate inside the bulb center + incandescent focal hotspot
    bm_an = bmesh.new()
    bmesh.ops.create_cone(bm_an, cap_ends=True, cap_tris=False, segments=32, radius1=0.068, radius2=0.068, depth=0.018)
    anode = ck.add_mesh_object(
        "Crookes_AnodeTarget", bm_an, mat=mats["steel"],
        location=(0.14, 0.0, 0.0), rotation=(0, math.radians(45), 0), parent=tube_root,
    )
    ck.finalize_mesh(anode, bevel_width=0.003, bevel_segments=2, subsurf_levels=0)

    # Glowing anode focal hotspot
    bm_hs = bmesh.new()
    bmesh.ops.create_icosphere(bm_hs, subdivisions=2, radius=0.028)
    hotspot = ck.add_mesh_object("Crookes_AnodeHotspot", bm_hs, mat=mats["anode_hot"], location=(0.125, 0.0, 0.0), parent=tube_root)

    # Glowing internal cathode-ray electron beam cone (between cathode cup & anode target)
    beam_prof = [(0.042, -0.19), (0.024, -0.04), (0.012, 0.12)]
    beam = build_lathe_object(
        "Crookes_ElectronBeam", beam_prof, segments=28, mat=mats["plasma_glow"],
        rotation=(0, math.radians(90), 0), parent=tube_root, subsurf=0,
    )

    # Animated Black Cardboard Light-Shield Sleeve (solid matte black in Act 1-2, slides up in Act 3 to expose glowing tube!)
    shield_prof = [(0.225, -0.24), (0.232, -0.24), (0.232, 0.38), (0.225, 0.38)]
    shield_solid = build_lathe_object(
        "Crookes_BlackCardboardShield", shield_prof, segments=48, mat=mats["cardboard"],
        rotation=(0, math.radians(90), 0), parent=tube_root, subsurf=0,
    )
    # Translucent X-Ray Cutaway twin sleeve that stays in place showing invisible rays piercing the shield
    shield_xray = build_lathe_object(
        "Crookes_XRayShieldGhost", [(0.228, -0.24), (0.234, -0.24), (0.234, 0.38), (0.228, 0.38)],
        segments=48, mat=mats["xray_shell"], rotation=(0, math.radians(90), 0), parent=tube_root, subsurf=0,
    )

    return root, shield_solid, shield_xray, beam, hotspot


# ==============================================================================
# HERO 2: RUHMKORFF HIGH-VOLTAGE INDUCTION COIL + SPARK GAP
# ==============================================================================

def build_ruhmkorff_coil(mats, location=(-0.98, 0.18, 0.0)):
    root = bpy.data.objects.new("Hero_RuhmkorffCoil", None)
    root.location = Vector(location)
    bpy.context.scene.collection.objects.link(root)

    # Beveled mahogany plinth with brass corner feet
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.76, 0.44, 0.11), verts=bm.verts)
    plinth = ck.add_mesh_object("Coil_MahoganyPlinth", bm, mat=mats["mahogany"], location=(0, 0, 0.07), parent=root)
    ck.finalize_mesh(plinth, bevel_width=0.012, bevel_segments=3, subsurf_levels=0)

    for fx in (-0.33, 0.33):
        for fy in (-0.17, 0.17):
            bm_f = bmesh.new()
            bmesh.ops.create_cone(bm_f, cap_ends=True, cap_tris=False, segments=20, radius1=0.032, radius2=0.026, depth=0.024)
            ck.add_mesh_object(f"Coil_Foot_{fx:.1f}_{fy:.1f}", bm_f, mat=mats["brass"], location=(fx, fy, 0.012), parent=root)

    # Heavy glossy ebonite cylindrical bobbin + 36 dense wound copper coil rings
    bob_prof = [(0.004, -0.27), (0.145, -0.265), (0.145, 0.265), (0.004, 0.27)]
    build_lathe_object(
        "Coil_EboniteCore", bob_prof, segments=36, mat=mats["ebonite"],
        location=(0, 0, 0.30), rotation=(0, math.radians(90), 0), parent=root, subsurf=0,
    )
    # Dense wound copper coil ridges
    ck.add_cooling_fins(
        "Coil_CopperWindings", inner_r=0.142, outer_r=0.172, fin_thickness=0.0085, fin_count=34,
        spacing=0.0138, mat=mats["copper"], location=(0, 0, 0.30), rotation=(0, math.radians(90), 0), parent=root,
    )

    # Machined brass end-flanges with 16-rivet rings
    for ex, ename in ((-0.265, "L"), (0.265, "R")):
        flange_prof = [(0.06, -0.022), (0.205, -0.022), (0.205, 0.022), (0.06, 0.022)]
        build_lathe_object(
            f"Coil_Flange_{ename}", flange_prof, segments=40, mat=mats["brass"],
            location=(ex, 0, 0.30), rotation=(0, math.radians(90), 0), parent=root, subsurf=1,
        )
        ck.add_rivet_ring(
            f"Coil_FlangeRivets_{ename}", radius=0.186, count=14, rivet_radius=0.008,
            z_offset=ex + (-0.024 if ex < 0 else 0.024), axis="X", mat=mats["brass_bright"], parent=root,
        )

    # Twin ceramic insulator posts + brass spark-gap discharge spheres on top
    for sx, sname in ((-0.12, "L"), (0.12, "R")):
        ins_prof = [(0.028, 0.0), (0.024, 0.04), (0.032, 0.06), (0.022, 0.09), (0.030, 0.11), (0.020, 0.15)]
        build_lathe_object(f"Coil_Insulator_{sname}", ins_prof, segments=24, mat=mats["ceramic"], location=(sx, 0, 0.46), parent=root, subsurf=1)
        bm_sp = bmesh.new()
        bmesh.ops.create_uvsphere(bm_sp, u_segments=24, v_segments=16, radius=0.034)
        ck.add_mesh_object(f"Coil_SparkSphere_{sname}", bm_sp, mat=mats["brass_bright"], location=(sx * 0.55, 0, 0.62), parent=root)

    # Animated electric spark-gap arc between the two brass spheres
    spark_pts = [(-0.055, 0, 0.62), (-0.025, 0.014, 0.642), (0.0, -0.010, 0.612), (0.028, 0.012, 0.638), (0.055, 0, 0.62)]
    spark_arc = build_curved_cable("Coil_SparkArc", spark_pts, radius=0.009, mat=mats["spark_arc"], parent=root)

    # Braided copper high-voltage cable arching from induction coil to Crookes tube cathode
    build_curved_cable(
        "HV_Lead_Cable",
        [(0.12, 0.0, 0.62), (0.28, -0.10, 0.78), (0.42, -0.18, 0.68)],
        radius=0.010, mat=mats["copper"], parent=root,
    )

    return root, spark_arc


# ==============================================================================
# HERO 3: FLUORESCENT BARIUM SCREEN + MYSTERY LOCKED OAK BOX (X-RAY CUTAWAY)
# ==============================================================================

def build_fluorescent_screen_and_box(mats):
    # A. Fluorescent Barium Platinocyanide Screen on turned brass easel stand
    scr_root = bpy.data.objects.new("Hero_FluorescentScreen", None)
    scr_root.location = Vector((1.18, -0.04, 0.0))
    scr_root.rotation_euler = Euler((0, 0, math.radians(34)))
    bpy.context.scene.collection.objects.link(scr_root)

    # Turned brass weighted base + vertical stem + knurled adjuster
    sbase_prof = [(0.004, 0.0), (0.22, 0.005), (0.22, 0.028), (0.14, 0.055), (0.045, 0.075)]
    build_lathe_object("Screen_Base", sbase_prof, segments=36, mat=mats["brass"], parent=scr_root, subsurf=1)
    build_lathe_object("Screen_Stem", [(0.026, 0.06), (0.022, 0.42)], segments=24, mat=mats["brass"], parent=scr_root, subsurf=0)
    ck.add_knurled_ring(
        "Screen_HeightKnob", inner_r=0.012, outer_r=0.044, depth=0.022, teeth=20,
        mat=mats["brass_bright"], location=(0.0, -0.036, 0.28), rotation=(math.radians(90), 0, 0), parent=scr_root,
    )

    # Beveled brass frame holding the barium platinocyanide crystal plate (facing -X toward Crookes tube)
    bm_fr = bmesh.new()
    bmesh.ops.create_cube(bm_fr, size=1.0)
    bmesh.ops.scale(bm_fr, vec=(0.045, 0.56, 0.68), verts=bm_fr.verts)
    frame = ck.add_mesh_object("Screen_BrassFrame", bm_fr, mat=mats["brass"], location=(0, 0, 0.68), parent=scr_root)
    ck.finalize_mesh(frame, bevel_width=0.008, bevel_segments=3, subsurf_levels=0)

    # Dynamic glowing barium platinocyanide plate
    screen_mat, screen_bsdf = make_dynamic_glow_material(
        "Mat_BariumFluorescent",
        base_color=(0.14, 0.34, 0.22, 1.0),
        emit_color=(0.12, 1.0, 0.48, 1.0),
        init_strength=0.25,
        roughness=0.30,
    )
    bm_pl = bmesh.new()
    bmesh.ops.create_cube(bm_pl, size=1.0)
    bmesh.ops.scale(bm_pl, vec=(0.018, 0.48, 0.60), verts=bm_pl.verts)
    ck.add_mesh_object("Screen_BariumPlate", bm_pl, mat=screen_mat, location=(-0.024, 0, 0.68), parent=scr_root)

    # Dark metallic gear radiograph shadow projected onto the screen (fades/scales in during Act 5)
    shadow_mat = ck.make_pbr_surface("Mat_RadiographShadow", base_color=(0.01, 0.05, 0.025, 1.0), dark_color=(0.005, 0.02, 0.01, 1.0), roughness=0.9)
    shadow_gear = build_gear_mesh(
        "Screen_RadiographShadow", teeth=14, pitch_r=0.115, thickness=0.004, bore_r=0.032,
        mat=shadow_mat, location=(-0.036, 0.0, 0.68), rotation=(0, math.radians(90), 0), parent=scr_root,
    )

    # B. Mystery Locked Oak Instrument Box (slides into beam at x=0.66 in Act 5!)
    box_root = bpy.data.objects.new("Hero_MysteryBox", None)
    box_root.location = Vector((0.68, -0.78, 0.56))  # starts off to front-side, slides into beam (0.68, 0.0, 0.66)
    bpy.context.scene.collection.objects.link(box_root)

    # Solid oak outer casing (lifted up in Act 5 to reveal X-ray ghost casing + internal brass gear)
    bm_bx = bmesh.new()
    bmesh.ops.create_cube(bm_bx, size=1.0)
    bmesh.ops.scale(bm_bx, vec=(0.24, 0.34, 0.34), verts=bm_bx.verts)
    box_solid = ck.add_mesh_object("Box_OakCasing", bm_bx, mat=mats["oak_box"], parent=box_root)
    ck.finalize_mesh(box_solid, bevel_width=0.012, bevel_segments=3, subsurf_levels=0)

    # Translucent X-Ray ghost casing
    bm_gx = bmesh.new()
    bmesh.ops.create_cube(bm_gx, size=1.0)
    bmesh.ops.scale(bm_gx, vec=(0.245, 0.345, 0.345), verts=bm_gx.verts)
    box_xray = ck.add_mesh_object("Box_XRayGhost", bm_gx, mat=mats["xray_box_shell"], parent=box_root)
    ck.finalize_mesh(box_xray, bevel_width=0.012, bevel_segments=2, subsurf_levels=0)

    # Hidden precision brass gear + machined steel caliper rod inside the locked box!
    hidden_gear = build_gear_mesh(
        "Box_HiddenBrassGear", teeth=14, pitch_r=0.105, thickness=0.028, bore_r=0.030,
        mat=mats["brass_bright"], location=(0.0, 0.0, 0.02), rotation=(0, math.radians(90), 0), parent=box_root,
    )
    build_gear_mesh(
        "Box_HiddenPinionGear", teeth=9, pitch_r=0.058, thickness=0.024, bore_r=0.018,
        mat=mats["copper"], location=(0.0, 0.115, -0.05), rotation=(0, math.radians(90), 0), parent=box_root,
    )
    bm_cal = bmesh.new()
    bmesh.ops.create_cube(bm_cal, size=1.0)
    bmesh.ops.scale(bm_cal, vec=(0.022, 0.24, 0.032), verts=bm_cal.verts)
    cal = ck.add_mesh_object("Box_HiddenCaliper", bm_cal, mat=mats["steel"], location=(0.0, 0.0, -0.10), parent=box_root)
    ck.finalize_mesh(cal, bevel_width=0.004, bevel_segments=2, subsurf_levels=0)

    return scr_root, screen_bsdf, shadow_gear, box_root, box_solid, box_xray, hidden_gear


# ==============================================================================
# FULL 7-ACT CINEMATIC ANIMATION & SCENE ASSEMBLY
# ==============================================================================

def build_scene(out_blend_path, preview_dir=None, total_frames=2460, fps=24):
    ck.clear_scene()
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = total_frames
    ck.configure_vertical_render(scene, width=1080, height=1920, fps=fps, samples=24, engine="CYCLES", use_denoising=True)
    # Optimize Cycles bounces for crisp + fast 20-CPU matrix rendering
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.volume_bounces = 0
    scene.cycles.adaptive_threshold = 0.04

    mats = create_lab_materials()

    # 1. Ultra-Detailed 1895 Victorian Physics Laboratory Background
    build_victorian_physics_lab(mats)

    # 2. Hero Assets
    crookes_root, shield_solid, shield_xray, beam, hotspot = build_crookes_tube(mats, location=(0.0, 0.0, 0.0))
    coil_root, spark_arc = build_ruhmkorff_coil(mats, location=(-0.98, 0.16, 0.0))
    scr_root, screen_bsdf, shadow_gear, box_root, box_solid, box_xray, hidden_gear = build_fluorescent_screen_and_box(mats)

    # 3. Cinematic Warm-vs-Cool Lab Lighting (Pendant warm key + cool moonlight rim + emerald fill)
    ck.setup_studio_3point_lighting(
        target=(0.0, 0.0, 0.65),
        key_energy=290.0,
        fill_energy=65.0,
        rim_energy=260.0,
        key_color=(1.0, 0.86, 0.66),     # Warm Edison tungsten pendant key
        fill_color=(0.38, 0.66, 0.95),   # Cool moonlight fill
        rim_color=(0.24, 0.85, 1.0),     # Crisp cyan-blue scientific rim
        world_strength=0.10,
        world_color=(0.015, 0.022, 0.040, 1.0),
        add_volumetric_haze=False,
    )

    # Add warm practical point light inside overhead pendant lamp
    lamp_ld = bpy.data.lights.new("Practical_PendantLamp", type="POINT")
    lamp_ld.energy = 160.0
    lamp_ld.color = (1.0, 0.72, 0.36)
    lamp_ld.shadow_soft_size = 0.25
    lamp_lo = bpy.data.objects.new("Practical_PendantLamp", lamp_ld)
    lamp_lo.location = Vector((0.0, 0.15, 2.52))
    scene.collection.objects.link(lamp_lo)

    # Add dynamic emerald point light in front of fluorescent screen
    em_ld = bpy.data.lights.new("Practical_EmeraldScreenGlow", type="POINT")
    em_ld.energy = 15.0
    em_ld.color = (0.15, 1.0, 0.50)
    em_ld.shadow_soft_size = 0.22
    em_lo = bpy.data.objects.new("Practical_EmeraldScreenGlow", em_ld)
    em_lo.location = Vector((0.96, -0.04, 0.68))
    scene.collection.objects.link(em_lo)

    # Helper to convert percentage of episode into frame index
    def F(pct):
        return max(1, min(total_frames, int(round(total_frames * pct))))

    # 4. ACT-BY-ACT HERO PHYSICS & MECHANISM ANIMATIONS
    # A. Spark-gap rapid pulsing arc across the whole episode
    for k in range(0, 60):
        fr = max(1, int(1 + k * (total_frames - 1) / 59.0))
        s = 1.0 if (k % 2 == 0) else 0.15
        spark_arc.scale = (1.0, s, s)
        spark_arc.keyframe_insert(data_path="scale", frame=fr)

    # B. Black Cardboard Shield starts covering the Crookes tube (Act 1-2), then glides upward (Act 3) revealing the glowing tube & X-ray ghost!
    shield_solid.location = Vector((0.0, 0.0, 0.0))
    shield_solid.keyframe_insert(data_path="location", frame=1)
    shield_solid.keyframe_insert(data_path="location", frame=F(0.28))
    shield_solid.location = Vector((0.0, 0.0, 1.45))  # glides cleanly out of frame
    shield_solid.keyframe_insert(data_path="location", frame=F(0.35))
    shield_solid.keyframe_insert(data_path="location", frame=F(0.88))
    shield_solid.location = Vector((0.0, 0.0, 0.52))  # partial cutaway float for finale
    shield_solid.keyframe_insert(data_path="location", frame=total_frames)
    ck._set_bezier_ease(shield_solid, "location")

    # X-ray ghost sleeve scales in right as the solid shield lifts
    shield_xray.scale = (0.001, 0.001, 0.001)
    shield_xray.keyframe_insert(data_path="scale", frame=1)
    shield_xray.keyframe_insert(data_path="scale", frame=F(0.29))
    shield_xray.scale = (1.0, 1.0, 1.0)
    shield_xray.keyframe_insert(data_path="scale", frame=F(0.34))
    shield_xray.keyframe_insert(data_path="scale", frame=total_frames)
    ck._set_bezier_ease(shield_xray, "scale")

    # C. Fluorescent Barium Screen luminescence + emerald light surge
    glow_keyframes = [
        (1, 0.35, 8.0),
        (F(0.08), 3.2, 48.0),
        (F(0.14), 1.4, 24.0),
        (F(0.32), 2.5, 40.0),
        (F(0.46), 7.2, 95.0),
        (F(0.62), 6.2, 82.0),
        (F(0.76), 7.5, 100.0),
        (total_frames, 5.8, 78.0),
    ]
    for fr, em_str, pt_e in glow_keyframes:
        keyframe_bsdf_emission(screen_bsdf, em_str, fr)
        em_ld.energy = pt_e
        em_ld.keyframe_insert(data_path="energy", frame=fr)

    # D. Mystery Locked Oak Box slides into X-ray beam in Act 5 (60%-80%), oak lid lifts revealing X-ray cutaway + spinning brass gear!
    box_root.location = Vector((0.68, -1.65, 0.56))
    box_root.keyframe_insert(data_path="location", frame=1)
    box_root.keyframe_insert(data_path="location", frame=F(0.58))
    box_root.location = Vector((0.66, -0.02, 0.68))
    box_root.keyframe_insert(data_path="location", frame=F(0.64))
    box_root.keyframe_insert(data_path="location", frame=F(0.84))
    box_root.location = Vector((0.66, 0.38, 0.24))  # rests cleanly on bench in finale
    box_root.keyframe_insert(data_path="location", frame=F(0.90))
    ck._set_bezier_ease(box_root, "location")

    # Oak outer casing glides up during Act 5 X-ray scan to expose the glowing X-ray ghost box & spinning gear
    box_solid.location = Vector((0.0, 0.0, 0.0))
    box_solid.keyframe_insert(data_path="location", frame=1)
    box_solid.keyframe_insert(data_path="location", frame=F(0.65))
    box_solid.location = Vector((0.0, 0.0, 2.25))
    box_solid.keyframe_insert(data_path="location", frame=F(0.70))
    box_solid.keyframe_insert(data_path="location", frame=F(0.82))
    box_solid.location = Vector((0.0, 0.0, 0.0))
    box_solid.keyframe_insert(data_path="location", frame=F(0.87))
    ck._set_bezier_ease(box_solid, "location")

    # Hidden brass gear + projected radiograph shadow spin continuously
    hidden_gear.rotation_euler = Euler((0, math.radians(90), 0))
    hidden_gear.keyframe_insert(data_path="rotation_euler", frame=1)
    hidden_gear.rotation_euler = Euler((math.radians(360 * 3), math.radians(90), 0))
    hidden_gear.keyframe_insert(data_path="rotation_euler", frame=total_frames)

    shadow_gear.scale = (0.001, 0.001, 0.001)
    shadow_gear.keyframe_insert(data_path="scale", frame=1)
    shadow_gear.keyframe_insert(data_path="scale", frame=F(0.61))
    shadow_gear.scale = (1.0, 1.0, 1.0)
    shadow_gear.keyframe_insert(data_path="scale", frame=F(0.66))
    shadow_gear.keyframe_insert(data_path="scale", frame=total_frames)
    shadow_gear.rotation_euler = Euler((0, math.radians(90), 0))
    shadow_gear.keyframe_insert(data_path="rotation_euler", frame=1)
    shadow_gear.rotation_euler = Euler((math.radians(360 * 3), math.radians(90), 0))
    shadow_gear.keyframe_insert(data_path="rotation_euler", frame=total_frames)

    # E. Sleek Pulsing X-Ray Energy Wave Rings (hidden until Act 3, crisp thin pulses!)
    def _spawn_sleek_xray_rings(prefix, color, f0, f1, count=5):
        rmat = ck.make_emissive_callout(f"{prefix}_Mat", color=color, strength=7.0)
        orig = Vector((0.20, 0.0, 0.68))
        dvec = Vector((1.0, -0.04, 0.0)).normalized()
        rot_eul = dvec.to_track_quat("Z", "Y").to_euler()
        span = max(24, f1 - f0)
        for i in range(count):
            bpy.ops.mesh.primitive_torus_add(
                major_radius=0.11,
                minor_radius=0.0055,
                major_segments=48,
                minor_segments=10,
                location=orig,
                rotation=rot_eul,
            )
            r = bpy.context.active_object
            r.name = f"{prefix}_{i}"
            r.data.materials.append(rmat)
            # Hidden before emission
            r.scale = (0.001, 0.001, 0.001)
            r.keyframe_insert(data_path="scale", frame=1)
            r.keyframe_insert(data_path="scale", frame=max(1, f0 - 2))
            # Emit 3 smooth pulses across [f0, f1]
            cycles = 3
            seg = span / cycles
            for c in range(cycles):
                t0 = int(f0 + c * seg + (i / count) * (seg * 0.65))
                t1 = min(f1, int(t0 + seg * 0.55))
                if t0 >= f1:
                    continue
                r.location = orig
                r.scale = (0.55, 0.55, 0.55)
                r.keyframe_insert(data_path="location", frame=t0)
                r.keyframe_insert(data_path="scale", frame=t0)
                r.location = orig + dvec * 0.90
                r.scale = (1.65, 1.65, 1.65)
                r.keyframe_insert(data_path="location", frame=t1)
                r.keyframe_insert(data_path="scale", frame=t1)
                if t1 + 1 < f1:
                    r.scale = (0.001, 0.001, 0.001)
                    r.keyframe_insert(data_path="scale", frame=t1 + 1)
            r.scale = (0.001, 0.001, 0.001)
            r.keyframe_insert(data_path="scale", frame=min(total_frames, f1 + 2))

    _spawn_sleek_xray_rings("XRayWave_Act4", (0.16, 0.90, 1.0, 1.0), F(0.33), F(0.63), count=5)
    _spawn_sleek_xray_rings("XRayWave_Act5", (0.20, 1.0, 0.68, 1.0), F(0.62), total_frames, count=5)

    # Sleek glowing focus callout ring around the tungsten anode target (appears at Act 3)
    anode_ring = ck.add_callout_ring(
        name="AnodeCalloutRing",
        location=(0.14, 0.0, 0.68),
        rotation=(0.0, math.radians(90), 0.0),
        radius=0.22,
        color=(0.20, 0.88, 1.0, 1.0),
        f_start=F(0.30),
        f_end=total_frames,
    )
    anode_ring.scale = (0.001, 0.001, 0.001)
    anode_ring.keyframe_insert(data_path="scale", frame=1)
    anode_ring.keyframe_insert(data_path="scale", frame=F(0.28))

    # Extra living-lab animations: Galvanometer needle surges, Bunsen flame flickers, Pinion gear counter-spins
    galvo_needle = bpy.data.objects.get("Galvo_Needle")
    if galvo_needle:
        for k in range(0, 48):
            fr = max(1, int(1 + k * (total_frames - 1) / 47.0))
            surge = math.radians(-38 + 76 * (0.5 + 0.5 * math.sin(k * 1.15) * math.cos(k * 0.43)))
            galvo_needle.rotation_euler = Euler((0.0, surge, 0.0))
            galvo_needle.keyframe_insert(data_path="rotation_euler", frame=fr)
        ck._set_bezier_ease(galvo_needle, "rotation_euler")

    bunsen_flame = bpy.data.objects.get("Bunsen_Flame")
    if bunsen_flame:
        for k in range(0, 64):
            fr = max(1, int(1 + k * (total_frames - 1) / 63.0))
            sc_z = 0.85 + 0.30 * (0.5 + 0.5 * math.sin(k * 1.9))
            sc_xy = 0.92 + 0.16 * (0.5 + 0.5 * math.cos(k * 2.3))
            bunsen_flame.scale = (sc_xy, sc_xy, sc_z)
            bunsen_flame.keyframe_insert(data_path="scale", frame=fr)

    pinion_gear = bpy.data.objects.get("Box_HiddenPinionGear")
    if pinion_gear:
        pinion_gear.rotation_euler = Euler((0, math.radians(90), 0))
        pinion_gear.keyframe_insert(data_path="rotation_euler", frame=1)
        pinion_gear.rotation_euler = Euler((math.radians(-360 * 5), math.radians(90), 0))
        pinion_gear.keyframe_insert(data_path="rotation_euler", frame=total_frames)

    # 5. MOVIE-GRADE 24-SHOT CONTINUOUS CAMERA CHOREOGRAPHY (NEVER STATIC — DYNAMIC EVERY SECOND!)
    cam, target_empty = ck.create_cine_camera(
        name="CineCam",
        location=(-1.45, -3.55, 1.05),
        target=(0.0, 0.0, 0.65),
        lens_mm=38.0,
        fstop=5.6,
        use_dof=False,
    )

    # Format: (frame, cam_pos, target_pos, lens_mm)
    # 24 choreographed beats (~4.5s apart) with sweeping orbits, low-angle glides, macro tracking & whip-pans!
    cam_shots = [
        # ACT 1 (0-14%): Low-angle sweeping establishing glide across dark walnut bench & Bunsen burner -> shrouded Crookes tube
        (1,       (-1.45, -3.55, 0.95), (-0.15,  0.10, 0.62), 36.0),
        (F(0.04), (-0.55, -3.10, 1.28), ( 0.05,  0.00, 0.66), 40.0),
        (F(0.08), ( 0.55, -2.65, 1.05), ( 0.12,  0.00, 0.66), 46.0),
        (F(0.12), ( 0.95, -2.25, 0.88), ( 0.78, -0.02, 0.68), 52.0),

        # ACT 2 (14-29%): Whip-pan left to Ruhmkorff Induction Coil + crackling spark gap + surging Galvanometer!
        (F(0.16), (-0.25, -2.20, 1.18), (-0.82, -0.05, 0.44), 48.0),
        (F(0.20), (-1.55, -1.75, 0.82), (-0.95,  0.10, 0.45), 56.0),
        (F(0.24), (-0.85, -1.55, 0.72), (-0.65, -0.45, 0.24), 60.0),  # Hero close-up on Galvanometer needle & copper coils
        (F(0.28), (-1.20, -2.05, 1.32), (-0.42,  0.05, 0.62), 46.0),  # Crane-up following braided HV cable to Crookes cathode

        # ACT 3 (29-46%): 140-degree orbital hero reveal as black cardboard shield lifts & X-ray cutaway exposes glowing tube!
        (F(0.32), (-0.65, -2.35, 1.08), ( 0.00,  0.00, 0.68), 50.0),
        (F(0.36), ( 0.05, -2.05, 0.88), ( 0.06,  0.00, 0.68), 58.0),
        (F(0.40), ( 0.72, -1.95, 1.12), ( 0.08,  0.00, 0.68), 56.0),
        (F(0.45), ( 0.30, -1.75, 0.76), ( 0.14,  0.00, 0.68), 64.0),  # Tight macro on glowing tungsten anode hotspot

        # ACT 4 (46-61%): Dynamic tracking shot riding alongside pulsing X-ray wave rings into the glowing emerald screen!
        (F(0.50), ( 0.15, -2.30, 1.02), ( 0.50,  0.00, 0.68), 48.0),
        (F(0.54), ( 0.68, -2.00, 0.86), ( 0.85, -0.02, 0.68), 54.0),
        (F(0.58), ( 1.35, -1.90, 1.15), ( 1.08, -0.04, 0.68), 58.0),
        (F(0.61), ( 0.55, -2.45, 0.92), ( 0.72, -0.02, 0.68), 46.0),

        # ACT 5 (61-82%): Locked Oak Box X-Ray Scan — dramatic low-angle orbit showing cutaway gears & live radiograph shadow!
        (F(0.65), ( 0.15, -2.25, 0.98), ( 0.68, -0.02, 0.68), 52.0),
        (F(0.70), ( 0.65, -1.85, 0.82), ( 0.72, -0.02, 0.68), 60.0),  # Macro on spinning brass gear train inside X-ray ghost box
        (F(0.75), ( 1.25, -2.05, 1.16), ( 0.88, -0.03, 0.68), 52.0),  # Angle showing BOTH spinning gears AND dark screen shadow
        (F(0.80), ( 0.35, -2.50, 1.28), ( 0.72,  0.00, 0.68), 44.0),

        # ACT 6-7 (82-100%): Grand Victorian Lab Panorama — sweeping crane pull-back & hero orbit revealing blueprint, shelves & moonlit window!
        (F(0.85), (-0.85, -3.15, 1.48), ( 0.10,  0.40, 0.92), 36.0),
        (F(0.90), (-1.40, -3.35, 1.65), ( 0.25,  0.65, 1.12), 34.0),  # Full lab reveal: window god-rays, blueprint chart, microscope, shelves
        (F(0.95), ( 0.45, -3.45, 1.42), ( 0.00,  0.15, 0.75), 36.0),
        (total_frames, (1.45, -3.10, 1.18), (-0.05, 0.05, 0.68), 38.0),
    ]

    for fr, cloc, tloc, lmm in cam_shots:
        cam.location = Vector(cloc)
        cam.keyframe_insert(data_path="location", frame=fr)
        target_empty.location = Vector(tloc)
        target_empty.keyframe_insert(data_path="location", frame=fr)
        cam.data.lens = lmm
        cam.data.keyframe_insert(data_path="lens", frame=fr)

    ck._set_bezier_ease(cam, "location")
    ck._set_bezier_ease(target_empty, "location")
    ck.add_micro_handheld_drift(cam, strength=0.016, scale=18.0)

    # 6. Optional 4-keyframe fast preview render (for visual QA)
    if preview_dir:
        os.makedirs(preview_dir, exist_ok=True)
        ck.configure_vertical_render(scene, width=432, height=768, fps=fps, samples=16, engine="CYCLES", use_denoising=True)
        scene.cycles.max_bounces = 4
        preview_frames = [F(0.08), F(0.24), F(0.42), F(0.72)]
        for idx, frame_num in enumerate(preview_frames):
            scene.frame_set(frame_num)
            scene.render.filepath = os.path.join(preview_dir, f"preview_{idx}.png")
            bpy.ops.render.render(write_still=True)

    # Restore full 1080x1920 production render settings before saving .blend
    ck.configure_vertical_render(scene, width=1080, height=1920, fps=fps, samples=24, engine="CYCLES", use_denoising=True)
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.volume_bounces = 0
    scene.cycles.adaptive_threshold = 0.04

    os.makedirs(os.path.dirname(os.path.abspath(out_blend_path)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=out_blend_path)
    print(f"[XRayScene] Saved {out_blend_path} ({total_frames} frames @ {fps} fps)")


if __name__ == "__main__":
    argv = sys.argv
    extra = argv[argv.index("--") + 1:] if "--" in argv else []
    if not extra:
        raise SystemExit("Usage: blender -b -P build_xray_scene.py -- <out_blend_path> [preview_dir] [total_frames] [fps]")
    out_blend = extra[0]
    prev_dir = extra[1] if len(extra) >= 2 and extra[1] not in ("", "none", "None") else None
    t_frames = int(extra[2]) if len(extra) >= 3 else 2460
    v_fps = int(extra[3]) if len(extra) >= 4 else 24

    # Auto-read exact total_frames & fps from sibling episode_plan.json if present
    plan_candidate = os.path.join(os.path.dirname(os.path.abspath(out_blend)), "episode_plan.json")
    if len(extra) < 3 and os.path.exists(plan_candidate):
        with open(plan_candidate, "r", encoding="utf-8") as f:
            pl_data = json.load(f)
        t_frames = int(pl_data.get("total_frames", t_frames))
        v_fps = int(pl_data.get("fps", v_fps))

    build_scene(out_blend, prev_dir, total_frames=t_frames, fps=v_fps)
