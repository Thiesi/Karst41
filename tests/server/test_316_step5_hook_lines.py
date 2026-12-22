"""#316 step 5: the hook lines after the first job.

The owner approved the four texts word for word (#316 7386191424, texts
from the creative lead's 7385851790). The technical lead's carriers (same
comment): the Spare Parts runner gets a line before `greeting`, gated on
`completed_contract vesper-first-thing`; Vesper's `first-done` changes text
only; the Row 3 terminal carries a note, one log line once per character,
never blocking the jack-in, gated by the dialogue conditions (logged as the
jack-in's last line, #367 7392164854); the
Old Works boundary is renamed and answers with its own `unavailable_text`.
The presentation lead's look (7386805210): the shutter keeps `+`, one
NOT YET tag in `thing_sign_street`, the note log-only. The tag sits at
(89,1) (7389085867), clear of the roof cell over the shutter.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from random import Random

import pytest

from karst41.content.loader import load_content
from karst41.content.validate import validate
from karst41.server.dialogue import Facts, evaluate
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
FIRST_JOB = 'vesper-first-thing'
# Owner change for canon consistency (#316 7426667659): "Was a runner once", not "Been dead".
RUNNER = ("There's a voice on the Old Works wire. Calls itself Ninety-Nine, calls everyone kid. "
          "Was a runner once, longer ago than you've been alive. Better company than most of us.")
# #316 batch 3a (owner-approved, 7425953356 (1)): first-done points at the forecast and her core.
VESPER = ("Good. That's a thing done. My forecast's sixty. Or jack in at my market board, go two east, "
          "and take it from my back room. Your choice, sweetheart.")
NOTE = ("If you're reading this on the Row, you're one street short, kid. Somebody keeps leaving me on "
        "terminals. I don't mind. Gets me out. //99")
SHUTTER = "Shuttered from the Old Works side. A fresh tag on it reads NOT YET."
SHARED = "Construction blocks this route."


@pytest.fixture(scope='module')
def content():
    return load_content(ROOT/'src/karst41/content')


def line(content, talker: str, **facts) -> tuple[str, str]:
    chosen = evaluate(content.dialogue[talker], Facts(met=frozenset({talker}), **facts), Random(0))
    return chosen.id, chosen.text


def objects(content, zone: str) -> dict:
    return {obj.id: obj for obj in content.zones[zone].meta.objects}


# --- the texts, word for word, in their carriers -------------------------------

def test_the_runner_names_ninety_nine_only_after_the_first_job(content):
    assert line(content, 'row-unmoored-runner')[0] == 'greeting'
    assert line(content, 'row-unmoored-runner', completed=frozenset({FIRST_JOB})) == ('ninety-nine', RUNNER)
    ids = [ln.id for ln in content.dialogue['row-unmoored-runner'].lines]
    # A lit sign gives the runner something to say, including to a fellow member.
    # An enemy still gets a refusal. Ask answers never become greeting lines.
    assert ids == ['enemy', 'test-strip', 'nothing-due', 'home-again', 'member', 'pocket', 'fingers',
                   'apprentice', 'ghost', 'ninety-nine', 'cut-outs', 'bend', 'red-glass', 'ask-jack',
                   'ask-oldworks', 'greeting']
    assert line(content, 'row-unmoored-runner', plate='DAY OFF', enemy=True)[0] == 'enemy'
    assert line(content, 'row-unmoored-runner', plate='DAY OFF', faction='unmoored')[0] == 'nothing-due'
    assert line(content, 'row-unmoored-runner', plate='HI MUM', archetype='ghost')[0] == 'test-strip'
    assert line(content, 'row-unmoored-runner', plate='STILL ME')[0] == 'home-again'
    assert line(content, 'row-unmoored-runner', completed=frozenset({FIRST_JOB}), faction='unmoored')[0] == 'member'
    speaker = 'row-unmoored-runner'
    assert line(content, speaker, archetype='ghost')[0] == 'ghost'
    assert line(content, speaker, archetype='ghost', core_runs={'lat-house-lights': {}})[0] == 'apprentice'
    assert line(content, speaker, archetype='ghost', told={speaker: ['cut-outs']})[0] == 'fingers'
    both = {speaker: ['cut-outs', 'bend']}
    assert line(content, speaker, told=both)[0] == 'pocket'
    assert line(content, speaker, told=both, plate='HI MUM')[0] == 'test-strip'
    assert line(content, speaker, told=both, plate='HI MUM', enemy=True)[0] == 'enemy'
    assert line(content, speaker, told=both, faction='unmoored')[0] == 'member'


def test_vespers_first_done_changes_text_only(content):
    vesper = content.dialogue['vesper']
    done = next(ln for ln in vesper.lines if ln.id == 'first-done')
    assert done.text == VESPER and done.required
    ids = [ln.id for ln in vesper.lines]
    assert ids.index('first-done') > max(i for i, lid in enumerate(ids) if lid.startswith('after-run-')
                                         and lid != 'after-run-anyone')
    assert line(content, 'vesper', grade=1, completed=frozenset({FIRST_JOB})) == ('first-done', VESPER)


def test_the_shutter_is_renamed_keeps_its_rules_and_carries_its_tag(content):
    shutter = objects(content, 'sodium-row')['boundary-oldworks-main']
    assert shutter.kind == 'door' and shutter.tile == (96, 2)
    assert shutter.params == {'open': True, 'unavailable_target': 'oldworks-main',
                              'name': 'Old Works shutter', 'unavailable_text': SHUTTER}
    signs = [sign for sign in content.looks['sodium-row'].signs if sign.text == 'NOT YET']
    assert [(tuple(sign.at), sign.role) for sign in signs] == [((89, 1), 'thing_sign_street')]
    others = [obj for zone in content.zones.values() for obj in zone.meta.objects
              if obj.params.get('unavailable_target') and obj.id != 'boundary-oldworks-main']
    # The submerged ladder at the bottom of Vat Row has its own notice.
    notices = [o for o in others if 'unavailable_text' in o.params]
    assert len(notices) == 4 < len(others)
    ladder = next(o for o in notices if o.params['unavailable_target'] == 'under-service')
    assert ladder.params['open'] and 'wet concrete' in ladder.params['unavailable_text']
    shutters = [o for o in notices if o is not ladder]
    assert len(shutters) == 3
    assert {o.params['unavailable_target'] for o in shutters} == {
        'tramyard-market', 'chapel-towers', 'sink-rim'}
    assert all(o.kind == 'door' and o.params['open'] and o.params['name'].endswith(' shutter')
               and o.params['unavailable_text'].startswith('No service.') for o in shutters)


def test_the_row_3_terminal_carries_the_note_gated_on_the_first_job(content):
    terminal = objects(content, 'sodium-row')['row-public-3']
    assert terminal.params['note'] == NOTE
    assert terminal.params['note_when'] == ['completed_contract ' + FIRST_JOB]
    assert sum('note' in obj.params for zone in content.zones.values() for obj in zone.meta.objects) == 1


# --- in play -------------------------------------------------------------------

def street(done: bool = True):
    content = load_content(ROOT/'src/karst41/content')
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    game = HeadlessServer(content, character_state={})
    caller = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'S316'})
    create(game, caller, archetype=0, card='none', name='Noor')
    pid = caller.session.player_id
    game.core.contracts.game.players[pid].progress['wake_combat'] = 'skipped'
    if done:
        game.core.contracts.state.engine.completed.setdefault(pid, set()).add(FIRST_JOB)
    game.commit_commerce()
    return game, caller, pid


def logged(caller, since: int = 0) -> list[str]:
    return [ln['text'] for ln in list(caller.session.log_ring)[since:]]


def press(game, caller, key: str, steps: int = 3) -> None:
    act(game, caller, Frame('key', {'k': key, 't': 0}))
    game.step(steps)
    game.commit_commerce()


def jack_in_at_row_3(game, caller) -> int:
    place(game, caller, 'sodium-row', (84, 3))
    game.commit_commerce()
    since = len(caller.session.log_ring)
    press(game, caller, 'j', 20)
    return since


def jack_out(game, caller) -> None:
    game.core.lattice.leave(caller.session)
    game.step(3)
    game.commit_commerce()


def test_trying_the_shutter_answers_in_its_own_words_and_nothing_else_changes():
    game, caller, _ = street()
    zone = game.core.world.zones['sodium-row']
    shutter = zone.objects['boundary-oldworks-main']
    place(game, caller, 'sodium-row', (95, 2))
    before = (shutter.open, zone.passable((96, 2)))
    since = len(caller.session.log_ring)
    press(game, caller, 'e')
    assert logged(caller, since) == [SHUTTER]
    assert (shutter.open, zone.passable((96, 2))) == before


def test_an_unlettered_construction_boundary_keeps_the_shared_line():
    game, caller, _ = street()
    zone = game.core.world.zones['core-plaza']
    boundary = zone.objects['boundary-spire-atrium'].spec
    assert boundary.params['name'] == 'Construction boundary' and 'unavailable_text' not in boundary.params
    beside = next((boundary.tile[0]+dx, boundary.tile[1]+dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                  if (dx, dy) != (0, 0) and zone.passable((boundary.tile[0]+dx, boundary.tile[1]+dy)))
    place(game, caller, 'core-plaza', beside)
    since = len(caller.session.log_ring)
    press(game, caller, 'e')
    assert logged(caller, since) == [SHARED]


def test_the_note_comes_once_as_the_jack_ins_last_line_and_never_blocks_it():
    game, caller, pid = street()
    since = jack_in_at_row_3(game, caller)
    assert pid in game.core.lattice.presences  # The jack-in went ahead.
    lines = logged(caller, since)
    assert lines.count(NOTE) == 1
    # #367 7392164854: after "You enter … resolves." and every other line the jack-in writes
    # (the ritual, the wall line); only the next tick's first-visit XP comes after it.
    entered = next(i for i, text in enumerate(lines) if text.startswith('You enter '))
    assert lines.index(NOTE) > entered
    assert all(text.startswith('You gain ') for text in lines[lines.index(NOTE)+1:]), lines
    assert game.core.contracts.game.players[pid].progress['terminal_notes'] == ['sodium-row:row-public-3']
    jack_out(game, caller)
    again = jack_in_at_row_3(game, caller)
    assert pid in game.core.lattice.presences and NOTE not in logged(caller, again)


def test_the_jack_ins_own_save_carries_the_read_mark():
    game, caller, pid = street()
    characters, saved = game.core.lattice.game, []
    queue = characters.queue

    def spy(action, user, player=None, **extra):
        if action == 'save' and player is not None and player.id == pid:
            saved.append(player.record()['progress'].get('terminal_notes'))
        return queue(action, user, player, **extra)

    place(game, caller, 'sodium-row', (84, 3))
    game.commit_commerce()
    characters.queue = spy
    act(game, caller, Frame('key', {'k': 'j', 't': 0}))  # The jack-in's own immediate save.
    assert pid in game.core.lattice.presences
    assert saved and saved[0] == ['sodium-row:row-public-3']  # Marked before the save, logged after.


def test_before_the_first_job_the_terminal_behaves_as_today():
    game, caller, pid = street(done=False)
    since = jack_in_at_row_3(game, caller)
    assert pid in game.core.lattice.presences
    assert NOTE not in logged(caller, since)
    assert 'terminal_notes' not in game.core.contracts.game.players[pid].progress


def test_a_save_without_the_key_reads_as_unread():
    game, caller, pid = street()
    game.core.contracts.game.players[pid].progress.pop('terminal_notes', None)
    since = jack_in_at_row_3(game, caller)
    assert NOTE in logged(caller, since)


def test_the_note_is_log_only():
    game, caller, _ = street()
    game.frames_for(caller)
    jack_in_at_row_3(game, caller)
    frames = game.frames_for(caller)
    assert not any(NOTE in str(f.data) for f in frames if f.type == 'toast')
    assert any(NOTE == ln['text'] for f in frames if f.type == 'log' for ln in f.data['lines'])


# --- validation ----------------------------------------------------------------

@pytest.mark.parametrize('object_id, params, problem', [
    ('row-public-3', {'note_when': ['first_meeting']}, 'note_when: first_meeting needs a talker'),
    ('row-public-3', {'note_when': ['visits_below 2']}, 'note_when: visits_below needs a talker'),
    ('row-public-3', {'note_when': ['completed_contract no-such-job']}, 'no-such-job'),
    ('row-public-3', {'note_when': 'completed_contract vesper-first-thing'}, 'note_when must be a list'),
    ('row-public-3', {'note': ''}, 'a note needs text on a terminal'),
    ('boundary-oldworks-main', {'note': NOTE}, 'a note needs text on a terminal'),
    ('row-public-3', {'unavailable_text': SHUTTER}, 'unavailable_text needs text and an unavailable_target'),
])
def test_the_new_params_are_validated(object_id, params, problem):
    content = load_content(ROOT/'src/karst41/content')
    zone = content.zones['sodium-row']
    meta = replace(zone.meta, objects=tuple(replace(obj, params={**obj.params, **params})
                                            if obj.id == object_id else obj for obj in zone.meta.objects))
    content.zones['sodium-row'] = replace(zone, meta=meta)
    found = [str(p) for p in validate(content)]
    assert any(problem in text for text in found), found


def test_the_shipped_content_validates():
    assert validate(load_content(ROOT/'src/karst41/content')) == []
