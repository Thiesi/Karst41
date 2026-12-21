"""A folded city diagram. Only the server connects places and chooses a route."""

from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.present.paint import Paint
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
            prompt += '     M G again after you cross'
        center(y+3, prompt, 'log_place')
    elif len(route) > 1:
        center(y+3, 'Start on foot. Follow the street signs.', 'log_place')
    elif chosen == origin:
        if any(a['key'] == 'w' for a in body['actions']):
            center(y+3, 'W  Find somewhere to walk on this street', 'log_place')
        else:
            center(y+3, 'Each place you visit leaves a mark here.', 'log_place')
    return True
