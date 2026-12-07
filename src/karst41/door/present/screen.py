"""P5 screen composition from V1 1060c9d, using P2's shared rectangles.

Zone rule drawing is new; Lattice drawing remains its existing renderer
until P7. Every kind shares this frame/header/log/hint. No place card,
scene, street, trial key, threat inference or Toast.full is imported.
"""

import textwrap
from dataclasses import replace
from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.fit import fit_text, key_row, talk_rows, wrap_text
from karst41.layout import Layout, Rect
from karst41.door.present import chrome, zone
from karst41.door.present.paint import Paint
from karst41.door.views import render_text
from karst41.door.views.lattice import render_lattice


def flow(lines: list[object], width: int) -> list[str]:
    """Re-wrap server-wrapped prose to `width`; a blank line keeps a paragraph break."""
    out: list[str] = []
    paragraph: list[str] = []
    for line in [*lines, '']:
        text = str(line.get('text', '')) if isinstance(line, dict) else str(line)
        if text.strip():
            paragraph.append(text.strip())
            continue
        if paragraph:
            out.extend(textwrap.wrap(' '.join(paragraph), max(12, width)))
            paragraph = []
        if out and out[-1] != '':
            out.append('')
    while out and out[-1] == '':
        out.pop()
    return out


FACTS = ('truce', 'heat_until', 'marked_until', 'hunted')
"""The zone view's threat facts a page header repeats (UI 2, #316 batch 2b)."""


def safety(body: dict[str, Any], last_body: str | None = None) -> str:
    value = body.get('body_safety', body.get('me', {}).get('safety', last_body or 'safe'))
    return value if value in ('safe', 'pocket', 'contested', 'open') else 'contested'


def menu(buffer: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint) -> None:
    """Trial menu colours, with the existing shared P2 menu geometry."""
    shape = layout.menu_for(body.get('kind') == 'contracts')
    if body.get('kind') == 'talker':
        talker(buffer, body, shape.talk, paint)
        return
    if body.get('kind') != 'contracts':  # The contract card keeps its own shape.
        shape = shape.for_detail(len(wrap_text(str(body.get('detail', '')), shape.detail.width)))
    rows, cursor = body.get('rows', []), body.get('cursor', 0)
    header, listing = shape.listing_for(len(rows))
    if header:
        label = '  '.join(str(c.get('label', c)) if isinstance(c, dict) else str(c) for c in body.get('columns', []))
        buffer.put(shape.columns.x, shape.columns.y, truncate(label, shape.columns.width), paint('panel_label'))
    selected = cursor if type(cursor) is int else next((i for i, row in enumerate(rows) if row.get('id') == cursor), 0)
    available = listing.height
    first = max(0, min(len(rows) - max(1, available), selected - max(1, available) + 1))
    for index, row in enumerate(rows[first:first + available], first):
        text = truncate('  '.join(str(cell) for cell in row.get('cells', [])), listing.width)
        text += ' ' * (listing.width - display_width(text))
        buffer.put(listing.x, listing.y + index - first, text,
                   paint('panel_text', reverse=cursor == index or cursor == row.get('id')))
    for index, line in enumerate(fit_text(str(body.get('detail', '')), shape.detail.width, shape.detail.height)):
        buffer.put(shape.detail.x, shape.detail.y + index, line, paint('panel_text'))
    buffer.put(shape.actions.x, shape.actions.y,
               key_row(body.get('actions', []), str(body.get('back') or 'back'), shape.actions.width), paint('key_text'))


def talker(buffer: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> None:
    """P12: the line across the whole page, then one action per row."""
    for index, row in enumerate(talk_rows(str(body.get('detail', '')), body.get('actions', []), area.width, area.height)):
        if row.key:
            buffer.put(area.x, area.y + index, row.key, paint('key_text'))
            buffer.put(area.x + display_width(row.key), area.y + index, row.label, paint('panel_text'))
        else:
            buffer.put(area.x, area.y + index, row.text, paint('panel_text'))


def render(buffer: CellBuffer, layout: Layout, paint: Paint, kind: str, body: dict[str, Any],
           logs: list[dict[str, Any]], hint: str, now: float, *, flash: bool = False,
           toast: tuple[str, str, float] | None = None, handle: str = '',
           body_safety: str | None = None, notice_in_header: bool = False,
           danger_release: float | None = None, facts: dict[str, Any] | None = None) -> None:
    """Compose all kinds, including nested Wake and talker menus.

    `facts` are the threat facts of the body's last zone view (`truce`,
    `heat_until`, `marked_until`, `hunted`): a page header shows them as
    the zone header does (#316 batch 2b)."""
    word = safety(body, body_safety)
    chrome.frame(buffer, layout, paint, word, side=kind in ('zone', 'lattice'), flash=flash)
    header_notice = toast if notice_in_header else None
    if kind == 'zone':
        zone.render(buffer, body, layout, paint, notice=header_notice)
    elif kind == 'lattice':
        # P7 replaces sector/room drawing; P5 supplies only the common chrome.
        render_lattice(buffer, body, layout, paint.palette)
    elif kind == 'menu':
        area = layout.overlay
        buffer.fill(area.x, area.y, area.width, area.height, paint('panel_text'))
        style = paint('panel_rule')
        buffer.put(area.x, area.y, '┌' + '─' * (area.width - 2) + '┐', style)
        buffer.put(area.x, area.bottom - 1, '└' + '─' * (area.width - 2) + '┘', style)
        for y in range(area.y + 1, area.bottom - 1):
            buffer.put(area.x, y, '│', style)
            buffer.put(area.right - 1, y, '│', style)
        buffer.put(area.x + 2, area.y, truncate(' ' + str(body.get('title', '')) + ' ', area.width - 4), paint('head_zone', bold=True))
        menu(buffer, body, layout, paint)
    else:
        area = layout.full_text_area
        if body.get('flow'):  # Prose (the Wake briefing): paragraphs use the frame's width.
            body = {**body, 'lines': flow(body.get('lines', []), area.width)}
        render_text(buffer, body, replace(layout, text_area=area), paint.palette)
    if kind != 'zone':
        me = body.get('me', {})
        known = {**(facts or {}), **{key: me[key] for key in FACTS if key in me}}
        chrome.header(buffer, layout, paint,
                      [(str(body.get('title', 'Karst')), 'head_zone'), *zone.header_words({**known, 'safety': word})],
                      [(truncate(handle, layout.header_slots.handle_width), 'panel_label'),
                       (str(me.get('clock', '')), 'head_info')], notice=header_notice)
    chrome.log(buffer, layout, paint, logs, now, danger_release)
    chrome.hints(buffer, layout, paint, hint, toast[1] if toast and not notice_in_header else 'key_text')
