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
    rows = body.get('rows', [])
    gap = 2 if area.width < 95 else 6
    art = paint.pictures.whole(name, area.width - gap - 42, area.height - 1)
    if not art:
        return False
    width = min(54, area.width - gap - art.width)
    detail = wrap_text(' '.join(str(body.get('detail', '')).split()), width)
    header = f"{data['number']}    /    Body on file"
    vital = f"Health {data['health']}    Stamina {data['stamina']}"
    load = f"Carry {data['load']:g} kg    Implant tolerance {data['tolerance']}"
    options = ['  '.join(map(str, row.get('cells', []))) for row in rows]
    origin, echo = data.get('origin', ''), data.get('echo', '')
    if any(display_width(s) > width for s in (*options, header, origin, echo, vital, load)):
        return False
    used = len(options) + len(detail) + 3 + bool(origin) + bool(echo)
    gap_rows = min(4, area.height - 1 - used)
    height = used + gap_rows
    if gap_rows < 0:
        return False
    left = area.x + (area.width - art.width - gap - width)//2
    x = left + art.width + gap
    y = area.y + (area.height - height - 1)//2
    top = area.y + (area.height - 1 - art.height)//2
    paint.pictures.draw(buf, name, Rect(left, top, art.width, art.height))
    buf.put(x, y, header, paint('panel_label'))
    y += 1
    if origin:
        buf.put(x, y, origin, paint('paper_light'))
        y += 1
    y += int(gap_rows >= 3)
    for i, label in enumerate(options):
        chosen = i == body.get('cursor')
        line = label + ' ' * (width - display_width(label))
        buf.put(x, y, line, paint('paper_light' if chosen else 'panel_text', reverse=chosen))
        y += 1
    y += int(gap_rows >= 1)
    for line in detail:
        buf.put(x, y, line, paint('panel_text'))
        y += 1
    if echo:
        y += int(gap_rows >= 4)
        buf.put(x, y, echo, paint('log_speech'))
        y += 1
    y += int(gap_rows >= 2)
    buf.put(x, y, vital, paint('log_reward'))
    buf.put(x, y+1, load, paint('panel_label'))
    keys = key_row(body['actions'], body.get('back', 'back'), area.width)
    buf.put(area.x + (area.width - display_width(keys))//2, area.bottom-1, keys, paint('key_text'))
    return True


def perforations(strip: str) -> str:
    return ''.join('■' if mark == 'H' else '│' for mark in strip)


def platen(buf: CellBuffer, space: Rect, strip: str, paint: Paint) -> None:
    """The paper runs between two black rollers, above the map only."""
    if space.height < 4 or space.width < 62:
        return
    x = space.x + (space.width-58)//2
    y = space.y + (space.height-4)//2
    roller = paint('panel_label', 'wall_dark')
    stock = paint('paper_light', 'wall_dark', reverse=True)
    red = paint('log_danger', 'wall_dark')
    buf.put(x, y, ' ▄▄█▀▀'+'▄'*46+'▀▀█▄▄ ', roller)
    for i, words in enumerate(('S A B L I E R    /    TRIGGER RECORD',
                               ' '.join(perforations(strip)).ljust(24)+'   ■ HIT   │ MISS')):
        buf.put(x, y+1+i, '░▒▓█▌ ', roller)
        buf.put(x+6, y+1+i, '· '+words.center(42)+' ·', stock)
        buf.put(x+52, y+1+i, ' ▐█▓▒░', roller)
    buf.put(x+1, y+3, '▀▀▀▀▀'+'░'*46+'▀▀▀▀▀', roller)
    buf.put(x+48, y+3, '▀▀', red)


def label(buf: CellBuffer, data: dict[str, Any], slot: Rect, paint: Paint,
          head: str, owner: str, mark: str = '') -> None:
    left, top, width = slot.x, slot.y, slot.width
    right = left + 25
    buf.fill(left, top, width, 6, paint('panel_text', 'wall_dark'))
    paint.pictures.draw(buf, 'seal-sablier', Rect(left, top, 22, 6))
    for dy, text, role in ((0, head, 'key_text'), (2, owner, 'panel_text'),
                           (4, 'NAME    '+mark+'_'*(24 - display_width(mark)), 'paper_light')):
        buf.put(right, top + dy, truncate(text, width - 25), paint(role, 'wall_dark'))
    if card := data.get('card'):
        buf.put(right, top + 3, truncate("CARD    " + card, width - 25), paint('log_reward', 'wall_dark'))
    if strip := data.get('grip'):
        punches = perforations(strip).ljust(12)
        buf.put(right, top+1, 'RANGE   '+punches+'    ■ HIT   │ MISS', paint('paper_light', 'wall_dark'))


def unmarked(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    data = body['wrist']
    width = min(area.width, 78)
    lines = wrap_text(data['reverse'], width)
    if len(lines) > area.height - 13 or width < 70:
        return False
    left = area.x + (area.width - width)//2
    top = area.y + (area.height - 13 - len(lines))//2
    label(buf, data, Rect(left, top, width, 6), paint,
          data['number'] + '    BEFORE SIGNING', 'LEASE   ' + data['term'])
    buf.put(left, top+6, '─' * width, paint('panel_rule'))
    buf.put(left, top+7, data['health'] + '    ' + data['stamina'], paint('panel_text'))
    if data['lifted']:
        buf.put(left+width-30, top+7, 'Practice copy held for signing', paint('log_reward'))
    buf.put(left, top+8, truncate(data['note'], width), paint('panel_text'))
    for i, line in enumerate(lines):
        buf.put(left, top+10+i, line, paint('log_speech'))
    keys = key_row(body['actions'], 'back', width)
    buf.put(left, top+12+len(lines), keys, paint('key_text'))
    return True


def wrist(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    data = body.get('band')
    if not data:
        return False
    scan = str(data.get('scan', ''))
    art = paint.pictures.whole(scan, area.width - 74, area.height) if scan else None
    space = art.width + 4 if art else 0
    width = min(78, area.width - space)
    lines = [row for line in body.get('lines', ()) for row in (wrap_text(str(line), width) or [''])]
    height = 10 + len(lines)
    if height > area.height or width < 70:
        return False
    left = area.x + (area.width - width - space)//2
    if art:
        panel = Rect(left, area.y + (area.height - art.height)//2, art.width, art.height)
        paint.pictures.draw(buf, scan, panel)
        left += space
    top = area.y + (area.height - height)//2
    head = f"{data['number']}    {data['template']}"
    owner = f"OWNER   {data['owner']}   /   {data['days']} days"
    mark = truncate(str(body.get('_draft', '')), 24)
    label(buf, data, Rect(left, top, width, 6), paint, head, owner, mark)
    words = 'The band is warm. They have filled in their half.'
    if data.get('grip'):
        words = "You haven't told them your name. They know how you shoot."
    buf.put(left, top+7, words, paint('log_speech'))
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
    gap = 5 if area.width > 90 else 2
    art = paint.pictures.whole(scan, area.width - gap - 40, area.height) if scan else None
    space = art.width + gap if art else 0
    width = min(area.width - space, 56)
    name = str(data['name'])
    lines = [(line, i) for i, row in enumerate(body['lines'][1:])
             for line in (wrap_text(str(row), width) or [''])]
    height = len(lines) + 4
    if height > area.height or display_width(name) > width - 12:
        return False
    x = area.x + (area.width - width - space) // 2
    top = area.y + (area.height - height) // 2
    if art:
        panel = Rect(x, area.y + (area.height - art.height)//2, art.width, art.height)
        paint.pictures.draw(buf, scan, panel)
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
