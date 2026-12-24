"""Two-colour block illustrations, composed once per cut in the ordinary cell buffer."""

from collections import OrderedDict
from collections.abc import Mapping
from typing import NamedTuple

from karst41.picture import DISPLAYS, Picture, from_wire
from karst41.door.cells import Cell, CellBuffer, truncate
from karst41.door.palette import Color, Style
from karst41.layout import Rect


def colour(ink: tuple[int, int, str], tier: str) -> Color:
    ansi, index, rgb = ink
    if tier == "truecolor":
        return int(rgb[1:3], 16), int(rgb[3:5], 16), int(rgb[5:7], 16)
    return ansi if tier == "16" else index


def pair(top: Color, bottom: Color, tier: str) -> tuple[str, Style]:
    """In basic ANSI a bright ink must occupy the foreground."""
    if tier == "16":
        assert isinstance(top, int) and isinstance(bottom, int)
        if top == bottom and top >= 8:
            return "█", Style(top, 0, tier=tier)
        if bottom >= 8:
            return "▄", Style(bottom, top % 8, tier=tier)
    if top == bottom:
        return " ", Style(7, bottom, tier=tier)
    # Turn the block instead of changing the pen for the same two
    # inks. A cutout over unpainted paper can mix RGB and an index.
    if tier != "16" and type(bottom) is type(top) and bottom > top:
        return "▄", Style(bottom, top, tier=tier)
    return "▀", Style(top, bottom, tier=tier)


class StencilRow(NamedTuple):
    solid: tuple[tuple[int, Cell], ...]
    edges: tuple[tuple[int, Color | None, Color | None], ...]


class Stencil(NamedTuple):
    width: int
    rows: tuple[StencilRow, ...]


def _stencil(pic: Picture, tier: str, rows: tuple[str, ...], night: bool) -> Stencil:
    """Pre-mix only opaque pixels. A transparent half still needs the street."""
    inks = pic.inks | pic.night if night else pic.inks
    ink = {k: colour(v, tier) for k, v in inks.items() if k != pic.cutout}
    swatches: dict[tuple[Color, Color], Cell] = {}
    pattern = []
    for y in range(0, len(rows), 2):
        solid, edges = [], []
        for x, (upper, lower) in enumerate(zip(rows[y], rows[y + 1])):
            a, b = ink.get(upper), ink.get(lower)
            if a is None and b is None:
                continue
            if a is None or b is None:
                edges.append((x, a, b))
            else:
                if (a, b) not in swatches:
                    swatches[a, b] = Cell(*pair(a, b, tier))
                solid.append((x, swatches[a, b]))
        pattern.append(StencilRow(tuple(solid), tuple(edges)))
    return Stencil(len(rows[0]), tuple(pattern))


def _shadow(top: int, bottom: int) -> tuple[str, Style]:
    """Two inks fell on ANSI black. Print the midtones as a fine screen.

    The album's indexed claret, slate and smoke separate the warm wall,
    dark cloth and hair even with very little light. Leave true black
    alone. Mixed pairs take less ink than two pixels of the same colour.
    """
    for ink, fg, tone in ((52, 5, "▓"), (235, 4, "▒"), (59, 8, "▓")):
        if ink in (top, bottom):
            return (tone if top == bottom else "░"), Style(fg, 0, tier="16")
    return " ", Style(7, 0, tier="16")


def compose(picture: Picture, tier: str, small: bool, night: bool) -> CellBuffer:
    inks = picture.inks | picture.night if night else picture.inks
    colours = {key: colour(value, tier) for key, value in inks.items()}
    portrait = tier == "16" and picture.id.startswith("face-")
    rows = picture.small if small else picture.rows
    # Extra row leaves the reserved corner outside the art.
    buf = CellBuffer(len(rows[0]), len(rows) // 2 + 1)
    pairs: dict[tuple[str, str], tuple[str, Style]] = {}
    for y in range(0, len(rows), 2):
        x = 0
        while x < buf.width:
            key = rows[y][x], rows[y+1][x]
            if key not in pairs:
                top, bottom = colours[key[0]], colours[key[1]]
                if portrait and top == bottom == 0:
                    pairs[key] = _shadow(inks[key[0]][1], inks[key[1]][1])
                else:
                    pairs[key] = pair(top, bottom, tier)
            glyph, style = pairs[key]
            end = x + 1
            while end < buf.width and rows[y][end] == key[0] and rows[y+1][end] == key[1]:
                end += 1
            if glyph == " " and tier != "16":
                # A flat wash can share the unused foreground with
                # either edge. All lettering is set afterwards.
                if x and buf.cells[y // 2][x - 1].style.bg == style.bg:
                    style = buf.cells[y // 2][x - 1].style
                elif end < buf.width:
                    a, b = colours[rows[y][end]], colours[rows[y+1][end]]
                    if a != b and min(a, b) == style.bg:
                        style = Style(max(a, b), style.bg, tier=tier)
            buf.put(x, y // 2, glyph * (end - x), style)
            x = end
    for x, y, text, fg, bg in picture.small_lettering if small else picture.lettering:
        back = colours[bg]
        if tier == "16" and isinstance(back, int):
            back %= 8
        if text.rstrip() in DISPLAYS:
            text = ' ' * len(text)
        buf.put(x, y, text, Style(colours[fg], back, tier=tier))
    return buf


# Composition guides for the 32 by 34 people in the street album.
# Keep the eye line (12/13), mouth and both outside edges of a three-
# quarter profile. Straight decimation can erase the eyes entirely.
HEADS = (
    ((1, 3, 5, 6, 8, 9, 10, 12, 14, 15, 16, 18, 19, 20, 22, 23, 24, 26, 28, 30),
     (1, 3, 5, 7, 8, 9, 11, 12, 13, 14, 15, 16, 18, 19, 20, 21, 22, 24, 26, 28)),
    ((1, 3, 5, 6, 8, 9, 11, 13, 14, 16, 17, 19, 21, 23, 24, 26, 28, 30),
     (1, 4, 6, 8, 9, 11, 12, 13, 14, 15, 16, 18, 19, 20, 22, 25)),
    ((1, 3, 5, 6, 8, 10, 11, 13, 14, 16, 18, 20, 22, 24, 26, 29),
     (1, 5, 8, 9, 11, 12, 13, 14, 16, 20, 21, 24)),
)


class Pictures:
    """Bounded per-door cache of public art. It contains no caller or view state."""

    def __init__(self, tier: str, sources: Mapping[str, Picture] | None = None) -> None:
        self.tier = tier
        self.sources = sources if sources is not None else {}
        self._cache: OrderedDict[tuple[str, int, bool], CellBuffer] = OrderedDict()
        self._figures: OrderedDict[tuple[str, bool, bool], tuple[Picture, Stencil]] = OrderedDict()
        self._sheet: tuple[Picture, Pictures] | None = None

    def page(self, name: str, packet: object) -> "Pictures":
        """Compose at most one local illustration. Never add it to the welcome."""
        if name and packet:
            picture = from_wire(packet).get(name)
            if picture is not None:
                if self._sheet is None or self._sheet[0] != picture:
                    self._sheet = picture, Pictures(self.tier, {name: picture})
                return self._sheet[1]
        return self

    def stencil(self, name: str, height: int, night: bool) -> Stencil | None:
        pic = self.sources.get(name)
        if not pic or not pic.cutout:
            return None
        small = bool(pic.small) and height < 10
        key = pic.id, small, bool(pic.night) and night
        cached = self._figures.get(key)
        if cached and cached[0] is pic:
            self._figures.move_to_end(key)
            return cached[1]
        rows = pic.small if small else pic.rows
        stencil = _stencil(pic, self.tier, rows, night)
        # Keep at most eight small public cutouts, never a blended scene.
        if stencil.width * len(stencil.rows) <= 128:
            self._figures[key] = pic, stencil
            self._figures.move_to_end(key)
            if len(self._figures) > 8:
                self._figures.popitem(last=False)
        return stencil

    def get(self, name: str, height: int, night: bool = False) -> CellBuffer | None:
        pic = self.sources.get(name)
        if not pic or height < 1:
            return None
        small = bool(pic.small) and height < len(pic.rows) // 2 - 2
        return self._get(pic, int(small), bool(pic.night) and night)

    def _get(self, pic: Picture, cut: int, night: bool) -> CellBuffer:
        key = pic.id, cut, night
        if key in self._cache:
            self._cache.move_to_end(key)
        else:
            if cut >= 2:
                cols, lines = HEADS[cut - 2]
                rows = tuple(''.join(pic.rows[y][x] for x in cols) for y in lines)
                pic = Picture(pic.id, pic.inks, rows)
            # At most eight 160 × 40 illustrations per caller (architecture §11).
            if len(self._cache) >= 8:
                self._cache.popitem(last=False)
            self._cache[key] = compose(pic, self.tier, cut == 1, night)
        return self._cache[key]

    def portrait(self, buf: CellBuffer, name: str, area: Rect) -> bool:
        """A street thumbnail. Keep the full drawing for the conversation."""
        pic = self.sources.get(name)
        if not pic or not name.startswith('face-'):
            return False
        if (len(pic.rows), len(pic.rows[0])) != (34, 32) or pic.small or pic.lettering:
            return bool(self.whole(name, area.width, area.height)) and self.draw(buf, name, area)
        for cut, (cols, lines) in enumerate(HEADS, 2):
            w, h = len(cols), len(lines) // 2
            if w <= area.width and h <= area.height:
                card = self._get(pic, cut, False)
                x, y = area.x + (area.width - w) // 2, area.y + (area.height - h) // 2
                buf.blit(card, 0, 0, x, y, w, h)
                return True
        return False

    def whole(self, name: str, width: int, height: int) -> Rect | None:
        """Fit a full plate, including on narrow, tall terminals.

        Return the dimensions that select the corresponding drawing in
        draw(). A vista can lose a little sky. A template cannot.
        """
        for limit in (height, 1):
            art = self.get(name, limit)
            if art and art.width <= width and art.height - 1 <= height:
                return Rect(0, 0, art.width, art.height - 1)
        return None

    def draw(self, buf: CellBuffer, name: str, area: Rect, night: bool = False, *,
             fields: Mapping[str, str] | None = None, fill_blank: tuple[int, str] | None = None,
             charge: float | None = None) -> bool:
        """Center, never stretch. A short window keeps the horizon and clips the edges."""
        card = self.get(name, area.height, night)
        if not card:
            return False
        width, height = min(area.width, card.width), min(area.height, card.height - 1)
        x0, y0 = (card.width - width) // 2, (card.height - 1 - height) // 2
        left, top = area.x + (area.width - width) // 2, area.y + (area.height - height) // 2
        buf.blit(card, x0, y0, left, top, width, height)
        if charge is not None and not night:
            # Switch cutaways use the second bank of inks for current.
            # Only copy columns inside the lit part of the winding.
            pic = self.sources[name]
            if pic.night and (lit := self.get(name, area.height, True)):
                rows = pic.rows if (card.height - 1)*2 == len(pic.rows) else pic.small
                turns = [i for i, col in enumerate(zip(*rows)) if any(c in pic.night for c in col)]
                if turns:
                    stop = 1 + turns[min(len(turns)-1, int(len(turns)*max(0., charge)))]
                    span = min(width, stop - x0)
                    if span > 0:
                        buf.blit(lit, x0, y0, left, top, span, height)
        if fields or fill_blank:
            # Write only on the caller's final buffer. Never interpolate a
            # name into a shared card or let it spill over the glass.
            pic = self.sources[name]
            small = bool(pic.small) and area.height < len(pic.rows) // 2 - 2
            for x, y, label, *_ in pic.small_lettering if small else pic.lettering:
                key = label.rstrip()
                if (key in DISPLAYS and fields and fields.get(key) and x0 <= x and x + len(label) <= x0 + width
                        and y0 <= y < y0 + height):
                    buf.put(left+x-x0, top+y-y0, truncate(fields[key], len(label)), card.cells[y][x].style)
            if fill_blank:
                offset, glyph = fill_blank
                pos = pic.blank(offset, small=small)
                if pos and len(glyph) == 1 and '!' <= glyph <= '~':
                    x, y = pos
                    if x0 <= x < x0 + width and y0 <= y < y0 + height:
                        style = card.cells[y][x].style
                        buf.put(left+x-x0, top+y-y0, glyph, Style(style.fg, style.bg, (4,), self.tier))
        return True
