"""Joins today's rows with yesterday's file.

A topic seen today gets its new counts and today's updated_at. A topic not seen
keeps its old counts and its old updated_at. One not updated for more than
max_age_days is dropped.
"""

from __future__ import annotations

import datetime as dt
import json
from typing import Iterable

from .parse import Row

MAX_AGE_DAYS = 30


def stamp(now: dt.datetime) -> str:
    return now.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _when(text: str) -> dt.datetime | None:
    try:
        return dt.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return None


def load(text: str) -> dict[str, dict]:
    """Yesterday's file. Entries that are not {seeds, leeches, updated_at} are skipped."""
    data = json.loads(text) if text.strip() else {}
    if not isinstance(data, dict):
        raise ValueError("the stats file is not a JSON object")
    kept = {}
    for topic, entry in data.items():
        if not (isinstance(topic, str) and topic.isdigit() and isinstance(entry, dict)):
            continue
        seeds, leeches = entry.get("seeds"), entry.get("leeches")
        if not (isinstance(seeds, int) and isinstance(leeches, int) and _when(entry.get("updated_at"))):
            continue
        kept[topic] = {"seeds": max(0, seeds), "leeches": max(0, leeches), "updated_at": entry["updated_at"]}
    return kept


def merge(old: dict[str, dict], rows: Iterable[Row], now: dt.datetime,
          max_age_days: int = MAX_AGE_DAYS) -> dict[str, dict]:
    """rows in the order they were read: a topic read twice keeps the last read."""
    today = stamp(now)
    merged = {topic: dict(entry) for topic, entry in old.items()}
    for row in rows:
        merged[row.topic_id] = {"seeds": row.seeds, "leeches": row.leeches, "updated_at": today}
    oldest = now - dt.timedelta(days=max_age_days)
    return {topic: entry for topic, entry in merged.items() if _when(entry["updated_at"]) >= oldest}


def dump(stats: dict[str, dict]) -> str:
    """One topic per line, sorted by number, so a day's diff stays readable."""
    lines = [
        f"  {json.dumps(topic)}: {json.dumps(stats[topic], separators=(', ', ': '))}"
        for topic in sorted(stats, key=int)
    ]
    return "{\n" + ",\n".join(lines) + ("\n" if lines else "") + "}\n"
