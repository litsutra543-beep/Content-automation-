"""Create a simple 9:16 caption-card video from a topic and short script."""

from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.llm_router import generate_image
from src.seo_planner import plan

WIDTH, HEIGHT = 1080, 1920
LOGGER = logging.getLogger(__name__)


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if bold
        else ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for candidate in candidates:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def create_video(topic: str | None = None, output_dir: str = "output") -> Path:
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    metadata = plan(topic)
    (directory / "plan.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    image = Image.new("RGB", (WIDTH, HEIGHT), "#101827")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((76, 220, WIDTH - 76, HEIGHT - 220), 46, fill="#192b42")
    draw.text((120, 330), "A PRACTICAL EXPLAINER", fill="#68d5c4", font=_font(42, True))
    title_lines = textwrap.wrap(metadata["title"], width=18)
    y = 520
    for line in title_lines[:5]:
        draw.text((120, y), line, fill="#ffffff", font=_font(76, True))
        y += 102
    draw.line((120, y + 30, WIDTH - 120, y + 30), fill="#68d5c4", width=5)
    body = textwrap.wrap(metadata["script"], width=37)
    y += 100
    for line in body[:9]:
        draw.text((120, y), line, fill="#dbe5f0", font=_font(40))
        y += 66
    draw.text((120, HEIGHT - 340), "INDUS AUTOPILOT  •  FOLLOW FOR MORE", fill="#68d5c4", font=_font(30, True))

    still_path = directory / "cover.png"
    video_path = directory / "content.mp4"
    if os.getenv("HF_TOKEN_1") or os.getenv("HF_TOKEN_2"):
        try:
            generated_path = generate_image(
                f"Vertical 9:16 clean editorial illustration for an educational video about "
                f"{metadata['topic']}. No text, logos, or brands.",
                str(directory / "background.png"),
            )
            with Image.open(generated_path) as background:
                background = background.convert("RGB").resize((WIDTH, HEIGHT))
                base = Image.blend(background, Image.new("RGB", (WIDTH, HEIGHT), "#101827"), 0.48)
                panel = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
                panel_draw = ImageDraw.Draw(panel)
                panel_draw.rounded_rectangle(
                    (76, 220, WIDTH - 76, HEIGHT - 220), 46, fill=(16, 24, 39, 205)
                )
                image = Image.alpha_composite(base.convert("RGBA"), panel).convert("RGB")
                draw = ImageDraw.Draw(image)
                draw.text((120, 330), "A PRACTICAL EXPLAINER", fill="#68d5c4", font=_font(42, True))
                y = 520
                for line in title_lines[:5]:
                    draw.text((120, y), line, fill="#ffffff", font=_font(76, True))
                    y += 102
                draw.line((120, y + 30, WIDTH - 120, y + 30), fill="#68d5c4", width=5)
                y += 100
                for line in body[:9]:
                    draw.text((120, y), line, fill="#dbe5f0", font=_font(40))
                    y += 66
                draw.text((120, HEIGHT - 340), "INDUS AUTOPILOT  •  FOLLOW FOR MORE", fill="#68d5c4", font=_font(30, True))
        except (RuntimeError, OSError, ValueError) as exc:
            LOGGER.warning("Image generation unavailable; using the designed card (%s).", type(exc).__name__)
    image.save(still_path)
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-loop", "1", "-i", str(still_path), "-t", "18",
            "-vf", "scale=1080:1920,fps=30,format=yuv420p",
            "-an", "-c:v", "libx264", "-preset", "veryfast", "-movflags", "+faststart",
            str(video_path),
        ],
        check=True,
    )
    print(f"Generated {video_path}")
    return video_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic")
    parser.add_argument("--output-dir", default="output")
    args = parser.parse_args()
    create_video(args.topic, args.output_dir)


if __name__ == "__main__":
    main()
