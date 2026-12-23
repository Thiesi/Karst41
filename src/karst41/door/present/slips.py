"""A slip to sign or submit, and a personal copy after settlement."""

from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.fit import key_row, wrap_text
from karst41.door.present.paint import Paint
from karst41.layout import Rect


def label(buffer: CellBuffer, x: int, y: int, width: int, text: str, role: str, paint: Paint) -> None:
    buffer.put(x, y, truncate(text, width), paint(role))


def handwriting(buffer: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    """Hold the three lines together. Keep the saved mark still as the nib moves."""
    ink = body.get('ink')
    if not ink or body.get('pages') != 1:
        return False
    choices = ['  '.join(row['cells']) for row in body['rows']]
    cursor, saved = body['cursor'], ink['saved']
    name, title = ink['name'], ink['heading']
    art = ink['portrait'] or body.get('illustration', '')
    # The pen sits on the seam. A short screen can lose the top and
    # bottom of a portrait, never the reader's words or the third option.
    gap = 6 if area.width >= 90 else 3
    left = min(40, area.width - 44)
    width = min(55, area.width - left - gap)
    keys = '↑↓  ' + key_row(body['actions'], 'back', 200)
    if (not choices or max(display_width(s) for s in choices) + 7 > width
            or max(display_width(title), display_width(keys), display_width(name) + 6) > width):
        return False
    notes = [wrap_text(p, width) for p in ink['notes']]
    fixed = 5 + len(choices) + sum(map(len, notes))
    if fixed < area.height:
        fixed += 1  # Let the action keys sit below the last paragraph.
    if fixed > area.height:
        return False
    space = min((area.height - fixed) // (len(notes) + 3), 1)
    height = fixed + space * (len(notes) + 3)
    x = area.x + (area.width - width + left + gap) // 2
    top = area.y + (area.height - height) // 2
    if not paint.pictures.draw(buffer, art, Rect(x-gap-left, area.y, left, area.height)):
        return False
    buffer.put(x, top, title, paint('panel_strong', bold=True))
    sheet = top + 1 + space
    paper = paint('ground_black', 'letter')
    edge = paint('letter')
    buffer.put(x, sheet, '▄' * (width-1), edge)
    y = sheet + 1
    for index, words in enumerate(choices):
        selected = index == cursor
        row = paint('paper_light', 'wire_slot', bold=True) if selected else paper
        buffer.fill(x, y, width, 1, row)
        buffer.put(x+1, y, '√' if index == saved else '·', row)
        buffer.put(x+4, y, words, row)
        if selected:
            buffer.put(x-gap, y, '▀' * (gap-2), paint('paper_light', 'brass'))
            buffer.put(x-2, y, '■►', paint('paper_light'))
        y += 1
        if space and index + 1 < len(choices):
            buffer.fill(x, y, width, 1, paper)
            y += 1
    buffer.fill(x, y, width, 1, paper)
    buffer.put(x + width - display_width(name) - 2, y, name, paper)
    buffer.put(x, y+1, '▀' * (width-2), edge)
    y += 2
    for i, paragraph in enumerate(notes):
        y += space
        role = 'log_speech' if i == 0 else 'panel_text' if i == 1 else 'paper_light'
        for line in paragraph:
            buffer.put(x, y, line, paint(role))
            y += 1
    buffer.put(x, top + height - 1, keys, paint('key_text', bold=True))
    return True


def receipt(buffer: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    """An object on the bar with a signed slip. Retain the normal paged
    contract layout whenever any word, key or payment would be lost."""
    pending = body.get('signature')
    ticket = pending or body.get('receipt')
    if not ticket or body.get('pages') != 1 or not body.get('rows'):
        return False
    name = str(body.get('illustration', ''))
    picture = paint.pictures.get(name, area.height)
    gap = 4 if area.width > 90 else 2
    art = min(34 if area.width < 88 else 40, picture.width) if picture else 0
    if pending and pending.get('crew') and area.width < 94:
        small = paint.pictures.whole(name, area.width - 55, area.height)
        if small:
            art = small.width
    width = min(58, area.width - gap - art)
    if not picture or width < 32 or area.height < picture.height - 1:
        return False
    title = str(pending['job'] if pending else body['rows'][0]['cells'][-1])
    payee = (('SIGN' if pending['verb'] == 'start' else 'COLLECT')+'   /   '+str(pending['worker'])
             if pending else 'PAID   /   '+str(ticket['name']))
    if pending and pending.get('crew'):
        payee = ('START' if pending['verb'] == 'start' else 'TURN IN')+'   /   '+str(pending['worker'])
    if max(display_width(title), display_width(payee)) > width:
        return False
    chunks = [wrap_text(p, width) for p in ticket['paragraphs']]
    length = sum(map(len, chunks))
    spaces = len(chunks) - 1 if length + len(chunks) + 3 <= area.height else 0
    height = length + spaces + 4
    if height > area.height:
        return False
    left = area.x + (area.width - width - gap - art) // 2
    x = left + art + gap
    top = area.y + (area.height - height) // 2
    paint.pictures.draw(buffer, name, Rect(left, area.y, art, area.height))
    label(buffer, x, top, width, payee, 'panel_label' if pending else 'log_reward', paint)
    label(buffer, x, top+1, width, title, 'paper_light', paint)
    y = top + 3
    for i, lines in enumerate(chunks):
        role = 'log_reward' if i == len(chunks)-1 else (
            'log_speech' if lines and lines[0].startswith('"') else 'panel_text')
        if lines and lines[0].startswith(('No step', 'Helper.', 'Nothing on', 'Nobody earned')):
            role = 'paper_light'
        for line in lines:
            # Keep each faction and its standing together until the very last wrap.
            label(buffer, x, y, width, line.replace('\xa0', ' '), role, paint)
            y += 1
        if spaces:
            y += 1
    keys = key_row(body.get('actions', []), 'cancel' if pending else 'leave', width)
    label(buffer, x, top+height-1, width, keys, 'key_text', paint)
    return True


def order_lines(parts: list[str], hand: int | None, width: int) -> list[tuple[str, list[str]]]:
    """The same complete paragraphs as the card, in their original order."""
    paragraphs = []
    for i, words in enumerate(parts):
        if not words:
            continue
        if i == hand:
            kind = 'hand'
        elif i == 0:
            kind = 'next'
        elif words.startswith(('No step', 'Helper.', 'Nothing on', 'Nobody earned')):
            kind = 'short'
        elif words.startswith(('Your work is', 'Your reward:', 'Your rate:')):
            kind = 'wage'
        elif words.startswith(('Progress:', 'Action:', 'In hand:', 'Empty-handed.')):
            kind = 'next'
        else:
            kind = 'plain'
        lines = [t.replace('\xa0', ' ') for t in wrap_text(words, width)]
        if any(display_width(line) > width for line in lines):
            return []
        paragraphs.append((kind, lines))
    return paragraphs


def sheet(buffer: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    """One current order. An illustration and the punches on its left edge.

    A time limit, a board or another job keeps the list. Never lose a line
    of instruction or an action to make the fold fit.
    """
    order, parts = body.get('order'), body.get('stub')
    if not order or not parts or len(body.get('rows', ())) != 1 or body.get('pages') != 1:
        return False
    stamp, title = body['rows'][0]['cells']
    worker = order['worker']
    name = body['illustration']
    verbs = key_row(body['actions'], 'back', 1000)
    if (prompt := body.get('_in_hand')) and display_width(prompt + '  ' + verbs) <= area.width:
        verbs = prompt + '  ' + verbs
    done, steps = order['done'], order['steps']
    art = paint.pictures.whole(name, area.width - 55, area.height - 5)
    if not art:
        return False
    space = 4 if area.width >= 100 else 2
    left = min(area.width - space - 50, art.width + 2)
    width = min(area.width - left - space, 60)
    head = 'Crew steps' if order['crew'] else 'Job steps'
    if (display_width(verbs) > area.width or display_width(title) + 2 > width
            or max(display_width(stamp), display_width(worker), len(head) + 1 + steps * 2) > left):
        return False
    paragraphs = order_lines(parts, body.get('hand'), width - 2)
    if not paragraphs:
        return False
    count = sum(len(lines) for _, lines in paragraphs)
    if count + 3 > area.height:
        return False
    gap = int(count + len(paragraphs) + 3 <= area.height)
    text = count + gap * len(paragraphs) + 3
    picture = art.height + 5
    captions = done if (len(done) + 1 <= area.height - picture
                        and all(display_width(s)+3 <= left for s in done)) else []
    if captions:
        picture += 1 + len(captions)
    # A previous receipt is part of the crew's report, never a new sound
    # nearby. A small screen still has the original entry in the log.
    report = wrap_text(str(order.get('entry') or ''), width - 2)
    if report and len(report) + 3 <= area.height - text:
        text += len(report) + 3
    else:
        report = []
    height = max(text, picture)
    x = area.x + (area.width - left - space - width) // 2
    y = area.y + (area.height - height) // 2
    right = x + left + space
    paper = paint('ground_black', 'letter')
    band = paint('paper_light', 'ground_black', reverse=True)
    left_top = y + (height - picture) // 2
    buffer.fill(x, left_top, left, 1, paper)
    buffer.put(x + (left - display_width(worker)) // 2, left_top, worker, paper)
    buffer.put(x + (left - display_width(stamp)) // 2, left_top + 1, stamp, paint('paper_light', bold=True))
    paint.pictures.draw(buffer, name, Rect(x, left_top+2, left, art.height))
    holes = head + '  ' + ' '.join('√' if i < len(done) else '·' for i in range(steps))
    row = left_top + 2 + art.height
    buffer.fill(x, row, left, 1, paper)
    buffer.put(x + (left - len(holes)) // 2, row, holes, paper)
    for i, line in enumerate(captions):
        buffer.put(x, row+2+i, '√', paint('log_reward'))
        buffer.put(x+3, row+2+i, line, paint('panel_label'))
    first = y + (height - text) // 2
    buffer.fill(right, first, width, 1, band)
    buffer.put(right+1, first, title, band)
    pos = first + 1
    for kind, lines in paragraphs:
        pos += gap
        style = {'hand': paper, 'next': paint('paper_light', bold=True), 'plain': paint('panel_text'),
                 'wage': paint('log_reward', bold=True), 'short': band}[kind]
        for line in lines:
            if kind in ('hand', 'short'):
                buffer.fill(right, pos, width, 1, style)
            buffer.put(right+1, pos, line, style)
            pos += 1
    if report:
        mark = ' Crew report ' if order['crew'] else ' Last entry '
        buffer.put(right+1, pos+1, mark.ljust(width-2, '─'), paint('panel_label'))
        for i, line in enumerate(report):
            buffer.put(right+1, pos+2+i, line, paint('log_speech'))
    buffer.put(x, y + height-2, '─' * (left + space + width), paint('panel_rule'))
    start = area.x + (area.width - display_width(verbs)) // 2
    buffer.put(start, y + height-1, verbs, paint('key_text', bold=True))
    return True


def counterfoil(buffer: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint, wide: bool) -> bool:
    """A signed sheet, on small terminals in the space below the list.
    Use the compact drawing only when it costs no words or keys.
    """
    parts = body.get('stub')
    if not parts or body.get('pages') != 1:
        return False
    name = str(body.get('illustration', ''))
    # A two-column menu already has the illustration in the left leaf.
    art = None if wide else paint.pictures.whole(name, area.width - 44, area.height)
    for attempt in ((art, None) if art else (None,)):
        width = area.width - (attempt.width + 2 if attempt else 0)
        lines: list[tuple[str, str]] = []
        for i, part in enumerate(parts):
            role = 'panel_text'
            if part.startswith(('Next:', 'Action:', 'Progress:', 'In hand:', 'Empty-handed.',
                                 'Take   ', 'Deliver   ', 'Enter   ', 'Mark   ', 'Read   ',
                                 'Meet   ', 'Destroy   ', 'To   ')):
                role = 'paper_light'
            elif part.startswith(('Your reward:', 'Your solo reward:', 'Paid:', 'Your rate:', 'Your work is')):
                role = 'log_reward'
            elif part.startswith('"') or i == body.get('hand'):
                role = 'log_speech'
            elif part.startswith(('Signed by', 'No fee.', 'Retries allowed.')):
                role = 'panel_label'
            for line in wrap_text(part, width):
                lines.append((line.replace('\xa0', ' '), role))
        if len(lines) > area.height:
            lines = [row for row in lines if row[0]]
        if len(lines) <= area.height and all(display_width(row[0]) <= width for row in lines):
            break
        if not attempt:
            return False
    x = area.right - width
    if attempt:
        pad = (area.height - attempt.height) // 2
        paint.pictures.draw(buffer, name, Rect(area.x, area.y + pad, attempt.width, attempt.height))
    top = area.y + (area.height - len(lines)) // 2
    for i, (row, role) in enumerate(lines):
        buffer.put(x, top+i, row, paint(role))
    return True


def illustration(buffer: CellBuffer, body: dict[str, Any], listing: Rect, used: int, paint: Paint) -> None:
    """Only take unused lines. No overlap with a long list or the detail."""
    area = Rect(listing.x, listing.y + used, listing.width, listing.height - used)
    name = str(body.get('illustration', ''))
    art = paint.pictures.get(name, area.height)
    if art and art.width <= area.width and art.height - 1 <= area.height:
        paint.pictures.draw(buffer, name, area)


def keys(actions: list[dict[str, Any]], back: str, width: int) -> str:
    """In a narrow contract card, keep the page controls and exit visible."""
    complete = key_row(actions, back, 1000)
    if display_width(complete) <= width:
        return complete
    short = {'previous': 'prev', 'journal': 'notes', 'work board': 'board'}
    groups = [str(a['key'])+' '+short.get(a['label'], a['label']) for a in actions]
    # The work order already prints the four choices beside the outcomes.
    choices = ['1 common', '2 reserve', '3 common crew', '4 reserve crew']
    if choices[0] in groups:
        pos = groups.index(choices[0])
        if groups[pos:pos+len(choices)] == choices:
            groups[pos:pos+len(choices)] = ['1/2 solo', '3/4 crew']
    compact = ' '.join([*groups, 'Esc/B '+back])
    if display_width(compact) <= width:
        return compact
    return key_row(actions, back, width)
