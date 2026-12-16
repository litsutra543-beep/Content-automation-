"""Print a deterministic next topic from the private memory queue, if one exists."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path


def main() -> None:
    path = Path(".memory/next_topics.json")
    if not path.is_file():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    topics = data.get("topics", []) if isinstance(data, dict) else []
    topics = [topic for topic in topics if isinstance(topic, str) and topic.strip()]
    if topics:
        print(topics[date.today().toordinal() % len(topics)])


if __name__ == "__main__":
    main()
