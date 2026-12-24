"""Width-safe cells and lazy terminal diffs (terminal UI §6)."""

import re
import unicodedata
from collections.abc import Iterator
from itertools import compress, pairwise
from operator import ne
from typing import NamedTuple

from karst41.door.palette import Color, Style


# Terminal UI §6. The frame, common map marks and bearings are all
# one column in the door's width table. No combining or wide characters.
_NARROW = re.compile(r"[\x20-\x7e\u2500-\u259f\u2190-\u2199☺♦π§·»√]+")
_BLOCKS = (" ", "▀", "▄", "█")


def clean_text(text: str) -> str:
    if not text or text.isprintable():
        return text
    # Drop escape strings as units, not just their leading control byte.
    text = re.sub(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\|$)", "", text)
    text = re.sub(r"\x1b[P^_].*?(?:\x1b\\|$)", "", text, flags=re.DOTALL)
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text)
    text = re.sub(r"\x1b(?:[ -/]*[@-~]|.*$)", "", text)
    return "".join(ch for ch in text if not unicodedata.category(ch).startswith("C"))


def cell_width(ch: str) -> int:
    code = ord(ch)
    if code < 127 or 0x2500 <= code <= 0x259F:
        return 1
    if unicodedata.combining(ch) or unicodedata.category(ch) in ("Mn", "Me"):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def display_width(text: str) -> int:
    text = clean_text(text)
    return len(text) if text.isascii() or _NARROW.fullmatch(text) else sum(cell_width(ch) for ch in text)


def truncate(text: str, width: int, ellipsis: bool = True) -> str:
    text = clean_text(text)
    if display_width(text) <= width:
        return text
    suffix = "." * min(3, max(0, width)) if ellipsis else ""
    budget = max(0, width - len(suffix))
    result = ""
    used = 0
    for ch in text:
        size = cell_width(ch)
        if used + size > budget:
            break
        if size or result:
            result += ch
        used += size
    return result + suffix


# Terminal UI §6. A skyline can have hundreds of transitions between
# a handful of colours. Keep small writes on the ordinary path.
GROUP_THRESHOLD = 8 * 1024
MAX_TRANSITIONS = 2048  # Per door. Only pairs of immutable styles and their SGR bytes.
Span = tuple[Style, int, int, bytes]


def _by_ink(spans: list[Span]) -> bytearray:
    """Same disjoint writes, in batches sharing a background, then a pen.

    Each span is already clipped, includes its own combining marks and
    owns both halves of any wide glyph. Only the order changes. Keep
    the last span last so that the cursor and SGR state agree too.
    """
    last, x_end, y_end, tail = spans.pop()
    bands: dict[Color, dict[Style, bytearray]] = {}
    for pen, x, y, glyphs in spans:
        line = bands.setdefault(pen.bg, {}).setdefault(pen, bytearray())
        line.extend(f"\x1b[{y + 1};{x + 1}H".encode("ascii"))
        line.extend(glyphs)

    # Keep one ink across the seam between two backgrounds when
    # possible. A band entered on a particular pen keeps that pen
    # first. The cursor is still explicit on every disjoint span.
    order = [list(band) for band in bands.values()]
    joined = False
    for band, following in pairwise(order):
        starts = {(p.fg, p.tier, p.attrs): i for i, p in enumerate(following)}
        keep = joined and len(band) > 1
        joined = False
        for i, p in enumerate(band):
            if keep and i == 0:
                continue
            j = starts.get((p.fg, p.tier, p.attrs))
            if j is not None:
                band[i], band[-1] = band[-1], p
                following[j], following[0] = following[0], following[j]
                joined = True
                break

    output = bytearray()
    active: Style | None = None
    for band in order:
        for pen in band:
            output.extend(pen.after(active))
            output.extend(bands[pen.bg][pen])
            active = pen
    output.extend(f"\x1b[{y_end + 1};{x_end + 1}H".encode("ascii"))
    output.extend(last.after(active))
    output.extend(tail)
    return output


class Cell(NamedTuple):
    """Fixed pair. Tuple comparisons can skip unchanged cells in C."""
    glyph: str = " "
    style: Style = Style()


def _runs(row: list[Cell], old: list[Cell] | None,
          limit: int) -> Iterator[tuple[int, int, Style, bytes]]:
    """Only changed columns, in contiguous runs of the same colour.

    Each wide lead owns the following empty continuation, even if
    that half of the glyph hasn't changed. The combining marks are
    part of the lead's text.
    """
    columns = range(limit)
    changed = columns if old is None else compress(columns, map(ne, row, old))
    start = end = 0
    pen: Style | None = None
    run: list[str] = []
    for x in changed:
        cell = row[x]
        if not cell.glyph:
            continue
        if x != end or (cell.style is not pen and cell.style != pen):
            if pen is not None:
                yield start, end, pen, "".join(run).encode("utf-8")
            start, pen, run = x, cell.style, []
        run.append(cell.glyph)
        end = x + 1
        if end < limit and not row[end].glyph:
            end += 1
    if pen is not None:
        yield start, end, pen, "".join(run).encode("utf-8")


class CellBuffer:
    def __init__(self, width: int, height: int, style: Style = Style(), *, group_ink: bool = False) -> None:
        if width < 1 or height < 1:
            raise ValueError("terminal dimensions must be positive")
        self.width, self.height = width, height
        empty = Cell(style=style)
        self.cells = [[empty] * width for _ in range(height)]
        # Mostly the same floor, masonry and rule strokes. The cells
        # are immutable. Never retain a previous frame or a chat log.
        self._single: dict[tuple[str, Style], Cell] = {}
        self.group_ink = group_ink
        self._transitions: dict[tuple[Style | None, Style], bytes] = {}

    def _clear_glyph(self, x: int, y: int) -> None:
        row = self.cells[y]
        if row[x].glyph == "" and x > 0:
            row[x - 1] = Cell(style=row[x - 1].style)
        elif x + 1 < self.width and row[x + 1].glyph == "":
            row[x + 1] = Cell(style=row[x + 1].style)
        if row[x].glyph != " ":
            row[x] = Cell(style=row[x].style)

    def fill(self, x: int, y: int, width: int, height: int, style: Style = Style()) -> None:
        empty = Cell(style=style)
        for row_index in range(max(0, y), min(self.height, y + height)):
            left = max(0, x)
            right = min(self.width - (row_index == self.height - 1), x + width)
            if left >= right:
                continue
            if self.cells[row_index][left].glyph == "":
                self._clear_glyph(left, row_index)
            if right < self.width and self.cells[row_index][right].glyph == "":
                self._clear_glyph(right, row_index)
            self.cells[row_index][left:right] = [empty] * (right - left)

    def overlay(self, x: int, y: int, cell: Cell) -> None:
        """One opaque or pre-blended block. Never overwrite lettering."""
        if (0 <= y < self.height and 0 <= x < self.width - (y == self.height - 1)
                and cell.glyph in _BLOCKS and self.cells[y][x].glyph in _BLOCKS):
            self.cells[y][x] = cell

    def put(self, x: int, y: int, text: str, style: Style = Style()) -> None:
        if not 0 <= y < self.height:
            return
        limit = self.width - (y == self.height - 1)
        text = clean_text(text)
        if len(text) == 1 and cell_width(text) == 1:
            if 0 <= x < limit:
                row = self.cells[y]
                if not row[x].glyph or x + 1 < self.width and not row[x + 1].glyph:
                    self._clear_glyph(x, y)
                key = text, style
                cell = self._single.get(key)
                if cell is None:
                    cell = self._single[key] = Cell(text, style)
                row[x] = cell
            return
        if text.isascii() or _NARROW.fullmatch(text):
            left, right = max(0, x), min(limit, x + len(text))
            if left < right:
                if self.cells[y][left].glyph == "":
                    self._clear_glyph(left, y)
                if right < self.width and self.cells[y][right].glyph == "":
                    self._clear_glyph(right, y)
                run = text[left - x:right - x]
                if run.count(run[0]) == len(run):
                    self.cells[y][left:right] = [Cell(run[0], style)] * len(run)
                elif len(run) >= 8 and run[1:-1].count(run[1]) == len(run) - 2:
                    # Common frame lines with distinct left and right joints.
                    line = [Cell(run[1], style)] * len(run)
                    line[0], line[-1] = Cell(run[0], style), Cell(run[-1], style)
                    self.cells[y][left:right] = line
                else:
                    self.cells[y][left:right] = [Cell(ch, style) for ch in run]
            return
        for ch in text:
            size = cell_width(ch)
            if size == 0:
                previous = x - 1
                if 0 <= previous < limit:
                    if self.cells[y][previous].glyph == "":
                        previous -= 1
                    old = self.cells[y][previous]
                    if old.glyph.strip() and len(old.glyph) < 32:
                        self.cells[y][previous] = Cell(old.glyph + ch, old.style)
                continue
            if x + size > limit:
                break
            if x >= 0:
                self._clear_glyph(x, y)
                if size == 2:
                    self._clear_glyph(x + 1, y)
                self.cells[y][x] = Cell(ch, style)
                if size == 2:
                    self.cells[y][x + 1] = Cell("", style)
            x += size

    def copy_from(self, source: "CellBuffer", x: int, y: int, width: int, height: int) -> None:
        """Copy already width-checked cells at the same screen coordinates.

        Cells are immutable. This lets a cached terrain layer be reused
        without re-measuring its strings or sharing mutable row lists.
        Cropped wide glyphs become blanks, and the last terminal cell is
        still excluded, exactly as in put/fill.
        """
        if (source.width, source.height) != (self.width, self.height):
            raise ValueError('cell-buffer copy requires matching dimensions')
        if source is self:
            return
        for row_index in range(max(0, y), min(self.height, y + height)):
            left, right = max(0, x), min(self.width - (row_index == self.height - 1), x + width)
            if left >= right:
                continue
            if self.cells[row_index][left].glyph == '':
                self._clear_glyph(left, row_index)
            if right < self.width and self.cells[row_index][right].glyph == '':
                self._clear_glyph(right, row_index)
            cells = source.cells[row_index][left:right]
            if cells[0].glyph == '':
                cells[0] = Cell(style=cells[0].style)
            if right < source.width and source.cells[row_index][right].glyph == '':
                cells[-1] = Cell(style=cells[-1].style)
            self.cells[row_index][left:right] = cells

    def blit(self, source: "CellBuffer", sx: int, sy: int, x: int, y: int, width: int, height: int) -> None:
        """Translate a rectangle of measured cells. Clip both halves of a wide glyph together."""
        start = max(0, -sx, -x)
        for offset in range(max(0, -sy, -y), min(height, source.height - sy, self.height - y)):
            row = self.cells[y + offset]
            line = source.cells[sy + offset]
            end = min(width, self.width - x - (y + offset == self.height - 1), source.width - sx)
            if start >= end:
                continue
            left, right = x + start, x + end
            if row[left].glyph == "":
                self._clear_glyph(left, y + offset)
            if right < self.width and row[right].glyph == "":
                self._clear_glyph(right, y + offset)
            cells = line[sx + start:sx + end]
            if cells[0].glyph == "":
                cells[0] = Cell(style=cells[0].style)
            if sx + end < source.width and line[sx + end].glyph == "":
                cells[-1] = Cell(style=cells[-1].style)
            row[left:right] = cells

    def diff(self, previous: "CellBuffer | None") -> bytes:
        if previous is not None and (previous.width, previous.height) != (self.width, self.height):
            previous = None
        output = bytearray()
        cursor: tuple[int, int] | None = None
        active: Style | None = None
        # Repeated metalwork and masonry use the same pairs every step.
        # Never remember a cursor, the active pen, or the previous buffer.
        transitions = previous._transitions.copy() if previous and self.group_ink else {}
        spans: list[Span] = []
        for y, row in enumerate(self.cells):
            old_row = previous.cells[y] if previous is not None else None
            # Cached terrain shares immutable cells. List equality skips
            # identical cells in C, including whole unchanged screen rows.
            if old_row is not None and row == old_row:
                continue
            limit = self.width - (y == self.height - 1)
            for x, end, style, encoded in _runs(row, old_row, limit):
                if cursor != (x, y):
                    output.extend(f"\x1b[{y + 1};{x + 1}H".encode("ascii"))
                if active is not style and active != style:
                    pair = active, style
                    codes = transitions.get(pair)
                    if codes is None:
                        codes = transitions[pair] = style.after(active)
                    output.extend(codes)
                    active = style
                if self.group_ink:
                    spans.append((style, x, y, encoded))
                output.extend(encoded)
                cursor = (end, y)
        if self.group_ink:
            self._transitions = transitions if len(transitions) <= MAX_TRANSITIONS else {}
        if spans and len(output) >= GROUP_THRESHOLD:
            grouped = _by_ink(spans)
            if len(grouped) < len(output):
                return bytes(grouped)
        return bytes(output)

    def full(self) -> bytes:
        return self.diff(None)

    def screen_text(self) -> str:
        return "\n".join("".join(cell.glyph for cell in row) for row in self.cells)
