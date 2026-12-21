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

# Try the intended mark, then nearby columns from the inside out.
NUDGES = (0, *(n for d in range(1, 10) for n in (-d, d)))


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


def shape(group: str) -> str:
    """A stable fallback for a stranger, even if a crowd fills the frame."""
    if group in ('warden', 'security'):
        return 'figure-guard'
    if group == 'service':
        return 'figure-coat'
    if group in ('caller', 'drone'):
        return 'figure-' + group
    return 'figure-hood'


def foreground(buf: CellBuffer, book: Pictures, scene: str, body: dict[str, Any],
               area: Rect, night: bool) -> None:
    anchors = book.sources[scene].foreground
    if not anchors:
        return
    vp = body['viewport']
    w = vp['w']
    slots = list(anchors[:2 if area.width < 72 else 4])
    # Project the handful of signs using Pictures.draw's centred cut.
    # A sign should neither tattoo a face nor disappear behind a head.
    source = book.sources[scene]
    small = bool(source.small) and area.height < len(source.rows) // 2 - 2
    rows = source.small if small else source.rows
    letters = source.small_lettering if small else source.lettering
    width, height = len(rows[0]), len(rows) // 2
    left = area.x + max(0, area.width-width) // 2 - max(0, width-area.width) // 2
    top = area.y + max(0, area.height-height) // 2 - max(0, height-area.height) // 2
    signs = [(left+x, left+x+len(text), top+y) for x, y, text, *_ in letters
             if left+x < area.right and left+x+len(text) > area.x]
    people = body.get('street', {}).get('people', {})
    focus = (body.get('focus') or {}).get('id')
    me = next((a for a in body['actors'] if a.get('role') == 'player_self'), vp)

    def priority(a: dict[str, Any]) -> tuple[bool, int, bool, int, int]:
        distance = (a['x'] - me['x'])**2 + (a['y'] - me['y'])**2
        return a.get('id') != focus, distance, a.get('class') != 'caller', a['y'], a['x']

    # A cutaway shows a sample of the room. Keep every individual on
    # the plan below, but avoid the same stencil twice in one picture.
    pictured: set[str] = set()
    taken: list[tuple[int, int]] = []
    for actor in sorted(body['actors'], key=priority):
        if not slots:
            break
        if (actor is me or actor.get('relay') or actor.get('stance') in ('down', 'dead', 'jacked')
                or not actor.get('class') or not (vp['x'] <= actor['x'] < vp['x'] + w)
                or not (vp['y'] <= actor['y'] < vp['y'] + vp['h'])):
            continue
        pose = people.get(actor.get('id'), {}).get('figure')
        name = pose if pose in book.sources else shape(actor['class'])
        figure = book.sources.get(name)
        if not figure or not figure.cutout or name in pictured:
            continue
        mask = figure.small if area.height < 10 and figure.small else figure.rows
        brow = area.bottom - len(mask) // 2
        span = len(mask[0])
        across = (actor['x'] - vp['x']) * 100 // max(1, w - 1)
        # Keep the first impression of the room. Gradual parallax as
        # you walk past, with space for a face on either side of a sign.
        shift = max(-3, min(3, (actor['x'] - me['x']) // 3))
        for anchor in sorted(slots, key=lambda a: abs(a - across)):
            preferred = area.x + anchor * (area.width - 1) // 100 + shift
            for offset in NUDGES:
                centre = preferred + offset
                x = centre - span // 2
                if (area.x - 1 <= x and x + span <= area.right + 1
                        and all(x + span <= a or x >= b for a, b in taken)
                        and all(y < brow or y >= area.bottom or x + span <= a or x >= b
                                for a, b, y in signs)):
                    taken.append((x, x + span))
                    pictured.add(name)
                    slots.remove(anchor)
                    silhouette(buf, book, area, name, centre, anchor > 50, night)
                    break
            else:
                continue
            break
