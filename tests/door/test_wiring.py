"""The cables follow the published grid, including at the terminal floor."""

from copy import deepcopy
from dataclasses import asdict, replace
from typing import Any

import pytest

from karst41.door.cells import CellBuffer
from karst41.door.model import Display
from karst41.door.palette import Palette
from karst41.door.present.network import Field, grid
from karst41.door.present.paint import Paint
from karst41.door.views.lattice import render_lattice
from karst41.layout import Rect, compute
from karst41.server.protocol import Frame, encode
from tests.door.test_lattice_render import sector_views
from tests.fake_terminal import FakeTerminal

Views = tuple[Any, dict[str, dict[str, Any]]]
SIZES = [(80, 24), (84, 26), (94, 24), (120, 36), (132, 50)]


@pytest.mark.parametrize('size', SIZES)
@pytest.mark.parametrize('tier', ['16', '256', 'truecolor'])
def test_all_published_links_and_peer_survive_cut_and_diff(
        info: Any, sector_views: Views, size: tuple[int, int], tier: str) -> None:
    content, views = sector_views
    display = Display(replace(info, width=size[0], height=size[1], color_depth=tier), presentation=True)
    display.receive(Frame('welcome', {'keymap': asdict(content.keymaps), 'palette': asdict(content.palette)}), 0)
    terminal = FakeTerminal(*size)
    area = display.layout.viewport
    field = Rect(area.x+1, area.y, area.width-2, area.height-3)
    for rev, (name, body) in enumerate(views.items(), 1):
        frame = Frame('view', {'rev': rev, 'kind': 'lattice', 'body': body})
        encode(frame)
        display.receive(frame, rev)
        terminal.write(display.render(rev)[0])
        screen = terminal.screen_text().splitlines()
        positions, dx, dy = grid(body['cells'], field, False)
        assert len(positions) == len(body['cells']) == len(set(positions.values()))
        assert dx >= 5 and dy >= 2
        for cell in body['cells']:
            x, y = positions[cell['id']]
            assert cell['badge'] and 0 < len(cell['stamp']) <= 4
            strip = screen[y][x-dx//2:x+(dx+1)//2]
            if cell['id'] == body['me']['cell']:
                assert '♦' in strip and '@' in strip, (name, cell['id'], strip)
            elif cell['kind'] == 'core_entrance':
                assert '▐' in strip and '▌' in strip
            else:
                assert strip.strip(), (name, cell['id'])
        for edge in body['edges']:
            (ax, ay), (bx, by) = positions[edge["a"]], positions[edge["b"]]
            kind = edge['kind'] if edge['kind'] in ('gated', 'hidden') else 'open'
            glyph = body['edge_glyphs'][kind][int(ax == bx)]
            path = ([terminal.cell(ax, y) for y in range(min(ay, by)+1, max(ay, by))]
                    if ax == bx else [terminal.cell(x, ay) for x in range(min(ax, bx)+1, max(ax, bx))])
            assert glyph in path, (name, edge['label'], glyph, path)
        assert screen[field.bottom][field.x:].startswith(body['label'])
        assert terminal.cell(size[0]-1, size[1]-1) == ' '


@pytest.mark.parametrize('size', SIZES)
def test_your_mark_and_a_neighbour_at_the_ledger(sector_views: Views, size: tuple[int, int]) -> None:
    content, views = sector_views
    body = deepcopy(views['lat-core'])
    body['me']['cell'] = 'lat-core-c14'
    for runner in body['presences']:
        runner['cell'] = body['me']['cell']
    body['label'] = 'Civic Ledger entrance'
    palette = Palette(asdict(content.palette), '16')
    layout, buf = compute(*size), CellBuffer(*size)
    area = layout.viewport
    field = Rect(area.x+1, area.y, area.width-2, area.height-3)
    points, _, _ = grid(body['cells'], field, False)
    render_lattice(buf, body, layout, palette, field=Field(Paint(palette)))
    x, y = points[body['me']['cell']]
    assert ''.join(c.glyph for c in buf.cells[y][x-2:x+3]) == '@▐C▌♦'
    law, row = points['lat-core-c12']
    face, wall = buf.cells[row][law], buf.cells[row][law-1]
    assert face.glyph == 'P' and wall.glyph == '▐'
    assert face.style.fg == palette.style('wire_pearl').fg != wall.style.fg
    assert buf.cells[y][x].style != face.style
    assert buf.cells[-1][-1].glyph == ' '


@pytest.mark.parametrize('size', SIZES)
def test_one_key_per_mark_and_a_real_link_for_the_pulse(sector_views: Views, size: tuple[int, int]) -> None:
    content, views = sector_views
    body = deepcopy(views['lat-core'])
    body['objective'] = {'next_action': 'Count rations', 'target_mark': {
        'core': 'lat-civic-ledger', 'core_label': 'Civic Ledger'}}
    palette = Palette(asdict(content.palette), '256')
    layout, buf = compute(*size), CellBuffer(*size)
    paint = Paint(palette)
    area = layout.viewport
    field = Rect(area.x+1, area.y, area.width-2, area.height-3)
    points, _, _ = grid(body['cells'], field, False)
    start, stop = points['lat-core-c01'], points['lat-core-c09']
    body['me'].update(move_ticks=2, move_total=8, move_to='lat-core-c09')
    render_lattice(buf, body, layout, palette, field=Field(paint))
    assert 'marked' in buf.screen_text() and 'Esc cancels' in buf.screen_text()
    assert any(buf.cells[y][start[0]].glyph == '↓' for y in range(start[1]+1, stop[1]))
    x, y = points['lat-core-c14']
    assert buf.cells[y][x].style == palette.style('objective_mark_fg', bg='objective_mark')
    body['cells'] = [c for c in body['cells'] if c['id'] != 'lat-core-c14']
    body['edges'] = [e for e in body['edges'] if 'lat-core-c14' not in (e['a'], e['b'])]
    buf = CellBuffer(*size)
    render_lattice(buf, body, layout, palette, field=Field(paint))
    assert 'marked' not in buf.screen_text() and 'Civic Ledger' not in buf.screen_text()
    assert buf.cells[y][x].style != palette.style('objective_mark_fg', bg='objective_mark')


@pytest.mark.parametrize('size,tier', [((80, 24), '16'), ((120, 36), '256'), ((132, 50), 'truecolor')])
def test_practice_line_teaches_a_fresh_player_to_select_then_act(
        info: Any, sector_views: Views, size: tuple[int, int], tier: str) -> None:
    from tests.harness import HeadlessServer
    from tests.character_helpers import act, place

    content, _ = sector_views
    game = HeadlessServer(content, character_state={})
    caller = game.connect()
    game.step(2)
    place(game, caller, 'vatside-wake-hall', (34, 15))
    display = Display(replace(info, width=size[0], height=size[1], color_depth=tier), presentation=True)
    display.receive(Frame('welcome', {'keymap': asdict(content.keymaps), 'palette': asdict(content.palette)}), 0)
    display.paint.pictures.sources = content.pictures
    terminal = FakeTerminal(*size)

    def press(key: str) -> None:
        act(game, caller, Frame("key", {"k": key, "t": 0}))

    def shown() -> str:
        kind, body = game.core.characters.sim.external_views[caller.session.id]
        rev = game.clock.now_tick()
        view = Frame('view', {'rev': rev, 'kind': kind, 'body': body})
        encode(view)
        display.receive(view, rev)
        terminal.write(display.render(rev)[0])
        return terminal.screen_text()

    press("j")
    game.step(4)
    page = shown()
    assert 'Tab  Select the Tripwire' in page and 'LIVE WIRE' in page
    assert 'Your decant record'.upper() in page
    press("tab")
    assert 'Cast Pick' in shown()
    press("1")
    presence = game.core.lattice.presences[caller.session.player_id]
    game.step(presence.cast.until-game.clock.now_tick()+2)
    clear = shown()
    assert 'Open the room' in clear and 'WOULD NOT LET GO' not in clear
    press('e')
    kind, body = game.core.characters.sim.external_views[caller.session.id]
    assert kind == "menu"
    act(game, caller, Frame("intent", {"name": "menu_select", "args": {"row": body["rows"][0]["id"]}}))
    assert "B cancels" in shown()
    game.step(presence.procedure.until-game.clock.now_tick()+2)
    final = shown()
    assert 'Take it upstairs' in final and 'LIVE WIRE' not in final and 'Q then J' in final
    assert 'Training Tripwire' not in final
    assert 'WOULD NOT LET GO' in ' '.join(
        ' '.join(row[1:display.layout.side.x-1].strip()
                 for row in final.splitlines()[:display.layout.viewport.bottom]).split())
    assert "HP " in final and "INTEG " in final


@pytest.mark.parametrize('size,tier', [((80, 24), '16'), ((120, 36), '256'), ((132, 50), 'truecolor')])
def test_the_song_takes_the_margins_but_never_the_contacts(
        sector_views: Views, size: tuple[int, int], tier: str) -> None:
    content, views = sector_views
    layout = compute(*size)
    area = layout.viewport
    field = Rect(area.x+1, area.y, area.width-2, area.height-3)
    palette = Palette(asdict(content.palette), tier)
    paint = Paint(palette)

    def shown(source: dict[str, Any]) -> CellBuffer:
        buf = CellBuffer(*size)
        render_lattice(buf, source, layout, palette, field=Field(paint))
        return buf

    # Three banks at the floor have room for the overhead view alone.
    for name in ('lat-sodium-row', 'lat-vatside'):
        body = deepcopy(views[name])
        body['cells'] = [c for c in body['cells'] if c['access'] != 'hidden']
        ids = {c['id'] for c in body['cells']}
        body['edges'] = [e for e in body['edges'] if e['a'] in ids and e['b'] in ids]
        points, _, _ = grid(body['cells'], field, False)
        top = min(y for _, y in points.values())
        bottom = max(y for _, y in points.values())
        real = shown(body)
        for packet in ({}, {'$': {'keyed': 1}}):
            fallback = shown({**body, 'gallery': packet})
            diff = {y for y in range(size[1]) if real.cells[y] != fallback.cells[y]}
            assert diff and any(y < top-2 for y in diff)
            assert all(y < top-2 or y > bottom+2 for y in diff)
        singing = {**body, 'event': {'song': {'beat': 2, 'line': 'The wires sing.'}}}
        song = shown(singing)
        assert song.cells == shown({**singing, 'gallery': {}}).cells
        assert real.cells[top-2:bottom+3] == song.cells[top-2:bottom+3]
