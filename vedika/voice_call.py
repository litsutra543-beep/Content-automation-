"""Send a short, allow-listed Telegram voice report; no call or identity impersonation."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import random
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import edge_tts
import requests
import soundfile
from telegram import Bot

TZ = ZoneInfo("Asia/Kolkata")
GREETINGS = ("नमस्ते बॉस", "नमस्ते जतिन", "बॉस, एक छोटा सा अपडेट", "जतिन, एक छोटा सा अपडेट")
VOICE = os.getenv("VEDIKA_VOICE", "hi-IN-SwaraNeural")
LOGGER = logging.getLogger(__name__)


def _synthesize_with_huggingface(text: str, output_path: Path) -> bool:
    try:
        from huggingface_hub import InferenceClient
    except ImportError as exc:
        LOGGER.warning("Hugging Face TTS client unavailable (%s).", type(exc).__name__)
        return False

    tokens = [os.getenv(f"HF_TOKEN_{index}", "").strip() for index in range(1, 3)]
    tokens = [token for token in tokens if token]
    model = os.getenv("HF_TTS_MODEL", "facebook/mms-tts-hin")
    failures: list[str] = []
    for token in tokens:
        try:
            audio = InferenceClient(model=model, token=token).text_to_speech(text)
            if not audio:
                raise ValueError("TTS provider returned an empty audio response.")
            output_path.write_bytes(audio)
            return True
        except Exception as exc:
            failures.append(type(exc).__name__)
    if tokens:
        LOGGER.warning("Hugging Face TTS fallback failed: %s", ", ".join(failures))
    return False


def _download_kokoro_asset(url: str, path: Path) -> None:
    if path.is_file() and path.stat().st_size:
        return
    response = requests.get(url, stream=True, timeout=(15, 180))
    response.raise_for_status()
    temporary_path = path.with_suffix(path.suffix + ".part")
    try:
        with temporary_path.open("wb") as asset:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    asset.write(chunk)
        if not temporary_path.stat().st_size:
            raise RuntimeError("Kokoro model download returned an empty file.")
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def _synthesize_with_kokoro(text: str, output_path: Path) -> None:
    from kokoro_onnx import Kokoro

    model_dir = Path(os.getenv("KOKORO_MODEL_DIR", "tools/models"))
    model_dir.mkdir(parents=True, exist_ok=True)
    model_path = model_dir / "kokoro-v1.0.onnx"
    voices_path = model_dir / "voices-v1.0.bin"
    release = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1"
    _download_kokoro_asset(f"{release}/kokoro-v1.0.onnx", model_path)
    _download_kokoro_asset(f"{release}/voices-v1.0.bin", voices_path)
    engine = Kokoro(str(model_path), str(voices_path))
    samples, sample_rate = engine.create(
        text,
        voice=os.getenv("VEDIKA_KOKORO_VOICE", "hf_alpha"),
        speed=1.0,
        lang=os.getenv("VEDIKA_KOKORO_LANG", "hi"),
    )
    soundfile.write(str(output_path), samples, sample_rate)


async def _synthesize(text: str, output_path: Path) -> None:
    try:
        await edge_tts.Communicate(text, VOICE).save(str(output_path))
        return
    except Exception as edge_error:
        edge_error_name = type(edge_error).__name__
        LOGGER.warning("Edge TTS unavailable (%s); trying configured fallbacks.", edge_error_name)

    if _synthesize_with_huggingface(text, output_path):
        return
    try:
        _synthesize_with_kokoro(text, output_path)
    except Exception as kokoro_error:
        raise RuntimeError(
            "Edge TTS, Hugging Face TTS, and Kokoro TTS all failed "
            f"(Edge: {edge_error_name}; Kokoro: {type(kokoro_error).__name__})."
        ) from kokoro_error


def allowed_user_ids() -> list[int]:
    raw = os.getenv("TELEGRAM_ALLOWED_USERS", "")
    try:
        return [int(value.strip()) for value in raw.split(",") if value.strip()]
    except ValueError as exc:
        raise ValueError("TELEGRAM_ALLOWED_USERS must be a comma-separated list of numeric Telegram IDs.") from exc


def report_text(message: str | None = None) -> str:
    now = datetime.now(TZ)
    greeting = random.choice(GREETINGS)
    update = message or (
        "आज का एआई प्रोजेक्ट अपडेट है। प्रकाशित करने से पहले ड्राफ्ट और अकाउंट सेटिंग्स देख लेना।"
    )
    reach_path = Path(".memory/reach_metrics.json")
    if not message and reach_path.is_file():
        report = json.loads(reach_path.read_text(encoding="utf-8"))
        summaries: list[str] = []
        for channel in report.get("channels", []):
            if not isinstance(channel, dict):
                continue
            name = channel.get("channel", "platform")
            videos = channel.get("recent_videos")
            if isinstance(videos, list) and videos:
                views = sum(int(video.get("views", 0)) for video in videos if isinstance(video, dict))
                likes = sum(int(video.get("likes", 0)) for video in videos if isinstance(video, dict))
                summaries.append(f"{name}: {views} views, {likes} likes")
            elif channel.get("post_id"):
                summaries.append(f"{name}: reach report saved")
        if summaries:
            update = "Kal ke reach numbers: " + "; ".join(summaries[:3]) + "."
    concise_update = " ".join(update.split()[:30])
    return (
        f"{greeting}. अभी भारत में समय {now:%I:%M %p} है। {concise_update}. "
        "यह एक AI-generated project report है। समय और metrics उपलब्ध records पर आधारित हैं। "
        "अगला कदम तय करना हो तो जब सुविधाजनक हो बताइए।"
    )


def _quiet_hours(now: datetime) -> bool:
    start = int(os.getenv("VEDIKA_DND_START_HOUR", "22"))
    end = int(os.getenv("VEDIKA_DND_END_HOUR", "8"))
    hour = now.astimezone(TZ).hour
    return hour >= start or hour < end if start > end else start <= hour < end


async def _send(message: str | None, output_dir: str) -> int:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is required.")
    users = allowed_user_ids()
    if not users:
        raise RuntimeError("TELEGRAM_ALLOWED_USERS must include at least one authorized numeric user ID.")
    now = datetime.now(TZ)
    if _quiet_hours(now):
        print(f"Vedika DND is active at {now:%H:%M} Asia/Kolkata; no message sent.")
        return 0

    text = report_text(message or os.getenv("VEDIKA_MESSAGE"))
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="vedika-") as temporary:
        mp3_path = Path(temporary) / "report.mp3"
        ogg_path = directory / "vedika-report.ogg"
        await _synthesize(text, mp3_path)
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(mp3_path),
             "-c:a", "libopus", "-b:a", "32k", "-ac", "1", str(ogg_path)],
            check=True,
        )
        async with Bot(token=token) as bot:
            for user_id in users:
                await bot.send_voice(
                    chat_id=user_id,
                    voice=ogg_path.read_bytes(),
                    caption="AI-generated Vedika project update",
                )
                await asyncio.sleep(1)
    print(f"Voice report sent to {len(users)} allow-listed Telegram user(s).")
    return len(users)


def main() -> None:
    parser = argparse.ArgumentParser(description="Send an opt-in Telegram voice report.")
    parser.add_argument("--message", help="Short, grounded update to speak.")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--on-demand", action="store_true", help="Explicit manual workflow trigger.")
    args = parser.parse_args()
    del args.on_demand  # Manual runs observe the same allow-list and DND rules.
    asyncio.run(_send(args.message or os.getenv("VEDIKA_MESSAGE"), args.output_dir))


if __name__ == "__main__":
    main()
