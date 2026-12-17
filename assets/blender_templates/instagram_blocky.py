import bpy
import sys
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)

def cube(name, location, scale, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    mat = bpy.data.materials.new(name=name + "_Material")
    mat.diffuse_color = (*color, 1)
    obj.data.materials.append(mat)
    return obj

cube("Blocky_Floor", (0, 0, -0.5), (5, 5, 0.25), (0.12, 0.18, 0.28))
cube("Head", (0, 0, 2.5), (0.75, 0.75, 0.75), (0.95, 0.75, 0.55))
cube("Torso", (0, 0, 1.25), (0.9, 0.45, 1.0), (0.1, 0.55, 0.85))
cube("Arm_L", (-1.15, 0, 1.25), (0.55, 0.35, 0.35), (0.95, 0.75, 0.55))
cube("Arm_R", (1.15, 0, 1.25), (0.55, 0.35, 0.35), (0.95, 0.75, 0.55))

bpy.ops.object.camera_add(location=(7, -9, 6))
camera = bpy.context.object
camera.rotation_euler = (Vector((0, 0, 1.5)) - camera.location).to_track_quat("-Z", "Y").to_euler()
bpy.context.scene.camera = camera
bpy.ops.object.light_add(type="AREA", location=(3, -4, 8))
bpy.context.object.data.energy = 1500
bpy.context.object.data.size = 7

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT" if bpy.app.version >= (4, 0, 0) else "BLENDER_EEVEE"
scene.render.resolution_x = 1080
scene.render.resolution_y = 1920
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
bpy.context.scene.view_settings.view_transform = "Standard"
output_path = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "blocky_scene.png"
scene.render.filepath = output_path
bpy.ops.render.render(write_still=True)
