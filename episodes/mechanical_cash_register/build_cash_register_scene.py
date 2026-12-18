"""
episodes/mechanical_cash_register/build_cash_register_scene.py
==============================================================
Builds the cinema-grade hybrid Zack D. Films Realism x Video 2 "Accidental Invention" 3D scene:
"How You Accidentally Invented the Mechanical Cash Register"

- 100% Zero-Human, ultra-detailed mechanical & sculpted Victorian geometry via Blender bpy + bmesh:
  - Walnut shop counter desk with beveled edge, subtle brass inlay rail & dark studio sweep
  - Beat 1: Compartmented walnut cash box + milled gold & silver coin stacks + dropping coins
  - Beat 2: Open-truss cast-iron stanchions (bronze bearings + hex bolts) + Hero $5 ivory keycap
            with stepped brass bezel + pivoted brushed steel lever
  - Beat 3: Vertical push rod + brass-framed $5 serif enamel price indicator flag
  - Beat 4: Domino-pop full 12-key staggered vintage keyboard + 12 price flags
  - Beat 5: Real 14-tooth curved sector gear + steel fulcrum axle + bronze bushings
  - Beat 6: 4 real 20-tooth engraved brass adding wheels (0-9 serif digits) on horizontal axle
  - Beat 7: Macro carry tooth & spring-loaded carry pawl (09 -> 10 tick)
  - Beat 8: Sliding compartmented walnut cash drawer on steel rails + helical rear
            coiled ejection spring + universal release bar + pivoting steel latch
  - Beat 9: Unobstructed hero macro on lathe-turned brass dome bell + coiled striker spring
            + clapper hammer + golden shockwave ring
  - Beat 10: Receipt paper spool + advancing printed ledger strip + dual-spool woven ink
             ribbon + knurled brass thumbscrews + stamping platen hammer
  - Beat 11: Full synchronized chain-reaction sale!
  - Beat 12: Sculpted antique National Cash Register Victorian brass & teal-enamel housing
             (stepped plinth, scroll feet, fluted corner pilasters, ornate embossed side panels,
             veined marble change ledge with brass gallery rail, tall glass price-flag marquee
             framing the $5 flag cleanly inside, stepped pediment crown) + smooth cutaway!
- Continuous single-take orbital camera (25 smooth Bezier keyframes, unobstructed hero angles).
- Writes build/beat_highlights.json for texture-preserving red/amber active-part highlights.

Usage:
  blender -b -P episodes/mechanical_cash_register/build_cash_register_scene.py -- build/episode.blend none
"""

import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

# ==============================================================================
# SCENE & MATERIAL HELPERS
# ==============================================================================

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_mat(name, base_color=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.35, emission=None, emit_strength=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission is not None and "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    return mat


def add_bevel(obj, width=0.0025, segments=3):
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(30.0)


def link_obj(obj, mat=None, smooth=True):
    bpy.context.collection.objects.link(obj)
    if mat is not None:
        if len(obj.data.materials) == 0:
            obj.data.materials.append(mat)
        else:
            obj.data.materials[0] = mat
    if smooth and obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def make_box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, bevel=0.0022):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    link_obj(obj, mat, smooth=False)
    if bevel > 0:
        add_bevel(obj, width=bevel, segments=3)
    return obj


def make_cyl(name, radius, depth, loc=(0, 0, 0), rot=(0, 0, 0), segs=32, mat=None, bevel=0.0012):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=depth)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    link_obj(obj, mat, smooth=True)
    if bevel > 0:
        add_bevel(obj, width=bevel, segments=2)
    return obj


def make_hex_bolt(name, radius=0.0055, height=0.0045, loc=(0, 0, 0), rot=(0, 0, 0), mat=None):
    """Machined hexagonal bolt head for mechanical micro-realism."""
    return make_cyl(name, radius=radius, depth=height, loc=loc, rot=rot, segs=6, mat=mat, bevel=0.0006)


def make_gear(name, teeth=20, radius=0.045, tooth_depth=0.007, thickness=0.014, bore=0.010, arc_fraction=1.0, loc=(0, 0, 0), rot=(0, 0, 0), mat=None):
    """Creates a real mechanical spur gear or curved toothed sector gear via bmesh."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    total_ang = 2.0 * math.pi * arc_fraction
    steps = teeth * 4
    half_t = thickness * 0.5

    outer_top = []
    outer_bot = []
    inner_top = []
    inner_bot = []

    r_root = radius - tooth_depth * 0.5
    r_tip = radius + tooth_depth * 0.5

    n_pts = steps if arc_fraction >= 0.999 else steps + 1
    for i in range(n_pts):
        ang = -total_ang * 0.5 + (i / max(1, steps)) * total_ang
        phase = i % 4
        r = r_tip if phase in (1, 2) else r_root
        cx, cy = math.cos(ang), math.sin(ang)
        outer_top.append(bm.verts.new((r * cx, r * cy, half_t)))
        outer_bot.append(bm.verts.new((r * cx, r * cy, -half_t)))
        inner_top.append(bm.verts.new((bore * cx, bore * cy, half_t)))
        inner_bot.append(bm.verts.new((bore * cx, bore * cy, -half_t)))

    bm.verts.ensure_lookup_table()
    loop_count = n_pts if arc_fraction >= 0.999 else n_pts - 1
    for i in range(loop_count):
        j = (i + 1) % n_pts
        bm.faces.new((inner_top[i], outer_top[i], outer_top[j], inner_top[j]))
        bm.faces.new((inner_bot[j], outer_bot[j], outer_bot[i], inner_bot[i]))
        bm.faces.new((outer_top[i], outer_bot[i], outer_bot[j], outer_top[j]))
        bm.faces.new((inner_bot[i], inner_top[i], inner_top[j], inner_bot[j]))

    if arc_fraction < 0.999:
        bm.faces.new((inner_bot[0], outer_bot[0], outer_top[0], inner_top[0]))
        bm.faces.new((outer_bot[-1], inner_bot[-1], inner_top[-1], outer_top[-1]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    link_obj(obj, mat, smooth=False)
    add_bevel(obj, width=0.0009, segments=2)
    return obj


def make_helical_spring(name, radius=0.018, wire_r=0.0032, length=0.095, coils=7, segs_per_coil=18, ring_segs=10, loc=(0, 0, 0), rot=(0, 0, 0), mat=None):
    """Builds a real 3D coiled helical metal spring along local +Y."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    total_pts = coils * segs_per_coil + 1
    rings = []

    for i in range(total_pts):
        u = i / (total_pts - 1)
        theta = u * coils * 2.0 * math.pi
        cx = radius * math.cos(theta)
        cz = radius * math.sin(theta)
        cy = u * length
        center = Vector((cx, cy, cz))

        tx = -radius * math.sin(theta) * coils * 2.0 * math.pi
        tz = radius * math.cos(theta) * coils * 2.0 * math.pi
        ty = length
        tang = Vector((tx, ty, tz)).normalized()
        rad_dir = Vector((math.cos(theta), 0.0, math.sin(theta))).normalized()
        binorm = tang.cross(rad_dir).normalized()

        ring = []
        for k in range(ring_segs):
            phi = (k / ring_segs) * 2.0 * math.pi
            pt = center + (rad_dir * math.cos(phi) + binorm * math.sin(phi)) * wire_r
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(ring_segs):
            kn = (k + 1) % ring_segs
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    link_obj(obj, mat, smooth=True)
    return obj


def make_dome_bell(name, radius=0.058, height=0.045, loc=(0, 0, 0), mat=None):
    """Builds a lathe-turned antique hemispherical brass dome bell with flared acoustic rim lip."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    segs = 48
    # Profile points (r_scale, z_scale) with subtle flared bottom bell lip + shoulder
    profile = [
        (1.06, 0.00),
        (1.08, 0.06),
        (1.02, 0.14),
        (0.98, 0.25),
        (0.92, 0.42),
        (0.82, 0.60),
        (0.68, 0.76),
        (0.50, 0.88),
        (0.30, 0.96),
        (0.14, 0.995),
        (0.04, 1.00),
    ]
    rings = []
    for rs, zs in profile:
        r = max(0.0015, radius * rs)
        z = height * zs
        ring = []
        for s in range(segs):
            th = (s / segs) * 2.0 * math.pi
            ring.append(bm.verts.new((r * math.cos(th), r * math.sin(th), z)))
        rings.append(ring)

    for i in range(len(rings) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    link_obj(obj, mat, smooth=True)
    return obj


def make_open_stanchion(prefix, x_pos, mat_iron, mat_brass, appear_frame):
    """Machined open-truss Victorian cast-iron side frame (never blocks internal bell or gears!)."""
    parts = [
        # Bottom flange rail bolted to deck
        make_box(f"{prefix}_BotRail", (0.018, 0.36, 0.018), loc=(x_pos, 0.03, 0.148), mat=mat_iron, bevel=0.002),
        # Top stepped arch rail supporting axles
        make_box(f"{prefix}_TopRail", (0.016, 0.30, 0.018), loc=(x_pos, 0.05, 0.312), mat=mat_iron, bevel=0.002),
        # Front & rear machined pillars
        make_box(f"{prefix}_FrontPost", (0.016, 0.022, 0.165), loc=(x_pos, -0.095, 0.230), mat=mat_iron, bevel=0.002),
        make_box(f"{prefix}_RearPost", (0.016, 0.022, 0.165), loc=(x_pos, 0.185, 0.230), mat=mat_iron, bevel=0.002),
        # Diagonal machined web brace
        make_box(f"{prefix}_DiagWeb", (0.012, 0.26, 0.016), loc=(x_pos, 0.045, 0.230), rot=(math.radians(26.0), 0, 0), mat=mat_iron, bevel=0.0015),
        # Bronze axle bearing collars
        make_cyl(f"{prefix}_BearingMain", 0.017, 0.024, loc=(x_pos, 0.04, 0.245), rot=(0, math.pi * 0.5, 0), mat=mat_brass, bevel=0.0015),
        make_cyl(f"{prefix}_BearingWheel", 0.017, 0.024, loc=(x_pos, 0.13, 0.305), rot=(0, math.pi * 0.5, 0), mat=mat_brass, bevel=0.0015),
        # Hex mounting bolts along flange
        make_hex_bolt(f"{prefix}_Bolt1", loc=(x_pos, -0.095, 0.160), mat=mat_brass),
        make_hex_bolt(f"{prefix}_Bolt2", loc=(x_pos, 0.045, 0.160), mat=mat_brass),
        make_hex_bolt(f"{prefix}_Bolt3", loc=(x_pos, 0.185, 0.160), mat=mat_brass),
    ]
    for p in parts:
        kf_pop_in(p, appear_frame, pop_frames=12)
    return parts


# ==============================================================================
# ANIMATION HELPERS (DOMINO POP, KEY PRESS, SMOOTH INTERPOLATION)
# ==============================================================================

def kf_pop_in(obj, appear_frame, pop_frames=8, target_scale=(1.0, 1.0, 1.0)):
    """Snappy Video-2 style spring scale pop-in from zero to full scale."""
    f0 = max(1, appear_frame - 1)
    f_over = appear_frame + max(2, int(pop_frames * 0.65))
    f_end = appear_frame + pop_frames
    sx, sy, sz = target_scale

    obj.scale = (0.0001, 0.0001, 0.0001)
    obj.keyframe_insert("scale", frame=1)
    obj.keyframe_insert("scale", frame=f0)

    obj.scale = (sx * 1.12, sy * 1.12, sz * 1.12)
    obj.keyframe_insert("scale", frame=f_over)

    obj.scale = (sx, sy, sz)
    obj.keyframe_insert("scale", frame=f_end)


def set_bezier(obj):
    if not obj.animation_data or not obj.animation_data.action:
        return
    for fc in obj.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"


# ==============================================================================
# MAIN SCENE BUILDER
# ==============================================================================

def build_scene(out_blend):
    clear_scene()
    scene = bpy.context.scene

    build_dir = os.path.dirname(os.path.abspath(out_blend))
    plan_path = os.path.join(build_dir, "episode_plan.json")
    fps = int(os.environ.get("VIDEO_FPS", "30"))
    total_frames = 3450  # default ~115s @ 30fps
    if os.path.exists(plan_path):
        with open(plan_path, "r", encoding="utf-8") as f:
            plan = json.load(f)
        fps = int(plan.get("fps", fps))
        total_frames = int(plan.get("total_frames", total_frames))

    scene.render.fps = fps
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.frame_start = 1
    scene.frame_end = total_frames

    def F(frac):
        return max(1, min(total_frames, int(round(1 + frac * (total_frames - 1)))))

    # --- Materials (matched to export_glb_from_blend.py 1024px PBR + Normal + Roughness!) ---
    m_walnut = get_mat("Mat_WalnutDesk", (0.20, 0.10, 0.05, 1.0), metallic=0.0, roughness=0.32)
    m_oak = get_mat("Mat_OakDrawer", (0.28, 0.16, 0.08, 1.0), metallic=0.0, roughness=0.36)
    m_brass = get_mat("Mat_BrassOrnate", (0.82, 0.64, 0.24, 1.0), metallic=0.92, roughness=0.22)
    m_brass_relief = get_mat("Mat_BrassRelief", (0.80, 0.62, 0.22, 1.0), metallic=0.92, roughness=0.24)
    m_brass_bright = get_mat("Mat_BrassBright", (0.95, 0.79, 0.34, 1.0), metallic=0.96, roughness=0.14)
    m_steel = get_mat("Mat_BrushedSteel", (0.72, 0.76, 0.81, 1.0), metallic=0.93, roughness=0.22)
    m_iron = get_mat("Mat_CastIronFrame", (0.14, 0.15, 0.17, 1.0), metallic=0.72, roughness=0.42)
    m_teal = get_mat("Mat_TealEnamel", (0.07, 0.38, 0.44, 1.0), metallic=0.22, roughness=0.16)
    m_ivory = get_mat("Mat_IvoryKeycap", (0.94, 0.90, 0.80, 1.0), metallic=0.02, roughness=0.20)
    m_herokey5 = get_mat("Mat_HeroKeycap5", (0.94, 0.90, 0.80, 1.0), metallic=0.02, roughness=0.18)
    m_marble = get_mat("Mat_MarbleLedge", (0.90, 0.88, 0.84, 1.0), metallic=0.0, roughness=0.14)
    m_ribbon = get_mat("Mat_InkRibbon", (0.06, 0.06, 0.08, 1.0), metallic=0.05, roughness=0.72)
    m_receipt = get_mat("Mat_ReceiptPaper", (0.94, 0.91, 0.84, 1.0), metallic=0.0, roughness=0.78)
    m_flag5 = get_mat("Mat_PriceFlag5", (0.06, 0.14, 0.12, 1.0), metallic=0.18, roughness=0.22)
    m_digits = get_mat("Mat_WheelDigits", (0.84, 0.67, 0.26, 1.0), metallic=0.88, roughness=0.24)
    m_gold = get_mat("Mat_GoldCoin", (0.96, 0.78, 0.24, 1.0), metallic=0.96, roughness=0.15)
    m_silver = get_mat("Mat_SilverCoin", (0.86, 0.89, 0.93, 1.0), metallic=0.96, roughness=0.17)
    m_glass = get_mat("Mat_Marquee_Glass", (0.90, 0.97, 1.0, 1.0), metallic=0.0, roughness=0.03)
    m_glass.blend_method = "BLEND"
    _gbsdf = m_glass.node_tree.nodes.get("Principled BSDF")
    if _gbsdf:
        _gbsdf.inputs["Alpha"].default_value = 0.12
        if "Transmission" in _gbsdf.inputs:
            _gbsdf.inputs["Transmission"].default_value = 0.92
    m_ring = get_mat("Mat_BellRing_Shockwave", (1.0, 0.84, 0.28, 1.0), emission=(1.0, 0.84, 0.28, 1.0), emit_strength=3.2)
    # v3 Denomination Keycaps & Price Flags (all engraved via PIL!)
    m_flag_5c = get_mat("Mat_Flag_5c", (0.08, 0.24, 0.26, 1.0), metallic=0.18, roughness=0.22)
    m_flag_25c = get_mat("Mat_Flag_25c", (0.08, 0.24, 0.26, 1.0), metallic=0.18, roughness=0.22)
    m_flag_1d = get_mat("Mat_Flag_1d", (0.08, 0.24, 0.26, 1.0), metallic=0.18, roughness=0.22)
    m_flag_2d = get_mat("Mat_Flag_2d", (0.08, 0.24, 0.26, 1.0), metallic=0.18, roughness=0.22)
    m_flag_10d = get_mat("Mat_Flag_10d", (0.08, 0.24, 0.26, 1.0), metallic=0.18, roughness=0.22)
    flag_mats_by_col = [m_flag_5c, m_flag_25c, m_flag_1d, m_flag5, m_flag_2d, m_flag_10d]

    m_key_5c = get_mat("Mat_Keycap_5c", (0.93, 0.89, 0.80, 1.0), metallic=0.02, roughness=0.18)
    m_key_25c = get_mat("Mat_Keycap_25c", (0.93, 0.89, 0.80, 1.0), metallic=0.02, roughness=0.18)
    m_key_1d = get_mat("Mat_Keycap_1d", (0.93, 0.89, 0.80, 1.0), metallic=0.02, roughness=0.18)
    m_key_2d = get_mat("Mat_Keycap_2d", (0.93, 0.89, 0.80, 1.0), metallic=0.02, roughness=0.18)
    m_key_10d = get_mat("Mat_Keycap_10d", (0.08, 0.36, 0.40, 1.0), metallic=0.15, roughness=0.18)
    m_key_nosale = get_mat("Mat_Keycap_NoSale", (0.08, 0.36, 0.40, 1.0), metallic=0.15, roughness=0.18)
    key_mats_row0 = [m_key_5c, m_key_25c, m_key_1d, m_herokey5, m_key_2d, m_key_10d]
    key_mats_row1 = [m_key_nosale, m_key_5c, m_key_25c, m_key_1d, m_key_2d, m_key_10d]

    # v3 Craftsmanship & Background Environment Materials
    m_national = get_mat("Mat_NationalPlaque", (0.82, 0.64, 0.22, 1.0), metallic=0.88, roughness=0.22)
    m_drawer_plaque = get_mat("Mat_DrawerPlaque", (0.84, 0.66, 0.24, 1.0), metallic=0.92, roughness=0.22)
    m_stamp_paid = get_mat("Mat_StampPaid", (0.94, 0.91, 0.85, 1.0), metallic=0.0, roughness=0.78)
    m_bill = get_mat("Mat_DollarBill", (0.76, 0.82, 0.70, 1.0), metallic=0.0, roughness=0.78)
    m_copper = get_mat("Mat_CopperCoin", (0.76, 0.38, 0.20, 1.0), metallic=0.94, roughness=0.22)
    m_leather_red = get_mat("Mat_LeatherRed", (0.36, 0.08, 0.07, 1.0), metallic=0.0, roughness=0.52)
    m_leather_navy = get_mat("Mat_LeatherNavy", (0.08, 0.13, 0.26, 1.0), metallic=0.0, roughness=0.52)
    m_ebonite = get_mat("Mat_Ebonite", (0.04, 0.04, 0.05, 1.0), metallic=0.10, roughness=0.20)
    m_cork = get_mat("Mat_Cork", (0.48, 0.34, 0.20, 1.0), metallic=0.0, roughness=0.82)
    m_wainscot = get_mat("Mat_Wainscot", (0.14, 0.08, 0.04, 1.0), metallic=0.0, roughness=0.40)
    m_patent = get_mat("Mat_PatentFrame", (0.10, 0.22, 0.32, 1.0), metallic=0.0, roughness=0.65)
    m_lamp_green = get_mat("Mat_EnamelGreen", (0.04, 0.32, 0.16, 1.0), metallic=0.15, roughness=0.12)
    m_lamp_bulb = get_mat("Mat_LampBulb_Warm", (1.0, 0.86, 0.56, 1.0), emission=(1.0, 0.82, 0.45, 1.0), emit_strength=6.5)
    m_amber_glass = get_mat("Mat_AmberBottle_Glass", (0.58, 0.26, 0.04, 1.0), metallic=0.05, roughness=0.08)
    m_amber_glass.blend_method = "BLEND"
    if m_amber_glass.node_tree.nodes.get("Principled BSDF"):
        m_amber_glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.65
    m_emerald_glass = get_mat("Mat_EmeraldBottle_Glass", (0.06, 0.38, 0.22, 1.0), metallic=0.05, roughness=0.08)
    m_emerald_glass.blend_method = "BLEND"
    if m_emerald_glass.node_tree.nodes.get("Principled BSDF"):
        m_emerald_glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.65

    # ==========================================================================
    # STUDIO DESK ENVIRONMENT (ZACK D. FILMS CLEAN RICH WALNUT COUNTER)
    # ==========================================================================
    make_box("Desk_WalnutTop", (2.8, 1.9, 0.065), loc=(0.0, 0.05, -0.0325), mat=m_walnut, bevel=0.008)
    make_box("Desk_FrontTrim", (2.82, 0.028, 0.072), loc=(0.0, -0.89, -0.036), mat=m_brass, bevel=0.003)
    make_box("Desk_BrassInlayL", (0.012, 1.75, 0.004), loc=(-0.62, 0.05, 0.001), mat=m_brass_bright, bevel=0.001)
    make_box("Desk_BrassInlayR", (0.012, 1.75, 0.004), loc=(0.62, 0.05, 0.001), mat=m_brass_bright, bevel=0.001)

    # --- 1900s GENERAL STORE / APOTHECARY COUNTER PROPS (SAFE OUTSIDE ORBIT RADIUS) ---
    # Left Counter: Vintage Green-Glass Banker's Lamp (warm studio accent)
    make_cyl("Bg_BankerLamp_Base", 0.085, 0.024, loc=(-0.82, 0.22, 0.012), segs=32, mat=m_brass_relief, bevel=0.004)
    make_cyl("Bg_BankerLamp_Collar", 0.036, 0.022, loc=(-0.82, 0.22, 0.032), segs=24, mat=m_brass_bright, bevel=0.003)
    make_cyl("Bg_BankerLamp_Stem", 0.014, 0.32, loc=(-0.82, 0.22, 0.195), segs=20, mat=m_brass_bright, bevel=0.002)
    make_box("Bg_BankerLamp_Arm", (0.095, 0.018, 0.018), loc=(-0.78, 0.19, 0.355), rot=(0, 0, math.radians(-28)), mat=m_brass, bevel=0.003)
    make_cyl("Bg_BankerLamp_Hood", 0.072, 0.19, loc=(-0.74, 0.17, 0.355), rot=(0, math.pi * 0.5, math.radians(-28)), segs=24, mat=m_lamp_green, bevel=0.004)
    make_box("Bg_BankerLamp_HoodTrim", (0.195, 0.012, 0.012), loc=(-0.74, 0.12, 0.322), rot=(0, 0, math.radians(-28)), mat=m_brass_bright, bevel=0.002)
    make_cyl("Bg_BankerLamp_Bulb", 0.024, 0.042, loc=(-0.74, 0.17, 0.328), segs=18, mat=m_lamp_bulb, bevel=0.004)

    # Left Counter: Stacked Leather-Bound Accounting Ledgers + Brass Inkwell
    make_box("Bg_Ledger_Bottom", (0.24, 0.30, 0.034), loc=(-0.74, -0.22, 0.017), rot=(0, 0, math.radians(11)), mat=m_leather_navy, bevel=0.004)
    make_box("Bg_Ledger_Pages1", (0.224, 0.284, 0.024), loc=(-0.738, -0.22, 0.017), rot=(0, 0, math.radians(11)), mat=m_receipt, bevel=0.001)
    make_box("Bg_Ledger_Top", (0.22, 0.28, 0.030), loc=(-0.72, -0.21, 0.049), rot=(0, 0, math.radians(-6)), mat=m_leather_red, bevel=0.004)
    make_box("Bg_Ledger_Pages2", (0.205, 0.265, 0.020), loc=(-0.718, -0.21, 0.049), rot=(0, 0, math.radians(-6)), mat=m_receipt, bevel=0.001)
    make_box("Bg_Inkwell_Base", (0.064, 0.064, 0.012), loc=(-0.60, -0.34, 0.006), mat=m_brass_relief, bevel=0.002)
    make_cyl("Bg_Inkwell_Jar", 0.024, 0.042, loc=(-0.60, -0.34, 0.032), segs=16, mat=m_amber_glass, bevel=0.002)
    make_cyl("Bg_Inkwell_Cap", 0.018, 0.014, loc=(-0.60, -0.34, 0.058), segs=16, mat=m_brass_bright, bevel=0.002)
    make_cyl("Bg_FountainPen", 0.0055, 0.17, loc=(-0.56, -0.26, 0.008), rot=(math.radians(88), 0, math.radians(32)), mat=m_ebonite, bevel=0.001)

    # Right Counter: Turned Brass Coin Dish + Vintage Coin Stacks + Brass Weight
    make_cyl("Bg_CoinDish_Base", 0.082, 0.014, loc=(0.74, -0.14, 0.007), segs=32, mat=m_brass_relief, bevel=0.003)
    make_cyl("Bg_CoinDish_Rim", 0.088, 0.008, loc=(0.74, -0.14, 0.016), segs=32, mat=m_brass_bright, bevel=0.002)
    for ci in range(6):
        make_cyl(f"Bg_CounterCoinA_{ci}", 0.019, 0.0042, loc=(0.72, -0.15, 0.016 + ci * 0.0044), segs=24, mat=m_gold, bevel=0.0006)
    for ci in range(4):
        make_cyl(f"Bg_CounterCoinB_{ci}", 0.020, 0.0042, loc=(0.77, -0.12, 0.016 + ci * 0.0044), segs=24, mat=m_silver, bevel=0.0006)
    for ci in range(5):
        make_cyl(f"Bg_CounterCoinC_{ci}", 0.016, 0.0038, loc=(0.74, -0.18, 0.016 + ci * 0.0040), segs=24, mat=m_copper, bevel=0.0006)
    # Brass apothecary calibration weight on right rear counter
    make_cyl("Bg_BrassWeight_Body", 0.036, 0.068, loc=(0.78, 0.18, 0.034), segs=28, mat=m_brass, bevel=0.004)
    make_cyl("Bg_BrassWeight_Knob", 0.016, 0.024, loc=(0.78, 0.18, 0.078), segs=20, mat=m_brass_bright, bevel=0.003)

    # Depth-Layered Victorian Wainscot Backdrop & Apothecary Shelves (y = 1.05..1.18, clear of all cameras!)
    make_box("Bg_BackWall_Lower", (3.6, 0.04, 0.56), loc=(0.0, 1.18, 0.25), mat=m_wainscot, bevel=0.004)
    make_box("Bg_BackWall_ChairRail", (3.6, 0.075, 0.042), loc=(0.0, 1.15, 0.54), mat=m_walnut, bevel=0.005)
    make_box("Bg_BackWall_Upper", (3.6, 0.04, 1.20), loc=(0.0, 1.20, 1.14), mat=m_teal, bevel=0.0)
    # Wall wainscot pilasters for rich architectural shadow rhythm
    for wx in (-1.35, -0.82, -0.28, 0.28, 0.82, 1.35):
        make_box(f"Bg_WallPilaster_{wx:.2f}", (0.055, 0.035, 0.52), loc=(wx, 1.155, 0.25), mat=m_walnut, bevel=0.003)
    # Walnut apothecary wall shelf + brass brackets
    make_box("Bg_WallShelf", (2.6, 0.22, 0.028), loc=(0.0, 1.07, 0.72), mat=m_walnut, bevel=0.004)
    for bx in (-0.95, -0.35, 0.35, 0.95):
        make_box(f"Bg_ShelfBracket_{bx:.2f}", (0.022, 0.16, 0.11), loc=(bx, 1.09, 0.65), mat=m_brass, bevel=0.002)
    # Framed 1884 Cash Register Patent Blueprint centered on back wall
    make_box("Bg_PatentFrame_Outer", (0.54, 0.028, 0.54), loc=(0.0, 1.16, 1.06), mat=m_walnut, bevel=0.005)
    make_box("Bg_PatentFrame_BrassTrim", (0.48, 0.032, 0.48), loc=(0.0, 1.156, 1.06), mat=m_brass_bright, bevel=0.002)
    make_box("Bg_PatentFrame_Art", (0.44, 0.034, 0.44), loc=(0.0, 1.154, 1.06), mat=m_patent, bevel=0.0)
    # Amber & emerald apothecary glass bottles & brass canisters along the shelf
    shelf_items = [
        (-0.92, 0.042, 0.15, m_amber_glass, True),
        (-0.78, 0.034, 0.12, m_emerald_glass, True),
        (-0.62, 0.052, 0.14, m_brass, False),
        (-0.46, 0.036, 0.13, m_amber_glass, True),
        (0.46, 0.038, 0.14, m_emerald_glass, True),
        (0.62, 0.052, 0.14, m_brass, False),
        (0.78, 0.034, 0.12, m_amber_glass, True),
        (0.92, 0.044, 0.16, m_emerald_glass, True),
    ]
    for si, (sx, sr, sh, smat, is_bottle) in enumerate(shelf_items):
        make_cyl(f"Bg_ShelfJar_{si}", sr, sh, loc=(sx, 1.05, 0.734 + sh * 0.5), segs=22, mat=smat, bevel=0.004)
        if is_bottle:
            make_cyl(f"Bg_ShelfNeck_{si}", sr * 0.42, 0.035, loc=(sx, 1.05, 0.734 + sh + 0.015), segs=18, mat=smat, bevel=0.002)
            make_cyl(f"Bg_ShelfCork_{si}", sr * 0.36, 0.022, loc=(sx, 1.05, 0.734 + sh + 0.038), segs=16, mat=m_cork, bevel=0.002)
        else:
            make_cyl(f"Bg_ShelfLid_{si}", sr * 1.04, 0.018, loc=(sx, 1.05, 0.734 + sh + 0.008), segs=22, mat=m_brass_bright, bevel=0.003)

    # ==========================================================================
    # BEAT 1 & 8: SLIDING COMPARTMENTED WALNUT CASH DRAWER + COINS + RAILS
    # ==========================================================================
    drawer_root = bpy.data.objects.new("Drawer_Root", None)
    bpy.context.collection.objects.link(drawer_root)
    drawer_root.location = (0.0, 0.0, 0.0)

    d_parts = [
        make_box("Drawer_Bottom", (0.50, 0.38, 0.014), loc=(0.0, 0.0, 0.012), mat=m_oak, bevel=0.002),
        make_box("Drawer_FrontWall", (0.52, 0.022, 0.105), loc=(0.0, -0.195, 0.060), mat=m_oak, bevel=0.0035),
        make_box("Drawer_FrontTrimTop", (0.526, 0.026, 0.010), loc=(0.0, -0.196, 0.110), mat=m_brass_bright, bevel=0.002),
        make_box("Drawer_FrontTrimBot", (0.526, 0.026, 0.010), loc=(0.0, -0.196, 0.012), mat=m_brass, bevel=0.002),
        make_box("Drawer_BackWall", (0.50, 0.016, 0.095), loc=(0.0, 0.188, 0.056), mat=m_oak, bevel=0.002),
        make_box("Drawer_LeftWall", (0.016, 0.38, 0.095), loc=(-0.246, 0.0, 0.056), mat=m_oak, bevel=0.002),
        make_box("Drawer_RightWall", (0.016, 0.38, 0.095), loc=(0.246, 0.0, 0.056), mat=m_oak, bevel=0.002),
        # Internal wooden coin dividers with brass cap strips
        make_box("Drawer_Div1", (0.010, 0.35, 0.065), loc=(-0.12, 0.0, 0.048), mat=m_oak, bevel=0.0015),
        make_box("Drawer_Div2", (0.010, 0.35, 0.065), loc=(0.0, 0.0, 0.048), mat=m_oak, bevel=0.0015),
        make_box("Drawer_Div3", (0.010, 0.35, 0.065), loc=(0.12, 0.0, 0.048), mat=m_oak, bevel=0.0015),
        make_box("Drawer_DivCap1", (0.012, 0.352, 0.005), loc=(-0.12, 0.0, 0.081), mat=m_brass, bevel=0.001),
        make_box("Drawer_DivCap2", (0.012, 0.352, 0.005), loc=(0.0, 0.0, 0.081), mat=m_brass, bevel=0.001),
        make_box("Drawer_DivCap3", (0.012, 0.352, 0.005), loc=(0.12, 0.0, 0.081), mat=m_brass, bevel=0.001),
        # Ornate sculpted brass pull handle & escutcheon plate
        make_box("Drawer_BrassPlate", (0.225, 0.008, 0.044), loc=(0.0, -0.209, 0.076), mat=m_drawer_plaque, bevel=0.0025),
        make_cyl("Drawer_BrassKnob", 0.011, 0.022, loc=(0.0, -0.222, 0.030), rot=(math.pi * 0.5, 0, 0), mat=m_brass_bright, bevel=0.0025),
        make_hex_bolt("Drawer_PlateBoltL", radius=0.0035, height=0.004, loc=(-0.102, -0.214, 0.076), rot=(math.pi * 0.5, 0, 0), mat=m_brass_bright),
        make_hex_bolt("Drawer_PlateBoltR", radius=0.0035, height=0.004, loc=(0.102, -0.214, 0.076), rot=(math.pi * 0.5, 0, 0), mat=m_brass_bright),
    ]
    for p in d_parts:
        p.parent = drawer_root

    # Stacked realistic gold & silver coins inside the cash drawer!
    coin_stacks = [
        (-0.18, -0.06, 7, m_gold, 0.0185),
        (-0.17, 0.05, 5, m_silver, 0.0205),
        (-0.06, -0.05, 8, m_gold, 0.019),
        (-0.05, 0.06, 5, m_silver, 0.0175),
        (0.06, -0.04, 7, m_silver, 0.020),
        (0.07, 0.07, 6, m_gold, 0.0185),
        (0.18, -0.06, 7, m_gold, 0.0185),
        (0.17, 0.05, 5, m_silver, 0.0195),
    ]
    hero_drop_coins = []
    for s_idx, (cx, cy, count, cmat, cr) in enumerate(coin_stacks):
        for k in range(count):
            c = make_cyl(
                f"Drawer_Coin_{s_idx}_{k}",
                radius=cr,
                depth=0.0045,
                loc=(cx + (k % 2) * 0.0018, cy - (k % 2) * 0.0012, 0.022 + k * 0.0048),
                segs=32,
                mat=cmat,
                bevel=0.0008,
            )
            c.parent = drawer_root
            if k == count - 1 and s_idx < 5:
                hero_drop_coins.append((c, 0.022 + k * 0.0048))

    # Stacked vintage $5 greenback banknotes + pivoting brass bill-weight clips in rear compartments!
    for b_idx, bx in enumerate((-0.18, -0.06, 0.06, 0.18)):
        for lyr in range(3):
            bill_sheet = make_box(
                f"Drawer_BillStack_{b_idx}_{lyr}",
                (0.092, 0.134, 0.0035),
                loc=(bx + (lyr - 1) * 0.0028, 0.095 + (lyr - 1) * 0.0022, 0.021 + lyr * 0.0042),
                rot=(0, 0, math.radians((lyr - 1) * 3.2)),
                mat=m_bill,
                bevel=0.0005,
            )
            bill_sheet.parent = drawer_root
        # Pivoting brass bill-weight clip that bounces when the drawer rockets open!
        bw_piv = bpy.data.objects.new(f"Drawer_BillWeightPiv_{b_idx}", None)
        bpy.context.collection.objects.link(bw_piv)
        bw_piv.parent = drawer_root
        bw_piv.location = (bx, 0.165, 0.050)
        bw_arm = make_box(f"Drawer_BillWeightArm_{b_idx}", (0.012, 0.095, 0.005), loc=(0.0, -0.048, -0.006), mat=m_brass_bright, bevel=0.001)
        bw_arm.parent = bw_piv
        bw_pad = make_cyl(f"Drawer_BillWeightPad_{b_idx}", 0.016, 0.006, loc=(0.0, -0.092, -0.012), segs=20, mat=m_brass_bright, bevel=0.0015)
        bw_pad.parent = bw_piv
        bw_piv.rotation_euler = (0, 0, 0)
        bw_piv.keyframe_insert("rotation_euler", frame=1)
        for open_t in (0.614, 0.892):
            bw_piv.rotation_euler = (0, 0, 0)
            bw_piv.keyframe_insert("rotation_euler", frame=F(open_t))
            bw_piv.rotation_euler = (math.radians(-22 - b_idx * 3), 0, 0)
            bw_piv.keyframe_insert("rotation_euler", frame=F(open_t + 0.008))
            bw_piv.rotation_euler = (math.radians(4), 0, 0)
            bw_piv.keyframe_insert("rotation_euler", frame=F(open_t + 0.015))
            bw_piv.rotation_euler = (0, 0, 0)
            bw_piv.keyframe_insert("rotation_euler", frame=F(open_t + 0.021))
        set_bezier(bw_piv)

    # Beat 1: Coins tossed smoothly forward from the customer side into the open oak cash box!
    for idx, (coin, rest_z) in enumerate(hero_drop_coins):
        rest_x, rest_y = coin.location.x, coin.location.y
        f_start = F(0.010 + idx * 0.010)
        # Hidden off-front on customer side until tossed
        coin.scale = (0.0001, 0.0001, 0.0001)
        coin.keyframe_insert("scale", frame=1)
        coin.keyframe_insert("scale", frame=max(1, f_start - 1))
        coin.scale = (1.0, 1.0, 1.0)
        coin.keyframe_insert("scale", frame=f_start + 1)

        # Parabolic arc from front customer counter edge (y = -0.68) into the drawer tray
        coin.location = (rest_x * 0.7, -0.68, 0.09)
        coin.rotation_euler = (math.radians(-65), math.radians(15 * (idx - 2)), 0)
        coin.keyframe_insert("location", frame=1)
        coin.keyframe_insert("location", frame=f_start)
        coin.keyframe_insert("rotation_euler", frame=f_start)

        # Mid-arc peak gliding over drawer front wall
        coin.location = (rest_x * 0.9, -0.34, 0.21)
        coin.rotation_euler = (math.radians(110), math.radians(-10 * (idx - 2)), 0)
        coin.keyframe_insert("location", frame=f_start + 8)
        coin.keyframe_insert("rotation_euler", frame=f_start + 8)

        # Land cleanly inside coin tray
        coin.location = (rest_x, rest_y, rest_z)
        coin.rotation_euler = (0, 0, 0)
        coin.keyframe_insert("location", frame=f_start + 16)
        coin.keyframe_insert("rotation_euler", frame=f_start + 16)

        # Subtle realistic metallic bounce then settled permanently
        coin.location = (rest_x, rest_y, rest_z + 0.012)
        coin.keyframe_insert("location", frame=f_start + 20)
        coin.location = (rest_x, rest_y, rest_z)
        coin.keyframe_insert("location", frame=f_start + 24)
        set_bezier(coin)

    # Drawer open/close animation: Beat 8 (0.615) and Beat 11 (0.892)
    drawer_root.location.y = 0.0
    drawer_root.keyframe_insert("location", frame=1)
    drawer_root.keyframe_insert("location", frame=F(0.612))
    drawer_root.location.y = -0.24
    drawer_root.keyframe_insert("location", frame=F(0.625))
    drawer_root.location.y = -0.225
    drawer_root.keyframe_insert("location", frame=F(0.630))
    drawer_root.keyframe_insert("location", frame=F(0.665))
    drawer_root.location.y = 0.0
    drawer_root.keyframe_insert("location", frame=F(0.680))
    drawer_root.keyframe_insert("location", frame=F(0.890))
    drawer_root.location.y = -0.25
    drawer_root.keyframe_insert("location", frame=F(0.903))
    drawer_root.location.y = -0.235
    drawer_root.keyframe_insert("location", frame=F(0.908))
    drawer_root.keyframe_insert("location", frame=F(0.935))
    drawer_root.location.y = 0.0
    drawer_root.keyframe_insert("location", frame=F(0.950))
    set_bezier(drawer_root)

    # ==========================================================================
    # CAST-IRON MECHANISM CHASSIS & OPEN-TRUSS STANCHIONS (Spawns Beat 2)
    # ==========================================================================
    chassis_parts = [
        make_box("Chassis_DeckPlate", (0.54, 0.42, 0.016), loc=(0.0, 0.01, 0.132), mat=m_iron, bevel=0.0028),
        make_cyl("Chassis_MainAxle", 0.0095, 0.56, loc=(0.0, 0.04, 0.245), rot=(0, math.pi * 0.5, 0), mat=m_steel, bevel=0.001),
        make_cyl("Chassis_WheelAxle", 0.0095, 0.56, loc=(0.0, 0.13, 0.305), rot=(0, math.pi * 0.5, 0), mat=m_steel, bevel=0.001),
        make_cyl("Chassis_FulcrumRod", 0.0075, 0.54, loc=(0.0, -0.02, 0.165), rot=(0, math.pi * 0.5, 0), mat=m_steel, bevel=0.0008),
        # Polished brass end-caps on axles
        make_cyl("Chassis_MainCapL", 0.013, 0.008, loc=(-0.282, 0.04, 0.245), rot=(0, math.pi * 0.5, 0), mat=m_brass_bright),
        make_cyl("Chassis_MainCapR", 0.013, 0.008, loc=(0.282, 0.04, 0.245), rot=(0, math.pi * 0.5, 0), mat=m_brass_bright),
        make_cyl("Chassis_WheelCapL", 0.013, 0.008, loc=(-0.282, 0.13, 0.305), rot=(0, math.pi * 0.5, 0), mat=m_brass_bright),
        make_cyl("Chassis_WheelCapR", 0.013, 0.008, loc=(0.282, 0.13, 0.305), rot=(0, math.pi * 0.5, 0), mat=m_brass_bright),
    ]
    for cp in chassis_parts:
        kf_pop_in(cp, F(0.080), pop_frames=12)

    # Open-truss cast-iron side stanchions (keeps Beat 9 bell 100% unobstructed!)
    make_open_stanchion("Chassis_LeftStanchion", -0.255, m_iron, m_brass_bright, F(0.080))
    make_open_stanchion("Chassis_RightStanchion", 0.255, m_iron, m_brass_bright, F(0.080))

    # Twin steel drawer rails + coiled rear ejection spring + universal bar + steel latch (Beat 8)
    rail_l = make_box("Rail_Left", (0.014, 0.42, 0.024), loc=(-0.265, 0.0, 0.055), mat=m_steel, bevel=0.0018)
    rail_r = make_box("Rail_Right", (0.014, 0.42, 0.024), loc=(0.265, 0.0, 0.055), mat=m_steel, bevel=0.0018)
    kf_pop_in(rail_l, F(0.582), pop_frames=10)
    kf_pop_in(rail_r, F(0.585), pop_frames=10)

    eject_spring = make_helical_spring(
        "DrawerSpring_Coiled",
        radius=0.022,
        wire_r=0.0038,
        length=0.11,
        coils=7,
        loc=(0.0, 0.185, 0.062),
        rot=(0, 0, 0),
        mat=m_steel,
    )
    eject_spring.scale = (0.0001, 0.0001, 0.0001)
    eject_spring.keyframe_insert("scale", frame=1)
    eject_spring.keyframe_insert("scale", frame=F(0.585))
    eject_spring.scale = (1.0, 0.55, 1.0)
    eject_spring.keyframe_insert("scale", frame=F(0.595))
    eject_spring.keyframe_insert("scale", frame=F(0.612))
    eject_spring.scale = (1.0, 1.45, 1.0)
    eject_spring.keyframe_insert("scale", frame=F(0.625))
    eject_spring.keyframe_insert("scale", frame=F(0.665))
    eject_spring.scale = (1.0, 0.55, 1.0)
    eject_spring.keyframe_insert("scale", frame=F(0.680))
    eject_spring.keyframe_insert("scale", frame=F(0.890))
    eject_spring.scale = (1.0, 1.45, 1.0)
    eject_spring.keyframe_insert("scale", frame=F(0.903))
    eject_spring.keyframe_insert("scale", frame=F(0.935))
    eject_spring.scale = (1.0, 0.55, 1.0)
    eject_spring.keyframe_insert("scale", frame=F(0.950))
    set_bezier(eject_spring)

    univ_bar = make_box("Latch_UniversalBar", (0.46, 0.016, 0.016), loc=(0.0, 0.115, 0.152), mat=m_brass, bevel=0.0018)
    kf_pop_in(univ_bar, F(0.590), pop_frames=10)

    latch_pivot = bpy.data.objects.new("Latch_Pivot", None)
    bpy.context.collection.objects.link(latch_pivot)
    latch_pivot.location = (0.0, 0.185, 0.132)
    latch_hook = make_box("Latch_SteelHook", (0.026, 0.022, 0.058), loc=(0.0, 0.008, -0.026), mat=m_steel, bevel=0.0022)
    latch_hook.parent = latch_pivot
    kf_pop_in(latch_hook, F(0.594), pop_frames=10)

    latch_pivot.rotation_euler = (0, 0, 0)
    latch_pivot.keyframe_insert("rotation_euler", frame=1)
    for t_lift in (0.608, 0.886):
        latch_pivot.rotation_euler = (0, 0, 0)
        latch_pivot.keyframe_insert("rotation_euler", frame=F(t_lift))
        latch_pivot.rotation_euler = (math.radians(-42.0), 0, 0)
        latch_pivot.keyframe_insert("rotation_euler", frame=F(t_lift + 0.007))
        latch_pivot.rotation_euler = (0, 0, 0)
        latch_pivot.keyframe_insert("rotation_euler", frame=F(t_lift + 0.020))
    set_bezier(latch_pivot)

    # ==========================================================================
    # BEAT 2, 3 & 4: HERO $5 KEY + LEVER + PUSH ROD + $5 FLAG + 12-KEY BANK
    # ==========================================================================
    key_cols = [-0.175, -0.105, -0.035, 0.035, 0.105, 0.175]
    hero_key_press_times = [0.112, 0.192, 0.352, 0.435, 0.605, 0.700, 0.782, 0.855]

    for row in range(2):
        for col_idx, kx in enumerate(key_cols):
            is_hero = (row == 0 and col_idx == 3)
            ky = -0.175 + row * 0.058
            kz = 0.185 + row * 0.034
            prefix = "HeroKey_" if is_hero else f"KeyBank_R{row}C{col_idx}_"

            lever_piv = bpy.data.objects.new(prefix + "LeverPivot", None)
            bpy.context.collection.objects.link(lever_piv)
            lever_piv.location = (kx, -0.02, 0.165)

            lever_arm = make_box(
                prefix + "SteelLever",
                (0.010, 0.30, 0.014),
                loc=(0.0, -0.01, 0.0),
                mat=m_steel,
                bevel=0.0018,
            )
            lever_arm.parent = lever_piv

            stem_h = kz - 0.165
            key_stem = make_cyl(
                prefix + "Stem",
                0.0048,
                stem_h,
                loc=(0.0, ky - (-0.02), stem_h * 0.5),
                mat=m_steel,
                bevel=0.0006,
            )
            key_stem.parent = lever_piv

            # Stepped vintage brass keycap bezel ring
            key_bezel = make_cyl(
                prefix + "BrassBezel",
                0.022,
                0.012,
                loc=(0.0, ky - (-0.02), stem_h + 0.004),
                segs=32,
                mat=m_brass_bright,
                bevel=0.002,
            )
            key_bezel.parent = lever_piv

            cap_mat = key_mats_row0[col_idx] if row == 0 else key_mats_row1[col_idx]
            key_cap = make_cyl(
                prefix + "Keycap",
                0.0185,
                0.0085,
                loc=(0.0, ky - (-0.02), stem_h + 0.010),
                segs=32,
                mat=cap_mat,
                bevel=0.0018,
            )
            key_cap.parent = lever_piv

            if is_hero:
                appear_f = F(0.084)
            else:
                domino_idx = row * 6 + col_idx
                appear_f = F(0.244 + domino_idx * 0.0045)

            for part in (lever_arm, key_stem, key_bezel, key_cap):
                kf_pop_in(part, appear_f, pop_frames=8)

            lever_piv.rotation_euler = (0, 0, 0)
            lever_piv.keyframe_insert("rotation_euler", frame=1)
            if is_hero:
                for pt in hero_key_press_times:
                    lever_piv.rotation_euler = (0, 0, 0)
                    lever_piv.keyframe_insert("rotation_euler", frame=F(pt))
                    lever_piv.rotation_euler = (math.radians(-11.5), 0, 0)
                    lever_piv.keyframe_insert("rotation_euler", frame=F(pt + 0.007))
                    lever_piv.rotation_euler = (math.radians(-11.5), 0, 0)
                    lever_piv.keyframe_insert("rotation_euler", frame=F(pt + 0.014))
                    lever_piv.rotation_euler = (0, 0, 0)
                    lever_piv.keyframe_insert("rotation_euler", frame=F(pt + 0.022))
            else:
                demo_t = 0.282 + (row * 6 + col_idx) * 0.003
                lever_piv.keyframe_insert("rotation_euler", frame=F(demo_t))
                lever_piv.rotation_euler = (math.radians(-10.0), 0, 0)
                lever_piv.keyframe_insert("rotation_euler", frame=F(demo_t + 0.005))
                lever_piv.rotation_euler = (0, 0, 0)
                lever_piv.keyframe_insert("rotation_euler", frame=F(demo_t + 0.012))
            set_bezier(lever_piv)

            # --- Pop-up Price Flag + Push Rod (Hero at Beat 3, rest at Beat 4) ---
            if row == 0:
                flag_pfx = "HeroFlag_" if is_hero else f"FlagBank_C{col_idx}_"
                flag_root = bpy.data.objects.new(flag_pfx + "Root", None)
                bpy.context.collection.objects.link(flag_root)
                flag_root.location = (kx, 0.025, 0.25)

                rod = make_cyl(flag_pfx + "PushRod", 0.0040, 0.16, loc=(0.0, 0.0, 0.02), mat=m_steel, bevel=0.0005)
                rod.parent = flag_root
                frame_b = make_box(flag_pfx + "BrassFrame", (0.066, 0.0085, 0.052), loc=(0.0, 0.0, 0.115), mat=m_brass_bright, bevel=0.0018)
                frame_b.parent = flag_root
                sign_face = make_box(
                    flag_pfx + ("PriceFlag5" if is_hero else f"Flag_{col_idx}_Plate"),
                    (0.058, 0.0105, 0.044),
                    loc=(0.0, 0.0, 0.115),
                    mat=flag_mats_by_col[col_idx],
                    bevel=0.0008,
                )
                sign_face.parent = flag_root

                f_app = F(0.168) if is_hero else F(0.268 + col_idx * 0.0045)
                for fp in (rod, frame_b, sign_face):
                    kf_pop_in(fp, f_app, pop_frames=8)

                flag_root.location.z = 0.25
                flag_root.keyframe_insert("location", frame=1)
                if is_hero:
                    for pt in (0.194, 0.354, 0.858):
                        flag_root.location.z = 0.25
                        flag_root.keyframe_insert("location", frame=F(pt))
                        flag_root.location.z = 0.415
                        flag_root.keyframe_insert("location", frame=F(pt + 0.008))
                        flag_root.location.z = 0.402
                        flag_root.keyframe_insert("location", frame=F(pt + 0.012))
                        flag_root.keyframe_insert("location", frame=F(pt + 0.045))
                        if pt < 0.80:
                            flag_root.location.z = 0.25
                            flag_root.keyframe_insert("location", frame=F(pt + 0.058))
                else:
                    dt = 0.286 + col_idx * 0.004
                    flag_root.keyframe_insert("location", frame=F(dt))
                    flag_root.location.z = 0.395
                    flag_root.keyframe_insert("location", frame=F(dt + 0.006))
                    flag_root.keyframe_insert("location", frame=F(dt + 0.020))
                    flag_root.location.z = 0.25
                    flag_root.keyframe_insert("location", frame=F(dt + 0.030))
                set_bezier(flag_root)

    # ==========================================================================
    # BEAT 5: CURVED 14-TOOTH STEPPED SECTOR GEAR
    # ==========================================================================
    sector_gear = make_gear(
        "SectorGear_Curved",
        teeth=14,
        radius=0.088,
        tooth_depth=0.010,
        thickness=0.018,
        bore=0.048,
        arc_fraction=0.38,
        loc=(0.035, 0.04, 0.245),
        rot=(0.0, math.pi * 0.5, 0.0),
        mat=m_brass_bright,
    )
    kf_pop_in(sector_gear, F(0.328), pop_frames=10)
    sector_gear.rotation_euler = (0.0, math.pi * 0.5, 0.0)
    sector_gear.keyframe_insert("rotation_euler", frame=1)
    for st, deg in [(0.352, 34.0), (0.378, 22.0), (0.435, 36.0), (0.465, 28.0), (0.520, 32.0), (0.860, 38.0)]:
        sector_gear.rotation_euler = (0.0, math.pi * 0.5, 0.0)
        sector_gear.keyframe_insert("rotation_euler", frame=F(st))
        sector_gear.rotation_euler = (math.radians(deg), math.pi * 0.5, 0.0)
        sector_gear.keyframe_insert("rotation_euler", frame=F(st + 0.012))
        sector_gear.rotation_euler = (0.0, math.pi * 0.5, 0.0)
        sector_gear.keyframe_insert("rotation_euler", frame=F(st + 0.025))
    set_bezier(sector_gear)

    # ==========================================================================
    # BEAT 6 & 7: 4 ENGRAVED BRASS ADDING WHEELS + CARRY TOOTH & PAWL
    # ==========================================================================
    wheel_xs = [-0.095, -0.032, 0.032, 0.095]
    adding_wheels = []
    for w_idx, wx in enumerate(wheel_xs):
        w_gear = make_gear(
            f"AddingWheel_{w_idx}",
            teeth=20,
            radius=0.045,
            tooth_depth=0.0068,
            thickness=0.028,
            bore=0.011,
            arc_fraction=1.0,
            loc=(wx, 0.13, 0.305),
            rot=(0.0, math.pi * 0.5, 0.0),
            mat=m_digits,
        )
        kf_pop_in(w_gear, F(0.412 + w_idx * 0.005), pop_frames=8)
        adding_wheels.append(w_gear)

    ones_w = adding_wheels[2]
    tens_w = adding_wheels[1]
    for w in adding_wheels:
        w.rotation_euler = (0.0, math.pi * 0.5, 0.0)
        w.keyframe_insert("rotation_euler", frame=1)

    ones_steps = [(0.432, 0), (0.448, 180), (0.468, 252), (0.488, 324), (0.525, 360), (0.865, 540)]
    for tf, ang_deg in ones_steps:
        ones_w.rotation_euler = (math.radians(ang_deg), math.pi * 0.5, 0.0)
        ones_w.keyframe_insert("rotation_euler", frame=F(tf))
    set_bezier(ones_w)

    tens_w.rotation_euler = (0.0, math.pi * 0.5, 0.0)
    tens_w.keyframe_insert("rotation_euler", frame=F(0.530))
    tens_w.rotation_euler = (math.radians(36.0), math.pi * 0.5, 0.0)
    tens_w.keyframe_insert("rotation_euler", frame=F(0.545))
    tens_w.keyframe_insert("rotation_euler", frame=F(0.865))
    tens_w.rotation_euler = (math.radians(72.0), math.pi * 0.5, 0.0)
    tens_w.keyframe_insert("rotation_euler", frame=F(0.880))
    set_bezier(tens_w)

    pawl_piv = bpy.data.objects.new("CarryPawl_Pivot", None)
    bpy.context.collection.objects.link(pawl_piv)
    pawl_piv.location = (0.0, 0.165, 0.352)
    pawl_arm = make_box("CarryPawl_SteelArm", (0.048, 0.014, 0.012), loc=(0.0, -0.012, 0.0), mat=m_steel, bevel=0.0018)
    pawl_tooth = make_box("CarryPawl_BrassTooth", (0.014, 0.018, 0.022), loc=(-0.020, -0.016, -0.014), mat=m_brass_bright, bevel=0.0015)
    pawl_arm.parent = pawl_piv
    pawl_tooth.parent = pawl_piv
    kf_pop_in(pawl_arm, F(0.505), pop_frames=8)
    kf_pop_in(pawl_tooth, F(0.508), pop_frames=8)

    pawl_piv.rotation_euler = (0, 0, 0)
    pawl_piv.keyframe_insert("rotation_euler", frame=1)
    for pt in (0.526, 0.866):
        pawl_piv.rotation_euler = (0, 0, 0)
        pawl_piv.keyframe_insert("rotation_euler", frame=F(pt))
        pawl_piv.rotation_euler = (math.radians(24.0), 0, 0)
        pawl_piv.keyframe_insert("rotation_euler", frame=F(pt + 0.010))
        pawl_piv.rotation_euler = (0, 0, 0)
        pawl_piv.keyframe_insert("rotation_euler", frame=F(pt + 0.020))
    set_bezier(pawl_piv)

    # ==========================================================================
    # BEAT 9: LATHE-TURNED POLISHED BRASS DOME BELL + CLAPPER HAMMER + SHOCKWAVE
    # ==========================================================================
    bell_base = make_cyl("Bell_BaseCollar", 0.022, 0.014, loc=(0.185, 0.095, 0.146), mat=m_brass, bevel=0.002)
    bell_post = make_cyl("Bell_BrassPost", 0.0085, 0.11, loc=(0.185, 0.095, 0.195), mat=m_brass)
    bell_dome = make_dome_bell("Bell_BrassDome", radius=0.058, height=0.046, loc=(0.185, 0.095, 0.218), mat=m_brass_bright)
    bell_washer = make_cyl("Bell_TopWasher", 0.015, 0.005, loc=(0.185, 0.095, 0.266), mat=m_steel, bevel=0.001)
    bell_nut = make_hex_bolt("Bell_TopFinial", radius=0.010, height=0.010, loc=(0.185, 0.095, 0.273), mat=m_brass_bright)

    # Subtle rapid mechanical shiver on the brass dome bell when struck!
    bell_dome.rotation_euler = (0, 0, 0)
    bell_dome.keyframe_insert("rotation_euler", frame=1)
    for bt in (0.704, 0.891):
        bf = F(bt)
        bell_dome.rotation_euler = (0, 0, 0)
        bell_dome.keyframe_insert("rotation_euler", frame=bf)
        for k_sh, ang in enumerate((3.2, -2.6, 2.0, -1.4, 0.8, -0.4, 0.0)):
            bell_dome.rotation_euler = (math.radians(ang), math.radians(-ang * 0.6), 0)
            bell_dome.keyframe_insert("rotation_euler", frame=bf + (k_sh + 1) * 2)

    # Antique Right-Side Brass Crank Handle with Turned Walnut Grip (spins during Beats 6, 9 & 11!)
    crank_root = bpy.data.objects.new("Crank_Root", None)
    bpy.context.collection.objects.link(crank_root)
    crank_root.location = (0.285, 0.035, 0.225)
    c_hub = make_cyl("Crank_BrassHub", 0.022, 0.044, loc=(0.0, 0.0, 0.0), rot=(0, math.pi * 0.5, 0), mat=m_brass_bright, bevel=0.003)
    c_arm = make_box("Crank_BrassArm", (0.014, 0.026, 0.135), loc=(0.022, 0.0, 0.058), mat=m_brass_relief, bevel=0.003)
    c_pin = make_cyl("Crank_HandlePin", 0.008, 0.072, loc=(0.056, 0.0, 0.118), rot=(0, math.pi * 0.5, 0), mat=m_steel, bevel=0.001)
    c_grip = make_cyl("Crank_WalnutGrip", 0.0155, 0.068, loc=(0.062, 0.0, 0.118), rot=(0, math.pi * 0.5, 0), segs=24, mat=m_walnut, bevel=0.004)
    c_cap = make_cyl("Crank_EndCap", 0.012, 0.008, loc=(0.098, 0.0, 0.118), rot=(0, math.pi * 0.5, 0), mat=m_brass_bright, bevel=0.002)
    for cp in (c_hub, c_arm, c_pin, c_grip, c_cap):
        cp.parent = crank_root
        kf_pop_in(cp, F(0.355), pop_frames=10)
    crank_root.rotation_euler = (0, 0, 0)
    crank_root.keyframe_insert("rotation_euler", frame=1)
    for ct, turns in ((0.440, 1.0), (0.695, 2.0), (0.875, 3.0)):
        crank_root.keyframe_insert("rotation_euler", frame=F(ct))
        crank_root.rotation_euler = (math.radians(-360.0 * turns), 0, 0)
        crank_root.keyframe_insert("rotation_euler", frame=F(ct + 0.038))
    set_bezier(crank_root)
    for bp in (bell_base, bell_post, bell_dome, bell_washer, bell_nut):
        kf_pop_in(bp, F(0.674), pop_frames=10)

    hammer_piv = bpy.data.objects.new("BellHammer_Pivot", None)
    bpy.context.collection.objects.link(hammer_piv)
    hammer_piv.location = (0.122, 0.095, 0.165)
    h_rod = make_cyl("BellHammer_Arm", 0.0042, 0.082, loc=(0.0, 0.0, 0.041), mat=m_steel)
    h_head = make_cyl("BellHammer_BrassHead", 0.012, 0.018, loc=(0.0, 0.0, 0.082), rot=(0, math.pi * 0.5, 0), mat=m_brass_bright, bevel=0.002)
    h_spring = make_helical_spring("BellHammer_ReturnSpring", radius=0.009, wire_r=0.0018, length=0.026, coils=4, loc=(0.0, 0.0, 0.012), rot=(math.pi * 0.5, 0, 0), mat=m_steel)
    h_rod.parent = hammer_piv
    h_head.parent = hammer_piv
    h_spring.parent = hammer_piv
    kf_pop_in(h_rod, F(0.680), pop_frames=8)
    kf_pop_in(h_head, F(0.682), pop_frames=8)
    kf_pop_in(h_spring, F(0.683), pop_frames=8)

    hammer_piv.rotation_euler = (0, math.radians(-26.0), 0)
    hammer_piv.keyframe_insert("rotation_euler", frame=1)
    for bt in (0.698, 0.885):
        hammer_piv.rotation_euler = (0, math.radians(-26.0), 0)
        hammer_piv.keyframe_insert("rotation_euler", frame=F(bt))
        hammer_piv.rotation_euler = (0, math.radians(12.0), 0)
        hammer_piv.keyframe_insert("rotation_euler", frame=F(bt + 0.006))
        hammer_piv.rotation_euler = (0, math.radians(-18.0), 0)
        hammer_piv.keyframe_insert("rotation_euler", frame=F(bt + 0.014))
        hammer_piv.rotation_euler = (0, math.radians(-26.0), 0)
        hammer_piv.keyframe_insert("rotation_euler", frame=F(bt + 0.024))
    set_bezier(hammer_piv)

    mesh_ring = bpy.data.meshes.new("Bell_ShockwaveMesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=48, radius1=0.062, radius2=0.065, depth=0.006)
    bm.to_mesh(mesh_ring)
    bm.free()
    bell_ring = bpy.data.objects.new("BellRing_Shockwave", mesh_ring)
    bell_ring.location = (0.185, 0.095, 0.242)
    link_obj(bell_ring, m_ring, smooth=True)
    bell_ring.scale = (0.001, 0.001, 0.001)
    bell_ring.keyframe_insert("scale", frame=1)
    for bt in (0.704, 0.891):
        bell_ring.scale = (0.001, 0.001, 0.001)
        bell_ring.keyframe_insert("scale", frame=F(bt))
        bell_ring.scale = (1.15, 1.15, 1.0)
        bell_ring.keyframe_insert("scale", frame=F(bt + 0.004))
        bell_ring.scale = (2.8, 2.8, 0.2)
        bell_ring.keyframe_insert("scale", frame=F(bt + 0.022))
        bell_ring.scale = (0.001, 0.001, 0.001)
        bell_ring.keyframe_insert("scale", frame=F(bt + 0.024))
    set_bezier(bell_ring)

    # ==========================================================================
    # BEAT 10: TABLETOP RECEIPT BILL + HEAVY BRASS/WALNUT STAMP + DESK VIBRATION
    # ==========================================================================
    # Flat cream ledger receipt resting cleanly face-up on the dark walnut counter beside the register!
    bill_x, bill_y = 0.44, -0.18
    table_bill = make_box(
        "TableReceipt_Paper",
        (0.145, 0.215, 0.003),
        loc=(bill_x, bill_y, 0.0025),
        rot=(0, 0, math.radians(-6.0)),
        mat=m_receipt,
        bevel=0.0004,
    )
    # Crisp crimson 'PAID $5.00 / @always_animate' ink impression that appears right on top when stamped!
    paid_seal = make_box(
        "TableReceipt_StampSeal",
        (0.108, 0.056, 0.0015),
        loc=(bill_x - 0.002, bill_y - 0.015, 0.0046),
        rot=(0, 0, math.radians(-11.0)),
        mat=m_stamp_paid,
        bevel=0.0,
    )
    kf_pop_in(table_bill, F(0.752), pop_frames=8)
    # Stamp seal snaps visible the exact frame the stamp impacts the bill (t=0.798)!
    paid_seal.scale = (0.0001, 0.0001, 0.0001)
    paid_seal.keyframe_insert("scale", frame=1)
    paid_seal.keyframe_insert("scale", frame=F(0.797))
    paid_seal.scale = (1.0, 1.0, 1.0)
    paid_seal.keyframe_insert("scale", frame=F(0.799))

    # High-Detail Antique Brass & Turned-Walnut Mechanical Stamp
    stamp_root = bpy.data.objects.new("TableStamp_Root", None)
    bpy.context.collection.objects.link(stamp_root)
    stamp_root.location = (bill_x - 0.002, bill_y - 0.015, 0.16)
    stamp_root.rotation_euler = (0, 0, math.radians(-11.0))

    st_parts = [
        # Crimson rubber die pad + stepped sculpted brass rectangular stamp head
        make_box("TableStamp_RubberDie", (0.106, 0.054, 0.008), loc=(0, 0, 0.004), mat=m_leather_red, bevel=0.001),
        make_box("TableStamp_BrassPlate", (0.114, 0.062, 0.014), loc=(0, 0, 0.014), mat=m_brass_bright, bevel=0.0025),
        make_box("TableStamp_BrassCrown", (0.088, 0.044, 0.012), loc=(0, 0, 0.026), mat=m_brass_relief, bevel=0.0025),
        # Fluted brass ferrule collar + turned hourglass walnut handle + brass top finial
        make_cyl("TableStamp_Ferrule", 0.019, 0.022, loc=(0, 0, 0.042), segs=28, mat=m_brass_bright, bevel=0.003),
        make_cyl("TableStamp_Neck", 0.013, 0.036, loc=(0, 0, 0.068), segs=24, mat=m_walnut, bevel=0.003),
        make_cyl("TableStamp_BulbGrip", 0.026, 0.052, loc=(0, 0, 0.108), segs=28, mat=m_walnut, bevel=0.009),
        make_cyl("TableStamp_TopCap", 0.014, 0.010, loc=(0, 0, 0.138), segs=24, mat=m_brass_bright, bevel=0.003),
    ]
    for sp in st_parts:
        sp.parent = stamp_root
        kf_pop_in(sp, F(0.760), pop_frames=8)

    # Heavy weighted mechanical stamp animation (hover -> wind-up -> slam onto bill -> hold -> lift!)
    stamp_root.location.z = 0.145
    stamp_root.keyframe_insert("location", frame=1)
    for st_hit in (0.798, 0.902):
        fh = F(st_hit)
        stamp_root.location.z = 0.145
        stamp_root.keyframe_insert("location", frame=fh - 14)
        # Brief wind-up lift
        stamp_root.location.z = 0.178
        stamp_root.keyframe_insert("location", frame=fh - 6)
        # Fast heavy slam straight down onto the front face of the receipt!
        stamp_root.location.z = 0.004
        stamp_root.keyframe_insert("location", frame=fh)
        # Firm inked press hold
        stamp_root.location.z = 0.004
        stamp_root.keyframe_insert("location", frame=fh + 10)
        # Lift back cleanly to reveal the crisp red PAID seal!
        stamp_root.location.z = 0.165
        stamp_root.keyframe_insert("location", frame=fh + 22)
    set_bezier(stamp_root)

    # Nearby loose coins right beside the bill that visibly hop & vibrate on the desk when stamped!
    vib_coins = [
        (bill_x + 0.105, bill_y - 0.045, m_gold, 0.019),
        (bill_x + 0.128, bill_y + 0.018, m_silver, 0.020),
        (bill_x + 0.095, bill_y + 0.068, m_copper, 0.017),
    ]
    for vi, (vx, vy, vmat, vr) in enumerate(vib_coins):
        vc = make_cyl(f"StampVib_Coin_{vi}", radius=vr, depth=0.0045, loc=(vx, vy, 0.0025), segs=32, mat=vmat, bevel=0.0008)
        vc.keyframe_insert("location", frame=1)
        vc.keyframe_insert("rotation_euler", frame=1)
        for st_hit in (0.798, 0.902):
            fh = F(st_hit)
            vc.location.z = 0.0025
            vc.rotation_euler = (0, 0, 0)
            vc.keyframe_insert("location", frame=fh)
            vc.keyframe_insert("rotation_euler", frame=fh)
            # Damped desk-vibration hop & tilt!
            vc.location.z = 0.011 - vi * 0.0015
            vc.rotation_euler = (math.radians(14 - vi * 3), math.radians(-10 + vi * 4), 0)
            vc.keyframe_insert("location", frame=fh + 3)
            vc.keyframe_insert("rotation_euler", frame=fh + 3)
            vc.location.z = 0.0025
            vc.rotation_euler = (0, 0, 0)
            vc.keyframe_insert("location", frame=fh + 6)
            vc.keyframe_insert("rotation_euler", frame=fh + 6)
            vc.location.z = 0.0055
            vc.rotation_euler = (math.radians(-6), math.radians(5), 0)
            vc.keyframe_insert("location", frame=fh + 9)
            vc.keyframe_insert("rotation_euler", frame=fh + 9)
            vc.location.z = 0.0025
            vc.rotation_euler = (0, 0, 0)
            vc.keyframe_insert("location", frame=fh + 12)
            vc.keyframe_insert("rotation_euler", frame=fh + 12)
        set_bezier(vc)

    # ==========================================================================
    # BEAT 12: SCULPTED ANTIQUE NATIONAL CASH REGISTER HOUSING (VICTORIAN BRASS & TEAL)
    # ==========================================================================
    housing_root = bpy.data.objects.new("Housing_Root", None)
    bpy.context.collection.objects.link(housing_root)
    housing_root.location = (0.0, 0.0, 1.35)

    h_parts = [
        # Stepped Victorian brass plinth base + 4 corner brass bun/scroll feet
        make_box("Housing_PlinthL", (0.044, 0.46, 0.022), loc=(-0.282, 0.0, 0.012), mat=m_brass_bright, bevel=0.004),
        make_box("Housing_PlinthR", (0.044, 0.46, 0.022), loc=(0.282, 0.0, 0.012), mat=m_brass_bright, bevel=0.004),
        make_cyl("Housing_FootFL", 0.024, 0.018, loc=(-0.292, -0.215, 0.009), mat=m_brass_bright, bevel=0.004),
        make_cyl("Housing_FootFR", 0.024, 0.018, loc=(0.292, -0.215, 0.009), mat=m_brass_bright, bevel=0.004),
        make_cyl("Housing_FootBL", 0.024, 0.018, loc=(-0.292, 0.215, 0.009), mat=m_brass_bright, bevel=0.004),
        make_cyl("Housing_FootBR", 0.024, 0.018, loc=(0.292, 0.215, 0.009), mat=m_brass_bright, bevel=0.004),
        # Ornate embossed brass base cabinet skirt surrounding cash drawer
        make_box("Housing_BaseLeft", (0.032, 0.44, 0.125), loc=(-0.278, 0.0, 0.080), mat=m_brass_relief, bevel=0.004),
        make_box("Housing_BaseRight", (0.032, 0.44, 0.125), loc=(0.278, 0.0, 0.080), mat=m_brass_relief, bevel=0.004),
        make_box("Housing_BaseBack", (0.58, 0.028, 0.135), loc=(0.0, 0.216, 0.078), mat=m_brass_relief, bevel=0.004),
        # Veined Carrara marble change ledge + polished brass gallery rail
        make_box("Housing_MarbleLedge", (0.565, 0.115, 0.022), loc=(0.0, -0.188, 0.146), mat=m_marble, bevel=0.0035),
        make_box("Housing_MarbleTrim", (0.58, 0.016, 0.014), loc=(0.0, -0.244, 0.146), mat=m_brass_bright, bevel=0.0025),
        # Sloped brass keyboard cheek guards
        make_box("Housing_CheekGuardL", (0.024, 0.19, 0.075), loc=(-0.258, -0.125, 0.195), rot=(math.radians(-22.0), 0, 0), mat=m_brass_relief, bevel=0.004),
        make_box("Housing_CheekGuardR", (0.024, 0.19, 0.075), loc=(0.258, -0.125, 0.195), rot=(math.radians(-22.0), 0, 0), mat=m_brass_relief, bevel=0.004),
        # Recessed glossy teal-enamel upper side panels + rear hood
        make_box("Housing_SideLeft", (0.026, 0.34, 0.265), loc=(-0.274, 0.045, 0.285), mat=m_teal, bevel=0.005),
        make_box("Housing_SideRight", (0.026, 0.34, 0.265), loc=(0.274, 0.045, 0.285), mat=m_teal, bevel=0.005),
        make_box("Housing_RearHood", (0.56, 0.030, 0.295), loc=(0.0, 0.214, 0.295), mat=m_teal, bevel=0.005),
        # Sculpted fluted brass corner pilasters framing the enamel cheeks
        make_cyl("Housing_PilasterFL", 0.018, 0.28, loc=(-0.282, -0.115, 0.285), segs=16, mat=m_brass_bright, bevel=0.002),
        make_cyl("Housing_PilasterFR", 0.018, 0.28, loc=(0.282, -0.115, 0.285), segs=16, mat=m_brass_bright, bevel=0.002),
        make_cyl("Housing_PilasterBL", 0.018, 0.29, loc=(-0.282, 0.212, 0.288), segs=16, mat=m_brass_bright, bevel=0.002),
        make_cyl("Housing_PilasterBR", 0.018, 0.29, loc=(0.282, 0.212, 0.288), segs=16, mat=m_brass_bright, bevel=0.002),
        # Stepped Victorian top crown & ornate cornice moldings
        make_box("Housing_TopCrown", (0.585, 0.25, 0.030), loc=(0.0, 0.105, 0.432), mat=m_brass_relief, bevel=0.005),
        make_box("Housing_BrassMoldingFront", (0.605, 0.028, 0.024), loc=(0.0, -0.020, 0.432), mat=m_brass_bright, bevel=0.004),
        make_box("Housing_BrassMoldingLeft", (0.040, 0.41, 0.022), loc=(-0.280, 0.03, 0.154), mat=m_brass_bright, bevel=0.0035),
        make_box("Housing_BrassMoldingRight", (0.040, 0.41, 0.022), loc=(0.280, 0.03, 0.154), mat=m_brass_bright, bevel=0.0035),
        # Tall properly-proportioned glass price-flag marquee (cleanly encloses $5 flag up to z=0.545!)
        make_box("Housing_MarqueeLeft", (0.026, 0.115, 0.140), loc=(-0.262, 0.025, 0.505), mat=m_brass_relief, bevel=0.0035),
        make_box("Housing_MarqueeRight", (0.026, 0.115, 0.140), loc=(0.262, 0.025, 0.505), mat=m_brass_relief, bevel=0.0035),
        make_box("Housing_MarqueeTop", (0.565, 0.125, 0.026), loc=(0.0, 0.025, 0.578), mat=m_brass_bright, bevel=0.0045),
        # Ornate stepped brass pediment crest crowning the marquee
        make_box("Housing_CrestStep1", (0.34, 0.055, 0.026), loc=(0.0, 0.025, 0.602), mat=m_brass_relief, bevel=0.004),
        make_box("Housing_CrestStep2", (0.18, 0.042, 0.022), loc=(0.0, 0.025, 0.622), mat=m_brass_bright, bevel=0.004),
        make_box("Housing_Nameplate", (0.28, 0.010, 0.044), loc=(0.0, -0.024, 0.598), mat=m_national, bevel=0.002),
        make_cyl("Housing_CrestFinialL", 0.014, 0.028, loc=(-0.262, 0.025, 0.602), mat=m_brass_bright, bevel=0.003),
        make_cyl("Housing_CrestFinialR", 0.014, 0.028, loc=(0.262, 0.025, 0.602), mat=m_brass_bright, bevel=0.003),
        make_box("Housing_MarqueeGlass", (0.50, 0.006, 0.125), loc=(0.0, -0.026, 0.505), mat=m_glass, bevel=0.0),
    ]
    for hp in h_parts:
        hp.parent = housing_root

    housing_root.location = (0.0, 0.0, 1.35)
    housing_root.keyframe_insert("location", frame=1)
    housing_root.keyframe_insert("location", frame=F(0.932))
    housing_root.location = (0.0, 0.0, 0.0)
    housing_root.keyframe_insert("location", frame=F(0.955))
    housing_root.location = (0.0, 0.0, 0.008)
    housing_root.keyframe_insert("location", frame=F(0.959))
    housing_root.location = (0.0, 0.0, 0.0)
    housing_root.keyframe_insert("location", frame=F(0.964))
    set_bezier(housing_root)

    # ==========================================================================
    # CONTINUOUS SINGLE-TAKE ORBITAL CAMERA CHOREOGRAPHY (25 SMOOTH KEYFRAMES)
    # ==========================================================================
    cam_target = bpy.data.objects.new("CineCam_Target", None)
    bpy.context.collection.objects.link(cam_target)

    cam_data = bpy.data.cameras.new("CineCam_Data")
    cam_data.sensor_width = 36.0
    cam_data.lens = 42.0
    cam_obj = bpy.data.objects.new("CineCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    track_con = cam_obj.constraints.new(type="TRACK_TO")
    track_con.target = cam_target
    track_con.track_axis = "TRACK_NEGATIVE_Z"
    track_con.up_axis = "UP_Y"

    cam_shots = [
        # Beat 1: Open wooden cash box & dropping coins
        (0.000, (0.48, -0.78, 0.44), (0.00, 0.00, 0.06), 42.0),
        (0.075, (0.34, -0.66, 0.34), (0.02, -0.04, 0.08), 46.0),
        # Beat 2: Tight macro on Hero $5 Ivory Key & Steel Lever
        (0.095, (0.26, -0.44, 0.31), (0.035, -0.11, 0.185), 52.0),
        (0.155, (-0.18, -0.48, 0.29), (0.035, -0.08, 0.185), 50.0),
        # Beat 3: Follow vertical push rod up to $5 brass price flag
        (0.175, (0.26, -0.58, 0.38), (0.035, 0.02, 0.33), 46.0),
        (0.235, (-0.20, -0.62, 0.44), (0.035, 0.02, 0.36), 44.0),
        # Beat 4: Sweeping 3/4 view for Domino-Pop 12-key keyboard + flags
        (0.255, (-0.58, -0.82, 0.50), (0.00, -0.02, 0.26), 38.0),
        (0.315, (0.56, -0.80, 0.48), (0.00, 0.00, 0.26), 38.0),
        # Beat 5: Side-angle macro on 14-tooth curved sector gear
        (0.335, (0.46, -0.28, 0.36), (0.04, 0.04, 0.24), 52.0),
        (0.405, (0.42, 0.14, 0.36), (0.04, 0.05, 0.25), 54.0),
        # Beat 6: Brass adding wheels bank
        (0.425, (0.36, -0.34, 0.44), (0.00, 0.13, 0.30), 50.0),
        (0.495, (-0.34, -0.30, 0.43), (0.00, 0.13, 0.30), 50.0),
        # Beat 7: Ultra-tight macro on Carry Tooth & Pawl (09 -> 10)
        (0.515, (0.12, 0.44, 0.46), (0.00, 0.14, 0.33), 62.0),
        (0.575, (-0.16, 0.42, 0.44), (0.00, 0.14, 0.33), 60.0),
        # Beat 8: Rear-to-front sweep revealing coiled spring, latch & drawer rocket open!
        (0.590, (0.46, 0.56, 0.26), (0.00, 0.16, 0.09), 46.0),
        (0.620, (0.58, -0.78, 0.34), (0.00, -0.10, 0.08), 40.0),
        (0.665, (-0.42, -0.82, 0.36), (0.00, -0.08, 0.10), 40.0),
        # Beat 9: UNOBSTRUCTED Hero macro on Polished Brass Dome Bell & Clapper Hammer ("CHA-CHING!")
        (0.685, (0.06, 0.42, 0.44), (0.185, 0.095, 0.228), 54.0),
        (0.745, (0.22, 0.41, 0.43), (0.185, 0.095, 0.228), 52.0),
        # Beat 10: Right-counter macro on flat Tabletop Receipt Bill, Heavy Brass Stamp & Vibrating Coins!
        (0.765, (0.62, -0.58, 0.32), (0.44, -0.18, 0.045), 50.0),
        (0.835, (0.34, -0.56, 0.34), (0.44, -0.18, 0.040), 52.0),
        # Beat 11: Full heroic 3/4 orbital chain-reaction recap
        (0.855, (-0.64, -0.92, 0.52), (0.00, 0.00, 0.26), 36.0),
        (0.925, (0.64, -0.92, 0.52), (0.00, 0.00, 0.26), 36.0),
        # Beat 12: Grand Finale — Sculpted Antique Brass & Teal Housing + Cutaway Reveal
        (0.955, (0.60, -1.12, 0.56), (0.00, 0.00, 0.30), 34.0),
        (1.000, (-0.44, -1.14, 0.50), (0.00, 0.00, 0.30), 34.0),
    ]

    for frac, pos, tgt, lens in cam_shots:
        fr = F(frac)
        cam_obj.location = pos
        cam_obj.keyframe_insert("location", frame=fr)
        cam_target.location = tgt
        cam_target.keyframe_insert("location", frame=fr)
        cam_data.lens = lens
        cam_data.keyframe_insert("lens", frame=fr)

    set_bezier(cam_obj)
    set_bezier(cam_target)

    # Kinetic micro-impact camera shakes synced to mechanical peak moments!
    for impact_t, amp in ((0.118, 0.0045), (0.624, 0.0085), (0.704, 0.0065), (0.798, 0.0095), (0.902, 0.0080), (0.955, 0.011)):
        f0 = F(impact_t)
        scene.frame_set(f0)
        base_loc = cam_obj.location.copy()
        for step, mult in ((1, 1.0), (3, -0.7), (5, 0.4), (7, -0.2), (9, 0.0)):
            cam_obj.location = (
                base_loc.x + amp * mult * 0.6,
                base_loc.y,
                base_loc.z + amp * mult,
            )
            cam_obj.keyframe_insert("location", frame=f0 + step)

    # ==========================================================================
    # WRITE BEAT_HIGHLIGHTS.JSON (TEXTURE-PRESERVING RED / AMBER PART CALLOUTS)
    # ==========================================================================
    highlights = [
        {"name": "Beat2_HeroKey", "start_frame": F(0.088), "end_frame": F(0.158), "color": "red", "intensity": 0.62, "prefixes": ["herokey_"]},
        {"name": "Beat3_HeroFlag", "start_frame": F(0.172), "end_frame": F(0.238), "color": "red", "intensity": 0.58, "prefixes": ["heroflag_"]},
        {"name": "Beat4_KeyBank", "start_frame": F(0.255), "end_frame": F(0.315), "color": "amber", "intensity": 0.45, "prefixes": ["keybank_", "flagbank_"]},
        {"name": "Beat5_SectorGear", "start_frame": F(0.335), "end_frame": F(0.408), "color": "red", "intensity": 0.68, "prefixes": ["sectorgear_"]},
        {"name": "Beat6_AddingWheels", "start_frame": F(0.420), "end_frame": F(0.496), "color": "red", "intensity": 0.58, "prefixes": ["addingwheel_"]},
        {"name": "Beat7_CarryPawl", "start_frame": F(0.510), "end_frame": F(0.578), "color": "amber", "intensity": 0.72, "prefixes": ["carrypawl_"]},
        {"name": "Beat8_DrawerLatchSpring", "start_frame": F(0.592), "end_frame": F(0.665), "color": "red", "intensity": 0.68, "prefixes": ["drawerspring_", "latch_"]},
        {"name": "Beat9_BrassBell", "start_frame": F(0.680), "end_frame": F(0.748), "color": "amber", "intensity": 0.55, "prefixes": ["bell_", "bellhammer_"]},
        {"name": "Beat10_ReceiptUnit", "start_frame": F(0.762), "end_frame": F(0.838), "color": "red", "intensity": 0.60, "prefixes": ["tablestamp_"]},
        {"name": "Beat11_ChainRecap", "start_frame": F(0.855), "end_frame": F(0.915), "color": "amber", "intensity": 0.55, "prefixes": ["herokey_", "heroflag_", "sectorgear_", "bellhammer_", "latch_"]},
    ]
    hl_payload = {
        "highlights": highlights,
        "housing_cutaway": {"start_frame": F(0.962), "end_frame": F(0.992)},
    }
    hl_path = os.path.join(build_dir, "beat_highlights.json")
    os.makedirs(build_dir, exist_ok=True)
    with open(hl_path, "w", encoding="utf-8") as hfp:
        json.dump(hl_payload, hfp, indent=2)
    print(f"[BuildCashRegister] Wrote {len(highlights)} highlight beats -> {hl_path}")

    # UNIVERSAL END-OF-TIMELINE HOLD PASS (prevents glTF short-clip vanishing in Three.js!)
    hold_frame = total_frames + 10
    held_count = 0
    for _obj in bpy.data.objects:
        if _obj.animation_data and _obj.animation_data.action:
            _act = _obj.animation_data.action
            for _fc in _act.fcurves:
                if _fc.keyframe_points:
                    _last_kp = max(_fc.keyframe_points, key=lambda kp: kp.co.x)
                    if _last_kp.co.x < hold_frame:
                        _kp = _fc.keyframe_points.insert(hold_frame, _last_kp.co.y)
                        _kp.interpolation = "LINEAR"
                        held_count += 1
    print(f"[BuildCashRegister] Extended {held_count} fcurves with end-of-timeline hold at frame {hold_frame}")

    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out_blend))
    print(f"[BuildCashRegister] Saved {out_blend} ({len(bpy.data.objects)} objects, {total_frames} frames @ {fps} fps)")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out_blend = argv[0] if len(argv) >= 1 else "build/episode.blend"
    build_scene(out_blend)


if __name__ == "__main__":
    main()
