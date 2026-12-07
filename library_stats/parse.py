"""Reads one page of the rutracker tracker search (tracker.php).

Each result row gives a topic and its seeders and leechers. A page that is not
a result page (Cloudflare challenge, login form, changed layout) raises
PageError, so the run stops before it writes anything.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from bs4 import BeautifulSoup


class PageError(Exception):
    """The page is not a tracker result page. kind: cloudflare, login or unexpected."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind


@dataclass(frozen=True)
class Row:
    topic_id: str
    seeds: int
    leeches: int


_CLOUDFLARE = ("Just a moment", "cf-browser-verification", "challenge-platform", "cf_chl_")
_TOPIC_HREF = re.compile(r"viewtopic\.php\?t=(\d+)")
_NUMBER = re.compile(r"-?\d+")


def check(html: str, status: int = 200) -> None:
    """Raises PageError when html is not a tracker result page."""
    if any(marker in html for marker in _CLOUDFLARE):
        raise PageError("cloudflare", f"Cloudflare challenge (HTTP {status}); the page was not read")
    if 'name="login_username"' in html or 'name="login_password"' in html:
        raise PageError("login", "the tracker asked for a login: RUTRACKER_COOKIES is missing or expired")
    if status != 200:
        raise PageError("unexpected", f"HTTP {status}")
    if 'id="tor-tbl"' not in html:
        raise PageError("unexpected", "no result table (id=tor-tbl): the page layout changed")


def _number(cell) -> int | None:
    """The count in a seeders or leechers cell; a negative sort value means none."""
    if cell is None:
        return None
    bold = cell.find("b")
    found = _NUMBER.search((bold or cell).get_text(" ", strip=True))
    if found is None and cell.has_attr("data-ts_text"):
        found = _NUMBER.search(cell["data-ts_text"])
    if found is None:
        return None
    return max(0, int(found.group(0)))


def _cell(row, mark: str):
    """The cell whose class, or a child's class, has mark (seedmed, leechmed)."""
    for td in row.find_all("td", recursive=False):
        if mark in (td.get("class") or []) or td.select_one(f".{mark}") is not None:
            return td
    return None


def _topic(row) -> str | None:
    link = row.select_one("a[data-topic_id]")
    if link is not None and link["data-topic_id"].isdigit():
        return link["data-topic_id"]
    for link in row.select('a[href*="viewtopic.php?t="]'):
        found = _TOPIC_HREF.search(link["href"])
        if found:
            return found.group(1)
    return None


def parse(html: str, status: int = 200) -> list[Row]:
    """The rows of one tracker page. An empty list: a valid page with no results."""
    check(html, status)
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find(id="tor-tbl")
    rows = table.select('tr[id^="trs-tr-"]') or table.select("tr.hl-tr")
    found: list[Row] = []
    for row in rows:
        topic = _topic(row)
        leech_cell = _cell(row, "leechmed")
        seed_cell = _cell(row, "seedmed")
        if seed_cell is None and leech_cell is not None:
            seed_cell = leech_cell.find_previous_sibling("td")
        seeds, leeches = _number(seed_cell), _number(leech_cell)
        if topic is None or seeds is None or leeches is None:
            continue
        found.append(Row(topic, seeds, leeches))
    if rows and not found:
        raise PageError("unexpected", f"{len(rows)} result rows, none readable: the row layout changed")
    return found
