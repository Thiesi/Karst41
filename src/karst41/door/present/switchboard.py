"""The first page of ? on the wire. Read the current view at paint time."""

from dataclasses import dataclass
from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.present import network
from karst41.door.present.paint import Paint
from karst41.door.screens import bound_key
from karst41.door.views import lattice as wire
from karst41.formatting import display_number
from karst41.layout import Layout, Rect

View = dict[str, Any]


@dataclass(frozen=True)
class Guide:
    body: View
    keys: View
    keymap: str

    def key(self, action: str) -> str:
        return bound_key(self.keys, self.keymap, action)

    def actions(self, cell: View) -> list[tuple[str, str]]:
        body = self.body
        me = body.get('me', {})
        room = body.get('room')
        lesson = body.get('wire_lesson')
        silt = str(body.get('title', '')).startswith('SILT / ')
        show = []
        if me.get('move_ticks'):
            show.append(('Esc', 'stop on this side'))
        elif me.get('cast'):
            show.append(('B', 'cancel this action'))
        elif body.get('survey_key'):
            show.append((body['survey_key'], 'record this contact'))
        elif phone := body.get('handset'):
            show.append((phone['key'], 'call ' + phone['name']))
        elif room is not None:
            show.append((self.key('interact'), 'survey, sample or lift' if silt else 'inspect this room'))
        elif cell.get('uplink'):
            show.append((self.key('interact'), 'take the uplink'))
        elif cell.get('kind') == 'core_entrance':
            show.append((self.key('interact'), 'inspect this entrance'))
        else:
            show.append((self.key('interact'), 'use at a phone or entrance'))
        show += [(self.key('target_next'), 'choose a target'), ('1-7', 'run a loaded program'),
                 ('R', 'read the rig and its slots')]
        if room is not None and not (me.get('move_ticks') or me.get('cast')):
            back = 'leave the lesson' if lesson else 'head up' if silt else 'step back toward the exit'
            show.append(('B', back))
        return show


def message(body: View, here: View, width: int) -> tuple[str, str]:
    """The actual threat or operation takes the place of the local inscription."""
    me = body.get('me', {})
    room = body.get('room') or {}
    guards = room.get('ice', ()) if isinstance(room, dict) else room
    for guard in guards:
        if guard.get('intent'):
            return guard['name'] + '   ' + guard['intent'], 'warning'
    if sweeps := body.get('sweep_warnings'):
        sweep = min(sweeps, key=lambda row: row['ticks'])
        name = 'here' if sweep['cell'] == here.get('id') else next(
            (c['label'] for c in body['cells'] if c['id'] == sweep['cell']), 'next cell')
        return f"SWEEP   {sweep['ticks']/10:.1f}s   {name}", 'warning'
    if me.get('escape_ticks') is not None:
        return f"ESCAPE   {me['escape_ticks']/10:.1f}s   {me.get('interruptions', 0)}/3 interruptions", 'warning'
    if me.get('move_ticks'):
        return f"LINK   {me['move_ticks']/10:.1f}s   Your body stays behind.", 'key_text'
    if cast := me.get('cast'):
        return f"{cast['name']}   {cast['ticks']/10:.1f}s   B cancels after you close Help.", 'paper_light'
    if body.get('observation_label'):
        return 'The plate may be lying. Compass shows the real map.', 'warning'
    if route := wire.line_label(body, width - 8):
        return 'JOB   ' + route, 'paper_light'
    if here.get('offline'):
        return 'This entrance is offline.', 'warning'
    if body.get('wire_lesson'):
        return 'In practice only the wire takes damage.', 'log_place'
    if here.get('access') == 'public':
        return 'Public contact. You can load programs here while idle.', 'log_place'
    return 'Close Help to use these keys. A hit brings the diagram back.', 'log_place'


def draw(buf: CellBuffer, layout: Layout, paint: Paint, guide: Guide, pages: int) -> None:
    body = guide.body
    area = layout.full_text_area
    width = min(area.width, 106)
    x = area.x + (area.width - width)//2
    mid = x + width//2
    me = body.get('me', {})
    cid = me.get('cell')
    cells = {c['id']: c for c in body.get('cells', ())}
    here = cells.get(cid, {})
    room = body['room'] if isinstance(body.get('room'), dict) else {}
    # Do not use the room record (including its illustration) to see
    # through a false label. Only use the name on the live diagram.
    place = str(body.get('label', here.get('label', '')))
    safety = str(body.get('body_safety', '')).upper()
    body_hp = f"HP {me['body_hp']}/{me['body_hp_max']}" if 'body_hp' in me else ''
    risk = '   NPC RISK' if body.get('black_risk') else ''
    load = '   '.join(f"{r['slot']} {r['name']}" for r in me.get('rig', ()) if r.get('program'))
    top = area.y
    spare = area.height - 15
    if spare >= 7:
        art = 'wire-hand'
        book = paint.pictures
        charge = None
        if not body.get('observation_label'):
            if body.get('gallery'):
                art = 'gallery-' + str(body.get('sector', ''))
                book = book.page(art, body['gallery'])
            elif cut := room.get('cutaway'):
                art = cut['picture']
                charge = network.winding(body, cut)
            elif room.get('insert'):
                art = room['insert']
        height = 12 if spare >= 13 else 6
        if book.draw(buf, art, Rect(x, top, width, height), charge=charge):
            top += height + 1
            spare -= height + 1

    def line(y: int, value: str, role: str = 'panel_text') -> None:
        buf.put(x, y, truncate(value, width), paint(role))

    def pair(y: int, name: str, value: str, style: str) -> None:
        buf.put(x, y, name, paint(style, bold=True))
        buf.put(x+13, y, truncate(value, width-13), paint('panel_text'))

    line(top, '@  ' + place, 'paper_light')
    title = str(body.get('title', 'LATTICE'))
    if display_width(title + place)+6 <= width:
        buf.put(x + width - display_width(title), top, title, paint('log_place'))
    first = top + 1 + int(spare >= 2)
    where = f"{safety}   {body_hp}{risk}   {body.get('body_zone', '')}"
    pair(first, 'BODY', where, 'paper_light')
    buf.put(x+13, first, safety, paint('warning' if risk else 'word_' + safety.lower(), bold=True))
    pair(first+1, 'INTEG ' + display_number(me.get('integrity', 100)),
         'Your connection breaks at zero.', 'hp_ok')
    note = 'Watched lines can raise an alarm.'
    if body.get('wire_lesson'):
        note = 'Practice leaves no trace.'
    elif me.get('trace_next'):
        note = 'Next alert ' + str(me['trace_next'])
    pair(first+2, f"TRACE {me.get('trace', 0):g}", str(note), 'key_text')

    y = first + 4 + int(spare >= 5)
    line(y-1, '─'*width, 'panel_rule')
    practice = body.get('wire_lesson')
    buf.put(x, y, 'PRACTICE' if practice else 'FROM HERE', paint('paper_light', bold=True))
    buf.put(mid, y, 'ON THE WIRE', paint('paper_light', bold=True))
    links = wire.neighbours(cells, body.get('edges', []), cid)
    for i, (step, label) in enumerate(links[:5], y+1):
        arrow = wire.ARROWS[step]
        key = guide.key('move_' + wire.ARROW_IDS[step].removeprefix('arrow-'))
        buf.put(x, i, arrow if key == arrow else key + ' ' + arrow, paint('key_text', bold=True))
        buf.put(x+5, i, truncate(label, mid-x-6), paint('panel_text'))
    if practice:
        for i, tip in enumerate(network.contact(body), y+1):
            buf.put(x, i, truncate(tip, mid-x-1), paint('key_text' if i == y+2 else 'panel_text'))
    elif not links:
        buf.put(x, y+1, 'No other contact in sight.', paint('panel_text'))
    for i, (key, action) in enumerate(guide.actions(here), y+1):
        buf.put(mid, i, key, paint('key_text', bold=True))
        buf.put(mid+6, i, truncate(action, x+width-mid-6), paint('panel_text'))
    footer = area.bottom
    if body.get('room') is not None:
        legend = '‼ ICE guards the room    ■ data    ◘ switch    ♦ runner'
    else:
        legend = '■ contact   ∩ uplink   ╪ gate   ▐A▌ core   ♦ runner   ∞ down'
        if dial := next((c['dial'] for c in cells.values() if c.get('dial')), ''):
            legend += '   ' + dial + ': phone'
    line(y+6, legend, 'log_place')
    if load and footer - (y+6) >= 5:
        line(y+8, 'RIG   ' + load)
    line(footer-2, *message(body, here, width))
    jack = guide.key('jack')
    line(footer-1, jack + '   Back at once on public cells, 2s elsewhere. Hits can interrupt.')
    buf.put(x, footer-1, jack, paint('key_text', bold=True))
    live = 'Time keeps running.'
    if guide.keymap == 'vi' and room:
        live = 'Use capital B. Time runs.'
    line(footer, f'Page 1/{pages}   PgDn  All keys    Esc  Close Help    ' + live, 'panel_label')
