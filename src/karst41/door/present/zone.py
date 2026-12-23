"""P5 rule drawing and P6 caller-masked places, with shared geometry.

Tiles, memory and the chart decide known ground. Live overlays require
the current view. Optional looks dress that ground; missing looks retain
the P5 tile drawing. Geometry and focus remain their shared contracts.
"""

import json
from collections.abc import Iterable
from dataclasses import replace
from itertools import compress
from operator import ne
from typing import Any

from karst41.door.cells import CellBuffer, clean_text, display_width, truncate
from karst41.door.chrome import here_label, objective_rows, panel_names, word_prefix
from karst41.door import marks
from karst41.door.layout import Layout
from karst41.door.palette import Style
from karst41.door.present import chrome, records, street
from karst41.door.present.street import lease_row
from karst41.door.present.places import for_frame
from karst41.door.present.paint import Paint
from karst41.layout import Rect
from karst41.place import CHARTED_GROUND

# Things you can use: one fixed shape and one colour family per kind.
THINGS = {"terminal": ("§", "thing_terminal"), "descent_console": ("§", "thing_terminal"),
          "vendor": ("$", "thing_vendor"), "bank": ("$", "thing_vendor"), "hardware": ("■", "thing_hardware"),
          "door": ("+", "thing_door"), "apartment_door": ("+", "thing_door"), "gate": ("+", "thing_door"),
          "shutter": ("+", "thing_door"), "relay": ("Ω", "thing_terminal"), "light": ("☼", "thing_light"),
          "vat": ("Θ", "thing_vat"), "cache": ("*", "thing_vendor"), "fixture": ("π", "thing_vendor"),
          "beacon": ("♦", "player_crew"),
          "exit": ("»", "thing_exit"), "hazard": ("‼", "thing_hazard")}
TILE_ROLES = {"wall": "wall", "door": "thing_door", "locked-door": "thing_door", "terminal": "thing_terminal",
              "relay": "thing_terminal", "exit": "thing_exit", "hazard": "thing_hazard", "vendor": "thing_vendor",
              "vat": "thing_vat", "light": "thing_light", "hardware": "thing_hardware",
              "cover-1": "thing_cover", "cover-2": "thing_cover", "cover-3": "thing_cover"}
TAGS = {"!": "hostile", "~": "neutral", "+": "ally"}
OPAQUE = frozenset(('wall', 'locked-door'))  # Shipped opaque rule-tile classes; tested against content.


def _beside(ids: list[list[str]], x: int, y: int, wanted: frozenset[str]) -> bool:
    """Four disclosed neighbours, without repeated memory/legend resolution."""
    return (x > 0 and ids[y][x - 1] in wanted
            or x + 1 < len(ids[y]) and ids[y][x + 1] in wanted
            or y > 0 and x < len(ids[y - 1]) and ids[y - 1][x] in wanted
            or y + 1 < len(ids) and x < len(ids[y + 1]) and ids[y + 1][x] in wanted)


def origin(body: dict[str, Any], layout: Layout) -> tuple[int, int]:
    """Centre fitting axes once; keep the server's crop on larger axes.

    UI section 2: the server camera already owns the four-tile scroll
    margin and edge clamps. A fitting zone stays still while you walk.
    Every map layer shares this translation; disclosure stays unchanged.
    """
    area, vp = layout.viewport, body['viewport']
    return (area.x + max(0, (area.width - vp['w']) // 2),
            area.y + max(0, (area.height - vp['h']) // 2))


def _indices(current: tuple[tuple[int, ...], ...], count: int, *,
             saved: list[int] | None = None, old: tuple[tuple[int, ...], ...] = ()) -> list[int]:
    """Resolve the same three sources as a fresh draw, only where changed."""
    row, recall, chart = current
    columns = range(len(row))
    selected: Iterable[int]
    if saved is not None and all(len(a) == len(b) for a, b in zip(old, current, strict=True)):
        resolved = saved.copy()
        changed: set[int] = set()
        for a, b in zip(old, current, strict=True):
            if a != b:
                changed.update(compress(columns, map(ne, a, b)))
        selected = changed
    else:
        resolved = [-1] * len(row)
        selected = columns
    for x in selected:
        value = row[x]
        index = (recall[x] if value == -2 and x < len(recall) and recall[x] >= 0 else
                 chart[x] if value < 0 and x < len(chart) else value)
        resolved[x] = index if 0 <= index < count or index == CHARTED_GROUND else -1
    return resolved


def terrain(buffer: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint,
            draw_origin: tuple[int, int] | None = None, *, pitch: int = 1) -> None:
    """Draw known terrain, optional dressing and currently visible warnings."""
    area, vp = layout.viewport, body['viewport']
    ox, oy = draw_origin if draw_origin is not None else origin(body, layout)
    grid, memory, legend = body['tiles'], body.get('remembered', []), body['legend']
    charted = body.get('charted', [])
    places = for_frame(paint, body)
    target = buffer
    hazards = frozenset(tuple(tile) for hazard in body.get('hazards', []) for tile in hazard.get('tiles', []))
    changed_rows: set[int] | None = None
    reuse_topology = False
    # Keep value snapshots. Protocol bodies may reuse or mutate lists.
    rows = tuple((tuple(row), tuple(memory[y]) if y < len(memory) else (),
                  tuple(charted[y]) if y < len(charted) else ())
                 for y, row in enumerate(grid))
    if places:
        geometry = (buffer.width, buffer.height, ox, oy, pitch, area.x, area.y, area.width, area.height,
                    vp['x'], vp['y'], vp['w'], vp['h'])
        if places.terrain_geometry != geometry:
            places.terrain_buffer = CellBuffer(buffer.width, buffer.height, paint.palette.style())
            places.terrain_states.clear()
            places.terrain_rows = ()
            places.terrain_indices.clear()
            places.terrain_ids.clear()
            places.terrain_geometry = geometry
        target = places.terrain_buffer
        # Each wall or roof edge depends on its two neighbouring rows.
        legend_key = json.dumps(legend, sort_keys=True, separators=(',', ':'))
        if places.terrain_legend != legend_key:
            places.terrain_states.clear()
            places.cells.clear()
        elif len(places.terrain_rows) == len(rows):
            reuse_topology = True
            if places.terrain_hazards == hazards:
                changed_rows = {near for y, row in enumerate(rows)
                                if row != places.terrain_rows[y] for near in (y-1, y, y+1)}
        if changed_rows == set():
            buffer.copy_from(target, area.x, area.y, area.width, area.height)
            return

    # Resolve memory/legend indices once. The trial repeated this for every
    # neighbour and dimmed the same style for every remembered floor cell.
    # Visibility often changes while disclosed tile classes stay the same.
    # Reuse their topology; never keep a tile after its disclosed index changes.
    resolved, ids = [], []
    topology_rows: set[int] = set()
    for y, row in enumerate(grid):
        if reuse_topology and rows[y] == places.terrain_rows[y]:
            resolved.append(places.terrain_indices[y])
            ids.append(places.terrain_ids[y])
            continue
        if reuse_topology:
            indices = _indices(rows[y], len(legend), saved=places.terrain_indices[y],
                               old=places.terrain_rows[y])
        else:
            indices = _indices(rows[y], len(legend))
        resolved.append(indices)
        if reuse_topology and indices == places.terrain_indices[y]:
            ids.append(places.terrain_ids[y])
        else:
            ids.append([legend[index]['id'] if index >= 0 else '' for index in indices])
            topology_rows.update((y-1, y, y+1))
    opaque = frozenset(entry['id'] for entry in legend if entry.get('wall', entry['id'] in OPAQUE))
    open_tiles = frozenset(entry['id'] for entry in legend if entry['id'] not in opaque)
    if places:
        if not reuse_topology or topology_rows:
            near_walls = {(x + dx, y + dy) for y, row in enumerate(ids) for x, tile in enumerate(row)
                          if tile in opaque for dx, dy in ((-1,0),(1,0),(0,-1),(0,1))}
            roofs = {at for at in places.terrain_roofs if reuse_topology and at[1] not in topology_rows}
            roofs.update((x,y) for y, row in enumerate(resolved) if not reuse_topology or y in topology_rows
                         for x, index in enumerate(row) if index >= 0
                         and legend[index].get('wall', legend[index]['id'] == 'wall')
                         and not _beside(ids, x, y, open_tiles))
        else:
            near_walls, roofs = places.terrain_near_walls, places.terrain_roofs
    else:
        near_walls, roofs = set(), set()
    same_warnings = reuse_topology and places.terrain_hazards == hazards
    styles: dict[tuple[int, bool, bool], tuple[str, Style]] = {}

    for y, row in enumerate(grid[:vp['h']]):
        if changed_rows is not None and y not in changed_rows:
            continue
        if not area.y <= oy + y < area.bottom:
            continue
        if same_warnings and y not in topology_rows:
            # When the disclosed ground and its neighbours agree, only
            # crossing the sight edge can change the cell. Skip unchanged
            # rows and look for the edge before doing any screen arithmetic.
            old = places.terrain_rows[y][0]
            if rows[y][0] == old:
                continue
            columns = (x for x, (a, b) in enumerate(zip(old, row[:vp['w']])) if (a < 0) != (b < 0))
        else:
            columns = range(min(len(row), vp['w']))
        for x in columns:
            sx = ox + x * pitch
            if not area.x <= sx < area.right:
                continue
            value, index = row[x], resolved[y][x]
            beside_wall = (x,y) in near_walls if places else False
            roof = ((x,y) in roofs if places else index >= 0
                    and legend[index].get('wall', legend[index]['id'] == 'wall')
                    and not _beside(ids, x, y, open_tiles))
            warned = value >= 0 and (vp['x'] + x, vp['y'] + y) in hazards
            if places:
                state = index, roof, value < 0, warned, beside_wall
                if places.terrain_states.get((x,y)) == state:
                    continue
                places.terrain_states[x,y] = state
            if index < 0 and index != CHARTED_GROUND:
                if places:
                    # #318 far sign: the server sent only the lettering, so
                    # it is drawn as text on black, never a wall.
                    sign = places.signs.get((vp['x'] + x, vp['y'] + y))
                    if sign is not None:
                        ink = paint(sign[1], 'ground_black')
                        target.put(sx, oy+y, sign[0].ljust(pitch), ink if places.illustrated else paint.known(ink))
                    elif awning := places.canopies.get((vp['x'] + x, vp['y'] + y)):
                        target.put(sx, oy+y, awning.glyph * pitch, awning.style)
                    else:
                        target.put(sx, oy+y, ' ' * pitch, paint.palette.style())
                continue
            # Ground-only carries no tile class or rule shape. It also makes
            # no claim about passability for the neighbouring roof test.
            entry = ({'id': ':charted-ground', 'plain': True, 'ground_only': True}
                     if index == CHARTED_GROUND else legend[index])
            if places:
                glyph, style = places.cell(paint, entry, (vp['x'] + x, vp['y'] + y),
                                           roof=roof, beside_wall=beside_wall, live=value >= 0)
            else:
                key = index, roof, value < 0
                if key not in styles:
                    glyph, style = cell(paint, {'id':'floor'} if index == CHARTED_GROUND else entry, roof=roof)
                    styles[key] = glyph, paint.known(style) if value < 0 else style
                glyph, style = styles[key]
            if warned:
                style = paint('thing_hazard', 'hazard_warn', bold=True, reverse=paint.tier == '16')
            elif value < 0:
                if (paint.tier == '16' and glyph == '·' and (vp['x'] + x + vp['y'] + y) % 3
                        and not (beside_wall if places else _beside(ids, x, y, opaque))):
                    glyph = ' '
            if pitch == 2:
                inlay = None
                if (places and places.inlay and not warned and index >= 0 and entry.get('plain')
                        and not entry.get('ground_only')):
                    inlay = places.inlay.get((vp['x'] + x, vp['y'] + y))
                glyph = inlay or glyph + street.extend(glyph)
            target.put(sx, oy + y, glyph, style)
    if places:
        buffer.copy_from(target, area.x, area.y, area.width, area.height)
        places.terrain_rows = rows
        places.terrain_legend = legend_key
        places.terrain_hazards = hazards
        places.terrain_indices, places.terrain_ids = resolved, ids
        places.terrain_roofs, places.terrain_near_walls = roofs, near_walls


def cell(paint: Paint, entry: dict[str, Any], *, roof: bool = False) -> tuple[str, Style]:
    """UI 2.2. P5 uses generic ground; authored place themes belong to P6."""
    tile = entry['id']
    if tile == 'wall':
        return (' ', paint('wall', 'ground_black')) if roof else (
            ('█', paint('wall')) if paint.tier == '16' else (' ', paint('wall', 'wall_face')))
    if tile == 'floor':
        return '·', paint('floor')
    role = TILE_ROLES.get(tile, entry.get('role', 'panel_text'))
    glyph = '≡' if tile == 'locked-door' else entry['glyph']
    return glyph, paint(role, bold=tile not in ('cover-1', 'cover-2', 'cover-3', 'water'))


def people(buffer: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint,
           draw_origin: tuple[int, int] | None = None, *, pitch: int = 1) -> None:
    area, vp = layout.viewport, body['viewport']
    ox, oy = draw_origin if draw_origin is not None else origin(body, layout)
    relation = {n['id']: n.get('relation', '~') for n in body.get('nearby', [])}
    places = for_frame(paint, body)
    target = (body.get('target') or {}).get('id')

    def inside(entry: dict[str, Any]) -> tuple[int, int] | None:
        x, y = entry['x'] - vp['x'], entry['y'] - vp['y']
        if (0 <= x < vp['w'] and 0 <= y < vp['h']
                and area.x <= ox + x * pitch < area.right and area.y <= oy + y < area.bottom):
            return ox + x * pitch, oy + y
        return None

    objects = body.get('objects', [])
    for obj in [o for o in objects if o.get('kind') != 'beacon']:
        at = inside(obj)
        if at is None:
            continue
        glyph, role = THINGS.get(obj.get('kind', ''), (obj.get('glyph', '?'), obj.get('role', 'panel_text')))
        state = obj.get('state', {})
        if obj.get('glyph') == '*' or state.get('dropped_item'):
            glyph, role = '*', 'thing_vendor'
        if state.get('enabled') is False:
            role = 'panel_dim'
        elif obj.get('kind') in ('door', 'apartment_door', 'gate', 'shutter') and state.get('open') is False:
            glyph = '≡'
        theme = places.theme((obj['x'], obj['y'])) if places else None
        buffer.put(*at, glyph, paint.on_theme(role, theme, bold=True) if theme else paint(role, bold=True))
    # Terminal UI 2.2, architecture 5.4 (#265): a way out of a place is drawn
    # `»`. The view lists only cells it already discloses as seen or
    # remembered; the tile and its interaction are unchanged.
    for x, y in body.get('outs', []):
        at = inside({'x': x, 'y': y})
        if at is not None:
            theme = places.theme((x, y)) if places else None
            role = 'thing_exit'
            buffer.put(*at, '»', paint.on_theme(role, theme, bold=True) if theme else paint(role, bold=True))
    for entry in body.get('actors', []):
        at = inside(entry)
        if at is None:
            continue
        self = entry.get('role') == 'player_self'
        glyph = actor_shape(entry)
        jacked = entry.get('jacked', False)
        role = ('paper_light' if self and entry.get('stance') == 'stealth'
                else entry.get('role', 'npc_neutral'))
        style = paint(role, bold=True, reverse=self or relation.get(entry['id']) == '!')
        if jacked:
            style = paint.jacked(paint(role))  # Jacked beats hostile/self: never reverse.
        if places:
            theme = places.theme((entry['x'], entry['y']))
            style = paint.on_theme(role, theme, bold=True, reverse=self or relation.get(entry['id']) == '!', jacked=jacked)
        if (body.get('aim') and not jacked and relation.get(entry['id']) == '!'
                and entry.get('glyph_id') == 'actor-drone'):
            # A hostile tool and a caller's Mule share the same shape.
            style = paint('log_danger', 'ground_black', reverse=True, bold=True)
        if entry['id'] == body.get('_observe'):
            style = paint('paper_light', reverse=True, bold=True)
        if entry['id'] == target:
            if body.get('aim') and not jacked:
                style = paint('log_danger' if relation.get(target) == '!' else 'key_text',
                              reverse=True, bold=True)
            if body.get('aim') and pitch == 2 and at[0] + 1 < area.right:
                buffer.put(at[0] + 1, at[1], '<', paint('panel_strong', bold=True))
            style = Style(style.fg, style.bg, (*style.attrs, 4), style.tier)
        buffer.put(*at, glyph, style)
    occupied = {(a['x'], a['y']) for a in body.get('actors', [])} | {(o['x'], o['y']) for o in objects}
    occupied.update(tuple(tile) for hazard in body.get('hazards', []) for tile in hazard.get('tiles', []))
    for route in body.get('patrol_routes', []):
        for point in route.get('waypoints', []):
            at = inside(point)
            if at is not None and (point['x'], point['y']) not in occupied:
                buffer.put(*at, '°', paint('log_danger'))
    for obj in [o for o in objects if o.get('kind') == 'beacon']:
        if (at := inside(obj)) is not None:
            buffer.put(*at, '♦', paint('player_crew', bold=True))


def objective_marks(buffer: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint,
                    draw_origin: tuple[int, int] | None = None, *, pitch: int = 1) -> None:
    """#334: the objective's marks over everything drawn on the map."""
    area, vp = layout.viewport, body['viewport']
    ox, oy = draw_origin if draw_origin is not None else origin(body, layout)
    bounds = street.Plan(area, (ox, oy), pitch).bounds(vp)
    marks.draw(buffer, body, (ox, oy), bounds, paint('objective_mark_fg', 'objective_mark'),
               paint('objective_mark', bold=True), pitch=pitch)


ACTOR_SHAPES = {'actor-self': '@', 'actor-player': '☺', 'actor-npc': '☻', 'actor-drone': 'τ'}


def actor_shape(entry: dict[str, Any]) -> str:
    """The glyph the map draws for an actor, from its presented facts only."""
    self = entry.get('role') == 'player_self'
    glyph_id = entry.get('glyph_id', 'actor-self' if self else 'actor-drone' if entry.get('class') == 'drone'
                         else 'actor-player' if entry.get('class') == 'caller' else 'actor-npc')
    return ACTOR_SHAPES.get(glyph_id, entry.get('glyph', '?'))


# Terminal UI 10 (S48c3c): a word for every shape the legend can name. The
# words are the first-ten-minutes symbol table's (§6); names come from HERE
# and NEARBY's own sources, so nothing undisclosed can reach the legend.
THING_WORDS = {"vat": "decant vat", "vendor": "desk, table or counter", "bank": "bank counter",
               "terminal": "terminal", "descent_console": "terminal", "relay": "relay", "light": "light",
               "hardware": "street hardware", "cache": "dropped goods", "fixture": "shelf or fixture",
               "beacon": "crew beacon",
               "door": "door inside a place", "apartment_door": "door inside a place", "gate": "gate",
               "shutter": "shutter", "exit": "way out", "hazard": "hazard"}
TILE_WORDS = {"wall": "wall", "door": "door inside a place", "locked-door": "locked door", "exit": "way out",
              "hazard": "hazard", "water": "water"}
LINE_MARKS = '│─└┐┌┘├┤┬┴┼║═╚╗╟↓→↑←'  # One legend entry for the whole painted line.


def screen_legend(body: dict[str, Any]) -> list[tuple[str, str]]:
    """The shapes drawn in this zone frame, nearest the caller first (UI 10).

    Built only from what the frame draws: visible actors under their
    presented NEARBY names, visible objects, drawn tiles (seen, remembered
    or charted) and the place's painted line. A hidden exit, a covered NPC's
    true name or anything out of sight is never in the view, so never here.
    """
    vp, grid, legend = body['viewport'], body.get('tiles', []), body.get('legend', [])
    memory, charted = body.get('remembered', []), body.get('charted', [])
    me = next((a for a in body.get('actors', []) if a.get('role') == 'player_self'), None)
    here = (me['x'], me['y']) if me else (vp['x'] + vp['w'] // 2, vp['y'] + vp['h'] // 2)
    found: dict[tuple[str, str], float] = {}

    def add(glyph: str, word: str, x: int, y: int) -> None:
        distance = max(abs(x - here[0]), abs(y - here[1]))
        if distance < found.get((glyph, word), 1e9):
            found[(glyph, word)] = distance

    if me is not None:
        found[('@', 'you')] = -1
    names = {n['id']: str(n.get('name', '')) for n in body.get('nearby', [])}
    for actor in body.get('actors', []):
        if actor is not me and actor['id'] in names and names[actor['id']]:
            add(actor_shape(actor), names[actor['id']], actor['x'], actor['y'])
    outs = [list(cell) for cell in body.get('outs', [])]
    for obj in body.get('objects', []):
        kind = obj.get('kind', '')
        if [obj['x'], obj['y']] in outs:
            add('»', 'way out', obj['x'], obj['y'])  # The street door is drawn `»`, never `+` (#265).
            continue
        if kind in THING_WORDS:
            glyph = THINGS.get(kind, (obj.get('glyph', '?'), ''))[0]
            if obj.get('state', {}).get('open') is False and kind in ('door', 'gate', 'shutter', 'apartment_door'):
                glyph = '≡'
            add(glyph, THING_WORDS[kind], obj['x'], obj['y'])
    authored = (body.get('looks') or {}).get('names', {})
    covers = {'cover-1': ('░', 'light cover'), 'cover-2': ('▒', 'cover'), 'cover-3': ('▓', 'heavy cover')}
    marks = {(mark['at'][0] + i, mark['at'][1]): ch for mark in (body.get('looks') or {}).get('marks', [])
             if mark.get('role', 'paint') in ('paint', 'guide')
             for i, ch in enumerate(mark.get('text', ''))}
    line_glyphs: set[str] = set()
    line_near = 1e9
    for y, row in enumerate(grid):
        recall = memory[y] if y < len(memory) else []
        chart = charted[y] if y < len(charted) else []
        for x, value in enumerate(row):
            index = (recall[x] if value == -2 and x < len(recall) and recall[x] >= 0 else
                     chart[x] if value < 0 and x < len(chart) else value)
            at = (vp['x'] + x, vp['y'] + y)
            if index == CHARTED_GROUND or 0 <= index < len(legend) and legend[index]['id'] == 'floor':
                if marks.get(at, ' ') in LINE_MARKS:
                    line_glyphs.add(marks[at])
                    line_near = min(line_near, max(abs(at[0] - here[0]), abs(at[1] - here[1])))
                continue
            if not 0 <= index < len(legend):
                continue
            if list(at) in outs:
                add('»', 'way out', *at)  # Drawn `»` (#265), named as drawn.
                continue
            tile = legend[index]['id']
            if tile in covers:
                glyph, word = covers[tile]
                add(glyph, authored.get(tile, word), *at)
            elif tile in TILE_WORDS:
                # A wall is a blank facade cell above 16 colours; the legend
                # shows it as `█` with its word, as the symbol table does.
                glyph = '█' if tile == 'wall' else '≡' if tile == 'locked-door' \
                    else THINGS.get(tile, (legend[index].get('glyph', '?'), ''))[0]
                add(glyph, TILE_WORDS[tile], *at)
    if line_glyphs:
        found[(''.join(g for g in LINE_MARKS if g in line_glyphs), 'painted line')] = line_near
    return [key for key, _ in sorted(found.items(), key=lambda item: (item[1], item[0]))]


def at_hand(body: dict[str, Any]) -> list[str]:
    """#106: P3 focus plus visible adjacent cover only. Never scan objects/exits."""
    names = []
    labels = set()
    for key in ('focus', 'jack_focus'):
        focus = body.get(key)
        if focus and focus.get('label') and focus['label'] not in labels:
            labels.add(focus['label'])
            obj = next((obj for obj in body.get('objects', []) if obj['id'] == focus.get('id')), None)
            actor = next((a for a in body.get('actors', []) if a['id'] == focus.get('id')), None)
            if actor and not obj:
                shape = actor_shape(actor)  # UI 6 (#260): the actor's presented glyph, as the map draws it.
            elif obj:
                shape = THINGS.get(obj.get('kind'), (obj.get('glyph', '■'), ''))[0]
                if obj.get('state', {}).get('open') is False and obj.get('kind') in ('door', 'gate', 'shutter', 'apartment_door'):
                    shape = '≡'
            elif ((detail := body.get('street')) and detail.get('sheet')
                  and detail.get('scene') == focus.get('id')):
                # The illustrated table has no tile glyph. Its action
                # lives with the other keys. Opening a HERE section for
                # it moves the whole list of people and the face below.
                if body.get('_plan_only') or street.tactical(body):
                    names.append(f"E {focus['verb']} {focus['label']}")
                continue
            else:
                shape = '§' if key == 'jack_focus' else '»' if focus.get('id') in body.get('escape', {}).get('routes', []) else '■'
            names.append(shape + ' ' + str(focus['label']))
    me = next((a for a in body.get('actors', []) if a.get('role') == 'player_self'), None)
    if me is None:
        return names
    vp, grid, legend = body['viewport'], body['tiles'], body['legend']
    x, y = me['x'] - vp['x'], me['y'] - vp['y']
    covers = set()
    for cy in range(max(0, y - 1), min(len(grid), y + 2)):
        for cx in range(max(0, x - 1), min(len(grid[cy]), x + 2)):
            value = grid[cy][cx]
            if 0 <= value < len(legend) and legend[value]['id'] in ('cover-1', 'cover-2', 'cover-3'):
                covers.add(legend[value]['id'])
    authored = (body.get('looks') or {}).get('names', {})
    generic = {'cover-1': ('░', 'Light cover'), 'cover-2': ('▒', 'Cover'), 'cover-3': ('▓', 'Heavy cover')}
    names.extend(generic[key][0] + ' ' + authored.get(key, generic[key][1]) for key in sorted(covers))
    return names


TARGET_NAME_CELLS = 16  # Terminal UI 6 (#261): NEARBY and TARGET names.
SPEECH_MARK = '"'  # Terminal UI 2.4 item 5 (#316 batch 3b): a heard talker with news.


def fit_here(text: str, width: int) -> str:
    """A HERE entry, `<shape> <label>`, in `width` cells (terminal UI 6, #261).

    The shape is never cut. The label shows whole, else its last whole word
    keeping a trailing parenthetical (`terminal (Plaza 1)`, which says which
    one you stand at, #114), else that word alone, else a whole-word prefix
    with `...`; never cut inside a word.
    """
    shape, _, label = clean_text(text).partition(' ')
    return shape + ' ' + here_label(label, max(0, width - display_width(shape) - 1))


def speaker_index(body: dict[str, Any], hand: list[str], actors: dict[str, dict[str, Any]],
                  others: list[tuple[dict[str, Any], int]]) -> int | None:
    """One row for the person within reach. Match a public ID and both labels.

    Only on a quiet street, and only if the first HERE row is really
    that person. Keep callers, objects, combat and targeting unchanged.
    """
    focus = body.get('focus') or {}
    key = focus.get('id')
    if not hand or key not in body.get('street', {}).get('people', {}) or key not in actors:
        return None
    if street.tactical(body) or any(o['id'] == key for o in body.get('objects', ())):
        return None
    if hand[0] != actor_shape(actors[key]) + ' ' + str(focus.get('label')):
        return None
    for index, (other, count) in enumerate(others):
        if (count == 1 and other['id'] == key and other.get('name') == focus['label']
                and not other.get('jacked') and other.get('class') != 'caller'):
            return index
    return None


def panel(buffer: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint) -> None:
    """HERE, TARGET, NEARBY, CREW; vitals pinned to the bottom (spec 6.2)."""
    x, w = layout.side.x, layout.side.width
    top, bottom = layout.side.y, layout.side.y + layout.side.height - 1
    me = body["me"]
    wide = layout.height >= 40
    # 2.4 (S48c3c): the chits and lease row shows from the first frame, an
    # unread body included; only the grade slot waits for the record.
    has_sheet = me.get("chits") is not None
    graded = me.get("grade") is not None
    vitals = 5 if has_sheet else 4  # 2.4: no Signatory XP row at either size.
    vy = bottom - vitals + 1
    y = top
    crew = [r for r in body.get('crew', []) if not r.get('self')]
    crew.sort(key=lambda r: not r.get('beacon'))  # UI 2.4.6 first, even at the floor.
    route = (crew[0].get('direction') if crew and crew[0].get('beacon') else '')
    if route in ('here', 'elsewhere'):
        route = ''
    # UI 2: reserve a target and one crew member before optional nearby rows.
    crew_reserve = 3 if crew else 0
    live = bool(body.get('street'))
    target = body.get('target')
    aiming = body.get('aim')
    target_reserve = 4 if target else 0 if live else 2
    if target and aiming and target.get('warning'):
        target_reserve += 1
    limit = vy - 1 - crew_reserve - target_reserve
    active = False

    def line(text: str, role: str = "panel_text", indent: int = 1, *, bold: bool = False) -> None:
        nonlocal y
        if active and y < limit:
            buffer.put(x + indent, y, truncate(text, w - indent), paint(role, bold=bold))
            y += 1

    def section(label: str, role: str = "panel_label") -> None:
        nonlocal y, active
        active = y < limit - 1
        if active:
            chrome.rule(buffer, layout, paint, y, label, role)
            y += 1

    for hazard in body.get("hazards", [])[:1]:
        section("DANGER", "log_danger")
        line(f"‼ warning {hazard.get('warning', 0):.1f}s", "log_danger", bold=True)
        line("out: " + ", ".join(hazard.get("escape", [])) if hazard.get("escape") else "move off the marked ground", "panel_text")
    street_data = body.get("street", {})
    if direction := street_data.get("direction"):
        section(direction[0], "log_place")
        for i, words in enumerate(direction[1:]):
            line(words, "key_text" if not i else "panel_text", bold=not i)
        if strip := street_data.get('grip'):
            latest = 'HIT' if strip[-1] == 'H' else 'MISS'
            line(records.perforations(strip) + '  ' + latest, 'paper_light')
        elif strip := street_data.get('range_copy'):
            line('PAPER  ' + records.perforations(strip), 'paper_light', bold=True)
            line('■ hit   │ miss', 'panel_label')
        if card := street_data.get("held"):
            line(card + " card", "log_reward")
    services = body.get('timetable')
    if services and (body.get('boarding') or not street.tactical(body)):
        section("BOARDING" if body.get('boarding') else "NEXT TRAMS", "log_place")
        for service in (services[:1] if body.get('boarding') else services):
            seconds = str(service["seconds"]) + 's'
            stop = str(service["stop"])
            prefix = service["gate"] + ' ' if service.get('gate') else ''
            # Keep one line even when 9 seconds becomes 89. Use the
            # same short form as the sign, never abbreviate mid-word.
            if service.get('short') and display_width(prefix + stop) + 5 > w:
                stop = service['short']
            if display_width(prefix + stop) + len(seconds) + 2 > w:
                line(prefix + stop, "panel_strong")
                line(("held  " if service.get("held") else "") + seconds, "log_place")
            else:
                space = w - 1 - len(seconds) - display_width(prefix + stop)
                line(prefix + stop + ' ' * space + seconds, "log_place", bold=service['seconds'] <= 10)
                if service.get("held"):
                    line("  signal hold", "panel_label")
    plans = [str(plan["summary"]) for plan in (body.get("event") or {}).get("plans", [])]
    objective = body.get("objective")
    in_panel = objective and layout.wide and not street.job_line(body, layout)
    if plans or in_panel:
        section("NOW")
        for text in plans[:2]:
            line(text, "log_place")
        if in_panel:
            # #334: what, where and which way, wrapped at whole words.
            roles = {"label": "panel_strong", "where": "panel_text", "route": "panel_text",
                     "window": "panel_label", "way": "panel_label"}
            for text, part in objective_rows(objective, w - 1):
                line(text, roles[part])
    # UI 6 (#260): HERE's, TARGET's and the drawn NEARBY rows' names are
    # fitted together once all are known, so a short form never collides.
    names: list[tuple[int, int, str, int, Style, str]] = []  # x, y, name, budget, style, kind
    nearby = body.get("nearby", [])
    stealth_key = me.get('stealth_key')
    actors = {a['id']: a for a in body.get('actors', [])} if nearby or stealth_key else {}
    here = next((a for a in actors.values() if a.get('role') == 'player_self'), None)
    others = street.passers(body) if nearby else []
    suffixes: dict[int, str] = {}
    # Staff bearings can use the spare cell before the frame. Reserve
    # the glyph, its two gutters and the two cells for the relation.
    offsets = street.namesakes(body, others, actors, here, w - 5)

    def neighbour(entry: dict[str, Any], count: int) -> None:
        nonlocal y
        actor = actors.get(entry['id'], {})
        glyph = actor_shape(actor) if actor else '☻'
        hostile = entry.get("relation") == "!"
        jacked = entry.get('jacked', False)
        style = paint(entry.get('role', 'npc_neutral'), bold=True, reverse=hostile and not jacked)
        if aiming and hostile and actor.get('glyph_id') == 'actor-drone':
            style = paint('log_danger', 'ground_black', reverse=True, bold=True)
        if jacked:
            style = paint.jacked(paint(entry.get('role', 'npc_neutral')))
        buffer.put(x + 1, y, glyph, style)
        if count > 1:
            buffer.put(x, y, str(count), paint('key_text', bold=True))
        if entry['id'] == body.get('_observe'):
            buffer.put(x + 2, y, '>', paint('paper_light', bold=True))
        if aiming and target and entry['id'] == target.get('id'):
            buffer.put(x + 2, y, '>', paint('key_text', bold=True))
        if entry.get('speech'):
            # Terminal UI 2.4 item 5 (#316 batch 3b): news, in the gutter left of the shape.
            buffer.put(x, y, SPEECH_MARK, paint('log_speech'))
        relation = entry.get('relation', '~')
        relation = relation if relation in TAGS else '~'
        suffix = (' jacked' if jacked else '') + ' ' + relation
        if (aiming and hostile and here and not jacked and actor.get('glyph_id') == 'actor-drone'):
            # Only a vector between two public cells. Neither the
            # machine's serial nor its state belongs in this list.
            dx, dy = actor['x'] - here['x'], actor['y'] - here['y']
            vector = street.bearing(dx, dy)
            if display_width(vector) <= 8:
                suffix = '  ' + vector + suffix
        elif entry['id'] in offsets:
            suffix = offsets[entry['id']] + suffix
        budget = w - (3 if entry['id'] in offsets else 4) - display_width(suffix)
        names.append((x + 3, y, str(entry.get('name', 'Someone')), budget,
                      paint("log_danger" if hostile else "panel_text"), "name"))
        suffixes[y] = suffix
        y += 1

    hand = at_hand(body)
    # #211: a focus may author its own panel form, used when its label doesn't fit.
    shorts = {clean_text(str(focus['label'])): clean_text(str(focus['short']))
              for focus in (body.get('focus'), body.get('jack_focus')) if focus and focus.get('short')}
    if hand:
        section("HERE")
        index = speaker_index(body, hand, actors, others)
        if active and y < limit and index is not None:
            neighbour(*others.pop(index))
            hand = hand[1:]
        for entry in hand:
            if active and y < limit:
                shape, _, label = clean_text(entry).partition(' ')
                buffer.put(x + 1, y, shape + ' ', paint("panel_text"))  # The space styled as before.
                left = 1 + display_width(shape) + 1
                if label in shorts and display_width(label) > w - left - 1:
                    label = shorts[label]
                names.append((x + left, y, label, w - left - 1, paint("panel_text"), "here"))  # One cell of margin.
                y += 1
    limit += target_reserve
    if target and aiming:
        shown = {a['id']: a for a in body.get('actors', [])}
        other = shown.get(target.get('id'))
        self = next((a for a in shown.values() if a.get('role') == 'player_self'), None)
        direction = street.bearing(other['x'] - self['x'], other['y'] - self['y']) if self and other else ''
        label = target.get('motion') or 'TARGET'
        gap = '  ' if display_width(label + direction) + 2 <= w - 3 else ' '
        section(truncate((label + gap + direction).strip(), w - 3),
                "log_danger" if target.get("warning") or target.get("relation") == "hostile" else "key_text")
    elif target or not live:
        section("TARGET")
    if target:
        tag = TAGS.get({"hostile": "!", "allied": "+"}.get(target.get("relation", ""), "~"), "neutral")
        if active and y < limit:
            names.append((x + 1, y, str(target["name"]), w - 2 if aiming else TARGET_NAME_CELLS,
                          paint(target.get("name_role", "panel_text"), bold=True), "name"))
            y += 1
        if y < limit:
            health = f"{target['hp']:g}" if "hp" in target else f"{target.get('hp_percent', target.get('hp_pct', 0))}%"
            chrome.bar(buffer, paint, x + 1, y, "HP", target.get("hp_percent", target.get("hp_pct", 0)), 100, "bar_hp", health, width=10)
            y += 1
        cover = {0: "open", 1: "light cover", 2: "cover", 3: "heavy cover"}.get(target.get("cover", 0), "cover")
        if aiming:
            cover = {0: "open", 1: "light", 2: "cover", 3: "heavy"}.get(target.get("cover", 0), "cover")
            line(f"{target['range']:g}m  {cover}  {tag}", "panel_text")
        else:
            line(f"{target['range']:g} m  {cover}  {tag}", "panel_label")
        if target.get("warning"):
            line(target["warning"], "log_danger", bold=bool(aiming))
        if not aiming and me.get("weapon") and me["weapon"] != "None":
            line("with " + me["weapon"], "panel_label")
    elif not live:
        line("none   Tab picks", "panel_dim")
    if route and y < limit:
        limit -= 1  # Use a NEARBY row, never a warning.
    if others and y < limit - 2:
        section("NEARBY")
        for entry, count in others:
            if y >= limit:
                break
            neighbour(entry, count)
    fitted = panel_names([row[2] for row in names], [row[3] for row in names], [row[5] for row in names])
    for (nx, ny, _, _, style, _), text in zip(names, fitted):
        buffer.put(nx, ny, text + suffixes.get(ny, ''), style)
    limit = vy - 1
    if crew and y < limit - 1:
        guard = crew[0].get('guard')
        signal = ('On guard' if guard == 'ready' else 'Guard ' + guard.split()[0]) if guard else 'G'
        section("CREW  " + signal, "log_reward" if guard == 'ready' else "panel_label")
        for member in crew:
            if y > limit - 2:
                break  # Only whole pairs. G has the rest.
            suffix = f" {member['hp_pct']}%" + (' jacked' if member.get('jacked') else '')
            mark = "♦" if member.get("beacon") else "+" if member.get("leader") else " "
            line(mark + truncate(member["name"], w - 3 - len(suffix)) + suffix, "player_crew")
            line("  " + str(member["zone"]), "panel_label")
            if member.get('beacon') and route:
                line("→ " + word_prefix(route, w - 3), "key_text")
    if aiming and y < limit:
        armed = me.get("weapon") and me["weapon"] != "None" and y < limit - 2
        spare = limit - 1 - y - (2 if armed else 0)
        if target and (pose := target.get('pose')) and spare >= 4:
            # Keep the machine above IN HAND. Leave the weapon, ammunition
            # and shot clock together, even on the first frame of a retreat.
            pages = paint.pictures.page(pose, target.get('sheet'))
            shape = pages.whole(pose, w, spare)
            if shape:
                left = x + (w - shape.width) // 2
                top = y + (spare - shape.height) // 2
                pages.draw(buffer, pose, Rect(left, top, shape.width, shape.height))
                y += spare
        if armed:
            rounds = aiming.get("rounds")
            section("IN HAND" + (" / " + truncate(rounds, 4) + " left" if rounds else ""), "key_text")
            line(me["weapon"], "panel_text")
        if y < limit:
            action = aiming["action"]
            if (outcome := aiming.get("outcome")) and display_width(outcome + '  ' + action) < w:
                style = paint('log_reward' if outcome == 'Hit' else 'panel_text', bold=True)
                buffer.put(x + 1, limit - 1, outcome, style)
                buffer.put(x + 3 + display_width(outcome), limit - 1, action, paint("log_danger", bold=True))
            else:
                buffer.put(x + 1, limit - 1, truncate(action, w - 1), paint("log_danger", bold=True))
    elif live:
        street.below(buffer, body, layout, paint, y, limit)
    heat = street.heat_time(me)
    if stealth_key and here and here.get('stance') == 'stealth':
        # The stance above the name belongs to the viewer alone. Never
        # describe them as invisible, even with no visible neighbours.
        if heat:
            chrome.rule(buffer, layout, paint, vy - 1)
            buffer.put(x + 1, vy - 1, 'HEAT ' + heat, paint('log_danger', bold=True))
            buffer.put(x + w - 8, vy - 1, 'STEALTH', paint('paper_light', bold=True))
        else:
            chrome.rule(buffer, layout, paint, vy - 1, 'STEALTH   ' + stealth_key + ' stop', 'paper_light')
    elif heat:
        chrome.rule(buffer, layout, paint, vy - 1, 'Wardens ' + heat, 'log_danger')
    else:
        offer = stealth_key + ' stealth' if stealth_key and not body.get('boarding') else ''
        chrome.rule(buffer, layout, paint, vy - 1, offer)
    name = clean_text(str(me.get("name", me.get("handle", ""))))
    room = w - 6  # The grade sits at the right (2.4 item 7).
    # UI 6 (#261): the handle shows whole or not at all; the full handle
    # stays in sitrep. The name itself is never cut inside a word.
    handled = f"{name} · {clean_text(str(me.get('handle') or ''))}"
    if me.get("handle") and me["handle"] != name and wide and display_width(handled) <= room:
        name = handled
    elif display_width(name) > room:
        name = word_prefix(name, room)
    buffer.put(x + 1, vy, name, paint(me.get("name_role", "panel_strong") if paint.has(me.get("name_role", "")) else "panel_strong", bold=True))
    if graded:
        buffer.put(x + w - 4, vy, f"G{me['grade']}", paint("panel_label"))
    chrome.bar(buffer, paint, x + 1, vy + 1, "HP", me["hp"], me["hp_max"], "bar_hp" if me["hp"] > me["hp_max"] // 3 else "bar_trace", f"{int(me['hp'])}")
    chrome.bar(buffer, paint, x + 1, vy + 2, "STA", me["sta"], me["sta_max"], "bar_sta", f"{int(me['sta'])}")
    chrome.bar(buffer, paint, x + 1, vy + 3, "SHK", me.get("shock", 0), 100, "bar_shock", f"{me.get('shock', 0):g}")
    if has_sheet:
        buffer.put(x + 1, vy + 4, truncate(f"{me['chits']} ch", 9), paint("panel_text"))
        buffer.put(x + 10, vy + 4, truncate(lease_row(me), 12), paint("panel_label"))


def header_words(me: dict[str, Any]) -> list[tuple[str, str]]:
    """The safety word and the live threat facts, in header order (UI 2):
    the zone header and every page header show the same words (#316 batch
    2b, 7466715743). `me` needs `safety`, and may carry `truce`,
    `heat_until`, `marked_until` and `hunted`."""
    safety = me['safety']
    word = 'CONTESTED─TRUCE─PvP G5+' if safety == 'contested' and me.get('truce') else safety.upper()
    words = [(word, 'word_' + safety)]
    if safety == 'contested' and not me.get('truce'):
        words.append(('PvP G5+', 'head_info'))
    if me.get('heat_until'):
        words.append(('HEAT', 'log_danger'))
    if me.get('marked_until'):
        words.append(('MARKED', 'log_danger'))
    if me.get('hunted'):
        # UI 2.1 (S44, canon #384): a danger fact; HEAT, MARKED and HUNTED are never dropped.
        words.append(('HUNTED', 'log_danger'))
    return words


def head(buffer: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint, *,
         notice: tuple[str, str, float] | None = None) -> None:
    me = body['me']
    left = [(me['zone_name'], 'head_zone'), *header_words(me)]
    if me.get('district'):
        left.append((str(me['district']).upper(), 'head_district'))
    if service := body.get('service'):
        left.append((str(service.get('summary', '')), 'head_info'))
    chrome.header(buffer, layout, paint, left, [(me.get('clock', ''), 'head_info')], notice=notice)


def render(buffer: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint, *,
           notice: tuple[str, str, float] | None = None) -> None:
    plan = street.frame(buffer, body, layout.viewport, paint)
    walk = layout if plan.area == layout.viewport else replace(layout, viewport=plan.area)
    terrain(buffer, body, walk, paint, plan.origin, pitch=plan.pitch)
    card = body.get('street', {})
    if strip := card.get('grip') or card.get('range_copy'):
        area = plan.area
        margin = Rect(area.x, area.y, area.width, plan.origin[1]-area.y)
        records.platen(buffer, margin, strip, paint)
    if body.get('timetable'):
        street.departures(buffer, body, plan, paint)
    people(buffer, body, walk, paint, plan.origin, pitch=plan.pitch)
    street.sight(buffer, body, plan, paint)
    street.labels(buffer, body, plan, paint)
    street.footsteps(buffer, body, plan, paint)
    objective_marks(buffer, body, walk, paint, plan.origin, pitch=plan.pitch)
    if plan.area.y > layout.viewport.y and (body.get('looks') or {}).get('pendants'):
        places = for_frame(paint, body)
        if places and places.pendants:
            street.pendants(buffer, body, plan, places.pendants)
    panel(buffer, body, layout, paint)
    street.delivery(buffer, body, layout, paint)
    if song := (body.get('event') or {}).get('song'):
        if not street.job_line(body, layout):
            chrome.song(buffer, layout, paint, song)
        elif plan.area.y > layout.viewport.y and not body.get('_observe') and not body.get('boarding'):
            # Keep the music in the edges when it's someone's turn to
            # speak or the checkpoint clerk has instructions for this job.
            place = body['street']
            caption = place.get('glance') or (place.get('line') if place.get('personal') else '')
            chrome.song(buffer, layout, paint, song, caption=plan.area.y-1, local=caption or '')
    head(buffer, body, layout, paint, notice=notice)
