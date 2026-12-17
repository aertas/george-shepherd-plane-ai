"""Render a razor-sharp 2400x2400 transparent RGBA top-down PNG of the 1946 Flying Boat for wing-wipe transitions."""
import bpy
from pathlib import Path
from mathutils import Vector

proj = Path(__file__).resolve().parent.parent
out_path = proj / "renders" / "plane_top_4k_rgba.png"
out_path.parent.mkdir(parents=True, exist_ok=True)

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT"
if hasattr(scene, "eevee"):
    scene.eevee.taa_render_samples = 48
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.resolution_x = 2400
scene.render.resolution_y = 2400
scene.render.resolution_percentage = 100

# Create clean orthographic top camera (nose pointing straight UP / +Y in Blender)
cam_data = bpy.data.cameras.new("Cam_Top_4K_Wipe")
cam_data.type = "ORTHO"
cam_data.ortho_scale = 58.0
cam_data.clip_start = 0.2
cam_data.clip_end = 400.0
cam_obj = bpy.data.objects.new("Cam_Top_4K_Wipe", cam_data)
scene.collection.objects.link(cam_obj)
cam_obj.location = Vector((0.0, 0.5, 80.0))
cam_obj.rotation_euler = (0.0, 0.0, 0.0)
scene.camera = cam_obj

# Ensure crisp even top lighting so yellow & red colors pop brightly on green cutting mat
light_data = bpy.data.lights.new("Sun_Top_Wipe", type="SUN")
light_data.energy = 3.2
light_obj = bpy.data.objects.new("Sun_Top_Wipe", light_data)
scene.collection.objects.link(light_obj)
light_obj.rotation_euler = (0.28, -0.22, 0.35)

scene.render.filepath = str(out_path)
bpy.ops.render.render(write_still=True)
print(f"[render_top_4k] Saved: {out_path}")
