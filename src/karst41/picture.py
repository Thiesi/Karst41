"""Public illustrations for the door. No ANSI or executable drawing commands."""

import re
from dataclasses import dataclass, field
from typing import Any

from karst41.version import CONTENT_SCHEMA


@dataclass(frozen=True)
class Picture:
    """Public terminal illustration. Two indexed scanlines make one cell.

    An ink gives ANSI, xterm and RGB values. Lettering is set at full
    character resolution as (column, row, text, foreground, background).
    Compact drawings are separately composed for short windows.
    """

    id: str
    inks: dict[str, tuple[int, int, str]]
    rows: tuple[str, ...]
    small: tuple[str, ...] = ()
    night: dict[str, tuple[int, int, str]] = field(default_factory=dict)
    lettering: tuple[tuple[int, int, str, str, str], ...] = ()
    small_lettering: tuple[tuple[int, int, str, str, str], ...] = ()
    foreground: tuple[int, ...] = ()
    """Horizontal anchors, as percentages, for people currently in sight."""
    cutout: str = ""
    """One transparent ink, only for a foreground figure."""
    schema: int = CONTENT_SCHEMA


def problems_with(picture: Picture) -> list[str]:
    problems = []
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", picture.id):
        problems.append("expected a picture slug")
    if picture.cutout:
        if (picture.cutout not in picture.inks or picture.foreground
                or picture.lettering or picture.small_lettering or not picture.id.startswith('figure-')):
            problems.append("only an unlettered foreground figure can use a transparent ink")
    if len(picture.foreground) > 5 or any(not 0 <= x <= 100 for x in picture.foreground):
        problems.append("use up to five percentage anchors")
    if set(picture.night) - picture.inks.keys():
        problems.append("night substitutes existing inks only")
    for inks in (picture.inks, picture.night):
        for key, (ansi, index, rgb) in inks.items():
            if len(key) != 1 or not key.isascii() or not key.isprintable():
                problems.append("an ink key must be a printable ASCII character")
            if not (0 <= ansi < 16 and 0 <= index < 256 and re.fullmatch(r"#[a-fA-F0-9]{6}", rgb)):
                problems.append(f"invalid colour for ink {key!r}")
    for optional, rows, lettering in ((False, picture.rows, picture.lettering),
                                     (True, picture.small, picture.small_lettering)):
        if not rows:
            if not optional or lettering:
                problems.append("missing drawing")
            continue
        width = len(rows[0])
        if (len(rows) % 2 or len(rows) > 80 or not 1 <= width <= 160 or
                any(len(row) != width for row in rows)):
            problems.append("expected pairs of equal scanlines, up to 160 by 40 cells")
        if set("".join(rows)) - picture.inks.keys():
            problems.append("unknown ink in drawing")
        for x, y, text, fg, bg in lettering:
            if (not text or not text.isascii() or not text.isprintable()
                    or x < 0 or x + len(text) > width or not 0 <= y < len(rows) // 2
                    or fg not in picture.inks or bg not in picture.inks):
                problems.append("lettering must fit the drawing and use printable ASCII and known inks")
    return problems


def _array(raw: object) -> tuple[Any, ...]:
    # The in-process harness keeps tuples. JSON transports carry lists.
    if not isinstance(raw, (tuple, list)):
        raise ValueError
    return tuple(raw)


def _entry(raw: object, *fields: type) -> tuple[Any, ...]:
    row = _array(raw)
    if len(row) != len(fields) or any(type(v) is not t for v, t in zip(row, fields)):
        raise ValueError
    return row


def _inks(raw: object) -> dict[str, tuple[int, int, str]]:
    if not isinstance(raw, dict) or not all(isinstance(k, str) for k in raw):
        raise ValueError
    return {k: _entry(v, int, int, str) for k, v in raw.items()}


def _labels(raw: object) -> tuple[tuple[int, int, str, str, str], ...]:
    return tuple(_entry(row, int, int, str, str, str) for row in _array(raw))


def from_wire(raw: object) -> dict[str, Picture]:
    """Accept only usable public drawings. A missing one leaves the plan."""
    result: dict[str, Picture] = {}
    if not isinstance(raw, dict):
        return result
    for name, value in raw.items():
        if not isinstance(name, str) or not isinstance(value, dict) or value.get("id") != name:
            continue
        try:
            item = Picture(name, _inks(value.get("inks")), _array(value.get("rows")),
                           _array(value.get("small", ())), _inks(value.get("night", {})),
                           _labels(value.get("lettering", ())), _labels(value.get("small_lettering", ())),
                           _array(value.get("foreground", ())), value.get("cutout", ""), value.get("schema"))
        except ValueError:
            continue
        if (type(item.schema) is int and item.schema == CONTENT_SCHEMA
                and all(isinstance(row, str) for row in item.rows + item.small)
                and isinstance(item.cutout, str)
                and all(type(x) is int for x in item.foreground)
                and not problems_with(item)):
            result[name] = item
    return result
