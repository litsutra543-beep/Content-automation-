from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import aim_camera, arguments, cartoon_png, configure_animation, cube, flat_disc, material, text


def _environment(topic: str) -> str:
    lowered = topic.lower()
    if "vault" in lowered or "bank" in lowered or "gold" in lowered:
        return "vault"
    if "museum" in lowered or "artifact" in lowered or "gallery" in lowered:
        return "museum"
    if "office" in lowered or "company" in lowered or "business" in lowered:
        return "office"
    if "landmark" in lowered or "palace" in lowered or "monument" in lowered:
        return "landmark"
    return "street"


def _environment_scene(kind: str) -> None:
    stone = (0.32, 0.39, 0.48, 1)
    sandstone = (0.73, 0.54, 0.32, 1)
    dark = (0.075, 0.11, 0.17, 1)
    cube("Environment_Floor", (0, 1, -0.2), (24, 20, 0.4), (0.22, 0.27, 0.32, 1))
    cube("Environment_Backdrop", (0, 5, 5), (24, 0.4, 10), (0.12, 0.16, 0.22, 1))

    if kind == "vault":
        cube("Vault_Reinforced_Wall", (0, 4.65, 4), (12, 0.45, 8), dark)
        cube("Vault_Door_Frame", (0, 4.3, 3.2), (4.7, 0.32, 5.2), (0.43, 0.48, 0.54, 1))
        cube("Vault_Door", (0, 4.08, 3.2), (3.9, 0.25, 4.4), (0.24, 0.31, 0.38, 1), 0.08)
        flat_disc("Vault_Dial", (0, 3.91, 3.25), 0.62, (0.81, 0.67, 0.35, 1))
        flat_disc("Vault_Dial_Hub", (0, 3.85, 3.25), 0.16, dark)
        for angle in range(0, 360, 45):
            radians = math.radians(angle)
            cube(
                f"Vault_Dial_Spokes_{angle}",
                (math.cos(radians) * 0.38, 3.83, 3.25 + math.sin(radians) * 0.38),
                (0.09, 0.05, 0.62),
                (0.9, 0.82, 0.62, 1),
            ).rotation_euler[1] = -radians
        for x in (-5.1, 5.1):
            cube("Vault_Rib", (x, 3.7, 3.8), (0.35, 0.7, 7.5), (0.28, 0.34, 0.39, 1))
        for row in range(3):
            for col in range(4):
                cube(
                    "Gold_Bar",
                    (-4.2 + col * 0.62, 2.0 + row * 0.06, 0.28 + row * 0.24),
                    (0.54, 0.34, 0.19),
                    (0.93, 0.68, 0.19, 1),
                    0.035,
                )
    elif kind == "museum":
        cube("Museum_Gallery_Wall", (0, 4.8, 4.2), (17, 0.5, 8.4), (0.83, 0.78, 0.66, 1))
        for x in (-6.5, -3.2, 0, 3.2, 6.5):
            cube("Gallery_Panel", (x, 4.47, 3.9), (2.3, 0.08, 3.6), (0.63, 0.48, 0.31, 1))
            cube("Gallery_Exhibit", (x, 4.37, 3.9), (1.95, 0.08, 3.25), (0.18, 0.29, 0.39, 1))
            cube("Gallery_Plaque", (x, 4.25, 2.15), (1.4, 0.08, 0.32), (0.86, 0.74, 0.48, 1))
        for x in (-5.3, 0, 5.3):
            cube("Museum_Pedestal", (x, 2.2, 0.85), (1.5, 1.2, 1.7), sandstone)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.62, location=(x, 2.2, 2.05))
            bpy.context.object.name = "Museum_Low_Poly_Artifact"
            bpy.context.object.data.materials.append(material("Artifact_Bronze", (0.67, 0.39, 0.17, 1)))
    elif kind == "office":
        cube("Office_Back_Wall", (0, 4.7, 4), (16, 0.5, 8), (0.51, 0.61, 0.67, 1))
        for x in (-5.5, 5.5):
            cube("Office_Window_Frame", (x, 4.35, 4.3), (3.3, 0.14, 3.2), (0.16, 0.24, 0.3, 1))
            cube("Office_Window_Glass", (x, 4.25, 4.3), (3.0, 0.08, 2.9), (0.34, 0.58, 0.72, 1))
        cube("Office_Desk", (0, 1.8, 1.35), (5.3, 1.25, 0.22), (0.36, 0.22, 0.13, 1))
        for x in (-2.2, 2.2):
            cube("Office_Desk_Leg", (x, 1.8, 0.68), (0.18, 0.95, 1.3), dark)
        for row in range(3):
            cube("Office_Binder", (-1.5 + row * 0.9, 1.65, 1.62), (0.65, 0.45, 0.48), (0.25, 0.42, 0.52, 1))
        for x in (-7.2, 7.2):
            cube("Office_Shelf", (x, 3.6, 2.7), (0.5, 1.4, 5.2), (0.23, 0.28, 0.3, 1))
    elif kind == "landmark":
        cube("Landmark_Base", (0, 4.2, 0.55), (12, 3.2, 1.1), sandstone)
        for x in (-4.2, -2.1, 0, 2.1, 4.2):
            cube("Landmark_Column", (x, 4.2, 3.0), (0.9, 1.0, 4.2), (0.79, 0.65, 0.43, 1))
            cube("Landmark_Column_Capital", (x, 4.2, 5.2), (1.25, 1.25, 0.35), (0.87, 0.73, 0.52, 1))
        cube("Landmark_Entablature", (0, 4.2, 5.55), (11.5, 1.3, 0.85), sandstone)
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=6.1, radius2=0, depth=2.2, location=(0, 4.2, 7.05))
        bpy.context.object.name = "Landmark_Roof"
        bpy.context.object.data.materials.append(material("Landmark_Roof_Stone", (0.61, 0.43, 0.26, 1)))
    else:
        cube("Street_Block_Left", (-7, 4.1, 4.2), (5, 1.2, 8.4), (0.56, 0.31, 0.23, 1))
        cube("Street_Block_Right", (7, 4.1, 4.2), (5, 1.2, 8.4), (0.48, 0.39, 0.28, 1))
        for x in (-7, 7):
            for row in range(3):
                for col in range(2):
                    cube(
                        "Street_Window",
                        (x - 0.9 + col * 1.8, 3.45, 2.5 + row * 2.1),
                        (0.95, 0.1, 1.2),
                        (0.18, 0.31, 0.42, 1),
                    )
        cube("Shopfront", (0, 3.7, 2.25), (4.2, 1.0, 4.5), (0.28, 0.33, 0.34, 1))
        cube("Shop_Window", (0, 3.12, 2.5), (3.3, 0.1, 2.7), (0.32, 0.53, 0.59, 1))
        cube("Shop_Canopy", (0, 3.2, 4.75), (4.7, 1.0, 0.55), (0.62, 0.19, 0.16, 1))
        cube("Street_Lamp_Pole", (-4.8, 1.5, 2.7), (0.16, 0.16, 5.4), dark)
        cube("Street_Lamp_Cap", (-4.8, 1.5, 5.6), (0.8, 0.7, 0.2), (0.91, 0.72, 0.34, 1))
        for x in range(-9, 10, 2):
            cube("Street_Paving_Stone", (x, -1.5, 0.025), (1.8, 2.2, 0.05), (0.31, 0.34, 0.36, 1))


def _evidence_board(topic: str) -> None:
    board_x, board_y, board_z = 2.3, -0.35, 3.6
    cube("Evidence_Board_Frame", (board_x, board_y, board_z), (5.8, 0.28, 3.6), (0.34, 0.22, 0.13, 1))
    cube("Evidence_Board_Cork", (board_x, board_y - 0.17, board_z), (5.5, 0.08, 3.3), (0.68, 0.51, 0.31, 1))
    text("Evidence_Board_Title", "CASE FILE", (0.0, board_y - 0.25, 4.92), 0.34, (0.96, 0.86, 0.63, 1))
    note_colors = (
        (0.91, 0.77, 0.41, 1),
        (0.74, 0.83, 0.82, 1),
        (0.85, 0.54, 0.42, 1),
    )
    labels = ["CLUE 01", "SOURCE", "TIMELINE", "MOTIVE", "EVIDENCE", "OUTCOME"]
    for index, label in enumerate(labels):
        x = 0.55 + (index % 3) * 1.7
        z = 4.28 - (index // 3) * 1.22
        cube(f"Evidence_Note_{index}", (x, board_y - 0.27, z), (1.35, 0.06, 0.83), note_colors[index % 3])
        text(f"Evidence_Label_{index}", label, (x - 0.51, board_y - 0.32, z + 0.08), 0.14, (0.11, 0.14, 0.18, 1))
        flat_disc(f"Evidence_Pin_{index}", (x, board_y - 0.38, z + 0.27), 0.075, (0.72, 0.18, 0.12, 1), depth=0.018)
    line = bpy.data.curves.new("Evidence_Connections", type="CURVE")
    line.dimensions = "3D"
    line.bevel_depth = 0.018
    line.bevel_resolution = 0
    for start, end in (((1.2, 4.2), (2.25, 3.15)), ((3.0, 4.2), (4.0, 3.15)), ((2.5, 3.0), (4.0, 4.2))):
        spline = line.splines.new("POLY")
        spline.points.add(1)
        spline.points[0].co = (start[0], board_y - 0.4, start[1], 1)
        spline.points[1].co = (end[0], board_y - 0.4, end[1], 1)
    line.materials.append(material("Evidence_Thread", (0.67, 0.17, 0.14, 1)))
    line_obj = bpy.data.objects.new("Evidence_Thread_Lines", line)
    bpy.context.collection.objects.link(line_obj)
    title = topic.upper()[:22]
    cube("Evidence_Summary_Plate", (board_x, board_y - 0.29, 1.72), (5.5, 0.06, 0.48), (0.13, 0.2, 0.27, 1))
    text("Evidence_Summary", title, (0.0, board_y - 0.37, 1.62), 0.2, (0.96, 0.86, 0.63, 1))


def _cartoon_cutout(output: Path):
    root = bpy.data.objects.new("Talking_Cartoon_Cutout", None)
    bpy.context.collection.objects.link(root)
    image_path = cartoon_png(output.with_name("youtube-cartoon-cutout.png"))
    image = bpy.data.images.load(str(image_path), check_existing=True)

    # Coarse RGBA quads keep the cutout crisp at vertical 1080p while avoiding
    # tens of thousands of tiny Workbench mesh faces.
    step = 8
    image_pixels = image.pixels[:]
    palette: dict[tuple[int, int, int], int] = {}
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, int, int, int]] = []
    uv_faces: list[tuple[tuple[float, float], ...]] = []
    face_materials: list[int] = []
    for y in range(0, 256, step):
        for x in range(0, 128, step):
            pixel_offset = ((255 - y) * 128 + x) * 4
            rgba = tuple(round(float(value) * 255) for value in image_pixels[pixel_offset : pixel_offset + 4])
            if rgba[3] < 128:
                continue
            color = rgba[:3]
            if color not in palette:
                palette[color] = len(palette)
            left = -0.88 + 1.76 * x / 128
            right = -0.88 + 1.76 * (x + step) / 128
            top = 0.45 + 3.5 * (1 - y / 256)
            bottom = 0.45 + 3.5 * (1 - (y + step) / 256)
            start = len(vertices)
            vertices.extend(
                (
                    (left, -3.4, bottom),
                    (right, -3.4, bottom),
                    (right, -3.4, top),
                    (left, -3.4, top),
                )
            )
            faces.append((start, start + 1, start + 2, start + 3))
            uv_faces.append(
                (
                    (x / 128, 1 - (y + step) / 256),
                    ((x + step) / 128, 1 - (y + step) / 256),
                    ((x + step) / 128, 1 - y / 256),
                    (x / 128, 1 - y / 256),
                )
            )
            face_materials.append(palette[color])

    mesh = bpy.data.meshes.new("Cartoon_Image_Plane_Mesh")
    mesh.from_pydata(vertices, [], faces)
    uv_layer = mesh.uv_layers.new(name="Cartoon_UV")
    for polygon_index, face_uvs in zip(mesh.polygons, uv_faces):
        for loop_index, uv in zip(polygon_index.loop_indices, face_uvs):
            uv_layer.data[loop_index].uv = uv
    plane = bpy.data.objects.new("Cartoon_Textured_Image_Plane", mesh)
    bpy.context.collection.objects.link(plane)
    image.pack()
    for color, index in palette.items():
        image_material = bpy.data.materials.new(f"Cartoon_Texture_Color_{index}")
        image_material.diffuse_color = (*[channel / 255 for channel in color], 1)
        image_material.use_nodes = True
        texture = image_material.node_tree.nodes.new("ShaderNodeTexImage")
        texture.image = image
        principled = image_material.node_tree.nodes.get("Principled BSDF")
        image_material.node_tree.links.new(texture.outputs["Color"], principled.inputs["Base Color"])
        image_material.node_tree.links.new(texture.outputs["Alpha"], principled.inputs["Alpha"])
        plane.data.materials.append(image_material)
    for polygon_index, material_index in zip(mesh.polygons, face_materials):
        polygon_index.material_index = material_index
    plane.parent = root
    pointing_arm = cube("Cutout_Pointing_Arm", (0.68, -3.5, 1.9), (0.18, 0.08, 0.95), (0.95, 0.7, 0.49, 1))
    pointing_arm.parent = root
    pointing_arm.matrix_parent_inverse = root.matrix_world.inverted()
    return root, pointing_arm


def _animate_camera(camera, end_frame: int) -> None:
    keyframes = (
        (1, (0.5, -18.5, 8.1), 47),
        (max(2, end_frame // 2), (-0.4, -17.3, 7.2), 51),
        (end_frame, (0.6, -16.2, 6.7), 55),
    )
    for frame, location, lens in keyframes:
        camera.location = location
        camera.data.lens = lens
        aim_camera(camera, (0.4, 0.5, 2.7))
        camera.keyframe_insert(data_path="location", frame=frame)
        camera.keyframe_insert(data_path="rotation_euler", frame=frame)
        camera.data.keyframe_insert(data_path="lens", frame=frame)
    for animation in (camera.animation_data, camera.data.animation_data):
        if animation:
            for curve in animation.action.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = "LINEAR"


def build_scene(output: str, seconds: float, topic_text: str) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = configure_animation(output, seconds)
    kind = _environment(topic_text)
    _environment_scene(kind)
    _evidence_board(topic_text or "Historical case")
    character, pointing_arm = _cartoon_cutout(Path(output))
    for frame in range(1, scene.frame_end + 1, 12):
        character.location = (-1.8, 0, 0.04 if (frame // 12) % 2 else 0)
        character.keyframe_insert(data_path="location", frame=frame)
    pointing_arm.rotation_euler[1] = -0.35
    pointing_arm.keyframe_insert(data_path="rotation_euler", frame=1)
    pointing_arm.rotation_euler[1] = 0.15
    pointing_arm.keyframe_insert(data_path="rotation_euler", frame=max(2, scene.frame_end // 2))
    pointing_arm.rotation_euler[1] = -0.35
    pointing_arm.keyframe_insert(data_path="rotation_euler", frame=scene.frame_end)

    bpy.ops.object.camera_add(location=(0.5, -18.5, 8.1))
    camera = bpy.context.object
    camera.name = "Narrative_Camera"
    _animate_camera(camera, scene.frame_end)
    scene.camera = camera
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    render_args = arguments()
    build_scene(render_args.output, render_args.seconds, render_args.topic)
