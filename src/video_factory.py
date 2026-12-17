"""Generate narrated 9:16 videos with per-scene timing and centered captions."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from src.seo_planner import plan

WIDTH, HEIGHT = 1080, 1920
LOGGER = logging.getLogger(__name__)
VOICE_BY_CHANNEL = {
    "youtube": "en-US-GuyNeural",
    "instagram": "en-US-AriaNeural",
    "facebook": "en-GB-RyanNeural",
}


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    font_path = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    if Path(font_path).is_file():
        return ImageFont.truetype(font_path, size=size)
    return ImageFont.load_default()


def _scenes(script: str) -> list[str]:
    sentences = [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", script) if sentence.strip()]
    if not sentences:
        raise ValueError("The narration script contains no scenes.")
    return sentences[:5]


def _render_facebook_scene(path: Path, topic: str, scene_number: int) -> None:
    image = Image.new("RGB", (WIDTH, HEIGHT), "#101827")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, WIDTH, HEIGHT), fill="#171c2b")
    draw.ellipse((140, 180, 940, 980), fill="#252e42")
    draw.line((540, 820, 540, 1190), fill="#f3f5f7", width=28)
    draw.ellipse((455, 590, 625, 760), outline="#f3f5f7", width=24)
    draw.line((540, 900, 360, 1070), fill="#f3f5f7", width=24)
    draw.line((540, 900, 720, 1070), fill="#f3f5f7", width=24)
    draw.line((540, 1190, 380, 1480), fill="#f3f5f7", width=24)
    draw.line((540, 1190, 700, 1480), fill="#f3f5f7", width=24)
    draw.rounded_rectangle((90, 1560, 990, 1800), 35, fill="#293d5c")
    draw.text((130, 1620), f"LESSON {scene_number}", fill="#f3c969", font=_font(42, True))
    for index, line in enumerate(re.findall(r".{1,35}(?:\s|$)", topic)[:2]):
        draw.text((130, 1680 + index * 48), line.strip(), fill="white", font=_font(34, True))
    image.save(path)


def _render_scene(
    channel: str,
    path: Path,
    directory: Path,
    scene_number: int,
    topic: str,
) -> None:
    if channel == "facebook":
        _render_facebook_scene(path, topic, scene_number)
        return
    template = (
        "youtube_25d.py" if channel == "youtube" else "instagram_blocky.py"
    )
    template_path = Path(__file__).parents[1] / "assets" / "blender_templates" / template
    subprocess.run(
        [
            "blender",
            "--background",
            "--factory-startup",
            "--python",
            str(template_path),
            "--",
            str(path),
        ],
        cwd=directory,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    if not path.is_file():
        raise RuntimeError(f"Blender completed without writing its scene image: {path}")


def _ass_time(seconds: float) -> str:
    centiseconds = max(0, round(seconds * 100))
    hours, remainder = divmod(centiseconds, 360000)
    minutes, remainder = divmod(remainder, 6000)
    whole_seconds, fraction = divmod(remainder, 100)
    return f"{hours}:{minutes:02}:{whole_seconds:02}.{fraction:02}"


def _write_captions(path: Path, scenes: list[str], durations: list[float]) -> None:
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n"
        "WrapStyle: 2\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: Center,DejaVu Sans,92,&H00FFFFFF,&H000000FF,&H00000000,"
        "&H64000000,1,0,0,0,100,100,0,0,1,5,1,5,40,40,0,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, "
        "MarginV, Effect, Text\n"
    )
    events: list[str] = []
    elapsed = 0.0
    for scene, duration in zip(scenes, durations):
        words = re.findall(r"[A-Za-z0-9'-]+", scene)
        phrases = [" ".join(words[index : index + 2]) for index in range(0, len(words), 2)]
        phrase_duration = duration / max(1, len(phrases))
        for index, phrase in enumerate(phrases):
            start = elapsed + phrase_duration * index
            end = min(elapsed + duration, start + phrase_duration)
            events.append(
                f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},Center,,0,0,0,,{phrase}"
            )
        elapsed += duration
    path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")


async def _write_audio(text: str, path: Path, voice: str) -> None:
    import edge_tts

    try:
        await edge_tts.Communicate(text, voice).save(str(path))
        return
    except Exception as edge_error:
        LOGGER.warning(
            "Edge TTS failed for a scene (%s); trying configured fallbacks.",
            type(edge_error).__name__,
        )

    hf_token = os.getenv("HF_TOKEN_1", "").strip()
    if hf_token:
        try:
            from huggingface_hub import InferenceClient

            audio = InferenceClient(
                model=os.getenv("HF_TTS_MODEL", "facebook/mms-tts-eng"),
                token=hf_token,
            ).text_to_speech(text)
            if not audio:
                raise ValueError("Hugging Face TTS returned empty audio.")
            path.write_bytes(audio)
            return
        except Exception as hf_error:
            LOGGER.warning("Hugging Face TTS failed (%s); trying Kokoro.", type(hf_error).__name__)

    try:
        import requests
        import soundfile
        from kokoro_onnx import Kokoro

        model_dir = Path("tools/models")
        model_path = model_dir / "kokoro-v1.0.onnx"
        voices_path = model_dir / "voices-v1.0.bin"
        release = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1"
        for asset_path in (model_path, voices_path):
            if not asset_path.is_file():
                response = requests.get(f"{release}/{asset_path.name}", timeout=(15, 180))
                response.raise_for_status()
                asset_path.parent.mkdir(parents=True, exist_ok=True)
                asset_path.write_bytes(response.content)
        engine = Kokoro(str(model_path), str(voices_path))
        samples, sample_rate = engine.create(text, voice="af_heart", speed=1.0, lang="en-us")
        soundfile.write(str(path), samples, sample_rate)
    except Exception as kokoro_error:
        raise RuntimeError(
            "Edge TTS, Hugging Face TTS, and Kokoro TTS all failed "
            f"(Kokoro: {type(kokoro_error).__name__})."
        ) from kokoro_error


def _duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    duration = float(result.stdout.strip())
    if duration <= 0:
        raise ValueError(f"Audio duration was invalid for {path.name}.")
    return duration


def _compose(
    directory: Path,
    stills: list[Path],
    audio_paths: list[Path],
    durations: list[float],
    caption_path: Path,
    output_path: Path,
) -> None:
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    for still, duration, audio in zip(stills, durations, audio_paths):
        command.extend(["-loop", "1", "-framerate", "30", "-t", f"{duration:.3f}", "-i", str(still)])
        command.extend(["-i", str(audio)])

    filters: list[str] = []
    concat_inputs: list[str] = []
    for index in range(len(stills)):
        video_input, audio_input = index * 2, index * 2 + 1
        filters.append(
            f"[{video_input}:v]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},setsar=1,zoompan=z='min(zoom+0.00025,1.06)':"
            f"d=1:s={WIDTH}x{HEIGHT}:fps=30,format=yuv420p[v{index}]"
        )
        filters.append(f"[{audio_input}:a]aresample=48000,asetpts=PTS-STARTPTS[a{index}]")
        concat_inputs.extend([f"[v{index}]", f"[a{index}]"])
    filters.append(
        "".join(concat_inputs)
        + f"concat=n={len(stills)}:v=1:a=1[basev][outa]"
    )
    escaped_caption_path = str(caption_path.resolve()).replace("\\", "\\\\").replace(":", "\\:")
    filters.append(f"[basev]subtitles='{escaped_caption_path}'[outv]")
    command.extend(
        [
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[outv]",
            "-map",
            "[outa]",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    )
    subprocess.run(command, cwd=directory, check=True)


def create_video(
    topic: str | None = None,
    output_dir: str = "output",
    channel: str = "youtube",
) -> Path:
    if channel not in VOICE_BY_CHANNEL:
        raise ValueError(f"Unsupported channel: {channel}")
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    metadata = plan(topic, channel=channel)
    (directory / "plan.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    scenes = _scenes(metadata["script"])
    stills: list[Path] = []
    audio_paths: list[Path] = []
    for index, scene_text in enumerate(scenes, start=1):
        still_path = directory / f"scene-{index:02}.png"
        audio_path = directory / f"scene-{index:02}.mp3"
        _render_scene(channel, still_path, directory, index, topic or metadata["topic"])
        asyncio.run(_write_audio(scene_text, audio_path, VOICE_BY_CHANNEL[channel]))
        stills.append(still_path)
        audio_paths.append(audio_path)
    durations = [_duration(path) for path in audio_paths]
    captions_path = directory / "captions.ass"
    _write_captions(captions_path, scenes, durations)
    video_path = directory / "content.mp4"
    _compose(directory, stills, audio_paths, durations, captions_path, video_path)
    print(f"Generated {channel} video: {video_path}")
    return video_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--channel", choices=tuple(VOICE_BY_CHANNEL), default="youtube")
    args = parser.parse_args()
    create_video(args.topic, args.output_dir, args.channel)


if __name__ == "__main__":
    main()
