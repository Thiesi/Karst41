"""Draw authorized cell coordinates and edges; no access or movement rules.

Terminal UI 3 (#350 4a, the canon pass): a faint dot field; cells are glyphs
by kind in the sector's light, never `(nn)` numbers; cores are buildings with
the core's initial in the owner's colour; a caption below the field says
where you are, then every link from there as an arrow and a name. The side
panel is in headed sections in canon's priority order.
"""

from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.chrome import short_name, word_prefix
from karst41.layout import Layout
from karst41.door.palette import Palette
from karst41.formatting import display_number

# The registry's characters (glyphs.json), for a body sent before #350 4a.
CELL_GLYPHS = {'lattice-cell': '■', 'lattice-cell-gated': '╪', 'lattice-cell-hidden': '∙',
               'lattice-cell-uplink': '∩', 'lattice-cell-descent': '∞', 'lattice-core-left': '▐',
               'lattice-core-right': '▌', 'lattice-field': '.', 'box2-h': '═', 'box2-v': '║',
               'box2-tl': '╔', 'box2-tr': '╗', 'box2-bl': '╚', 'box2-br': '╝'}
# CP437's four arrows; shipped sectors and cores link only along the grid.
ARROWS = {(0, -1): '↑', (-1, 0): '←', (1, 0): '→', (0, 1): '↓'}
CAPTION_ROWS = 2
BAR = 10
TRACE_THRESHOLDS = (50, 100)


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
    return name if display_width(name) <= width else short_name(name)


def caption(cells: list[dict[str, Any]], edges: list[dict[str, Any]], here_id: Any, width: int) -> list[str]:
    """Terminal UI 3 l.601-602: where you are, then every link as an arrow and a name, in 2 rows."""
    by_id = {cell['id']: cell for cell in cells}
    here = by_id.get(here_id)
    if here is None:
        return []
    # The place is the cell's name alone; the frame title already names the sector.
    place = str(here.get('label', ''))
    links = []
    for edge in edges:
        other = edge['b'] if edge['a'] == here_id else edge['a'] if edge['b'] == here_id else None
        if other not in by_id:
            continue
        dx, dy = int(by_id[other]['x'])-int(here['x']), int(by_id[other]['y'])-int(here['y'])
        step = (1 if dx > 0 else -1, 0) if abs(dx) >= abs(dy) else (0, 1 if dy > 0 else -1)
        links.append((list(ARROWS).index(step), ARROWS[step]+' '+str(by_id[other].get('label', ''))))
    groups = [text for _, text in sorted(links)]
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


def render_lattice(buffer: CellBuffer, body: dict[str, Any], layout: Layout, palette: Palette) -> None:
    area = layout.viewport
    columns, rows = body.get("layout_size", [8, 6])
    cells = body.get("cells", [])
    edges = body.get("edges", [])
    room = body.get("room")
    room_ice = room.get("ice", []) if isinstance(room, dict) else room
    glyphs = {**CELL_GLYPHS, **body.get("cell_glyphs", {})}
    me = body.get("me", {})
    # The field, then a 2-row caption; inside a core the room's contents follow.
    graph_height = max(4, area.height-5-CAPTION_ROWS) if room is not None else area.height-CAPTION_ROWS-1
    spacing = (graph_height-3)//max(1, rows-1)
    positions = {c["id"]: (area.x+2+int(c["x"])*(area.width-5)//max(1, columns-1),
                           area.y+1+int(c["y"])*spacing) for c in cells}
    building = room is None and spacing >= 4  # Room for ╔═╗ ║T║ ╚═╝; else ▐T▌ (l.595-598).
    for y in range(area.y, area.y+graph_height):
        for x in range(area.x+1, area.x+area.width-1, 2):
            buffer.put(x, y, glyphs['lattice-field'], palette.style("muted"))
    for edge in edges:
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
    peers = body.get("presences", [])
    for cell in cells:
        x, y = positions[cell["id"]]
        reverse = cell["id"] == me.get("cell")
        if cell["kind"] == "core_entrance":
            role = "muted" if cell.get("offline") else owner_role(cell.get("owner"), palette)
            style = palette.style(role, reverse=reverse)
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
            buffer.put(x, y, cell_glyph(cell, glyphs), palette.style(role, reverse=reverse))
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
    for index, text in enumerate(lines):
        buffer.put(area.x+1, area.y+graph_height+index, text, palette.style("title" if index == 0 else "text"))
    render_side(buffer, body, layout, palette, cells)
    if room is not None:
        selected = next((row for row in room_ice if row["id"] == me.get("target")), next(iter(room_ice), None))
        details = [("ROOM / "+str(body.get("label", "")), "title")]
        if selected:
            phase = selected['phase']
            if selected.get('warning_ticks'):
                phase += f" {selected['warning_ticks']/10:.1f}s"
            details += [(f"{'>' if selected['id'] == me.get('target') else 'Tab'} {selected['name']} "
                         f"{display_number(selected['integrity'])}/{display_number(selected['maximum'])} [{phase}]", "warning"),
                        (f"{selected['role']} / {selected['trigger']} / {display_number(selected['damage'])} integrity, "
                         f"{selected['meat']} body damage", "text"),
                        (str(selected['counter']), "muted")]
        else:
            data_count = len(room.get("data", [])) if isinstance(room, dict) else 0
            controls_count = len(room.get("controls", [])) if isinstance(room, dict) else 0
            details += [(f"No active defender. E inspects {data_count} data / {controls_count} controls.", "text")]
        top = area.y+graph_height+max(CAPTION_ROWS, len(lines))
        for index, (text, role) in enumerate(details[:max(0, area.y+area.height-top)]):
            buffer.put(area.x+1, top+index, truncate(text, area.width-2), palette.style(role))
    transition = body.get("transition")
    if transition:
        text = ("Cells resolve" if transition["direction"] == "in" else "Your body returns")+"."*transition["frame"]
        buffer.put(area.x+1, area.y, truncate(text, area.width-2), palette.style("title"))


Row = tuple[str, str]


def heading(name: str, width: int) -> Row:
    text = '─ '+name+' '
    return (text+'─'*max(0, width-display_width(text)), 'panel_rule')


def render_side(buffer: CellBuffer, body: dict[str, Any], layout: Layout, palette: Palette,
                cells: list[dict[str, Any]]) -> None:
    """Terminal UI 3 l.608-611: RUNNER (with BODY), TARGET, NOW, NEAR, RIG, then JOB and ROOM."""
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
    crew = body.get('crew', [])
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
    job = [(str(objective.get('next_action', '')), 'ui_highlight'),
           (str(objective.get('cost', '')), 'text')] if objective else []
    room_rows = [(str(body.get("label", "")), "text")] if body.get("room") is not None else []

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

    def build(level: int) -> list[Row]:
        """Level 0 is everything; each level gives up presentation first, then
        optional detail (terminal UI 3 l.619-621: persistent danger, body safety,
        cast/escape progress and the next trace consequence come first):
        1 ROOM, and JOB to one row; 2 NEAR compact; 3 NOW compact; 4 JOB;
        5 the two bars to one row; 6 TARGET, NOW and NEAR under one heading;
        7 without that heading. Whole rig names first, then two to a row."""
        runner_rows = [bars, *runner[2:]] if level >= 5 else runner
        now_rows = now if level < 3 else [*sweeps, *escape_row, *cast_row, *guard_row, *events, *patrol_row]
        near_rows = near if level < 2 else near_compact
        job_rows = job if level < 1 else job[:1] if level < 4 else []
        head = [heading('RUNNER', side_w), *runner_rows]
        if level < 6:
            head += [*section('TARGET', target_rows), *section('NOW', now_rows),
                     *section('NEAR', near_rows or ([] if level >= 2 else [('nobody', 'muted')]))]
        else:
            shared = [*target_rows, *now_rows, *near_rows]
            head += shared if level >= 7 else section('NOW', shared)
        tail = [*section('JOB', job_rows), *(section('ROOM', room_rows) if level < 1 else [])]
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

    status = next((rows for rows in map(build, range(8)) if len(rows) <= height), None) or last_resort()
    for index, (text, role) in enumerate(status[:height]):
        # S48e (presentation lead): a side-panel row too wide for the panel
        # is cut at a whole word, as terminal UI 6 cuts names (#261).
        text = str(text)
        shown = text if display_width(text) <= side_w else word_prefix(text, side_w)
        buffer.put(side_x, area.y+index, shown, palette.style(role))
