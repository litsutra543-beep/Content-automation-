"""Generate a small, original downloadable content-planning starter kit."""

from __future__ import annotations

import json
import logging
import argparse
import re
import zipfile
from pathlib import Path
from typing import Any

from src.llm_router import generate_text

LOGGER = logging.getLogger(__name__)


def _product_content(topic: str) -> dict[str, Any]:
    try:
        raw = generate_text(
            "Create an original mini digital-product starter kit for this topic. Return JSON only "
            "with string keys: product_title (string), checklist (array of 5 short strings), "
            "content_hooks (array of 5 original short hooks), and seven_day_plan (array of 7 "
            "short daily actions). Be practical, factual, and avoid guaranteed outcomes.\n"
            f"Topic: {topic}",
            system="You write concise, original digital learning materials. Output valid JSON only.",
        )
        result = json.loads(raw)
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("product_title"), str)
            or not isinstance(result.get("checklist"), list)
            or not isinstance(result.get("content_hooks"), list)
            or not isinstance(result.get("seven_day_plan"), list)
            or not all(isinstance(item, str) for item in result["checklist"] + result["content_hooks"] + result["seven_day_plan"])
            or len(result["checklist"]) != 5
            or len(result["content_hooks"]) != 5
            or len(result["seven_day_plan"]) != 7
        ):
            raise ValueError("Generated product did not match the required format.")
        return result
    except (RuntimeError, ValueError, json.JSONDecodeError) as exc:
        LOGGER.warning("AI product kit unavailable; using a topic-based starter (%s).", type(exc).__name__)
        clean_topic = re.sub(r"\s+", " ", topic).strip()
        return {
            "product_title": f"{clean_topic.title()} Starter Kit",
            "checklist": [
                f"Write one specific goal for {clean_topic}.",
                "Choose one audience and one useful outcome.",
                "Break the work into a small first step.",
                "Review accuracy and remove unsupported claims.",
                "Collect feedback before sharing a finished version.",
            ],
            "content_hooks": [
                f"A beginner's first step for {clean_topic}",
                f"Three questions to ask about {clean_topic}",
                f"A simple checklist for {clean_topic}",
                f"What to review before trying {clean_topic}",
                f"One small experiment related to {clean_topic}",
            ],
            "seven_day_plan": [
                f"Day 1: define your goal for {clean_topic}.",
                "Day 2: identify the intended audience.",
                "Day 3: gather reliable reference material.",
                "Day 4: draft one practical checklist.",
                "Day 5: create a short, original example.",
                "Day 6: review clarity and factual claims.",
                "Day 7: share a draft and collect feedback.",
            ],
        }


def create_product(plan_path: str = "output/plan.json", output_dir: str = "output/product") -> Path:
    metadata = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    if not isinstance(metadata, dict) or not isinstance(metadata.get("topic"), str):
        raise ValueError(f"SEO plan does not contain a valid topic: {plan_path}")
    content = _product_content(metadata["topic"])
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    checklist = "\n".join(f"- [ ] {item}" for item in content["checklist"])
    hooks = "\n".join(f"{index}. {item}" for index, item in enumerate(content["content_hooks"], 1))
    plan = "\n".join(f"- {item}" for item in content["seven_day_plan"])
    readme = (
        f"# {content['product_title']}\n\n"
        f"An editable starter kit about **{metadata['topic']}**.\n\n"
        "## Checklist\n\n"
        f"{checklist}\n\n"
        "## Original content hooks\n\n"
        f"{hooks}\n\n"
        "## Seven-day action plan\n\n"
        f"{plan}\n\n"
        "Review and adapt this starter material for your audience before commercial use.\n"
    )
    (directory / "starter-kit.md").write_text(readme, encoding="utf-8")
    (directory / "starter-kit.json").write_text(
        json.dumps({"topic": metadata["topic"], **content}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    archive_path = directory / "digital-product.zip"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(directory / "starter-kit.md", arcname="starter-kit.md")
        archive.write(directory / "starter-kit.json", arcname="starter-kit.json")
    print(f"Digital product starter kit saved to {archive_path}")
    return archive_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", default="output/plan.json")
    parser.add_argument("--output-dir", default="output/product")
    args = parser.parse_args()
    create_product(args.plan, args.output_dir)


if __name__ == "__main__":
    main()
