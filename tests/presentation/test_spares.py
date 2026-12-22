"""One private copy under SPARES. The whole exchange uses ordinary offers."""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.server.dialogue import Facts, eligible_offers
from karst41.server.players import Player
from karst41.server.protocol import Frame
from tests.character_helpers import act, place
from tests.server.test_316_g1_night_jobs import caller_after_first_thing, take


@pytest.fixture(scope='module')
def tree() -> ContentTree:
    return load_content(Path(__file__).parents[2] / 'src/karst41/content')


def test_dont_take_an_original_or_show_a_paper_the_caller_hasnt_seen(tree: ContentTree) -> None:
    nurse = tree.dialogue['okafor']
    facts = Facts(completed=frozenset({'vesper-first-thing', 'vesper-night-envelope'}))
    assert {o.hotkey for o in eligible_offers(nurse, facts)} == set('awrd')
    assert {o.hotkey for o in eligible_offers(nurse, facts, 'ask-drawer')} == set('pn')
    for photo, key in [('stair', 's'), ('water', 'f')]:
        ready = replace(facts, told={'photographer': [photo], 'complaints': ['missing']},
                        copies=frozenset({'copy:lat-wake-hall:decant-record'}))
        seen = eligible_offers(nurse, ready, 'ask-drawer')
        assert {o.hotkey for o in seen} == set('pchn' + key)
        for option in seen:
            if option.kind != 'tell':
                continue
            assert option.keepsake and option.keepsake.picture == 'scene-claim'
            filed = replace(ready, told={**ready.told, 'okafor': [option.ref]})
            assert not any(o.hotkey == 'd' for o in eligible_offers(nurse, filed))


@pytest.mark.parametrize("note,key,other", [("high", "u", "l"), ("low", "l", "u")])
def test_one_slot_for_the_tune_or_another_paper(tree: ContentTree, note: str, key: str, other: str) -> None:
    nurse = tree.dialogue["okafor"]
    facts = Facts(completed=frozenset({"vesper-first-thing", "vesper-night-envelope"}),
                  told={"row-choir-listener": [note]})
    options = {o.hotkey: o for o in eligible_offers(nurse, facts, "ask-drawer")}
    assert set(options) == {"p", key, "n"} and other not in options
    assert options[key].ref == "leave-" + note
    assert options[key].keepsake and options[key].keepsake.picture == "scene-claim"
    for pick in (key, "p"):
        filed = replace(facts, told={**facts.told, "okafor": ["ask-drawer", options[pick].ref]})
        assert not any(o.hotkey == "d" for o in eligible_offers(nurse, filed))


def test_a_song_at_the_bed_needs_both_the_hand_and_the_call(tree: ContentTree) -> None:
    for ward in ([], ["listen"]):
        for bed in ([], ["steady"]):
            facts = Facts(told={"ward-line": ward, "bedside": bed})
            options = eligible_offers(tree.dialogue["bedside"], facts)
            assert any(o.ref == "again" for o in options) == bool(ward and bed)


@pytest.mark.parametrize("speaker,picture", [("okafor", "scene-tone"),
                                           ("ward-line", "scene-dispatch"),
                                           ("ward-line", "face-ward-line"),
                                           ("ward-line", "scene-claim")])
def test_a_lattice_receiver_cannot_speak_for_a_person_or_fill_in_a_field(
        tree: ContentTree, speaker: str, picture: str) -> None:
    changed = replace(tree.dialogue[speaker], receiver=picture)
    wrong = replace(tree, dialogue={**tree.dialogue, speaker: changed})
    assert any("a receiver needs" in p.message for p in validate(wrong))


def test_a_second_exchange_requires_a_real_question_and_its_own_keys(tree: ContentTree) -> None:
    nurse = tree.dialogue['okafor']
    choice = nurse.offers[-1]
    assert choice.follow == 'ask-drawer'
    for broken, expected in [(replace(choice, follow='leave-pay'), 'direct question'),
                             (replace(choice, kind='read'), 'direct question'),
                             (replace(choice, hotkey='a'), 'unique single key'),
                             (replace(choice, invite='Next'), 'direct question')]:
        change = replace(nurse, offers=(*nurse.offers[:-1], broken))
        bad = replace(tree, dialogue={**tree.dialogue, 'okafor': change})
        assert any(expected in p.message for p in validate(bad))


def test_an_empty_space_a_failed_write_and_exactly_one_half_ticket(tree: ContentTree) -> None:
    game, client, owner, pid = caller_after_first_thing(tree)
    s, talk, sim = client.session, game.core.dialogue, game.core.characters.sim
    player = owner.game.players[pid]

    def read(key: str = '') -> None:
        if key:
            client.send(Frame('key', {'k': key, 't': 0}))
        for _ in range(10):
            game.step()
            game.commit_commerce()
            game.frames_for(client)

    def options() -> set[str]:
        return {offer['key'] for offer in sim.external_views[s.id][1]['actions']}

    place(game, client, 'sodium-tin-halo', (34, 9))
    iid = take(game, client, owner, pid, 'vesper-night-envelope')
    job = owner.state.engine.instances[iid]
    owner.actions.perform(s, iid, job.stages[0].targets[0])
    read()
    hall = game.core.world.zones['vatside-wake-hall']
    nurse = next(a for a in hall.actors.values() if a.behaviour.get('template') == 'npc-cast-okafor')
    place(game, client, hall.id, (nurse.x+1, nurse.y))
    read()
    read('e')
    assert owner.state.engine.instances[iid].state == 'complete'
    for _ in range(12):
        read()
    assert 'E then D' in sim.street_body(s)['street']['glance']
    read('e')
    assert 'p' not in options()
    read('p')
    assert 'okafor' not in player.progress.get('told', {})
    read('d')
    assert options() == {'n', 'p'}
    read('escape')
    assert s.id not in talk.menus
    assert player.progress['told']['okafor'] == ['ask-drawer']
    street = sim.street_body(s)['street']
    assert 'E then D' not in street.get('glance', '') and street['scene'] != 'scene-claim'
    read('e')
    read('d')
    read('n')
    assert 'd' in options() and 'p' not in options()
    read('d')
    copies = owner.panels.keepsakes
    before = copies(pid)
    act(game, client, Frame('key', {'k': 'p', 't': 0}))
    assert 'keepsake' not in sim.external_views[s.id][1]
    assert game.commit_commerce(error=True)
    read()
    assert options() == {'n', 'p'}
    assert player.progress['told']['okafor'] == ['ask-drawer']
    assert copies(pid) == before
    read('p')
    assert 'd' not in options() and 'p' not in options()
    assert sim.external_views[s.id][1]['keepsake']['picture'] == 'scene-claim'
    read('p')
    read('escape')
    assert sim.street_body(s)['street']['scene'] == 'scene-claim'
    assert 'pay slip' in sim.street_body(s)['street']['line']
    restored = Player.from_record(player.record())
    assert restored.progress['told']['okafor'] == ['ask-drawer', 'leave-pay']
    assert copies(pid).keys() - before.keys() == {'print:okafor:leave-pay'}
    read('e')
    assert 'upside down' in talk.menus[s.id].line
