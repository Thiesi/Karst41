"""Familiar streets through a caller's own eyes. Game 5.5, architecture 5.5.4."""

from copy import copy
from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.schema import Observation
from karst41.content.validate import validate
from karst41.server.dialogue import Facts, matches
from karst41.server.protocol import Frame
from karst41.server.views.looks import street
from tests.character_helpers import create, place
from tests.server.test_316_g1_night_jobs import ENVELOPE, ITEM, caller_after_first_thing, take
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2] / "src/karst41/content")


def test_the_same_lamp_on_three_crossings_and_the_person_beside_you(city: ContentTree) -> None:
    game, reader, owner, pid = caller_after_first_thing(city)
    neighbour = game.connect({'user_id': 2, 'handle': 'Nell', 'node_name': 'Street'})
    create(game, neighbour, name='Nell', card='none')
    s = reader.session
    sim = owner.game.sim

    def settle(steps: int = 8) -> None:
        for _ in range(steps):
            game.step()
            game.commit_commerce()
            game.frames_for(reader)
            game.frames_for(neighbour)

    def visit() -> str:
        place(game, reader, 'sodium-row', (8, 12))
        settle()
        sight = sim.street_body(s)['street']
        assert 'when' not in sight and 'rect' not in sight and ITEM not in str(sight)
        assert sim.street_body(neighbour.session)['street']['line'] == initial
        return sight['line']

    place(game, neighbour, 'sodium-row', (9, 12))
    settle()
    initial = sim.street_body(neighbour.session)['street']['line']
    assert visit() == initial
    place(game, reader, 'sodium-tin-halo', (34, 9))
    iid = take(game, reader, owner, pid, ENVELOPE)
    target = owner.state.engine.instances[iid].stages[0].targets[0]
    owner.actions.perform(s, iid, target)
    game.step(5)
    assert game.commit_commerce(error=True)
    assert visit() == initial
    place(game, reader, 'sodium-tin-halo', (34, 9))
    owner.actions.perform(s, iid, target)
    settle()
    assert visit() == "Dry on this side of the street. Just."
    hall = game.core.world.zones['vatside-wake-hall']
    nurse = next(a for a in hall.actors.values() if a.behaviour.get('template') == 'npc-cast-okafor')
    place(game, reader, hall.id, (nurse.x+1, nurse.y))
    settle()
    assert sim.street_body(s)['focus']['verb'] == 'hand over'
    reader.send(Frame('key', {'k': 'e', 't': 0}))
    settle()
    assert visit() == 'Your free hand keeps going to your pocket.'
    assert 'Vesper' in sim.street_body(s)['objective']['next_action']
    place(game, reader, 'sodium-tin-halo', (34, 11))
    owner.claim(iid, pid)
    assert game.commit_commerce()
    assert visit() == initial


def test_a_question_does_not_obscure_a_warden_order_or_open_hatch(city: ContentTree) -> None:
    plaza, blocks = 'core-plaza', 'terraces-blocks'
    facts = Facts(evidence={'halo-tally'}, told={'ivey': ('copy',)})

    def known(conditions: tuple[str, ...]) -> bool:
        return matches(conditions, None, facts)

    jack = {'id': 'plaza-public-4', 'x': 80, 'y': 30, 'state': {}}
    at_jack = city.looks[plaza], city.zones[plaza], (80, 31), False, [jack], []
    assert 'Who made' not in street(*at_jack)['line']
    assert 'Who made' in street(*at_jack, remembers=known)['line']
    assert street(*at_jack, remembers=known, heat=True)['scene'] == 'scene-dispatch'
    hatch = {'id': 'stairwell-c-parcel-hatch', 'x': 72, 'y': 24, 'state': {'open': True}}
    at_hatch = city.looks[blocks], city.zones[blocks], (71, 25), False, [hatch], []
    assert street(*at_hatch, remembers=known)['scene'] == 'scene-bolt'
    hatch['state']['open'] = False
    assert 'One step left' in street(*at_hatch, remembers=known)['line']


def test_a_busy_street_does_not_rebuild_dialogue_on_every_draw(
        city: ContentTree, monkeypatch: pytest.MonkeyPatch) -> None:
    r = Reader(city, 'core-plaza', (80, 31))
    dialogue = r.game.core.dialogue
    real = dialogue.facts
    calls = []
    monkeypatch.setattr(dialogue, 'facts', lambda s, talker: calls.append(s.id) or real(s, talker))
    r.player.progress['told'] = {'vesper': ['ate']}
    r.manager.touch(r.session.player_id)
    for _ in range(25):
        r.game.core.world.zones['core-plaza'].revision += 1
        r.advance()
    assert calls == [r.session.id]
    assert 'owed an answer' in r.screen()
    r.player.progress['told'] = {'vesper': ['ate'], 'ration-clerk': ['dinner']}
    r.manager.touch(r.session.player_id)
    for _ in range(6):
        r.game.core.world.zones['core-plaza'].revision += 1
        r.advance()
    assert calls == [r.session.id] * 2
    assert 'owed an answer' not in r.screen()


def test_no_hidden_or_unresolved_conditions_on_a_public_view(city: ContentTree) -> None:
    zid = 'sodium-row'
    tree = copy(city)
    look = city.looks[zid]
    invalid = ('not_told ivey copy', 'enemy_of_me', 'service_state x online', 'first_meeting',
               'contract_stage vesper-night-envelope 3', 'has_item missing-parcel', 'told ivey missing')
    rows = tuple(Observation('Wrong.', rect=(1, 1, 1, 1), when=(c,)) for c in invalid)
    rows += (Observation('Wrong.', when=('told ivey copy',)),)
    tree.looks = {**city.looks, zid: replace(look, observations=rows+look.observations)}
    issues = '\n'.join(map(str, validate(tree)))
    for reason in ('something to remember', 'personal conditions', 'no stage 3', 'missing-parcel',
                   "no tell reply 'missing'", 'stretch of street'):
        assert reason in issues
