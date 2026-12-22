"""#316 batch 3b: NEARBY's speech mark (terminal UI 2.4 item 5, owner-approved 7425953356).

A talker you have heard before carries `"` while their page would show a
line you haven't heard from them yet (owner, #376 7443972124). It clears
when their page opens; barks neither set nor clear it; a talker never heard
never carries it. Marked talkers sort first after hostiles in NEARBY; the
rest keep their order. The technical lead's constraints: (i) the line is
recomputed only when the caller's facts change or a talker enters NEARBY,
never per publish; (iii) the heard lines persist per character, bounded:
per talker, the words of the lines heard, pruned to the texts it still has.

Dolf (Tin Halo) says `first` on a first meeting and `greeting` after it
(for a caller who is not a hardline; hardlines hear `situation` always).
"""

from copy import deepcopy
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.server.dialogue import page_line
from tests.character_helpers import create, place
from tests.harness import HeadlessServer
from tests.server.test_350_4e_vesper_after_run import VESPER, give_job, player_of, run, talk as talk_vesper, world

DOLF = 'npc-cast-dolf'
ROOT = Path(__file__).parents[2]


def said(game, tid: str, lid: str) -> str:
    """A line's words: what the heard store keeps."""
    return next(line.text for line in game.core.world.content.dialogue[tid].lines if line.id == lid)


def setup(game: HeadlessServer):
    caller = game.connect()
    create(game, caller, archetype=1, card='none')
    assert game.core.characters.players[caller.session.player_id].archetype != 'hardline'
    zone = game.core.world.zones['sodium-tin-halo']
    place(game, caller, zone.id, (34, 12))  # The Halo wakes; its cast spawns.
    game.step(3)
    game.commit_commerce()
    dolf = next(a for a in zone.actors.values() if a.behaviour.get('template') == DOLF)
    return caller, zone, dolf


def beside(game, caller, zone, actor):
    for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
        try:
            place(game, caller, zone.id, (actor.position[0]+dx, actor.position[1]+dy))
        except ValueError:
            continue
        if (contact := game.core.dialogue.contact(caller.session, actor.id)) is not None:
            return contact
    raise AssertionError('no tile beside the talker reaches it')


def talk(game, caller, contact):
    game.core.dialogue.open(caller.session, contact, game.clock.now_tick())
    game.commit_commerce()
    game.step()
    game.core.dialogue.close(caller.session)
    game.step(2)


def nearby(game, caller):
    return game.core.characters.sim.views[caller.session.id].previous['body']['nearby']


def row(game, caller, actor):
    return next(entry for entry in nearby(game, caller) if entry['id'] == actor.id)


def test_a_talker_never_heard_carries_no_mark(game: HeadlessServer) -> None:
    caller, zone, dolf = setup(game)
    beside(game, caller, zone, dolf)
    game.step(3)
    assert 'speech' not in row(game, caller, dolf)


def test_heard_once_the_page_would_say_something_else_so_the_mark_shows_then_clears(game: HeadlessServer) -> None:
    caller, zone, dolf = setup(game)
    contact = beside(game, caller, zone, dolf)
    talk(game, caller, contact)  # Heard `first` (first_meeting); now the page would say `greeting`.
    player = game.core.characters.players[caller.session.player_id]
    assert player.progress['heard_lines'] == {'dolf': [said(game, 'dolf', 'first')]}
    assert row(game, caller, dolf).get('speech') is True
    talk(game, caller, contact)  # Heard `greeting`: nothing new.
    assert player.progress['heard_lines'] == {'dolf': sorted([said(game, 'dolf', 'first'), said(game, 'dolf', 'greeting')])}
    assert 'speech' not in row(game, caller, dolf)


def test_marked_talkers_sort_first_and_the_rest_keep_their_order(game: HeadlessServer) -> None:
    caller, zone, dolf = setup(game)
    talk(game, caller, beside(game, caller, zone, dolf))
    rows = nearby(game, caller)
    assert rows[0]['id'] == dolf.id and rows[0].get('speech')
    rest = [entry['id'] for entry in rows[1:]]
    game.core.characters.players[caller.session.player_id].progress['heard_lines'] = {}
    game.core.characters.touch(caller.session.player_id)
    game.step(2)
    plain = [entry['id'] for entry in nearby(game, caller)]
    assert [pid for pid in plain if pid != dolf.id] == rest
    assert all('speech' not in entry for entry in nearby(game, caller))


def test_time_and_barks_neither_set_nor_clear_it(game: HeadlessServer) -> None:
    caller, zone, dolf = setup(game)
    talk(game, caller, beside(game, caller, zone, dolf))
    player = game.core.characters.players[caller.session.player_id]
    heard = dict(player.progress['heard_lines'])
    game.step(400)  # The Halo's ambience barks around the caller.
    assert player.progress['heard_lines'] == heard
    assert row(game, caller, dolf).get('speech') is True


def test_the_heard_lines_are_bounded_to_the_talkers_and_texts_the_content_has(game: HeadlessServer) -> None:
    caller, zone, dolf = setup(game)
    player = game.core.characters.players[caller.session.player_id]
    wake = said(game, 'vesper', 'wake')
    player.progress['heard_lines'] = {'gone-talker': ['old'], 'vesper': [wake, 'A line she no longer has.']}
    talk(game, caller, beside(game, caller, zone, dolf))
    assert player.progress['heard_lines'] == {'dolf': [said(game, 'dolf', 'first')], 'vesper': [wake]}


def test_the_heard_line_is_in_the_saved_character(game: HeadlessServer) -> None:
    caller, zone, dolf = setup(game)
    talk(game, caller, beside(game, caller, zone, dolf))
    saved = game.core.characters.players[caller.session.player_id].record()['progress']
    assert saved['heard_lines'] == {'dolf': [said(game, 'dolf', 'first')]}


def test_the_mark_is_recomputed_only_on_a_facts_change_never_per_publish(game: HeadlessServer, monkeypatch) -> None:
    caller, zone, dolf = setup(game)
    talk(game, caller, beside(game, caller, zone, dolf))
    dialogue = game.core.dialogue
    calls = []
    real = dialogue.facts
    monkeypatch.setattr(dialogue, 'facts', lambda session, talker: calls.append(talker) or real(session, talker))
    # Pin the minute so the time-based recompute can't land inside the window.
    now = game.clock.now_utc
    frozen = now()
    monkeypatch.setattr(game.clock, 'now_utc', lambda: frozen)
    zone.revision += 1
    for _ in range(40):
        zone.revision += 1  # A busy zone: a fresh publish every tick.
        game.step()
    assert calls == []
    game.core.characters.touch(caller.session.player_id)
    zone.revision += 1
    game.step()
    assert len(calls) == 1


def test_a_caller_who_has_heard_nobody_takes_the_cheap_path(game: HeadlessServer, monkeypatch) -> None:
    """Most publishes (and every S11 caller): nothing heard, so no facts, no key, no cache entry."""
    caller, zone, dolf = setup(game)
    beside(game, caller, zone, dolf)
    dialogue = game.core.dialogue
    monkeypatch.setattr(dialogue, 'facts', lambda session, talker: (_ for _ in ()).throw(AssertionError('facts read')))
    for _ in range(20):
        zone.revision += 1
        game.step()
    assert caller.session.id not in dialogue.speech
    assert all('speech' not in entry for entry in nearby(game, caller))


def test_a_combat_mark_is_a_facts_change(game: HeadlessServer) -> None:
    """A Mark is set in memory, not by a commit; `not_marked` gates many Row lines,
    so it bumps the facts revision at once instead of waiting for the minute."""
    caller, zone, dolf = setup(game)
    other = game.connect({'user_id': 2, 'handle': 'Wren', 'node_name': 'S316'})
    create(game, other, name='Wren', card='none')
    beside(game, other, zone, dolf)  # Any free tile in the Halo; (34, 12) is the caller's.
    game.step(2)
    pid = caller.session.player_id
    actor, target = game.core.world.actors[pid], game.core.world.actors[other.session.player_id]
    before = game.core.characters.facts_revision.get(pid, 0)
    game.core.combat._mark_player(actor, target, indirect=False)
    assert game.core.characters.players[pid].marked_until is not None
    assert game.core.characters.facts_revision.get(pid, 0) == before + 1


def test_a_free_talk_never_waits_on_a_settle_for_its_heard_line(game: HeadlessServer, monkeypatch) -> None:
    """Head review 7431765692: a met talker's page used to open with no write;
    keeping a changed heard line must not refuse it while commerce is busy."""
    caller, zone, dolf = setup(game)
    contact = beside(game, caller, zone, dolf)
    talk(game, caller, contact)  # Met, heard `first`; the page would now say `greeting`.
    player = game.core.characters.players[caller.session.player_id]
    monkeypatch.setattr(game.core.commerce, 'settle', lambda *args, **kwargs: False)  # A transfer in flight.
    game.core.dialogue.open(caller.session, contact, game.clock.now_tick())
    assert caller.session.id in game.core.dialogue.menus  # The page opened.
    assert player.progress['heard_lines'] == {'dolf': [said(game, 'dolf', 'first')]}  # Not kept: the mark stays till the next talk.


@pytest.mark.parametrize('size', [(80, 24), (132, 50)], ids=['80x24', '132x50'])
def test_a_hostile_row_stays_above_any_number_of_marked_talkers(game: HeadlessServer, size) -> None:
    """Owner ruling (#376 7433270017): marked talkers sort first after hostiles,
    so a `!` row is never pushed out of NEARBY's cut (legacy draws `[:3]`)."""
    from karst41.door.cells import CellBuffer, display_width
    from karst41.door.palette import Palette
    from karst41.door.views.zone import nearby_row, render_zone
    from karst41.layout import compute

    caller = game.connect(width=size[0], height=size[1])
    create(game, caller, archetype=1, card='none')
    zone = game.core.world.zones['sodium-tin-halo']
    place(game, caller, zone.id, (34, 12))
    game.step(3)
    game.commit_commerce()
    dolf = next(a for a in zone.actors.values() if a.behaviour.get('template') == DOLF)
    other = game.connect({'user_id': 2, 'handle': 'Wren', 'node_name': 'S316'})
    create(game, other, name='Wren', card='none')
    beside(game, other, zone, dolf)
    game.step(2)
    wren = game.core.world.actors[other.session.player_id]
    game.core.combat._mark_player(wren, game.core.world.actors[caller.session.player_id], indirect=False)
    player = game.core.characters.players[caller.session.player_id]
    # Heard, but none of their current words: every talker here is marked.
    player.progress['heard_lines'] = {tid: [] for tid in game.core.world.content.dialogue}
    game.core.characters.touch(player.id)
    game.step(2)
    body = game.core.characters.sim.views[caller.session.id].previous['body']
    rows = body['nearby']
    assert rows[0]['id'] == wren.id and rows[0]['relation'] == '!'
    marked = [i for i, entry in enumerate(rows) if entry.get('speech')]
    assert len(marked) >= 3  # Enough to fill legacy's three rows on their own.
    hostile = [i for i, entry in enumerate(rows) if entry['relation'] == '!']
    assert max(hostile) < min(marked)  # Every hostile above every marked talker.
    assert marked == list(range(len(hostile), len(hostile) + len(marked)))  # Then marked, then the rest.
    layout = compute(*size)
    buffer = CellBuffer(*size)
    render_zone(buffer, body, layout, Palette(asdict(game.core.world.content.palette), '256'))
    text = nearby_row(rows[0], layout.side.width)
    assert any(''.join(c.glyph for c in buffer.cells[y][layout.side.x:layout.side.x + display_width(text)]) == text
               for y in range(size[1]))  # Drawn by the legacy panel, inside its `[:3]`.


# --- owner, #376 7443972124: mark only lines you haven't heard ----------------------------

def test_a_counting_talkers_second_visit_line_marks_once_and_clears_once_heard(game: HeadlessServer) -> None:
    caller = game.connect()
    create(game, caller, archetype=1, card='none')
    zone = game.core.world.zones['sodium-row']
    place(game, caller, zone.id, (56, 11))  # The Row wakes; the Clause regulars sit at (55, 5) and (56, 9).
    game.step(3)
    game.commit_commerce()
    regular = next(a for a in zone.actors.values() if a.behaviour.get('template') == 'npc-row-clause-regular')
    contact = beside(game, caller, zone, regular)
    talk(game, caller, contact)  # `lease` (visits_below 1); the page would now say `wake`.
    assert row(game, caller, regular).get('speech') is True
    talk(game, caller, contact)  # `wake`: heard, so the mark clears.
    player = game.core.characters.players[caller.session.player_id]
    assert player.progress['heard_lines']['row-clause-regular'] == sorted(
        [said(game, 'row-clause-regular', 'lease'), said(game, 'row-clause-regular', 'wake')])
    game.step(30)
    assert 'speech' not in row(game, caller, regular)
    talk(game, caller, contact)
    assert 'speech' not in row(game, caller, regular)


@pytest.fixture(scope='module')
def vesper_only():
    tree = load_content(ROOT/'src/karst41/content')
    tree.zones = {k: replace(z, meta=replace(z.meta, spawners=tuple(
        s for s in z.meta.spawners if s.npc == VESPER))) for k, z in tree.zones.items()}
    return tree


def vesper_mark(game, caller):
    game.step(2)
    zone = game.core.world.zones['sodium-tin-halo']
    vesper = next(a for a in zone.actors.values() if a.behaviour.get('template') == VESPER)
    return row(game, caller, vesper).get('speech')


def test_after_her_one_time_after_run_line_vespers_mark_stays_off(vesper_only) -> None:
    """The presentation lead's repro (#376 7434953883): first job turned in, her core
    run, a talk, the page closes. After a run of her core her page falls back to
    `first-done-hook` (#374's hook, `core_ran lat-tin-halo`), not `first-done`. It is
    unheard, so the mark stays on (#376: unheard lines only) until she says it, then
    it is off, then and on any later tick."""
    game, (noor,) = world(deepcopy(vesper_only))
    assert talk_vesper(game, noor) in ('first', 'first-card')
    pid = noor.session.player_id
    # State set directly: the turn-in's record (the contract tests cover the turn-in itself).
    game.core.contracts.state.engine.completed.setdefault(pid, set()).add('vesper-first-thing')
    game.core.characters.touch(pid)
    assert vesper_mark(game, noor) is True
    assert talk_vesper(game, noor) == 'first-done'
    assert not vesper_mark(game, noor)
    run(game, noor, traced=True, archive=True)
    assert vesper_mark(game, noor) is True  # She has something new: the after-run line.
    assert talk_vesper(game, noor) == 'after-run-archive'
    assert vesper_mark(game, noor) is True  # The page now falls back to `first-done-hook`: unheard.
    assert talk_vesper(game, noor) == 'first-done-hook'
    assert not vesper_mark(game, noor)
    for _ in range(4):
        game.step(30)
        assert not vesper_mark(game, noor)
    assert talk_vesper(game, noor) == 'first-done-hook'
    assert not vesper_mark(game, noor)


def test_twin_lines_with_the_same_words_are_heard_together(vesper_only) -> None:
    """Checking a latch is no news. Getting the bolt back is."""
    game, (noor,) = world(deepcopy(vesper_only))
    talk_vesper(game, noor)
    give_job(game, noor)
    assert talk_vesper(game, noor) == 'job-in-hand-0'
    assert not vesper_mark(game, noor)
    job = next(j for j in game.core.contracts.state.engine.instances.values() if j.template == 'vesper-first-thing')
    job.index = 1  # State set directly: the next stage.
    game.core.characters.touch(noor.session.player_id)
    talker = game.core.world.content.dialogue['vesper']
    assert page_line(talker, game.core.dialogue.facts(noor.session, talker)).id == 'job-in-hand-1'
    assert not vesper_mark(game, noor)
    talk_vesper(game, noor)  # `job-in-hand-1`: words already heard, so nothing to keep.
    assert player_of(game, noor).progress['heard_lines']['vesper'].count(said(game, 'vesper', 'job-in-hand-0')) == 1
    assert not vesper_mark(game, noor)
    job.index = 2
    game.core.characters.touch(noor.session.player_id)
    assert vesper_mark(game, noor)
    assert talk_vesper(game, noor) == 'job-in-hand-2'
    assert not vesper_mark(game, noor)
