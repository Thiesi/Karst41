"""A slip to sign or submit, and a personal copy after settlement."""

from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.fit import key_row, wrap_text
from karst41.door.present.paint import Paint
from karst41.layout import Rect


def label(buffer: CellBuffer, x: int, y: int, width: int, text: str, role: str, paint: Paint) -> None:
    buffer.put(x, y, truncate(text, width), paint(role))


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
