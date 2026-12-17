"""Maintain a minimal, non-personal work memory in the private memory checkout."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path


def _read_topics(plan_path: Path) -> tuple[str, list[str]]:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if not isinstance(plan, dict) or not isinstance(plan.get("topic"), str):
        raise ValueError(f"Plan must contain a string topic: {plan_path}")
    next_topics = plan.get("next_topics", [])
    if not isinstance(next_topics, list) or not all(isinstance(item, str) for item in next_topics):
        raise ValueError(f"Plan next_topics must be a list of strings: {plan_path}")
    cleaned = [re.sub(r"\s+", " ", item).strip()[:160] for item in next_topics if item.strip()]
    return re.sub(r"\s+", " ", plan["topic"]).strip()[:160], cleaned[:10]


def update_memory(
    memory_dir: Path,
    plan_path: Path | None,
    reach_path: Path | None,
    soul_path: Path,
) -> None:
    memory_dir.mkdir(parents=True, exist_ok=True)
    defaults = {
        "skill.md": (
            "# Hermes Work Brain & SOP\n\n"
            "- Generate 100% English content for YouTube, Instagram, and Facebook.\n"
            "- YouTube (2/day): ricks_clips01 2.5D historical scams, heists, and true stories.\n"
            "- Instagram (2/day): Roblox-style blocky Blender 3D stories and relatable reels.\n"
            "- Facebook (2/day): 48 Laws of Power, dark psychology, and rich people tricks in 2D stickman form.\n"
            "- Keep scripts factual and original; never store credentials or personal data.\n"
        ),
        "vedikamemory.md": (
            "# Vedika Relationship & Reach Memory\n\n"
            "Store confirmed project conversations and YT/IG/FB reach metrics only.\n"
        ),
    }
    for filename, initial_content in defaults.items():
        target = memory_dir / filename
        if not target.exists():
            target.write_text(initial_content, encoding="utf-8")

    persona = memory_dir / "vedikapersona.md"
    if not persona.exists() and soul_path.is_file():
        shutil.copyfile(soul_path, persona)
    elif not persona.exists():
        persona.write_text(
            "# Vedika Soul & Safety Shield\n\n"
            "Vedika is Operations & Content Coordinator at Indus Group of Communications, Sector 62, Noida.\n"
            "Use warm, responsible Hinglish/Hindi; include Hori, Ichika, Sakura traits and an affectionate, professional Boss/Jatin subtext.\n"
            "Ground time in Asia/Kolkata/IST and Greater Noida weather only when verified. Protect family and stranger information and never impersonate anyone.\n",
            encoding="utf-8",
        )

    run_id = os.getenv("GITHUB_RUN_ID", "local")
    if plan_path and plan_path.is_file():
        topic, next_topics = _read_topics(plan_path)
        queue_path = memory_dir / "next_topics.json"
        queue_path.write_text(
            json.dumps({"updated_at": datetime.now(timezone.utc).isoformat(), "topics": next_topics}, indent=2)
            + "\n",
            encoding="utf-8",
        )
        log_path = memory_dir / "vedikamemory.md"
        existing = log_path.read_text(encoding="utf-8")
        marker = f"<!-- run:{run_id} -->"
        if marker not in existing:
            timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            with log_path.open("a", encoding="utf-8") as log:
                log.write(f"\n- {timestamp}: generated topic `{topic}`. {marker}\n")

    if reach_path and reach_path.is_file():
        shutil.copyfile(reach_path, memory_dir / "reach_metrics.json")
    print("Private work memory updated without storing credentials or personal data.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--memory-dir", type=Path, default=Path(".memory"))
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--reach", type=Path)
    parser.add_argument("--soul", type=Path, default=Path("vedika/SOUL.md"))
    args = parser.parse_args()
    update_memory(args.memory_dir, args.plan, args.reach, args.soul)


if __name__ == "__main__":
    main()
