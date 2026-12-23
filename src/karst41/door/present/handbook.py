"""A street guide on the first two pages of local help.

A snapshot of what the caller could see when they pressed ?. No remote
queries, entity lookup or information about a person's underlying identity.
"""
from dataclasses import dataclass
from typing import Any

from karst41.door.cells import CellBuffer, clean_text, display_width, truncate
from karst41.door.present.paint import Paint
from karst41.door.present.street import lease_row, tactical
from karst41.door.screens import bound_key
from karst41.layout import Layout, Rect


@dataclass(frozen=True)
class Guide:
    name: str
    art: str
    night: bool
    keys: tuple[tuple[str, str], ...]
    lines: tuple[str, ...]
    line: str
    safety: str
    advice: str
    lease: str
    sheet: object = None
    inscriptions: tuple[tuple[str, str], ...] = ()


def safety_note(me: dict[str, Any]) -> str:
    """The safety label in words. Design §§5 and 7.3."""
    if me.get('heat_until'):
        if me.get('safety') in ('safe', 'pocket'):
            return "Wardens have your name. You're under cover here."
        return 'Warden patrols pursue you here. Find safe ground.'
    if me.get('safety') == 'pocket':
        return 'Safe ground. Watch the safety word as you leave.'
    if me.get('safety') == 'safe':
        return 'Your body is safe here. A dangerous core can still hurt you.'
    if me.get('safety') == 'contested':
        if me.get('truce'):
            return 'Keep your weapon put away. The guards watch for a draw.'
        return 'Patrols can hurt you. Both callers need grade 5 to fight.'
    if me.get('safety') == 'open':
        return 'Other callers can attack you here at any grade.'
    return ''


def pages(body: dict[str, Any], legend: list[tuple[str, str]], keymap: dict[str, Any], keymap_id: str,
          layout: Layout, lease: str, *, look: bool, plan: bool) -> tuple[Guide, list[str]]:
    """Lay out two short lists in parallel. The full legend follows on overflow."""
    me, place = body['me'], body['street']
    rows = layout.full_text_area.height
    entries = [f'{glyph}  {word}' for glyph, word in legend]
    room = rows - 5
    lines = entries if len(entries) <= room else [*entries[:room-1], f'+{len(entries)-room+1} more']
    foot = body.get('on_foot') or {}
    fight = tactical(body)
    signed = me.get('grade') is not None
    boarding = body.get('boarding')

    def key(action: str) -> str:
        return bound_key(keymap, keymap_id, action)

    def arrows(stem: str) -> str:
        return ''.join(key(stem + '_' + d) for d in ('up', 'down', 'left', 'right'))

    steps = arrows('move')
    fast = arrows('sprint')
    e, jack, walk = key('interact'), key('jack'), foot.get('key')
    travel = key('map')
    controls = [(steps, 'walk one step'), ('Shift-arrows' if fast.startswith('Shift-') else fast, 'run')]
    if boarding:
        controls.append(('Esc / B', 'leave the queue'))
        if look and body.get('notices'):
            controls.append((',', 'read the next notice'))
    else:
        controls.append((e, 'talk or use nearby'))
        if fight:
            controls += [(key('target_next'), 'choose a target'), (key('fire'), 'fire or attack')]
        else:
            if walk:
                controls.append((walk, 'go to mark' if foot['mark'] else 'places on this street'))
            if look:
                controls.append((',', 'look at people'))
            if plan:
                controls.append(('=', 'switch floor plan'))
        controls.append((jack, 'jack in or out'))
    if signed:
        controls += [(key('contracts'), 'work and journal'), (key('inventory'), 'kit and supplies'),
                     (travel, 'city map'), (key('character'), 'your record'), (key('crew'), 'crew or invite')]
    controls.append((key('scrollback'), 'read the log'))
    keys = tuple((k, label) for k, label in controls if k)
    if direction := place.get('direction'):
        line = '    '.join(direction[1:])
    else:
        line = (body.get('lesson') or {}).get('text') or place.get('line', '')
    if fight:
        line = 'The city keeps moving while you read. Esc returns you to the action.'
    elif boarding:
        line = 'The tram can leave while you read. Esc closes this page.'
    safety = str(me.get('safety') or '').upper()
    art = '' if fight else place.get('scene') or me.get('zone', '')
    # The current plate may have travelled with this view. Subsequent
    # deltas copy changed paths, so the cover can keep this one sheet.
    # No actors, live departure boards or threat timers on the snapshot.
    sheet = place.get('sheet') if art else None
    inscriptions = (('{name}', me.get('name', '')), ('{clock}', me.get('clock', '')),
                    ('{lease}', lease_row(me))) if sheet else ()
    guide = Guide(me.get('zone_name', ''), art, bool(place.get('night')),
                  keys, tuple(lines), line, safety, safety_note(me), lease, sheet, inscriptions)

    first = ['THIS SCREEN', *lines, line, safety + '  ' + guide.advice, lease]
    first += [''] * (rows - len(first))
    second = ['GETTING AROUND', '']
    if plan:
        second.append('= opens the full floor plan. Press it again for the street.')
    if look:
        second.append(', looks at people in sight. Left and Right choose. Esc puts it away.')
        if walk:
            second.append(f'While you look, {walk} walks over. People can move on.')
    if walk:
        second.extend([f'{walk} walks to your mark. Esc stops. Use {e} when you arrive.',
                       f'If two things are in reach, {walk} gives the mark priority.',
                       f'Without a mark, {walk} lists places on this street.'])
    if walk and (pace := key('walk_pace')):
        second.append(f'On the way, {pace} runs until you tire. Press it again to walk.')
    if foot.get('map'):
        second.append(f"{foot['map']} then W lists places even during a job. Enter walks.")
        second.append("G on the map picks a trip. Follow each new mark. Esc clears the trip.")
    if not signed:
        second.extend(['', 'You have a number. Follow the painted line to the desk for a name.',
                       'The rack holds cards. Taking one lets you ask. It binds you to no one.',
                       'Try the range for a weapon or the practice jack for the Lattice.'])
    else:
        second.extend(['', '» marks a way out. You may cross into danger.',
                       'A mark keeps its shape. An arrow on the edge points towards it.',
                       'You choose when to open a door, speak or take a job.'])
    second.extend(['', 'A menu never pauses the city.'])
    if len(entries) > room:
        second += ['', 'IN VIEW (all)', *entries]
    second += [''] * (-len(second) % rows)
    return guide, first + second


def draw(buf: CellBuffer, layout: Layout, paint: Paint, guide: Guide, count: int) -> None:
    area = layout.full_text_area
    # Space for two lists, three footnotes and page navigation. On a
    # tall terminal there's room for the street on the cover as well.
    width = min(area.width, 110)
    x = area.x + (area.width - width)//2
    top = area.y-1 if area.height < 18 else area.y
    wanted = max(11, len(guide.lines), len(guide.keys))
    spare = area.height - wanted - 6
    if guide.art and spare >= 6:
        height = 12 if spare >= 12 else 6
        book = paint.pictures.page(guide.art, guide.sheet)
        if book.draw(buf, guide.art, Rect(x, top, width, height), guide.night,
                     fields=dict(guide.inscriptions)):
            top += height + 1
    sub = x + width // 2
    label = 'THIS SCREEN   ' + clean_text(guide.name)
    buf.put(x, top, truncate(label, sub - x - 2), paint('paper_light', bold=True))
    buf.put(sub, top, 'KEYS', paint('paper_light', bold=True))
    bottom = area.bottom - 4
    first = top + 1
    if area.height >= 18:
        buf.put(x, first, '─' * width, paint('panel_rule'))
        first += 1
    for i, line in enumerate(guide.lines[:bottom-first+1], first):
        buf.put(x, i, truncate(line, sub-x-1), paint('panel_text'))
        if '  ' in line:
            glyph = line.split('  ', 1)[0]
            buf.put(x, i, glyph, paint('log_place', bold=True))
    space = min(max((display_width(k) for k, _ in guide.keys), default=0), 12)
    for i, (k, action) in enumerate(guide.keys[:bottom-first+1], first):
        buf.put(sub, i, truncate(k, space), paint('key_text', bold=True))
        buf.put(sub+space+2, i, truncate(action, x+width-sub-space-2), paint('panel_text'))
    for i, line in enumerate([guide.line, guide.safety + '  ' + guide.advice, guide.lease], bottom+1):
        role = 'log_place' if i == bottom+1 else 'panel_text'
        buf.put(x, i, truncate(line, width), paint(role))
    buf.put(x, bottom+2, guide.safety, paint('word_' + guide.safety.lower(), bold=True))
    footer = f'Page 1/{count}   PgDn  Getting around'
    for k, action in guide.keys[bottom-first+1:]:  # At 80x24 the log key can share the last row.
        footer += '    ' + k + '  ' + action
    buf.put(x, area.bottom, truncate(footer, width), paint('panel_label'))
