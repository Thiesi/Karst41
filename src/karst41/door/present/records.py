"""What the hall prints. Every decision still lives in the Wake on the server."""

from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.fit import key_row, wrap_text
from karst41.door.present.paint import Paint
from karst41.layout import Rect


def issuer(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> Rect:
    """Keep the original row count, recruiter pitches and Escape. Use the
    empty ends of the rows for the stamp only where everything fits."""
    card = body.get('recruiter')
    if not card:
        return area
    note = str(card['note'])
    text = str(card['text'])
    seal = str(card['seal'])
    art = paint.pictures.get(seal, 6)
    address = str(card.get('address', ''))
    plate = max(22, display_width(text), display_width(note), display_width(address))
    labels = [display_width('  '.join(map(str, row.get('cells', [])))) for row in body['rows']]
    left = min(26, area.width - plate - 2)
    if max(labels, default=0) > left or area.height < 8:
        return area
    # The rail over this desk survives into the moment of choosing.
    # Preserve the entire pitch and all the rows in the rack.
    if area.height >= max(18, len(labels)+8) and area.width >= 50:
        pad = (area.height - max(18, len(labels)+8)) // 3
        picture = Rect(area.x, area.y+pad, area.width, 6)
        if paint.pictures.draw(buf, 'scene-rack', picture):
            area = Rect(area.x, picture.bottom+1, area.width, area.bottom-picture.bottom-1)
    x = area.x + left + (area.width - left - plate) // 2
    height = 9 if address and area.height >= 9 else 8
    offset = max(0, (area.height - max(height, len(labels))) // 3)
    y = area.y + offset
    if art and art.width <= plate and art.height - 1 <= 6:
        paint.pictures.draw(buf, seal, Rect(x, y, plate, 6))
    buf.put(x, y + 6, text, paint('log_reward'))
    buf.put(x, y + 7, note, paint('panel_text'))
    if height == 9:
        buf.put(x, y + 8, address, paint('paper_light'))
    return Rect(area.x, y, left, area.bottom - y)


def record(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    data = body.get('record')
    if not data:
        return False
    name = str(data['scan'])
    art = paint.pictures.get(name, area.height - 1)
    if not art:
        return False
    rows = body.get('rows', [])
    gap = 2 if area.width < 95 else 6
    width = min(54, area.width - gap - art.width)
    if width < 40 or area.height < art.height:
        return False
    detail = wrap_text(' '.join(str(body.get('detail', '')).split()), width)
    header = f"{data['number']}    /    Body on file"
    vital = f"Health {data['health']}    Stamina {data['stamina']}"
    load = f"Carry {data['load']:g} kg    Implant tolerance {data['tolerance']}"
    options = ['  '.join(map(str, row.get('cells', []))) for row in rows]
    if any(display_width(s) > width for s in (*options, header, vital, load)):
        return False
    height = len(options) + len(detail) + 6
    if height > area.height - 1:
        return False
    left = area.x + (area.width - art.width - gap - width)//2
    x = left + art.width + gap
    y = area.y + (area.height - height - 1)//2
    paint.pictures.draw(buf, name, Rect(left, area.y, art.width, area.height - 1))
    buf.put(x, y, header, paint('panel_label'))
    y += 2
    for i, label in enumerate(options):
        chosen = i == body.get('cursor')
        line = label + ' ' * (width - display_width(label))
        buf.put(x, y, line, paint('paper_light' if chosen else 'panel_text', reverse=chosen))
        y += 1
    y += 1
    for line in detail:
        buf.put(x, y, line, paint('log_speech'))
        y += 1
    buf.put(x, y+1, vital, paint('log_reward'))
    buf.put(x, y+2, load, paint('panel_label'))
    keys = key_row(body['actions'], body.get('back', 'back'), area.width)
    buf.put(area.x + (area.width - display_width(keys))//2, area.bottom-1, keys, paint('key_text'))
    return True


def wrist(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    data = body.get('band')
    if not data:
        return False
    width = min(78, area.width)
    lines = [row for line in body.get('lines', ()) for row in (wrap_text(str(line), width) or [''])]
    height = 10 + len(lines)
    if height > area.height or width < 70:
        return False
    left = area.x + (area.width - width)//2
    top = area.y + (area.height - height)//2
    head = f"{data['number']}    {data['template']}"
    owner = f"OWNER   {data['owner']}   /   {data['days']} days"
    mark = truncate(str(body.get('_draft', '')), 24)
    right = left + 25
    buf.fill(left, top, width, 6, paint('panel_text', 'wall_dark'))
    paint.pictures.draw(buf, 'seal-sablier', Rect(left, top, 22, 6))
    for dy, text, role in ((0, head, 'key_text'), (2, owner, 'panel_text'),
                           (4, 'NAME    '+mark+'_'*(24 - display_width(mark)), 'paper_light')):
        buf.put(right, top + dy, truncate(text, width - 25), paint(role, 'wall_dark'))
    if card := data.get('card'):
        buf.put(right, top + 3, truncate("CARD    " + card, width - 25), paint('log_reward', 'wall_dark'))
    buf.put(left, top + 7, 'The band is warm. They have filled in their half.', paint('log_speech'))
    for i, row in enumerate(lines):
        role = 'log_danger' if i == len(lines)-1 and row else 'panel_text'
        buf.put(left, top + 9 + i, row, paint(role))
    return True


def reprint(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    """The down window is a chance for pickup. Only death gets a new scan."""
    data = body.get('reprint')
    if not data:
        return False
    down = data['down']
    scan = str(data['scan'])
    art = paint.pictures.get(scan, area.height) if scan else None
    gap = 5 if area.width > 90 else 2
    space = art.width + gap if art and art.width + gap + 40 <= area.width else 0
    width = min(area.width - space, 56)
    name = str(data['name'])
    lines = [(line, i) for i, row in enumerate(body['lines'][1:])
             for line in (wrap_text(str(row), width) or [''])]
    height = len(lines) + 4
    if height > area.height or display_width(name) > width - 12:
        return False
    x = area.x + (area.width - width - space) // 2
    top = area.y + (area.height - height) // 2
    if space:
        paint.pictures.draw(buf, scan, Rect(x, area.y, art.width, area.height))
        x += space
    role = 'log_danger' if down else 'paper_light'
    seconds = f"{body['seconds_left']} s"
    label = "CREW PICKUP" if down else "CONTINUITY RECORD"
    buf.put(x, top, label, paint(role, bold=True))
    buf.put(x, top + 1, name, paint('panel_strong', bold=True))
    buf.put(x + width - len(seconds), top + 1, seconds, paint(role, bold=True))
    n = max(0, min(width, width * body['seconds_left'] // max(1, data['total'])))
    buf.put(x, top + 2, '▀' * n, paint(role))
    buf.put(x + n, top + 2, '─' * (width - n), paint('panel_rule'))
    for i, (text, source) in enumerate(lines):
        ink = 'log_speech' if source == 0 else role if source in (1, 5) else 'panel_text'
        buf.put(x, top + 4 + i, text, paint(ink, bold=down and source == 1))
    return True
