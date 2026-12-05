"""#334: objective marks on the map, shared by both renderers.

A marked cell keeps its glyph, drawn black on the objective colour
(`objective_mark_fg` on `objective_mark`). A marked cell off the drawn map
gets an arrow on the map's edge, in line with it, bold in the objective
colour. Arrows are the four CP437 ones: the spec's diagonals are not in
CP437, so a cell off both edges points along the axis it is farther off.
Nothing blinks (terminal UI line 552). The caller's own cell is never
restyled: the mark stays distinct from you.

#316 batch 3a, item 2a (presentation lead's spec, technical lead's ruling,
#316 7427834469): a mark may carry the tile's static glyph (`[x, y, "+"]`).
On a cell drawn blank (unseen ground) the mark puts that glyph in the mark
style; anywhere else the drawn glyph stays. Only that one cell is disclosed.
"""

from typing import Any

from karst41.door.cells import CellBuffer
from karst41.door.palette import Style

ARROWS = {(-1, 0): '←', (1, 0): '→', (0, -1): '↑', (0, 1): '↓'}


def mark_tiles(body: dict[str, Any]) -> list[tuple[int, int]]:
    """The tiles the view asks to mark: the objective's, else the errand's."""
    for source in (body.get('objective'), body.get('lesson')):
        if isinstance(source, dict) and source.get('marks'):
            return [(int(t[0]), int(t[1])) for t in source['marks']]
    return []


def mark_glyphs(body: dict[str, Any]) -> dict[tuple[int, int], str]:
    """The static glyph each mark tile carries, if any (2a)."""
    for source in (body.get('objective'), body.get('lesson')):
        if isinstance(source, dict) and source.get('marks'):
            return {(int(t[0]), int(t[1])): str(t[2]) for t in source['marks'] if len(t) > 2 and t[2]}
    return {}


def placements(tiles: list[tuple[int, int]], viewport: dict[str, int], origin: tuple[int, int],
               bounds: tuple[int, int, int, int]) -> list[tuple[int, int, str | None]]:
    """(screen x, screen y, arrow) for each tile: arrow None when the tile is
    on the drawn map, else the edge arrow pointing at it. `bounds` is the
    drawn map's screen rectangle, inclusive: left, top, right, bottom."""
    left, top, right, bottom = bounds
    if right < left or bottom < top:
        return []
    shown: dict[tuple[int, int], str | None] = {}
    for x, y in tiles:
        sx, sy = origin[0] + x - viewport['x'], origin[1] + y - viewport['y']
        in_view = 0 <= x - viewport['x'] < viewport['w'] and 0 <= y - viewport['y'] < viewport['h']
        if in_view and left <= sx <= right and top <= sy <= bottom:
            shown[sx, sy] = None
            continue
        off_x = left - sx if sx < left else sx - right if sx > right else 0
        off_y = top - sy if sy < top else sy - bottom if sy > bottom else 0
        if off_x == off_y == 0:  # Inside the rectangle but outside the view's cells.
            continue
        direction = ((-1 if sx < left else 1), 0) if off_x >= off_y else (0, (-1 if sy < top else 1))
        at = (min(max(sx, left), right), min(max(sy, top), bottom))
        if at not in shown:
            shown[at] = ARROWS[direction]
    return [(sx, sy, arrow) for (sx, sy), arrow in shown.items()]


def draw(buffer: CellBuffer, body: dict[str, Any], origin: tuple[int, int],
         bounds: tuple[int, int, int, int], mark: Style, arrow: Style) -> None:
    tiles = mark_tiles(body)
    if not tiles:
        return
    me = next(((a['x'], a['y']) for a in body.get('actors', ()) if a.get('role') == 'player_self'), None)
    vp = body['viewport']
    self_cell = (origin[0] + me[0] - vp['x'], origin[1] + me[1] - vp['y']) if me else None
    statics = mark_glyphs(body)
    for sx, sy, glyph in placements(tiles, vp, origin, bounds):
        if glyph is None:
            if (sx, sy) != self_cell:
                drawn = buffer.cells[sy][sx].glyph
                static = statics.get((sx - origin[0] + vp['x'], sy - origin[1] + vp['y']))
                buffer.put(sx, sy, static if static and drawn == ' ' else drawn, mark)
        else:
            buffer.put(sx, sy, glyph, arrow)
