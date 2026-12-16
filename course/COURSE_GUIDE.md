# 4-Module Zero-Human 3D Cinematography & Ultra-High-Detail Asset Course

Built and visually verified in Blender Cycles for **Always Animate (`@always_animate`)**. Every module is a runnable `bpy` script backed by `cine_kit.py` and `prop_library.py`—zero human characters, zero blocky primitives, 100% 9:16 vertical Shorts safe-zone framing.

![4-Module Visual Proof Sheet](zero_human_cine_course_proof_sheet.png)

## Module 1 — Camera Motion, Lens Language & 9:16 Safe-Zone Framing
- **Script:** `course/module1_camera_lens.py`
- **Techniques Proven:**
  - 9:16 vertical safe-zone composition (middle 55% hero zone, keeping top Shorts HUD and bottom 22% bold caption area clear).
  - Bezier-eased dolly push-in (`ck.animate_dolly_push_in`), shallow depth-of-field (`f/1.8`), and procedural F-curve micro handheld drift (`ck.add_micro_handheld_drift`).
  - **Ultra-High-Detail Hero Asset:** Machined titanium & brass aviation altimeter (`pl.build_precision_altimeter`) with beveled mounting flange, corner hex bolts, 56-tooth knurled brass bezel, 16 domed rivets, glowing cyan dial ticks, animated indicator needle, and domed Fresnel glass crystal.

## Module 2 — Background & World Making (3 Zero-Human Environments)
- **Script:** `course/module2_backgrounds.py` (`--env space | diorama | workshop`)
- **Techniques Proven:**
  - **Miniature Diorama World** (`ck.build_diorama_world`) for *Real-Life Incidents*: beveled plinth, textured asphalt tarmac, painted centerline dashes, glowing amber runway edge lights, and distant radar dome tower.
  - **Volumetric Sci-Fi / Space Stage** (`ck.build_space_stage`) for *"What If" Incidents*: layered procedural ocean/continent planet with crisp Fresnel atmosphere limb rim, glowing anomaly ring, concentric orbital telemetry rings, and 3D starfield.
  - **Warm Macro Workshop Desk** (`ck.build_macro_workshop`) for *Accidental Inventions*: beveled oak planks, brass calibration ruler, dark industrial backdrop, and bokeh amber lab flask.

## Module 3 — Lighting, Volumetrics & Fresnel X-Ray Cutaway Shaders
- **Script:** `course/module3_lighting_cutaway.py`
- **Techniques Proven:**
  - High-contrast 3-point area lighting (`ck.setup_studio_3point_lighting`) with warm key + cyan rim separation and AgX/Filmic tone mapping.
  - Crystal-clear Fresnel x-ray cutaway shader (`ck.make_xray_cutaway`) revealing an 8-cavity copper anode block, stacked machined copper cooling fins, glowing tungsten cathode core, riveted brushed-titanium caps, and waveguide horn (`pl.build_cutaway_magnetron`).

## Module 4 — Hero Object Animation, Exploded Assembly & Pacing
- **Script:** `course/module4_animation_pacing.py`
- **Techniques Proven:**
  - Staggered Bezier-eased exploded mechanical assembly (`ck.animate_exploded_assembly`).
  - Animated electromagnetic energy wave rings (`ck.add_energy_wave_rings`) radiating from the magnetron horn across the macro oak workbench onto a beveled foil-wrapped dark chocolate bar (`pl.build_chocolate_bar`).

## Running Any Module Locally or on Colab
```bash
blender -b -P course/module1_camera_lens.py -- out_mod1.png
blender -b -P course/module2_backgrounds.py -- out_mod2.png --env space
blender -b -P course/module3_lighting_cutaway.py -- out_mod3.png
blender -b -P course/module4_animation_pacing.py -- out_mod4.png
```
Add `--full` for full `1080x1920` 48-sample output.
