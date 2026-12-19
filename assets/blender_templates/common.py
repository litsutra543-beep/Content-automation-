"""Shared, CPU-only Blender Workbench animation setup."""

from __future__ import annotations

import argparse
import math
import struct
import sys
import zlib
from pathlib import Path

import bpy

WIDTH, HEIGHT, FPS = 1080, 1920, 24


def arguments() -> argparse.Namespace:
    blender_args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--topic", default="")
    return parser.parse_args(blender_args)


def material(name: str, color: tuple[float, float, float, float]):
    result = bpy.data.materials.new(name=name)
    result.diffuse_color = color
    return result


def cube(
    name: str,
    location: tuple[float, float, float],
    dimensions: tuple[float, float, float],
    color: tuple[float, float, float, float],
    bevel: float = 0.0,
):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material(f"{name}_Material", color))
    if bevel:
        modifier = obj.modifiers.new(name="Low_Poly_Edges", type="BEVEL")
        modifier.width = bevel
        modifier.segments = 1
        obj.modifiers.new(name="Weighted_Corner_Normals", type="WEIGHTED_NORMAL")
    return obj


def polygon(
    name: str,
    points: list[tuple[float, float, float]],
    color: tuple[float, float, float, float],
):
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(points, [], [list(range(len(points)))])
    mesh.materials.append(material(f"{name}_Material", color))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def flat_disc(
    name: str,
    center: tuple[float, float, float],
    radius: float,
    color: tuple[float, float, float, float],
    depth: float = 0.035,
):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=16,
        ring_count=8,
        radius=radius,
        location=center,
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = (1.0, depth, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material(f"{name}_Material", color))
    return obj


def text(
    name: str,
    body: str,
    location: tuple[float, float, float],
    size: float,
    color: tuple[float, float, float, float],
):
    curve = bpy.data.curves.new(f"{name}_Font", type="FONT")
    curve.body = body
    curve.size = size
    curve.extrude = 0.002
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler[0] = math.pi / 2
    curve.materials.append(material(f"{name}_Material", color))
    return obj


def cartoon_png(path: Path) -> Path:
    """Create a small RGBA cartoon cutout without relying on Blender's Python packages."""
    width, height = 128, 256
    pixels = bytearray(width * height * 4)

    def dot(x: int, y: int, color: tuple[int, int, int, int]) -> None:
        if 0 <= x < width and 0 <= y < height:
            offset = (y * width + x) * 4
            pixels[offset : offset + 4] = bytes(color)

    def line(
        start: tuple[int, int],
        end: tuple[int, int],
        color: tuple[int, int, int, int],
        radius: int = 3,
    ) -> None:
        x0, y0 = start
        x1, y1 = end
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        error = dx - dy
        while True:
            for oy in range(-radius, radius + 1):
                for ox in range(-radius, radius + 1):
                    if ox * ox + oy * oy <= radius * radius:
                        dot(x0 + ox, y0 + oy, color)
            if (x0, y0) == (x1, y1):
                break
            twice = 2 * error
            if twice > -dy:
                error -= dy
                x0 += sx
            if twice < dx:
                error += dx
                y0 += sy

    def ellipse(
        bounds: tuple[int, int, int, int],
        color: tuple[int, int, int, int],
    ) -> None:
        left, top, right, bottom = bounds
        cx, cy = (left + right) / 2, (top + bottom) / 2
        rx, ry = max(1, (right - left) / 2), max(1, (bottom - top) / 2)
        for y in range(top, bottom + 1):
            for x in range(left, right + 1):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1:
                    dot(x, y, color)

    outline = (44, 44, 56, 255)
    skin = (246, 190, 145, 255)
    shirt = (54, 133, 198, 255)
    trousers = (46, 61, 93, 255)
    ellipse((35, 18, 93, 77), skin)
    ellipse((33, 12, 95, 48), (53, 40, 35, 255))
    line((49, 50), (50, 52), outline, 2)
    line((78, 50), (79, 52), outline, 2)
    line((54, 65), (74, 65), outline, 2)
    line((43, 82), (85, 82), skin, 7)
    line((42, 91), (86, 91), shirt, 17)
    line((43, 96), (19, 132), shirt, 7)
    line((85, 96), (112, 74), skin, 6)
    ellipse((107, 67, 117, 78), skin)
    line((47, 106), (43, 149), trousers, 8)
    line((81, 106), (88, 149), trousers, 8)
    line((43, 149), (29, 198), trousers, 7)
    line((88, 149), (104, 198), trousers, 7)
    line((29, 198), (18, 201), outline, 5)
    line((104, 198), (116, 201), outline, 5)
    path.parent.mkdir(parents=True, exist_ok=True)

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + tag
            + payload
            + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
        )

    scanlines = b"".join(
        b"\0" + pixels[y * width * 4 : (y + 1) * width * 4]
        for y in range(height)
    )
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">2I5B", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(scanlines))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(png)
    return path


def aim_camera(camera, target: tuple[float, float, float]) -> None:
    from mathutils import Vector

    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()


def configure_animation(output: str, seconds: float):
    if seconds <= 0:
        raise ValueError("Animation duration must be greater than zero.")
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.background_type = "WORLD"
    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.render.fps_base = 1.0
    scene.frame_start = 1
    scene.frame_end = max(1, round(seconds * FPS))
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.filepath = str(Path(output).resolve())
    scene.render.use_file_extension = True
    scene.view_settings.view_transform = "Standard"
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Workbench_World")
    scene.world.use_nodes = False
    scene.world.color = (0.035, 0.055, 0.09)
    return scene
