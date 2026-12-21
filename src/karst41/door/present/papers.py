"""The doctor's copy of your body beside Civic's record of your days."""

from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.fit import key_row, wrap_text
from karst41.door.present.paint import Paint
from karst41.layout import Layout, Rect


def row_text(cells: list[str], width: int) -> str:
    label, value = cells
    # The row detail repeats a long implant name. Protect the label too.
    value = truncate(value, width - min(display_width(label), 10) - 1)
    label = truncate(label, width - display_width(value) - 1)
    return label + ' ' * (width - display_width(label) - display_width(value)) + value


def practice(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> None:
    """Compare today's real use receipts, independently of point spending."""
    data = body['papers']
    rows = body['rows']
    x = area.x
    y = area.y + (area.height - len(rows) - 5) // 2
    buf.put(x, y, 'Practice today   /   UTC', paint('panel_label'))
    y += 2
    for i, (row, gain) in enumerate(zip(rows, data['daily'])):
        if i and i % 3 == 0:  # Game 3.3 groups of three.
            y += 1
        role = 'paper_light' if i == body['cursor'] else (
            'log_reward' if row['id'] in data['related'] else 'panel_label')
        buf.put(x, y, truncate(row['cells'][0], 12), paint(role))
        units = min(20, max(1, round(20 * gain / data['cap']))) if gain > 0 else 0
        buf.put(x + 13, y, '█' * (units // 2) + '▌' * (units % 2), paint('log_reward'))
        n = (units + 1) // 2
        buf.put(x + 13 + n, y, '░' * (10 - n), paint('panel_rule'))
        buf.put(x + 25, y, truncate(f"+{gain:g}", 7), paint(role))
        y += 1


def render(buf: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint) -> bool:
    data = body['papers']
    rows, cur = body['rows'], body['cursor']
    width, height = min(126, layout.full_text_area.width), layout.viewport.height
    left = (layout.width - width) // 2
    top = layout.viewport.y
    bottom = layout.viewport.bottom - 1
    gap = 3 if width <= 118 else 5
    a = min(36, 30 + (width - 76) // 8)
    right = left + a + gap
    b = width - a - gap
    card = data['mode'] == 'introduction'
    art = paint.pictures.whole(data.get('art', ''), b if card else b - 46, height - 2)
    draw = art and not card
    chart = 'daily' in data and b >= 78 and height >= 7 + len(rows)
    if chart:
        b -= 34
    elif draw:
        b -= art.width + 2
    b = min(62, b)
    text: list[tuple[str, str]] = []

    def add(s: str, role: str) -> None:
        text.extend((line, role) for line in wrap_text(s.strip(), b))

    def gap_line() -> None:
        text.append(('', 'panel_rule'))

    add(data['caption'], 'paper_light')
    for fact in data['facts']:
        gap_line()
        add(fact, 'panel_text')
    if 'selection' in data:
        gap_line()
        if card:
            add(data['selection'], 'log_reward')
        else:
            label = '   '.join(rows[cur]['cells'])
            add(label, 'log_reward')
            add(data['selection'], 'panel_label')
    if data['note']:
        if not card:
            gap_line()
        add(data['note'], 'log_speech')
    # Condense the form from the top. Keep the break before the note.
    while len(text) > height - 2 and ('', 'panel_rule') in text:
        text.remove(('', 'panel_rule'))
    if len(text) > height - 2:
        return False  # The ordinary record gives a long detail the full width.

    count = f"{cur + 1} / {len(rows)}"
    buf.put(left, top, truncate(data['heading'], width - len(count) - 2), paint('paper_light', bold=True))
    buf.put(left + width - len(count), top, count, paint('panel_label'))
    pad = 1 if height >= 22 else 0
    available = bottom - top - 1 - 2 * pad
    start = max(0, min(len(rows) - available, cur - available + 1))
    for i, row in enumerate(rows[start:start + available], start):
        line = ' ' + row_text(row['cells'], a - 2) + ' '
        buf.put(left, top + 1 + pad + i - start, line,
                paint('paper_light' if i == cur else 'panel_text', reverse=i == cur))
    for y in range(top + 1 + pad, bottom - pad):
        buf.put(left + a + gap // 2, y, '│', paint('panel_rule'))
    if chart:
        practice(buf, body, Rect(left + width - 32, top + 1, 32, height - 2), paint)
    elif draw:
        panel = Rect(left + width - art.width, top + (height - art.height)//2, art.width, art.height)
        paint.pictures.draw(buf, data['art'], panel)
    y = top + 1 + min(3, (height - 2 - len(text)) // 2)
    if card:
        right += (width - (right - left) - b) // 2
        spare = height - 2 - len(text)
        if art and art.width <= b and spare >= art.height:
            h = art.height
            y = top + 1 + (spare - h) // 3
            if paint.pictures.draw(buf, data['art'], Rect(right, y, b, h)):
                y += h + int(spare > h)
    for i, (line, role) in enumerate(text, y):
        if line:
            x = right + (b - display_width(line))//2 if card else right
            buf.put(x, i, line, paint(role, bold=role == 'paper_light'))
    if 'points' in data and [a['key'] for a in body['actions']] == ['s', 'd']:
        # Keep deletion available, away from ordinary progression.
        skill, retire = body['actions']
        n = data['points']
        extra = f" ({n} point{'s' if n != 1 else ''} to spend)" if n else ""
        keys = key_row([{**skill, 'label': skill['label'] + extra}], body.get('back', 'back'), width - 24)
        buf.put(left, bottom, keys, paint('key_text'))
        secondary = retire['key'] + ' ' + retire['label']
        buf.put(left + width - display_width(secondary), bottom, secondary, paint('panel_label'))
    else:
        keys = key_row(body['actions'], body.get('back', 'back'), width)
        buf.put(left + (width - display_width(keys)) // 2, bottom, keys, paint('key_text'))
    return True
