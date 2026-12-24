"""The Lattice as the lit wiring under the street.

This field gets just the cells, rooms, neighbours and annotations in the
caller view. It owns no map or fog memory. Every cut and the moving pulse
share the same edges. The surrounding view keeps the danger and trace rules.
"""

from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.chrome import panel_names
from karst41.door.palette import Palette
from karst41.door.present.paint import Paint
from karst41.door.views import lattice as wire
from karst41.layout import Rect

View = dict[str, Any]
Points = dict[str, tuple[int, int]]
Boxes = dict[str, tuple[int, int, int, int]]
DARK = "wire_depth"
SLOT = "wire_seat"
CURRENT = "wire_pearl"
FILED = "You have the public lines. No lift needed."


def centered(text: str, width: int) -> str:
    fitted = truncate(text, width, ellipsis=False)
    left = width - display_width(fitted)
    return ' '*(left//2) + fitted + ' '*(left-left//2)


def light(body: View, palette: Palette) -> str:
    theme = body.get('theme') or ''
    return theme if theme.startswith("wire_") and theme in palette.roles else "guide_blue"


def strip(buf: CellBuffer, rect: Rect, palette: Palette, active: str, bottom: bool = False,
          song: View | None = None) -> None:
    """Cut ends of ribbon cable. Confined to spare rows outside the diagram."""
    if rect.height <= 0:
        return
    if song:
        # The severed ends find the same note. Two inversions of a
        # standing wave. No contacts or live wires in this part of the cut.
        for i in range(rect.width):
            k = (i+song['beat']*3) % 30
            depth = min(k, 30-k) * (rect.height-1) // 15
            y = rect.bottom-1-depth if bottom else rect.y+depth
            ink = ('wire_rose' if k < 2 else CURRENT if 14 <= k <= 16 else 'wire_shell')
            buf.put(rect.x+i, y, '▀' if bottom else '▄', palette.style(ink, bg=DARK))
            tip = (rect.bottom-1 if bottom else rect.y)+(-1 if bottom else 1)*(rect.height-1-depth)
            if y != tip:
                buf.put(rect.x+i, tip, '▄' if bottom else '▀', palette.style('wire_trace', bg=DARK))
        return
    for i in range(0, rect.width-1, 3):
        length = 1 + ((i*11 + i*i//7 + (7 if bottom else 0)) % rect.height)
        x = rect.x+i
        for j in range(length):
            y = rect.bottom-1-j if bottom else rect.y+j
            tip = j == length-1
            if tip:
                buf.put(x, y, '▄' if bottom else '▀',
                        palette.style(active if i % 4 == 0 else 'wire_trace', bg=DARK))
            elif j == 0 or i % 4 != 0:
                buf.put(x, y, '░▒', palette.style('wire_trace', bg=SLOT))
            else:
                buf.put(x, y, ' ░', palette.style('wire_trace', bg=DARK))


def margins(buf: CellBuffer, body: View, rect: Rect, lo: int, hi: int, palette: Palette,
            paint: Paint | None, ink: str, song: View | None) -> None:
    """A pair of engravings, clear of the tallest cabinet and its feet.

    Both halves carry the same public scene for everyone on this circuit.
    The song still takes the cut ends. Keep the wiring on a missing plate.
    """
    top = Rect(rect.x, rect.y, rect.width, lo-rect.y-2)
    foot = Rect(rect.x, hi+3, rect.width, rect.bottom-hi-3)
    name = 'gallery-'+str(body.get('sector', ''))
    book = None
    if not song and paint and body.get('gallery') and max(top.height, foot.height) >= 2:
        book = paint.pictures.page(name, body['gallery'])
    for below, area in enumerate((top, foot)):
        if area.height <= 0:
            continue
        if book and area.height >= 2 and (source := book.sources.get(name)):
            small = area.height < len(source.rows)//4-1
            plate = book.get(name, 1 if small else len(source.rows))
            if plate and (plate.height-1) % 2 == 0:
                height = (plate.height-1)//2
                w, h = min(area.width, plate.width), min(area.height, height)
                x = area.x+(area.width-w)//2
                y = area.bottom-h if below else area.y
                buf.blit(plate, (plate.width-w)//2, below*height+(height-h)//2, x, y, w, h)
                continue
        strip(buf, area, palette, ink, bool(below), song)


def pulse(buf: CellBuffer, line: Rect, paint: Paint, transition: View) -> None:
    """Three contacts running along the seam. Never cover the caller's
    location, warnings or log. The sky and map stay live during return.
    """
    down = transition['direction'] == 'in'
    tip = transition['frame'] * (line.height-1) // 3
    for i, (sign, ink) in enumerate(zip('█▓▒░', (CURRENT, 'wire_sea', 'wire_sea', 'wire_trace'))):
        n = tip-i
        if 0 <= n < line.height:
            y = line.y+n if down else line.bottom-1-n
            if buf.cells[y][line.x].glyph == '│':
                buf.put(line.x, y, sign, paint.palette.style(ink, bg=DARK))


def contact(body: View) -> tuple[str, str, str]:
    """The next key depends on what the runner has actually selected."""
    room, me, lesson = body["room"], body["me"], body["wire_lesson"]
    target = next((ice for ice in room['ice'] if ice['id'] == me.get('target')), None)
    if cast := me.get("cast"):
        return (cast["name"].upper(), f"Hold   {cast['ticks']/10:.1f} s", "B cancels the action")
    if room['data'] and room['data'][0].get('recorded'):
        if lesson.get("private_copy"):
            return ("COPIED", "B    Take it upstairs",
                    "After naming, Q then J reads it." if lesson["naming"] else "Q then J reads it upstairs.")
        return ("ON FILE", lesson["open"]+"    Read the sheet here", "B takes you back upstairs.")
    if room['ice']:
        if lesson.get('spent'):
            return ("SPENT", lesson['open']+"    Open the room", "Choose the file, then Enter.")
        if not target:
            return ("LIVE WIRE", lesson['select']+"  Select the Tripwire", "Only your link takes damage.")
        pick = next((r for r in me['rig'] if r.get('program') == 'prg_pick'), None)
        if pick:
            return ("TARGETED", f"{pick['slot']}    Cast Pick", "Let it land before you move.")
        return ("TARGETED", "R    Check your programs", "An attack breaks the wire.")
    return ("WIRE CLEAR", lesson['open']+"    Open the room", "Enter copies it. Hold still.")


def practice(buf: CellBuffer, rect: Rect, paint: Paint, body: View) -> None:
    palette = paint.palette
    width = 38 if rect.width >= 79 and rect.height >= 16 else 18
    left = rect.x + (rect.width-width)//10
    height = min(9, rect.height) if width == 18 else rect.height
    hand = Rect(left, rect.y+(rect.height-height)//2, width, height)
    if not paint.pictures.draw(buf, 'wire-hand', hand):
        # A newer server can omit an oversized illustration set.
        for j in range(1, hand.height-1):
            glyph = "╔"+"═"*(width-6)+"╗" if j == 1 else "╚"+"═"*(width-6)+"╝" if j == hand.height-2 else (
                "║"+"░"*(width-6)+"║")
            buf.put(left+2, hand.y+j, glyph, palette.style("wire_sea", bg=DARK))
    state, command, note = contact(body)
    live = bool(body['room']['ice']) and not body['wire_lesson'].get('spent')
    accent = 'wire_red' if live else 'wire_sea'
    if live:
        y = rect.y+rect.height//2
        buf.put(left, y, '╞'+'═'*(width-2)+'╡', palette.style(accent, bg=DARK))
    else:
        for dy, ends in ((1, '┌┐'), (rect.height-2, '└┘')):
            for dx, sign in ((0, ends[0]), (width-1, ends[1])):
                buf.put(left+dx, rect.y+dy, sign, palette.style(accent, bg=DARK))
    x = hand.right+2
    w = rect.right-x-1
    top = rect.y+max(0, (rect.height-10)//2)

    def put(at: int, text: str, role: str, *, reverse: bool = False) -> None:
        if at < rect.bottom:
            buf.put(x, at, truncate(text, w), palette.style(role, reverse=reverse, bg=DARK))

    label = body['room']['data'][0]['label'] if body['room']['data'] else body.get('label', '')
    put(top, "PRACTICE  /  "+state, accent)
    put(top+2, label.upper(), "title")
    put(top+3, "▀" * min(w, display_width(label)), "wire_trace")
    put(top+5, "  "+command+"  ", CURRENT, reverse=True)
    for i, line in enumerate(wire.wrapped(note, w)):
        put(top+7+i, line, "text")
    if rect.bottom-top >= 13 and w >= 38:
        put(top+11, "That red line is the alarm." if live
            else "You can feel the nurse's fingers.", "wire_shell")


def presence(body: View, cid: str) -> str:
    for peer in body.get("presences", ()):
        if peer['cell'] == cid:
            return peer.get("marker_role", "player_neutral")
    if any(b['cell'] == cid for b in body.get('beacons', ())):
        return "player_crew"
    return ""


def grid(cells: list[View], rect: Rect, room: bool) -> tuple[Points, int, int]:
    """Scale the occupied span. Holes retain their coordinates, never a link."""
    xs, ys = [int(c['x']) for c in cells], [int(c['y']) for c in cells]
    left, top = min(xs), min(ys)
    cols, rows = max(xs)-left+1, max(ys)-top+1
    dx = (rect.width+1)//cols
    # Never squeeze an adjacent pair so close that its link disappears.
    dy = min((rect.height-2)//max(1, rows-1), 5 if not room else 6)
    if dx < 5 or dy < 1:
        return {}, 0, 0
    # Distribute spare columns between the contacts. Leave the first
    # row above the wiring for the names of the buildings on that run.
    offset = rect.x + (dx-1)//2
    span = rect.width+1-dx
    # On a low screen give a three-bank district one whole view of
    # the street overhead. Keep at least two cells between contacts.
    if not room and rows == 3 and 14 <= rect.height <= 21:
        dy = min(5, (rect.height-8)//2)
        start_y = rect.y+6
    else:
        if not room and rows == 4 and 21 <= rect.height <= 25:
            dy = 4
        start_y = rect.y+max(1, (rect.height-1-(rows-1)*dy)//2)
    return ({c['id']: (offset+(int(c['x'])-left)*span//max(1, cols-1),
                       start_y+(int(c['y'])-top)*dy) for c in cells}, dx, dy)


def link(buf: CellBuffer, body: View, palette: Palette, edge: View,
         path: list[tuple[int, int]], vertical: bool, on_line: bool = False) -> None:
    near = body['me'].get('cell') in (edge['a'], edge['b'])
    kind = edge['kind'] if edge['kind'] in ('gated', 'hidden') else 'open'
    glyph = body['edge_glyphs'][kind][int(vertical)]
    fg = CURRENT if near else light(body, palette) if kind != 'open' else 'wire_shell'
    if on_line and kind == 'open':
        fg = 'paper_light'
    style = palette.style(fg, bg=DARK)
    for x, y in path:
        buf.put(x, y, glyph, style)


def plate(cell: View, width: int, glyphs: dict[str, str], here: bool, core: bool) -> str:
    if core:
        return (glyphs['lattice-core-left']+wire.core_initial(cell)+glyphs['lattice-core-right'])
    icon = wire.cell_glyph(cell, glyphs)
    if cell.get('kind') == 'room':
        label = str(cell.get('label') or '')
        words = label.split()
        left = width - int(here)
        name = words[-1] if display_width(label) > left and words else label
        return ('@' if here else '') + centered(name.upper(), left)
    if here:
        return centered('@ YOU' if width >= 5 else '@', width)
    name = wire.contact_name(cell, width)
    if cell.get('dial'):
        icon = cell['dial'] if display_width(cell['dial']) == 1 else '+'
        return centered(icon+':'+name, width)
    gap = ' ' if display_width(name)+2 <= width else ''
    return centered(icon+gap+name, width)


def counterfoil(buf: CellBuffer, lines: list[str], space: Rect, palette: Palette) -> bool:
    """A personally filed exhibit. Leave the threat, routes and trace in place."""
    w, h = max(map(display_width, lines)), len(lines)
    margin = min(3, (space.width-w)//2)
    if margin < 0 or space.height < h:
        return False
    x = space.x+margin
    y = space.y+(space.height-h)//2
    for j, line in enumerate(lines):
        paper = CURRENT if not j else "paper_light"
        stamp = palette.style(paper, bg=DARK, reverse=True)
        buf.fill(x-margin, y+j, w+2*margin, 1, stamp)
        buf.put(x, y+j, line, stamp)
        if margin >= 2:
            for i in (x-margin, x+w+margin-1):
                buf.put(i, y+j, "·", stamp)
    full = y+h+1 < space.bottom and space.width >= display_width(FILED)
    short = "No lift needed. Upstairs Q then J"
    note = ("Journal upstairs   Q then J" if full or space.width < display_width(short)
            else short)
    if y+h < space.bottom and space.width >= display_width(note):
        buf.put(x-margin, y+h, note, palette.style(CURRENT, bg=DARK))
    if full:
        buf.put(x-margin, y+h+1, FILED, palette.style("paper_light", bg=DARK))
    return True


def key(buf: CellBuffer, body: View, space: Rect, palette: Palette,
        glyphs: dict[str, str], paint: Paint | None = None) -> None:
    """A legend on the end of the last, short bank of contacts."""
    if space.width < 18 or space.height < 2:
        return
    me = body['me']
    cell = next((c for c in body['cells'] if c['id'] == me.get('cell')), None)
    if not cell or me.get('move_ticks'):
        return
    x, w = space.x, space.width
    rows = []
    room = body.get('room')
    if isinstance(room, dict):
        if body.get('observation_label'):
            return
        if body.get('exhibit') and counterfoil(buf, body['exhibit'], space, palette):
            return
        if room.get('insert'):
            if (paint and w >= 54 and space.height >= 6
                    and paint.pictures.draw(buf, room['insert'], space)):
                return
            rows = [(s, "paper_light") for s in wire.wrapped(room.get("heading", ""), w)]
        if room.get('data') or room.get('controls'):
            rows.append(("E   Inspect the room", CURRENT))
        if room.get('ice') and not me.get('target'):
            rows.append(("Tab   Target a defender", "warning"))
    elif survey := body.get('survey_key'):
        rows = [('Survey', 'text'), (survey+'   Record here', CURRENT)]
    elif phone := body.get('handset'):
        rows = [(phone['title'] or cell['label'], 'paper_light'),
                ("A receiver clicks.", "text")]
    elif cell.get('kind') == 'core_entrance':
        tier = cell.get('tier')
        state = ('No line fitted' if cell.get('placeholder') else
                 'Link offline' if cell.get('offline') else 'E   Inspect entrance')
        rows = [(f'Core    Tier {tier}' if tier is not None else 'Core', 'text'), (state, CURRENT)]
    elif cell.get('uplink'):
        rows = [('Uplink', 'text'), ('E   Change districts', CURRENT)]
    else:
        example = next((wire.core_initial(c) for c in body['cells']
                        if c['kind'] == 'core_entrance' and not (c.get('offline') or c.get('placeholder'))), None)
        if not example:
            return
        rows = [(glyphs['lattice-cell-uplink'] + ' Uplink   ' + glyphs['lattice-cell-gated'] + ' Gated', 'text'),
                (glyphs['lattice-core-left']+example+glyphs['lattice-core-right']+' E at core', CURRENT)]
    drawing = cell.get('drawing') if room else None
    if not rows:
        if paint and drawing:
            paint.pictures.draw(buf, drawing, space)
        return
    if len(rows) > space.height or any(display_width(s) > w for s, _ in rows):
        return
    # The street's emblem uses the vacant end of this bank, with room
    # for the entire key on the same line. Never take space from a link.
    emblem = body.get('cable_picture') if not room and body.get('cable') else None
    if paint and emblem and space.height >= 3:
        width = min(22, w // 2, w - max(display_width(s) for s, _ in rows) - 2)
        if width >= 14 and paint.pictures.draw(buf, emblem, Rect(x, space.y, width, space.height)):
            x += width+2
    y = space.y+(space.height-len(rows))//2
    spare = space.height - len(rows)
    if (paint and drawing and spare >= 2
            and paint.pictures.draw(buf, drawing, Rect(x, space.y, w, spare))):
        y = space.y+spare
        x += (w-max(display_width(s) for s, _ in rows))//2
    elif y > space.y:
        buf.put(x, y-1, '▀'*min(11, w), palette.style(light(body, palette), bg=DARK))
    for j, (s, role) in enumerate(rows):
        buf.put(x, y+j, s, palette.style(role, bg=DARK))


def pendant(buf: CellBuffer, strip: Rect, paint: Paint, ink: str, picture: str) -> None:
    """A full bank has no key. Hang its seal among the cut ends below."""
    width = min(30, strip.width//3)
    if width < 14 or strip.height < 3:
        return
    x = strip.x+(strip.width-width)//2
    box = Rect(x+2, strip.y, width-4, strip.height)
    palette = paint.palette
    if picture not in paint.pictures.sources:
        return
    buf.fill(x-1, strip.y, width+2, strip.height, palette.style(bg=DARK))
    paint.pictures.draw(buf, picture, box)
    for j in range(strip.height):
        style = palette.style(ink if j == strip.height//2 else 'wire_trace', bg=DARK)
        buf.put(x, strip.y+j, '▐', style)
        buf.put(x+width-1, strip.y+j, '▌', style)


def socket(buf: CellBuffer, cell: View, x: int, y: int, dx: int, dy: int, rect: Rect,
           palette: Palette, fg: str, fixed: bool, peer: str, here: bool) -> None:
    """Cut the shoulders around the contact. Leave the vertical live wire
    at x and each end of the horizontal link. Only the jambs touch a peer.
    """
    if dy < 3 or cell.get('offline') or cell.get('placeholder'):
        return
    wide = dx >= 10

    def put(offset: int, row: int, sign: str, role: str, paper: str = DARK) -> None:
        if rect.y <= y+row < rect.bottom:
            buf.put(x+offset, y+row, sign, palette.style(role, bg=paper))

    shade = 'wire_trace'
    if cell['kind'] == 'core_entrance':
        tier = cell.get('tier') or 0
        for side in (-1, 1):
            if wide:
                put(side*4, 0, '▌' if side < 0 else '▐', fg, SLOT)
                put(side*3, 0, '░', shade, SLOT)
                if (side < 0 and not here) or (side > 0 and not peer):
                    put(side*2, 0, ' ', fg, SLOT)
            if wide and dy >= 4:
                put(side*4, -2, '▄', shade)
                put(side*3, -2, '▄' if tier < 3 else '▀', fg)
                put(side*2, -2, '▀', shade)
                put(side, -2, '▄' if tier < 2 else '▀', shade)
                if not fixed:
                    put(side*4, 1, '█', fg, SLOT)
                    for pin in (1, 2, 3):
                        put(side*pin, 1, '▀', shade, SLOT)
            elif dy == 3:
                light = 'objective_mark' if fixed else fg
                put(side, 1, '▀', light)
                put(side*2, 1, '▄' if tier > 2 else '▀', light if tier else shade)
        if wide and dy >= 5:
            for i, pin in enumerate((-3, -1, 1, 3)):
                put(pin, 2, '▀', fg if i < tier else shade)
    elif here and dy == 3:
        for i in (-2, -1, 1, 2):
            put(i, 1, '▀', CURRENT)
            put(i, -1, '▄', CURRENT)
    elif not here and cell.get('dial'):
        if y > rect.y and buf.cells[y-1][x].glyph == ' ':
            put(0, -1, '▀', fg)
        for side in (-1, 1):
            put(side*2, -1, '▄', fg)
            put(side, -1, '▀', fg)
            if wide and dy >= 4:
                put(side*3, -1, '▄', fg)
                put(side*3, 1, '▀', shade)
    elif not here and cell.get('uplink') and wide and dy >= 4:
        for side in (-1, 1):
            put(side*3, -1, '▄', fg)
            put(side*2, -1, '▀', shade)


def district(buf: CellBuffer, body: View, rect: Rect, glyphs: dict[str, str],
             palette: Palette, marked: set[Any], paint: Paint | None = None) -> bool:
    cells, me = body['cells'], body['me']
    room = body.get('room') is not None
    positions, dx, dy = grid(cells, rect, room)
    if (not positions or dy < 2 or any(
            edge['a'] in positions and edge['b'] in positions
            and all(a != b for a, b in zip(positions[edge['a']], positions[edge['b']]))
            for edge in body.get('edges', ()))):
        return False
    ink = light(body, palette)
    buf.fill(rect.x, rect.y, rect.width, rect.height, palette.style(bg=DARK))
    lo, hi = min(y for _, y in positions.values()), max(y for _, y in positions.values())
    song = (body.get('event') or {}).get('song')
    margins(buf, body, rect, lo, hi, palette, paint, ink, song)
    occupied: set[tuple[int, int]] = set()
    line = wire.public_line(body)
    run = {frozenset((a, b)) for a, b in zip(line, line[1:])}
    for edge in body.get('edges', ()):
        if edge['a'] not in positions or edge['b'] not in positions:
            continue
        ax, ay = positions[edge['a']]
        bx, by = positions[edge['b']]
        if ay == by:
            path = [(x, ay) for x in range(min(ax, bx)+1, max(ax, bx))]
        elif ax == bx:
            path = [(ax, y) for y in range(min(ay, by)+1, max(ay, by))]
        else:
            continue
        guided = bool(run) and frozenset((edge['a'], edge['b'])) in run
        link(buf, body, palette, edge, path, ax == bx, guided)

    for cell in cells:
        cid = cell['id']
        x, y = positions[cid]
        here = cid == me.get('cell')
        core = cell['kind'] == 'core_entrance'
        fixed = cid in marked and not here
        peer = presence(body, cid)
        fg = wire.owner_role(cell.get('owner'), palette) if core else ink
        if cell.get('dial'):
            fg = 'paper_light'
        if cell.get('offline'):
            fg = 'muted'
        width = wire.contact_width(dx, room)
        value = plate({**cell, 'label': body.get('label', '')} if room and here else cell,
                      width-int(bool(peer)), glyphs, here, core)
        w = display_width(value)
        # Reserve the visitor's diamond *inside* the contact. In a
        # seven-column pitch rounding outwards can eat the only link.
        xx = x-1 if core else x-(w+int(bool(peer)))//2
        if fixed:
            style = palette.style('objective_mark_fg', bg='objective_mark')
        elif here:
            style = palette.style(CURRENT, reverse=True, bg=DARK)
        else:
            style = palette.style(fg, bg='wire_slot' if cell.get('uplink') else SLOT)
        buf.put(xx, y, value, style)
        occupied.update((xx+i, y) for i in range(w))
        if core and here:
            mark_x = x-2 if dx >= 6 or not peer else x-1
            buf.put(mark_x, y, '@', style)
            occupied.add((mark_x, y))
        elif not here and not fixed and not cell.get('offline'):
            if core:
                # The jambs carry the owner's paint. Keep the letter
                # clear even with dark blue on an ANSI black ground.
                buf.put(x, y, value[1], palette.style(CURRENT, bg=SLOT))
            elif not room and not cell.get('dial') and palette.tier == '16':
                # Keep the sector light on the contact, not on tiny type.
                name = value.strip()[1:].strip()
                if name:
                    offset = display_width(value[:value.rindex(name)])
                    buf.put(xx+offset, y, name, palette.style(CURRENT, bg=SLOT))
        if peer:
            buf.put(xx+w, y, '♦', palette.style(peer, bg=DARK))
            occupied.add((xx+w, y))
        if core and dy >= 3 and y > rect.y:
            label = 'OFF' if cell.get('offline') else str(cell.get('badge') or cell.get('label', ''))
            if display_width(label) > width:
                label = str(cell.get('stamp') or wire.core_initial(cell))
            band = centered(label, width)
            bar = "▀"*width
            buf.put(x-width//2, y-1, band, palette.style(CURRENT if here else 'text', bg=SLOT, reverse=here))
            occupied.add((x, y-1))
            if dy >= 4 and y+1 < rect.bottom:
                buf.put(x-width//2, y+1, bar, style if fixed else palette.style(fg, bg=DARK))
                occupied.add((x, y+1))
        if not room:
            socket(buf, cell, x, y, dx, dy, rect, palette, fg, fixed, peer, here)
        if (room and cell["kind"] == "room" and dy >= 3 and y > rect.y
                and display_width(str(body.get('label') if here else cell['label']))+int(here) > w):
            label = str(body.get("label") if here else cell['label'])
            head = label.rpartition(" ")[0]
            if head:
                buf.put(xx, y-1, centered(head.upper(), w), style)
                occupied.add((x, y-1))
        elif here and dy >= 4 and not core and rect.y < y < rect.bottom-1:
            buf.put(xx, y-1, "▄"*w, palette.style(CURRENT, bg=DARK))
            buf.put(xx, y+1, "▀"*w, palette.style(CURRENT, bg=DARK))
            occupied.update(((x, y-1), (x, y+1)))

    # A key for reading the last bank, only in space outside its wiring.
    bank = [x for x, y in positions.values() if y == hi]
    if len(cells) > len(bank) and dy >= 3 and not body.get('sweep_warnings'):
        end = max(bank)+(dx+1)//2+2
        before = max(y for _, y in positions.values() if y != hi)
        bottom = min(hi+2, rect.bottom)
        free = Rect(end, before+2, rect.right-end-1, bottom-before-2)
        key(buf, body, free, palette, glyphs, paint)
        if (free.width < 18 and not room and paint and not song and not me.get('move_ticks')
                and body.get('cable') and body.get('cable_picture')):
            pendant(buf, Rect(rect.x, hi+3, rect.width, rect.bottom-hi-3),
                    paint, ink, body['cable_picture'])
    route = [at for at in wire.travel_path(body, positions, None) if at not in occupied]
    wire.render_travel(buf, body, route, glyphs, palette)
    return True


def lift_label(body: View) -> str:
    """Only for a single exposed file. Risk and a choice need inspection."""
    room = body['room']
    if (len(room.get('data', ())) != 1 or room.get('ice') or room.get('controls')
            or body.get('black_risk') or body.get('observation_label') or body.get('sweep_warnings')
            or body['me'].get('move_ticks') or body['me'].get('cast')):
        return ''
    source = room['data'][0]
    if source.get('recorded'):
        return 'Already taken'
    if (not source.get('available') or source.get('requires_contract')
            or 'trace_now' not in source or 'cast_seconds' not in source):
        return ''
    return f"Lift {source['cast_seconds']:g}s  +{source['trace_now']:g} trace"


def panels(buf: CellBuffer, body: View, rect: Rect, glyphs: dict[str, str],
           paint: Paint, marked: set[Any], boxes: Boxes) -> None:
    """A floor plan is opt-in. The drawer under each label holds that
    room's published place line and only the occupied room's contents.
    """
    palette = paint.palette
    cells = {c['id']: c for c in body['cells']}
    here = body['me'].get('cell')
    buf.fill(rect.x, rect.y, rect.width, rect.height, palette.style(bg=DARK))
    for edge in body.get('edges', ()):
        if edge['a'] not in boxes or edge['b'] not in boxes:
            continue
        (ax, ay, aw, ah), (bx, by, bw, bh) = sorted((boxes[edge['a']], boxes[edge['b']]))
        if ay == by:
            path = [(x, ay+ah//2) for x in range(ax+aw, bx)]
        elif ax == bx:
            path = [(ax+aw//2, y) for y in range(ay+ah, by)]
        else:
            continue
        link(buf, body, palette, edge, path, ax == bx)
    wire.render_travel(buf, body, wire.travel_path(body, {}, boxes), glyphs, palette)
    show = wire.places_fit(body, boxes, glyphs)
    last = max(pos[1] for pos in boxes.values())
    x0 = max(x+w for x, y, w, h in boxes.values() if y == last) + 4
    key(buf, body, Rect(x0, last, rect.right-x0, rect.bottom-last), palette, glyphs, paint)
    ink = light(body, palette)
    # Share the side panel's whole-word and collision rules. Leave the
    # full address with the links. A visitor never covers the last letter.
    peers = {cid: presence(body, cid) for cid in boxes}
    names = [str(body.get('label') if cid == here else cells[cid].get('label', '')).upper()
             for cid in boxes]
    budgets = [box[2] - 2 - int(bool(peers[cid])) - (2 if cid == here else 0)
               for cid, box in boxes.items()]
    for (cid, (x, y, w, h)), name in zip(boxes.items(), panel_names(names, budgets)):
        cell, active = cells[cid], here == cid
        fg = CURRENT if active else ink
        fill = 'wire_slot' if active else SLOT
        rim = (palette.style('objective_mark_fg', bg='objective_mark') if cid in marked
               else palette.style(fg if active else 'wire_trace', bg=fill))
        buf.fill(x+1, y+1, w-2, h-2, palette.style(bg=fill))
        buf.put(x, y, '▌' + '▀'*(w-2) + '▐', rim)
        buf.put(x, y+h-1, '▌' + '▄'*(w-2) + '▐', rim)
        for i in range(1, h-1):
            buf.put(x, y+i, '▌', rim)
            buf.put(x+w-1, y+i, '▐', rim)
        title = ('@ ' if active else '') + name
        letter = CURRENT if palette.tier == '16' else fg
        peer = peers[cid]
        label = centered(title, w-2-int(bool(peer)))
        buf.put(x+1, y, label, palette.style(letter, bg=fill, reverse=active))
        if peer:
            buf.put(x+w-2, y, '♦', palette.style(peer, bg=fill))
        # As in the original plan, all the places have to fit. Otherwise
        # draw the contacts and the current data, which remain actionable.
        inner, cap = w-4, h-2
        lines = ([(text, 'text') for text in wire.wrapped(str(cell.get('place', '')), inner)]
                 if show else [])
        if active:
            lines += wire.contents(body['room'], glyphs)
            if lines and (quote := lift_label(body)):
                text, role = lines[-1]
                if display_width(text+quote)+2 <= inner:
                    lines[-1] = (text+'  '+quote, role)
                elif len(lines) < cap and display_width(quote) <= inner:
                    lines.append((quote, 'paper_light'))
        if len(lines) > cap:
            text, role = lines[cap-1]
            rest = f"  +{len(lines)-cap}"
            lines[cap-1:] = ([(text+rest, role)] if display_width(text+rest) <= inner
                             else [(f"+{len(lines)-cap+1}", 'warning')])
        for i, (text, role) in enumerate(lines):
            buf.put(x+2, y+1+i, truncate(text, inner), palette.style(role, bg=fill))
        # Static fittings belong to the disclosed floor, never to the
        # files in it. The words, company and the alarm always fit first.
        free = Rect(x+2, y+1+len(lines), inner, cap-len(lines))
        if (free.height >= 2 and (drawing := cell.get('drawing'))
                and not (body.get('event') or {}).get('song')
                and paint.pictures.draw(buf, drawing, free)):
            continue
        if (active and (illustration := body['room'].get('insert')) and free.height >= 2
                and inner >= 18 and rect.right-x0 < 54
                and paint.pictures.draw(buf, illustration, free)):
            continue
        if cap > len(lines):
            # Physical contacts in the printed circuit, independent of state.
            for k in range(1, max(2, inner//3)):
                height = 1 + (k*7+int(cell['x'])*3+int(cell['y'])) % (cap-len(lines))
                pin = x+2+k*3-2
                colour = 'wire_trace'
                if song := (body.get('event') or {}).get('song'):
                    colour = 'wire_rose' if (k+song['beat']) % 4 < 2 else CURRENT
                buf.put(pin, y+h-1-height, '▄', palette.style(colour, bg=fill))
                for i in range(1, height):
                    buf.put(pin, y+h-1-i, '│', palette.style('wire_trace', bg=fill))
            if cap-len(lines) >= 2:
                buf.put(x+2, y+h-2, '░'*inner, palette.style('wire_trace', bg=fill))


def transcript(lines: list[str], width: int) -> list[str]:
    """Respect the spaces between a printed field and its answer.
    Give short, capitalised marginal notes their own line.
    """
    page: list[str] = []
    for line in lines:
        label, gap, rest = line.partition('   ')
        if gap and label.isupper():
            page.extend(['', label])
            page.extend(wire.wrapped(rest, width))
            page.append('')
        elif line.isupper() and display_width(line)+4 <= width:
            page.extend(['', '  '+line+'  ', ''])
        else:
            page.extend(wire.wrapped(line, width))
    return page


def console(buf: CellBuffer, body: View, rect: Rect, paint: Paint) -> bool:
    """Inspect an actual contact without losing its face or the clock.
    No art has priority over the full cost, risk or choice. Long records
    and unusually crowded controls keep the scrollable common menu.
    """
    info = body['circuit']
    palette = paint.palette
    rows, selected = body.get('rows', []), body.get('cursor', 0)
    if not isinstance(selected, int) or not 0 <= selected < len(rows):
        return False
    page = info['page']
    read = page in ('record', 'evidence')
    rig = page in ('rig', 'binding')
    width = min(rect.width-4, 114)
    left = rect.x+(rect.width-width)//2
    right = left+width
    title = str(body['title']) if read else str(info['label']).upper()
    place = 'BODY   ' + info['body'] + '   ' + info['safety'].upper()
    stats = info['stats'].replace("  INT ", "  INTEG ", 1)
    consequence = body['me'].get('trace_next') or ''
    if (display_width(title+place)+2 > width or display_width(stats+consequence)+2 > width
            or width < 50 or DARK not in palette.roles):
        return False
    labels = ['  '.join(map(str, r['cells'])) for r in rows]
    help_line = 'Esc/B   Back' if read else 'Enter   Select     Esc/B   Back'
    if len(labels) > 1 and not read:
        help_line = '↑↓   Choose   ' + help_line
    alert = [name+'    '+action for name, action in info['alarms']]
    if body.get('black_risk'):
        alert.insert(0, 'BLACK ICE / BODY RISK')
    # The first line is shown separately. Keep every detail and row of
    # a normal dialog. A short document can be read whole as one page.
    detail = str(body['detail']).removeprefix(info['stats']).strip()
    ticket = info.get('exhibit')
    # On a short console the public slip can take the place of the
    # scanner. Never push a charge, warning, cursor or option off screen.
    slip = (page == 'room' and ticket and len(ticket) <= 4
            and all(display_width(line) <= 30 for line in ticket))
    large = width >= 92 and rect.height >= 23
    candidates = ([38] if large and info['seal'] and not rig else [])
    if slip:
        candidates.append(30)
    if info['seal'] and not rig:
        candidates.append(20)
    for w in [*candidates, 0]:
        filed = FILED if ticket else ""
        if slip and w in (30, 38):
            filed = "Esc, then B retreats." if w == 38 else ""
        if w in (20, 38) and not paint.pictures.get(info['seal'], 9 if w == 20 else 18):
            continue
        x = left+w+3 if w else left
        col = right-x
        if w == 0 and col > 82:
            col = 82
            x = left+(width-col)//2
        if not read and any(display_width(item)+2 > col for item in labels):
            continue
        caption = [] if read else wire.wrapped(detail, col)
        prose = transcript(labels, col) if read else labels
        warnings = [line for item in alert for line in wire.wrapped(item, col)]
        if display_width(filed) > col:
            continue
        keys = ' '.join(help_line.split()) if w == 30 else help_line
        if display_width(keys) > col or any(display_width(s) > col for s in (*caption, *prose, *warnings)):
            continue
        gap = int(bool(warnings)) + int(bool(caption))
        needed = len(prose) + len(warnings) + gap + len(caption) + 2 + int(bool(filed))
        if needed <= rect.height-3:
            break
    else:
        return False
    ink = light(info, palette)
    alert_choice = rows[selected]['id'].startswith(('risk:', 'descend'))
    y = rect.y+max(0, (rect.height - max(needed, 18 if w == 38 else 9) - 5)//2)
    buf.fill(rect.x, rect.y, rect.width, rect.height, palette.style(bg=DARK))
    buf.put(left, y, title, palette.style(CURRENT, bg=DARK))
    buf.put(right-display_width(place), y, place, palette.style('warning' if body.get('black_risk') else ink, bg=DARK))
    buf.put(left, y+1, stats, palette.style('text', bg=DARK))
    buf.put(right-display_width(consequence), y+1, consequence, palette.style('warning', bg=DARK))
    y += 3
    spare = rect.bottom-y-needed
    if w == 30:
        top = min(y + max(0, (needed - 9) // 2), rect.bottom - 9)
        buf.put(left, top, "PUBLIC COPY   /   SAVED", palette.style(CURRENT, bg=DARK))
        counterfoil(buf, ticket, Rect(left, top+1, 30, len(ticket)), palette)
        buf.put(left, top+6, "No lift needed.", palette.style("paper_light", bg=DARK))
        buf.put(left, top+7, "Esc, then B retreats.", palette.style(CURRENT, bg=DARK))
    elif w:
        height = 18 if w == 38 else 9
        top = min(y+max(0, (needed-height)//2), rect.bottom-height)
        box = Rect(left, top, w, height)
        if ticket and w == 38:
            # Put the two time stamps in the paper coming out of the reader.
            stub = Rect(left, top+height-7, w, 7)
            if counterfoil(buf, ticket, stub, palette):
                box = Rect(left, top, w, height-7)
        paint.pictures.draw(buf, info['seal'], box)
    y += min(4, spare//3)
    if filed:
        buf.put(x, y, filed, palette.style(CURRENT, bg=DARK))
        y += 1
    for line in warnings:
        buf.put(x, y, line, palette.style('warning', bg=DARK))
        y += 1
    y += int(bool(warnings))
    for i, line in enumerate(prose):
        chosen = i == selected and not read
        if not read:
            line = ('> ' if chosen else '  ') + line
        tone = ('warning' if alert_choice else CURRENT) if chosen else 'text'
        if chosen:
            line += ' '*(col-display_width(line))
        if read and line.isupper():
            tone = 'paper_light'
            chosen = line.startswith('  ')
        buf.put(x, y, line, palette.style(tone, bg=DARK, reverse=chosen))
        y += 1
    if caption:
        y += 1
        for line in caption:
            buf.put(x, y, line, palette.style('warning' if alert_choice else 'paper_light', bg=DARK))
            y += 1
    buf.put(x, y+1, keys, palette.style(CURRENT, bg=DARK))
    return True


def reading(buf: CellBuffer, body: View, rect: Rect, paint: Paint) -> bool:
    """Let the service sheet or desk notice use the room. One real action
    at most, always in full, with the live runner and body readings.
    """
    leaf = body['reading']
    w = min(74, rect.width-4)
    if w < 46 or len(body.get('rows', ())) > 1:
        return False
    top = leaf['label'].upper()
    head = top + ' '*(w-display_width(top)-display_width(leaf['stats'])) + leaf['stats']
    footer = leaf['action']+'     Esc/B   Back' if leaf['action'] else 'Esc/B   Back'
    quote = leaf['quote']
    lines = []
    for para in leaf['text'].split('\n\n'):
        if lines:
            lines.append("")
        lines.extend(wire.wrapped(para, w))
    if any(display_width(s) > w for s in (head, footer, quote, *lines)):
        return False
    spare = rect.height-len(lines)-3-int(bool(quote))
    if spare < 0:
        return False
    size = 12 if spare >= 12 else min(6, spare) if spare >= 4 else 0
    x = rect.x+(rect.width-w)//2
    y = rect.y + max(0, (spare-size)//3)
    buf.fill(rect.x, rect.y, rect.width, rect.height, paint.palette.style(bg=DARK))
    buf.put(x, y, head, paint.palette.style(CURRENT, bg=DARK))
    if size:
        frame = Rect(rect.x, y+1, rect.width, size)
        if not paint.pictures.draw(buf, leaf['picture'], frame):
            strip(buf, frame, paint.palette, CURRENT)
    y += size+2
    for line in lines:
        buf.put(x, y, line, paint.palette.style("paper_light" if line.isupper() else "text", bg=DARK))
        y += 1
    y += min(2, max(0, rect.bottom-y-1-int(bool(quote))))
    if quote:
        buf.put(x, y, centered(quote, w), paint.palette.style("paper_light", bg=DARK, reverse=True))
        y += 1
    buf.put(x, y, footer, paint.palette.style(CURRENT, bg=DARK))
    return True


def leads(buf: CellBuffer, area: Rect, contact: int, palette: Palette, ink: str) -> None:
    """Three parallel tracks ending on pads above the occupied contact."""
    if area.height < 5 or not area.x + 2 <= contact < area.right - 2:
        return
    origin = area.x + area.width // 2
    if abs(origin - contact) < 5:
        origin = contact
    for i in (-1, 0, 1):
        a, b = origin + 2*i, contact + 2*i
        style = palette.style('wire_trace' if i else ink, bg=DARK)
        y = area.y + area.height // 2 + (i if b < a else -i)
        for row in range(area.y, area.bottom - 1):
            if row == y and a != b:
                left, right = ('┌', '┘') if b < a else ('└', '┐')
                buf.put(min(a, b), row, left + '─'*(abs(b-a)-1) + right, style)
            else:
                buf.put(a if row < y else b, row, '│', style)
        buf.put(b, area.bottom - 1, '▀', style)


def winding(body: View, cut: View) -> float | None:
    if (total := cut.get('charge_ticks')) and (cast := body['me'].get('cast')):
        return 1 - cast['ticks'] / total
    return None


def casing(buf: CellBuffer, body: View, rect: Rect, glyphs: dict[str, str], paint: Paint,
           marked: set[Any], cut: View) -> bool:
    """The machine over the link strip. Keep the actual topology and peers."""
    if rect.height < 10 or len({c['y'] for c in body['cells']}) != 1:
        return False
    top = Rect(rect.x, rect.y, rect.width, rect.height-4)
    links = Rect(rect.x, top.bottom, rect.width, 4)
    if not district(buf, body, links, glyphs, paint.palette, marked):
        return False
    buf.fill(top.x, top.y, top.width, top.height, paint.palette.style(bg=DARK))
    if not paint.pictures.draw(buf, cut['picture'], top, charge=winding(body, cut)):
        return False
    card = paint.pictures.get(cut['picture'], top.height)
    if card and (space := top.height - (card.height - 1)) > 0:
        ink = light(body, paint.palette)
        strip(buf, Rect(top.x, top.y, top.width, space // 2), paint.palette, ink,
              song=(body.get('event') or {}).get('song'))
        gap = space - space // 2
        if gap >= 5:
            positions, _, _ = grid(body['cells'], links, True)
            if here := positions.get(body['me'].get('cell')):
                leads(buf, Rect(top.x, top.bottom-gap, top.width, gap), here[0], paint.palette, ink)
    return True


class Field:
    def __init__(self, paint: Paint) -> None:
        self.paint = paint

    def __call__(self, buf: CellBuffer, body: View, rect: Rect, glyphs: dict[str, str],
                 marked: set[Any], boxes: Boxes | None) -> bool:
        palette = self.paint.palette
        if not body.get('cells') or not body.get('me') or DARK not in palette.roles:
            return False
        if body.get('wire_lesson') and body.get('room') and not marked and rect.height >= 9:
            buf.fill(rect.x, rect.y, rect.width, rect.height, palette.style(bg=DARK))
            practice(buf, rect, self.paint, body)
        elif (isinstance(body.get('room'), dict) and (cut := body['room'].get('cutaway'))
              and casing(buf, body, rect, glyphs, self.paint, marked, cut)):
            return True
        elif boxes and isinstance(body.get('room'), dict):
            panels(buf, body, rect, glyphs, self.paint, marked, boxes)
        else:
            return district(buf, body, rect, glyphs, palette, marked, self.paint)
        return True
