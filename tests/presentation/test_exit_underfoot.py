"""Game 5.6 / architecture 5.5.2: exit underfoot and dispatch parity."""

import json
from pathlib import Path

import pytest
from dataclasses import replace

from karst41.content.loader import ContentTree, load_content
from karst41.server.protocol import Frame
from karst41.content.schema import ObjectSpec
from karst41.server.npcs.templates import make_actor
from karst41.server.world.zone import ObjectState
from tests.presentation.exit_underfoot_matrix import CASES, FOCUS_ADDED, PROMOTED, execute, setup


@pytest.fixture(scope='module')
def content() -> ContentTree:
    return load_content(Path(__file__).resolve().parents[2]/'src/karst41/content')


@pytest.mark.parametrize('case', CASES)
@pytest.mark.parametrize('key', ['e', 'j'])
def test_game_5_6_predicted_equals_dispatched_and_j_equals_main(
        content: ContentTree, case: str, key: str) -> None:
    game, caller = setup(content, case)
    actual = execute(game, caller, Frame('key', {'k': key}))
    assert actual['predicted'] == actual['outcome']['handler']
    # JSON normalises tuples, just as the separately run main driver does.
    actual = json.loads(json.dumps(actual))
    baseline = json.loads(Path(__file__).with_name('exit-underfoot-baseline.json').read_text())[case][key]
    if key == 'e' and case == 'board':
        # No submitted answer, receipt, pitch, writing action or journal
        # return selected on arrival. Retain the full original record.
        baseline['outcome']['menus']['contracts'].update(
            submitted='', reading='', brief='', writing='', return_row=0)
    if key == 'j':
        # E focus may intentionally change even in a run that presses J.
        assert actual['predicted'] == baseline['predicted']
        assert actual['focus'][1] == baseline['focus'][1]
        assert actual['outcome'] == baseline['outcome']
    elif case in FOCUS_ADDED:
        # #211: main's handler and outcome; the node now names its harvest.
        assert actual['focus'][0] == FOCUS_ADDED[case] and baseline['focus'][0] is None
        assert {**actual, 'focus': None} == {**baseline, 'focus': None}, (case, key, actual, baseline)
        assert actual['focus'][1] == baseline['focus'][1]
    elif case not in PROMOTED:
        assert actual == baseline, (case, key, actual, baseline)
    else:
        assert actual['outcome']['handler'] == 'characters'
        assert actual['focus'][0]['verb'] == ('board for' if case == 'tram' else 'go to')
        assert not actual['outcome']['dialogue'] and not actual['outcome']['menus']
        assert baseline['outcome']['handler'] in ('contracts', 'commerce', 'npcs', 'fabrication')
        if case in ('lift', 'tram'):
            assert actual['outcome']['travel']
        else:
            assert actual['outcome']['body'][0] != baseline['outcome']['body'][0]
    if key == 'e' and case == 'talker-off-exit':
        assert actual['outcome']['dialogue'] == 'row-street-regular'
    if key == 'e' and case == 'mission-action':
        assert actual['focus'][0]['verb'] == 'survey'
        assert actual['focus'][0]['id'] == 's39-contact'
        assert actual['outcome']['missions'][0][2] == 'complete'
        assert actual['outcome']['body'][0] == 'sodium-tin-halo'


def test_game_5_6_explicit_targeted_talk_is_never_promoted(content: ContentTree) -> None:
    game, caller = setup(content, 'contract-giver')
    actual = execute(game, caller, Frame('intent', {'name': 'talk', 'args': {'target': 's39-contact'}}))
    assert actual['outcome']['handler'] == 'contracts'
    assert actual['outcome']['dialogue'] == 's39-giver'
    assert actual['outcome']['body'][0] == 'sodium-tin-halo'


@pytest.mark.parametrize('underfoot', [False, True])
@pytest.mark.parametrize('transport', ['key', 'intent'])
def test_game_5_6_npcs_route_vendor_yields_only_when_adjacent(content, underfoot, transport):
    game, caller = setup(content, 'vendor-underfoot' if underfoot else 'vendor-adjacent')
    core, session = game.core, caller.session
    source = core.characters.sim.avatars[session.user_id].actor
    zone = core.world.zones[source.zone]
    # Commerce examines its first object. An ordinary prop ahead of the
    # counter leaves the NPC route owning this declared vendor fixture.
    zone.objects['aaa-prop'] = ObjectState(ObjectSpec('aaa-prop', source.position, 'light', {}))
    template = replace(core.characters.content.npcs['npc-sodium-regular'],
                       id='s42-vendor', dialogue=None, vendor='vesper')
    core.characters.content.npcs[template.id] = template
    actor = make_actor(template, 's42-vendor', {'home': (source.x+1, source.y)})
    core.world.enter(actor, zone.id, (source.x+1, source.y))
    frame = Frame('key', {'k': 'e'}) if transport == 'key' else Frame('intent', {'name': 'interact', 'args': {}})
    assert core.commerce.interaction(session, frame) is None
    assert core.npcs.interaction(session, frame).kind == 'vendor'
    actual = execute(game, caller, frame)
    assert actual['predicted'] == actual['outcome']['handler'] == ('npcs' if underfoot else 'characters')
    assert bool(actual['outcome']['menus']) == underfoot
