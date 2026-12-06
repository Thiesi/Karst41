"""Core/Silt authority rendered through the real display and ANSI terminal."""

from pathlib import Path
from copy import deepcopy
import re
from dataclasses import asdict, replace

import pytest

from karst41.server.lattice.presence import EscapeChannel
from karst41.server.lattice.encounters import EncounterMenu
from karst41.door.model import Display
from karst41.server.protocol import Frame
from tests.fake_terminal import FakeTerminal
from tests.door.test_lattice_render import draw
from tests.lattice.test_engine import jack, runners
from tests.lattice.test_encounters import enter
from tests.lattice.test_silt_encounters import descend
from tests.harness import ENCOUNTER_PEER


def encounter_views():
    root = Path(__file__).parents[2]
    game, a, b, c = runners.__wrapped__(root)
    lattice = game.core.lattice
    first, second = enter(game, a, 'lat-civic-ledger'), enter(game, b, 'lat-civic-ledger')
    first.room = second.room = 'r-foyer'
    game.core.characters.players[second.player_id].name = ENCOUNTER_PEER.text
    ice = lattice.encounters.defenders(first)[0]
    first.target = ice.id
    lattice.encounters.start_cast(first, 'prg_pick', ice.id)
    game.step()
    _, core = lattice.encounters.view(a.session, first, lattice.view(a.session, first))
    lattice.leave(a.session, transition=False)
    below = descend(game, a)
    lattice.encounters.enter_band(below, 3)
    sweep = next(i for i in lattice.encounters.core(below).ice.values() if i.template.class_ == 'sweeper')
    below.room, below.target = sweep.location[1], sweep.id
    below.escape = EscapeChannel(game.clock.now_tick()+20, lattice.encounters.hit_serial(below))
    game.step()
    _, silt = lattice.encounters.view(a.session, below, lattice.view(a.session, below))
    return game.core.loop.content, {'core': core, 'silt': silt}


@pytest.fixture(scope='module')
def views():
    return encounter_views()


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
@pytest.mark.parametrize('tier', ['16', '256', 'truecolor'])
@pytest.mark.parametrize('scene', ['core', 'silt'])
def test_ui_3_encounter_warnings_costs_and_escape_remain_visible(info, views, size, tier, scene, golden):
    content, bodies = views
    body = bodies[scene]
    display, terminal = draw(info, content, body, *size, tier)
    text = terminal.screen_text()
    assert 'INTEG ' in text and 'TRACE ' in text and 'HP 130/130' in text
    assert not re.search(r'\(\d\d\)', text)  # #350 4a: no (nn) anywhere.
    # #316 G1: the Civic Ledger is a floor plan; where its place lines fit
    # (132x50) the plan replaces the node graph, its caption and geometry.
    plan = 'ROOM /' not in text and bool(body.get('floor_plan'))
    assert plan or 'ROOM /' in text
    assert 'J escape' in text
    if scene == 'core':
        assert 'Tripwire' in text and 'Guest\u754c' in text
        # #350 4d: the Tripwire's warning in the approved words, on its own row.
        assert 'alarm in 2.0 s, then 8 to you' in text and re.search(r'Pick +0\.', text)
    else:
        assert 'BLACK ICE / BODY RISK' in text and 'SWEEP ' in text
        assert 'ESCAPE 1.9s' in text and 'Interruptions 0/3' in text
        assert 'Sweeper' in text
        assert len(body['room']['controls']) == 0
    # Check every marker's geometry independently of the drawing loop.
    area = display.layout.viewport
    columns, rows = body['layout_size']
    height = max(4, area.height-5-2)  # #350 4a: the 2-row caption sits under the graph.
    occupied = set()
    for cell in ([] if plan else body['cells']):
        x = area.x+2+cell['x']*(area.width-5)//max(1, columns-1)
        y = area.y+1+cell['y']*((height-3)//max(1, rows-1))
        assert (x, y) not in occupied
        occupied.add((x, y))
        assert terminal.cell(x, y) in '■╪∙∩∞'
    golden(f'encounter_{scene}_{size[0]}x{size[1]}', terminal, tier)


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
@pytest.mark.parametrize('keymap', ['arrows', 'vi'])
def test_ui_3_danger_menu_keeps_risk_body_hits_and_jack_action(info, size, keymap):
    game, a, b, c = runners.__wrapped__(Path(__file__).parents[2])
    presence = descend(game, a)
    lattice = game.core.lattice
    a.session.keymap_id = keymap
    a.session.caps.update(width=size[0], height=size[1])
    lattice.encounters.menus[a.session.id] = EncounterMenu('rig')
    kind, body = lattice.encounters.view(a.session, presence, lattice.view(a.session, presence))
    display = Display(replace(info, width=size[0], height=size[1]))
    display.receive(Frame('welcome', {'keymap': asdict(game.core.loop.content.keymaps),
                                    'palette': asdict(game.core.loop.content.palette)}), 0)
    display.receive(Frame('view', {'rev': 1, 'kind': kind, 'body': body}), 1)
    terminal = FakeTerminal(*size)
    terminal.write(display.render(1)[0])
    assert 'BLACK ICE / BODY RISK' in terminal.screen_text()
    assert 'HP 130/130' in terminal.screen_text()
    changed = deepcopy(body)
    changed['me']['hit_serial'] += 1
    display.receive(Frame('view', {'rev': 2, 'kind': 'menu', 'body': changed}), 2)
    assert display.hit_flash
    key = 'ctrl-o' if keymap == 'vi' else 'j'
    frame = display.key(key, 3)[0]
    assert frame.type == 'intent' and frame.data['name'] == 'lat.jack_out'
    game.core.receive(a.session, frame)
    game.step()
    assert presence.escape


def test_ui_3_seven_slot_rig_keeps_budgets_and_escape_visible_at_80_columns(info, views):
    content, bodies = views
    body = deepcopy(bodies['silt'])
    programs = ['prg_pick', 'prg_umbrella', 'prg_understudy', 'prg_smoke',
                'prg_anchor', 'prg_tourniquet', 'prg_signet']
    body['me']['rig'] = [{'slot': i+1, 'program': pid, 'name': content.programs[pid].name, 'cd': 0}
                         for i, pid in enumerate(programs)]
    body['me']['shield'] = {'name': 'Bunker', 'budget': 14}
    body['me']['decoy'] = 10
    _, terminal = draw(info, content, body, 80, 24, '16')
    text = terminal.screen_text()
    assert all(s in text for s in ('SHIELD 14', 'DECOY 10', 'ESCAPE 1.9s', '7 Signet', 'ROOM /'))


def test_ui_3_two_sweeps_and_peer_survive_full_rig_at_80_columns(info, views):
    content, bodies = views
    body = deepcopy(bodies['silt'])
    body['presences'] = [{'id':'guest', 'name':'Guest\u754c', 'cell':body['me']['cell']}]
    warnings = body['sweep_warnings']
    other = next(cell for cell in body['cells'] if cell['id'] != warnings[0]['cell'])
    body['sweep_warnings'] = [*warnings, {'cell':other['id'], 'ticks':49}]
    body['me']['rig'] = [{'slot':i+1,'name':name,'cd':0} for i,name in enumerate(
        ('Pick','Umbrella','Understudy','Smoke','Anchor','Tourniquet','Signet'))]
    body['me']['shield'] = {'name':'Bunker','budget':14}
    body['me']['decoy'] = 10
    _, terminal = draw(info,content,body,80,24,'16')
    text = terminal.screen_text()
    assert text.count('SWEEP ') == 2
    assert all(value in text for value in ('Guest\u754c','BODY NPC RISK','BLACK ICE / BODY RISK',
        'SHIELD 14','DECOY 10','ESCAPE 1.9s','7 Signet','ROOM /'))
    assert 'BODY SAFE' not in text


@pytest.mark.parametrize('allowed',[True,False])
@pytest.mark.parametrize('size',[(80,24),(132,50)])
def test_ui_3_runner_target_is_visible_and_protection_is_explicit(info,views,allowed,size):
    content,bodies=views
    body=deepcopy(bodies['core'])
    body['runner_target']={'id':'guest','name':'Guest\u754c','integrity_percent':82,'burn_allowed':allowed}
    _,terminal=draw(info,content,body,*size,'16')
    text=terminal.screen_text()
    assert '> Guest\u754c' in text
    assert ('82%' if allowed else 'PROTECTED') in text


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_ui_3_event_overlap_keeps_body_escape_runner_ally_and_rig(info, views, size):
    content, bodies = views
    body = deepcopy(bodies['silt'])
    body['event'] = {'plans': [{'summary': 'Choir Surge 10m'}, {'summary': 'Curfew 20m'}]}
    body['runner_target'] = {'id': 'runner', 'name': 'Runner\u754c', 'integrity_percent': 82, 'burn_allowed': True}
    body['crew'] = [{'name': 'Ally\u754c', 'hp_pct': 64, 'zone': 'here'}]
    body['me']['rig'] = [{'slot': index+1, 'name': name, 'cd': 0} for index, name in enumerate(
        ('Pick', 'Umbrella', 'Understudy', 'Smoke', 'Anchor', 'Tourniquet', 'Signet'))]
    body['me']['shield'] = {'name': 'Bunker', 'budget': 14}
    body['me']['decoy'] = 10
    _, terminal = draw(info, content, body, *size, '16')
    text = terminal.screen_text()
    assert all(value in text for value in ('Choir Surge', 'Curfew', 'BLACK ICE / BODY RISK',
        'HP 130/130', 'ESCAPE', 'Runner', '82%', 'Ally', '64%', '7 Signet', 'J escape'))
    assert terminal.cell(size[0]-1, size[1]-1) == ' '
