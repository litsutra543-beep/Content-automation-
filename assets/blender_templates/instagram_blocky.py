from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import aim_camera, arguments, configure_animation, cube, text


SKIN = (0.91, 0.68, 0.49, 1)


def _parent_keep_world(obj, parent) -> None:
    obj.parent = parent
    obj.matrix_parent_inverse = parent.matrix_world.inverted()


def _block_character() -> tuple[object, object, object, object, object]:
    root = bpy.data.objects.new("Roblox_Character_Root", None)
    bpy.context.collection.objects.link(root)
    torso = cube("Blocky_Torso", (0, 0, 1.62), (1.05, 0.58, 1.18), (0.1, 0.52, 0.83, 1))
    _parent_keep_world(torso, root)
    head = cube("Blocky_Head", (0, -0.02, 2.67), (0.84, 0.78, 0.82), SKIN, 0.035)
    _parent_keep_world(head, root)
    hair = cube("Blocky_Hair", (0, -0.02, 3.08), (0.9, 0.82, 0.24), (0.17, 0.1, 0.08, 1))
    _parent_keep_world(hair, root)
    for side in (-1, 1):
        eye = cube(
            "Blocky_Eye",
            (side * 0.19, -0.42, 2.74),
            (0.09, 0.035, 0.12),
            (0.045, 0.055, 0.07, 1),
        )
        _parent_keep_world(eye, root)
    mouth = cube("Blocky_Smile", (0, -0.43, 2.48), (0.2, 0.035, 0.055), (0.43, 0.12, 0.1, 1))
    _parent_keep_world(mouth, root)

    arm_pivots = []
    for side, label in ((-1, "Left"), (1, "Right")):
        pivot = bpy.data.objects.new(f"{label}_Arm_Pivot", None)
        bpy.context.collection.objects.link(pivot)
        pivot.location = (side * 0.62, 0, 2.1)
        _parent_keep_world(pivot, root)
        arm = cube(f"Blocky_{label}_Arm", (side * 0.72, 0, 1.61), (0.38, 0.48, 1.05), SKIN)
        _parent_keep_world(arm, pivot)
        arm_pivots.append(pivot)

    leg_pivots = []
    for side, label in ((-1, "Left"), (1, "Right")):
        pivot = bpy.data.objects.new(f"{label}_Leg_Pivot", None)
        bpy.context.collection.objects.link(pivot)
        pivot.location = (side * 0.28, 0, 1.08)
        _parent_keep_world(pivot, root)
        leg = cube(
            f"Blocky_{label}_Leg",
            (side * 0.28, 0, 0.57),
            (0.43, 0.5, 1.04),
            (0.19, 0.25, 0.54, 1),
        )
        _parent_keep_world(leg, pivot)
        leg_pivots.append(pivot)
    return root, arm_pivots[0], arm_pivots[1], leg_pivots[0], leg_pivots[1]


def _environment(topic: str) -> None:
    cube("Roblox_Story_Floor", (0, 1, -0.28), (18, 18, 0.55), (0.15, 0.19, 0.3, 1))
    cube("Neon_Backdrop", (0, 5.2, 4), (18, 0.25, 8), (0.12, 0.18, 0.31, 1))
    cube("Story_Platform", (0, 0.25, 0.1), (6.8, 3.6, 0.35), (0.3, 0.4, 0.59, 1))
    colors = (
        (0.18, 0.74, 0.62, 1),
        (0.95, 0.48, 0.24, 1),
        (0.78, 0.32, 0.58, 1),
        (0.94, 0.76, 0.3, 1),
    )
    for index, x in enumerate((-5.2, -3.4, 3.4, 5.2)):
        cube(
            f"Story_Prop_Block_{index}",
            (x, 0.6, 0.65 + (index % 2) * 0.32),
            (1.2, 1.1, 1.2 + (index % 2) * 0.65),
            colors[index],
            0.045,
        )
    for index in range(5):
        cube(
            f"Background_Building_{index}",
            (-7.3 + index * 3.65, 4.35, 3.0 + (index % 2) * 0.8),
            (2.9, 0.8, 5.8 + (index % 2) * 1.6),
            (0.19 + index * 0.025, 0.27, 0.4 + index * 0.02, 1),
        )
    sign = cube("Story_Sign", (0, 4.05, 5.95), (6.5, 0.18, 0.9), (0.08, 0.13, 0.24, 1))
    headline = "FRIENDSHIP QUEST" if "friend" in topic.lower() else "THE BIG DECISION"
    title = text("Story_Sign_Text", headline, (-2.4, 3.93, 5.82), 0.42, (0.98, 0.8, 0.33, 1))
    title.rotation_euler[0] = math.pi / 2
    for x in (-7.5, 7.5):
        cube("Colorful_Light_Pillar", (x, 1.7, 3.1), (0.3, 0.35, 6.2), (0.36, 0.8, 0.95, 1))


def _key_camera(camera, frame: int, location: tuple[float, float, float], lens: float, target):
    camera.location = location
    camera.data.lens = lens
    aim_camera(camera, target)
    camera.keyframe_insert(data_path="location", frame=frame)
    camera.keyframe_insert(data_path="rotation_euler", frame=frame)
    camera.data.keyframe_insert(data_path="lens", frame=frame)


def build_scene(output: str, seconds: float, topic: str) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = configure_animation(output, seconds)
    _environment(topic)
    root, left_arm, right_arm, left_leg, right_leg = _block_character()
    final_frame = scene.frame_end

    walk_stop = max(2, int(final_frame * 0.48))
    wave_start = max(walk_stop + 1, int(final_frame * 0.57))
    shocked_start = max(wave_start + 1, int(final_frame * 0.82))
    for frame in range(1, walk_stop + 1, 12):
        phase = (frame // 12) % 2
        left_leg.rotation_euler[1] = 0.38 if phase else -0.38
        right_leg.rotation_euler[1] = -left_leg.rotation_euler[1]
        left_arm.rotation_euler[1] = -left_leg.rotation_euler[1] * 0.7
        right_arm.rotation_euler[1] = -right_leg.rotation_euler[1] * 0.7
        root.location.z = 0.07 if phase else 0
        for obj in (left_leg, right_leg, left_arm, right_arm):
            obj.keyframe_insert(data_path="rotation_euler", frame=frame)
        root.keyframe_insert(data_path="location", frame=frame)

    right_arm.rotation_euler[1] = 2.35
    right_arm.keyframe_insert(data_path="rotation_euler", frame=wave_start)
    right_arm.rotation_euler[1] = 1.9
    right_arm.keyframe_insert(data_path="rotation_euler", frame=min(final_frame, wave_start + 9))
    left_arm.rotation_euler[1] = -0.25
    left_arm.keyframe_insert(data_path="rotation_euler", frame=wave_start)
    left_arm.rotation_euler[1] = 0.28
    left_arm.keyframe_insert(data_path="rotation_euler", frame=min(final_frame, wave_start + 9))

    for frame in (shocked_start, final_frame):
        left_arm.rotation_euler[1] = -1.65
        right_arm.rotation_euler[1] = 1.65
        root.location.z = 0.17
        for obj in (left_arm, right_arm):
            obj.keyframe_insert(data_path="rotation_euler", frame=frame)
        root.keyframe_insert(data_path="location", frame=frame)

    bpy.ops.object.camera_add(location=(5.4, -12.8, 6.5))
    camera = bpy.context.object
    camera.name = "Roblox_Dynamic_Camera"
    cut_two = max(2, final_frame // 2)
    cut_three = max(cut_two + 1, int(final_frame * 0.78))
    _key_camera(camera, 1, (5.4, -12.8, 6.5), 46, (0, 0.5, 2.0))
    _key_camera(camera, cut_two, (-4.2, -10.8, 5.0), 55, (0, 0.8, 2.2))
    _key_camera(camera, cut_three, (0.8, -9.5, 4.0), 62, (0, 0.3, 2.0))
    _key_camera(camera, final_frame, (0.8, -9.5, 4.0), 62, (0, 0.3, 2.0))
    scene.camera = camera
    for animation in (camera.animation_data, camera.data.animation_data):
        if animation:
            for curve in animation.action.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = "CONSTANT"
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    render_args = arguments()
    build_scene(render_args.output, render_args.seconds, render_args.topic)
