"""A passenger window and a line indicator. No local travel clock."""

import re
from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.fit import wrap_text
from karst41.door.present.crowd import silhouette
from karst41.door.present.paint import Paint
from karst41.layout import Rect


def reading(body: dict[str, Any], width: int) -> str:
    """Keep the live departure or arrival with local page controls."""
    controls = 'PgUp/PgDn pages    Esc/B back    Ctrl-X leave'
    if stop := body.get('boarding'):
        controls = 'PgUp/PgDn  Esc/B back to queue  Ctrl-X leave'
        services = body.get('timetable')
        # The passenger's car is first, even through a signal hold.
        if services and services[0]['stop'] == stop:
            trip = services[0]
            marker = ' held ' if trip.get('held') else ' in '
            wait = marker + str(trip['seconds']) + 's'
        else:
            wait = ''
    elif ride := body.get('ride'):
        stop = ride['stop']
        wait = f" in {ride['seconds']}s"
    else:
        return controls
    room = width - display_width(wait + controls) - 3
    return truncate(str(stop), room) + wait + '   ' + controls


def passengers(buf: CellBuffer, area: Rect, people: list[dict[str, Any]], paint: Paint) -> None:
    """A name strip in the title row. Keep whole names and public Marks together."""
    title = 'IN THE CAR'
    used = len(title)
    parts = [(title, 'panel_label')]
    for index, person in enumerate(people):
        mark = bool(person.get('marked'))
        name = truncate(str(person['name']), 20) or '?'
        word = ('   ! ' if mark else '   ') + name
        remain = len(people) - index
        if used + display_width(word) + (10 if remain > 1 else 0) > area.width:
            more = f'   +{remain} more'
            parts.append((more, 'panel_label'))
            used += len(more)
            break
        parts.append((word, 'log_danger' if mark else 'log_speaker'))
        used += display_width(word)
    x = area.x + (area.width - used) // 2
    for label, colour in parts:
        buf.put(x, area.y - 1, label, paint(colour, bold=True))
        x += display_width(label)


def windows(buf: CellBuffer, paint: Paint, car: str, area: Rect, night: bool,
            shot: str, offset: int) -> None:
    """The city slides past the seats. '@' in the carriage is a clear pane.

    Each passing strip extends to the right of the carriage. Expose one
    piece at a time behind its fixed sash and straps. Both drawings use
    full cells in the apertures, so no resampling or per-pixel conversion.
    """
    rim = paint.pictures.sources.get(car)
    if not rim or not (view := paint.pictures.get(shot, area.height - 2, night)):
        return
    small = bool(rim.small) and area.height < len(rim.rows) // 2 - 2
    rows = rim.small if small else rim.rows
    width, height = len(rows[0]), len(rows) // 2
    left, top = (width - area.width) // 2, (height - area.height) // 2
    shift = max(0, view.width - width) * offset // 100
    sy = 0
    for y in range(height):
        upper = rows[y * 2]
        if '@' not in upper:
            continue
        if top <= y < top + area.height:
            for pane in re.finditer('@+', upper):
                start, end = max(pane.start(), left), min(pane.end(), left + area.width)
                if start < end:
                    buf.blit(view, start + shift, sy, area.x + start - left, area.y + y - top, end - start, 1)
        sy += 1


def ride(buf: CellBuffer, area: Rect, body: dict[str, Any], paint: Paint) -> None:
    data = body['ride']
    stop, start = (truncate(str(data[k]), 21) for k in ('stop', 'start'))
    left, duration = max(0, data['seconds']), max(1, data['duration'])
    title = str(body['title'])
    night = data.get('night', False)
    name = 'tram-car' if 'tram-car' in paint.pictures.sources else 'tram-' + str(data['window'])
    budget = min(area.height - 7, 12) if area.width >= 90 else 6
    frame = paint.pictures.get(name, budget, night)
    h = min(frame.height - 1, budget) if frame else 0
    width = min(area.width, frame.width if frame else 72)
    x = area.x + (area.width - width) // 2

    def center(y: int, text: str, role: str, *, bold: bool = False) -> None:
        text = truncate(text, area.width)
        buf.put(area.x + (area.width - display_width(text)) // 2, y, text, paint(role, bold=bold))

    people = data.get('companions', ())
    if people:
        passengers(buf, area, people, paint)
    else:
        center(area.y - 1, title, 'panel_label')
    y = area.y + max(0, (area.height - h - 7) // 2)
    if h:
        glass = Rect(x, y, width, h)
        paint.pictures.draw(buf, name, glass, night)
        if data.get('scenery'):
            windows(buf, paint, name, glass, night, data['scenery'], data['pan'])
        # Keep the middle window clear and leave the names above the car.
        for place, _person in zip((22, 78, 38, 62), people):
            silhouette(buf, paint.pictures, glass, 'figure-caller', x + place * width // 100,
                       place > 50, night)
        y += h + 1
    center(y, str(data.get('line', '')), 'panel_strong')
    y += 2
    buf.put(x, y, start, paint('panel_label'))
    buf.put(x + width - display_width(stop), y, stop, paint('log_place', bold=True))
    center(y, f'{left} s' if left else 'Platform', 'key_text')
    steps = width - 3
    passed = max(0, steps * (duration - left) // duration)
    buf.put(x, y + 1, '╞' + '═' * passed + '■', paint('log_place'))
    buf.put(x + 2 + passed, y + 1, '─' * (steps - passed) + '┤', paint('panel_label'))
    if left and (address := data.get('address')):
        center(y + 3, 'The Dispatcher   ' + address, 'log_place')
    else:
        center(y + 3, 'Next stop   ' + stop if left else 'At ' + stop, 'panel_text')


def office(buf: CellBuffer, area: Rect, body: dict[str, Any], paint: Paint) -> bool:
    """The live public board is a walk menu. It never boards a tram."""
    tickets, rows = body['tickets'], body['rows']
    image, night = tickets['image'], tickets['night']
    width = min(area.width, 72)
    x = area.x + (area.width - width) // 2
    detail = wrap_text(body['detail'], width - 4)
    room = area.height - len(detail) - len(rows) - 5
    sign = paint.pictures.get(image, room, night)
    if not sign or room < 6 or not rows:
        return False
    height = min(room, sign.height-1)
    gap = 2 if room >= height+2 else 1
    y = area.y + max(0, room - height - 2*gap) // 2
    paint.pictures.draw(buf, image, Rect(area.x, y, area.width, height), night)
    y += height + gap
    time = f"RIDE   {tickets['seconds']} s"
    buf.put(x, y, 'KESTREL     PUBLIC TRAMS', paint('panel_label'))
    note = next((a['label'] for a in body['actions'] if a['key'] == 'l'), '')
    if note and display_width(note) + len(time) + 35 <= width:
        buf.put(x+28, y, '[L] ' + note, paint('log_place', bold=True))
    buf.put(x+width-len(time), y, time, paint('panel_label'))
    y += 1
    for i, row in enumerate(rows):
        label, clock = row['cells']
        active = i == body['cursor']
        ink = paint('log_place' if active else 'panel_text', bold=active, reverse=active)
        reserve = width - 6 - display_width(clock)
        line = truncate(label, reserve)
        spaces = max(0, reserve - display_width(line))
        buf.put(x, y, (' »  ' if active else '    ') + line + ' '*spaces + clock + '  ', ink)
        y += 1
    y += gap
    for line in detail:
        buf.put(x+2, y, line, paint('panel_strong'))
        y += 1
    return True


def notice(buf: CellBuffer, area: Rect, body: dict[str, Any], paint: Paint) -> str:
    """Read on the platform. Keep the floor, boarding clock and exit hints."""
    pages = body.get('notices', ())
    page = body.get('_notice', 0)
    if not 1 <= page <= len(pages):
        return ''
    title, text = pages[page-1]
    width = min(area.width - 4, 63)
    lines = wrap_text(text, width - 2)
    if len(lines) + 2 > area.height:
        return ''
    x = area.x + (area.width - width) // 2
    y = area.y + (area.height - len(lines) - 2) // 2
    for side in (x-1, x+width):
        for row in range(y, y + len(lines) + 2):
            buf.put(side, row, '░', paint('log_place'))
    paper = paint('paper_light', 'ground_black', reverse=True)
    tag = f" {page} / {len(pages)}  "
    buf.put(x, y, ' ' + title + ' '*(width-1-display_width(title)-len(tag)) + tag, paper)
    for row, line in enumerate(lines, start=y+2):
        buf.put(x+1, row, line, paint('panel_text'))
    return '[,] next notice' if page < len(pages) else '[,] back to the platform'
