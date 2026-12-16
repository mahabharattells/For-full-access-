"""
cine_kit.py — Zero-Human Cinematography, Lighting, Cutaway Shader & Ultra-High-Detail bmesh Toolkit
Compatible with Blender 3.4+ and Blender 4.x (Cycles CPU & EEVEE).

Used by:
- 4-Module Zero-Human Cinematography & Ultra-High-Detail Asset Course
- Daily Self-Improving AI Blender Shorts Pipeline (Always Animate / @always_animate)
"""

import math
import os
import urllib.request
import json
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix


# ==============================================================================
# 1. BLENDER 3.x / 4.x COMPATIBILITY HELPERS
# ==============================================================================

def set_bsdf(bsdf, name, value):
    """Safely set Principled BSDF socket across Blender 3.x and 4.x."""
    aliases = {
        "Specular IOR Level": ["Specular IOR Level", "Specular"],
        "Specular": ["Specular IOR Level", "Specular"],
        "Transmission Weight": ["Transmission Weight", "Transmission"],
        "Transmission": ["Transmission Weight", "Transmission"],
        "Coat Weight": ["Coat Weight", "Clearcoat"],
        "Coat Roughness": ["Coat Roughness", "Clearcoat Roughness"],
        "Emission Color": ["Emission Color", "Emission"],
        "Emission Strength": ["Emission Strength"],
        "Subsurface Weight": ["Subsurface Weight", "Subsurface"],
    }
    candidates = aliases.get(name, [name])
    for key in candidates:
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = value
            return True
    return False


def clear_scene():
    """Reset the Blender scene completely."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    return scene


def configure_vertical_render(
    scene,
    width=1080,
    height=1920,
    fps=24,
    samples=48,
    engine="CYCLES",
    use_denoising=True,
):
    """Configure 9:16 vertical Shorts render with Filmic/AgX color management."""
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"

    scene.render.engine = engine
    if engine == "CYCLES":
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.03
        scene.cycles.max_bounces = 8
        scene.cycles.diffuse_bounces = 3
        scene.cycles.glossy_bounces = 4
        scene.cycles.transmission_bounces = 6
        scene.cycles.volume_bounces = 1
        scene.cycles.transparent_max_bounces = 6
        # Only enable OpenImageDenoise if this Blender binary was built with OIDN
        has_oidn = bool(getattr(bpy.app.build_options, "openimagedenoise", False))
        if use_denoising and has_oidn:
            scene.cycles.use_denoising = True
            try:
                scene.cycles.denoiser = "OPENIMAGEDENOISE"
            except Exception:
                scene.cycles.use_denoising = False
        else:
            scene.cycles.use_denoising = False
    else:
        if hasattr(scene, "eevee"):
            scene.eevee.taa_render_samples = max(32, samples)
            if hasattr(scene.eevee, "use_bloom"):
                scene.eevee.use_bloom = True
                scene.eevee.bloom_intensity = 0.08
            if hasattr(scene.eevee, "use_ssr"):
                scene.eevee.use_ssr = True

    # Color management: prefer AgX (Blender 4+) else Filmic (Blender 3.x)
    for vt in ("AgX", "Filmic"):
        try:
            scene.view_settings.view_transform = vt
            break
        except Exception:
            pass
    for look in ("AgX - Medium High Contrast", "Medium High Contrast", "High Contrast", "None"):
        try:
            scene.view_settings.look = look
            break
        except Exception:
            pass
    scene.view_settings.exposure = 0.15


# ==============================================================================
# 2. MODULE 1 — CAMERA MOTION, LENS LANGUAGE & 9:16 SAFE-ZONE FRAMING
# ==============================================================================

def create_cine_camera(
    name="CineCam",
    location=(0.0, -4.5, 1.4),
    target=(0.0, 0.0, 0.7),
    lens_mm=50.0,
    fstop=1.8,
    use_dof=True,
):
    """
    Create a 9:16 vertical cinematography camera tracked to an empty target.
    The hero subject stays centered in the middle 55% safe zone (clear of top
    YouTube Shorts HUD and bottom bold 3-word caption zone).
    """
    scene = bpy.context.scene
    target_empty = bpy.data.objects.new(f"{name}_Target", None)
    target_empty.empty_display_type = "SPHERE"
    target_empty.empty_display_size = 0.15
    target_empty.location = Vector(target)
    scene.collection.objects.link(target_empty)

    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens_mm
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 500.0
    cam_data.dof.use_dof = use_dof
    cam_data.dof.focus_object = target_empty
    cam_data.dof.aperture_fstop = fstop
    cam_data.dof.aperture_blades = 7

    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = Vector(location)
    scene.collection.objects.link(cam_obj)

    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = target_empty
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    scene.camera = cam_obj
    return cam_obj, target_empty


def _set_bezier_ease(obj, data_path=None):
    """Apply smooth Bezier easing to all animation keyframes on obj."""
    if not obj.animation_data or not obj.animation_data.action:
        return
    for fc in obj.animation_data.action.fcurves:
        if data_path and fc.data_path != data_path:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"


def animate_dolly_push_in(cam_obj, start_loc, end_loc, f_start, f_end):
    """Smooth Bezier-eased dolly push-in between two 3D coordinates."""
    cam_obj.location = Vector(start_loc)
    cam_obj.keyframe_insert(data_path="location", frame=f_start)
    cam_obj.location = Vector(end_loc)
    cam_obj.keyframe_insert(data_path="location", frame=f_end)
    _set_bezier_ease(cam_obj, "location")


def animate_orbit_reveal(
    cam_obj,
    center=(0.0, 0.0, 0.8),
    radius=3.2,
    height_start=1.1,
    height_end=1.6,
    angle_start_deg=-35.0,
    angle_end_deg=45.0,
    f_start=1,
    f_end=72,
    steps=7,
):
    """Smooth orbital hero reveal around a target center."""
    cx, cy, _ = center
    for i in range(steps + 1):
        t = i / float(steps)
        frame = int(round(f_start + t * (f_end - f_start)))
        ang = math.radians(angle_start_deg + t * (angle_end_deg - angle_start_deg))
        z = height_start + t * (height_end - height_start)
        x = cx + radius * math.sin(ang)
        y = cy - radius * math.cos(ang)
        cam_obj.location = Vector((x, y, z))
        cam_obj.keyframe_insert(data_path="location", frame=frame)
    _set_bezier_ease(cam_obj, "location")


def animate_whip_pan(target_empty, loc_a, loc_b, f_start, f_end):
    """Fast energetic whip-pan transition of camera focus target."""
    target_empty.location = Vector(loc_a)
    target_empty.keyframe_insert(data_path="location", frame=f_start)
    mid_f = f_start + max(2, int((f_end - f_start) * 0.45))
    mid_loc = Vector(loc_a).lerp(Vector(loc_b), 0.15)
    target_empty.location = mid_loc
    target_empty.keyframe_insert(data_path="location", frame=mid_f)
    target_empty.location = Vector(loc_b)
    target_empty.keyframe_insert(data_path="location", frame=f_end)
    _set_bezier_ease(target_empty, "location")


def animate_rack_focus(cam_obj, target_empty, loc_a, loc_b, f_start, f_end, fstop=1.8):
    """Shallow DOF rack focus shifting target from foreground object to background hero."""
    cam_obj.data.dof.use_dof = True
    cam_obj.data.dof.aperture_fstop = fstop
    cam_obj.data.dof.focus_object = target_empty
    target_empty.location = Vector(loc_a)
    target_empty.keyframe_insert(data_path="location", frame=f_start)
    target_empty.location = Vector(loc_b)
    target_empty.keyframe_insert(data_path="location", frame=f_end)
    _set_bezier_ease(target_empty, "location")


def add_micro_handheld_drift(cam_obj, strength=0.018, scale=18.0):
    """Subtle procedural handheld micro-drift using F-curve Noise modifiers."""
    if not cam_obj.animation_data or not cam_obj.animation_data.action:
        cam_obj.keyframe_insert(data_path="location", frame=1)
    for idx in range(3):
        fc = cam_obj.animation_data.action.fcurves.find("location", index=idx)
        if fc is None:
            continue
        mod = fc.modifiers.new(type="NOISE")
        mod.scale = scale + idx * 3.7
        mod.strength = strength * (0.7 if idx == 2 else 1.0)
        mod.phase = idx * 11.3


# ==============================================================================
# 3. ULTRA-HIGH-DETAIL BMESH & PROCEDURAL MICRO-DETAIL HELPERS
# ==============================================================================

def finalize_mesh(obj, bevel_width=0.008, bevel_segments=3, subsurf_levels=1, smooth=True):
    """Apply Bevel + optional Subdivision + smooth shading so zero edges look blocky."""
    if smooth and obj.type == "MESH":
        for poly in obj.data.polygons:
            poly.use_smooth = True
        if hasattr(obj.data, "use_auto_smooth"):
            obj.data.use_auto_smooth = True
            obj.data.auto_smooth_angle = math.radians(38.0)

    if bevel_width > 0:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = bevel_width
        bev.segments = bevel_segments
        bev.limit_method = "ANGLE"
        bev.angle_limit = math.radians(30.0)
        bev.use_clamp_overlap = True

    if subsurf_levels > 0:
        sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        sub.levels = subsurf_levels
        sub.render_levels = subsurf_levels
    return obj


def add_mesh_object(name, bm, mat=None, location=(0, 0, 0), rotation=(0, 0, 0), parent=None):
    """Convert a bmesh to a linked Blender mesh object and free the bmesh."""
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(location)
    obj.rotation_euler = Euler(rotation, "XYZ")
    bpy.context.scene.collection.objects.link(obj)
    if mat is not None:
        obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def add_rivet_ring(
    name,
    radius,
    count=16,
    rivet_radius=0.018,
    z_offset=0.0,
    axis="Z",
    mat=None,
    parent=None,
):
    """Create a precision ring of domed micro-rivets or hex bolts."""
    bm = bmesh.new()
    for i in range(count):
        ang = (2.0 * math.pi * i) / count
        if axis == "Z":
            pos = Vector((radius * math.cos(ang), radius * math.sin(ang), z_offset))
            rot = Matrix.Identity(4)
        elif axis == "Y":
            pos = Vector((radius * math.cos(ang), z_offset, radius * math.sin(ang)))
            rot = Matrix.Rotation(math.radians(-90), 4, "X")
        else:
            pos = Vector((z_offset, radius * math.cos(ang), radius * math.sin(ang)))
            rot = Matrix.Rotation(math.radians(90), 4, "Y")

        mat_xform = Matrix.Translation(pos) @ rot @ Matrix.Scale(0.55, 4, (0, 0, 1))
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=6, radius=rivet_radius, matrix=mat_xform)

    obj = add_mesh_object(name, bm, mat=mat, parent=parent)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def add_knurled_ring(
    name,
    inner_r=0.42,
    outer_r=0.48,
    depth=0.09,
    teeth=64,
    mat=None,
    location=(0, 0, 0),
    rotation=(0, 0, 0),
    parent=None,
):
    """Create a precision machined knurled bezel ring using bmesh."""
    bm = bmesh.new()
    verts_front_in, verts_front_out = [], []
    verts_back_in, verts_back_out = [], []
    half_d = depth * 0.5
    n = teeth * 2
    for i in range(n):
        ang = (2.0 * math.pi * i) / n
        r_out = outer_r if (i % 2 == 0) else (outer_r - 0.014)
        c, s = math.cos(ang), math.sin(ang)
        verts_front_in.append(bm.verts.new((inner_r * c, inner_r * s, half_d)))
        verts_front_out.append(bm.verts.new((r_out * c, r_out * s, half_d)))
        verts_back_in.append(bm.verts.new((inner_r * c, inner_r * s, -half_d)))
        verts_back_out.append(bm.verts.new((r_out * c, r_out * s, -half_d)))

    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((verts_front_in[i], verts_front_out[i], verts_front_out[j], verts_front_in[j]))
        bm.faces.new((verts_back_out[i], verts_back_in[i], verts_back_in[j], verts_back_out[j]))
        bm.faces.new((verts_front_out[i], verts_back_out[i], verts_back_out[j], verts_front_out[j]))
        bm.faces.new((verts_back_in[i], verts_front_in[i], verts_front_in[j], verts_back_in[j]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = add_mesh_object(name, bm, mat=mat, location=location, rotation=rotation, parent=parent)
    finalize_mesh(obj, bevel_width=0.003, bevel_segments=2, subsurf_levels=0, smooth=True)
    return obj


def add_cooling_fins(
    name,
    inner_r=0.22,
    outer_r=0.38,
    fin_thickness=0.014,
    fin_count=9,
    spacing=0.042,
    mat=None,
    location=(0, 0, 0),
    rotation=(0, 0, 0),
    parent=None,
):
    """Stack machined circular heat-sink cooling fins along local Z."""
    bm = bmesh.new()
    start_z = -0.5 * (fin_count - 1) * spacing
    for k in range(fin_count):
        z0 = start_z + k * spacing - fin_thickness * 0.5
        z1 = z0 + fin_thickness
        segs = 40
        v_in_b, v_out_b, v_in_t, v_out_t = [], [], [], []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            c, s = math.cos(ang), math.sin(ang)
            v_in_b.append(bm.verts.new((inner_r * c, inner_r * s, z0)))
            v_out_b.append(bm.verts.new((outer_r * c, outer_r * s, z0)))
            v_in_t.append(bm.verts.new((inner_r * c, inner_r * s, z1)))
            v_out_t.append(bm.verts.new((outer_r * c, outer_r * s, z1)))
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((v_in_t[i], v_out_t[i], v_out_t[j], v_in_t[j]))
            bm.faces.new((v_out_b[i], v_in_b[i], v_in_b[j], v_out_b[j]))
            bm.faces.new((v_out_t[i], v_out_b[i], v_out_b[j], v_out_t[j]))
            bm.faces.new((v_in_b[i], v_in_t[i], v_in_t[j], v_in_b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = add_mesh_object(name, bm, mat=mat, location=location, rotation=rotation, parent=parent)
    finalize_mesh(obj, bevel_width=0.0025, bevel_segments=2, subsurf_levels=0, smooth=True)
    return obj


# ==============================================================================
# 4. MODULE 3 — PBR, CC0 TEXTURE FETCHER, FRESNEL GLASS & X-RAY CUTAWAY SHADERS
# ==============================================================================

def fetch_polyhaven_pbr(asset_id="brushed_concrete", cache_dir="/tmp/pbr_cache", resolution="1k"):
    """
    Download free CC0 PBR texture maps (Diffuse, Roughness, Normal) from Poly Haven API.
    Returns dict of local paths or {} if offline (falls back cleanly to procedural PBR).
    """
    os.makedirs(cache_dir, exist_ok=True)
    out = {}
    headers = {"User-Agent": "Mozilla/5.0 (compatible; AlwaysAnimateBlender/1.0)"}
    try:
        req = urllib.request.Request(f"https://api.polyhaven.com/files/{asset_id}", headers=headers)
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for map_key, slot in [("Diffuse", "diffuse"), ("Rough", "roughness"), ("nor_gl", "normal")]:
            info = data.get(map_key, {}).get(resolution, {}).get("jpg")
            if not info or "url" not in info:
                continue
            local_path = os.path.join(cache_dir, f"{asset_id}_{slot}_{resolution}.jpg")
            if not os.path.exists(local_path):
                dl_req = urllib.request.Request(info["url"], headers=headers)
                with urllib.request.urlopen(dl_req, timeout=12) as r, open(local_path, "wb") as f:
                    f.write(r.read())
            out[slot] = local_path
    except Exception:
        return {}
    return out


def make_pbr_metal(
    name,
    base_color=(0.72, 0.53, 0.24, 1.0),
    metallic=0.95,
    roughness=0.26,
    noise_scale=28.0,
    bump_strength=0.08,
    anisotropic=0.25,
):
    """Procedural micro-scratched / brushed PBR metal with subtle roughness & bump variation."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.65

    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value = 0.25
    ramp.inputs["From Max"].default_value = 0.75
    ramp.inputs["To Min"].default_value = max(0.05, roughness - 0.12)
    ramp.inputs["To Max"].default_value = min(0.95, roughness + 0.14)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.004

    set_bsdf(bsdf, "Base Color", base_color)
    set_bsdf(bsdf, "Metallic", metallic)
    set_bsdf(bsdf, "Coat Weight", 0.15)
    set_bsdf(bsdf, "Coat Roughness", 0.12)
    if "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = anisotropic

    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_pbr_surface(
    name,
    base_color=(0.18, 0.13, 0.09, 1.0),
    dark_color=(0.09, 0.06, 0.04, 1.0),
    roughness=0.45,
    scale=12.0,
    bump_strength=0.18,
    stretch=(1.0, 6.0, 1.0),
    polyhaven_id=None,
):
    """Rich procedural or Poly Haven CC0 PBR surface (wood, concrete, asphalt, polymer)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    tex_maps = fetch_polyhaven_pbr(polyhaven_id) if polyhaven_id else {}
    if tex_maps.get("diffuse"):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (2.0, 2.0, 2.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

        img_d = nt.nodes.new("ShaderNodeTexImage")
        img_d.image = bpy.data.images.load(tex_maps["diffuse"], check_existing=True)
        nt.links.new(mp.outputs["Vector"], img_d.inputs["Vector"])
        nt.links.new(img_d.outputs["Color"], bsdf.inputs["Base Color"])

        if tex_maps.get("roughness"):
            img_r = nt.nodes.new("ShaderNodeTexImage")
            img_r.image = bpy.data.images.load(tex_maps["roughness"], check_existing=True)
            img_r.image.colorspace_settings.name = "Non-Color"
            nt.links.new(mp.outputs["Vector"], img_r.inputs["Vector"])
            nt.links.new(img_r.outputs["Color"], bsdf.inputs["Roughness"])
        else:
            set_bsdf(bsdf, "Roughness", roughness)

        if tex_maps.get("normal"):
            img_n = nt.nodes.new("ShaderNodeTexImage")
            img_n.image = bpy.data.images.load(tex_maps["normal"], check_existing=True)
            img_n.image.colorspace_settings.name = "Non-Color"
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = 0.85
            nt.links.new(mp.outputs["Vector"], img_n.inputs["Vector"])
            nt.links.new(img_n.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return mat

    # High-detail procedural PBR fallback
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 10.0
    noise.inputs["Roughness"].default_value = 0.68
    noise.inputs["Distortion"].default_value = 0.45

    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.inputs["Color1"].default_value = dark_color
    mix.inputs["Color2"].default_value = base_color

    ramp_r = nt.nodes.new("ShaderNodeMapRange")
    ramp_r.inputs["To Min"].default_value = max(0.12, roughness - 0.15)
    ramp_r.inputs["To Max"].default_value = min(0.95, roughness + 0.18)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.01

    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], mix.inputs["Fac"])
    nt.links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], ramp_r.inputs["Value"])
    nt.links.new(ramp_r.outputs["Result"], bsdf.inputs["Roughness"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_fresnel_glass(name="FresnelGlass", tint=(0.86, 0.96, 1.0, 1.0), ior=1.48, roughness=0.04):
    """Crystal-clear physical glass with Fresnel specular reflection."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    set_bsdf(bsdf, "Base Color", tint)
    set_bsdf(bsdf, "Roughness", roughness)
    set_bsdf(bsdf, "Transmission Weight", 0.95)
    set_bsdf(bsdf, "IOR", ior)
    set_bsdf(bsdf, "Coat Weight", 0.35)
    set_bsdf(bsdf, "Coat Roughness", 0.03)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_xray_cutaway(
    name="XRayCutaway",
    edge_color=(0.08, 0.82, 1.0, 1.0),
    strength=3.8,
    fresnel_blend=0.32,
):
    """Glowing Fresnel x-ray / holographic cutaway shell so inner mechanisms shine through."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    emis = nt.nodes.new("ShaderNodeEmission")
    emis.inputs["Color"].default_value = edge_color
    emis.inputs["Strength"].default_value = strength

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = fresnel_blend

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.55
    ramp.color_ramp.elements[0].color = (0.015, 0.015, 0.015, 1.0)
    ramp.color_ramp.elements[1].position = 0.92
    ramp.color_ramp.elements[1].color = (0.88, 0.88, 0.88, 1.0)

    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix.inputs[1])
    nt.links.new(emis.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


def make_emissive_callout(name="CalloutGlow", color=(1.0, 0.24, 0.12, 1.0), strength=7.5):
    """High-contrast glowing emission material for callout rings, laser beams, and energy waves."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emis = nt.nodes.new("ShaderNodeEmission")
    emis.inputs["Color"].default_value = color
    emis.inputs["Strength"].default_value = strength
    nt.links.new(emis.outputs["Emission"], out.inputs["Surface"])
    return mat


# ==============================================================================
# 5. LIGHTING & VOLUMETRICS
# ==============================================================================

def setup_studio_3point_lighting(
    target=(0.0, 0.0, 0.7),
    key_energy=320.0,
    fill_energy=95.0,
    rim_energy=240.0,
    key_color=(1.0, 0.94, 0.86),
    fill_color=(0.68, 0.84, 1.0),
    rim_color=(0.35, 0.78, 1.0),
    world_strength=0.18,
    world_color=(0.03, 0.04, 0.07, 1.0),
    add_volumetric_haze=False,
    haze_density=0.012,
):
    """Create a cinematic 3-point area lighting rig + optional subtle volumetric fog."""
    scene = bpy.context.scene
    tgt = Vector(target)

    def _add_area(name, loc, energy, color, size):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.color = color
        ld.size = size
        ld.shape = "RECTANGLE"
        ld.size_y = size * 0.65
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        scene.collection.objects.link(lo)
        direction = tgt - lo.location
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lo

    key = _add_area("KeyLight", (tgt.x + 2.6, tgt.y - 2.4, tgt.z + 2.8), key_energy, key_color, 1.8)
    fill = _add_area("FillLight", (tgt.x - 3.0, tgt.y - 1.8, tgt.z + 1.4), fill_energy, fill_color, 2.6)
    rim = _add_area("RimLight", (tgt.x - 1.2, tgt.y + 3.0, tgt.z + 2.2), rim_energy, rim_color, 1.5)

    world = scene.world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    w_out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = world_color
    bg.inputs["Strength"].default_value = world_strength
    nt.links.new(bg.outputs["Background"], w_out.inputs["Surface"])

    if add_volumetric_haze:
        vol = nt.nodes.new("ShaderNodeVolumeScatter")
        vol.inputs["Color"].default_value = (0.72, 0.85, 1.0, 1.0)
        vol.inputs["Density"].default_value = haze_density
        vol.inputs["Anisotropy"].default_value = 0.55
        nt.links.new(vol.outputs["Volume"], w_out.inputs["Volume"])

    return key, fill, rim


# ==============================================================================
# 6. MODULE 2 — 3 REUSABLE ZERO-HUMAN 3D ENVIRONMENTS
# ==============================================================================

def build_diorama_world(parent_name="Env_Diorama"):
    """
    Environment 1: Miniature Runway & Aviation/Real-Life Incident Diorama World.
    Includes chamfered display plinth, asphalt tarmac with painted centerline & runway edge
    lights, miniature radar dome tower, and distant silhouette mountain horizon.
    """
    root = bpy.data.objects.new(parent_name, None)
    bpy.context.scene.collection.objects.link(root)

    mat_asphalt = make_pbr_surface(
        "Diorama_Asphalt",
        base_color=(0.08, 0.085, 0.095, 1.0),
        dark_color=(0.04, 0.042, 0.05, 1.0),
        roughness=0.72,
        scale=36.0,
        bump_strength=0.22,
        stretch=(1.0, 1.0, 1.0),
    )
    mat_plinth = make_pbr_metal("Diorama_Plinth", base_color=(0.12, 0.14, 0.18, 1.0), metallic=0.6, roughness=0.38)
    mat_paint = make_pbr_surface("Runway_Stripe", base_color=(0.92, 0.92, 0.88, 1.0), dark_color=(0.78, 0.78, 0.74, 1.0), roughness=0.5)
    mat_amber = make_emissive_callout("Runway_Edge_Light", color=(1.0, 0.65, 0.12, 1.0), strength=6.5)
    mat_cyan = make_emissive_callout("Radar_Beacon", color=(0.15, 0.85, 1.0, 1.0), strength=5.0)
    mat_concrete = make_pbr_surface("Radar_Concrete", base_color=(0.45, 0.47, 0.50, 1.0), dark_color=(0.30, 0.32, 0.35, 1.0), roughness=0.65)

    # Chamfered plinth base
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((5.2, 7.6, 0.36, 1.0)))
    plinth = add_mesh_object("Diorama_Plinth_Mesh", bm, mat=mat_plinth, location=(0, 0.8, -0.18), parent=root)
    finalize_mesh(plinth, bevel_width=0.04, bevel_segments=3, subsurf_levels=0)

    # Tarmac surface
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((4.8, 7.2, 0.06, 1.0)))
    tarmac = add_mesh_object("Runway_Tarmac", bm, mat=mat_asphalt, location=(0, 0.8, 0.03), parent=root)
    finalize_mesh(tarmac, bevel_width=0.01, bevel_segments=2, subsurf_levels=0)

    # Centerline dashed stripes
    for i in range(6):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((0.12, 0.68, 0.008, 1.0)))
        add_mesh_object(f"Runway_Dash_{i}", bm, mat=mat_paint, location=(0, -1.8 + i * 1.15, 0.064), parent=root)

    # Glowing runway edge lights along left & right shoulders
    for side in (-1.35, 1.35):
        for i in range(6):
            y = -1.9 + i * 1.1
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.045, radius2=0.03, depth=0.09)
            add_mesh_object(f"EdgeBase_{side}_{i}", bm, mat=mat_plinth, location=(side, y, 0.09), parent=root)
            bm2 = bmesh.new()
            bmesh.ops.create_uvsphere(bm2, u_segments=12, v_segments=8, radius=0.032)
            add_mesh_object(f"EdgeBulb_{side}_{i}", bm2, mat=mat_amber, location=(side, y, 0.145), parent=root)

    # Background miniature radar tower (depth layer)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.28, radius2=0.18, depth=1.15)
    tower = add_mesh_object("Radar_Tower", bm, mat=mat_concrete, location=(-1.75, 3.2, 0.62), parent=root)
    finalize_mesh(tower, bevel_width=0.015, bevel_segments=2, subsurf_levels=0)

    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.30)
    dome = add_mesh_object("Radar_Dome", bm, mat=mat_paint, location=(-1.75, 3.2, 1.38), parent=root)
    for p in dome.data.polygons:
        p.use_smooth = True

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.05)
    add_mesh_object("Radar_TopBeacon", bm, mat=mat_cyan, location=(-1.75, 3.2, 1.72), parent=root)

    return root


def build_space_stage(parent_name="Env_SpaceStage"):
    """
    Environment 2: Volumetric Sci-Fi / Space Stage for 'What If' scenarios.
    Includes deep starfield backdrop, subtle holographic orbital grid rings, and layered
    atmospheric rim glow.
    """
    root = bpy.data.objects.new(parent_name, None)
    bpy.context.scene.collection.objects.link(root)

    mat_grid = make_emissive_callout("Orbital_Grid_Glow", color=(0.12, 0.68, 1.0, 1.0), strength=2.2)
    mat_star = make_emissive_callout("Star_Glow", color=(0.90, 0.95, 1.0, 1.0), strength=5.5)

    # Concentric orbital telemetry rings
    for idx, r in enumerate((1.65, 2.35, 3.15)):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=r,
            minor_radius=0.008 + idx * 0.002,
            major_segments=96,
            minor_segments=10,
            location=(0.0, 0.0, 0.05),
        )
        ring = bpy.context.active_object
        ring.name = f"Orbital_Ring_{idx}"
        ring.data.materials.append(mat_grid)
        ring.parent = root

    # Deterministic 3D starfield dome behind hero
    bm = bmesh.new()
    for i in range(90):
        # Golden spiral distribution in background hemisphere
        u = (i + 0.5) / 90.0
        theta = math.pi * (1 + 5 ** 0.5) * i
        dist = 14.0 + (i % 5) * 2.2
        x = math.sin(theta) * (4.5 + u * 8.0)
        y = 7.5 + (i % 7) * 1.4
        z = -3.0 + u * 11.5
        sz = 0.025 + (i % 4) * 0.012
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=sz, matrix=Matrix.Translation((x, y, z)))
    add_mesh_object("Starfield_Mesh", bm, mat=mat_star, parent=root)

    return root


def build_macro_workshop(parent_name="Env_Workshop"):
    """
    Environment 3: Warm Macro Workshop / Lab Desk for 'How X Was Accidentally Made'.
    Includes grooved oak workbench, brass calibration ruler, bokeh lab glassware in background,
    and dark industrial backsplash.
    """
    root = bpy.data.objects.new(parent_name, None)
    bpy.context.scene.collection.objects.link(root)

    mat_wood = make_pbr_surface(
        "Oak_Workbench",
        base_color=(0.24, 0.14, 0.07, 1.0),
        dark_color=(0.11, 0.06, 0.03, 1.0),
        roughness=0.42,
        scale=10.0,
        bump_strength=0.16,
        stretch=(1.0, 8.0, 1.0),
    )
    mat_back = make_pbr_surface(
        "Workshop_Wall",
        base_color=(0.07, 0.08, 0.10, 1.0),
        dark_color=(0.04, 0.045, 0.06, 1.0),
        roughness=0.78,
        scale=18.0,
        bump_strength=0.14,
    )
    mat_brass = make_pbr_metal("Workshop_Brass", base_color=(0.78, 0.56, 0.22, 1.0), metallic=0.95, roughness=0.25)
    mat_glass = make_fresnel_glass("Lab_Glass", tint=(0.88, 0.97, 1.0, 1.0), roughness=0.05)
    mat_amber_liq = make_emissive_callout("Amber_Reagent", color=(1.0, 0.48, 0.08, 1.0), strength=1.8)

    # Planked oak desk surface (4 beveled planks for micro-seam realism)
    for idx in range(4):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((6.5, 0.96, 0.14, 1.0)))
        plank = add_mesh_object(
            f"Oak_Plank_{idx}",
            bm,
            mat=mat_wood,
            location=(0.0, -1.2 + idx * 0.98, -0.07),
            parent=root,
        )
        finalize_mesh(plank, bevel_width=0.012, bevel_segments=3, subsurf_levels=0)

    # Dark textured backdrop wall
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((8.0, 0.2, 5.5, 1.0)))
    add_mesh_object("Workshop_Backdrop", bm, mat=mat_back, location=(0.0, 2.8, 2.2), parent=root)

    # Brass precision ruler lying on foreground-right edge
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((1.4, 0.14, 0.016, 1.0)))
    ruler = add_mesh_object(
        "Brass_Ruler",
        bm,
        mat=mat_brass,
        location=(0.75, -0.65, 0.008),
        rotation=(0.0, 0.0, math.radians(-18)),
        parent=root,
    )
    finalize_mesh(ruler, bevel_width=0.003, bevel_segments=2, subsurf_levels=0)

    # Background lab Erlenmeyer flask (soft bokeh silhouette)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.34, radius2=0.09, depth=0.58)
    flask = add_mesh_object("Bg_Flask_Body", bm, mat=mat_glass, location=(-1.15, 1.35, 0.29), parent=root)
    sol = flask.modifiers.new("Solidify", type="SOLIDIFY")
    sol.thickness = 0.015
    finalize_mesh(flask, bevel_width=0.006, bevel_segments=2, subsurf_levels=1)

    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.24, radius2=0.17, depth=0.22)
    add_mesh_object("Bg_Flask_Liquid", bm, mat=mat_amber_liq, location=(-1.15, 1.35, 0.12), parent=root)

    return root


# ==============================================================================
# 7. MODULE 4 — HERO ANIMATION & CALLOUT FX HELPERS
# ==============================================================================

def add_callout_ring(
    name="CalloutRing",
    location=(0, 0, 0.8),
    rotation=(math.radians(90), 0, 0),
    radius=0.35,
    color=(1.0, 0.25, 0.12, 1.0),
    f_start=1,
    f_end=48,
):
    """Animated pulsing glowing callout ring for highlighting critical mechanical parts."""
    mat = make_emissive_callout(f"{name}_Mat", color=color, strength=8.0)
    bpy.ops.mesh.primitive_torus_add(
        major_radius=radius,
        minor_radius=0.012,
        major_segments=64,
        minor_segments=12,
        location=location,
        rotation=rotation,
    )
    ring = bpy.context.active_object
    ring.name = name
    ring.data.materials.append(mat)

    for step, s in enumerate((0.85, 1.12, 0.92, 1.08, 0.96)):
        f = int(f_start + step * (f_end - f_start) / 4.0)
        ring.scale = (s, s, s)
        ring.keyframe_insert(data_path="scale", frame=f)
    _set_bezier_ease(ring, "scale")
    return ring


def animate_exploded_assembly(parts_with_offsets, f_assembled=1, f_exploded=36, f_reassembled=72):
    """
    Animate a hero mechanical assembly exploding outward part-by-part and snapping back.
    parts_with_offsets: list of (bpy.types.Object, Vector_offset)
    """
    for idx, (obj, offset) in enumerate(parts_with_offsets):
        base_loc = obj.location.copy()
        stagger = idx * 2
        obj.location = base_loc
        obj.keyframe_insert(data_path="location", frame=f_assembled + stagger)
        obj.location = base_loc + Vector(offset)
        obj.keyframe_insert(data_path="location", frame=f_exploded + stagger)
        if f_reassembled > f_exploded:
            obj.location = base_loc
            obj.keyframe_insert(data_path="location", frame=f_reassembled + stagger)
        _set_bezier_ease(obj, "location")


def add_energy_wave_rings(
    name_prefix="WaveRing",
    origin=(0.0, 0.0, 0.65),
    direction=(1.0, 0.0, 0.0),
    count=5,
    travel_dist=1.45,
    color=(0.18, 0.85, 1.0, 1.0),
    f_start=1,
    f_end=72,
):
    """Spawn animated electromagnetic/radar wave rings radiating from a source."""
    mat = make_emissive_callout(f"{name_prefix}_Mat", color=color, strength=7.5)
    orig = Vector(origin)
    dvec = Vector(direction).normalized()
    rot_eul = dvec.to_track_quat("Z", "Y").to_euler()
    rings = []
    for i in range(count):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.14,
            minor_radius=0.011,
            major_segments=48,
            minor_segments=10,
            location=orig,
            rotation=rot_eul,
        )
        r = bpy.context.active_object
        r.name = f"{name_prefix}_{i}"
        r.data.materials.append(mat)
        phase = i / float(count)
        p_start = orig + dvec * (phase * travel_dist)
        p_end = orig + dvec * (min(1.0, phase + 0.55) * travel_dist)
        r.location = p_start
        r.scale = (0.7 + phase * 1.4,) * 3
        r.keyframe_insert(data_path="location", frame=f_start)
        r.keyframe_insert(data_path="scale", frame=f_start)
        r.location = p_end
        r.scale = (1.1 + phase * 2.1,) * 3
        r.keyframe_insert(data_path="location", frame=f_end)
        r.keyframe_insert(data_path="scale", frame=f_end)
        _set_bezier_ease(r)
        rings.append(r)
    return rings
