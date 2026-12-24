"""Door composition. Keep the safety words, log and controls in every view."""

import textwrap
from dataclasses import replace
from typing import Any

from karst41.door.cells import CellBuffer, clean_text, display_width, truncate
from karst41.door.fit import fit_text, key_row, talk_rows, wrap_text
from karst41.layout import Layout, Rect
from karst41.door.present import atlas, chrome, crew, exchange, handbook, journal, kit, papers, records, slips, tram, zone
from karst41.door.present.paint import Paint
from karst41.door.views import render_text
from karst41.door.views.lattice import render_lattice
from karst41.door.present import hymnal, in_hand, network, switchboard, transcript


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


FACTS = ('truce', 'heat_until', 'marked_until', 'hunted', 'name')
"""The zone view's threat facts and wristband for page headers (UI 2)."""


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
    contracts = body.get('kind') == 'contracts'
    if header:
        label = '  '.join(str(c.get('label', c)) if isinstance(c, dict) else str(c) for c in body.get('columns', []))
        buffer.put(shape.columns.x, shape.columns.y, truncate(label, shape.columns.width), paint('panel_label'))
    elif contracts:
        page = f"{body.get('page', 1)}/{body.get('pages', 1)}"
        counter = f" {cursor + 1}/{len(rows)}   page {page} " if type(cursor) is int else ' '+page+' '
        buffer.put(listing.right - len(counter), layout.overlay.y, counter, paint('panel_label'))
    selected = cursor if type(cursor) is int else next((i for i, row in enumerate(rows) if row.get('id') == cursor), 0)
    listing = records.issuer(buffer, body, listing, paint)
    available = listing.height
    first = max(0, min(len(rows) - max(1, available), selected - max(1, available) + 1))
    for index, row in enumerate(rows[first:first + available], first):
        text = truncate('  '.join(str(cell) for cell in row.get('cells', [])), listing.width)
        text += ' ' * (listing.width - display_width(text))
        chosen = cursor == index or cursor == row.get('id')
        buffer.put(listing.x, listing.y + index - first, text,
                   paint('paper_light' if chosen else 'panel_text', reverse=chosen))
    if layout.wide:
        for y in range(shape.detail.y, shape.detail.bottom):
            buffer.put(shape.detail.x - 1, y, '│', paint('panel_rule'))
        if contracts:
            slips.illustration(buffer, body, listing, len(rows), paint)
    paragraph = 'panel_text'
    stub = contracts and slips.counterfoil(buffer, body, shape.detail, paint, layout.wide)
    lines = [] if stub else fit_text(str(body.get('detail', '')), shape.detail.width, shape.detail.height)
    first_line = shape.detail.y
    if layout.wide and body.get('recruiter'):
        first_line += max(0, (shape.detail.height - max(13, len(lines))) // 2)
    for index, line in enumerate(lines):
        if contracts:
            if line.startswith('"'):
                paragraph = 'log_speech'
            if not line:
                paragraph = 'panel_text'
        role = paragraph
        if line.startswith(('Your solo reward:', 'Your reward:', 'Paid:', 'Your rate:', 'Your work is')):
            role = 'log_reward'
        elif line.startswith(('Commit ', 'Waiting for', 'No step', 'Helper.', 'Nothing on', 'Next:', 'Requires:', 'Action:', 'Cost:', 'Route:', 'Deadline:',
                              '1 solo   3 crew', '2 solo   4 crew')):
            role = 'paper_light'
        buffer.put(shape.detail.x, first_line + index, line, paint(role))
    renderer = slips.keys if contracts else key_row
    buffer.put(shape.actions.x, shape.actions.y,
               renderer(body.get('actions', []), str(body.get('back') or 'back'), shape.actions.width), paint('key_text'))


def close_up(buffer: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint, *,
             question: dict[str, Any] | None = None, quoted: set[int] | None = None) -> bool:
    """A receiver, or a print whose back can be read in the private journal."""
    area = layout.full_text_area
    item = body.get('keepsake') or body['still']
    offered = body.get('kind') == 'talker'
    if not offered and (not body.get('rows') or body.get('pages') != 1):
        return False
    width = min(area.width - 4, 76)
    x = area.x + (area.width - width) // 2
    actions = body.get('actions', ())
    if offered:
        title = item['title']
        if body.get('keepsake'):
            title += '   /   Kept in your journal   Q then J'
        need = len(wrap_text(body['detail'], width)) + len(actions) + 2
        if any(display_width(a['label']) + 7 > width for a in actions):
            return False
    else:
        n, count = body['cursor'] + 1, len(body['rows'])
        title = f"{item['title']}   /   {n} of {count}"
        note = wrap_text(item['caption'], width)
        keys = ('↑↓ pages   ' if count > 1 else '') + key_row(actions, 'leave', 1000)
        if display_width(keys) > width:
            return False
        need = len(note) + 2
    if display_width(title) > width:
        return False
    room = area.height - need - 1
    image = paint.pictures.get(item['picture'], min(12, room))
    if image and image.height - 1 > room:
        # A street view may crop one row of sky. The print needs the
        # whole frame, including the owner's name on the lower margin.
        image = paint.pictures.get(item['picture'], 6)
    if image and image.height - 1 > room:
        # Keep every question and the leave row with the signed paper.
        # The top and bottom padding are still inside the world viewport.
        area = Rect(area.x, layout.viewport.y, area.width, layout.viewport.height)
        room = area.height - need - 1
    # On a short terminal save the signed picture by setting the questions
    # in pairs. Count the leave key separately on its own final row.
    split = 0
    if image and image.height - 1 > room and offered and len(actions) >= 2:
        labels = [display_width(a['label']) + 7 for a in actions]
        left, right = max(labels[::2]), max(labels[1::2])
        if left + 2 + right <= width:
            split = min(max(width // 2, left + 2), width - right)
            need -= len(actions) // 2
            room += len(actions) // 2
    if not image or image.height - 1 > room:
        return False
    h = image.height - 1
    spare = room - h
    lead = wrap_text(clean_text(question['text']), width) if offered and question else []
    if question and quoted is not None and lead and len(lead)+2 <= spare:
        spare -= len(lead)+1
        quoted.add(question['_seq'])
    else:
        lead = []
    y = area.y + spare // 3
    paint.pictures.draw(buffer, item['picture'], Rect(area.x, y, area.width, h),
                        fields={'{name}': item['reader']})
    y += h + int(spare >= 2)
    buffer.put(x, y, title, paint('paper_light', bold=True))
    y += 1 + int(spare >= 3)
    if offered:
        for i, line in enumerate(lead):
            buffer.put(x, y+i, line, paint('wire_pearl'))
        y += len(lead) + int(bool(lead))
        talker(buffer, body, Rect(x, y, width, need), paint, split=split)
    else:
        for i, line in enumerate(note, y):
            buffer.put(x, i, line, paint('panel_text'))
        buffer.put(x, y+need-1, keys, paint('key_text'))
    return True


def spoken(lines: list[dict[str, Any]], token: str, *, caller: bool,
           observation: str = '') -> dict[str, Any] | None:
    """Only this delivery. A gesture or fixture can use the system channel."""
    if not token:
        return None
    return next((line for line in reversed(lines)
                 if line.get('id') == token
                 and ((line.get('kind') == 'speech' and (line.get('speaker_role') == 'caller') == caller)
                      or (not caller and observation and line.get('kind') == 'system'
                          and line.get('channel') == 'zone' and line.get('text') == observation))
                 and not line.get('script') and type(line.get('_seq')) is int), None)


def last_sentence(detail: str, width: int) -> str:
    """Give the speaker's last thought its own line at no cost in rows."""
    stop = max(detail.rfind(mark) for mark in ('. ', '? ', '! '))
    if stop < 0 or '\n' in detail[stop:] or detail[:stop+1].endswith(('Mrs.', 'Mr.', 'Dr.', 'Ms.')):
        return detail
    end = detail[stop+2:]
    if not end.strip() or display_width(end) > width:
        return detail
    lines = wrap_text(detail, width)
    if len(lines) < 2 or lines[-1].endswith(end):
        return detail
    apart = detail[:stop+1] + '\n' + end
    return apart if len(wrap_text(apart, width)) == len(lines) else detail


def conversation(buffer: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint,
                 question: dict[str, Any] | None = None, quoted: set[int] | None = None) -> bool:
    """Bring a speaker close, with every word, choice and exit intact.

    Use the whole page if necessary. No truncation to buy space for a face.
    The image is selected by the server, never guessed from a handle.
    """
    name = body.get('portrait')
    if not isinstance(name, str) or not name.startswith('face-'):
        return False
    face = paint.pictures.get(name, area.height)
    if not face:
        return False
    detail, actions = str(body.get('detail', '')), body.get('actions', [])
    speaker, _, trade = str(body.get('title', '')).partition(' - ')
    column = max([5, *(display_width(str(a.get('key', ''))) for a in actions)]) + 2
    title = max(display_width(speaker), display_width(trade))
    words = max([title, *(column + display_width(str(a.get('label', ''))) for a in actions)])
    gap = 4 if area.width >= 90 else 2
    # Keep both edges of a profile even at 80 columns. If that would
    # squeeze the caller's line out, tighten the shot before losing it.
    choice = None
    for measure in (42, 48):
        art = min(face.width, area.width - gap - max(measure, words))
        if art < 23 or area.height < 12:
            break
        width = min(max(words, 56), area.width - gap - art)
        need = len(wrap_text(detail, width)) + len(actions) + 2
        caption = area.height >= 15 and title <= art
        head = 0 if caption else 3
        if need + head <= area.height:
            lead = wrap_text(clean_text(question['text']), width) if question else []
            include = bool(lead and quoted is not None and need + head + len(lead) + 1 <= area.height)
            if choice is None or include:
                choice = art, width, need, head, lead if include else []
            if include or not lead:
                break
    if not choice:
        return False
    art, width, need, head, lead = choice
    left = area.x + (area.width - width - gap - art) // 2
    x = left + art + gap
    spare = area.height - need - head
    if lead and question and quoted is not None:
        spare -= len(lead) + 1
        quoted.add(question['_seq'])
    top = area.y + spare // 2
    if head:
        pic = Rect(left, area.y, art, area.height)
        buffer.put(x, top, speaker, paint('paper_light', bold=True))
        buffer.put(x, top + 1, trade, paint('panel_label'))
    else:
        lines = 1 + bool(trade)
        h = min(face.height - 1, area.height - lines)
        y = area.y + (area.height - lines - h) // 2
        pic = Rect(left, y, art, h)
        buffer.put(left + (art - display_width(speaker)) // 2, pic.bottom, speaker, paint('paper_light', bold=True))
        if trade:
            buffer.put(left + (art - display_width(trade)) // 2, pic.bottom + 1, trade, paint('panel_label'))
    paint.pictures.draw(buffer, name, pic)
    for i, line in enumerate(lead):
        buffer.put(x, top + head + i, line, paint('log_speaker'))
    answer = top + head + len(lead) + int(bool(lead))
    talker(buffer, {**body, 'detail': last_sentence(detail, width)}, Rect(x, answer, width, need), paint)
    return True


def talker(buffer: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint, *, split: int = 0) -> None:
    """P12. A line across the whole page. Only a tight close-up pairs the keys."""
    actions = body.get('actions', [])
    extra = len(actions) // 2 if split else 0
    rows = talk_rows(str(body.get('detail', '')), actions, area.width, area.height + extra)
    first = len(rows) - len(actions) - 1
    for index, row in enumerate(rows):
        if row.key:
            x, y = area.x, area.y + index
            if split:
                if index == len(rows) - 1:
                    y -= extra
                else:
                    line, column = divmod(index - first, 2)
                    x += column * split
                    y = area.y + first + line
            key = row.key
            if ((body.get('portrait') or body.get('still') or body.get('keepsake'))
                    and len(key.strip()) == 1 and key.isascii()):
                key = f'[{key.strip().upper()}]'.ljust(len(key))
            buffer.put(x, y, key, paint('key_text', bold=True))
            buffer.put(x + display_width(row.key), y, row.label, paint('panel_text'))
        else:
            buffer.put(area.x, area.y + index, row.text, paint('log_speech'))


def render(buffer: CellBuffer, layout: Layout, paint: Paint, kind: str, body: dict[str, Any],
           logs: list[dict[str, Any]], hint: str, now: float, *, flash: bool = False,
           toast: tuple[str, str, float] | None = None, handle: str = '',
           body_safety: str | None = None, notice_in_header: bool = False,
           danger_release: float | None = None, facts: dict[str, Any] | None = None,
           whole: set[int] | None = None) -> None:
    """Compose all kinds, including nested Wake and talker menus.

    Keep the body's threat facts from the last zone (#316 batch 2b).
    Use the same name or gurney number here and in the street. Only a
    delivered view can replace it, never a draft on the naming page."""
    word = safety(body, body_safety)
    chrome.frame(buffer, layout, paint, word, side=kind in ('zone', 'lattice'), flash=flash)
    header_notice = toast if notice_in_header else None
    quoted: set[int] = set()
    speaker = kind == 'menu' and body.get('kind') == 'talker'
    observation = body.get('detail', '') if speaker else ''
    answer = spoken(logs, body.get('said', ''), caller=False, observation=observation) if speaker else None
    question = spoken(logs, body.get('asked', ''), caller=True) if answer else None
    if kind == 'zone':
        zone.render(buffer, body, layout, paint, notice=header_notice)
    elif kind == 'text' and isinstance(body.get('_history'), transcript.Scrollback):
        transcript.draw(buffer, layout, paint, body)
    elif kind == 'text' and isinstance(body.get('_switchboard'), switchboard.Guide) and body['page'] == 1:
        switchboard.draw(buffer, layout, paint, body['_switchboard'], body['pages'])
    elif kind == 'text' and isinstance(body.get('_guide'), handbook.Guide) and body['page'] == 1:
        handbook.draw(buffer, layout, paint, body['_guide'], body['pages'])
    elif kind == 'text' and isinstance(body.get('_guide'), handbook.Guide) and body['page'] == 2:
        handbook.directions(buffer, layout, paint, body['_guide'], body['pages'])
    elif kind == 'dead' and records.reprint(buffer, body, layout.full_text_area, paint):
        pass
    elif kind == 'menu' and body.get('wrist') and records.unmarked(buffer, body, layout.full_text_area, paint):
        pass
    elif (kind == 'text' and body.get('band')
          and records.wrist(buffer, body, layout.full_text_area, paint)):
        pass
    elif (kind == 'menu' and body.get('record')
          and records.record(buffer, body, layout.full_text_area, paint)):
        pass
    elif kind == 'menu' and body.get('directory') and body.get('plan') and atlas.local(
            buffer, layout.full_text_area, body, paint):
        pass
    elif kind == 'menu' and body.get('chart') and atlas.diagram(buffer, layout.full_text_area, body, paint):
        pass
    elif kind == 'menu' and body.get('tickets') and tram.office(buffer, layout.full_text_area, body, paint):
        pass
    elif kind == 'text' and 'ride' in body:
        tram.ride(buffer, layout.full_text_area, body, paint)
    elif kind == 'lattice':
        render_lattice(buffer, body, layout, paint.palette, field=network.Field(paint))
    elif kind == 'menu' and '_turn' in body and body.get('study'):
        in_hand.draw(buffer, layout.full_text_area, body, paint)
    elif kind == 'menu' and body.get('journal') and journal.render(buffer, body, layout, paint):
        pass
    elif (kind == 'menu' and (body.get('keepsake') or body.get('still'))
          and close_up(buffer, body, layout, paint, question=question, quoted=quoted)):
        if answer:
            quoted.add(answer['_seq'])
    elif speaker and conversation(
        buffer, body, replace(layout.full_text_area, y=layout.viewport.y, height=layout.viewport.height),
        paint, question, quoted,
    ):
        if answer:
            quoted.add(answer['_seq'])
    elif (kind == 'menu' and body.get('kind') == 'contracts'
          and (slips.handwriting(buffer, body, layout.full_text_area, paint)
               or slips.receipt(buffer, body, layout.full_text_area, paint)
               or slips.sheet(buffer, body,
                              replace(layout.full_text_area, y=layout.viewport.y, height=layout.viewport.height),
                              paint))):
        pass
    elif kind == 'menu' and body.get('reading') and network.reading(buffer, body, layout.full_text_area, paint):
        pass
    elif kind == 'menu' and body.get('circuit') and network.console(buffer, body, layout.full_text_area, paint):
        pass
    elif kind == 'menu' and body.get('kind') == 'controls' and papers.controls(buffer, body, layout.full_text_area, paint):
        pass
    elif kind == 'menu' and body.get('papers') and papers.render(buffer, body, layout, paint):
        pass
    elif (kind == 'menu' and body.get('exchange_board')
          and exchange.render(buffer, body, layout.full_text_area, paint,
                              covered=bool(toast and not notice_in_header))):
        pass
    elif kind == 'menu' and body.get('song') and hymnal.render(buffer, body, layout, paint):
        pass
    elif kind == 'menu' and body.get('kit') and kit.inspect(buffer, body, layout, paint):
        pass
    elif (kind == 'menu' and body.get('kind') == 'crew' and body.get('line')
          and crew.render(buffer, body, layout.full_text_area, paint)):
        pass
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
        title = 'IN TRANSIT' if 'ride' in body else str(body.get('title', 'Karst'))
        name = known.get('name') or handle
        if kind == 'menu' and name and title in (f'CHARACTER - {name}', f'SKILLS - {name}'):
            name = ''
        chrome.header(buffer, layout, paint,
                      [(title, 'head_zone'), *zone.header_words({**known, 'safety': word})],
                      [(truncate(name, layout.header_slots.handle_width), 'panel_label'),
                       (str(me.get('clock', '')), 'head_info')], notice=header_notice)
    if kind in ('lattice', 'zone') and not flash and body.get('transition'):
        network.pulse(buffer, layout.divider, paint, body['transition'])
    if kind == 'lattice' and (song := (body.get('event') or {}).get('song')):
        chrome.song(buffer, layout, paint, song)
    chrome.log(buffer, layout, paint, logs, now, danger_release, whole=whole, quoted=quoted)
    chrome.hints(buffer, layout, paint, hint, toast[1] if toast and not notice_in_header else 'key_text')
