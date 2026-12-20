"""A passenger window and a line indicator. No local travel clock."""

from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.present.paint import Paint
from karst41.layout import Rect


def ride(buf: CellBuffer, area: Rect, body: dict[str, Any], paint: Paint) -> None:
    data = body['ride']
    stop, start = (truncate(str(data[k]), 21) for k in ('stop', 'start'))
    left, duration = max(0, data['seconds']), max(1, data['duration'])
    title = str(body['title'])
    night = data.get('night', False)
    name = 'tram-' + str(data['window'])
    budget = min(area.height - 7, 12) if area.width >= 90 else 6
    frame = paint.pictures.get(name, budget, night)
    h = min(frame.height - 1, budget) if frame else 0
    width = min(area.width, frame.width if frame else 72)
    x = area.x + (area.width - width) // 2

    def center(y: int, text: str, role: str, *, bold: bool = False) -> None:
        text = truncate(text, area.width)
        buf.put(area.x + (area.width - display_width(text)) // 2, y, text, paint(role, bold=bold))

    center(area.y - 1, title, 'panel_label')
    y = area.y + max(0, (area.height - h - 7) // 2)
    if h:
        paint.pictures.draw(buf, name, Rect(x, y, width, h), night)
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
    center(y + 3, 'Next stop   ' + stop if left else 'At ' + stop, 'panel_text')
