"""A street guide on the first two pages of local help.

A snapshot of what the caller could see when they pressed ?. No remote
queries, entity lookup or information about a person's underlying identity.
"""
from dataclasses import dataclass
from typing import Any

from karst41.door.cells import CellBuffer, clean_text, display_width, truncate
from karst41.door.present.paint import Paint
from karst41.door.present.street import lease_row, tactical
from karst41.door.screens import bound_key, movement_keys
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
    tips: tuple[tuple[str, str], ...] = ()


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

    steps = movement_keys(keymap, keymap_id)
    fast = movement_keys(keymap, keymap_id, 'sprint')
    e, jack, walk = key('interact'), key('jack'), foot.get('key')
    travel = key('map')
    run = 'Shift-arrows' if fast.startswith('Shift-') else fast
    if boarding:
        controls = [(steps, 'move out of the queue'), (run, 'run out of the queue'),
                    ('Esc / B', 'leave the queue')]
        if look and body.get('notices') and not fight:
            controls.append((',', 'read the next notice'))
    else:
        controls = [(steps, 'walk one step'), (run, 'run'), (e, 'talk or use nearby')]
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
        controls.append((key('contracts'), 'work and journal'))
        if boarding:
            controls.append((key('abilities'), 'your abilities'))
        else:
            controls += [(key('inventory'), 'kit and supplies'), (travel, 'city map'),
                         (key('character'), 'record, K keys/colour')]
        controls.append((key('crew'), 'crew or invite'))
    elif not boarding:
        controls.append((key('character'), 'band, K keys/colour'))
    controls.append((key('scrollback'), 'read the log'))
    if signed and not fight and not boarding:
        controls += [(key('target_next'), 'target'), (key('fire'), 'fire/strike')]
    keys = tuple((k, label) for k, label in controls if k)
    if direction := place.get('direction'):
        line = '    '.join(direction[1:])
    else:
        line = (body.get('lesson') or {}).get('text') or place.get('line', '')
    if boarding:
        line = 'This guide closes when the tram leaves. Esc returns you to the queue.'
    elif fight:
        line = 'The city keeps moving while you read. Esc returns you to the action.'
    elif not direction and (sneak := me.get('stealth_key')):
        line = sneak + '   Stealth cuts the range at which you are seen. An attack ends it.'
    safety = str(me.get('safety') or '').upper()
    art = '' if fight else place.get('scene') or me.get('zone', '')
    # The current plate may have travelled with this view. Subsequent
    # deltas copy changed paths, so the cover can keep this one sheet.
    # No actors, live departure boards or threat timers on the snapshot.
    sheet = place.get('sheet') if art else None
    inscriptions = (('{name}', me.get('name', '')), ('{clock}', me.get('clock', '')),
                    ('{lease}', lease_row(me))) if sheet else ()
    # A page is at least fifteen lines. Each group starts with a heading
    # (an empty key). Put the whole legend, when needed, on its own page.
    tips = [('', 'GETTING AROUND')]
    if boarding:
        tips += [('Esc', 'Close this page. On the platform, press again to leave the queue.'),
                 (steps, 'Moving cancels your ride. Stay put to board.')]
        if look and body.get('notices') and not fight:
            tips.append((',', 'Turn the platform notices while you wait.'))
    elif not fight:
        if plan:
            tips.append(('=', 'Switch between the street view and the full floor plan.'))
        if look:
            approach = f' [{walk}] walks over.' if walk else ''
            tips.append((',', f'Look at people. ← → choose.{approach} Esc looks away.'))
        if walk:
            tips += [(walk, 'Walk to a mark or list local places if you have none. Esc stops.'),
                     (e, f'Act on arrival. If two things are in reach, [{walk}] picks the mark.')]
            if pace := key('walk_pace'):
                tips.append((pace, 'Run until you tire. Press again to walk.'))
        if foot.get('map') and travel:
            tips += [(travel + ' W', 'List local places even during a job. Enter walks.'),
                     (travel + ' G', 'Choose a place on the map, then G. Follow the marks. Esc clears.')]
    else:
        tips += [(steps, 'Move one step. Keep an eye on who can still see you.'),
                 (fast if not fast.startswith('Shift-') else 'Shift+' + steps, 'Run. Watch your stamina.')]
    if signed:
        tips.append(('»', 'A way out. Check for danger. Edge arrows point to a mark.'))
    if fight and not signed:
        tips += [('', 'AT THE RANGE'),
                 (key('target_next'), 'Pick the training drone. Its shots cannot kill you.'),
                 (key('fire'), 'Raise the pistol. Wait for the cue, then press again to fire.'),
                 ('B', 'Pass the drone and leave the pistol behind.')]
    elif signed and not boarding:
        tips += [('', 'IN A FIGHT'),
                 (key('target_next'), 'Pick a target. Check the name. Esc clears.'),
                 (key('target_prev'), 'Cycle the other way. This can include bystanders.'),
                 (key('fire'), 'Fire or strike. If you raise first, wait. Press again when ready.'),
                 (key('weapon_cycle'), 'Change weapons. The bottom line tells you when you can attack.'),
                 (key('abilities'), 'Read your abilities. 1-5 use quick slots on the street.')]
    elif boarding:
        tips += [('', 'AT THE NEXT STOP'), (travel, 'Check the city map. Choose a stop to see the way there.'),
                 (key('contracts') + ' J', 'Check your journal.')]
    else:
        tips += [('', 'BEFORE YOU SIGN'),
                 ('@', 'You have a number. Follow the painted line to sign for a name.'),
                 (e, 'Try the rail at your bed. Speak to the doctor at her desk.'),
                 ('$', 'The rack holds cards. Taking one binds you to no one.'),
                 ('B', 'At the range, pass the drone or stay and try the pistol.'),
                 (jack, 'Try the practice jack for the Lattice.')]
    guide = Guide(me.get('zone_name', ''), art, bool(place.get('night')),
                  keys, tuple(lines), line, safety, safety_note(me), lease, sheet, inscriptions, tuple(tips))

    first = ['THIS SCREEN', *lines, line, safety + '  ' + guide.advice, lease]
    first += [''] * (rows - len(first))
    second = [(k + '  ' + text).strip() for k, text in tips]
    second += [''] * (-len(second) % rows)
    if len(entries) > room:
        second += ['IN VIEW (all)', *entries]
        second += [''] * (-len(second) % rows)
    return guide, first + second


def directions(buf: CellBuffer, layout: Layout, paint: Paint, guide: Guide, count: int) -> None:
    """Page two. Use the same key column at the gurney and in a fight."""
    area = layout.full_text_area
    width = min(area.width, 92)
    x = area.x + (area.width - width)//2
    gap = max(0, area.height - len(guide.tips))
    y = area.y + gap//3
    label = min(12, max(display_width(k) for k, _ in guide.tips)) + 2
    for i, (k, text) in enumerate(guide.tips):
        if not k:
            if i:
                y += min(2, (gap+1)//2)
            buf.put(x, y, '─' * width, paint('panel_rule'))
            buf.put(x, y, text + ' ', paint('paper_light', bold=True))
        else:
            buf.put(x, y, truncate(k, label-2), paint('key_text', bold=True))
            buf.put(x + label, y, truncate(text, width - label), paint('panel_text'))
        y += 1
    footer = f'Page 2/{count}   PgUp/PgDn   Esc back      A menu never pauses the city.'
    buf.put(x, area.bottom, truncate(footer, width), paint('panel_label'))


def draw(buf: CellBuffer, layout: Layout, paint: Paint, guide: Guide, count: int) -> None:
    area = layout.full_text_area
    # Space for two lists, three footnotes and page navigation. On a
    # tall terminal there's room for the street on the cover as well.
    width = min(area.width, 110)
    x = area.x + (area.width - width)//2
    top = area.y-1 if area.height < 18 else area.y
    # Let the last two controls share the foot of the page before
    # taking away the picture. Keep the two columns at least 11 deep.
    wanted = max(11, len(guide.lines), min(13, len(guide.keys)))
    spare = area.height - wanted - 6
    if guide.art and spare in (5, 11):  # Use the empty row below the top border.
        top -= 1
        spare += 1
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
    # At 80x24 three keys fit at the foot. Keep the keys in colour.
    overflow = guide.keys[bottom-first+1:]
    footer = f'Page 1/{count}   PgDn  Getting around'
    if len(overflow) > 2:
        footer = footer.removeprefix('Page ')
    buf.put(x, area.bottom, footer, paint('panel_label'))
    end = x + display_width(footer)
    for k, action in overflow:
        start = end + 2
        end = start + display_width(k + ' ' + action)
        if end > x + width:
            break
        buf.put(start, area.bottom, k, paint('key_text', bold=True))
        buf.put(end - display_width(action), area.bottom, action, paint('panel_text'))
