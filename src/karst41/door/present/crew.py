"""G. A patch cord from a caller's band to one other live line."""

from typing import Any

from karst41.door.cells import CellBuffer, clean_text, display_width, truncate
from karst41.door.fit import wrap_text
from karst41.door.present import chrome
from karst41.door.present.paint import Paint
from karst41.layout import Rect


def controls(body: dict[str, Any], width: int) -> list[list[tuple[str, str]]]:
    """Break between commands only. Keep even the leader's last key."""
    result: list[list[tuple[str, str]]] = [[]]
    used = 0
    for action in [*body['actions'], {'key': 'Esc/B', 'label': 'cancel' if body['line']['confirm'] else 'back'}]:
        key = action['key']
        badge = '[' + (key.upper() if len(key) == 1 else key) + ']'
        label = ' ' + clean_text(action['label'])
        cost = display_width(badge + label)
        if used + cost > width:
            result.append([])
            used = 0
        result[-1].append((badge, label))
        used += cost + 2
    return result


def line_card(buf: CellBuffer, area: Rect, body: dict[str, Any], paint: Paint) -> None:
    """The other end of the cord. Health here means integrity on a wire."""
    band = body['line']
    row = body['rows'][body['cursor']] if body['rows'] else {}
    link = row.get('link')
    x, y, w = area.x, area.y, area.width
    paper = paint('panel_text')
    amber = paint('log_place', bold=True)
    live = paint('player_crew', bold=True)
    label = paint('panel_label')
    ink = paint('paper_light', bold=True)
    details = body['detail'].splitlines()
    heading, message = '', ''
    if band['confirm']:
        heading = 'CHECK THE NAME'
        message = details[0]
    elif link == 'member':
        _, _, zone, role = row['cells']
        heading = ('YOUR BAND' if row['self'] else role.upper()) + ('   ♦ BEACON' if row['beacon'] else '')
        if row['jacked']:
            heading += '   JACKED IN'
        hp = row['cells'][1]
        chrome.bar(buf, paint, x, y+2, 'INT' if row['jacked'] else 'HP',
                   int(hp[:-1]), 100, 'bar_hp', hp, width=min(26, w-10))
        buf.put(x, y+3, truncate(zone, w), paper)
        note = next((line for line in details if line.startswith('Route: ')), '')
        if note:
            buf.put(x, y+4, truncate(note, w), paint('key_text', bold=True))
        if row['guard']:
            ready = row['guard'] == 'ready'
            guard = 'ON GUARD' if ready else 'TAKING WATCH   ' + row['guard']
            buf.put(x, y+5, guard, live if ready else amber)
            message = ('Stay near them for the next job step. On watch you can earn a share.'
                       if ready else 'Stay near them. When the clock runs out you can help on a shared job.')
        elif row['self']:
            message = 'C at the board offers work to the crew. Each person signs separately.'
        else:
            message = (f"To guard, stay within {band['tiles']} tiles for {band['seconds']}s."
                       " Stay close for a job step.")
    elif link in ('in', 'out', 'free'):
        heading = {'in': 'INVITATION FROM', 'out': 'WAITING FOR', 'free': 'ONLINE'}[link]
        if link != 'free':
            buf.put(x, y+2, row['cells'][2], amber)
        if link == 'in':
            message = ('A joins the crew. D declines.\n'
                       'Share your area and health. You sign for work separately.')
        elif link == 'out':
            message = 'They can join or decline. Keep playing. You will hear when they join.'
        else:
            message = (f"I sends an invitation for {band['wait']}s.\n"
                       'Share your area and health. You sign for work separately.')
    else:
        heading = 'NO ONE FREE'
        message = 'Try again when another caller is here. You can take work alone.'
    buf.put(x, y, heading, amber if link == 'in' or band['confirm'] else label)
    if row and not band['confirm']:
        buf.put(x, y+1, truncate(row['cells'][0], w), ink)
    start = 6 if link == 'member' and not band['confirm'] else 2 if band['confirm'] else 4
    lines = wrap_text(message, w)
    for i, words in enumerate(lines[:area.height-start], y+start):
        buf.put(x, i, words, paper)


def sockets(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> None:
    """One physical socket per possible band. An offer never fills one."""
    slots = body['line']['limit']
    width, height = 7*slots+5, 6
    if area.height < height+10 or area.width < width:
        return
    x, y = area.x, area.bottom-height-1
    edge = paint('panel_rule')
    steel = paint('panel_label')
    ink = paint('paper_light', bold=True)
    members = [r for r in body['rows'] if r['link'] == 'member']
    buf.put(x, y, '▄'*width, steel)
    for i in range(1, 4):
        buf.put(x, y+i, '██' + '░' * (width-4) + '██', edge)
    buf.put(x, y+4, '▀'*width, steel)
    for i in range(slots):
        pos = x+3+i*7
        row = members[i] if i < len(members) else None
        buf.put(pos, y+1, '▄███▄', steel)
        buf.put(pos, y+2, '█   █', steel)
        buf.put(pos, y+3, '▀███▀', steel)
        if not row:
            buf.put(pos+2, y+2, '○', edge)
            continue
        colour = paint('key_text' if row['self'] else 'player_crew', bold=True)
        buf.put(pos+1, y+2, '▐█▌', colour)
        buf.put(pos+2, y+3, '█', colour)
        buf.put(pos+2, y+4, '│', colour)
        label = 'you' if row['self'] else 'lead' if row['cells'][3] == 'leader' else row['cells'][1]
        buf.put(pos, y+5, label.rjust(4), ink)
    if not members:
        buf.put(x, y+5, 'No crew yet', steel)


def render(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    band = body['line']
    rows, cursor = body['rows'], body['cursor']
    width, height = min(110, area.width), min(24, area.height)
    x = area.x + (area.width-width)//2
    top = area.y + (area.height-height)//2
    keys = controls(body, width)
    joined = bool(band['count'])
    notes = body['detail'].splitlines()
    foot = [] if band['confirm'] else [notes[-1]]
    if joined and not band['confirm']:
        foot = [*notes[:2], *foot]
    shelf = top+height-len(keys)-len(foot)
    if width < 76 or shelf-top < 9:
        return False
    label = paint('panel_label')
    rule = paint('panel_rule')
    light = paint('key_text', bold=True)
    lamp = paint('log_place', bold=True)
    ink = paint('paper_light', bold=True)
    paper = paint('panel_text')
    left = min(43, width*2//5)
    mid = x+left+1
    face = Rect(mid+3, top+1, width-left-4, shelf-top-1)
    # Keep one socket per caller. Tall clients can afford a second row.
    buf.put(x, top, '▐█▌ ', light)
    buf.put(x+4, top, truncate(band['viewer'], left-9), ink)
    count = f"{band['count']}/{band['limit']}"
    if joined:
        buf.put(mid-len(count)-2, top, count, label)
    buf.put(x, top+1, '─'*left, rule)
    main = top+2
    if shelf-top >= 13:
        buf.put(x, main, 'CREW' if joined else 'CALLERS', label)
        main += 2
    slots = shelf-main-1
    stride = 2 if slots >= 2*max(1, min(len(rows), band['limit'])) else 1
    capacity = slots//stride
    start = max(0, min(len(rows)-capacity, cursor-capacity//2))
    plug = main+(cursor-start)*stride
    if rows:
        cord = lamp if rows[cursor]['link'] == 'in' else light
        buf.put(mid, top+1, '┌──', cord)
        for y in range(top+2, plug):
            buf.put(mid, y, '│', cord)
        buf.put(mid-4, plug, '▐█══┘', cord)
    else:
        buf.put(x, main, '○  No invitations', label)
    for index, row in enumerate(rows[start:start+capacity], start):
        y = main+(index-start)*stride
        name, state = row['cells'][:2]
        linked = index == cursor
        member = row['link'] == 'member'
        if member:
            state = ('♦ ' if row['beacon'] else '+ ' if row['cells'][3] == 'leader' else '') + state
        style = lamp if linked else paint('player_crew') if member else paper
        buf.put(x, y, '►' if linked else '○', style)
        cost = display_width(state)
        buf.put(x+2, y, truncate(name, left-cost-7), style)
        buf.put(mid-5-cost, y, state, style if linked else label)
        if stride == 2 and member:
            buf.put(x+2, y+1, truncate(row['cells'][2], left-6), label)
    if len(rows) > 1 and not band['confirm']:
        buf.put(x, shelf-1, f'↑↓ select   {cursor+1}/{len(rows)}', label)
    line_card(buf, face, body, paint)
    if not band['confirm']:
        sockets(buf, body, face, paint)
    for i, note in enumerate(foot, shelf):
        buf.put(x, i, truncate(note, width), label if note == foot[-1] else paper)
    for i, commands in enumerate(keys, shelf+len(foot)):
        column = x
        for badge, word in commands:
            buf.put(column, i, badge, light)
            buf.put(column+len(badge), i, word, paper)
            column += display_width(badge+word)+2
    return True
