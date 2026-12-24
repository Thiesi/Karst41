"""An illuminated service panel and the paper tape under it."""
from typing import Any

from karst41.door.cells import CellBuffer, clean_text, display_width, truncate
from karst41.door.fit import wrap_text
from karst41.door.present.paint import Paint
from karst41.layout import Rect


def spaced(left: str, right: str, width: int) -> str:
    """Reserve the figures on the right before shortening a long label."""
    right = truncate(right, width)
    gap = width - display_width(right)
    left = truncate(left, max(0, gap - 1))
    return left + ' ' * (gap - display_width(left)) + right


def stamp(buf: CellBuffer, area: Rect, name: str, paint: Paint) -> None:
    if name and (art := paint.pictures.whole(name, area.width, area.height)):
        y = area.y + (area.height - art.height) // 2
        paint.pictures.draw(buf, name, Rect(area.x, y, area.width, art.height))


def services(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    rows = body['rows']
    actions = body['actions']
    if not rows or len(actions) != len(rows):
        return False
    # The hotkeys, even N for notices, travel with their own rows.
    labels = [clean_text(row['cells'][0]) for row in rows]
    label_width = max(map(display_width, labels)) + 2
    lines = []
    for action, label, row in zip(actions, labels, rows):
        lines.append(' ' + action['key'].upper() + '   ' + label
                     + ' ' * (label_width - display_width(label)) + clean_text(row['cells'][1]) + ' ')
    width = max(map(display_width, lines))
    if width > area.width or len(lines) > area.height:
        return False
    stride = min(3, max(1, area.height // len(lines)))
    y = area.y + (area.height - (len(lines) - 1) * stride - 1) // 2
    for i, line in enumerate(lines):
        selected = i == body['cursor']
        buf.put(area.x, y + stride * i, line + ' ' * (width - display_width(line)),
                paint('paper_light' if selected else 'panel_text', reverse=selected))
        if not selected:
            buf.put(area.x + 1, y + stride * i, line[1], paint('key_text', bold=True))
    room = area.width - width - 2
    if room > 0:
        stamp(buf, Rect(area.right - room, area.y, room, area.height),
              'under-feed' if room >= 31 else 'under-brass', paint)
    return True


def vacant(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    mode = body['exchange_board']['kind']
    name = {'market': 'seal-kestrel', 'bounties': 'under-roll'}.get(mode, 'under-brass')
    width = min(area.width - 26, 64)
    words = wrap_text(body['detail'], width)
    heading = body['rows'][0]['cells'][0]
    if len(words) + 2 > area.height or display_width(heading) > width:
        return False
    left = area.right - width
    top = area.y + (area.height - len(words) - 2) // 2
    stamp(buf, Rect(area.x, area.y, left - area.x - 3, area.height), name, paint)
    buf.put(left, top, heading, paint('paper_light', bold=True))
    for i, row in enumerate(words):
        buf.put(left, top + 2 + i, row, paint('panel_text'))
    return True


def widths(columns: list[str], rows: list[list[str]], width: int) -> list[int]:
    """Take space from names first. Both parties get their full names below."""
    sizes = [max(display_width(label), *(display_width(row[i]) for row in rows))
             for i, label in enumerate(columns)]
    available = width - (2 * len(columns))
    # Time left, grade and price columns are short. Preserve them.
    while sum(sizes) > available:
        i = sizes.index(max(sizes))
        sizes[i] -= 1
    return sizes


def remaining(value: str) -> str:
    """The named server clock, or the actual result in the history."""
    if value.startswith('Expiry: ') and value.endswith(' s') and value[8:-2].isdecimal():
        minutes, seconds = divmod(int(value[8:-2]), 60)
        if minutes >= 60:
            return f'{minutes // 60}h {minutes % 60:02}m'
        return f'{minutes}m {seconds:02}s' if minutes else f'{seconds}s'
    return value


def lots(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    board = body['exchange_board']
    mode = board['kind']
    cursor = body['cursor']
    rows = [[clean_text(str(value)) for value in row['cells']] for row in body['rows']]
    if mode == 'market':
        for row in rows:
            row[2] = remaining(row[2])
    columns = body['columns']
    sizes = widths(columns, rows, area.width)

    def stripe(fields: list[str]) -> str:
        parts = []
        for field, size in zip(fields, sizes):
            label = truncate(field, size)
            parts.append(label + ' ' * (size - display_width(label)))
        return ' ' + '  '.join(parts) + ' '

    # The line under the table is also where an unabridged identity
    # is read. No poster or bidder names come across with the view.
    detail = body['detail']
    if mode in ('targets', 'bounties'):
        detail = '   '.join(rows[cursor]) + '\n' + detail
    # Reserve room for specific terms before any illustration. At the
    # minimum size the table scrolls so even the longest sale stays whole.
    width = min(area.width, 74)
    words = wrap_text(detail, width)
    available = area.height - 2 - len(words)
    if available < 1:
        return False
    count = min(len(rows), available)
    first = max(0, min(len(rows) - count, cursor - count // 2))
    buf.put(area.x, area.y, stripe(columns), paint('panel_label'))
    for i in range(first, first + count):
        selected = i == cursor
        buf.put(area.x, area.y + 1 + i - first, stripe(rows[i]),
                paint('paper_light' if selected else 'panel_text', reverse=selected))

    # A short list and a large terminal leave space for the stock drawing.
    rule = area.y + 1 + count
    buf.put(area.x, rule, '─' * area.width, paint('panel_rule'))
    space = area.bottom - rule - 1
    longest = max(map(display_width, words), default=0)
    picture = board.get('picture', '')
    left = area.x
    y = rule + 1
    room = area.width - longest - 3
    if picture and room > 0 and (art := paint.pictures.whole(picture, room, space)):
        left += (area.width - longest - art.width - 3) // 2
        stamp(buf, Rect(left, y, art.width, space), picture, paint)
        left += art.width + 3
        y += (space - len(words)) // 2
    else:
        above = space - len(words)
        if picture and above >= 4 and paint.pictures.whole(picture, area.width, above):
            stamp(buf, Rect(left, y, area.width, above), picture, paint)
            y += above
        else:
            y += min(1, above)
        left += (area.width - longest) // 2
    for i, row in enumerate(words):
        buf.put(left, y + i, row, paint('paper_light' if not i else 'panel_text', bold=i == 0))
    return True


def receipt(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    """One item stays under the glass from the table through the sale.
    Separate the extra debit from the bid that is already held.
    """
    board = body['exchange_board']
    picture = board.get('picture')
    amounts = board['amounts']
    # Try the picture, reserving room for full names even at 80 columns.
    # A long description can use its space. A price never gets shortened.
    art = paint.pictures.whole(picture, area.width - 38, area.height) if picture else None
    beside = min(57, area.width - art.width - 3) if art else 0
    for width in (beside, min(80, area.width)):
        if width <= 0:
            continue
        words = wrap_text(board['subject'], width)
        needed = len(words) + len(amounts)
        if needed > area.height:
            continue
        table = max((display_width(label) + len(str(amount)) + 6 for label, amount in amounts), default=0)
        if table > width:
            continue
        if art and width == beside:
            x = area.x + (area.width - width - 3 - art.width) // 2
            stamp(buf, Rect(x, area.y, art.width, area.height), picture, paint)
            x += art.width + 3
        else:
            width = max(table, min(43, width), *map(display_width, words))
            x = area.x + (area.width - width) // 2

        gap = min(3, area.height - needed) if amounts else 0
        y = area.y + (area.height - needed - gap) // 2
        for i, line in enumerate(words):
            buf.put(x, y, line, paint('paper_light' if not i else 'panel_text', bold=i == 0))
            y += 1
        if gap:
            buf.put(x, y + gap // 2, '─' * width, paint('panel_rule'))
            y += gap
        for i, (label, amount) in enumerate(amounts):
            last = i == len(amounts) - 1
            buf.put(x, y, spaced(label, f'{amount} ch', width),
                    paint('paper_light' if last else 'panel_text', bold=last))
            y += 1
        return True
    return False


def render(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint, *, covered: bool = False) -> bool:
    board = body['exchange_board']
    width, height = min(108, area.width), min(27, area.height)
    x = area.x + (area.width - width) // 2
    y = area.y + (area.height - height) // 2
    inner = Rect(x, y + 2, width, height - 4)
    if board['kind'] == 'confirm':
        draw = receipt
        controls = board['note']
    elif board['kind'] == 'terminal':
        draw = services
        controls = '↑↓ select     Enter open     Esc/B back'
    elif not board['total']:
        draw = vacant
        controls = ''
    else:
        draw = lots
        controls = '↑↓ select     PgUp/PgDn move' if board['total'] > 1 else ''
    # A warning may need the whole footer. Move the usable keys onto
    # the desk while that is true, even when it would usually be blank.
    if covered and board['kind'] not in ('terminal', 'confirm'):
        controls = body['hint']
    if display_width(controls) > width or not draw(buf, body, inner, paint):
        return False
    head = spaced(clean_text(board['address']), f"BANK   {board['bank']} ch", width)
    buf.put(x, y, head, paint('paper_light', bold=True))
    buf.put(x, y + 1, '═' * width, paint('panel_rule'))
    if board['kind'] == 'market':
        line = f" F class   {board['group']}     S sort   {board['order']} "
        buf.put(x + 2, y + 1, truncate(line, width - 4), paint('key_text'))
    if board['kind'] == 'confirm':
        if covered:
            buf.put(x + 2, y + 1, ' ' + body['hint'] + ' ', paint('key_text', bold=True))
        if clock := board.get('clock'):
            timer = ' ' + remaining(clock) + ' left '
            buf.put(x + width - len(timer) - 2, y + 1, timer, paint('panel_label'))
        buf.put(x, inner.bottom, '─' * width, paint('panel_rule'))
        buf.put(x, inner.bottom + 1, controls, paint('panel_text'))
        return True
    count = f"{board['number']} / {board['total']}" if board['total'] else ''
    if body['pages'] > 1:
        count = f"Page {body['page']} / {body['pages']}     " + count
    if display_width(controls) + 1 + len(count) > width:
        count = ''
    buf.put(x, inner.bottom, '─' * width, paint('panel_rule'))
    buf.put(x, inner.bottom + 1, spaced(controls, count, width), paint('key_text'))
    return True
