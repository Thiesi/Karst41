"""Read the last exchange first. A local page holds still while the street moves."""

from dataclasses import dataclass
from typing import Any, Iterator

from karst41.door.cells import CellBuffer, clean_text, display_width
from karst41.door.log import PREFIXES, wrap
from karst41.door.present.chrome import GUTTERS, attribution
from karst41.door.present.paint import Paint
from karst41.layout import Layout


def _width(layout: Layout) -> int:
    return min(layout.full_text_area.width, 106)


def _entry(line: dict[str, Any], index: int, width: int) -> list[dict[str, str]]:
    channel = line.get('channel', 'system')
    prefix = '[' + clean_text(PREFIXES.get(channel, channel)) + '] '
    kind = line.get('kind')
    if kind not in GUTTERS:
        kind = 'system'
    text = clean_text(str(line.get('text', '')))
    name = clean_text(str(line.get('speaker', ''))) if kind == 'speech' else ''
    # Whispers and emotes already carry their own address or wording.
    # Ink only the speaker supplied with this entry. Never rewrite a line.
    parts = wrap(prefix + text, width - 2, continuation=min(10, display_width(prefix)))
    rows = [{'text': part, 'kind': kind, 'entry': str(index)} for part in parts]
    label = line.get('role') if channel in ('crew', 'whisper', 'faction', 'lat') else ''
    rows[0].update(prefix=prefix, name=name, role=line.get('speaker_role', ''), label=label or '')
    return rows


@dataclass(frozen=True)
class Scrollback:
    """References to already delivered entries. No extra history request."""

    entries: tuple[dict[str, Any], ...]
    voices: bool = False

    def _turns(self, width: int, height: int) -> Iterator[list[dict[str, str]]]:
        # Work from the newest end. If a caller spoke just before a
        # reply, make room for the pair without inferring who said what.
        i = len(self.entries) - 1
        while i >= 0:
            line = self.entries[i]
            i -= 1
            if self.voices and line.get('kind') != 'speech':
                continue
            rows = _entry(line, i + 1, width)
            if (i >= 0 and line.get('kind') == 'speech' and line.get('speaker_role') != 'caller'
                    and self.entries[i].get('kind') == 'speech'
                    and self.entries[i].get('speaker_role') == 'caller'):
                earlier = _entry(self.entries[i], i, width)
                if len(earlier) + len(rows) <= height:
                    rows = earlier + rows
                    i -= 1
            yield rows

    def rows(self, layout: Layout) -> list[str | dict[str, str]]:
        """Fill the newest page first. Split only a turn taller than a page."""
        height = layout.full_text_area.height
        pages: list[list[dict[str, str]]] = [[]]
        for turn in self._turns(_width(layout), height):
            if len(turn) <= height and len(pages[-1]) + len(turn) > height:
                pages.append([])
            for row in reversed(turn):
                if len(pages[-1]) == height:
                    pages.append([])
                pages[-1].append(row)
        result: list[str | dict[str, str]] = []
        for page in reversed(pages):
            result.extend(reversed(page))
            if page is not pages[0]:
                result.extend([''] * (height - len(page)))
        return result


def draw(buf: CellBuffer, layout: Layout, paint: Paint, body: dict[str, Any]) -> None:
    area, width = layout.full_text_area, _width(layout)
    x = area.x + (area.width - width) // 2
    voices = body['_history'].voices
    title = 'SCROLLBACK' + ('  /  VOICES' if voices else '')
    page = f" Page {body['page']}/{body['pages']}"
    buf.put(x, area.y - 1, '─' * width, paint('panel_rule'))
    buf.put(x, area.y - 1, title + ' ', paint('paper_light', bold=True))
    buf.put(x + width - len(page), area.y - 1, page, paint('panel_label'))
    if body.get('_new'):
        buf.put(x + width - len(page) - 21, area.y - 1, ' New entries   End ', paint('key_text', bold=True))
    if not body['lines']:
        message = 'No voices yet. Press V for all entries.' if voices else 'No entries yet.'
        buf.put(x, area.y + 1, message, paint('panel_text'))
    for i, row in enumerate(body['lines']):
        if not row:
            continue
        y, kind = area.y + i, row['kind']
        ink = paint('log_' + kind, bold=kind == 'danger')
        buf.put(x + 2, y, row['text'], ink)
        if prefix := row.get('prefix'):
            caller = kind == 'speech' and row['role'] == 'caller'
            buf.put(x, y, '>' if caller else GUTTERS[kind], paint('paper_light') if caller else ink)
            attribution(buf, paint, x + 2, y, row['text'], prefix, row['label'], row['name'], row['role'])
    for key, label in [('Home', 'oldest'), ('End', 'latest'), ('V', 'all entries' if voices else 'voices only')]:
        buf.put(x, area.bottom, key, paint('key_text', bold=True))
        buf.put(x + len(key) + 1, area.bottom, label, paint('panel_text'))
        x += len(key) + len(label) + 6
