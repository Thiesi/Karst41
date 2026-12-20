"""A glimpse of the people in front of you, from this view only.

The plan, never the illustration, locates a person precisely. A small
number of foreground positions leave the architecture legible. No figure
is inferred from a spawner, a handle, the time or a previous view.
"""

from typing import Any

from karst41.door.cells import Cell, CellBuffer
from karst41.door.palette import Color
from karst41.door.present.pictures import Pictures, colour, pair
from karst41.layout import Rect


def light(cell: Cell) -> tuple[Color, Color] | None:
    fg, bg = cell.style.fg, cell.style.bg
    if cell.glyph == '▀':
        return fg, bg
    if cell.glyph == '▄':
        return bg, fg
    if cell.glyph == '█':
        return fg, fg
    if cell.glyph == ' ':
        return bg, bg
    return None  # Preserve lettering.


def silhouette(buf: CellBuffer, book: Pictures, area: Rect, name: str, centre: int,
               mirror: bool, night: bool) -> None:
    figure = book.sources.get(name)
    if not figure or not figure.cutout:
        return
    rows = figure.small if area.height < 10 and figure.small else figure.rows
    x0 = centre - len(rows[0]) // 2
    y0 = area.bottom - len(rows) // 2
    inks = figure.inks | figure.night if night else figure.inks
    ink = {k: colour(v, book.tier) for k, v in inks.items() if k != figure.cutout}
    for y in range(max(y0, area.y), area.bottom):
        dy = (y - y0) * 2
        upper, lower = rows[dy], rows[dy + 1]
        for x in range(max(x0, area.x), min(x0 + len(upper), area.right)):
            i = x - x0
            if mirror:
                i = len(upper) - 1 - i
            a, b = ink.get(upper[i]), ink.get(lower[i])
            if a is None and b is None:
                continue
            under = light(buf.cells[y][x])
            if under is None:
                continue
            glyph, style = pair(under[0] if a is None else a, under[1] if b is None else b, book.tier)
            buf.put(x, y, glyph, style)


def shape(actor: dict[str, Any], slot: int) -> str:
    """Only presented class and framing affect appearance, including under cover."""
    group = actor['class']
    if group in ('warden', 'security'):
        return 'figure-guard'
    if group == 'service':
        return ('figure-coat', 'figure-collar', 'figure-smock', 'figure-coat')[slot]
    if group in ('caller', 'drone'):
        return 'figure-' + group
    return ('figure-hood', 'figure-shawl', 'figure-cap', 'figure-hood')[slot]


def foreground(buf: CellBuffer, book: Pictures, scene: str, body: dict[str, Any],
               area: Rect, night: bool) -> None:
    anchors = book.sources[scene].foreground
    if not anchors:
        return
    vp = body['viewport']
    w = vp['w']
    slots = list(enumerate(anchors[:2 if area.width < 72 else 4]))
    for actor in body['actors']:
        if not slots:
            break
        if (actor.get('role') == 'player_self' or actor.get('stance') in ('down', 'dead', 'jacked')
                or not actor.get('class') or not (vp['x'] <= actor['x'] < vp['x'] + w)
                or not (vp['y'] <= actor['y'] < vp['y'] + vp['h'])):
            continue
        across = (actor['x'] - vp['x']) * 100 // max(1, w - 1)
        slot = min(slots, key=lambda a: abs(a[1] - across))
        slots.remove(slot)
        index, anchor = slot
        # A small shift follows actual steps. Never animate an idle population.
        x = area.x + anchor * (area.width - 1) // 100 + (actor['x'] % 5 - 2) // 2
        silhouette(buf, book, area, shape(actor, index), x, anchor > 50, night)
