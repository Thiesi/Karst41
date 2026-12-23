"""The public exchange sign follows a job without discovering any links."""

from copy import deepcopy
from dataclasses import asdict, replace
from typing import Any

from karst41.door.cells import CellBuffer
from karst41.door.palette import Palette
from karst41.door.present.network import Field
from karst41.door.present.paint import Paint
from karst41.door.views.lattice import line_label, render_lattice
from karst41.layout import compute
from karst41.server.protocol import Frame, encode
from tests.character_helpers import act
from tests.door.test_350_4f_target_mark import draw, enter, jack, side_rows, view

LEDGER = 'lat-civic-ledger'
JOB = 'vesper-local-hack'
START = 'lat-sodium-row-c01'
UP = 'lat-sodium-row-c02'


def test_follow_the_posted_arrows_and_only_take_the_uplink_at_its_socket() -> None:
    runner = jack('lat-sodium-row', START, JOB)

    def shown(label: str) -> dict[str, Any]:
        body = view(runner)
        encode(Frame('view', {'rev': 1, 'kind': 'lattice', 'body': body}))
        for size in ((80, 24), (132, 50)):
            buffer, layout, _ = draw(body, size, '16', 'deutan')
            assert label in side_rows(buffer, layout)
        return body

    def press(key: str) -> None:
        act(runner.game, runner.caller, Frame('key', {'k': key, 't': 0}))
        moving = view(runner)
        assert moving['me']['move_ticks'] and 'line' not in moving['objective']
        runner.game.step(14)

    stair = shown('→  Core uplink')
    assert stair['objective']['line'] == {'path': [START, UP]}
    assert 'E ' not in stair['hint'] and 'J jack out' in stair['hint']
    press('right')
    assert 'E to Core' in shown('E  Core uplink')['hint']
    press('e')
    for count in range(5, 0, -1):
        steps = ' '.join('→'*count)
        body = shown(steps+'  '+str(count)+(' link' if count == 1 else ' links'))
        if count == 5:
            assert 'E to Sodium Row' in body['hint']
        assert len(body['objective']['line']['path']) == count+1
        assert 'r-records' not in str(body)
        press('right')
    door = shown('E inspect  marked')
    assert 'line' not in door['objective'] and 'E inspect' in door['hint']
    enter(runner, LEDGER)
    assert 'line' not in view(runner)['objective']


def test_public_switchboard_decodes_the_actual_plates_until_someone_joins() -> None:
    runner = jack('lat-sodium-row', START, JOB)
    body = view(runner)
    for size in ((80, 24), (120, 36), (132, 50)):
        layout = compute(*size)
        field = Field(Paint(Palette(asdict(runner.content.palette), '16')))

        def show(source: dict[str, Any]) -> str:
            buf = CellBuffer(*size)
            render_lattice(buf, source, layout, field.paint.palette, field=field)
            return buf.screen_text()

        all_lines = show(body)
        assert '→  Core uplink' in all_lines and 'E AT A PHONE' in all_lines
        assert 'Quarter Tone Feed' in all_lines and 'Stage Feed' in all_lines
        if size == (80, 24):
            for badge, name in (('QT', 'Quarter Tone Feed'), ('Amp', 'Stage Feed')):
                assert 'E:'+badge in all_lines and badge+'  '+name in all_lines
        reduced = deepcopy(body)
        next(c for c in reduced['cells'] if c['label'] == 'Stage Feed').pop('dial')
        assert 'Stage Feed' not in show(reduced)
        peer = {'cell': START, 'role': 'player_crew', 'name': 'Linh界'}
        other = show({**body, 'presences': [peer]})
        assert 'NEAR' in other and 'Linh界' in other and 'E AT A PHONE' not in other
        assert '→  Core uplink' in other
    runner.presence.cell = 'lat-sodium-row-c03'
    shut = view(runner)
    next(c for c in shut['cells'] if c['id'] == runner.presence.cell)['placeholder'] = True
    assert 'No line fitted' in show(shut) and 'Inspect entrance' not in show(shut)


def test_a_keyholder_cannot_light_a_gate_or_a_cut_cable() -> None:
    runner = jack('lat-sodium-row', START, JOB)
    body = view(runner)
    lat, presence = runner.lat, runner.presence
    index = lat.sectors.cells[presence.sector]
    assert lat.public_line(presence, body, LEDGER) == [START, UP]
    for change in ({'known': False}, {'access': 'hidden'}, {'access': 'gated'},
                   {'offline': True}, {'owner': 'private'}):
        cut = deepcopy(body)
        next(c for c in cut['cells'] if c['id'] == UP).update(change)
        assert not lat.public_line(presence, cut, LEDGER)
    cut = deepcopy(body)
    for edge in cut['edges']:
        if UP in (edge['a'], edge['b']):
            edge['kind'] = 'gated'
    assert not lat.public_line(presence, cut, LEDGER)
    cut['cells'] = [c for c in cut['cells'] if c['id'] != UP]
    assert not line_label(cut, 22)
    link = index[UP].uplink
    assert link
    for changes in ({'uplink': replace(link, requirement="event:closed")},
                    {'requirement': "event:closed"}, {'dialogue': 'plaza-operator'}):
        cell = index[UP]
        index[UP] = replace(cell, **changes)
        assert 'line' not in view(runner)['objective']
        index[UP] = cell
    holder = lat.content.cores[LEDGER]
    lat.content.cores[LEDGER] = replace(holder, owner_kind='private')
    assert 'line' not in view(runner)['objective']


def test_only_the_local_building_shows_an_outage() -> None:
    runner = jack('lat-sodium-row', START, JOB)
    before = view(runner)
    runner.lat.interlock.offline = lambda core: core == LEDGER
    assert view(runner) == before
    runner.presence.sector, runner.presence.cell = 'lat-core', 'lat-core-c09'
    assert 'line' not in view(runner)['objective']
    runner.presence.cell = 'lat-core-c14'
    assert view(runner)['objective']['entrance'] == 'Offline'


def test_the_telephone_and_a_vi_jack_keep_their_own_keys() -> None:
    runner = jack('lat-core', 'lat-core-c01', JOB)
    runner.caller.session.keymap_id = 'vi'
    body = view(runner)
    assert body['handset']['key'] in body['hint'] and ' call ' in body['hint']
    assert 'Ctrl-O jack out' in body['hint']
    assert body['objective']['line']['path'][0] == 'lat-core-c01'
    assert body['objective']['line']['path'][-1] == 'lat-core-c14'
    runner.presence.cell = 'lat-core-c09'
    assert 'Ctrl-O jack out' in view(runner)['hint']
