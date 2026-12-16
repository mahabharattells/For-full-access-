"""
prop_library.py — Reusable Ultra-High-Detail Zero-Human Hero 3D Assets
=====================================================================
Seeded with production-verified multi-pass bmesh hero assets from Modules 1–4.
The daily self-improving AI Shorts pipeline appends newly generated high-scoring
hero assets (>= 8.5/10 from Gemini Vision Critic) to this module automatically.
"""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
import cine_kit as ck


def build_precision_altimeter(name="Hero_Altimeter", location=(0.0, 0.0, 0.65), scale=1.0):
    """
    Ultra-high-detail aviation altimeter / pressure gauge (Module 1 Hero Prop).
    Features: machined dark-titanium casing, 64-tooth knurled brass bezel, 16 domed rivets,
    recessed dial plate with 24 metallic tick marks, glowing red indicator needle + central cap,
    mounting flange with corner hex bolts, and domed Fresnel glass crystal.
    """
    root = bpy.data.objects.new(name, None)
    root.location = Vector(location)
    root.scale = (scale, scale, scale)
    bpy.context.scene.collection.objects.link(root)

    mat_body = ck.make_pbr_metal("Alt_Titanium", base_color=(0.14, 0.16, 0.19, 1.0), metallic=0.92, roughness=0.30)
    mat_brass = ck.make_pbr_metal("Alt_Brass", base_color=(0.82, 0.58, 0.22, 1.0), metallic=0.96, roughness=0.22)
    mat_steel = ck.make_pbr_metal("Alt_Steel", base_color=(0.76, 0.79, 0.84, 1.0), metallic=0.95, roughness=0.18)
    mat_dial = ck.make_pbr_surface("Alt_DialFace", base_color=(0.04, 0.05, 0.07, 1.0), dark_color=(0.02, 0.025, 0.035, 1.0), roughness=0.55)
    mat_needle = ck.make_emissive_callout("Alt_NeedleGlow", color=(1.0, 0.18, 0.08, 1.0), strength=4.2)
    mat_tick_glow = ck.make_emissive_callout("Alt_TickGlow", color=(0.25, 0.92, 1.0, 1.0), strength=2.6)
    mat_glass = ck.make_fresnel_glass("Alt_Crystal", tint=(0.90, 0.97, 1.0, 1.0), roughness=0.03)

    # 1. Square mounting flange with chamfered corners
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((1.06, 0.10, 1.06, 1.0)))
    flange = ck.add_mesh_object(f"{name}_Flange", bm, mat=mat_body, location=(0, 0.14, 0), parent=root)
    ck.finalize_mesh(flange, bevel_width=0.035, bevel_segments=4, subsurf_levels=0)

    # Corner mounting bolts
    for sx in (-0.42, 0.42):
        for sz in (-0.42, 0.42):
            bm = bmesh.new()
            bmesh.ops.create_cone(
                bm, cap_ends=True, segments=6, radius1=0.052, radius2=0.052, depth=0.06,
                matrix=Matrix.Rotation(math.radians(90), 4, "X"),
            )
            bolt = ck.add_mesh_object(f"{name}_Bolt_{sx}_{sz}", bm, mat=mat_steel, location=(sx, 0.08, sz), parent=root)
            ck.finalize_mesh(bolt, bevel_width=0.005, bevel_segments=2, subsurf_levels=0)

    # 2. Cylindrical precision housing barrel
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=64, radius1=0.49, radius2=0.49, depth=0.34,
        matrix=Matrix.Rotation(math.radians(90), 4, "X"),
    )
    barrel = ck.add_mesh_object(f"{name}_Barrel", bm, mat=mat_body, location=(0, 0.04, 0), parent=root)
    ck.finalize_mesh(barrel, bevel_width=0.012, bevel_segments=3, subsurf_levels=0)

    # 3. 64-tooth knurled brass bezel ring facing -Y (camera)
    ck.add_knurled_ring(
        f"{name}_Bezel",
        inner_r=0.41,
        outer_r=0.50,
        depth=0.085,
        teeth=56,
        mat=mat_brass,
        location=(0, -0.135, 0),
        rotation=(math.radians(90), 0, 0),
        parent=root,
    )

    # 4. 16 domed micro-rivets on bezel shoulder
    ck.add_rivet_ring(
        f"{name}_Rivets",
        radius=0.455,
        count=16,
        rivet_radius=0.015,
        z_offset=-0.18,
        axis="Y",
        mat=mat_steel,
        parent=root,
    )

    # 5. Recessed dial plate + 24 tick marks
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=64, radius1=0.405, radius2=0.405, depth=0.02,
        matrix=Matrix.Rotation(math.radians(90), 4, "X"),
    )
    ck.add_mesh_object(f"{name}_Dial", bm, mat=mat_dial, location=(0, -0.10, 0), parent=root)

    bm_ticks = bmesh.new()
    for i in range(24):
        ang = math.radians(-135 + i * (270.0 / 23.0))
        is_major = (i % 4 == 0)
        length = 0.075 if is_major else 0.042
        width = 0.016 if is_major else 0.008
        r_mid = 0.345 - length * 0.5
        cx = r_mid * math.sin(ang)
        cz = r_mid * math.cos(ang)
        m = Matrix.Translation((cx, -0.124, cz)) @ Matrix.Rotation(-ang, 4, "Y") @ Matrix.Diagonal((width * 1.4, 0.016, length * 1.15, 1.0))
        bmesh.ops.create_cube(bm_ticks, size=1.0, matrix=m)
    ck.add_mesh_object(f"{name}_Ticks", bm_ticks, mat=mat_tick_glow, parent=root)

    # 6. Animated indicator needle + central machined cap
    needle_pivot = bpy.data.objects.new(f"{name}_NeedlePivot", None)
    needle_pivot.location = Vector((0, -0.132, 0))
    needle_pivot.parent = root
    bpy.context.scene.collection.objects.link(needle_pivot)

    bm = bmesh.new()
    verts = [
        bm.verts.new((-0.018, 0.0, -0.07)),
        bm.verts.new((0.018, 0.0, -0.07)),
        bm.verts.new((0.006, 0.0, 0.31)),
        bm.verts.new((-0.006, 0.0, 0.31)),
    ]
    bm.faces.new(verts)
    bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    for v in bm.verts:
        if v.co.y == 0.0:
            v.co.y = -0.008
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ck.add_mesh_object(f"{name}_Needle", bm, mat=mat_needle, parent=needle_pivot)

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, segments=24, radius1=0.048, radius2=0.036, depth=0.028,
        matrix=Matrix.Rotation(math.radians(90), 4, "X"),
    )
    cap = ck.add_mesh_object(f"{name}_CenterCap", bm, mat=mat_brass, location=(0, -0.138, 0), parent=root)
    ck.finalize_mesh(cap, bevel_width=0.004, bevel_segments=2, subsurf_levels=0)

    # 7. Domed Fresnel glass crystal
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(
        bm, u_segments=48, v_segments=24, radius=0.415,
        matrix=Matrix.Scale(0.18, 4, (0, 1, 0)),
    )
    # Keep front half (-Y)
    to_del = [v for v in bm.verts if v.co.y > 0.002]
    bmesh.ops.delete(bm, geom=to_del, context="VERTS")
    crystal = ck.add_mesh_object(f"{name}_Glass", bm, mat=mat_glass, location=(0, -0.155, 0), parent=root)
    sol = crystal.modifiers.new("Solidify", type="SOLIDIFY")
    sol.thickness = 0.012
    for p in crystal.data.polygons:
        p.use_smooth = True

    return root, needle_pivot


def build_cutaway_magnetron(name="Hero_Magnetron", location=(0.0, 0.0, 0.55), scale=1.0):
    """
    Ultra-high-detail cutaway radar magnetron (Modules 3 & 4 Hero Prop).
    Features: translucent x-ray cutaway titanium outer shell, 9 machined copper heat-sink fins,
    8-cavity resonant copper anode block inside, glowing tungsten cathode core, waveguide horn,
    and brass bolt flange. Returns (root, parts_for_explosion).
    """
    root = bpy.data.objects.new(name, None)
    root.location = Vector(location)
    root.scale = (scale, scale, scale)
    bpy.context.scene.collection.objects.link(root)

    mat_copper = ck.make_pbr_metal("Mag_Copper", base_color=(0.86, 0.42, 0.22, 1.0), metallic=0.97, roughness=0.22)
    mat_steel = ck.make_pbr_metal("Mag_Steel", base_color=(0.70, 0.74, 0.80, 1.0), metallic=0.94, roughness=0.24)
    mat_dark = ck.make_pbr_metal("Mag_DarkHousing", base_color=(0.12, 0.14, 0.18, 1.0), metallic=0.88, roughness=0.32)
    mat_xray = ck.make_xray_cutaway("Mag_XRayShell", edge_color=(0.12, 0.84, 1.0, 1.0), strength=4.2)
    mat_core = ck.make_emissive_callout("Mag_CathodeCore", color=(1.0, 0.42, 0.08, 1.0), strength=9.5)

    # 1. Inner resonant copper anode cylinder with 8 carved cavity slots
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=0.23, radius2=0.23, depth=0.38)
    anode = ck.add_mesh_object(f"{name}_AnodeBlock", bm, mat=mat_copper, parent=root)
    ck.finalize_mesh(anode, bevel_width=0.008, bevel_segments=2, subsurf_levels=0)

    # 8 radial cavity pipes surrounding anode
    bm_cav = bmesh.new()
    for i in range(8):
        ang = 2.0 * math.pi * i / 8.0
        pos = Vector((0.16 * math.cos(ang), 0.16 * math.sin(ang), 0.0))
        bmesh.ops.create_cone(
            bm_cav, cap_ends=True, segments=16, radius1=0.042, radius2=0.042, depth=0.41,
            matrix=Matrix.Translation(pos),
        )
    cavities = ck.add_mesh_object(f"{name}_CavityRings", bm_cav, mat=mat_steel, parent=root)
    ck.finalize_mesh(cavities, bevel_width=0.004, bevel_segments=2, subsurf_levels=0)

    # 2. Glowing tungsten cathode core
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.068, radius2=0.068, depth=0.48)
    core = ck.add_mesh_object(f"{name}_CathodeCore", bm, mat=mat_core, parent=root)

    # 3. Machined copper cooling fin stack
    fins = ck.add_cooling_fins(
        f"{name}_CoolingFins",
        inner_r=0.24,
        outer_r=0.40,
        fin_thickness=0.015,
        fin_count=8,
        spacing=0.046,
        mat=mat_copper,
        parent=root,
    )

    # 4. Translucent Fresnel x-ray outer pressure shell (sectioned cylinder)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=56, radius1=0.46, radius2=0.46, depth=0.56)
    shell = ck.add_mesh_object(f"{name}_XRayShell", bm, mat=mat_xray, parent=root)
    sol = shell.modifiers.new("Solidify", type="SOLIDIFY")
    sol.thickness = 0.014
    for p in shell.data.polygons:
        p.use_smooth = True

    # 5. Top & bottom bolted end-caps
    bm_top = bmesh.new()
    bmesh.ops.create_cone(bm_top, cap_ends=True, segments=48, radius1=0.47, radius2=0.43, depth=0.075)
    top_cap = ck.add_mesh_object(f"{name}_TopCap", bm_top, mat=mat_dark, location=(0, 0, 0.31), parent=root)
    ck.finalize_mesh(top_cap, bevel_width=0.008, bevel_segments=3, subsurf_levels=0)
    ck.add_rivet_ring(f"{name}_TopRivets", radius=0.39, count=12, rivet_radius=0.016, z_offset=0.04, axis="Z", mat=mat_steel, parent=top_cap)

    bm_bot = bmesh.new()
    bmesh.ops.create_cone(bm_bot, cap_ends=True, segments=48, radius1=0.48, radius2=0.46, depth=0.085)
    bot_cap = ck.add_mesh_object(f"{name}_BotCap", bm_bot, mat=mat_dark, location=(0, 0, -0.32), parent=root)
    ck.finalize_mesh(bot_cap, bevel_width=0.008, bevel_segments=3, subsurf_levels=0)

    # 6. Side waveguide emitter horn pointing +X
    bm_horn = bmesh.new()
    bmesh.ops.create_cone(
        bm_horn, cap_ends=True, segments=24, radius1=0.09, radius2=0.16, depth=0.34,
        matrix=Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    horn = ck.add_mesh_object(f"{name}_WaveguideHorn", bm_horn, mat=mat_steel, location=(0.56, 0, 0), parent=root)
    ck.finalize_mesh(horn, bevel_width=0.006, bevel_segments=2, subsurf_levels=0)

    parts_for_explosion = [
        (top_cap, Vector((0, 0, 0.38))),
        (shell, Vector((0, -0.35, 0.12))),
        (fins, Vector((0, 0, 0.14))),
        (horn, Vector((0.36, 0, 0))),
        (bot_cap, Vector((0, 0, -0.22))),
    ]
    return root, parts_for_explosion


def build_layered_planet(name="Hero_Earth", location=(0.0, 0.0, 0.78), radius=0.68):
    """
    Ultra-high-detail layered Earth / Planetary Core prop for Space Stage ('What If' pillar).
    Features: displaced procedural continent/ocean globe + glowing Fresnel atmosphere shell
    + tilted orbital satellite ring.
    """
    root = bpy.data.objects.new(name, None)
    root.location = Vector(location)
    bpy.context.scene.collection.objects.link(root)

    # Procedural ocean + continent shader
    mat_earth = bpy.data.materials.new("Planet_Surface")
    mat_earth.use_nodes = True
    nt = mat_earth.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.2
    noise.inputs["Detail"].default_value = 10.0
    noise.inputs["Roughness"].default_value = 0.62

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.44
    ramp.color_ramp.elements[0].color = (0.02, 0.11, 0.36, 1.0)
    e1 = ramp.color_ramp.elements.new(0.51)
    e1.color = (0.08, 0.36, 0.16, 1.0)
    ramp.color_ramp.elements[2].position = 0.68
    ramp.color_ramp.elements[2].color = (0.48, 0.42, 0.28, 1.0)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.02

    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    ck.set_bsdf(bsdf, "Roughness", 0.35)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=radius)
    globe = ck.add_mesh_object(f"{name}_Globe", bm, mat=mat_earth, parent=root)
    for p in globe.data.polygons:
        p.use_smooth = True

    # Atmospheric Fresnel glow shell
    mat_atmo = ck.make_xray_cutaway("Planet_Atmo", edge_color=(0.14, 0.60, 1.0, 1.0), strength=3.6, fresnel_blend=0.22)
    bm2 = bmesh.new()
    bmesh.ops.create_uvsphere(bm2, u_segments=48, v_segments=24, radius=radius * 1.065)
    atmo = ck.add_mesh_object(f"{name}_Atmosphere", bm2, mat=mat_atmo, parent=root)
    for p in atmo.data.polygons:
        p.use_smooth = True

    return root, globe


def build_chocolate_bar(name="Hero_ChocolateBar", location=(1.05, 0.0, 0.08), scale=1.0):
    """Beveled segmented dark-chocolate bar + foil wrapper (Accidental Microwave Invention prop)."""
    root = bpy.data.objects.new(name, None)
    root.location = Vector(location)
    root.scale = (scale, scale, scale)
    bpy.context.scene.collection.objects.link(root)

    mat_choc = ck.make_pbr_surface(
        "Dark_Chocolate",
        base_color=(0.14, 0.055, 0.025, 1.0),
        dark_color=(0.08, 0.03, 0.012, 1.0),
        roughness=0.24,
        scale=16.0,
        bump_strength=0.05,
    )
    mat_foil = ck.make_pbr_metal("Silver_Foil", base_color=(0.82, 0.84, 0.88, 1.0), metallic=0.98, roughness=0.16)

    # Base slab
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((0.46, 0.72, 0.045, 1.0)))
    slab = ck.add_mesh_object(f"{name}_Slab", bm, mat=mat_choc, parent=root)
    ck.finalize_mesh(slab, bevel_width=0.008, bevel_segments=3, subsurf_levels=0)

    # 2x4 beveled chocolate pips
    for ix in range(2):
        for iy in range(4):
            px = -0.105 + ix * 0.21
            py = -0.255 + iy * 0.17
            bm_p = bmesh.new()
            bmesh.ops.create_cone(
                bm_p, cap_ends=True, segments=4, radius1=0.105, radius2=0.072, depth=0.042,
                matrix=Matrix.Rotation(math.radians(45), 4, "Z"),
            )
            pip = ck.add_mesh_object(f"{name}_Pip_{ix}_{iy}", bm_p, mat=mat_choc, location=(px, py, 0.04), parent=root)
            ck.finalize_mesh(pip, bevel_width=0.006, bevel_segments=2, subsurf_levels=0)

    # Torn foil collar around lower half
    bm_f = bmesh.new()
    bmesh.ops.create_cube(bm_f, size=1.0, matrix=Matrix.Diagonal((0.49, 0.34, 0.075, 1.0)))
    foil = ck.add_mesh_object(f"{name}_Foil", bm_f, mat=mat_foil, location=(0, -0.20, 0.01), parent=root)
    ck.finalize_mesh(foil, bevel_width=0.006, bevel_segments=2, subsurf_levels=0)

    return root
