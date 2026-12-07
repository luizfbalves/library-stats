"""The daily run: reads about ten tracker pages and updates library_stats.json.

    python -m library_stats.run                       # reads the tracker, writes the file
    python -m library_stats.run --dry-run             # reads the tracker, writes nothing
    python -m library_stats.run --dry-run --offline DIR   # no network: pages from DIR

Any page that is not a result page stops the run with exit code 1, and the file
stays as it was.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import random
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import merge
from .parse import PageError, Row, parse

BASE = "https://rutracker.org/forum/tracker.php"
FORUM = 1605  # Nintendo Switch games
PAGE_SIZE = 50
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
TIMEOUT = 30
PAUSE = (2.0, 5.0)


@dataclass(frozen=True)
class Slice:
    name: str
    order: int  # tracker.php o=: 1 registered, 4 downloads, 10 seeders, 11 leechers
    sort: int   # s=: 1 ascending, 2 descending
    pages: int
    first: int = 0  # the first page, from 0

    def urls(self) -> list[tuple[str, str]]:
        return [(f"{self.name}-{page + 1}",
                 f"{BASE}?f={FORUM}&o={self.order}&s={self.sort}&start={page * PAGE_SIZE}")
                for page in range(self.first, self.first + self.pages)]


# Phase 1: a few orders, each a few pages. Phase 3, last: the newest pages
# again, so what was registered during the run is read with today's counts.
PHASE_1 = (
    Slice("seeds", 10, 2, 3),
    Slice("downloads", 4, 2, 2),
    Slice("newest", 1, 2, 2, first=3),
)
PHASE_3 = (Slice("fresh", 1, 2, 3),)


def plan() -> list[tuple[str, str]]:
    return [url for part in PHASE_1 + PHASE_3 for url in part.urls()]


def cookies(text: str | None) -> dict[str, str]:
    """RUTRACKER_COOKIES: "bb_session=...; bb_guid=..." (the values are never printed)."""
    jar = {}
    for part in (text or "").split(";"):
        name, sep, value = part.strip().partition("=")
        if sep and name and value:
            jar[name] = value
    if "bb_session" not in jar:
        raise SystemExit("RUTRACKER_COOKIES has no bb_session: set the secret (see README)")
    return jar


Fetch = Callable[[str, str], tuple[int, str]]


def online(jar: dict[str, str]) -> Fetch:
    from curl_cffi import requests

    session = requests.Session(impersonate="chrome")
    first = [True]

    def fetch(key: str, url: str) -> tuple[int, str]:
        if not first[0]:
            time.sleep(random.uniform(*PAUSE))
        first[0] = False
        response = session.get(url, cookies=jar, headers={"User-Agent": USER_AGENT},
                               timeout=TIMEOUT, allow_redirects=True)
        # rutracker answers in windows-1251; the numbers and markers read the same.
        return response.status_code, response.content.decode(response.encoding or "cp1251", "replace")

    return fetch


def offline(folder: Path) -> Fetch:
    def fetch(key: str, url: str) -> tuple[int, str]:
        page = folder / f"{key}.html"
        if not page.exists():
            return 200, '<table id="tor-tbl"></table>'
        return 200, page.read_text(encoding="utf-8")

    return fetch


def collect(fetch: Fetch, urls: list[tuple[str, str]], log=print) -> list[Row]:
    """All rows, in reading order. A short page ends its slice: there is nothing after it."""
    rows: list[Row] = []
    skip = None
    for key, url in urls:
        name = key.rsplit("-", 1)[0]
        if skip == name:
            continue
        skip = None
        status, html = fetch(key, url)
        try:
            page = parse(html, status)
        except PageError as error:
            raise SystemExit(f"{key}: {error} ({error.kind}); library_stats.json was not changed")
        log(f"{key}: {len(page)} topics")
        rows.extend(page)
        if len(page) < PAGE_SIZE:
            skip = name
    return rows


def main(argv: list[str] | None = None) -> int:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--output", type=Path, default=Path("library_stats.json"))
    args.add_argument("--dry-run", action="store_true", help="read and merge, write nothing")
    args.add_argument("--offline", type=Path, metavar="DIR",
                      help="read the pages from DIR/<slice>-<page>.html instead of the tracker")
    options = args.parse_args(argv)

    now = dt.datetime.now(dt.timezone.utc)
    old = merge.load(options.output.read_text(encoding="utf-8")) if options.output.exists() else {}
    fetch = offline(options.offline) if options.offline else online(cookies(os.environ.get("RUTRACKER_COOKIES")))

    rows = collect(fetch, plan())
    if not rows:
        raise SystemExit("no topic on any page; library_stats.json was not changed")
    stats = merge.merge(old, rows, now)

    seen = {row.topic_id for row in rows}
    print(f"read {len(seen)} topics; file: {len(old)} before, {len(stats)} after "
          f"({len(set(old) - set(stats))} dropped after {merge.MAX_AGE_DAYS} days)")
    if options.dry_run:
        print("dry run: nothing written")
        return 0
    text = merge.dump(stats)
    temporary = options.output.with_suffix(".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    os.replace(temporary, options.output)
    print(f"wrote {options.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
