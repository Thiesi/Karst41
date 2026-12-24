"""Draw authorized cell coordinates and edges; no access or movement rules.

Terminal UI 3 (#350 4a, the canon pass): a faint dot field; cells are glyphs
by kind in the sector's light, never `(nn)` numbers; cores are buildings with
the core's initial in the owner's colour; a caption below the field says
where you are, then every link from there as an arrow and a name. The side
panel is in headed sections in canon's priority order.
"""

from collections.abc import Callable
from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.chrome import short_name, word_prefix
from karst41.layout import Layout, Rect
from karst41.door.palette import Palette
from karst41.formatting import display_number

# The registry's characters (glyphs.json), for a body sent before #350 4a.
CELL_GLYPHS = {'lattice-cell': '■', 'lattice-cell-gated': '╪', 'lattice-cell-hidden': '∙',
               'lattice-cell-uplink': '∩', 'lattice-cell-descent': '∞', 'lattice-core-left': '▐',
               'lattice-core-right': '▌', 'lattice-field': '.', 'box2-h': '═', 'box2-v': '║',
               'box2-tl': '╔', 'box2-tr': '╗', 'box2-bl': '╚', 'box2-br': '╝',
               'box-h': '─', 'box-v': '│', 'box-tl': '┌', 'box-tr': '┐', 'box-bl': '└', 'box-br': '┘',
               'lattice-data': '■', 'lattice-control': '◘', 'lattice-ice': '‼',
               'arrow-up': '↑', 'arrow-left': '←', 'arrow-right': '→', 'arrow-down': '↓'}
PLAN_BOX = (12, 3)  # The smallest room box a floor plan draws (#350 4c); smaller falls back to nodes.
PLAN_GAP = (3, 2)
# CP437's four arrows; shipped sectors and cores link only along the grid.
ARROWS = {(0, -1): '↑', (-1, 0): '←', (1, 0): '→', (0, 1): '↓'}
ARROW_IDS = {(0, -1): 'arrow-up', (-1, 0): 'arrow-left', (1, 0): 'arrow-right', (0, 1): 'arrow-down'}
CAPTION_ROWS = 2
BAR = 10
TRACE_THRESHOLDS = (50, 100)
MARKED = 'marked'  # #350 4f: the word that carries a Lattice mark, so colour is never alone.
Row = tuple[str, str]


def owner_role(owner: Any, palette: Palette) -> str:
    """Terminal UI 3 l.595-598: a core in its owner's colour; a private core shows no owner."""
    if not owner or owner == 'private':
        return 'ui_dim'
    for role in (f'faction_{owner}', f'npc_{owner}'):
        if role in palette.roles:
            return role
    return 'npc_neutral' if owner in ('neutral', 'civic') else 'npc_vendor'


def core_initial(cell: dict[str, Any]) -> str:
    if cell.get('offline'):
        return '?'
    return next((ch.upper() for ch in str(cell.get('label', '')) if ch.isalpha()), '?')


def cell_glyph(cell: dict[str, Any], glyphs: dict[str, str]) -> str:
    if cell.get('uplink'):
        return glyphs['lattice-cell-uplink']
    if cell.get('kind') == 'descent':
        return glyphs['lattice-cell-descent']
    kind = cell.get('access') or cell.get('kind')
    if kind == 'gated':
        return glyphs['lattice-cell-gated']
    if kind == 'hidden':
        return glyphs['lattice-cell-hidden']
    return glyphs['lattice-cell']


def bar(value: float, maximum: float, mark: float | None = None) -> str:
    share = max(0.0, min(1.0, value/maximum)) if maximum else 0.0
    cells = ['█']*round(share*BAR) + ['░']*(BAR-round(share*BAR))
    if mark is not None and maximum:
        index = min(BAR-1, int(mark/maximum*BAR))
        if cells[index] == '░':
            cells[index] = '│'  # The next trace threshold (terminal UI 3 l.608-609).
    return ''.join(cells)


def place_name(zone: str, width: int) -> str:
    """The body's zone for BODY: without a leading "The", else its short form."""
    name = zone[4:] if zone.startswith('The ') else zone
    if display_width(name) <= width:
        return name
    street = name.removesuffix(' Street') + ' St'
    if name.endswith(' Street') and display_width(street) <= width:
        return street
    for suffix in (' Row', ' Street'):
        if name.endswith(suffix) and display_width(name.removesuffix(suffix)) <= width:
            return name.removesuffix(suffix)
    return truncate(short_name(name), max(0, width))


def link_step(here: dict[str, Any], other: dict[str, Any]) -> tuple[int, int]:
    """The caption's direction rule: the larger axis of the offset wins."""
    dx, dy = int(other['x'])-int(here['x']), int(other['y'])-int(here['y'])
    return (1 if dx > 0 else -1, 0) if abs(dx) >= abs(dy) else (0, 1 if dy > 0 else -1)


def move_progress(body: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], float] | None:
    """#360: (here, destination, share done) while a move to a drawn cell
    or room is under way, else None. Never at 0 ticks, so never "0.0 s"."""
    me = body.get('me', {})
    ticks, to = me.get('move_ticks') or 0, me.get('move_to')
    by_id = {cell['id']: cell for cell in body.get('cells', [])}
    if ticks <= 0 or to not in by_id or me.get('cell') not in by_id or to == me.get('cell'):
        return None
    total = max(ticks, me.get('move_total') or ticks)
    return by_id[me['cell']], by_id[to], max(0.0, min(1.0, 1-ticks/total))


def move_caption(body: dict[str, Any], width: int) -> list[str] | None:
    """#360 (owner-approved look 7361766491): while moving, caption row 1 is
    "<here>  <arrow> <destination>  0.8 s   Esc cancels"; "Esc cancels" moves
    to row 2 when the row doesn't fit. The place stays the current room."""
    move = move_progress(body)
    if move is None:
        return None
    here, there, _ = move
    ticks = body['me']['move_ticks']
    head = f"{here.get('label', '')}  {ARROWS[link_step(here, there)]} {there.get('label', '')}  {ticks/10:.1f} s"
    if display_width(head+'   Esc cancels') <= width:
        return [head+'   Esc cancels']
    return [truncate(head, width), 'Esc cancels']


def travel_path(body: dict[str, Any], positions: dict[Any, tuple[int, int]],
                boxes: dict[Any, tuple[int, int, int, int]] | None) -> list[tuple[int, int]]:
    """#360: the cells of the drawn link from here to the move's destination,
    nearest first, as the field or the plan draws them; empty when that link
    isn't drawn."""
    move = move_progress(body)
    if move is None:
        return []
    here, there = move[0]['id'], move[1]['id']
    if not any({edge['a'], edge['b']} == {here, there} for edge in body.get('edges', [])):
        return []
    if boxes is not None:
        if here not in boxes or there not in boxes:
            return []
        (ax, ay, aw, ah), (bx, by, bw, bh) = boxes[here], boxes[there]
        if ay == by:
            row = ay+ah//2
            xs = range(ax+aw, bx) if ax < bx else range(ax-1, bx+bw-1, -1)
            return [(x, row) for x in xs]
        if ax == bx:
            column = ax+aw//2
            ys = range(ay+ah, by) if ay < by else range(ay-1, by+bh-1, -1)
            return [(column, y) for y in ys]
        return []
    if here not in positions or there not in positions:
        return []
    (ax, ay), (bx, by) = positions[here], positions[there]
    steps = max(abs(bx-ax), abs(by-ay))
    return [(round(ax+(bx-ax)*step/steps), round(ay+(by-ay)*step/steps)) for step in range(1, steps)]


def render_travel(buffer: CellBuffer, body: dict[str, Any], path: list[tuple[int, int]],
                  glyphs: dict[str, str], palette: Palette) -> None:
    """#360: the caption's arrow travels along the link; the cells behind it
    redraw the link's own glyph in ui_highlight. Head index
    min(len-1, int(done*len))."""
    move = move_progress(body)
    if move is None or not path:
        return
    here, there, done = move
    edge = next(e for e in body.get('edges', []) if {e['a'], e['b']} == {here['id'], there['id']})
    kind = edge['kind'] if edge['kind'] in ('gated', 'hidden') else 'open'
    horizontal, vertical = body['edge_glyphs'][kind]
    (ax, ay), (bx, by) = path[0], path[-1]
    glyph = (horizontal if ay == by else vertical if ax == bx
             else '\\' if (bx-ax)*(by-ay) > 0 else '/')
    head = min(len(path)-1, int(done*len(path)))
    style = palette.style('ui_highlight')
    for x, y in path[:head]:
        buffer.put(x, y, glyph, style)
    x, y = path[head]
    step = link_step(here, there)
    buffer.put(x, y, glyphs.get(ARROW_IDS[step], ARROWS[step]), style)


def neighbours(by_id: dict[Any, dict[str, Any]], edges: list[dict[str, Any]],
               here_id: Any) -> list[tuple[tuple[int, int], str]]:
    """Only links incident on this contact whose other end has been disclosed."""
    here = by_id.get(here_id)
    if here is None:
        return []
    links = []
    for edge in edges:
        other = edge['b'] if edge['a'] == here_id else edge['a'] if edge['b'] == here_id else None
        if other not in by_id:
            continue
        step = link_step(here, by_id[other])
        links.append((step, str(by_id[other].get('label', ''))))
    return sorted(links, key=lambda pair: (list(ARROWS).index(pair[0]), pair[1]))


def caption(cells: list[dict[str, Any]], edges: list[dict[str, Any]], here_id: Any, width: int) -> list[str]:
    """Terminal UI 3 l.601-602: where you are, then every link as an arrow and a name, in 2 rows."""
    by_id = {cell['id']: cell for cell in cells}
    here = by_id.get(here_id)
    if here is None:
        return []
    # The place is the cell's name alone; the frame title already names the sector.
    place = str(here.get('label', ''))
    groups = [ARROWS[step]+' '+label for step, label in neighbours(by_id, edges, here_id)]
    # #350 4a (presentation lead's ruling): row 1 starts with where you are and
    # the links follow, each a whole "→ name" on one row, never cut, beside the
    # place whenever a whole group fits. Fewest rows wins: the widest groups
    # are placed first, in the first row with room, then each row reads in
    # link order; the wider gap unless the narrower saves a row.
    def pack(head: str, rows: int, gap: str) -> list[str] | None:
        filled: list[list[str]] = [[head]]+[[] for _ in range(rows-1)]
        for group in sorted(groups, key=display_width, reverse=True):
            row = next((r for r in filled if display_width(gap.join([*r, group])) <= width), None)
            if row is None:
                return None
            row.append(group)
        order = {group: index for index, group in enumerate(groups)}
        return [gap.join([r[0], *sorted(r[1:], key=order.__getitem__)] if r and r[0] == head
                         else sorted(r, key=order.__getitem__)) for r in filled if r]

    for rows in (1, 2, 3):
        for gap in ('   ', '  '):
            if (packed := pack(place, rows, gap)) is not None:
                return packed
    best: list[str] = [place]  # Beyond 3 rows: one link per row, still whole.
    return best+groups


def plan_boxes(cells: list[dict[str, Any]], x0: int, y0: int, width: int, height: int
               ) -> dict[Any, tuple[int, int, int, int]] | None:
    """#350 4c: an opted-in core's rooms as boxes on its occupied grid, or None
    when the boxes would be smaller than PLAN_BOX at this size."""
    xs, ys = sorted({int(c["x"]) for c in cells}), sorted({int(c["y"]) for c in cells})
    if not cells:
        return None
    w = (width-PLAN_GAP[0]*(len(xs)-1))//len(xs)
    h = (height-PLAN_GAP[1]*(len(ys)-1))//len(ys)
    if w < PLAN_BOX[0] or h < PLAN_BOX[1]:
        return None
    return {c["id"]: (x0+xs.index(int(c["x"]))*(w+PLAN_GAP[0]), y0+ys.index(int(c["y"]))*(h+PLAN_GAP[1]), w, h)
            for c in cells}


def wrapped(text: str, width: int) -> list[str]:
    rows: list[str] = []
    for word in text.split():
        if rows and display_width(rows[-1]+' '+word) <= width:
            rows[-1] += ' '+word
        else:
            rows.append(word)
    return rows


def ice_lines(room_ice: list[dict[str, Any]], target: Any, glyphs: dict[str, str], width: int) -> list[list[tuple[str, str]]]:
    """#350 4d: every ICE in the room, one row each ("‼ name  state"); the
    target's row leads with ">" and keeps its integrity ("> ‼ Tripwire 20/20
    alarm in 2.0 s, then 8 to you"). The state is the server's intent, or the
    approved short form where there's none, or the phase for other ICE. A
    state that doesn't fit wraps whole at a word onto its own rows (TL ruling 1)."""
    groups: list[list[tuple[str, str]]] = []
    for row in room_ice:
        state = str(row.get("intent") or row.get("short") or row.get("phase", ""))
        if not row.get("intent") and not row.get("short") and row.get("warning_ticks"):
            state += f" {row['warning_ticks']/10:.1f}s"
        head = glyphs['lattice-ice']+' '+str(row.get("name", ""))
        if row.get("id") == target:
            head = f"> {head} {display_number(row['integrity'])}/{display_number(row['maximum'])}"
        if display_width(head+"  "+state) <= width:
            groups.append([(head+"  "+state, "warning")])
        else:
            groups.append([(head, "warning"), *[("  "+text, "warning") for text in wrapped(state, width-2)]])
    return groups


def contents(room: dict[str, Any], glyphs: dict[str, str]) -> list[tuple[str, str]]:
    """The current room's contents by glyph and content label (ICE, controls, data)."""
    return ([(glyphs['lattice-ice']+' '+str(row.get('name', '')), 'warning') for row in room.get('ice', [])]
            + [(glyphs['lattice-control']+' '+str(row.get('label', '')), 'hardware') for row in room.get('controls', [])]
            + [(glyphs['lattice-data']+' '+str(row.get('label', '')), 'log_reward') for row in room.get('data', [])])


def places_fit(body: dict[str, Any], boxes: dict[Any, tuple[int, int, int, int]], glyphs: dict[str, str]) -> bool:
    """Whether every box shows its whole place line, the current room's with
    its contents (132x50); otherwise boxes show names (80x24). One decision
    per frame (#353 review)."""
    me = body.get("me", {})
    room = body.get("room") if isinstance(body.get("room"), dict) else {}
    cells = {c["id"]: c for c in body.get("cells", [])}
    w0, h0 = next(iter(boxes.values()))[2:]
    return all(len(wrapped(str(cells[cid].get("place", "")), w0-4)) <= h0-2-(len(contents(room, glyphs))
               if cid == me.get("cell") else 0) for cid in boxes) and any(c.get("place") for c in cells.values())


def counter_rows(row: dict[str, Any], width: int) -> list[tuple[str, str]]:
    """An ICE's counter line, "Name: …": the approved fears for Tripwire,
    Turnstile and Liar, else the content counter_label (#350 4d ruling 3)."""
    text = row.get("fears") or row.get("counter")
    return [(line, "muted") for line in wrapped(f"{row.get('name', '')}: {text}", width)] if text else []


def target_mark(body: dict[str, Any]) -> dict[str, Any]:
    """#350 4f: the objective's Lattice mark ({core, core_label, room, item}), or {}."""
    mark = (body.get('objective') or {}).get('target_mark')
    return mark if isinstance(mark, dict) else {}


def marked_cells(body: dict[str, Any], cells: list[dict[str, Any]]) -> set[Any]:
    """#350 4f: the drawn cells the job marks. In the district, the target
    core's building (only a known cell is ever sent); in a core, the target
    room. Empty when the target isn't on this map, so nothing else changes."""
    mark = target_mark(body)
    if not mark:
        return set()
    if body.get('room') is None:
        return {c['id'] for c in cells if c.get('kind') == 'core_entrance' and c.get('core') == mark.get('core')}
    return {c['id'] for c in cells if mark.get('room') is not None and c['id'] == mark['room']}


def marked_item(body: dict[str, Any]) -> dict[str, Any] | None:
    """#350 4f: the marked data or control row, while the caller is in its room."""
    room, item = body.get('room'), target_mark(body).get('item')
    if not isinstance(room, dict) or item is None:
        return None
    return next((row for row in (*room.get('controls', []), *room.get('data', [])) if row.get('id') == item), None)


def marked_row(item: dict[str, Any], room: dict[str, Any], glyphs: dict[str, str]) -> Row:
    """#350 4f (presentation lead, call 2): `<glyph> <label>  marked`, the glyph
    in its content role, the label as text and `marked` in teal."""
    control = any(row is item for row in room.get('controls', []))
    glyph, role = (glyphs['lattice-control'], 'hardware') if control else (glyphs['lattice-data'], 'log_reward')
    return (glyph+' '+str(item.get('label', ''))+'  '+MARKED, 'marked:'+role)


def put_row(buffer: CellBuffer, x: int, y: int, text: str, role: str, palette: Palette) -> None:
    """A row in one role, or a `marked:<role>` row: its first glyph in that
    role (unless `text`), the rest as text, and the last `marked` word in the
    objective colour as a foreground (technical lead 7369041608: panel text
    rows may use it; the word carries the meaning)."""
    if not role.startswith('marked:'):
        buffer.put(x, y, text, palette.style(role))
        return
    base = role.removeprefix('marked:')
    buffer.put(x, y, text, palette.style('text'))
    if base != 'text':
        buffer.put(x, y, text[:1], palette.style(base))
    at = next((i for i in range(len(text)-len(MARKED), -1, -1) if text.startswith(MARKED, i)
               and (i == 0 or text[i-2:i] == '  ') and text[i+len(MARKED):i+len(MARKED)+2] in ('', '  ')), None)
    if at is not None:
        buffer.put(x+display_width(text[:at]), y, MARKED, palette.style('objective_mark'))


def job_marked(objective: dict[str, Any], label: str, width: int, fallback: str = '') -> str:
    """#350 4f (presentation lead, call 3): the JOB second row in place of the
    cost, `<label>  marked`; a field window stays first (guard a). A label
    that doesn't fit is dropped whole, never cut, for `fallback` where it
    fits (guard b's `In here`, 7380126303), else none: `180s left  marked`."""
    window = str(objective.get('window') or '')
    for name in (label, fallback, ''):
        text = '  '.join(part for part in (window, name, MARKED) if part)
        if display_width(text) <= width or not name:
            return text
    return MARKED


def job_label(body: dict[str, Any], marked: set[Any], hidden_item: dict[str, Any] | None) -> tuple[str, str] | None:
    """#350 4f: what the JOB second row names in place of the cost, and its
    fallback when that doesn't fit; or None to keep the row as today (no mark
    drawn, or you're in the target room and its contents row says marked).
    The core's name in the district, the target room's label elsewhere in the
    core, and in the target room the item's label when its row was counted
    away (guard b), else `In here` (presentation lead 7380126303)."""
    mark = target_mark(body)
    if not marked:
        return None
    if body.get('room') is None:
        if body.get('me', {}).get('cell') in marked and (entry := body['objective'].get('entrance')):
            return str(entry), ''
        return str(mark.get('core_label') or ''), ''
    if body.get('me', {}).get('cell') != mark.get('room'):
        return next((str(c.get('label', '')) for c in body.get('cells', []) if c['id'] == mark.get('room')), ''), ''
    return (str(hidden_item.get('label', '')), 'In here') if hidden_item is not None else None


def render_plan(buffer: CellBuffer, body: dict[str, Any], boxes: dict[Any, tuple[int, int, int, int]],
                glyphs: dict[str, str], palette: Palette, marked: set[Any] = frozenset()) -> None:
    """#350 4c (presentation lead's A frame): the rooms as the place's plan.
    The current room is a double box with its name in reverse video; a box
    shows the whole place line where it fits, the current room's contents by
    glyph and label, or its name only."""
    me = body.get("me", {})
    room = body.get("room") if isinstance(body.get("room"), dict) else {}
    cells = {c["id"]: c for c in body.get("cells", [])}
    for edge in body.get("edges", []):
        if edge["a"] not in boxes or edge["b"] not in boxes:
            continue
        (ax, ay, aw, ah), (bx, by, bw, bh) = sorted((boxes[edge["a"]], boxes[edge["b"]]))
        kind = edge["kind"] if edge["kind"] in ("gated", "hidden") else "open"
        horizontal, vertical = body["edge_glyphs"][kind]
        style = palette.style("lattice_cell" if kind == "hidden" else "muted")
        if ay == by:
            row = ay+ah//2
            for x in range(ax+aw, bx):
                buffer.put(x, row, horizontal, style)
        elif ax == bx:
            column = ax+aw//2
            for y in range(ay+ah, by):
                buffer.put(column, y, vertical, style)
    peers = body.get("presences", [])
    # Place lines show only where every box's line fits whole, the current
    # room's with its contents (132x50); otherwise names and the current
    # room's contents (80x24). One decision per frame (#353 review).
    show_places = places_fit(body, boxes, glyphs)
    for cid, (x, y, w, h) in boxes.items():
        current = cid == me.get("cell")
        pre = 'box2-' if current else 'box-'
        style = palette.style("ui_highlight" if current else "ui_text")
        # #350 4f (presentation lead, call 1): the target room's every border
        # glyph, corners included, black on the objective colour; its name and
        # the space either side keep today's style, so standing in it stacks
        # the filled border with the reverse-video name.
        edge = palette.style("objective_mark_fg", bg="objective_mark") if cid in marked else style
        name = str(body.get("label") if current else cells[cid].get("label", ""))
        title = truncate(' '+name.upper()+' ', max(0, w-4))
        buffer.put(x, y, glyphs[pre+'tl']+glyphs[pre+'h']+' '*display_width(title)
                   + glyphs[pre+'h']*max(0, w-3-display_width(title))+glyphs[pre+'tr'], edge)
        buffer.put(x+2, y, title, palette.style("ui_highlight" if current else "ui_text", reverse=current))
        for row in range(1, h-1):
            buffer.put(x, y+row, glyphs[pre+'v'], edge)
            buffer.put(x+1, y+row, ' '*(w-2), style)
            buffer.put(x+w-1, y+row, glyphs[pre+'v'], edge)
        buffer.put(x, y+h-1, glyphs[pre+'bl']+glyphs[pre+'h']*(w-2)+glyphs[pre+'br'], edge)
        inner, rows = w-4, h-2
        place = wrapped(str(cells[cid].get("place", "")), inner)
        lines: list[tuple[str, str]] = [(text, "text") for text in place] if show_places else []
        if current:
            lines += contents(room, glyphs)
        if len(lines) > rows > 0:
            # #350 4d (presentation lead's #353 note): the box's last row counts
            # what it can't show, like the caption's and the rig's "+n more".
            hidden = len(lines)-rows+1
            text, role = lines[rows-1]
            if display_width(text+f"  +{hidden-1}") <= inner:
                lines[rows-1:] = [(text+f"  +{hidden-1}", role)]
            else:
                lines[rows-1:] = [(f"+{hidden}", "warning")]
        for index, (text, role) in enumerate(lines[:rows]):
            buffer.put(x+2, y+1+index, truncate(text, inner), palette.style(role))
        if any(p.get("cell") == cid for p in peers):
            peer = next(p for p in peers if p.get("cell") == cid)
            buffer.put(x+w-2, y, "♦", palette.style(peer.get("marker_role", "player_neutral")))


Field = Callable[[CellBuffer, dict[str, Any], Rect, dict[str, str], set[Any],
                  dict[Any, tuple[int, int, int, int]] | None], bool]


def render_lattice(buffer: CellBuffer, body: dict[str, Any], layout: Layout, palette: Palette,
                   *, field: Field | None = None) -> None:
    """#350 4f (technical lead 7380144223, presentation lead 7380126303): the
    fill follows the word. A map mark is drawn only while `marked` is on
    screen, on the JOB row or a contents row; where the panel's fit ladder
    (#351, danger first) leaves neither, the frame is drawn as with no job."""
    saved = [row[:] for row in buffer.cells] if target_mark(body) else None
    if draw_lattice(buffer, body, layout, palette, field=field) or saved is None:
        return
    buffer.cells[:] = saved
    draw_lattice(buffer, {**body, 'objective': {k: v for k, v in body['objective'].items() if k != 'target_mark'}},
                 layout, palette, field=field)


def draw_lattice(buffer: CellBuffer, body: dict[str, Any], layout: Layout, palette: Palette,
                 *, field: Field | None = None) -> bool:
    """The frame; False when a map mark was drawn without `marked` on screen."""
    area = layout.viewport
    columns, rows = body.get("layout_size", [8, 6])
    cells = body.get("cells", [])
    edges = body.get("edges", [])
    room = body.get("room")
    room_ice = room.get("ice", []) if isinstance(room, dict) else room
    glyphs = {**CELL_GLYPHS, **body.get("cell_glyphs", {})}
    me = body.get("me", {})
    marked = marked_cells(body, cells)  # #350 4f: the job's target on this map.
    mark_style = palette.style("objective_mark_fg", bg="objective_mark")
    # The field, then a 2-row caption; inside a core the room's contents follow.
    graph_height = max(4, area.height-5-CAPTION_ROWS) if room is not None else area.height-CAPTION_ROWS-1
    spacing = (graph_height-3)//max(1, rows-1)
    positions = {c["id"]: (area.x+2+int(c["x"])*(area.width-5)//max(1, columns-1),
                           area.y+1+int(c["y"])*spacing) for c in cells}
    building = room is None and spacing >= 4  # Room for ╔═╗ ║T║ ╚═╝; else ▐T▌ (l.595-598).
    boxes = (plan_boxes(cells, area.x+1, area.y, area.width-2, graph_height)
             if room is not None and body.get("floor_plan") else None)
    if boxes is not None and isinstance(room, dict):
        # #350 4d (presentation lead, canon :621): where the plan has rows to
        # spare, every ICE gets its counter line. The details area grows into
        # the plan one row at a time, only while every box still shows its
        # whole place line (so never at 80x24, where boxes show names).
        caption_rows = max(CAPTION_ROWS, len(caption(cells, edges, me.get("cell"), area.width-2)))
        wanted = sum(len(group)+len(counter_rows(row, area.width-2))
                     for group, row in zip(ice_lines(room_ice, me.get("target"), glyphs, area.width-2), room_ice))
        wanted += 1 if room.get("data") or room.get("controls") else 0
        if (field and not room.get('cutaway') and not body.get('wire_lesson')
                and any(c.get('drawing') for c in cells)):
            # Use vacant rows below the details for the printed contacts.
            # Reserve every exit, ICE state, counter and inspection first.
            needed = wanted + int(bool(room.get('read')) and not room_ice)
            taller = area.height-caption_rows-max(2, needed)
            if taller > graph_height:
                expanded = plan_boxes(cells, area.x+1, area.y, area.width-2, taller)
                if expanded and expanded != boxes:
                    graph_height, boxes = taller, expanded
        while area.height-graph_height-caption_rows < wanted and places_fit(body, boxes, glyphs):
            smaller = plan_boxes(cells, area.x+1, area.y, area.width-2, graph_height-1)
            if smaller is None or not places_fit(body, smaller, glyphs):
                break
            graph_height, boxes = graph_height-1, smaller
    # The illustrated door may compose the field within these same bounds.
    # It shares the caption, disclosure, danger and whole-group fit rules.
    drawn = field and field(buffer, body, Rect(area.x+1, area.y, area.width-2, graph_height),
                            glyphs, marked, boxes)
    nodes = not drawn and boxes is None
    for y in range(area.y, area.y+graph_height) if nodes else ():
        for x in range(area.x+1, area.x+area.width-1, 2):
            buffer.put(x, y, glyphs['lattice-field'], palette.style("muted"))
    if not drawn and boxes is not None:
        render_plan(buffer, body, boxes, glyphs, palette, marked)
        render_travel(buffer, body, travel_path(body, positions, boxes), glyphs, palette)
    for edge in edges if nodes else ():
        if edge["a"] not in positions or edge["b"] not in positions:
            continue
        ax, ay = positions[edge["a"]]
        bx, by = positions[edge["b"]]
        steps = max(abs(bx-ax), abs(by-ay))
        kind = edge["kind"] if edge["kind"] in ("gated", "hidden") else "open"
        horizontal, vertical = body["edge_glyphs"][kind]
        glyph = horizontal if ay == by else vertical if ax == bx else "\\" if (bx-ax)*(by-ay) > 0 else "/"
        for step in range(1, steps):
            x, y = round(ax+(bx-ax)*step/steps), round(ay+(by-ay)*step/steps)
            if area.x <= x < area.x+area.width and area.y <= y < area.y+graph_height:
                # A found hidden passage is drawn in the cells' light, apart
                # from the dim dot field by shape and colour (#351 ruling).
                buffer.put(x, y, glyph, palette.style("lattice_cell" if kind == "hidden" else "muted"))
    if nodes:
        # The cells, buildings and their marker columns are drawn over the
        # links; the arrow travels only where the link shows.
        covered = set()
        for cell in cells:
            x, y = positions[cell["id"]]
            if cell["kind"] == "core_entrance":
                covered |= {(x+dx, y+dy) for dx in (-1, 0, 1, 2) for dy in ((-1, 0, 1) if building else (0,))}
            else:
                covered |= {(x, y), (x+1, y)}
        render_travel(buffer, body, [(x, y) for x, y in travel_path(body, positions, None) if (x, y) not in covered
                                     and area.x <= x < area.x+area.width and area.y <= y < area.y+graph_height],
                      glyphs, palette)
    peers = body.get("presences", [])
    for cell in cells if nodes else ():
        x, y = positions[cell["id"]]
        reverse = cell["id"] == me.get("cell")
        if cell["kind"] == "core_entrance":
            role = "muted" if cell.get("offline") else owner_role(cell.get("owner"), palette)
            # #350 4f: the target core's building keeps its glyphs, black on
            # the objective colour (#334's rule); your own cell is never restyled.
            style = mark_style if cell["id"] in marked and not reverse else palette.style(role, reverse=reverse)
            initial = core_initial(cell)
            if building:
                buffer.put(x-1, y-1, glyphs['box2-tl']+glyphs['box2-h']+glyphs['box2-tr'], style)
                buffer.put(x-1, y, glyphs['box2-v']+initial+glyphs['box2-v'], style)
                buffer.put(x-1, y+1, glyphs['box2-bl']+glyphs['box2-h']+glyphs['box2-br'], style)
            else:
                buffer.put(x-1, y, glyphs['lattice-core-left']+initial+glyphs['lattice-core-right'], style)
            marker_x = x+2
        else:
            role = "muted" if cell.get("offline") else "lattice_cell"
            buffer.put(x, y, cell_glyph(cell, glyphs), mark_style if cell["id"] in marked and not reverse
                       else palette.style(role, reverse=reverse))
            marker_x = x+1
        peer = next((p for p in peers if p["cell"] == cell["id"]), None)
        if peer:
            buffer.put(marker_x, y, "♦", palette.style(peer.get("marker_role", "player_neutral"), reverse=reverse))
        elif any(beacon["cell"] == cell["id"] for beacon in body.get("beacons", [])):
            buffer.put(marker_x, y, "♦", palette.style("player_crew", reverse=reverse))
    # The caption takes the rows under the field: 2, or 3 where the names need
    # it at 80x24, from the field's spare bottom row; never a cell's row.
    lines = caption(cells, edges, me.get("cell"), area.width-2)
    free = max(1, area.y+area.height-(area.y+graph_height))
    if len(lines) > free:
        # More link rows than room: never drop an exit silently. The last row
        # says how many more there are (#351 review 7314715919).
        shown = lines[:free]
        hidden = len(lines)-free
        if free > 1 and display_width(shown[-1]+f"  +{hidden} more") > area.width-2:
            hidden += 1
            shown[-1] = ''
        shown[-1] = (shown[-1]+"  " if shown[-1] else "")+f"+{hidden} more"
        lines = shown
    if (travelling := move_caption(body, area.width-2)) is not None:
        # #360: the move replaces the exits on as many rows as they had (at
        # least one per move row the field leaves free), so nothing below
        # the caption shifts while moving.
        rows = max(len(lines), min(len(travelling), free))
        lines = (travelling+['']*rows)[:rows]
    for index, text in enumerate(lines):
        buffer.put(area.x+1, area.y+graph_height+index, text, palette.style("title" if index == 0 else "text"))
    legend = False
    filled = next((c for c in cells if c["id"] in marked and c["id"] != me.get("cell")), None)
    if room is None and filled is not None and graph_height+len(lines) < area.height:
        # #316 stumble (b2) (presentation lead 7499961374): one legend row
        # under the caption ties the marked building to its name without
        # colour: its middle row as the map draws it, in the mark style, then
        # `<core_label>  marked`. Whole or not at all; JOB still says marked.
        # Not while you stand on it: your own cell is never filled (4f), so
        # there is no teal building for the row to name.
        cell = filled
        initial = core_initial(cell)
        glyph = (glyphs['box2-v']+initial+glyphs['box2-v'] if building and not drawn
                 else glyphs['lattice-core-left']+initial+glyphs['lattice-core-right'])
        text = ' '+str(target_mark(body).get('core_label') or cell.get('label', ''))+'  '+MARKED
        if display_width(glyph+text) <= area.width-2:
            y = area.y+graph_height+len(lines)
            buffer.put(area.x+1, y, glyph, mark_style)
            put_row(buffer, area.x+1+display_width(glyph), y, text, 'marked:text', palette)
            legend = True
    # The cable sleeve sits below the exits and the job key. Leave it
    # off while following the moving contact, and whenever it cannot fit.
    if (drawn and room is None and not me.get('move_ticks') and (text := body.get("cable"))
            and len(lines)+int(legend) < free and display_width(text)+4 <= area.width-2):
        ink = palette.style(body["theme"] if body.get("theme") in palette.roles else "guide_blue",
                            bg="wire_seat")
        ribbon = "  " + text + "  "
        width = display_width(ribbon)
        x, y = area.x + (area.width-width)//2, area.bottom-1
        buffer.put(x, y, ribbon, palette.style("paper_light", bg="wire_seat"))
        buffer.put(x, y, "▐", ink)
        buffer.put(x+width-1, y, "▌", ink)
    item = marked_item(body) if marked else None
    item_hidden = False  # #350 4f guard (b): the marked item's row was counted away.
    marked_group = None
    if room is not None:
        # Groups of rows, each shown whole or counted: the title (node view),
        # one group per ICE (a long state wraps onto its own rows), then "In here".
        # The lit circuits label their own rooms just as a floor plan
        # does. Spend the spare row on the names of what can be handled.
        labelled = boxes is not None or (drawn and isinstance(room, dict))
        groups: list[list[Row]] = [] if labelled else [[("ROOM / "+str(body.get("label", "")), "title")]]
        ice_groups = ice_lines(room_ice, me.get("target"), glyphs, area.width-2)
        groups += ice_groups
        if not ice_groups and not labelled:
            data_count = len(room.get("data", [])) if isinstance(room, dict) else 0
            controls_count = len(room.get("controls", [])) if isinstance(room, dict) else 0
            groups.append([(f"No active defender. E inspects {data_count} data / {controls_count} controls.", "text")])
        if item is not None and not labelled:
            # #350 4f (presentation lead, call 2): one row for the marked item,
            # after the ICE groups, inside the whole-or-counted rule.
            marked_group = len(groups)
            groups.append([marked_row(item, room, glyphs)])
        if labelled and isinstance(room, dict):
            # #350 4c: the plan names the room; beneath it, what's in here.
            # #350 4d: the ICE have their own rows above; "In here" lists the room's controls and data.
            # #350 4f: the marked item reads "<glyph> <label>  marked" here too.
            rows_in = [*room.get("controls", []), *room.get("data", [])]
            items = [text+("  "+MARKED if row is item else "") for (text, _), row in zip(
                [entry for entry in contents(room, glyphs) if not entry[0].startswith(glyphs['lattice-ice'])], rows_in)]
            listed, shown_items = "In here", 0
            for index, entry in enumerate(items):  # Whole items; the rest counted, never cut.
                rest = f"  +{len(items)-index-1}" if index < len(items)-1 else ""
                if display_width(listed+"  "+entry+rest) > area.width-2:
                    listed += f"  +{len(items)-index}"
                    break
                listed, shown_items = listed+"  "+entry, index+1
            if items:
                if item is not None:
                    marked_group = len(groups)
                    item_hidden = not any(row is item for row in rows_in[:shown_items])
                groups.append([(listed, "marked:text" if item is not None and not item_hidden else "text")])
        top = area.y+graph_height+max(CAPTION_ROWS, len(lines))
        free = max(0, area.y+area.height-top)
        if drawn and not ice_groups and not marked and (sheet := body.get("wire_lesson", {}).get("sheet")):
            copy = sheet.splitlines()
            if copy and len(copy) <= free and all(display_width(s) <= area.width-2 for s in copy):
                groups = [[(s, "paper_light" if s.isupper() else "text") for s in copy]]
        details: list[Row] = []
        for index, group in enumerate(groups):
            rest = len(groups)-index-1
            if len(details)+len(group)+(1 if rest else 0) > free:
                # #350 4d: what doesn't fit is counted, never cut silently.
                details = details[:max(0, free-1)]+[(f"+{len(groups)-index} more", "warning")]
                item_hidden = item_hidden or (marked_group is not None and index <= marked_group)
                break
            details += group
        if len(details) == sum(map(len, groups)):
            # Every ICE's counter line where rows are spare (canon :621; the
            # presentation lead's #357 ruling): "Name: …", the approved fears for
            # Tripwire, Turnstile and Liar, else the content counter_label (TL
            # ruling 3). The target first, then room order; each whole or not at
            # all, never counted, never pushing a row off.
            spare = free-len(details)
            order = sorted(range(len(room_ice)), key=lambda i: room_ice[i].get("id") != me.get("target"))
            counters: dict[int, list[Row]] = {}
            for index in order:
                row = room_ice[index]
                hint = counter_rows(row, area.width-2)
                if hint and len(hint) <= spare:
                    counters[index], spare = hint, spare-len(hint)
            if counters:
                head = 0 if labelled else len(groups[0])
                body_rows = [row for index, group in enumerate(ice_groups) for row in group+counters.get(index, [])]
                after = head+sum(map(len, ice_groups))
                details = details[:head]+body_rows+details[after:]
        if (drawn and not ice_groups and isinstance(room, dict) and room.get("read")
                and not me.get("move_ticks") and len(details) < free):
            details += [(room["read"], "wire_pearl")]
        if (drawn and not ice_groups and isinstance(room, dict) and (cut := room.get("cutaway"))
                and not me.get("move_ticks")):
            # Give actions and hardware state precedence, then the whole caption.
            hint = [(s, "wire_pearl") for s in wrapped(cut["hint"], area.width-2)]
            note = [(s, "text") for s in wrapped(cut["caption"], area.width-2)]
            if len(details)+len(hint) <= free:
                if len(details)+len(note)+len(hint) <= free:
                    details = note+details
                details += hint
        for index, (text, role) in enumerate(details[:free]):
            put_row(buffer, area.x+1, top+index, truncate(text, area.width-2), role, palette)
    job_word = render_side(buffer, body, layout, palette, cells,
                           job_label(body, marked, item if item_hidden else None),
                           contacts=bool(drawn and room is None),
                           places_shown=bool(boxes and places_fit(body, boxes, glyphs)))
    transition = body.get("transition")
    if transition and field is None:
        text = ("Cells resolve" if transition["direction"] == "in" else "Your body returns")+"."*transition["frame"]
        buffer.put(area.x+1, layout.separator.y, truncate(text, area.width-2), palette.style("title"))
    return not marked or job_word or legend or (marked_group is not None and not item_hidden)


def public_line(body: dict[str, Any]) -> list[str]:
    """Local contacts only. The server supplies the order and the destination."""
    job = body.get('objective') or {}
    path = (job.get('line') or {}).get('path')
    if not path or not job.get('target_mark') or body.get('room') is not None:
        return []
    here = body['me'].get('cell')
    return path if path[0] == here and not body['me'].get('move_ticks') else []


def line_label(body: dict[str, Any], width: int) -> str:
    """One arrow per link, followed by the name on the building or uplink."""
    path = public_line(body)
    if not path:
        return ''
    cells = {c['id']: c for c in body['cells']}
    if any(cid not in cells for cid in path):
        return ''
    end = cells[path[-1]]
    if end.get('uplink'):
        label = end['label']
    elif end.get('core') == target_mark(body).get('core'):
        n = len(path)-1
        label = f"{n} link" if n == 1 else f"{n} links"
    else:
        return ''
    keys = (''.join(ARROWS[link_step(cells[a], cells[b])] for a, b in zip(path, path[1:]))
            if len(path) > 1 else body['objective']['line'].get('key', ''))
    if len(path) > 2 and 2*len(keys)+1+display_width(label) <= width:
        return ' '.join(keys)+'  '+label
    for name in (label, end.get('badge'), end.get('stamp')):
        if keys and name and display_width(keys)+2+display_width(name) <= width:
            return keys+'  '+name
    return ''


def heading(name: str, width: int) -> Row:
    text = '─ '+name+' '
    return (text+'─'*max(0, width-display_width(text)), 'panel_rule')


def contact_width(pitch: int, room: bool = False) -> int:
    return min(pitch-(2 if pitch >= 8 else 1), 24 if room else 10)


def contact_name(cell: dict[str, Any], width: int) -> str:
    name = str(cell.get("badge") or cell.get('label', ''))
    if display_width(name) > width-(2 if cell.get('dial') else 1):
        name = str(cell.get("stamp") or '')
    if display_width(name) > width-(2 if cell.get('dial') else 1):
        name = ''
    return name


def switchboard(cells: list[dict[str, Any]], width: int, side: int) -> list[Row]:
    """Expand the stamped names on the visible phones. No directory
    lookup and no inference about the voice at the other end.
    """
    phones = [cell for cell in cells if cell.get('dial')]
    if not phones:
        return []
    xs = [int(c['x']) for c in cells]
    span = contact_width((width+1)//(max(xs)-min(xs)+1))
    title = str(phones[0]['dial'])+' AT A PHONE'
    if display_width(title)+4 > side:
        return []
    rows = [heading(title, side)]
    for cell in phones:
        name = str(cell['label'])
        badge = contact_name(cell, span)
        if badge and badge.casefold() not in name.casefold().split():
            name = badge+'  '+name
        if display_width(name) > side:
            return []
        rows.append((name, 'paper_light'))
    return rows


def render_side(buffer: CellBuffer, body: dict[str, Any], layout: Layout, palette: Palette,
                cells: list[dict[str, Any]], marked_label: tuple[str, str] | None = None,
                *, contacts: bool = False, places_shown: bool = False) -> bool:
    """Terminal UI 3 l.608-611: RUNNER (with BODY), TARGET, NOW, NEAR, RIG, then JOB and ROOM.
    `marked_label` (#350 4f, from `job_label`): JOB's second row reads
    `<label>  marked` in place of the cost; None keeps it as today. True
    when that row is on screen."""
    area = layout.viewport
    side_x, side_w, height = layout.side.x, layout.side.width, area.height
    me = body.get("me", {})
    trace = float(me.get('trace', 0))
    integrity, integrity_max = me.get('integrity', 100), me.get('integrity_max', 100)
    mark = next((t for t in TRACE_THRESHOLDS if trace < t), None)
    risk = body.get("black_risk") and body.get("body_safety") == "safe"
    safety = str(body.get("body_safety", "")).upper()
    zone = str(body.get("body_zone", ""))
    body_text = ("BODY NPC RISK" if risk else
                 "BODY "+(place_name(zone, side_w-6-len(safety))+" " if zone else "")+safety)
    runner: list[Row] = [
        (f"INTEG {bar(integrity, integrity_max)} {display_number(integrity)}", "hp_ok"),
        (f"TRACE {bar(trace, 100, mark if mark == 50 else None)} {trace:g}", "ui_highlight"),
        # #350 4d: the next threshold's consequence (owner-approved, at most 21
        # cells). runner[2:] keeps it at every level and in last_resort.
        *([(truncate(str(me["trace_next"]), side_w), "warning")] if me.get("trace_next") else []),
        (body_text, "warning" if risk else "safety_"+str(body.get("body_safety", "safe")))]
    if "body_hp" in me:
        runner.append((f"HP {me['body_hp']}/{me['body_hp_max']}", "text"))
    if body.get("black_risk"):
        runner.append(("BLACK ICE / BODY RISK", "warning"))
    target_rows: list[Row] = []
    if target := body.get("runner_target"):
        suffix = f" {target['integrity_percent']}%" if target['burn_allowed'] else " PROTECTED"
        target_rows.append(("> "+truncate(target['name'], side_w-2-display_width(suffix))+suffix,
                            "warning" if target['burn_allowed'] else "muted"))
    sweeps: list[Row] = []
    for warning in body.get("sweep_warnings", []):
        cell = next((c for c in cells if c["id"] == warning["cell"]), None)
        where = str(cell.get("label", "")) if cell else "next cell"
        # The seconds first, so a word cut at the panel's edge keeps them.
        sweeps.append((f"SWEEP {warning['ticks']/10:.1f}s {where}", "warning"))
    now: list[Row] = list(sweeps)
    escape: list[Row] = []
    if me.get("escape_ticks") is not None:
        escape = [(f"ESCAPE {me['escape_ticks']/10:.1f}s", "warning"),
                  (f"Interruptions {me.get('interruptions', 0)}/3", "warning")]
        now += escape
    elif me.get("move_ticks"):
        now.append((f"LINK {me['move_ticks']/10:.1f}s", "muted"))
    if me.get("cast"):
        now.append((f"{me['cast']['name']} {me['cast']['ticks']/10:.1f}s", "ui_highlight"))
    guards = []
    if me.get("shield"):
        now.append((f"SHIELD {me['shield']['budget']:g} {me['shield']['name']}", "hp_ok"))
        guards.append(f"SHIELD {me['shield']['budget']:g}")
    if me.get("decoy", 0) > 0:
        now.append((f"DECOY {me['decoy']:g}", "ui_highlight"))
        guards.append(f"DECOY {me['decoy']:g}")
    events: list[Row] = [(str(plan['summary']), 'warning' if plan.get('warning') else 'ui_highlight')
                         for plan in (body.get('event') or {}).get('plans', [])]
    now += events
    if body.get('published_patrol'):
        now.append(('PATROL Q / journal', 'ui_highlight'))
    peers = body.get("presences", [])
    ordered = sorted(peers, key=lambda peer: peer.get("cell") != me.get("cell"))
    near: list[Row] = [("♦ "+str(peer.get("name", "Another runner")), peer.get("role", "text"))
                       for peer in ordered[:2 if len(ordered) > 3 else 3]]
    if len(ordered) > 3:
        near.append((f"+{len(ordered)-2} runners", "text"))
    beacons = body.get("beacons", [])
    if beacons:
        label = "BEACON "+beacons[0]["name"]
        if len(beacons) > 1:
            label = truncate(label, 16)+f" +{len(beacons)-1}"
        near.append((label, "player_crew"))
    crew = [r for r in body.get('crew', []) if not r.get('self')]
    if crew:
        near.append(('CREW / G', 'player_crew'))
        for member in crew[:2]:
            suffix = f" {member['hp_pct']}%"
            near += [(truncate(member['name'], side_w-len(suffix))+suffix, 'player_crew'), (str(member['zone']), 'muted')]
    near_compact: list[Row] = near[:1] if ordered else []
    if crew:
        ally = next((member for member in crew if member['name'] != me.get('name')), crew[0])
        suffix = f" {ally['hp_pct']}%"
        near_compact = [*near_compact, ('G '+truncate(ally['name'], side_w-2-len(suffix))+suffix, 'player_crew')]
    rig_rows = me.get("rig", [])

    def rig_lines(per_row: int) -> list[Row]:
        def label(r: dict[str, Any]) -> str:
            # "Empty" is the server's own empty slot; any other name with no
            # program of its own (inside a core, "Reserved by 1") is shown.
            name = str(r.get('name', 'Empty'))
            return f"{r['slot']} empty" if name == 'Empty' else f"{r['slot']} {name}"
        if per_row == 1:
            lines = []
            for r in rig_rows:
                left = label(r)
                loaded = r.get('program') is not None and str(r.get('name', 'Empty')) != 'Empty'
                right = f"{r['cd']:.1f}s" if r.get("cd") else ("ready" if loaded else "")
                pad = side_w-display_width(left)-display_width(right)
                lines.append((left+' '*max(1, pad)+right if right else left, "text"))
            return lines
        compact = [label(r)+(f" {r['cd']:.1f}s" if r.get("cd") else "") for r in rig_rows]
        width = (side_w-(per_row-1))//per_row
        packed_rows = []
        for index in range(0, len(compact), per_row):
            parts = [truncate(line, width) for line in compact[index:index+per_row]]
            packed_rows.append((' '.join(line+' '*(width-display_width(line)) for line in parts).rstrip(), "text"))
        return packed_rows

    objective = body.get('objective') or {}
    action, cost = str(objective.get('next_action', '')), str(objective.get('cost', ''))
    job = [(action, 'ui_highlight'),
           (cost, 'text') if marked_label is None
           else (job_marked(objective, marked_label[0], side_w, marked_label[1]), 'marked:text')] if objective else []
    if job and marked_label is None and not cost and display_width(action) > side_w:
        # #316 batch (7398929966 (2)): with no cost to show, the label wraps
        # into the cost row instead of being cut, so JOB stays two rows.
        first, *rest = wrapped(action, side_w)
        job = [(first, 'ui_highlight'), (' '.join(rest), 'ui_highlight')]
    job_head = [(action, 'ui_highlight')] if objective else []  # JOB at one row: today's cut label.
    job_wrap: list[Row] = []
    if job and (cost.strip() or marked_label is not None) and display_width(action) > side_w:
        # #316 stumble (b3) (presentation lead 7499961374): where the panel
        # has a free row, the action wraps at whole words to two rows before
        # JOB's second row; with none, today's ladder and its cut stay.
        first, *rest = wrapped(action, side_w)
        job_wrap = [(first, 'ui_highlight'), (' '.join(rest), 'ui_highlight'), job[1]]
    room = body.get('room')
    illustrated = isinstance(room, dict) and (room.get('cutaway') or room.get('insert') or body.get('exhibit'))
    room_rows = [(str(body.get("label", "")), "text")] if room is not None and not illustrated else []

    phone = body.get('handset')
    # Never displace a runner, even on a crowded district map.
    numbers = switchboard(cells, area.width-2, side_w) if contacts and not near and not phone else []
    if phone and not room_rows:
        room_rows = [(phone['key']+'  '+phone['name'], 'paper_light')]

    def section(name: str, rows: list[Row]) -> list[Row]:
        return [heading(name, side_w), *rows] if rows else []

    bars = (f"INTEG {display_number(integrity)}  TRACE {trace:g}", "hp_ok")
    escape_row: list[Row] = []
    if escape:
        escape_row = [(f"ESCAPE {me['escape_ticks']/10:.1f}s {me.get('interruptions', 0)}/3", 'warning')]
    elif me.get('move_ticks'):
        escape_row = [(f"LINK {me['move_ticks']/10:.1f}s", 'muted')]
    cast_row: list[Row] = [(f"{me['cast']['name']} {me['cast']['ticks']/10:.1f}s", 'ui_highlight')] if me.get('cast') else []
    guard_row: list[Row] = [(' '.join(guards), 'hp_ok')] if guards else []
    patrol_row: list[Row] = [('PATROL Q / journal', 'ui_highlight')] if body.get('published_patrol') else []

    def build(level: int, wrap: bool = False) -> list[Row]:
        """Level 0 is everything; each level gives up presentation first, then
        optional detail (terminal UI 3 l.619-621: persistent danger, body safety,
        cast/escape progress and the next trace consequence come first):
        1 ROOM; 2 JOB to one row; 3 NEAR compact; 4 NOW compact; 5 JOB;
        6 the two bars to one row; 7 TARGET, NOW and NEAR under one heading;
        8 without that heading. Whole rig names first, then two to a row.
        Each level gives up one thing, so the first that fits keeps every row
        it can (#316 batch, #364 item 2: ROOM goes before JOB's second row,
        technical lead's ruling (a))."""
        runner_rows = [bars, *runner[2:]] if level >= 6 else runner
        now_rows = now if level < 4 else [*sweeps, *escape_row, *cast_row, *guard_row, *events, *patrol_row]
        near_rows = near if level < 3 else near_compact
        # #350 4f: where JOB gives up a row, a drawn mark keeps its word: the
        # one row left is `… marked`, so colour is never alone on the map.
        job_rows = ((job_wrap if wrap else job) if level < 2 else job[1:] if level < 5 and marked_label is not None
                    else job_head if level < 5 else [])
        head = [heading('RUNNER', side_w), *runner_rows]
        if level < 7:
            head += [*section('TARGET', target_rows), *section('NOW', now_rows),
                     *section('NEAR', near_rows or ([] if level >= 3 or illustrated or phone or numbers
                                                   else [('nobody', 'muted')]))]
        else:
            shared = [*target_rows, *now_rows, *near_rows]
            head += shared if level >= 8 else section('NOW', shared)
        tail = [*section('JOB', job_rows), *(section('CALL' if phone else 'ROOM', room_rows) if level < 1 else [])]
        available = height-len(head)-len(tail)-1
        rig = next((lines for lines in (rig_lines(1), rig_lines(2)) if len(lines) <= available), None)
        if rig is None:
            return [heading('', side_w)]*(height+1)  # Doesn't fit at this level.
        return head+section('RIG', rig)+tail

    def last_resort() -> list[Row]:
        """#351 (technical lead, terminal UI 3 l.619-621): the rig packs three to
        a row first; then optional rows give way into "+n more": PATROL, events
        beyond the first, SHIELD/DECOY, then NEAR, then TARGET. RUNNER, body
        safety, black-ICE risk, every SWEEP, ESCAPE or LINK and the active cast
        are never dropped."""
        optional = [*guard_row, *events[1:], *patrol_row]  # Popped from the end.
        near_rows, target = list(near_compact), list(target_rows)
        dropped, per_row = 0, 2
        rig = rig_lines(per_row)

        def compose() -> list[Row]:
            more = [(f"+{dropped} more", 'warning')] if dropped else []
            return [heading('RUNNER', side_w), bars, *runner[2:], *target, *sweeps, *escape_row, *cast_row,
                    *events[:1], *optional, *near_rows, *more, *section('RIG', rig)]
        if len(compose()) > height:
            per_row = 3
            rig = rig_lines(per_row)
        while len(compose()) > height and (optional or near_rows or target):
            (optional or near_rows or target).pop()
            dropped += 1
        rows = compose()
        if len(rows) > height:
            # Only never-dropped rows are left (#351 review 7315889310): the rig
            # keeps its heading and says how many slots it can't show, never a
            # silent cut.
            shown_rows = rig[:max(0, len(rig)-(len(rows)-height)-1)]
            hidden = len(rig_rows)-min(len(rig_rows), len(shown_rows)*per_row)
            rig = [*shown_rows, (f"+{hidden} more slots", 'warning')]
            rows = compose()
        return rows

    level, status = next(((level, rows) for level, rows in enumerate(map(build, range(9))) if len(rows) <= height),
                         (None, None))
    status = status or last_resort()
    if level == 0 and job_wrap and len(wide := build(0, wrap=True)) == len(status)+1 <= height:
        status = wide  # Only a free row: the rig keeps its form.
    # A phone can occupy the end of the panel. Keep the public line
    # under the job and never trade a rig slot, cost or warning for it.
    if level == 0 and len(status) < height and (route := line_label(body, side_w)):
        status.insert(len(status)-len(room_rows)-int(bool(room_rows)), (route, 'paper_light'))
    if level == 0 and len(status)+len(numbers) <= height:
        status += numbers
    # The job and the rig have first use of these rows. On the plans
    # too small for *all* the place lines, show this room's public one
    # if it fits whole. Never add a caption to a Liar's unverified map.
    if (level == 0 and illustrated and not room_rows and not phone and not body.get('observation_label')
            and len(status)+2 <= height):
        label = [(body.get("label", ""), "text")]
        note = wrapped(room.get("place", ""), side_w)
        if not places_shown and len(status)+2+len(note) <= height:
            label += [(line, "muted") for line in note]
        status += section('ROOM', label)
    for index, (text, role) in enumerate(status[:height]):
        # S48e (presentation lead): a side-panel row too wide for the panel
        # is cut at a whole word, as terminal UI 6 cuts names (#261).
        text = str(text)
        shown = text if display_width(text) <= side_w else word_prefix(text, side_w)
        put_row(buffer, side_x, area.y+index, shown, role, palette)
        if role == 'panel_rule' and "ui_paper" in palette.roles:
            name = shown.strip("─ ")
            if name:
                buffer.put(side_x+2, area.y+index, name, palette.style("panel_label"))
    return any(role.startswith('marked:') for _, role in status[:height])
