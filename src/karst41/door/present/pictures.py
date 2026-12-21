"""Two-colour block illustrations, composed once per cut in the ordinary cell buffer."""

from collections import OrderedDict
from collections.abc import Mapping

from karst41.picture import DISPLAYS, Picture
from karst41.door.cells import CellBuffer, truncate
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
    return "▀", Style(top, bottom, tier=tier)


def compose(picture: Picture, tier: str, small: bool, night: bool) -> CellBuffer:
    inks = picture.inks | picture.night if night else picture.inks
    colours = {key: colour(value, tier) for key, value in inks.items()}
    rows = picture.small if small else picture.rows
    # Extra row leaves the reserved corner outside the art.
    buf = CellBuffer(len(rows[0]), len(rows) // 2 + 1)
    pairs: dict[tuple[str, str], tuple[str, Style]] = {}
    for y in range(0, len(rows), 2):
        x = 0
        while x < buf.width:
            key = rows[y][x], rows[y+1][x]
            if key not in pairs:
                pairs[key] = pair(colours[key[0]], colours[key[1]], tier)
            glyph, style = pairs[key]
            end = x + 1
            while end < buf.width and rows[y][end] == key[0] and rows[y+1][end] == key[1]:
                end += 1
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


class Pictures:
    """Bounded per-door cache of public art. It contains no caller or view state."""

    def __init__(self, tier: str, sources: Mapping[str, Picture] | None = None) -> None:
        self.tier = tier
        self.sources = sources if sources is not None else {}
        self._cache: OrderedDict[tuple[str, bool, bool], CellBuffer] = OrderedDict()

    def get(self, name: str, height: int, night: bool = False) -> CellBuffer | None:
        pic = self.sources.get(name)
        if not pic or height < 1:
            return None
        small = bool(pic.small) and height < len(pic.rows) // 2 - 2
        key = name, small, bool(pic.night) and night
        if key in self._cache:
            self._cache.move_to_end(key)
        else:
            # At most eight 160 × 40 illustrations per caller (architecture §11).
            if len(self._cache) >= 8:
                self._cache.popitem(last=False)
            self._cache[key] = compose(pic, self.tier, small, night)
        return self._cache[key]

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
             fields: Mapping[str, str] | None = None) -> bool:
        """Center, never stretch. A short window keeps the horizon and clips the edges."""
        card = self.get(name, area.height, night)
        if not card:
            return False
        width, height = min(area.width, card.width), min(area.height, card.height - 1)
        x0, y0 = (card.width - width) // 2, (card.height - 1 - height) // 2
        left, top = area.x + (area.width - width) // 2, area.y + (area.height - height) // 2
        buf.blit(card, x0, y0, left, top, width, height)
        if fields:
            # Write only on the caller's final buffer. Never interpolate a
            # name into a shared card or let it spill over the glass.
            pic = self.sources[name]
            small = bool(pic.small) and area.height < len(pic.rows) // 2 - 2
            for x, y, label, *_ in pic.small_lettering if small else pic.lettering:
                key = label.rstrip()
                if (key in DISPLAYS and fields.get(key) and x0 <= x and x + len(label) <= x0 + width
                        and y0 <= y < y0 + height):
                    buf.put(left+x-x0, top+y-y0, truncate(fields[key], len(label)), card.cells[y][x].style)
        return True
