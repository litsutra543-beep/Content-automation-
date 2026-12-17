import bpy
import sys
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.5))
room = bpy.context.object
room.name = "Historical_Room"
room.scale = (7, 5, 0.25)

bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 2))
board = bpy.context.object
board.name = "Evidence_Board"
board.scale = (4, 0.12, 1.8)

bpy.ops.mesh.primitive_uv_sphere_add(location=(0, -1.5, 1))
character = bpy.context.object
character.name = "Cartoon_Cutout_Placeholder"
character.scale = (0.55, 0.55, 1.0)

world = bpy.context.scene.world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.035, 0.055, 0.09, 1)

bpy.ops.object.camera_add(location=(8, -10, 7))
camera = bpy.context.object
camera.rotation_euler = (Vector((0, 0, 2)) - camera.location).to_track_quat("-Z", "Y").to_euler()
bpy.context.scene.camera = camera
bpy.ops.object.light_add(type="AREA", location=(3, -4, 8))
bpy.context.object.data.energy = 1800
bpy.context.object.data.shape = "DISK"
bpy.context.object.data.size = 8

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT" if bpy.app.version >= (4, 0, 0) else "BLENDER_EEVEE"
scene.render.resolution_x = 1080
scene.render.resolution_y = 1920
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
bpy.context.scene.view_settings.view_transform = "Standard"
output_path = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "youtube_scene.png"
scene.render.filepath = output_path
bpy.ops.render.render(write_still=True)
