"""A public skyline over the caller's own, strictly local street plan."""

from collections import Counter
from dataclasses import dataclass, replace
from typing import Any

from karst41.door import chrome as words, marks
from karst41.door.cells import CellBuffer, clean_text, display_width, truncate
from karst41.door.present import tram
from karst41.door.present.paint import Paint
from karst41.door.present.places import for_frame
from karst41.door.fit import wrap_text
from karst41.door.present.crowd import foreground
from karst41.layout import Layout, Rect


@dataclass(frozen=True)
class Plan:
    area: Rect
    origin: tuple[int, int]
    pitch: int

    def bounds(self, vp: dict[str, int]) -> tuple[int, int, int, int]:
        x, y = self.origin
        return (max(self.area.x, x), max(self.area.y, y),
                min(self.area.right - 1, x + (vp['w'] - 1) * self.pitch),
                min(self.area.bottom, y + vp['h']) - 1)


def extend(glyph: str) -> str:
    """A tile spans two terminal columns on a roomy indoor plan."""
    if glyph in '█░▒▓≈▀▄':
        return glyph
    if glyph in '╔╚╠╦╩╬═╟╞╤╧':
        return '═'
    if glyph in '┌└├┬┴┼─':
        return '─'
    return ' '


def tactical(body: dict[str, Any]) -> bool:
    """Give combat and immediate warnings the entire disclosed viewport.

    A Warden file outlasts an encounter. Keep the street usable until
    there is a visible threat, a target or one of the other urgent facts.
    """
    me = body['me']
    return bool(body.get('aim') or body.get('target') or body.get('hazards') or me.get('hunted')
                or me.get('marked_until') or me.get('channel')
                or any(n.get('relation') == '!' for n in body.get('nearby', ())))


def choices(body: dict[str, Any]) -> list[str]:
    """The order on the glass. Only current, directly visible people."""
    people = body.get('street', {}).get('people')
    if not people or body.get('boarding') or tactical(body):
        return []
    order = [n['id'] for n in body.get('nearby', ()) if n['id'] in people]
    first = body['street'].get('recognise')
    if first in order:
        order.insert(0, order.pop(order.index(first)))
    return order


def study(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint,
          me: dict[str, Any]) -> str:
    """Hold the street level and its exits in place. Replace the sky only."""
    subject = body.get('_observe')
    data = body['street'].get('people', {}).get(subject)
    if not data:
        return ''
    other = next((a for a in body['actors'] if a['id'] == subject), None)
    npc = next((a for a in body['nearby'] if a['id'] == subject), None)
    if not other or not npc:
        return ''
    order = choices(body)
    if subject not in order:
        return ''
    direction = bearing(other['x'] - me['x'], other['y'] - me['y'])
    course = f"{order.index(subject) + 1} / {len(order)}    {direction}"
    if npc.get('speech'):
        course += '    News'
    title = clean_text(npc['name'])
    wide = area.width >= 76
    w = min(32 if wide else 21, area.width - max(30, display_width(title)) - 4)
    gap = 3 if wide else 2
    width = min(area.width - w - gap - 1, 60)
    detail = wrap_text(data['detail'], width)
    gap_y = 1 if len(detail) + 3 <= area.height else 0
    if len(detail) + 2 > area.height:
        return ''
    left = area.x + (area.width - w - width - gap) // 2
    picture = Rect(left, area.y, w, area.height)
    if not data['face'] or not paint.pictures.portrait(buf, data['face'], picture):
        paint.pictures.draw(buf, body['me']['zone'], picture, bool(body['street'].get('night')))
    x = left + w + gap
    top = area.y + (area.height - len(detail) - 2 - gap_y) // 2
    buf.put(x, top, truncate(title, width), paint('paper_light', bold=True))
    buf.put(x, top + 1, truncate(course, width), paint('key_text'))
    for i, line in enumerate(detail, top + 2 + gap_y):
        buf.put(x, i, line, paint('panel_text'))
    return data['line']


def heat_time(me: dict[str, Any]) -> str:
    """Only seconds sent by the server, including any Curfew extension."""
    left = me.get('heat_seconds')
    return f'{left//60}m {left%60:02d}s' if left else ''


def lease_row(me: dict[str, Any]) -> str:
    """Terminal UI 2.4: `on the roll`, then `sig n/90` at grade 5, then `day n/90`.

    Day n counts from 1 on the day of decant; grades never fall, so `sig`
    never reverts to `day`.
    """
    if me.get('legal_at'):
        return 'on the roll'
    day = min(90, int(me.get('lease_days', 0)) + 1)
    return f"{'sig' if (me.get('grade') or 0) >= 5 else 'day'} {day}/90"


def crop(body: dict[str, Any], row: int, height: int) -> int:
    """Centre on the caller, trading blank margins for more of a known room."""
    extent = body['viewport']['h']
    top = row - height // 2
    chart = body.get('charted')
    if chart and body.get('street') and 0 <= row < extent <= len(body.get('tiles', ())):
        # Both live and remembered terrain count. The chart can also have
        # public ground (-3) where the caller hasn't been yet. Only -1
        # in both grids is blank. Never infer a room from an illustration.
        tiles = body['tiles']

        def known(y: int) -> bool:
            return (any(value != -1 for value in tiles[y])
                    or (y < len(chart) and any(value != -1 for value in chart[y])))

        start = next((y for y in range(row) if known(y)), row)
        end = next((y+1 for y in range(extent-1, row, -1) if known(y)), row+1)
        if end - start <= height:
            top = (start + end - height) // 2
        else:
            top = max(start, min(end - height, top))
        # Two rows of warning at either end still take priority.
        top = max(row - height + 3, min(row - 2, top))
    return max(0, min(extent - height, top))


def frame(buffer: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> Plan:
    vp, street = body['viewport'], body.get('street')
    pitch = 2 if street and vp['w'] * 2 <= area.width else 1
    me = next((a for a in body.get('actors', ()) if a.get('role') == 'player_self'), None)
    if street and me and not tactical(body) and not body.get('_plan_only'):
        name = body['me']['zone']
        closer = street.get('scene', '')
        book = paint.pictures.page(closer, street.get('sheet'))
        if closer in book.sources:
            name = closer
        night = bool(street.get('night'))
        # At the floor, leave ten rows to walk in. The small drawing is
        # separately composed. At 120 by 36 there is room for the full one.
        card = book.get(name, min(12, area.height - 11), night)
        if card:
            h = min(area.height - 11, card.height - 1)
            illustration = Rect(area.x, area.y, area.width, h)
            paper = body.get('boarding') and body.get('notices') and body.get('_observe_key')
            if paper:
                line_text = tram.notice(buffer, illustration, body, paint)
            else:
                line_text = study(buffer, body, illustration, paint, me) if body.get('_observe') else ''
            if not line_text:
                record = body['me']
                fields = {'{name}': record.get('name', ''), '{lease}': lease_row(record),
                          '{heat}': heat_time(record),
                          '{grade}': 'G' + str(record.get('grade', '')), '{clock}': record.get('clock', '')}
                for i, count in enumerate(street.get('stitches', ())):
                    # Six samples along each hem. The number beside them
                    # still changes when every space is full.
                    thread = ('║║║', '▀▄▀', '▌█▐')[i]
                    marks = ' '.join(thread if j < count else ' · ' for j in range(6))
                    total = str(count) if count <= 99999 else '99999+'
                    fields[f'{{hem-{i+1}}}'] = f'{marks} {total:>6}'
                for train in body.get('timetable', ()):
                    # The assigned platform stays the same even if this caller
                    # is boarding the second service, now first on the board.
                    gate = str(train.get('gate', ''))
                    seconds = str(train['seconds']) + 's'
                    fields[f'{{bell-{gate}}}'] = ('HOLD ' + seconds if train.get('held') else seconds).center(9)
                    # Coarse split flaps on the concourse, seconds on the clocks.
                    word = ('HELD' if train.get('held') else 'LAST CALL' if 0 < train['seconds'] <= 10
                            else str(train.get('stop', '')).upper())
                    fields[f'{{flap-{gate}}}'] = f'{gate} {word}'.center(14)
                book.draw(buffer, name, illustration, night, fields=fields,
                          fill_blank=street.get('fill_blank'))
                foreground(buffer, book, name, body, illustration, night)
                line_text = street.get('glance') or street.get('line', '')
                call = next((t['call'] for t in body.get('timetable', ()) if t.get('call')), '')
                if paper:
                    line_text = '[,] read   ' + body['notices'][0][0]
                elif (call and not street.get('personal') and not street.get('glance')
                      and not street.get('recognise')):
                    line_text = call
                elif street.get('recognise') and body.get('_observe_key') and not body.get('walking'):
                    aid = street['recognise']
                    person = next((p for p in body['actors'] if p['id'] == aid), None)
                    other = next((n for n in body['nearby'] if n['id'] == aid), None)
                    if person and other and aid in street.get('people', {}):
                        direction = bearing(person['x'] - me['x'], person['y'] - me['y'])
                        key = f"[,] {clean_text(other['name'])}"
                        if street.get('sheet'):
                            if display_width(line_text + key) + 5 <= area.width:
                                line_text += '   ' + key
                        else:
                            line_text = f"{key}  {direction}"
                            detail = street['people'][aid]['line']
                            if display_width(line_text + detail) + 5 <= area.width:
                                line_text += '   ' + detail
            words = truncate(line_text, area.width - 2)
            line = area.y + h
            buffer.fill(area.x, line, area.width, 1, paint('panel_rule', 'ground_black'))
            buffer.put(area.x + (area.width - display_width(words)) // 2, line, words,
                       paint('paper_light' if street.get('personal') else 'log_place', 'ground_black'))
            area = Rect(area.x, line + 1, area.width, area.height - h - 1)
    # A fitting axis stays absolutely still. A cut into a tall viewport
    # follows the caller without ever looking outside the disclosed cells.
    x = area.x + max(0, (area.width - vp['w'] * pitch) // 2)
    y = area.y + max(0, (area.height - vp['h']) // 2)
    if me and vp['h'] > area.height:
        # Keep the cropped plan still until the caller reaches its
        # two-row margin. The full view always follows the server.
        key = body['me']['zone'], vp['y'], vp['h'], area.height
        old_key, shift = getattr(paint, 'plan_scroll', (None, 0))
        row = me['y'] - vp['y']
        if key != old_key or not 2 <= row - shift < area.height - 2:
            shift = crop(body, row, area.height)
            paint.plan_scroll = key, shift
        y -= shift
    return Plan(area, (x, y), pitch)


def bearing(dx: int, dy: int) -> str:
    """Relative displacement of an already disclosed tile, not a path."""
    x = ('→' if dx > 0 else '←') + str(abs(dx)) if dx else ''
    y = ('↓' if dy > 0 else '↑') + str(abs(dy)) if dy else ''
    return ' '.join(filter(None, (x, y))) or 'here'


def visible_labels(body: dict[str, Any]) -> list[tuple[int, int, str]]:
    """Cross-check a fixture against the current sight grid, including during a scroll."""
    vp = body['viewport']
    return [(x, y, name) for x, y, name in body['street'].get('labels', ())
            if 0 <= x - vp['x'] < vp['w'] and 0 <= y - vp['y'] < vp['h']
            and body['tiles'][y - vp['y']][x - vp['x']] >= 0]


def job_line(body: dict[str, Any], layout: Layout) -> bool:
    """The small street has room for a job across the rule above the log."""
    return bool(body.get('street') and (body.get('objective') or {}).get('compact_hint')
                and (not layout.wide or layout.height < 32 or tactical(body)
                     or body.get('crew') or body.get('boarding')))


def delivery(buf: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint) -> None:
    """What you promised on the left. The next road or bearing on the right.

    The junction and both ends of the safety frame stay visible. A name
    here is always from the objective. Distances are to its public marks.
    The keys and their time/cost go together on the action row below.
    """
    if not job_line(body, layout):
        return
    objective = body['objective']
    width, side = layout.viewport.width - 2, layout.side.width - 2
    parts = words.objective_parts(objective)
    right = parts['route']
    if not right and parts['where'] and parts['where'] != words.MARKED:
        right = parts['where']
    if not right and (spots := marks.mark_tiles(body)):
        me = next((a for a in body['actors'] if a.get('role') == 'player_self'), None)
        if me:
            x, y = me['x'], me['y']
            tx, ty = min(spots, key=lambda p: abs(p[0]-x) + abs(p[1]-y))
            right = 'Mark ' + bearing(tx-x, ty-y)
    suffix = str(objective.get('progress') or '')
    label = parts['label'].removesuffix(' ' + suffix) if suffix else parts['label']
    if parts['window']:
        suffix = '  '.join(filter(None, (suffix, parts['window'])))
    if parts['route'] and parts['where'] and parts['where'] != words.MARKED:
        whole = label + ', ' + parts['where']
        if display_width('Next: ' + whole + '  ' + suffix) <= width:
            label = whole
    if suffix:
        suffix = '  ' + clean_text(suffix)
    budget = width - display_width(suffix) - 6
    lead = 'Next: ' + truncate(words.whole_words(label, budget), max(0, budget))
    y = layout.separator.y
    buf.put(layout.viewport.x, y, ' ' + truncate(lead + suffix, width) + ' ',
            paint('paper_light', 'ground_black', bold=True))
    if right:
        # Prefer the name itself to "via Central" for Central Tram Hub.
        if display_width(right) > side:
            right = right.removeprefix('via ')
        right = truncate(words.whole_words(right, side), side)
        buf.put(layout.side.x + (side-display_width(right))//2, y, ' ' + right + ' ',
                paint('key_text', 'ground_black', bold=True))


def passers(body: dict[str, Any]) -> list[tuple[dict[str, Any], int]]:
    """Fold only publicly identical, quiet civilians, never callers.

    Looking, talking, news and threats need individual rows. Each
    person still has their own position, silhouette and observation.
    """
    nearby = body.get('nearby', ())
    people = body.get('street', {}).get('people')
    if not people or body.get('_observe') or tactical(body):
        return [(n, 1) for n in nearby]
    focus = (body.get('focus') or {}).get('id')
    entries: list[tuple[dict[str, Any], int]] = []
    first: dict[tuple[str, str], int] = {}
    for n in nearby:
        if (n['id'] in people and n.get('class') == 'civilian' and n.get('relation') == '~'
                and not n.get('speech') and not n.get('jacked') and n['id'] != focus):
            key = n['name'], n.get('role', '')
            if key in first:
                i = first[key]
                example, count = entries[i]
                if count < 9:
                    entries[i] = example, count + 1
                    continue
            first[key] = len(entries)
        entries.append((n, 1))
    return entries


def namesakes(body: dict[str, Any], others: list[tuple[dict[str, Any], int]],
              actors: dict[str, dict[str, Any]], here: dict[str, Any] | None,
              budget: int) -> dict[str, str]:
    """Two staff with the same public name. Point out which one has news.

    Keep both the occupation and the bearing on one line when possible.
    A lone 'player' might be mistaken for another caller at the card table.
    """
    faces = body.get('street', {}).get('people')
    if not here or not faces or len(others) < 2 or tactical(body):
        return {}
    staff = [n for n, count in others if count == 1 and n['id'] in faces and n['id'] in actors
             and n.get('class') == 'service' and not n.get('jacked')]
    if len(staff) < 2:
        return {}
    totals = Counter(n['name'] for n in staff)
    offsets = {}
    for n in staff:
        if totals[n['name']] < 2:
            continue
        actor = actors[n['id']]
        vector = bearing(actor['x'] - here['x'], actor['y'] - here['y'])
        if display_width(vector) > 7:
            continue
        name = clean_text(n['name']).strip()
        compact = vector.replace(' ', '')
        variants = ('  ' + vector, ' ' + vector, ' ' + compact)
        if compact.startswith(('→', '←', '↑', '↓')):
            variants += (compact,)
        offset = next((v for v in variants if display_width(name + v) <= budget), '')
        if offset:
            offsets[n['id']] = offset
        elif (word := words.person_word(name)) and display_width(word + '  ' + vector) <= budget:
            offsets[n['id']] = '  ' + vector
    return offsets


def glimpse(buf: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint,
            top: int, limit: int) -> None:
    """Let one person catch your eye. Never displace a route or action."""
    if (limit - top < 4 or body.get('_observe') or body.get('walking') or body.get('boarding')
            or body.get('_plan_only') or not body.get('_observe_key')):
        return
    from karst41.door.present.chrome import rule
    street = body['street']
    faces = street.get('people', {})
    actors = {a['id']: a for a in body['actors']}
    me = next((a for a in actors.values() if a.get('role') == 'player_self'), None)
    if not me or not faces:
        return
    focus = (body.get('focus') or {}).get('id')
    x, w = layout.side.x + 1, layout.side.width - 2
    for other in sorted(body.get('nearby', ()), key=lambda n: n['id'] != focus):
        data = faces.get(other['id'])
        actor = actors.get(other['id'])
        if not data or not actor or data['line'] == street.get('glance'):
            continue
        name = clean_text(other['name'])
        if display_width(name) > w - 1:
            if other['id'] != focus:
                continue
            # The person at hand may have a long name. Resolve any
            # collision using the same public names as the panel.
            public = [name, *(n['name'] for n in body['nearby'] if n['id'] != focus)]
            name = words.panel_names(public, [w - 4] * len(public))[0]
        lines = wrap_text(data['line'], w)
        if top + len(lines) + 2 > limit:
            continue
        offset = bearing(actor['x'] - me['x'], actor['y'] - me['y'])
        for suffix in (offset, offset.replace(' ', '')):
            if display_width(name) + 1 + display_width(suffix) <= w - 1:
                name += ' ' + suffix
                break
        rule(buf, layout, paint, top, name, 'log_speaker')
        top += 1
        height = min(10, limit - top - len(lines) - 1)
        if height >= (6 if other['id'] == focus else 8) and data.get('face'):
            if paint.pictures.portrait(buf, data['face'], Rect(x, top, w, height)):
                top += height
        for index, line in enumerate(lines):
            buf.put(x, top + index, line, paint('panel_text'))
        return


def below(buf: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint,
          top: int, limit: int) -> None:
    """Use spare rows only, below protected threat, crew and action information."""
    from karst41.door.present.chrome import rule

    x, w = layout.side.x + 1, layout.side.width - 2
    me = next((a for a in body['actors'] if a.get('role') == 'player_self'), None)
    if not me or limit <= top:
        return
    if tactical(body):
        if body.get('target'):
            # Without a live sight, never suggest firing.
            text = 'Tab switch target' if body['target'].get('relation') == 'hostile' else 'Check before firing'
        else:
            text = 'Tab select target'
        buf.put(x, limit - 1, text, paint('log_danger', bold=True))
        return
    keys = []
    foot = body.get('on_foot')
    if foot and not foot.get('reached'):
        label = ' focus' if foot.get('close') else ' walk' if foot['mark'] else ' places'
        keys.append('[' + foot['key'] + ']' + label)
    if body.get('_observe_key') and choices(body):
        keys.append('[,] look')
        if limit - top >= 2 and body.get('_plan_key', True):
            limit -= 1
            buf.put(x, limit, '[=] street' if body.get('_plan_only') else '[=] plan', paint('key_text'))
    elif body.get('_plan_key', True):
        keys.append('[=] street' if body.get('_plan_only') else '[=] plan')
    if keys:
        limit -= 1
        text = '  '.join(keys)
        buf.put(x, limit, text if display_width(text) <= w else keys[0], paint('key_text'))
    if foot and foot.get('map') and foot['mark'] and limit > top:
        limit -= 1
        buf.put(x, limit, foot['map'] + ' then W  places', paint('panel_label'))
    if limit <= top + 1:
        return
    mx, my = me['x'], me['y']
    targets = marks.mark_tiles(body)
    if targets and limit >= top + 2 and not job_line(body, layout):
        tx, ty = min(targets, key=lambda p: abs(p[0]-mx) + abs(p[1]-my))
        rule(buf, layout, paint, top, 'MARK')
        buf.put(x, top + 1, bearing(tx - mx, ty - my), paint('key_text', bold=True))
        top += 2
    if limit <= top + 1:
        return
    labelled = sorted(visible_labels(body),
                      key=lambda row: abs(row[0]-mx) + abs(row[1]-my))
    first = True
    for px, py, name in labelled:
        if max(abs(px-mx), abs(py-my)) <= 1:
            continue
        vector = bearing(px-mx, py-my)
        room = w - display_width(vector) - 1
        if room < display_width(name):
            continue
        if first:
            rule(buf, layout, paint, top, 'IN SIGHT')
            top += 1
            first = False
        buf.put(x, top, name, paint('panel_text'))
        buf.put(x + room + 1, top, vector, paint('panel_label'))
        top += 1
        if top >= limit:
            break
    glimpse(buf, body, layout, paint, top, limit)


def departures(buffer: CellBuffer, body: dict[str, Any], plan: Plan, paint: Paint) -> None:
    """Set each indicator into the centre of its own public gatehouse.

    The server supplies the passenger's actual board. A departure time
    grants no access to the face of a building outside this view.
    """
    services = {t['gatehouse']: t for t in body.get('timetable', ()) if t.get('gatehouse')}
    if not services or not body.get('street'):
        return
    vp = body['viewport']
    # The two rails on an apron and by the Plaza stairs are floor
    # paint in this caller's view. Neither can establish new ground.
    # No extra redraw clock. The passenger board already ticks.
    left, top, right, bottom = plan.bounds(vp)
    quiet = not tactical(body)
    chart = body.get('charted')
    occupied = marks.occupied(body) if quiet else set()
    for mark in (body.get('looks') or {}).get('marks', ()):
        if not quiet or not (gate := services.get(mark.get('lamps'))):
            continue
        x, y = mark['at']
        sy = plan.origin[1] + y - vp['y']
        if not top <= sy <= bottom:
            continue
        n = len(mark['text'])
        seconds = gate['seconds']
        closed = gate['held']
        live = 0 < seconds <= n and not closed
        charge = paint('word_open' if closed else mark['role'], 'ground_black', bold=True)
        extra = 0
        for i in range(n):
            sx = plan.origin[0] + (x + i - vp['x']) * plan.pitch
            if not left <= sx <= right:
                continue
            # Require visible, remembered or fully charted floor. The
            # sixteen-colour tier can thin distant dots to spaces.
            tx, ty = x + i - vp['x'], y - vp['y']
            if body['tiles'][ty][tx] == -1 and (not chart or chart[ty][tx] < 0):
                continue
            # Keep the bar at seven lamps for seven seconds even if
            # someone steps on it. Use spare positions on this same
            # strip. Never cover a person or light an undisclosed tile.
            if live and (x + i, y) in occupied:
                extra += 1
                continue
            if buffer.cells[sy][sx].glyph not in ('·', ' '):
                continue
            if closed and i % 2:
                buffer.put(sx, sy, '─', charge)
            elif live and i < seconds + extra:
                buffer.put(sx, sy, '▄', charge)
    for x, y, image in (body.get('looks') or {}).get('facades', ()):
        if image not in services or not (pic := paint.pictures.sources.get(image)):
            continue
        sx = plan.origin[0] + (x - vp['x']) * plan.pitch
        sx += (len(pic.rows[0]) * plan.pitch - 8) // 2
        sy = plan.origin[1] + y - vp['y'] + len(pic.rows) // 4
        if not (plan.area.x <= sx and sx + 8 <= plan.area.right and plan.area.y <= sy < plan.area.bottom):
            continue
        row = services[image]
        notice = 'HOLD' if row['held'] else str(row['seconds']) + 's'
        text = f" {row['gate']} {notice:>4} "
        if len(text) == 8 and text.isascii() and text.isprintable():
            buffer.put(sx, sy, text, paint('word_open' if row['held'] else 'log_place', 'ground_black'))


def sight(buffer: CellBuffer, body: dict[str, Any], plan: Plan, paint: Paint) -> None:
    """Frame the selected shape on the ground, including when a job mark
    is drawn over it. Only use unoccupied visible floor. No line through
    a wall, estimate of hit chance or movement on the caller's behalf.
    """
    target = body.get('target')
    if not target or not body.get('aim'):
        return
    actor = next((a for a in body['actors'] if a['id'] == target['id']), None)
    if not actor:
        return
    vp = body['viewport']
    ox, oy = plan.origin
    left, top, right, bottom = plan.bounds(vp)
    sx = ox + (actor['x'] - vp['x']) * plan.pitch
    sy = oy + actor['y'] - vp['y']
    if not (left <= sx <= right and top <= sy <= bottom):
        return
    taken = marks.occupied(body)
    taken.update(marks.mark_tiles(body))
    taken.update(tuple(p) for h in body.get('hazards', ()) for p in h.get('tiles', ()))
    ground = marks.ground_glyphs(body)
    style = paint('log_danger' if target.get('relation') == 'hostile' else 'key_text', bold=True)
    for dx, dy, point in [(-1, 0, '>'), (1, 0, '<'), (0, -1, 'v'), (0, 1, '^')]:
        x, y = actor['x']+dx, actor['y']+dy
        px, py = sx + dx * plan.pitch, sy + dy
        if plan.pitch == 2 and dx:
            # The right-hand tick is already on the spare half-cell.
            if dx == 1:
                continue
            px += 1
        if not (left <= px <= right and top <= py <= bottom) or (x, y) in taken:
            continue
        i = body['tiles'][y-vp['y']][x-vp['x']]
        if i >= 0 and buffer.cells[py][px].glyph in ground:
            tile = body['legend'][i]
            if tile.get('plain', tile['id'] == 'floor'):
                buffer.put(px, py, point, style)


def crossings(buffer: CellBuffer, body: dict[str, Any], plan: Plan, paint: Paint,
              occupied: set[tuple[int, int]], keep: set[tuple[int, int]],
              floor: set[int], ground: frozenset[str]) -> None:
    """Let a direction read whole beside the people standing on it."""
    if plan.pitch != 1 or not (places := for_frame(paint, body)) or not places.directions:
        return
    vp = body['viewport']
    left, top, right, bottom = plan.bounds(vp)
    ox, oy = plan.origin

    def free(sx: int, sy: int) -> bool:
        at = sx - ox + vp['x'], sy - oy + vp['y']
        if (sx, sy) in keep or at in occupied or not places.paving(at, floor):
            return False
        mark = places.marks.get(at)
        # A plain horizontal stripe can carry paint along it. A junction
        # or arrow keeps its own shape.
        glyph = buffer.cells[sy][sx].glyph
        return glyph == '─' if mark == ('─', 'paint') else mark is None and glyph in ground

    def margin(sx: int, sy: int) -> bool:
        if not left <= sx <= right:
            return True
        glyph = buffer.cells[sy][sx].glyph
        return not glyph.isalnum() and glyph not in '↑←→↓'

    def room(u: int, v: int, width: int) -> bool:
        return (top <= v <= bottom and left <= u and u+width-1 <= right
                and margin(u-1, v) and margin(u+width, v)
                and all(free(sx, v) for sx in range(u, u+width)))

    active = {places.directions[at] for actor in body['actors']
              if (at := (actor['x'], actor['y'])) in places.directions}
    for x, y, text in sorted(active):
        a, b = ox + x - vp['x'], oy + y - vp['y']
        width = len(text)
        if not (left <= a and a+width-1 <= right and top <= b <= bottom):
            continue
        # The source must have survived terrain, walls and the sight
        # edge. Never conjure a letter from a partially disclosed word.
        run = [(a+i, b) for i in range(width)]
        if (not places.terrain_buffer or any(
                (sx, sy) in keep or not places.paving((sx-a+x, y), floor)
                or places.terrain_buffer.cells[sy][sx].glyph not in
                ({' ', '·'} if ch == ' ' else {ch})
                for (sx, sy), ch in zip(run, text))):
            continue
        variants = [text]
        if text.startswith('← ') or text.endswith(' →'):
            # Close up the space at the arrow only as a last resort.
            variants.append(text.replace('← ', '←').replace(' →', '→'))
        nudges = (0,) if '↑' in text or '↓' in text else (0, -1, 1)
        dest = next(((a+dx, b+dy, word) for word in variants for dx in nudges for dy in (-1, 1)
                     if room(a+dx, b+dy, len(word))), None)
        if dest is None:
            continue
        u, v, word = dest
        for i, (sx, sy) in enumerate(run):
            at = x+i, y
            old = places.terrain_buffer.cells[sy][sx]
            if at not in occupied and buffer.cells[sy][sx] == old:
                buffer.put(sx, sy, *places.unlettered(paint, at))
        for i, ch in enumerate(word):
            old = places.terrain_buffer.cells[b][a+i]
            bg = buffer.cells[v][u+i].style.bg
            buffer.put(u+i, v, ch, replace(old.style, bg=bg))
        keep.update((sx, v) for sx in range(u-1, u+len(word)+1))


def labels(buffer: CellBuffer, body: dict[str, Any], plan: Plan, paint: Paint) -> None:
    """Label people and destinations beside them, on otherwise bare ground.

    A callout never moves another tile, cuts a name, crosses a wall, stands
    on a warning or replaces a rule shape. Free space decides which fit.
    """
    street = body.get('street')
    if not street or tactical(body):
        return
    vp = body['viewport']
    left, top, right, bottom = bounds = plan.bounds(vp)
    ox, oy = plan.origin
    step = plan.pitch
    occupied = marks.occupied(body)
    pins = marks.placements(marks.mark_tiles(body), vp, plan.origin, bounds, pitch=step)
    keep = {(sx, sy) for sx, sy, _ in pins}
    arrows = {(sx, sy) for sx, sy, direction in pins if direction}
    ground = marks.ground_glyphs(body)
    actors = {a['id']: a for a in body['actors']}
    floor = {i for i, t in enumerate(body['legend']) if t.get('plain', t['id'] == 'floor')}

    def free(sx: int, sy: int) -> bool:
        if (sx, sy) in keep or buffer.cells[sy][sx].glyph not in ground:
            return False
        x, y = (sx - ox) // step, sy - oy
        at = x + vp['x'], y + vp['y']
        return (at not in occupied and body['tiles'][y][x] in floor
                and not (step == 2 and (ox + x * 2, sy) in keep))

    crossings(buffer, body, plan, paint, occupied, keep, floor, ground)
    # Give the eye a wider mark to find than the single live @. Both
    # feet must be on bare visible ground, clear of text and objectives.
    me = next((a for a in actors.values() if a.get('role') == 'player_self'), None)
    if me:
        mx, my = me['x'], me['y']
        px, py = ox + (mx - vp['x']) * step, oy + my - vp['y']
        if (left < px < right and top <= py <= bottom and buffer.cells[py][px].glyph == '@'
                and free(px - 1, py) and (px, py) not in keep
                and (free(px + 1, py) if step == 1 else
                     free(px - 2, py) and buffer.cells[py][px + 1].glyph in ground)):
            ink = paint('key_text', bold=True)
            buffer.put(px - 1, py, '╘', ink)
            buffer.put(px + 1, py, '╛', ink)
        # A name next to @ can look like the caller's handle.
        occupied.update(((mx - 1, my), (mx + 1, my)))
    taken: set[tuple[int, int]] = set()
    budget = min(9, plan.area.height // 2 + 1)

    def label(x: int, y: int, name: str, role: str) -> None:
        if len(taken) >= budget or (x, y) in taken:
            return
        sx, sy = ox + (x - vp['x']) * step, oy + y - vp['y']
        if not (left <= sx <= right and top <= sy <= bottom):
            return
        width = display_width(name)
        if not 1 <= width <= 16:
            return
        # A mark may be on the speaker. Never label an edge arrow
        # as the person it covers.
        if (sx, sy) in arrows:
            return

        def write(start: int, text: str) -> None:
            buffer.put(start, sy, text, paint(role))
            n = display_width(text)
            keep.update((i, sy) for i in range(start-2, start+n+2))
            taken.add((x, y))

        for start in (sx + max(2, step), sx - width - 1):
            if (left <= start and start + width - 1 <= right
                    and all(free(i, sy) for i in range(start, start + width))):
                write(start, name)
                return
        if role == 'log_place':
            return
        # An indoor plan can have a generous margin. When a speaker
        # stands by a wall or a counter, print the name in the margin
        # beside them. No callout in the direction of a second person.
        row = sy - oy
        # The visible width can be smaller than the reported viewport.
        # Reserve seen and remembered cells and the public floor plan,
        # even where their drawn glyph happens to be blank.
        drawn = [i for grid in grids if row < len(grid)
                 for i, tile in enumerate(grid[row][:vp['w']]) if tile != -1]
        if not drawn:
            return
        for edge, sign in ((ox + max(drawn)*step, 1), (ox + min(drawn)*step, -1)):
            if abs(sx-edge) > 3*step:
                continue
            start = edge + step + 1 if sign == 1 else edge - width - 3
            if (plan.area.x <= start and start + width + 2 <= plan.area.right
                    and not any((i, sy) in keep or buffer.cells[sy][i].glyph != ' '
                                for i in range(start, start+width+2))
                    and not any(sy == py and 0 < sign*(px-sx) <= abs(edge-sx)
                                for px, py in people)):
                write(start, '─ ' + name if sign == 1 else name + ' ─')
                return

    grids = [body[k] for k in ('tiles', 'charted', 'remembered') if body.get(k)]
    people = {(ox + (a['x'] - vp['x']) * step, oy + a['y'] - vp['y'])
              for a in actors.values()}
    for other in body.get('nearby', ()):
        actor = actors.get(other['id'])
        if actor and actor.get('glyph_id') == 'actor-npc':
            label(actor['x'], actor['y'], clean_text(str(other.get('name', ''))),
                  'paper_light' if other.get('speech') else 'log_speaker')
    for x, y, text in visible_labels(body):
        label(x, y, clean_text(str(text)), 'log_place')


def footsteps(buf: CellBuffer, body: dict[str, Any], plan: Plan, paint: Paint) -> None:
    """Only over currently visible, unoccupied floor. Keep the signs legible."""
    if not body.get("walking") or tactical(body):
        return
    vp = body["viewport"]
    ox, oy = plan.origin
    left, top, right, bottom = plan.bounds(vp)
    occupied, ground = marks.occupied(body), marks.ground_glyphs(body)
    for x, y in body["walking"]["trail"]:
        dx, dy = x - vp["x"], y - vp["y"]
        sx, sy = ox + dx * plan.pitch, oy + dy
        if not (left <= sx <= right and top <= sy <= bottom):
            continue
        index = body["tiles"][dy][dx]
        if (index >= 0 and body["legend"][index].get("plain") and (x, y) not in occupied
                and buf.cells[sy][sx].glyph in ground):
            buf.put(sx, sy, "·", paint("key_text", bold=True))


def pendants(buf: CellBuffer, body: dict[str, Any], plan: Plan,
             art: tuple[CellBuffer, CellBuffer]) -> None:
    """Only in the space beyond the plan. A name or arrow cuts the wire."""
    area = plan.area
    ox, oy = plan.origin
    vp = body['viewport']
    # The walking plan can be narrower than the window the server
    # sends. Keep even a blank tile on the remembered side clear.
    left, right = area.right, area.x
    for field in ('tiles', 'charted', 'remembered'):
        for y, row in enumerate(body.get(field, ())):
            if not area.y <= oy + y < area.bottom:
                continue
            used = [i for i, t in enumerate(row[:vp['w']]) if t != -1]
            if used:
                left = min(left, ox + used[0] * plan.pitch)
                right = max(right, ox + (used[-1] + 1) * plan.pitch)
    if left >= right:
        return
    strip = art[0] if area.height >= 14 else art[1]
    height, width = strip.height - 1, strip.width // 2
    lead = (area.height - height) // 2
    for side, space in enumerate((left - area.x, area.right - right)):
        if space <= width:
            continue
        inset = min(2, (space - width) // 2)
        x = area.right - width - inset if side else area.x + inset
        for dy in range(lead + height):
            y = area.y + dy
            if all(c.glyph == ' ' for c in buf.cells[y][x:x+width]):
                buf.blit(strip, side * width, max(0, dy - lead), x, y, width, 1)
