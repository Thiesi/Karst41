"""Goods change hands. What you own stays apart from the counter's offer."""

from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.fit import key_row, wrap_text
from karst41.door.present.paint import Paint
from karst41.layout import Layout, Rect


def listing(mode: str, item: dict[str, Any], width: int) -> str:
    fields = list(map(str, item['cells']))
    name = fields[0]
    if mode == 'unit':
        tail = fields[1] + ' ' + fields[2]
    elif mode == 'bank':
        tail = fields[1] if fields[1].isdigit() else ''
    elif mode in ('slots', 'equipment'):
        tail = fields[1]
    elif mode in ('buy', 'sell'):
        price = fields[2]
        locked = len(fields) > 3 and fields[3]
        tail = ('locked' if locked else price if price.isdigit() else 'no sale')
        if fields[1] != '1':
            tail = fields[1] + ' / ' + tail
    else:
        slot = fields[4].removeprefix('weapon_').replace('_', ' ')
        count = fields[1] if fields[1] != '1' else ''
        tail = ' '.join(filter(None, (count, fields[3], slot)))
    tail = truncate(tail, width - min(12, width // 2) - 1)
    name = truncate(name, width - display_width(tail) - 1)
    return name + ' ' * (width - display_width(name) - display_width(tail)) + tail


def description(data: dict[str, Any], cells: list[str], width: int) -> list[tuple[str, str]]:
    lines: list[tuple[str, str]] = []

    def paragraph(text: str, role: str) -> None:
        lines.extend((s, role) for s in wrap_text(text.strip(), width))

    paragraph(data['name'], 'paper_light')
    state_role = 'paper_light' if data.get('state') == 'At risk' else 'log_reward'
    if data['mode'] in ('inventory', 'cache'):
        paragraph('    '.join(filter(None, (f"{cells[1]}   /   {cells[2]}", data.get('slot'),
                                              data.get('state')))), state_role)
    if data.get('change'):
        paragraph(data['change'], 'key_text')
    elif data['mode'] in ('slots', 'equipment'):
        paragraph('    '.join(filter(None, (cells[0], data.get('state')))), state_role)
    for key in ('offer', 'limit', 'carried', 'pools', 'readiness', 'feed'):
        if data.get(key):
            paragraph(data[key], 'log_reward' if key in ('offer', 'pools', 'feed') else 'key_text')
    if data.get('facts'):
        paragraph(data['facts'], 'panel_text')
    if data.get('note'):
        paragraph(data['note'], 'panel_label')
    return lines


def counter(buf: CellBuffer, data: dict[str, Any], keys: str, area: Rect, paint: Paint) -> bool:
    """One dish. Keep the quote and loose servings in view through an order.

    If the paper doesn't fit in full, the ordinary stock list still works.
    Neither the illustration nor its description can clip the terms.
    """
    header = data['name'] + '     ' + data['offer']
    if data.get('limit'):
        header += '     ' + data['limit']
    facts = '     '.join(line for line in data.get('facts', '').splitlines() if line)
    stats = '     '.join(filter(None, (data.get('pools'), facts)))
    lines = [(data.get('handling', ''), 'log_speech'), (stats, 'panel_text'),
             (data['carried'], 'paper_light'), (data.get('readiness', ''), 'key_text'),
             (data['summary'], 'panel_label')]
    if (any(display_width(line) > area.width for line, _ in lines)
            or display_width(header) > area.width or display_width(keys) > area.width):
        return False
    plate = data['plate']
    # Reserve the cooldown line even before the first bite.
    art = paint.pictures.whole(plate, area.width, area.height - len(lines) - 2)
    if not art:
        return False

    def write(y: int, text: str, role: str) -> None:
        if text:
            buf.put(area.x + (area.width - display_width(text)) // 2, y, text,
                    paint(role, bold=role == 'paper_light'))

    space = area.height - art.height - len(lines) - 2
    gap = min(space // 3, 2)
    y = area.y + min(2, (space - 2 * gap) // 2)
    write(y, header, 'paper_light')
    y += 1 + gap
    paint.pictures.draw(buf, plate, Rect(area.x, y, area.width, art.height))
    y += art.height + gap
    for line, role in lines:
        write(y, line, role)
        y += 1
    write(area.bottom - 1, keys, 'key_text')
    return True


def inspect(buf: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint) -> bool:
    data = body['kit']
    rows = body['rows']
    selected = body['cursor']
    width, height = min(112, layout.full_text_area.width), layout.viewport.height
    left = (layout.width - width) // 2
    gap = 3 if width < 93 else 7
    a = min(45, width * 43 // 100)
    b = width - a - gap
    right = left + a + gap
    top = layout.viewport.y
    bottom = layout.viewport.bottom - 1
    actions = body.get('actions', [])
    back = body.get('back', 'back')
    keys = key_row(actions, back, width)
    if (len(rows) == 1 and data.get('plate') and data.get('offer') and data.get('carried')
            and counter(buf, data, keys, Rect(left, top, width, height), paint)):
        return True
    header = data.get('summary') or body['title']
    number = f"{selected + 1} / {len(rows)}"
    lines = description(data, rows[selected]['cells'], b)
    touch = wrap_text(data.get('handling', ''), b)
    if (prompt := body.get('_in_hand')) and display_width(prompt) <= b:
        touch.append(prompt)
    if len(lines) > height - 2 or display_width(header) + len(number) + 2 > width:
        return False

    # On a narrow terminal put the object above the pockets. Its full
    # description then fits beside both. Always leave a page of choices.
    name = data.get('art', '')
    art = paint.pictures.get(name, height - 2)
    art_h = art.height - 1 if art else 0
    full = len(lines) + (1 + len(touch) if touch else 0)
    beside = art and art.width <= a and art_h + 1 + layout.menu.cursor_page <= height - 2
    # Keep the object and cursor in place through a purchase or cooldown.
    above = (not (beside and height <= 23) and art and art.width <= b
             and full + art_h + 1 <= height - 2)
    inset = 1 if height >= 21 else 0
    pos = top + 1
    buf.put(left, top, header, paint('panel_label'))
    buf.put(left + width - len(number), top, number, paint('panel_label'))
    if beside and not above:
        paint.pictures.draw(buf, name, Rect(left, pos, a, art_h))
        pos += art_h + 1
    elif inset:
        pos += 1
    visible = bottom - pos - inset
    first = max(0, min(len(rows) - visible, selected - visible + 1))
    for index, row in enumerate(rows[first:first + visible], first):
        label = ' ' + listing(data['mode'], row, a - 2) + ' '
        chosen = index == selected
        buf.put(left, pos + index - first, label,
                paint('paper_light' if chosen else 'panel_text', reverse=chosen))
    for y in range(top + 1 + inset, bottom - inset):
        buf.put(left + a + gap // 2, y, '│', paint('panel_rule'))

    # A number, condition or price always has priority over the drawing.
    include = full <= height - 2
    need = (full if include else len(lines)) + (art_h + 1 if above else 0)
    y = top + 1 + min(3 if height >= 24 else 1, (height - 2 - need) // 2)
    if above:
        paint.pictures.draw(buf, name, Rect(right, y, b, art_h))
        y += art_h + 1
    for line, role in lines:
        buf.put(right, y, line, paint(role, bold=role == 'paper_light'))
        y += 1
    if include:
        for i, line in enumerate(touch, y + 1):
            buf.put(right, i, line, paint('key_text' if line == prompt else 'log_speech'))
    buf.put(left + (width - display_width(keys)) // 2, bottom, keys, paint('key_text'))
    return True
