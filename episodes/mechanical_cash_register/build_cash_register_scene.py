"""
episodes/mechanical_cash_register/build_cash_register_scene.py
==============================================================
Builds the hybrid Zack D. Films Realism x Video 2 "Accidental Invention" 3D scene:
"How You Accidentally Invented the Mechanical Cash Register"

- 100% Zero-Human, ultra-detailed mechanical geometry via Blender bpy + bmesh:
  - Walnut shop counter desk with beveled edges & brass corner brackets
  - Beat 1: Wooden cash box + stacked gold & silver coins
  - Beat 2: Hero $5 ivory keycap (brass bezel) + pivoted steel lever + return spring
  - Beat 3: Vertical push rod + brass-framed $5 pop-up price indicator flag
  - Beat 4: Domino-pop full 12-key staggered vintage keyboard + 12 price flags
  - Beat 5: Real 14-tooth curved sector gear + steel fulcrum axle
  - Beat 6: 4 real 20-tooth engraved brass adding wheels on horizontal axle
  - Beat 7: Macro carry tooth & spring-loaded carry pawl (09 -> 10 tick)
  - Beat 8: Sliding compartmented walnut cash drawer on steel rails + helical rear
            coiled ejection spring + universal release bar + pivoting steel latch
  - Beat 9: Polished dome brass warning bell + spring clapper hammer + ring pulse
  - Beat 10: Receipt paper spool + advancing printed strip + dual-spool woven ink
             ribbon + stamping platen hammer
  - Beat 11: Full synchronized chain-reaction sale!
  - Beat 12: Ornate vintage brass & teal-enamel outer housing with marble change ledge
             & glass price-flag marquee descending smoothly + cutaway translucency!
- Continuous single-take orbital camera (24 smooth Bezier keyframes, zero jarring cuts).
- Writes build/beat_highlights.json for exact per-frame glowing red/amber part callouts.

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


def add_bevel(obj, width=0.0025, segments=2):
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


def make_box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, bevel=0.002):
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
        add_bevel(obj, width=bevel, segments=2)
    return obj


def make_cyl(name, radius, depth, loc=(0, 0, 0), rot=(0, 0, 0), segs=28, mat=None, bevel=0.0012):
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
    add_bevel(obj, width=0.0008, segments=1)
    return obj


def make_helical_spring(name, radius=0.018, wire_r=0.0032, length=0.095, coils=7, segs_per_coil=16, ring_segs=8, loc=(0, 0, 0), rot=(0, 0, 0), mat=None):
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

        # Tangent and normal frame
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


def make_dome_bell(name, radius=0.055, height=0.042, loc=(0, 0, 0), mat=None):
    """Builds a polished antique hemispherical brass dome bell."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    segs = 36
    rings_n = 14
    rings = []
    for r_i in range(rings_n + 1):
        u = r_i / rings_n
        ang = u * (math.pi * 0.5)
        r = radius * math.cos(ang) * (1.0 + 0.04 * (1.0 - u))
        z = height * math.sin(ang)
        if r < 0.0015:
            r = 0.0015
        ring = []
        for s in range(segs):
            th = (s / segs) * 2.0 * math.pi
            ring.append(bm.verts.new((r * math.cos(th), r * math.sin(th), z)))
        rings.append(ring)

    for i in range(rings_n):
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

    # Read episode_plan.json if available for exact frame count & fps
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

    # --- Materials (matched to export_glb_from_blend.py packed PBR textures!) ---
    m_walnut = get_mat("Mat_WalnutDesk", (0.20, 0.10, 0.05, 1.0), metallic=0.0, roughness=0.34)
    m_oak = get_mat("Mat_OakDrawer", (0.28, 0.16, 0.08, 1.0), metallic=0.0, roughness=0.38)
    m_brass = get_mat("Mat_BrassOrnate", (0.82, 0.64, 0.24, 1.0), metallic=0.90, roughness=0.25)
    m_brass_bright = get_mat("Mat_BrassBright", (0.94, 0.78, 0.34, 1.0), metallic=0.94, roughness=0.18)
    m_steel = get_mat("Mat_BrushedSteel", (0.68, 0.72, 0.78, 1.0), metallic=0.90, roughness=0.24)
    m_iron = get_mat("Mat_CastIronFrame", (0.12, 0.13, 0.15, 1.0), metallic=0.68, roughness=0.44)
    m_teal = get_mat("Mat_TealEnamel", (0.09, 0.42, 0.48, 1.0), metallic=0.28, roughness=0.22)
    m_ivory = get_mat("Mat_IvoryKeycap", (0.92, 0.88, 0.78, 1.0), metallic=0.02, roughness=0.24)
    m_marble = get_mat("Mat_MarbleLedge", (0.88, 0.86, 0.82, 1.0), metallic=0.0, roughness=0.18)
    m_ribbon = get_mat("Mat_InkRibbon", (0.06, 0.06, 0.08, 1.0), metallic=0.05, roughness=0.72)
    m_receipt = get_mat("Mat_ReceiptPaper", (0.94, 0.91, 0.84, 1.0), metallic=0.0, roughness=0.78)
    m_flag5 = get_mat("Mat_PriceFlag5", (0.10, 0.16, 0.14, 1.0), metallic=0.15, roughness=0.26)
    m_digits = get_mat("Mat_WheelDigits", (0.82, 0.65, 0.25, 1.0), metallic=0.85, roughness=0.26)
    m_gold = get_mat("Mat_GoldCoin", (0.96, 0.78, 0.24, 1.0), metallic=0.95, roughness=0.18)
    m_silver = get_mat("Mat_SilverCoin", (0.84, 0.87, 0.91, 1.0), metallic=0.95, roughness=0.20)
    m_glass = get_mat("Mat_Marquee_Glass", (0.88, 0.96, 1.0, 1.0), metallic=0.05, roughness=0.05)
    m_ring = get_mat("Mat_BellRing_Shockwave", (1.0, 0.82, 0.25, 1.0), emission=(1.0, 0.82, 0.25, 1.0), emit_strength=3.0)

    # ==========================================================================
    # STUDIO DESK ENVIRONMENT (ZACK D. FILMS CLEAN RICH WALNUT COUNTER)
    # ==========================================================================
    make_box("Desk_WalnutTop", (2.6, 1.8, 0.06), loc=(0.0, 0.05, -0.03), mat=m_walnut, bevel=0.008)
    make_box("Desk_FrontTrim", (2.62, 0.03, 0.075), loc=(0.0, -0.85, -0.035), mat=m_brass, bevel=0.003)

    # ==========================================================================
    # BEAT 1 & 8: SLIDING COMPARTMENTED WALNUT CASH DRAWER + COINS + RAILS
    # ==========================================================================
    drawer_root = bpy.data.objects.new("Drawer_Root", None)
    bpy.context.collection.objects.link(drawer_root)
    drawer_root.location = (0.0, 0.0, 0.0)

    # Drawer base & 4 wooden walls (open wooden cash box in Beat 1, becomes sliding drawer!)
    d_parts = [
        make_box("Drawer_Bottom", (0.50, 0.38, 0.014), loc=(0.0, 0.0, 0.012), mat=m_oak, bevel=0.002),
        make_box("Drawer_FrontWall", (0.52, 0.020, 0.105), loc=(0.0, -0.195, 0.060), mat=m_walnut, bevel=0.003),
        make_box("Drawer_BackWall", (0.50, 0.016, 0.095), loc=(0.0, 0.188, 0.056), mat=m_oak, bevel=0.002),
        make_box("Drawer_LeftWall", (0.016, 0.38, 0.095), loc=(-0.246, 0.0, 0.056), mat=m_oak, bevel=0.002),
        make_box("Drawer_RightWall", (0.016, 0.38, 0.095), loc=(0.246, 0.0, 0.056), mat=m_oak, bevel=0.002),
        # Internal wooden coin dividers
        make_box("Drawer_Div1", (0.010, 0.35, 0.065), loc=(-0.12, 0.0, 0.048), mat=m_oak, bevel=0.0015),
        make_box("Drawer_Div2", (0.010, 0.35, 0.065), loc=(0.0, 0.0, 0.048), mat=m_oak, bevel=0.0015),
        make_box("Drawer_Div3", (0.010, 0.35, 0.065), loc=(0.12, 0.0, 0.048), mat=m_oak, bevel=0.0015),
        # Ornate brass pull handle on front
        make_box("Drawer_BrassPlate", (0.14, 0.008, 0.040), loc=(0.0, -0.208, 0.060), mat=m_brass, bevel=0.002),
        make_cyl("Drawer_BrassKnob", 0.014, 0.022, loc=(0.0, -0.220, 0.060), rot=(math.pi * 0.5, 0, 0), mat=m_brass_bright),
    ]
    for p in d_parts:
        p.parent = drawer_root

    # Stacked realistic gold & silver coins inside the cash drawer!
    coin_stacks = [
        (-0.18, -0.06, 6, m_gold, 0.018),
        (-0.17, 0.05, 5, m_silver, 0.020),
        (-0.06, -0.05, 7, m_gold, 0.019),
        (-0.05, 0.06, 4, m_silver, 0.017),
        (0.06, -0.04, 6, m_silver, 0.020),
        (0.07, 0.07, 5, m_gold, 0.018),
        (0.18, -0.06, 6, m_gold, 0.018),
        (0.17, 0.05, 5, m_silver, 0.019),
    ]
    hero_drop_coins = []
    for s_idx, (cx, cy, count, cmat, cr) in enumerate(coin_stacks):
        for k in range(count):
            c = make_cyl(
                f"Drawer_Coin_{s_idx}_{k}",
                radius=cr,
                depth=0.0045,
                loc=(cx + (k % 2) * 0.0015, cy - (k % 2) * 0.001, 0.022 + k * 0.0048),
                segs=24,
                mat=cmat,
                bevel=0.0006,
            )
            c.parent = drawer_root
            if k == count - 1 and s_idx < 5:
                hero_drop_coins.append((c, 0.022 + k * 0.0048))

    # Beat 1: Coins dropping into the open wooden cash box!
    for idx, (coin, rest_z) in enumerate(hero_drop_coins):
        f_drop = F(0.018 + idx * 0.009)
        coin.location.z = rest_z + 0.22
        coin.keyframe_insert("location", frame=1)
        coin.keyframe_insert("location", frame=f_drop)
        coin.location.z = rest_z
        coin.keyframe_insert("location", frame=f_drop + 10)
        coin.location.z = rest_z + 0.014
        coin.keyframe_insert("location", frame=f_drop + 14)
        coin.location.z = rest_z
        coin.keyframe_insert("location", frame=f_drop + 18)
        set_bezier(coin)

    # Drawer open/close animation: Beat 8 (0.615) and Beat 11 (0.892)
    drawer_root.location.y = 0.0
    drawer_root.keyframe_insert("location", frame=1)
    # Beat 8 rocket open
    drawer_root.keyframe_insert("location", frame=F(0.612))
    drawer_root.location.y = -0.24
    drawer_root.keyframe_insert("location", frame=F(0.625))
    drawer_root.location.y = -0.225
    drawer_root.keyframe_insert("location", frame=F(0.630))
    drawer_root.keyframe_insert("location", frame=F(0.665))
    drawer_root.location.y = 0.0
    drawer_root.keyframe_insert("location", frame=F(0.680))
    # Beat 11 full chain reaction rocket open!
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
    # CAST-IRON MECHANISM CHASSIS & STEEL DRAWER RAILS (Spawns Beat 2 / Beat 8)
    # ==========================================================================
    chassis_parts = [
        make_box("Chassis_DeckPlate", (0.54, 0.42, 0.016), loc=(0.0, 0.01, 0.132), mat=m_iron, bevel=0.0025),
        make_box("Chassis_LeftStanchion", (0.020, 0.36, 0.19), loc=(-0.255, 0.03, 0.23), mat=m_iron, bevel=0.002),
        make_box("Chassis_RightStanchion", (0.020, 0.36, 0.19), loc=(0.255, 0.03, 0.23), mat=m_iron, bevel=0.002),
        make_cyl("Chassis_MainAxle", 0.009, 0.54, loc=(0.0, 0.04, 0.245), rot=(0, math.pi * 0.5, 0), mat=m_steel),
        make_cyl("Chassis_WheelAxle", 0.009, 0.54, loc=(0.0, 0.13, 0.305), rot=(0, math.pi * 0.5, 0), mat=m_steel),
        make_cyl("Chassis_FulcrumRod", 0.007, 0.52, loc=(0.0, -0.02, 0.165), rot=(0, math.pi * 0.5, 0), mat=m_steel),
    ]
    for cp in chassis_parts:
        kf_pop_in(cp, F(0.080), pop_frames=12)

    # Twin steel drawer rails + coiled rear ejection spring + universal bar + steel latch (Beat 8)
    rail_l = make_box("Rail_Left", (0.014, 0.42, 0.024), loc=(-0.265, 0.0, 0.055), mat=m_steel, bevel=0.0015)
    rail_r = make_box("Rail_Right", (0.014, 0.42, 0.024), loc=(0.265, 0.0, 0.055), mat=m_steel, bevel=0.0015)
    kf_pop_in(rail_l, F(0.582), pop_frames=10)
    kf_pop_in(rail_r, F(0.585), pop_frames=10)

    # Heavy Coiled Rear Ejection Spring (compresses & shoots drawer forward!)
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
    eject_spring.scale = (1.0, 0.55, 1.0)  # compressed behind closed drawer!
    eject_spring.keyframe_insert("scale", frame=F(0.595))
    eject_spring.keyframe_insert("scale", frame=F(0.612))
    eject_spring.scale = (1.0, 1.45, 1.0)  # shoots forward!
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

    # Universal Release Bar + Pivoting Steel Drawer Latch
    univ_bar = make_box("Latch_UniversalBar", (0.46, 0.016, 0.016), loc=(0.0, 0.115, 0.152), mat=m_brass, bevel=0.0015)
    kf_pop_in(univ_bar, F(0.590), pop_frames=10)

    latch_pivot = bpy.data.objects.new("Latch_Pivot", None)
    bpy.context.collection.objects.link(latch_pivot)
    latch_pivot.location = (0.0, 0.185, 0.132)
    latch_hook = make_box("Latch_SteelHook", (0.026, 0.022, 0.058), loc=(0.0, 0.008, -0.026), mat=m_steel, bevel=0.002)
    latch_hook.parent = latch_pivot
    kf_pop_in(latch_hook, F(0.594), pop_frames=10)

    # Latch lifts to release drawer at Beat 8 (0.608) & Beat 11 (0.886)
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
    # 2 rows x 6 columns of staggered vintage keys
    key_cols = [-0.175, -0.105, -0.035, 0.035, 0.105, 0.175]
    hero_key_press_times = [0.112, 0.192, 0.352, 0.435, 0.605, 0.700, 0.782, 0.855]

    for row in range(2):
        for col_idx, kx in enumerate(key_cols):
            is_hero = (row == 0 and col_idx == 3)  # Hero $5 key!
            ky = -0.175 + row * 0.058
            kz = 0.185 + row * 0.034
            prefix = "HeroKey_" if is_hero else f"KeyBank_R{row}C{col_idx}_"

            # Pivoted lever arm under the key
            lever_piv = bpy.data.objects.new(prefix + "LeverPivot", None)
            bpy.context.collection.objects.link(lever_piv)
            lever_piv.location = (kx, -0.02, 0.165)

            lever_arm = make_box(
                prefix + "SteelLever",
                (0.010, 0.30, 0.014),
                loc=(0.0, -0.01, 0.0),
                mat=m_steel,
                bevel=0.0015,
            )
            lever_arm.parent = lever_piv

            # Vertical key stem + brass bezel + ivory/teal keycap
            stem_h = kz - 0.165
            key_stem = make_cyl(
                prefix + "Stem",
                0.0045,
                stem_h,
                loc=(0.0, ky - (-0.02), stem_h * 0.5),
                mat=m_steel,
                bevel=0.0006,
            )
            key_stem.parent = lever_piv

            key_bezel = make_cyl(
                prefix + "BrassBezel",
                0.021,
                0.012,
                loc=(0.0, ky - (-0.02), stem_h + 0.004),
                segs=28,
                mat=m_brass_bright,
                bevel=0.0015,
            )
            key_bezel.parent = lever_piv

            cap_mat = m_ivory if (is_hero or (row + col_idx) % 2 == 0) else m_teal
            key_cap = make_cyl(
                prefix + "Keycap",
                0.0185,
                0.008,
                loc=(0.0, ky - (-0.02), stem_h + 0.010),
                segs=28,
                mat=cap_mat,
                bevel=0.0015,
            )
            key_cap.parent = lever_piv

            # Spawn timing: Hero key at Beat 2 (0.084), domino-pop rest at Beat 4 (0.245+)
            if is_hero:
                appear_f = F(0.084)
            else:
                domino_idx = row * 6 + col_idx
                appear_f = F(0.244 + domino_idx * 0.0045)

            for part in (lever_arm, key_stem, key_bezel, key_cap):
                kf_pop_in(part, appear_f, pop_frames=8)

            # Key press animations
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
                # Demo domino wave press in Beat 4 (0.285+)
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

                rod = make_cyl(flag_pfx + "PushRod", 0.0038, 0.16, loc=(0.0, 0.0, 0.02), mat=m_steel, bevel=0.0005)
                rod.parent = flag_root
                frame_b = make_box(flag_pfx + "BrassFrame", (0.062, 0.008, 0.048), loc=(0.0, 0.0, 0.115), mat=m_brass, bevel=0.0015)
                frame_b.parent = flag_root
                sign_face = make_box(
                    flag_pfx + ("PriceFlag5" if is_hero else "SignPlate"),
                    (0.056, 0.010, 0.042),
                    loc=(0.0, 0.0, 0.115),
                    mat=m_flag5 if is_hero else m_teal,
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
                        flag_root.location.z = 0.435
                        flag_root.keyframe_insert("location", frame=F(pt + 0.008))
                        flag_root.location.z = 0.422
                        flag_root.keyframe_insert("location", frame=F(pt + 0.012))
                        flag_root.keyframe_insert("location", frame=F(pt + 0.045))
                        if pt < 0.80:
                            flag_root.location.z = 0.25
                            flag_root.keyframe_insert("location", frame=F(pt + 0.058))
                else:
                    dt = 0.286 + col_idx * 0.004
                    flag_root.keyframe_insert("location", frame=F(dt))
                    flag_root.location.z = 0.415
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
    # Sector gear swings dynamically on Beats 5, 6, 7 & 11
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
    wheel_xs = [-0.095, -0.032, 0.032, 0.095]  # Hundreds, Tens, Ones, Cents
    adding_wheels = []
    for w_idx, wx in enumerate(wheel_xs):
        w_gear = make_gear(
            f"AddingWheel_{w_idx}",
            teeth=20,
            radius=0.044,
            tooth_depth=0.0065,
            thickness=0.028,
            bore=0.011,
            arc_fraction=1.0,
            loc=(wx, 0.13, 0.305),
            rot=(0.0, math.pi * 0.5, 0.0),
            mat=m_digits,
        )
        kf_pop_in(w_gear, F(0.412 + w_idx * 0.005), pop_frames=8)
        adding_wheels.append(w_gear)

    # Animate adding wheels stepping forward crisply (Ones = index 2, Tens = index 1)
    ones_w = adding_wheels[2]
    tens_w = adding_wheels[1]
    for w in adding_wheels:
        w.rotation_euler = (0.0, math.pi * 0.5, 0.0)
        w.keyframe_insert("rotation_euler", frame=1)

    # Beat 6: Ones wheel clicks 0 -> 5 -> 9
    ones_steps = [(0.432, 0), (0.448, 180), (0.468, 252), (0.488, 324), (0.525, 360), (0.865, 540)]
    for tf, ang_deg in ones_steps:
        ones_w.rotation_euler = (math.radians(ang_deg), math.pi * 0.5, 0.0)
        ones_w.keyframe_insert("rotation_euler", frame=F(tf))
    set_bezier(ones_w)

    # Beat 7: Macro Carry Pawl kicks Tens wheel from 0 -> 1 right when Ones passes 360 deg (0.535)!
    tens_w.rotation_euler = (0.0, math.pi * 0.5, 0.0)
    tens_w.keyframe_insert("rotation_euler", frame=F(0.530))
    tens_w.rotation_euler = (math.radians(36.0), math.pi * 0.5, 0.0)
    tens_w.keyframe_insert("rotation_euler", frame=F(0.545))
    tens_w.keyframe_insert("rotation_euler", frame=F(0.865))
    tens_w.rotation_euler = (math.radians(72.0), math.pi * 0.5, 0.0)
    tens_w.keyframe_insert("rotation_euler", frame=F(0.880))
    set_bezier(tens_w)

    # Spring-loaded Carry Pawl + Carry Tooth (Beat 7 Hero Macro!)
    pawl_piv = bpy.data.objects.new("CarryPawl_Pivot", None)
    bpy.context.collection.objects.link(pawl_piv)
    pawl_piv.location = (0.0, 0.165, 0.352)
    pawl_arm = make_box("CarryPawl_SteelArm", (0.048, 0.014, 0.012), loc=(0.0, -0.012, 0.0), mat=m_steel, bevel=0.0015)
    pawl_tooth = make_box("CarryPawl_BrassTooth", (0.014, 0.018, 0.022), loc=(-0.020, -0.016, -0.014), mat=m_brass_bright, bevel=0.0012)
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
    # BEAT 9: POLISHED BRASS DOME BELL + CLAPPER HAMMER + SHOCKWAVE RING
    # ==========================================================================
    bell_post = make_cyl("Bell_BrassPost", 0.008, 0.095, loc=(0.20, 0.105, 0.185), mat=m_brass)
    bell_dome = make_dome_bell("Bell_BrassDome", radius=0.056, height=0.042, loc=(0.20, 0.105, 0.215), mat=m_brass_bright)
    bell_nut = make_cyl("Bell_TopFinial", 0.010, 0.012, loc=(0.20, 0.105, 0.262), mat=m_brass_bright)
    for bp in (bell_post, bell_dome, bell_nut):
        kf_pop_in(bp, F(0.674), pop_frames=10)

    hammer_piv = bpy.data.objects.new("BellHammer_Pivot", None)
    bpy.context.collection.objects.link(hammer_piv)
    hammer_piv.location = (0.14, 0.105, 0.165)
    h_rod = make_cyl("BellHammer_Arm", 0.004, 0.075, loc=(0.0, 0.0, 0.038), mat=m_steel)
    h_head = make_cyl("BellHammer_BrassHead", 0.011, 0.016, loc=(0.0, 0.0, 0.076), rot=(0, math.pi * 0.5, 0), mat=m_brass_bright)
    h_rod.parent = hammer_piv
    h_head.parent = hammer_piv
    kf_pop_in(h_rod, F(0.680), pop_frames=8)
    kf_pop_in(h_head, F(0.682), pop_frames=8)

    # Hammer swings sharply to strike bell on Beat 9 (0.704) & Beat 11 (0.891)
    hammer_piv.rotation_euler = (0, math.radians(-26.0), 0)
    hammer_piv.keyframe_insert("rotation_euler", frame=1)
    for bt in (0.698, 0.885):
        hammer_piv.rotation_euler = (0, math.radians(-26.0), 0)
        hammer_piv.keyframe_insert("rotation_euler", frame=F(bt))
        hammer_piv.rotation_euler = (0, math.radians(14.0), 0)  # STRIKE!
        hammer_piv.keyframe_insert("rotation_euler", frame=F(bt + 0.006))
        hammer_piv.rotation_euler = (0, math.radians(-18.0), 0)  # rebound
        hammer_piv.keyframe_insert("rotation_euler", frame=F(bt + 0.014))
        hammer_piv.rotation_euler = (0, math.radians(-26.0), 0)
        hammer_piv.keyframe_insert("rotation_euler", frame=F(bt + 0.024))
    set_bezier(hammer_piv)

    # Golden visual sound-ring shockwave radiating from the brass bell!
    mesh_ring = bpy.data.meshes.new("Bell_ShockwaveMesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=36, radius1=0.06, radius2=0.062, depth=0.006)
    bm.to_mesh(mesh_ring)
    bm.free()
    bell_ring = bpy.data.objects.new("BellRing_Shockwave", mesh_ring)
    bell_ring.location = (0.20, 0.105, 0.238)
    link_obj(bell_ring, m_ring, smooth=True)
    bell_ring.scale = (0.001, 0.001, 0.001)
    bell_ring.keyframe_insert("scale", frame=1)
    for bt in (0.704, 0.891):
        bell_ring.scale = (0.001, 0.001, 0.001)
        bell_ring.keyframe_insert("scale", frame=F(bt))
        bell_ring.scale = (1.1, 1.1, 1.0)
        bell_ring.keyframe_insert("scale", frame=F(bt + 0.004))
        bell_ring.scale = (2.8, 2.8, 0.2)
        bell_ring.keyframe_insert("scale", frame=F(bt + 0.022))
        bell_ring.scale = (0.001, 0.001, 0.001)
        bell_ring.keyframe_insert("scale", frame=F(bt + 0.024))
    set_bezier(bell_ring)

    # ==========================================================================
    # BEAT 10: RECEIPT PAPER ROLL + WOVEN INK RIBBON + STAMPING PLATEN HAMMER
    # ==========================================================================
    paper_spool = make_cyl("Receipt_PaperSpool", 0.034, 0.055, loc=(-0.195, 0.075, 0.215), rot=(0, math.pi * 0.5, 0), mat=m_receipt)
    paper_strip = make_box("Receipt_Strip", (0.052, 0.003, 0.155), loc=(-0.195, 0.042, 0.305), rot=(math.radians(-10.0), 0, 0), mat=m_receipt, bevel=0.0)
    ribbon_s1 = make_cyl("Receipt_RibbonSpool1", 0.020, 0.016, loc=(-0.195, -0.025, 0.265), rot=(0, math.pi * 0.5, 0), mat=m_brass)
    ribbon_s2 = make_cyl("Receipt_RibbonSpool2", 0.020, 0.016, loc=(-0.195, 0.095, 0.265), rot=(0, math.pi * 0.5, 0), mat=m_brass)
    ribbon_band = make_box("Receipt_InkRibbon", (0.056, 0.12, 0.014), loc=(-0.195, 0.035, 0.265), mat=m_ribbon, bevel=0.0005)
    stamp_hammer = make_box("Receipt_StampHammer", (0.048, 0.020, 0.026), loc=(-0.195, 0.012, 0.268), mat=m_steel, bevel=0.002)

    for rp_idx, rp in enumerate((paper_spool, paper_strip, ribbon_s1, ribbon_s2, ribbon_band, stamp_hammer)):
        kf_pop_in(rp, F(0.755 + rp_idx * 0.004), pop_frames=8)

    # Stamp hammer punches ribbon -> paper strip advances upward!
    stamp_hammer.location.y = 0.005
    stamp_hammer.keyframe_insert("location", frame=1)
    paper_strip.location.z = 0.275
    paper_strip.keyframe_insert("location", frame=1)
    for st, z_target in [(0.785, 0.315), (0.810, 0.345), (0.896, 0.382)]:
        stamp_hammer.location.y = 0.005
        stamp_hammer.keyframe_insert("location", frame=F(st))
        stamp_hammer.location.y = 0.034  # PUNCH!
        stamp_hammer.keyframe_insert("location", frame=F(st + 0.005))
        stamp_hammer.location.y = 0.005
        stamp_hammer.keyframe_insert("location", frame=F(st + 0.012))
        paper_strip.keyframe_insert("location", frame=F(st + 0.005))
        paper_strip.location.z = z_target
        paper_strip.keyframe_insert("location", frame=F(st + 0.016))
    set_bezier(stamp_hammer)
    set_bezier(paper_strip)

    # ==========================================================================
    # BEAT 12: ORNATE VINTAGE BRASS & TEAL-ENAMEL OUTER HOUSING (DESCENDS + CUTAWAY)
    # ==========================================================================
    housing_root = bpy.data.objects.new("Housing_Root", None)
    bpy.context.collection.objects.link(housing_root)
    housing_root.location = (0.0, 0.0, 1.35)  # starts high out of frame

    h_parts = [
        # Base cabinet skirt surrounding cash drawer
        make_box("Housing_BaseLeft", (0.032, 0.44, 0.140), loc=(-0.278, 0.0, 0.072), mat=m_brass, bevel=0.004),
        make_box("Housing_BaseRight", (0.032, 0.44, 0.140), loc=(0.278, 0.0, 0.072), mat=m_brass, bevel=0.004),
        make_box("Housing_BaseBack", (0.58, 0.028, 0.140), loc=(0.0, 0.215, 0.072), mat=m_brass, bevel=0.004),
        # Veined marble change ledge right above cash drawer
        make_box("Housing_MarbleLedge", (0.56, 0.11, 0.022), loc=(0.0, -0.185, 0.145), mat=m_marble, bevel=0.003),
        # Teal-enamel ornate side cheeks & sloped rear hood
        make_box("Housing_SideLeft", (0.030, 0.38, 0.28), loc=(-0.275, 0.03, 0.275), mat=m_teal, bevel=0.005),
        make_box("Housing_SideRight", (0.030, 0.38, 0.28), loc=(0.275, 0.03, 0.275), mat=m_teal, bevel=0.005),
        make_box("Housing_RearHood", (0.57, 0.032, 0.30), loc=(0.0, 0.212, 0.285), mat=m_teal, bevel=0.005),
        make_box("Housing_TopCrown", (0.58, 0.24, 0.032), loc=(0.0, 0.10, 0.425), mat=m_brass, bevel=0.005),
        # Ornate brass decorative cornice moldings
        make_box("Housing_BrassMoldingFront", (0.59, 0.026, 0.026), loc=(0.0, -0.02, 0.425), mat=m_brass_bright, bevel=0.004),
        make_box("Housing_BrassMoldingLeft", (0.036, 0.40, 0.022), loc=(-0.278, 0.03, 0.152), mat=m_brass_bright, bevel=0.003),
        make_box("Housing_BrassMoldingRight", (0.036, 0.40, 0.022), loc=(0.278, 0.03, 0.152), mat=m_brass_bright, bevel=0.003),
        # Price-flag top display marquee frame + clear glass window!
        make_box("Housing_MarqueeTop", (0.54, 0.10, 0.024), loc=(0.0, 0.025, 0.515), mat=m_brass_bright, bevel=0.004),
        make_box("Housing_MarqueeLeft", (0.024, 0.10, 0.11), loc=(-0.258, 0.025, 0.465), mat=m_brass, bevel=0.003),
        make_box("Housing_MarqueeRight", (0.024, 0.10, 0.11), loc=(0.258, 0.025, 0.465), mat=m_brass, bevel=0.003),
        make_box("Housing_MarqueeGlass", (0.49, 0.006, 0.088), loc=(0.0, -0.020, 0.465), mat=m_glass, bevel=0.0),
    ]
    for hp in h_parts:
        hp.parent = housing_root

    # Descends smoothly into place at Beat 12 (0.935 -> 0.955)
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
    # CONTINUOUS SINGLE-TAKE ORBITAL CAMERA CHOREOGRAPHY (22 SMOOTH KEYFRAMES)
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

    # (frac, cam_pos (x,y,z), target_pos (x,y,z), lens_mm)
    cam_shots = [
        # Beat 1: Open wooden cash box & dropping coins
        (0.000, (0.48, -0.78, 0.44), (0.00, 0.00, 0.06), 42.0),
        (0.075, (0.34, -0.66, 0.34), (0.02, -0.04, 0.08), 46.0),
        # Beat 2: Tight macro on Hero $5 Ivory Key & Steel Lever
        (0.095, (0.28, -0.46, 0.30), (0.035, -0.11, 0.18), 52.0),
        (0.155, (-0.18, -0.50, 0.28), (0.035, -0.08, 0.18), 50.0),
        # Beat 3: Follow vertical push rod up to $5 brass price flag
        (0.175, (0.26, -0.58, 0.38), (0.035, 0.02, 0.33), 46.0),
        (0.235, (-0.20, -0.62, 0.44), (0.035, 0.02, 0.36), 44.0),
        # Beat 4: Sweeping 3/4 view for Domino-Pop 12-key keyboard + flags
        (0.255, (-0.58, -0.82, 0.50), (0.00, -0.02, 0.26), 38.0),
        (0.315, (0.56, -0.80, 0.48), (0.00, 0.00, 0.26), 38.0),
        # Beat 5: Side-angle macro on 14-tooth curved sector gear
        (0.335, (0.52, -0.26, 0.34), (0.04, 0.04, 0.24), 52.0),
        (0.405, (0.46, 0.14, 0.34), (0.04, 0.05, 0.25), 54.0),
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
        # Beat 9: Hero macro on Polished Brass Dome Bell & Clapper Hammer ("CHA-CHING!")
        (0.685, (0.56, -0.24, 0.38), (0.19, 0.10, 0.22), 54.0),
        (0.745, (0.48, 0.32, 0.38), (0.19, 0.10, 0.22), 52.0),
        # Beat 10: Left-side macro on Receipt Paper Roll, Woven Ink Ribbon & Stamp Hammer
        (0.765, (-0.60, -0.28, 0.40), (-0.19, 0.05, 0.28), 52.0),
        (0.835, (-0.54, 0.26, 0.42), (-0.19, 0.05, 0.30), 50.0),
        # Beat 11: Full heroic 3/4 orbital chain-reaction recap
        (0.855, (-0.64, -0.92, 0.52), (0.00, 0.00, 0.25), 36.0),
        (0.925, (0.64, -0.92, 0.52), (0.00, 0.00, 0.25), 36.0),
        # Beat 12: Grand Finale — Ornate Brass & Teal Housing Drops + Cutaway Reveal
        (0.955, (0.58, -1.04, 0.54), (0.00, 0.00, 0.27), 35.0),
        (1.000, (-0.42, -1.06, 0.48), (0.00, 0.00, 0.27), 35.0),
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

    # ==========================================================================
    # WRITE BEAT_HIGHLIGHTS.JSON (EXACT RED / AMBER ACTIVE-PART GLOW SCHEDULE)
    # ==========================================================================
    highlights = [
        {"name": "Beat2_HeroKey", "start_frame": F(0.088), "end_frame": F(0.158), "color": "red", "intensity": 1.35, "prefixes": ["herokey_"]},
        {"name": "Beat3_HeroFlag", "start_frame": F(0.172), "end_frame": F(0.238), "color": "red", "intensity": 1.35, "prefixes": ["heroflag_"]},
        {"name": "Beat4_KeyBank", "start_frame": F(0.255), "end_frame": F(0.315), "color": "amber", "intensity": 0.95, "prefixes": ["keybank_", "flagbank_"]},
        {"name": "Beat5_SectorGear", "start_frame": F(0.335), "end_frame": F(0.408), "color": "red", "intensity": 1.45, "prefixes": ["sectorgear_"]},
        {"name": "Beat6_AddingWheels", "start_frame": F(0.420), "end_frame": F(0.496), "color": "red", "intensity": 1.25, "prefixes": ["addingwheel_"]},
        {"name": "Beat7_CarryPawl", "start_frame": F(0.510), "end_frame": F(0.578), "color": "amber", "intensity": 1.55, "prefixes": ["carrypawl_"]},
        {"name": "Beat8_DrawerLatchSpring", "start_frame": F(0.592), "end_frame": F(0.665), "color": "red", "intensity": 1.45, "prefixes": ["drawerspring_", "latch_"]},
        {"name": "Beat9_BrassBell", "start_frame": F(0.680), "end_frame": F(0.748), "color": "amber", "intensity": 1.45, "prefixes": ["bell_", "bellhammer_"]},
        {"name": "Beat10_ReceiptUnit", "start_frame": F(0.762), "end_frame": F(0.838), "color": "red", "intensity": 1.30, "prefixes": ["receipt_"]},
        {"name": "Beat11_ChainRecap", "start_frame": F(0.855), "end_frame": F(0.915), "color": "amber", "intensity": 1.25, "prefixes": ["herokey_", "heroflag_", "sectorgear_", "bellhammer_", "latch_"]},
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

    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out_blend))
    print(f"[BuildCashRegister] Saved {out_blend} ({len(bpy.data.objects)} objects, {total_frames} frames @ {fps} fps)")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out_blend = argv[0] if len(argv) >= 1 else "build/episode.blend"
    build_scene(out_blend)


if __name__ == "__main__":
    main()
