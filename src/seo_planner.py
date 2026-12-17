"""Trend discovery, SEO metadata, and next-topic planning."""

from __future__ import annotations

import argparse
import json
import logging
import re
from pathlib import Path
from typing import Any

from src.llm_router import generate_text

LOGGER = logging.getLogger(__name__)
DEFAULT_CATEGORIES = ["technology", "business", "education"]


def trend_topics() -> list[str]:
    try:
        from pytrends.request import TrendReq

        trends = TrendReq(hl="en-IN", tz=330, timeout=(5, 15))
        trending = trends.trending_searches(pn="india")
        topics = [str(value) for value in trending.iloc[:10, 0].tolist()]
        if topics:
            return topics
    except Exception as exc:
        LOGGER.warning("Google Trends unavailable; using evergreen topics (%s).", type(exc).__name__)
    return [
        "simple AI tools for everyday work",
        "practical small-business content ideas",
        "a quick digital productivity habit",
    ]


def research_page(url: str) -> str:
    """Fetch a public page as plain HTML without launching a browser."""
    import requests
    from html.parser import HTMLParser

    class TextExtractor(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.parts: list[str] = []
            self.skip_depth = 0

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            if tag in {"script", "style", "noscript"}:
                self.skip_depth += 1

        def handle_endtag(self, tag: str) -> None:
            if tag in {"script", "style", "noscript"} and self.skip_depth:
                self.skip_depth -= 1

        def handle_data(self, data: str) -> None:
            if not self.skip_depth:
                clean = " ".join(data.split())
                if clean:
                    self.parts.append(clean)

    response = requests.get(url, timeout=(10, 20), headers={"User-Agent": "ContentPlanner/1.0"})
    response.raise_for_status()
    parser = TextExtractor()
    parser.feed(response.text)
    return " ".join(parser.parts)[:5000]


def plan(topic: str | None = None, audience: str = "Indian small-business owners") -> dict[str, Any]:
    selected_topic = topic or trend_topics()[0]
    prompt = (
        "Create original, factual short-form video metadata entirely in English. "
        "Do not invent statistics or claims. "
        "Return only valid JSON with keys title, description, tags (array of 8 strings), "
        "hook, script, next_topics (array of 3 strings). Keep title under 70 characters and "
        "script suitable for a 15-30 second vertical video.\n"
        f"Topic: {selected_topic}\nAudience: {audience}"
    )
    try:
        raw = generate_text(
            prompt,
            system="You are an accurate short-form video SEO editor. Output JSON only.",
        )
        result = json.loads(raw)
        required = {"title", "description", "tags", "hook", "script", "next_topics"}
        if (
            not isinstance(result, dict)
            or not required.issubset(result)
            or not all(isinstance(result[field], str) for field in ("title", "description", "hook", "script"))
            or not isinstance(result["tags"], list)
            or not isinstance(result["next_topics"], list)
        ):
            raise ValueError("The generated metadata did not match the required schema.")
    except (RuntimeError, ValueError, json.JSONDecodeError) as exc:
        LOGGER.warning("AI metadata generation unavailable; using a safe draft (%s).", type(exc).__name__)
        clean_topic = re.sub(r"\s+", " ", selected_topic).strip()
        result = {
            "title": f"{clean_topic[:58]}: a practical guide",
            "description": f"A concise, practical introduction to {clean_topic}.",
            "tags": [clean_topic, "India", "shorts", "learning", "business", "tips"],
            "hook": f"Want a practical way to think about {clean_topic}?",
            "script": (
                f"Here is one useful idea about {clean_topic}. Start with a small, "
                "specific goal, try one change, and check whether it helped. "
                "Follow for more practical explainers."
            ),
            "next_topics": [f"{clean_topic}: beginner mistakes", f"{clean_topic}: quick checklist"],
        }
    result["topic"] = selected_topic
    result["audience"] = audience
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--topic")
    parser.add_argument("--audience", default="Indian small-business owners")
    parser.add_argument("--output", default="output/plan.json")
    args = parser.parse_args()
    result = plan(args.topic, args.audience)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SEO plan saved to {output}")


if __name__ == "__main__":
    main()
