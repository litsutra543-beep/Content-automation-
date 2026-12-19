"""Generate narrated 9:16 videos with per-scene timing and centered captions."""

from __future__ import annotations

import argparse
import asyncio
import html
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import wave
from fractions import Fraction
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from src.seo_planner import plan

WIDTH, HEIGHT = 1080, 1920
LOGGER = logging.getLogger(__name__)
VOICE_BY_CHANNEL = {
    "youtube": "en-US-GuyNeural",
    "instagram": "en-US-AriaNeural",
    "facebook": "en-GB-RyanNeural",
}


def _scenes(script: str) -> list[str]:
    sentences = [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", script) if sentence.strip()]
    if not sentences:
        raise ValueError("The narration script contains no scenes.")
    return sentences[:5]


def _render_facebook_scene(path: Path, topic: str, scene_number: int, duration: float) -> None:
    directory = path.parent
    tool_root = Path(__file__).parents[1] / "tools" / "stickman-studio"
    if not (tool_root / "src" / "engine" / "cis_manifest_builder.py").is_file():
        raise RuntimeError(
            "Facebook rendering requires tools/stickman-studio; run scripts/setup_tools.sh first."
        )

    sys.path.insert(0, str(tool_root))
    sys.path.insert(0, str(tool_root / "src"))
    try:
        from engine.cis_manifest_builder import build_manifest
        from engine.cis_manifest_renderer import CISManifestRenderer
    except ImportError as exc:
        raise RuntimeError(
            "Stickman-Studio's manifest renderer dependencies are unavailable; "
            "run scripts/setup_tools.sh and verify its Python environment."
        ) from exc

    project_dir = directory / f"stickman-scene-{scene_number:02d}"
    actor_dir = project_dir / "assets"
    audio_path = project_dir / "assets" / "silent-reference.wav"
    stickman_video = project_dir / "stickman-render.mp4"
    project_dir.mkdir(parents=True, exist_ok=True)

    actor_paths: list[Path] = []
    for pose in range(3):
        actor_path = actor_dir / f"stickman-actor-{pose + 1}.png"
        actor = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        draw = ImageDraw.Draw(actor)
        ink = "#202632"
        center_x, head_y = 350, 560
        draw.ellipse((center_x - 82, head_y - 82, center_x + 82, head_y + 82), fill="#f0c49c", outline=ink, width=14)
        draw.arc((center_x - 63, head_y - 24, center_x + 63, head_y + 67), 10, 170, fill=ink, width=11)
        draw.rounded_rectangle(
            (center_x - 100, head_y + 100, center_x + 100, head_y + 445),
            42,
            fill="#c46b3c",
            outline=ink,
            width=14,
        )
        shoulder = head_y + 155
        arm_ends = (
            ((center_x - 82, shoulder + 40), (center_x + 260, shoulder - 120)),
            ((center_x - 215, shoulder - 75), (center_x + 215, shoulder - 75)),
            ((center_x - 240, shoulder - 190), (center_x + 240, shoulder - 190)),
        )
        left_hand, right_hand = arm_ends[pose]
        draw.line((center_x - 70, shoulder, *left_hand), fill=ink, width=35)
        draw.line((center_x + 70, shoulder, *right_hand), fill=ink, width=35)
        for hand_x, hand_y in (left_hand, right_hand):
            draw.ellipse((hand_x - 25, hand_y - 25, hand_x + 25, hand_y + 25), fill="#f0c49c", outline=ink, width=8)
        hip_y = head_y + 420
        stride = 110 if pose == 2 else 0
        draw.line((center_x - 48, hip_y, center_x - 145 - stride, hip_y + 320), fill=ink, width=42)
        draw.line((center_x + 48, hip_y, center_x + 165 + stride, hip_y + 320), fill=ink, width=42)
        draw.line((center_x - 145 - stride, hip_y + 320, center_x - 235 - stride, hip_y + 330), fill=ink, width=38)
        draw.line((center_x + 165 + stride, hip_y + 320, center_x + 260 + stride, hip_y + 330), fill=ink, width=38)
        actor_path.parent.mkdir(parents=True, exist_ok=True)
        actor.save(actor_path)
        actor_paths.append(actor_path)

    with wave.open(str(audio_path), "wb") as silent:
        silent.setnchannels(1)
        silent.setsampwidth(2)
        silent.setframerate(48000)
        silent.writeframes(b"\0\0" * round(48000 * duration))

    story_scenes = []
    beats = (topic, "Examine the evidence", "Choose an honest response")
    for index, beat in enumerate(beats):
        story_scenes.append(
            {
                "topic": topic,
                "narration": beat,
                "scene_title": beat[:56],
                "visual_style": "B2",
                "layout_mode": "editorial_spread",
                "accent_color": "#c46b3c",
                "bg_wash_tint": "#F4EFE5",
                "theme": {
                    "is_dark": False,
                    "paper_bg": "#F4EFE5",
                    "bg_mode": "executive office with a strategy board and warm window light",
                },
                "_vector_plan": [
                    {
                        "kind": "arrow",
                        "x": 590 + index * 36,
                        "y": 770,
                        "w": 360,
                        "from_f": 0.12,
                        "to_f": 0.88,
                        "color": "#c46b3c",
                        "lw": 8,
                    }
                ],
            }
        )
    manifest_path = build_manifest(
        scenes=story_scenes,
        scene_png_paths=[str(actor_path) for actor_path in actor_paths],
        narration_wav_path=str(audio_path),
        narration_duration=duration,
        music_path=None,
        output_project_dir=str(project_dir),
        aspect_ratio="9:16",
        contains_sfx=True,
        resolution="1080p",
    )
    rendered = CISManifestRenderer.render_from_manifest(
        manifest_path=manifest_path,
        audio_path=str(audio_path),
        output_mp4=str(stickman_video),
        ffmpeg_bin="ffmpeg",
        caption_style="none",
    )
    if not rendered or not stickman_video.is_file():
        raise RuntimeError("Stickman-Studio completed without producing its animated MP4.")

    openmotion_root = Path(__file__).parents[1] / "tools" / "openmotion"
    if not (openmotion_root / "package.json").is_file():
        raise RuntimeError(
            "Facebook rendering requires tools/openmotion; run scripts/setup_tools.sh first."
        )
    motion_dir = openmotion_root / "autopilot-projects" / f"{directory.name}-{scene_number:02d}"
    motion_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(stickman_video, motion_dir / "stickman-base.mp4")
    gsap_bundle = (
        Path(__file__).parents[1]
        / "tools"
        / "openmotion-runtime"
        / "node_modules"
        / "gsap"
        / "dist"
        / "gsap.min.js"
    )
    if not gsap_bundle.is_file():
        raise RuntimeError("The pinned GSAP browser bundle is missing; rerun scripts/setup_tools.sh.")
    shutil.copy2(gsap_bundle, motion_dir / "gsap.min.js")
    escaped_topic = html.escape(topic[:90], quote=True)
    duration_text = f"{duration:.3f}"
    title_at = duration * 0.36
    rule_at = duration * 0.5
    takeaway_at = duration * 0.68
    composition = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <style>
    * {{ box-sizing: border-box; }}
    html, body {{ margin: 0; width: 100%; height: 100%; overflow: hidden; background: #101725; }}
    #main {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; background: #101725; }}
    #base {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
    .shade {{ position: absolute; inset: 0; background: linear-gradient(180deg, rgba(10,18,30,.12) 20%, rgba(10,18,30,.88) 100%); }}
    .headline {{ position: absolute; left: 80px; right: 80px; bottom: 300px; color: white; font: 900 78px/1.05 sans-serif; text-shadow: 0 5px 24px #000; }}
    .rule {{ position: absolute; left: 80px; bottom: 255px; height: 9px; width: 0; background: #e8b765; border-radius: 9px; }}
    .takeaway {{ position: absolute; left: 80px; right: 80px; bottom: 150px; color: #e5eaf2; font: 600 32px/1.3 sans-serif; }}
  </style>
</head>
<body>
  <script src="./gsap.min.js"></script>
  <div id="main" data-composition-id="main" data-start="0" data-duration="{duration_text}" data-width="1080" data-height="1920">
    <video id="base" class="clip" src="./stickman-base.mp4" data-start="0" data-duration="{duration_text}" muted playsinline></video>
    <div class="shade"></div>
    <div id="headline" class="headline">{escaped_topic}</div>
    <div id="rule" class="rule"></div>
    <div id="takeaway" class="takeaway">Use influence with honesty. Respect the other person's choice.</div>
  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    window.__timelines["main"] = gsap.timeline({{paused: true}})
      .fromTo("#headline", {{y: 90, opacity: 0}}, {{y: 0, opacity: 1, duration: {duration * 0.13:.3f}}}, {title_at:.3f})
      .fromTo("#rule", {{width: 0}}, {{width: 920, duration: {duration * 0.14:.3f}}}, {rule_at:.3f})
      .fromTo("#takeaway", {{y: 35, opacity: 0}}, {{y: 0, opacity: 1, duration: {duration * 0.1:.3f}}}, {takeaway_at:.3f});
  </script>
</body>
</html>
"""
    (motion_dir / "index.html").write_text(composition, encoding="utf-8")
    output_path = path.resolve()
    installed_cli = Path(__file__).parents[1] / "tools" / "openmotion-runtime" / "node_modules" / ".bin" / "hyperframes"
    if not installed_cli.is_file():
        raise RuntimeError("The pinned OpenMotion HyperFrames renderer is missing; rerun scripts/setup_tools.sh.")
    command = [
        str(installed_cli),
        "render",
        "--fps",
        "24",
        "--no-browser-gpu",
        "--output",
        str(output_path),
    ]
    subprocess.run(command, cwd=motion_dir, check=True)
    if not output_path.is_file():
        raise RuntimeError("OpenMotion's HyperFrames renderer completed without producing an MP4.")


def _render_scene(
    channel: str,
    path: Path,
    directory: Path,
    scene_number: int,
    topic: str,
    duration: float,
) -> None:
    if channel == "facebook":
        _render_facebook_scene(path, topic, scene_number, duration)
        return
    template = (
        "youtube_25d.py" if channel == "youtube" else "instagram_blocky.py"
    )
    template_path = Path(__file__).parents[1] / "assets" / "blender_templates" / template
    result = subprocess.run(
        [
            "blender",
            "--background",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python",
            str(template_path),
            "--",
            "--output",
            str(path.resolve()),
            "--seconds",
            f"{duration:.3f}",
            "--topic",
            topic,
        ],
        cwd=directory,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(
            f"Blender {channel} scene {scene_number} failed (exit {result.returncode}): "
            f"{result.stderr[-4000:].strip()}"
        )
    if not path.is_file():
        raise RuntimeError(f"Blender completed without writing its animated scene clip: {path}")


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
    clips: list[Path],
    audio_paths: list[Path],
    durations: list[float],
    caption_path: Path,
    output_path: Path,
) -> None:
    if not clips or len(clips) != len(audio_paths) or len(clips) != len(durations):
        raise ValueError("Video clips, audio tracks, and scene durations must have matching nonzero lengths.")
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    for clip, audio in zip(clips, audio_paths):
        command.extend(["-i", str(clip.resolve())])
        command.extend(["-i", str(audio.resolve())])

    filters: list[str] = []
    concat_inputs: list[str] = []
    for index, duration in enumerate(durations):
        video_input, audio_input = index * 2, index * 2 + 1
        filters.append(
            f"[{video_input}:v]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},fps=24,tpad=stop_mode=clone:stop_duration={duration:.3f},"
            f"trim=duration={duration:.3f},setpts=PTS-STARTPTS,setsar=1,"
            f"format=yuv420p[v{index}]"
        )
        filters.append(
            f"[{audio_input}:a]aresample=48000,apad,atrim=duration={duration:.3f},"
            f"asetpts=PTS-STARTPTS[a{index}]"
        )
        concat_inputs.extend([f"[v{index}]", f"[a{index}]"])
    filters.append(
        "".join(concat_inputs)
        + f"concat=n={len(clips)}:v=1:a=1[basev][outa]"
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
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(output_path.resolve()),
        ]
    )
    subprocess.run(command, cwd=directory, check=True)
    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise RuntimeError(f"FFmpeg completed without producing a non-empty MP4: {output_path}")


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
    clips: list[Path] = []
    audio_paths: list[Path] = []
    for index, scene_text in enumerate(scenes, start=1):
        clip_path = directory / f"scene-{index:02}.mp4"
        audio_path = directory / f"scene-{index:02}.mp3"
        asyncio.run(_write_audio(scene_text, audio_path, VOICE_BY_CHANNEL[channel]))
        audio_paths.append(audio_path)
    durations = [_duration(path) for path in audio_paths]
    for index in range(1, len(scenes) + 1):
        clip_path = directory / f"scene-{index:02}.mp4"
        _render_scene(
            channel,
            clip_path,
            directory,
            index,
            topic or metadata["topic"],
            durations[index - 1],
        )
        clips.append(clip_path)
    captions_path = directory / "captions.ass"
    _write_captions(captions_path, scenes, durations)
    video_path = directory / "content.mp4"
    _compose(directory, clips, audio_paths, durations, captions_path, video_path)
    print(f"Generated {channel} video: {video_path}")
    return video_path


def _validate_video(path: Path, expected_seconds: float) -> dict[str, Any]:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,width,height,avg_frame_rate",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    probe = json.loads(result.stdout)
    streams = probe.get("streams", [])
    video_streams = [stream for stream in streams if stream.get("codec_type") == "video"]
    audio_streams = [stream for stream in streams if stream.get("codec_type") == "audio"]
    if not path.is_file() or not video_streams or not audio_streams:
        raise RuntimeError(f"Dry-run output lacks an MP4 file with both audio and video streams: {path}")
    video = video_streams[0]
    duration = float(probe.get("format", {}).get("duration", 0))
    if (video.get("width"), video.get("height")) != (WIDTH, HEIGHT):
        raise RuntimeError(f"Dry-run video has an unexpected frame size: {path}")
    if Fraction(video.get("avg_frame_rate", "0/1")) != 24:
        raise RuntimeError(f"Dry-run video is not 24 fps: {path}")
    if abs(duration - expected_seconds) > 0.25:
        raise RuntimeError(
            f"Dry-run video duration is {duration:.3f}s instead of {expected_seconds:.3f}s: {path}"
        )
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path), "-f", "null", "-"],
        check=True,
        capture_output=True,
        text=True,
    )
    return {
        "path": str(path),
        "duration_seconds": duration,
        "width": video["width"],
        "height": video["height"],
        "frame_rate": video.get("avg_frame_rate"),
        "audio_stream": True,
        "video_stream": True,
    }


def run_dry_run_audit(output_dir: str = "output/dry-run") -> dict[str, Any]:
    """Render one deterministic five-second test per channel without API credentials."""
    audit_dir = Path(output_dir)
    audit_dir.mkdir(parents=True, exist_ok=True)
    scenes = {
        "youtube": ("A historical investigator connects clues on an evidence board.", "The history case file"),
        "instagram": ("A blocky hero makes a bold choice in a colorful story.", "A blocky story"),
        "facebook": ("Influence works best when honesty leaves people free to choose.", "Ethical influence"),
    }
    results: dict[str, Any] = {}
    for channel, (script, topic) in scenes.items():
        directory = audit_dir / channel
        directory.mkdir(parents=True, exist_ok=True)
        metadata = {
            "channel": channel,
            "topic": topic,
            "title": f"{channel.title()} Workbench dry run",
            "description": "A deterministic five-second renderer and audio-stream audit.",
            "tags": ["dry-run", "animation"],
            "script": script,
        }
        (directory / "plan.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        audio_path = directory / "dry-run-tone.wav"
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=523.25:sample_rate=48000:duration=5",
                "-t",
                "5",
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(audio_path),
            ],
            check=True,
        )
        clip_path = directory / "scene-01.mp4"
        _render_scene(channel, clip_path, directory, 1, topic, 5.0)
        caption_path = directory / "captions.ass"
        _write_captions(caption_path, [script], [5.0])
        output_path = directory / "content.mp4"
        _compose(directory, [clip_path], [audio_path], [5.0], caption_path, output_path)
        results[channel] = _validate_video(output_path, expected_seconds=5.0)

    report = {
        "status": "passed",
        "duration_seconds": 5,
        "channels": results,
    }
    (audit_dir / "audit.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Dry-run audit passed: three 5-second MP4s with 1080x1920 audio and video: {audit_dir}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--channel", choices=tuple(VOICE_BY_CHANNEL), default="youtube")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Render one five-second test video for each channel without API credentials.",
    )
    args = parser.parse_args()
    if args.dry_run:
        run_dry_run_audit(str(Path(args.output_dir) / "dry-run"))
        return
    create_video(args.topic, args.output_dir, args.channel)


if __name__ == "__main__":
    main()
