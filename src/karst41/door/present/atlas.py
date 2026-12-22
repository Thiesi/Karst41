"""A folded city diagram. Only the server connects places and chooses a route."""

from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.fit import wrap_text
from karst41.door.present.paint import Paint
from karst41.door.present.pictures import pair
from karst41.layout import Rect


def diagram(buf: CellBuffer, area: Rect, body: dict[str, Any], paint: Paint) -> bool:
    data = body['chart']
    cells, origin, route = data['at'], data['origin'], data['route']
    rows = body['rows']
    selected = rows[body['cursor']]
    chosen = selected['id']
    width = min(area.width, 106)
    x = area.x + (area.width - width) // 2

    def center(y: int, text: str, role: str, reverse: bool = False) -> None:
        text = truncate(text, width)
        buf.put(x + (width - display_width(text)) // 2, y, text, paint(role, reverse=reverse))

    # Each small cluster gets the whole sheet. Lost branches take up
    # no room. A future graph outside the diagram falls back to the list.
    bottom = max(a[1] for a in cells.values())
    top = min(a[1] for a in cells.values())
    depth = bottom - top
    low = min(a[0] for a in cells.values())
    high = max(a[0] for a in cells.values())
    if (depth > 3 or high - low > 2 or area.height < 15 or width < 76
            or any(max(abs(cells[a][i] - cells[b][i]) for i in (0, 1)) > 1
                   for a, b, _ in data['links'])):
        return False
    # Optional postcard. Only a picture of the selected place. Live
    # bodies, signage, clocks and the job remain on their own street.
    space = area.height - (2 * depth + 1) - 7
    pic = paint.pictures.get(chosen, space, False) if space >= 6 else None
    h = min(space, pic.height - 1) if pic else 0
    stride = min(4, (area.height - h - 8) // depth) if depth else 0
    tall = depth * stride + 1
    margin = max(0, area.height - tall - h - 7)
    y = area.y + margin // 3
    if h:
        paint.pictures.draw(buf, chosen, Rect(area.x, y, area.width, h))
        y += h + 1
    plural = 'place' if len(rows) == 1 else 'places'
    buf.put(x+1, y, '@ here    ─ on foot    ═ tram', paint('panel_label'))
    count = f"{len(rows)} {plural} visited"
    buf.put(x + width - 1 - len(count), y, count, paint('panel_label'))
    y += 2
    step = (width - 22) // max(1, high - low)
    points = {z: (x + width//2 + (2*c-low-high)*step//2, y + (r-top)*stride)
              for z, (c, r) in cells.items()}

    # Ink ordinary links first, then overprint the chosen journey.
    bright = {frozenset(pair) for pair in zip(route, route[1:])}
    for start, end, kind in sorted(data['links'], key=lambda e: frozenset(e[:2]) in bright):
        active = frozenset((start, end)) in bright
        role = 'log_place' if active else 'log_speech' if kind == 'tram' else 'panel_label'
        pen = paint(role, bold=active)
        (a, b), (c, d) = sorted((points[start], points[end]), key=lambda p: (p[1], p[0]))
        if b == d:
            buf.put(a, b, ('═' if kind == 'tram' else '─') * (c-a), pen)
        elif a == c:
            for j in range(b+1, d):
                buf.put(a, j, '│', pen)
        else:
            right = c > a
            # A different socket for each of the three upper or lower
            # neighbours. No crossings, including the two tram lines.
            a += 4 if right else -4
            c -= 4 if right else -4
            mid = (b+d)//2
            for j in range(b+1, mid):
                buf.put(a, j, '│', pen)
            for j in range(mid+1, d):
                buf.put(c, j, '│', pen)
            buf.put(a, mid, '└' if right else '┘', pen)
            buf.put(c, mid, '┐' if right else '┌', pen)
            buf.put(min(a,c)+1, mid, '─' * (abs(a-c)-1), pen)

    for row in rows:
        stop = row['id']
        a, b = points[stop]
        symbol = '@' if stop == origin else '■'
        label = f" {symbol} {row['cells'][0]} "
        role = 'log_place' if stop == chosen else 'paper_light' if stop in route else 'panel_text'
        buf.put(a-display_width(label)//2, b, label, paint(role, reverse=stop == chosen))

    y += tall + 1 + margin // 3
    _, protection = selected['cells']
    if chosen == origin:
        tag = 'YOU ARE HERE'
    elif len(route) > 1:
        crossings = len(route) - 1
        tag = f"{crossings} crossing" + ("s" if crossings > 1 else "")
    else:
        tag = "No known connection"
    center(y, f"{data['district']}    /    {protection.upper()}    /    {tag}", 'panel_label')
    center(y+1, data['note'], 'panel_strong')
    if sign := data.get('sign'):
        prompt = 'G  Walk to ' + sign
        if len(route) > 2:
            key = data.get('walk', '.')
            prompt += f'   [{key}] if your route shows, else M G' if key else '   M G after crossing'
        center(y+3, prompt, 'log_place')
    elif len(route) > 1:
        center(y+3, 'Start on foot. Follow the street signs.', 'log_place')
    elif chosen == origin:
        if any(a['key'] == 'w' for a in body['actions']):
            if any(a['key'] == 'r' for a in body['actions']):
                center(y+3, 'W  Local walks     R  Staff rounds', 'log_place')
            else:
                center(y+3, 'W  Find somewhere to walk on this street', 'log_place')
        else:
            center(y+3, 'Each place you visit leaves a mark here.', 'log_place')
    return True


def street_plan(buf: CellBuffer, box: Rect, data: dict[str, Any], cursor: int, paint: Paint) -> None:
    """A reduction of public ink. No routing, obstacles or live tiles inferred."""
    block = data['block']
    width, height = len(block[0]), len(block)
    w, h = box.width, box.height * 2
    inks = {k: paint(v).fg for k, v in ((' ', 'ground_black'), ('#', 'panel_rule'),
                                        ('~', 'water'), ('.', 'ground_core_lane'))}

    def sample(i: int, j: int) -> str:
        # Keep thin outlines when two or three street cells make up
        # one dot. Every subcolumn stays inside the same public sheet.
        x0, y0 = i * width // w, j * height // h
        x1 = max(x0 + 1, (i+1) * width // w)
        y1 = max(y0 + 1, (j+1) * height // h)
        pixels = ''.join(block[y][x0:x1] for y in range(y0, y1))
        if '#' in pixels:
            return '#'
        if '~' in pixels:
            return '~'
        return '.' if '.' in pixels else ' '

    colours = {(a, b): pair(inks[a], inks[b], paint.tier) for a in inks for b in inks}
    for y in range(0, h, 2):
        for x in range(w):
            glyph, pen = colours[sample(x, y), sample(x, y+1)]
            buf.put(box.x+x, box.y+y//2, glyph, pen)

    def pin(point: list[int]) -> tuple[int, int]:
        x, y = point
        return box.x + (2*x+1)*w//(2*width), box.y + (2*y+1)*box.height//(2*height)

    # A number is an index, not an assurance of a passable step.
    # Keep @ at the precise location and offer the nearest free space
    # to each number, starting with the selected one. At most ten pins.
    here = pin(data['here'])
    used = {here}
    for i, point in sorted(enumerate(data['points']), key=lambda pair: pair[0] != cursor):
        cx, cy = pin(point)
        if (cx, cy) in used:
            near = ((x, y) for y in range(max(box.y, cy-3), min(box.bottom, cy+4))
                    for x in range(max(box.x, cx-3), min(box.right, cx+4)) if (x, y) not in used)
            cx, cy = min(near, key=lambda p: (p[0]-cx)**2 + 3*(p[1]-cy)**2)
        used.add((cx, cy))
        sheet = data.get('rounds')
        due = sheet and sheet[i]['due']
        role = 'log_place' if i == cursor else 'log_reward' if due else 'key_text' if i % 2 else 'panel_text'
        buf.put(cx, cy, str((i+1) % 10), paint(role, 'ground_black', bold=True, reverse=i == cursor))
    buf.put(*here, '@', paint('panel_strong', 'ground_black', reverse=True))


def local(buf: CellBuffer, area: Rect, body: dict[str, Any], paint: Paint) -> bool:
    data = body['plan']
    rows, cursor = body['rows'], body['cursor']
    width = min(area.width, 110)
    x = area.x + (area.width - width)//2
    labels = max(28, max(display_width(r['cells'][0]) for r in rows) + 6)
    sheet = data.get('rounds')
    headings = {i: row['worker'] for i, row in enumerate(sheet or ())
                if not i or row['worker'] != sheet[i-1]['worker']}
    count = len(rows) + len(headings)
    note = wrap_text(data['note'], width-2)
    height = area.height - len(note) - 3
    if height < count or width-labels < 34:
        return False
    # More vertical space gives the street a skyline above its plan.
    y = area.y
    spare = height - max(11, count) - 1
    name = data['zone']
    if spare >= 6 and (card := paint.pictures.get(name, spare)):
        size = min(spare, card.height-1)
        paint.pictures.draw(buf, name, Rect(x, y, width, size))
        height -= size + 1
        y += size + 1
    pad = max(0, (height-18)//2)
    y += pad
    height -= 2*pad
    title = f"   Tram cycle   {data['interval']} s" if sheet else '   STREET SIGNS'
    buf.put(x, y, title, paint('panel_label'))
    direction = rows[cursor]['cells'][1]
    legend = '@ here'
    if sheet and width-labels-display_width(direction) >= 29:
        legend += '   Staff can run late'
    buf.put(x+labels, y, legend, paint('panel_label'))
    buf.put(x+width-display_width(direction), y, direction, paint('log_place'))
    y += 1
    line = y + (height-count)//2
    for i, row in enumerate(rows):
        if i in headings:
            name = ' ' + headings[i] + ' '
            buf.put(x, line, name+'─'*(labels-1-display_width(name)), paint('paper_light', bold=True))
            line += 1
        label = f"  {(i+1)%10}  {row['cells'][0]}"
        label += ' '*(labels-1-display_width(label))
        selected = cursor == i
        buf.put(x, line, label, paint('log_place' if selected else 'panel_text', reverse=selected))
        if sheet and sheet[i]['due']:
            buf.put(x+labels-6, line, ' DUE ', paint('log_reward', reverse=selected, bold=True))
        line += 1
    street_plan(buf, Rect(x+labels, y, width-labels, height), data, cursor, paint)
    y += height + 1
    for i, line in enumerate(note):
        buf.put(x+(width-display_width(line))//2, y+i, line, paint('panel_strong'))
    return True
