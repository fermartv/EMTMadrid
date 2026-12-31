"""Tolerant readers for the values sent by the EMT API.

The API is loosely typed: numbers arrive as text, optional objects can be null and
some fields change their type. These functions never raise.
"""

import math
from datetime import datetime, time
from html.parser import HTMLParser
from typing import Any
from zoneinfo import ZoneInfo

MADRID = ZoneInfo("Europe/Madrid")


def to_text(value: Any) -> str:
    """Return the value as text without surrounding spaces, or an empty text."""
    return "" if value is None else str(value).strip()


def to_int(value: Any) -> int | None:
    """Return the value as an integer, or None if it is not a number."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return int(number) if math.isfinite(number) else None


def to_time(value: Any) -> time | None:
    """Return an "HH:MM" text as a time, or None if it is not valid."""
    try:
        return time.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def to_madrid_datetime(value: Any) -> datetime | None:
    """Return a "30/12/2026 7:30:00" text as a datetime in the Madrid time zone."""
    try:
        return datetime.strptime(value, "%d/%m/%Y %H:%M:%S").replace(tzinfo=MADRID)
    except (TypeError, ValueError):
        return None


def to_coordinates(geometry: Any) -> list[float]:
    """Return [longitude, latitude] from a GeoJSON point.

    The result is empty when the position is unknown, which the API can also
    express as [0, 0].
    """
    if not isinstance(geometry, dict):
        return []
    coordinates = geometry.get("coordinates")
    if not isinstance(coordinates, list) or len(coordinates) < 2:
        return []
    try:
        longitude, latitude = float(coordinates[0]), float(coordinates[1])
    except (TypeError, ValueError, OverflowError):
        return []
    return [longitude, latitude] if longitude or latitude else []


def to_list(value: Any) -> list[Any]:
    """Return the value if it is a list, or an empty list."""
    return value if isinstance(value, list) else []


def first_dict(value: Any) -> dict[str, Any]:
    """Return the first item of a list if it is an object, or an empty one."""
    items = to_list(value)
    return items[0] if items and isinstance(items[0], dict) else {}


class _TextExtractor(HTMLParser):
    _BLOCKS = frozenset({"br", "p", "div", "li", "tr", "h1", "h2", "h3"})
    _HIDDEN = frozenset({"script", "style"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._hidden_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._HIDDEN:
            self._hidden_depth += 1
        elif tag in self._BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._HIDDEN and self._hidden_depth:
            self._hidden_depth -= 1
        elif tag in self._BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._hidden_depth:
            self.parts.append(" ".join(data.split("\n")))


def html_to_text(value: Any) -> str:
    """Return the readable text of an HTML fragment, one paragraph per line."""
    extractor = _TextExtractor()
    extractor.feed(to_text(value))
    extractor.close()
    lines = (" ".join(line.split()) for line in "".join(extractor.parts).split("\n"))
    return "\n".join(line for line in lines if line)
