"""Public illustrations for the door. No ANSI or executable drawing commands."""

import re
import zlib
from base64 import b64decode, b64encode
from dataclasses import dataclass, field
from typing import Any

from karst41.version import CONTENT_SCHEMA


# Exact, fixed-width fields in public street illustrations. No expressions.
DISPLAYS = frozenset(("{name}", "{heat}", "{lease}", "{clock}", "{grade}", "{bell-2}", "{bell-3}",
                      "{flap-2}", "{flap-3}", "{hem-1}", "{hem-2}", "{hem-3}"))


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

    def blank(self, offset: int, *, small: bool) -> tuple[int, int] | None:
        """Locate a space in a literal sign, never a live field or a name."""
        labels = self.small_lettering if small else self.lettering
        if labels:
            x, y, label, *_ = labels[0]
            if 0 <= offset < len(label) and label[offset] == " " and label.rstrip() not in DISPLAYS:
                return x + offset, y
        return None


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
            if ("{" in text or "}" in text) and text.rstrip() not in DISPLAYS:
                problems.append("unknown public display field")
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


# A single printable ink key, a 4-bit ANSI code, an 8-bit xterm
# index and literal RRGGBB. Fixed width preserves even mixed-case RGB.
INK_WIDTH = 10
INK_COUNT = 95  # Printable ASCII including space.
SWATCHES = 4096  # A pair of base64 digits. '$' is outside the picture slug alphabet.
DIGITS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
Ink = tuple[int, int, str]


def _swatches(pictures: dict[str, Picture]) -> dict[Ink, int]:
    table: dict[Ink, int] = {}
    count = 0
    for pic in pictures.values():
        for inks in (pic.inks, pic.night):
            count += len(inks)
            for ink in inks.values():
                table.setdefault(ink, len(table))
                if len(table) > SWATCHES:
                    return {}
    # Seven fewer characters per reference, nine per distinct colour,
    # allowing for both markers and the indexed field in each picture.
    return table if count * 7 > len(table) * 9 + 32 + 10 * len(pictures) else {}


def _reference(inks: dict[str, Ink], palette: dict[Ink, int]) -> str:
    # The second character of the older four-byte form is always hex.
    # A colon here distinguishes the forms, even if '!' is an ink key.
    if not inks:
        return ''
    return '!:' + ''.join(key + DIGITS[palette[ink] >> 6] + DIGITS[palette[ink] & 63]
                         for key, ink in inks.items())


def _colours(header: object) -> tuple[Ink, ...]:
    value = header.get('swatches') if isinstance(header, dict) else None
    if (not isinstance(value, str) or not 1 <= len(value) <= SWATCHES * 9
            or len(value) % 9 or not re.fullmatch('[a-fA-F0-9]+', value)):
        return ()
    return tuple((int(value[i], 16), int(value[i+1:i+3], 16), '#' + value[i+3:i+9])
                 for i in range(0, len(value), 9))


def _indexed(raw: str, table: tuple[Ink, ...]) -> dict[str, Ink]:
    pairs = raw.startswith('!:')
    start, width = (2, 3) if pairs else (0, 4)
    if (pairs and len(raw) == start or len(raw) > start + INK_COUNT * width
            or (len(raw) - start) % width):
        raise ValueError
    inks = {}
    for i in range(start, len(raw), width):
        row = raw[i:i+width]
        if row[0] in inks or not ' ' <= row[0] <= '~':
            raise ValueError
        if pairs:
            index = DIGITS.index(row[1]) * 64 + DIGITS.index(row[2])
        else:
            if not re.fullmatch('[a-fA-F0-9]{3}', row[1:]):
                raise ValueError
            index = int(row[1:], 16)
        if index >= len(table):
            raise ValueError
        inks[row[0]] = table[index]
    return inks


def _record(inks: dict[str, tuple[int, int, str]]) -> str:
    return "".join(f"{key}{ansi:x}{index:02x}{rgb[1:]}" for key, (ansi, index, rgb) in inks.items())


def _inks(raw: object) -> dict[str, tuple[int, int, str]]:
    if isinstance(raw, str):
        if not raw or len(raw) > INK_COUNT * INK_WIDTH or len(raw) % INK_WIDTH:
            raise ValueError
        inks: dict[str, tuple[int, int, str]] = {}
        for offset in range(0, len(raw), INK_WIDTH):
            row = raw[offset:offset+INK_WIDTH]
            if row[0] in inks or not re.fullmatch(r"[ -~][a-fA-F0-9]{9}", row):
                raise ValueError
            inks[row[0]] = int(row[1], 16), int(row[2:4], 16), "#" + row[4:]
        return inks
    # Previous experimental peers supply a JSON table.
    if not isinstance(raw, dict) or not all(isinstance(k, str) for k in raw):
        raise ValueError
    return {k: _entry(v, int, int, str) for k, v in raw.items()}


def _labels(raw: object) -> tuple[tuple[int, int, str, str, str], ...]:
    return tuple(_entry(row, int, int, str, str, str) for row in _array(raw))


# Only the two rectangles of ink keys are compressed. Their alphabets
# exclude line breaks, so the separator is unambiguous. No compressed
# text, commands, object counts or JSON. The frame limit still applies.
DRAWING_BYTES = 2 * 80 * (160 + 1)  # two drawings, max scanlines + separators
ALBUM_BYTES = 512 * 1024  # uncompressed ink keys across the whole welcome
LOCAL_WINDOW_BITS = 9  # A 512-byte zlib window for nearby repetitions (architecture §5.4).


def album(pictures: dict[str, Picture]) -> dict[str, dict[str, Any]]:
    """One public album per loaded world, shared across logins."""
    left = ALBUM_BYTES
    result: dict[str, dict[str, Any]] = {}
    palette = _swatches(pictures)
    if palette:
        # The keyed form keeps each slug once, as the dictionary key.
        # The common schema applies only to its indexed scanlines.
        result['$'] = {'keyed': CONTENT_SCHEMA,
                       'swatches': ''.join(f'{ansi:x}{index:02x}{rgb[1:]}' for ansi, index, rgb in palette)}
    for name, picture in pictures.items():
        raw = ("\n".join(picture.rows) + "\n\n" + "\n".join(picture.small)).encode("ascii")
        left -= len(raw)
        if left < 0:
            return {}  # Oversized replacement art never prevents login.
        fields = {k: v for k, v in vars(picture).items() if v and k not in ("rows", "small", "inks", "night")}
        if palette:
            if (not name or picture.id != name or type(picture.schema) is not int
                    or picture.schema != CONTENT_SCHEMA):
                continue
            del fields['id'], fields['schema']
            fields['indexed'] = (_reference(picture.inks, palette), _reference(picture.night, palette))
        else:
            fields["inks"] = _record(picture.inks)
            if picture.night:
                fields["night"] = _record(picture.night)
        # The service does this once. Both zlib and zlib-ng need to leave
        # room for the rest of the welcome at the supported Python versions.
        # A local window often gives a tighter code for small repeated
        # features. The two streams have identical bounds and readers.
        scan = zlib.compress(raw, 9)
        if len(raw) > 1 << LOCAL_WINDOW_BITS:
            scan = min(scan, zlib.compress(raw, 9, wbits=LOCAL_WINDOW_BITS), key=len)
        fields["scan"] = b64encode(scan).decode("ascii")
        result[name] = fields
    return result


def _scan(code: object, left: int) -> bytes:
    """Bound allocation during inflate. Never flush a truncated or second stream."""
    if not isinstance(code, str) or not code or len(code) > DRAWING_BYTES * 2:
        raise ValueError
    stream = zlib.decompressobj()
    maximum = min(left, DRAWING_BYTES)
    raw = stream.decompress(b64decode(code, validate=True), maximum + 1)
    if len(raw) > maximum or not stream.eof or stream.unused_data or stream.unconsumed_tail:
        raise ValueError
    return raw


def from_wire(raw: object) -> dict[str, Picture]:
    """Accept only usable public drawings. A missing one leaves the plan."""
    result: dict[str, Picture] = {}
    if not isinstance(raw, dict):
        return result
    left = ALBUM_BYTES
    header = raw.get('$')
    table = _colours(header)
    keyed = isinstance(header, dict) and 'keyed' in header
    for name, value in raw.items():
        if not isinstance(name, str) or not isinstance(value, dict):
            continue
        if keyed and 'indexed' in value:
            if not table or 'id' in value or 'schema' in value or 'scan' not in value:
                continue
            schema = header['keyed']
        else:
            if value.get("id") != name:
                continue
            schema = value.get("schema")
        if type(schema) is not int or schema != CONTENT_SCHEMA:
            continue
        try:
            if "scan" in value:
                if "rows" in value or "small" in value:
                    continue
                group = _scan(value["scan"], left)
                left -= len(group)
                main, small = group.decode("ascii").split("\n\n")
                rows = tuple(main.split("\n"))
                compact = tuple(small.split("\n")) if small else ()
            else:  # Older experimental servers supply plain rows.
                rows, compact = _array(value.get("rows")), _array(value.get("small", ()))
            if 'indexed' in value:
                if 'inks' in value or 'night' in value:
                    continue
                main_inks, dark_inks = _entry(value['indexed'], str, str)
                inks, night = _indexed(main_inks, table), _indexed(dark_inks, table)
            else:
                inks, night = _inks(value.get("inks")), _inks(value.get("night", {}))
            item = Picture(name, inks, rows, compact, night,
                           _labels(value.get("lettering", ())), _labels(value.get("small_lettering", ())),
                           _array(value.get("foreground", ())), value.get("cutout", ""), schema)
        except (ValueError, zlib.error):
            continue
        if (all(isinstance(row, str) for row in item.rows + item.small)
                and isinstance(item.cutout, str)
                and all(type(x) is int for x in item.foreground)
                and not problems_with(item)):
            result[name] = item
    return result
