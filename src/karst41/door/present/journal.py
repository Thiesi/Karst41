"""One private page at a time. Never crop an original, a claim or a control."""

from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.chrome import whole_words
from karst41.door.fit import key_row, wrap_text
from karst41.door.present.paint import Paint
from karst41.layout import Layout, Rect


def paragraphs(lines: list[str]) -> list[str]:
    """The sheets have hard breaks in tables, and soft ones in prose."""
    result: list[str] = []
    section: list[str] = []
    for line in [*lines, '']:
        if line.strip():
            section.append(line)
            continue
        if section:
            if any('  ' in line or line.isupper() for line in section):
                result.extend(section)
            else:
                result.append(' '.join(section))
            section = []
        result.append('')
    return result[:-1]


def reading(kind: str, sheet: dict[str, Any], width: int) -> list[tuple[str, str]]:
    lines = sheet['lines']
    if kind == 'Copy':
        # The heading is already above the picture's caption.
        lines = [*lines[1:3], *paragraphs(lines[3:])]
    elif kind == 'Print':
        lines = lines[1:]
    elif sheet['source']:
        lines = paragraphs(lines)
    elif (len(lines) >= 2 and lines[-2].startswith('Where:') and lines[-1].startswith('Publication:')
          and display_width('   '.join(lines[-2:])) <= width):
        lines = [*lines[:-2], '   '.join(lines[-2:])]
    rows = []
    for i, line in enumerate(lines):
        role = 'panel_text'
        if (kind == 'Copy' and not i) or line.startswith(('Where:', 'Publication:', 'At the time:', 'You wondered:')):
            role = 'panel_label'
        elif line.startswith(('Open question:', 'Filed   /')) or line.isupper():
            role = 'paper_light'
        elif line.startswith('Next action:'):
            role = 'key_text'
        elif line.startswith('Source says:'):
            role = 'log_speech'
        rows.extend((part, role) for part in (wrap_text(line, width) or ['']))
    return rows


def shortened(title: str, width: int) -> str:
    if display_width(title) <= width:
        return title
    return truncate(whole_words(title, width - 3), width - 3) + '...'


def contents(buffer: CellBuffer, area: Rect, body: dict[str, Any], paint: Paint) -> None:
    rows, cursor = body['rows'], body['cursor']
    first = max(0, min(len(rows) - area.height, cursor - area.height // 2))
    for i, item in enumerate(rows[first:first + area.height], first):
        title = shortened(item['cells'][-1], area.width - 3)
        here = i == cursor
        buffer.put(area.x, area.y + i - first, ('>  ' if here else '   ') + title,
                   paint('paper_light' if here else 'panel_label', bold=here))


def bill(buffer: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint) -> bool:
    """The same scan as in the vat, now beside your own collection slip."""
    sheet = body['journal']
    record, reader = sheet['bill'], sheet['reader']
    paper = body['rows'][body['cursor']]
    count = len(body['rows'])
    current = f"{body['cursor'] + 1} of {count}"
    area = layout.full_text_area
    h = layout.viewport.height - 2
    caption = '   /   '.join(paper['cells'])
    scan = record['scan']
    gap = 3
    # Leave room for the original charge line and the complete controls.
    art = paint.pictures.whole(scan, area.width - 40 - gap, h)
    if not art:
        return False
    free = area.width - art.width - gap
    index = min(free - 43 - gap, 32) if free >= 64 + gap and count > 1 else 0
    width = min(free - (index + gap if index else 0), 51)
    lines = reading(paper['cells'][0], sheet, width)
    if not index and count > 1:
        caption = current + '   ' + caption
    span = width + art.width + gap + (index + gap if index else 0)
    keys = ('↑↓ pages   ' if count > 1 else '') + key_row(body['actions'], 'back', 1000)
    if (display_width(keys) > span or display_width(caption) > width
            or display_width(reader) > width or len(lines) + 7 > h):
        return False
    left = area.x + (area.width - span) // 2
    top = layout.viewport.y + (h - art.height) // 2
    image = left + (index + gap if index else 0)
    paint.pictures.draw(buffer, scan, Rect(image, top, art.width, art.height))
    x = image + art.width + gap
    y = layout.viewport.y + (h - len(lines) - 7) // 2
    if index:
        buffer.put(left, y, '   Papers   ' + current, paint('key_text'))
        contents(buffer, Rect(left, y + 2, index, h - (y - layout.viewport.y) - 2), body, paint)
    buffer.put(x, y, caption, paint('paper_light', bold=True))
    buffer.put(x, y+1, reader, paint('panel_strong', bold=True))
    buffer.put(x, y+2, '─' * width, paint('panel_rule'))
    for i, (line, role) in enumerate(lines, y + 4):
        buffer.put(x, i, line, paint(role))
    recovered, total = record['recovered'], record['dropped']
    if recovered is not None and 0 <= recovered <= total and 0 < total <= width:
        row = y + len(lines) + 5
        buffer.put(x, row, '■' * recovered, paint('log_reward', bold=True))
        buffer.put(x + recovered, row, '·' * (total - recovered), paint('panel_label'))
    buffer.put(left, layout.viewport.bottom - 1, keys, paint('key_text'))
    return True


def render(buffer: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint) -> bool:
    """Full plate and a legible page, with a thumb index when it fits.
    Return to the standard contract reader for long or plain documents.
    """
    sheet, rows, cursor = body['journal'], body['rows'], body['cursor']
    item, count = rows[cursor], len(rows)
    if body.get('pages') == 1 and sheet.get('bill'):
        return bill(buffer, body, layout, paint)
    if body.get('pages') != 1 or not (cover := item.get('cover')):
        return False
    kind, title = item['cells']
    label = 'Source' if sheet['source'] else kind
    page = f'{cursor+1} of {count}'
    paper = f'{label}   /   {title}'
    area = layout.full_text_area
    h = layout.viewport.height
    split = area.width >= 96 and count > 1
    width = min(area.width - (34 if split else 0), 76)
    index = min(area.width - width - 3, 35) if split else 0
    span = width + (index + 3 if split else 0)
    left = area.x + (area.width - span) // 2
    x = left + span - width
    if not split and count > 1:
        paper = page + '   ' + paper
    keys = ('↑↓ pages   ' if count > 1 else '') + key_row(body['actions'], 'back', 1000)
    if display_width(paper) > width or display_width(keys) > span:
        return False
    lines = reading(kind, sheet, width)
    if lines and lines[0][0].startswith('Filed   /'):
        filed = paper + '   ' + lines[0][0]
        if display_width(filed) <= width:
            paper = filed
            lines.pop(0)
    size = paint.pictures.whole(cover, area.width, h - 2 - len(lines))
    if not size:
        return False
    room = h - size.height - 2
    depth = max(len(lines), min(room-2, count) if split else 0)
    spare = room - depth
    y = layout.viewport.y + spare // 4
    paint.pictures.draw(buffer, cover, Rect(area.x, y, area.width, size.height),
                        fields={'{name}': sheet['reader']})
    y += size.height + int(spare >= 2)
    buffer.put(x, y, paper, paint('paper_light', bold=True))
    start = y + 1 + int(spare >= 3)
    if split:
        buffer.put(left, y, '   Papers   /   ' + page, paint('key_text'))
        contents(buffer, Rect(left, start, index, depth), body, paint)
    elif count > 1:
        # Even the smallest window can suggest a different paper to read.
        move, arrow = (1, '↓') if cursor+1 < count else (-1, '↑')
        space = width - display_width(paper) - 6
        if space >= 11:
            adjacent = arrow + ' ' + shortened(rows[cursor+move]['cells'][-1], space)
            buffer.put(x+width-display_width(adjacent), y, adjacent, paint('panel_label'))
    for i, (line, role) in enumerate(lines, start):
        buffer.put(x, i, line, paint(role))
    buffer.put(left, start + depth + int(spare > 0), keys, paint('key_text'))
    return True
