"""An open book of calls and answers. The server supplies the singer's part."""

from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.fit import wrap_text
from karst41.door.present.paint import Paint
from karst41.layout import Layout


def staff(buf: CellBuffer, paint: Paint, x: int, y: int, width: int,
          notes: str, accent: str) -> None:
    """Five lines. Short stems up from the low notes and down from the high."""
    rule = paint('panel_rule')
    ink = paint(accent)
    for i in range(5):
        edge = ('┌', '┐') if not i else ('└', '┘') if i == 4 else ('├', '┤')
        buf.put(x, y+i, edge[0] + '─' * (width-2) + edge[1], rule)
    for i, note in enumerate(notes):
        pos = x + 1 + (2*i+1) * (width-3) // (2*len(notes))
        if note == '0':
            buf.put(pos, y+2, '·', paint('panel_label'))
            continue
        row = y + 5 - int(note)
        if row >= y + 2:
            buf.put(pos, row, '▄┘', ink)
            buf.put(pos+1, row-1, '│', ink)
        else:
            buf.put(pos, row, '┌▀', ink)
            buf.put(pos, row+1, '│', ink)


def render(buf: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint) -> bool:
    rows, page = body['rows'], body['song']
    cursor = body['cursor']
    width, height = min(110, layout.full_text_area.width), min(30, layout.viewport.height)
    left = (layout.width - width) // 2
    top = layout.viewport.y + (layout.viewport.height - height) // 2
    a = min(36, width // 3)
    right = left + a + 5
    b = width - a - 5
    keys = top + height - 4
    # Keep the ordinary menu as a fallback for other catalogs.
    n = len(rows)
    groups = [row['group'] for row in rows]
    if (groups != ['hymn'] * 5 + ['dissonance'] * 5 or len(page['lines']) != 2
            or len(page['score']) != 16 or len(page['keys']) != 5):
        return False
    text = wrap_text(page['text'], b)
    access = wrap_text(page['access'], b)
    room = keys - top - (1 + 5 + 2 + len(text) + 1 + len(access))
    if room < 0 or display_width(page['timing']) > b:
        return False
    style = {'hymn': 'log_reward', 'dissonance': 'key_text'}
    accent = style[groups[cursor]]
    label = paint('panel_label')
    ink = paint('panel_text')
    rule = paint('panel_rule')
    lit = paint('paper_light', bold=True)
    for y in range(top, keys):
        buf.put(left+a+2, y, '│', rule)
    step = 2 if keys-top >= 23 else 1
    for first, heading in ((0, 'HYMNS  /  CREW'), (5, 'DISSONANCE  /  TARGET')):
        start = top if not first else top + (keys-top+1)//2
        end = top + (keys-top)//2 if not first else keys
        head = start + max(0, (end-start - 5*step - 1)//2)
        buf.put(left, head, heading, paint(style[groups[first]], bold=True))
        for index in range(first, first+5):
            name, tier, status = rows[index]['cells']
            chosen = index == cursor
            part = ' ' + truncate(name, a-12)
            line = part + ' ' * (a-display_width(part)-11) + tier + ' ' + status.rjust(7) + ' '
            buf.put(left, head+1+(index-first)*step, line,
                    paint('paper_light', reverse=True) if chosen else ink)
    name = rows[cursor]['cells'][0]
    number = f"{cursor+1} / {n}"
    buf.put(right, top, truncate(name.upper(), b-len(number)-2), lit)
    buf.put(right+b-len(number), top, number, label)

    # At height, put the answer on a second staff. At 24 lines
    # the whole piece fits on one line above the call and answer.
    split = room >= 6
    spare = room - (5 if split else 0)
    y = top + 1 + min(1, spare//3)
    for index, phrase in enumerate(page['lines']):
        if split or not index:
            notes = page['score'][index*8:index*8+8] if split else page['score']
            staff(buf, paint, right, y, b, notes, accent)
            y += 5 + (1 if spare >= 4 else 0)
        buf.put(right + (4 if index else 0), y, '"' + phrase + '"',
                paint('log_speech') if index else lit)
        y += 1
        if split and not index and spare >= 5:
            y += 1
    y += min(2, (keys-y-len(text)-1-len(access)+1)//2)
    for line in text:
        buf.put(right, y, line, ink)
        y += 1
    y += min(1, keys-y-1-len(access))
    buf.put(right, y, page['timing'], paint(accent))
    for line in access:
        y += 1
        buf.put(right, y, line, label)

    buf.put(left, keys, '─' * width, rule)
    buf.put(left+1, keys, ' YOUR KEYS ', label)
    for i, holding in enumerate(page['keys']):
        pos = left + (width//2 if i >= 3 else 0)
        buf.put(pos, keys+1+i%3, f" {i+1} ", paint('key_text', reverse=True))
        buf.put(pos+4, keys+1+i%3, truncate(holding, width//2-5), ink if holding != 'Empty' else label)
    buf.put(left+width//2, keys+3, 'Esc  I  F    set an item key', label)
    return True
