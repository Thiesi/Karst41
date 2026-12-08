"""#316 G7: the card court scene (technical lead's build notes 7465742567,
addendum 7465782970, rulings 7466074449; presentation lead's spacing and
look 7466048863).

Owner-approved texts (creative lead's 7426637601, approved 7426667659 (1)),
copied byte-exact.
"""

from __future__ import annotations

from datetime import timedelta
from math import ceil
from pathlib import Path
from random import Random
import zlib

import pytest

from karst41.content.loader import load_content
from karst41.content.validate import validate
from karst41.pace import pace_seconds
from karst41.server.ambience import ZoneVoice
from karst41.server.clock import TICK_HZ
from karst41.server.protocol import Frame
from karst41.server.table_scene import KEY
from tests.character_helpers import act, create, place
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
ROW, TABLE, TILE = 'sodium-row', 'row-card-table', (52, 19)
PLAYER = 'npc-row-card-player'
FIRST_JOB = 'vesper-first-thing'
OPENING = 'You pull up a crate. Nobody deals you in. Nobody tells you to leave.'
CLOSING = 'The hand ends. Nobody says who won.'
REFUSAL = 'Not at this table. Not tonight.'
CURFEW = ["Stair's shut.", "Wardens'll open it when they're bored.", "They're never bored.", 'Then we play till they are.']
SURGE = ['Choir lot are smiling.', "Don't play a Cantor tonight.", 'I never play a Cantor.', "That's why you're still here."]
FIRST = ['New face at the Halo tonight.', "There's always a new face at the Halo.", 'This one came back.', 'Huh. Then they can watch.']
DEFAULTS = [["Ration count's off again at the Long Shift.", 'Off by how much?', 'Same as last week.', "Then it's not off. It's the count."],
            ['Spare Parts lot were up late on the wire.', "They're always up late on the wire.", 'Said the Old Works end was loud.',
             'Old Works is always loud. Your bet.'],
            ['Somebody tried to pay Vesper with an expired Halvard pass.', "What'd she do?", 'Took it. Charged double.',
             "That's not a rule. That's Vesper."]]
ROTATION = ['ration-count', 'late-wire', 'expired-pass']


@pytest.fixture(scope='module')
def content():
    return load_content(ROOT/'src/karst41/content')


def table(content):
    return next(obj for obj in content.zones[ROW].meta.objects if obj.id == TABLE)


# --- the texts, word for word, in their carrier ---------------------------------

def test_g7_the_scene_carries_the_approved_texts_in_order(content):
    scene = table(content).params['scene']
    assert (scene['by'], scene['opening'], scene['closing'], scene['refusal']) == (PLAYER, OPENING, CLOSING, REFUSAL)
    assert [(e['id'], e['when'], bool(e.get('once')), e['lines']) for e in scene['picks']] == [
        ('curfew', ['event_active curfew'], False, CURFEW),
        ('choir-surge', ['event_active choir-surge'], False, SURGE),
        ('first-job', ['completed_contract vesper-first-thing'], True, FIRST)]
    assert [(e['id'], e['lines']) for e in scene['rotation']] == list(zip(ROTATION, DEFAULTS))
    assert table(content).params['inspect_verb'] == 'sit at'  # Ruling (c), pending the owner.


def test_g7_the_validator_checks_the_scene(content):
    from dataclasses import replace
    def with_scene(**changes):
        obj = table(content)
        scene = {**obj.params['scene'], **changes}
        objs = tuple(replace(o, params={**o.params, 'scene': scene}) if o.id == TABLE else o
                     for o in content.zones[ROW].meta.objects)
        zone = content.zones[ROW]
        return replace(content, zones={**content.zones, ROW: replace(zone, meta=replace(zone.meta, objects=objs))})
    assert not validate(content)
    rotation = table(content).params['scene']['rotation']
    assert any('scene by' in str(e) for e in validate(with_scene(by='npc-nobody')))
    assert any('scene closing is one line' in str(e) for e in validate(with_scene(closing='Two\nlines.')))
    assert any('four one-line lines' in str(e) for e in validate(with_scene(rotation=[{**rotation[0], 'lines': ['One.']}])))
    assert any('rotation entries carry no conditions' in str(e)
               for e in validate(with_scene(rotation=[{**rotation[0], 'when': ['marked']}])))
    assert any('needs a talker' in str(e) for e in validate(with_scene(picks=[{'id': 'x', 'when': ['visits_below 1'], 'lines': FIRST}])))


# --- in play ---------------------------------------------------------------------

def row(done: bool = False, *, players: int = 2):
    content = load_content(ROOT/'src/karst41/content')
    game = HeadlessServer(content, character_state={})
    caller = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'G7'})
    create(game, caller, archetype=0, card='none', name='Noor')
    pid = caller.session.player_id
    game.core.contracts.game.players[pid].progress['wake_combat'] = 'skipped'
    if done:
        game.core.contracts.state.engine.completed.setdefault(pid, set()).add(FIRST_JOB)
    game.commit_commerce()
    place(game, caller, ROW, (52, 20))
    game.step(20)
    zone = game.core.world.zones[ROW]
    bodies = sorted((a for a in zone.actors.values() if a.behaviour.get('template') == PLAYER), key=lambda a: a.id)
    assert len(bodies) == 2
    for body in bodies[players:]:
        zone.remove(body.id) if hasattr(zone, 'remove') else zone.actors.pop(body.id)
    return game, caller, pid


def seat(game, caller) -> None:
    place(game, caller, ROW, (52, 20))


def away(game) -> tuple[int, int]:
    """A free tile two steps from the table."""
    zone = game.core.world.zones[ROW]
    taken = {a.position for a in zone.actors.values()}
    return next((x, y) for y in range(TILE[1]-2, TILE[1]+3) for x in range(TILE[0]-2, TILE[0]+3)
                if max(abs(x-TILE[0]), abs(y-TILE[1])) == 2 and zone.passable((x, y)) and (x, y) not in taken)


def spoken(game, monkeypatch) -> list[tuple[int, str, str | None]]:
    """(tick, text, speaking actor id) for every scene line, recorded at the source."""
    record: list[tuple[int, str, str | None]] = []
    sim = game.core.characters.sim
    speak, log = sim.speak, sim.log
    def speak_(session, actor, text, **kw):
        record.append((game.core.clock.now_tick(), text, actor.id))
        return speak(session, actor, text, **kw)
    def log_(session, text, **kw):
        record.append((game.core.clock.now_tick(), text, None))
        return log(session, text, **kw)
    monkeypatch.setattr(sim, 'speak', speak_)
    monkeypatch.setattr(sim, 'log', log_)
    return record


def press_e(game, caller) -> None:
    act(game, caller, Frame('key', {'k': 'e', 't': 0}))


def run(game, seconds: float) -> None:
    for _ in range(ceil(seconds * TICK_HZ)):
        game.step()
        game.commit_commerce()


SCENE_TICKS = sum(ceil(pace_seconds(t) * TICK_HZ) for t in [OPENING, *DEFAULTS[0]]) + 20


def scene_lines(record, texts) -> list[tuple[int, str, str | None]]:
    return [entry for entry in record if entry[1] in texts]


def test_g7_e_plays_opening_four_alternating_lines_and_closing_one_reading_time_apart(monkeypatch):
    game, caller, pid = row()
    record = spoken(game, monkeypatch)
    start = game.core.clock.now_tick()
    press_e(game, caller)
    run(game, SCENE_TICKS / TICK_HZ + 2)
    index = zlib.crc32(pid.encode('utf-8')) % 3
    texts = [OPENING, *DEFAULTS[index], CLOSING]
    got = scene_lines(record, set(texts))
    assert [text for _, text, _ in got] == texts
    assert got[0][2] is None and got[-1][2] is None  # Narration.
    a, b = got[1][2], got[2][2]
    assert a and b and a != b and [who for _, _, who in got[1:5]] == [a, b, a, b]
    for (tick, text, _), (later, _, _) in zip(got, got[1:]):
        assert later - tick == ceil(pace_seconds(text) * TICK_HZ), (text, later - tick)
    assert got[0][0] - start <= 1  # The opening comes at once.
    logged = [ln for ln in caller.session.log_ring if ln['text'] in (OPENING, CLOSING)]
    assert [ln['kind'] for ln in logged] == ['place', 'place']
    speech = [ln for ln in caller.session.log_ring if ln['text'].endswith(DEFAULTS[index][0])]
    assert speech and speech[0]['kind'] == 'speech' and speech[0]['channel'] == 'zone'
    assert caller.session.id not in game.core.table_scenes.running


def test_g7_the_focus_reads_sit_at_row_card_table():
    game, caller, _ = row()
    avatar = game.core.characters.sim.avatars[caller.session.user_id]
    focus = game.core.characters.sim.interaction_target(avatar).focus
    assert (focus.verb, focus.label) == ('sit at', 'Row card table')


def test_g7_a_marked_caller_gets_the_refusal_from_a_card_player_and_no_scene(monkeypatch):
    game, caller, pid = row(done=True)
    player = game.core.characters.players[pid]
    player.marked_until = (game.clock.now_utc() + timedelta(minutes=15)).isoformat()
    record = spoken(game, monkeypatch)
    press_e(game, caller)
    run(game, 30)
    lines = [(text, who) for _, text, who in record if text in (REFUSAL, OPENING, CLOSING) or any(
        text in scene for scene in (CURFEW, SURGE, FIRST, *DEFAULTS))]
    assert len(lines) == 1 and lines[0][0] == REFUSAL and lines[0][1] is not None
    assert caller.session.id not in game.core.table_scenes.running


def events(game, *active: str) -> None:
    contracts = game.core.contracts
    old = contracts.event_active
    contracts.event_active = lambda eid: eid in active or old(eid)


@pytest.mark.parametrize('active, done, expected', [
    (('curfew', 'choir-surge'), True, CURFEW),
    (('choir-surge',), True, SURGE),
    ((), True, FIRST),
])
def test_g7_curfew_then_surge_then_the_first_job_are_picked_in_order(monkeypatch, active, done, expected):
    game, caller, _ = row(done=done)
    events(game, *active)
    record = spoken(game, monkeypatch)
    press_e(game, caller)
    run(game, 40)
    assert [text for _, text, _ in scene_lines(record, {OPENING, CLOSING, *expected})] == [OPENING, *expected, CLOSING]


def test_g7_the_first_job_scene_plays_until_heard_then_the_rotation_cycles_per_character(monkeypatch):
    game, caller, pid = row(done=True)
    record = spoken(game, monkeypatch)
    plays = []
    for _ in range(5):
        before = len(record)
        press_e(game, caller)
        run(game, 40)
        said = [text for _, text, who in record[before:] if who is not None]
        plays.append(next((name for name, lines in [('first-job', FIRST), *zip(ROTATION, DEFAULTS)] if said and said[0] == lines[0]), None))
    start = zlib.crc32(pid.encode('utf-8')) % 3
    assert plays == ['first-job', *[ROTATION[(start + i) % 3] for i in range(4)]]
    player = game.core.characters.players[pid]
    kept = player.progress[KEY][f'{ROW}:{TABLE}']
    assert kept == {'heard': ['first-job'], 'next': (start + 4) % 3}
    assert player.record()['progress'][KEY] == {f'{ROW}:{TABLE}': kept}  # Saved with the character.


def test_g7_walking_away_ends_the_scene_at_once_and_drops_the_rest_and_the_closing(monkeypatch):
    game, caller, pid = row()
    record = spoken(game, monkeypatch)
    press_e(game, caller)
    index = zlib.crc32(pid.encode('utf-8')) % 3
    first_gap = ceil(pace_seconds(OPENING) * TICK_HZ)
    run(game, (first_gap + 2) / TICK_HZ)  # The opening and line A are said.
    place(game, caller, ROW, away(game))  # Two tiles from the table.
    run(game, 40)
    said = [text for _, text, _ in scene_lines(record, {OPENING, CLOSING, *DEFAULTS[index]})]
    assert said == [OPENING, DEFAULTS[index][0]]
    assert CLOSING not in said
    assert caller.session.id not in game.core.table_scenes.running


def test_g7_one_step_aside_keeps_the_scene(monkeypatch):
    game, caller, pid = row()
    record = spoken(game, monkeypatch)
    press_e(game, caller)
    run(game, 1)
    place(game, caller, ROW, (53, 20))  # Still beside the table.
    run(game, 40)
    index = zlib.crc32(pid.encode('utf-8')) % 3
    assert [text for _, text, _ in scene_lines(record, {OPENING, CLOSING, *DEFAULTS[index]})][-1] == CLOSING


@pytest.mark.parametrize('kind', ['danger', 'combat'])
def test_g7_a_danger_or_combat_line_ends_the_scene_and_drops_the_closing(monkeypatch, kind):
    game, caller, pid = row()
    record = spoken(game, monkeypatch)
    press_e(game, caller)
    run(game, 1)
    game.core.characters.sim.log(caller.session, 'G7 test alarm.', kind=kind)
    run(game, 40)
    index = zlib.crc32(pid.encode('utf-8')) % 3
    said = [text for _, text, _ in scene_lines(record, {OPENING, CLOSING, *DEFAULTS[index]})]
    assert said == [OPENING]


def test_g7_a_scene_body_going_down_ends_the_scene(monkeypatch):
    """A body knocked down or killed mid-scene ends it, and the rest is dropped."""
    game, caller, pid = row()
    record = spoken(game, monkeypatch)
    press_e(game, caller)
    run(game, 1)
    body = next(iter(game.core.table_scenes.running[caller.session.id].bodies))
    game.core.world.zones[ROW].actors[body].stance = 'down'
    run(game, 40)
    index = zlib.crc32(pid.encode('utf-8')) % 3
    assert [text for _, text, _ in scene_lines(record, {OPENING, CLOSING, *DEFAULTS[index]})] == [OPENING]


def test_g7_e_during_a_scene_does_nothing(monkeypatch):
    game, caller, pid = row()
    record = spoken(game, monkeypatch)
    press_e(game, caller)
    run(game, 2)
    running = game.core.table_scenes.running[caller.session.id]
    state = (running.at, running.due)
    since = len(caller.session.log_ring)
    press_e(game, caller)
    game.step()
    assert (running.at, running.due) == state
    assert [ln['text'] for ln in list(caller.session.log_ring)[since:]] == []
    run(game, 40)
    index = zlib.crc32(pid.encode('utf-8')) % 3
    assert [text for _, text, _ in scene_lines(record, {OPENING, CLOSING, *DEFAULTS[index]})] == [OPENING, *DEFAULTS[index], CLOSING]


@pytest.mark.parametrize('players', [0, 1])
def test_g7_without_both_card_players_e_logs_the_tables_name_as_today(players):
    game, caller, _ = row(players=players)
    since = len(caller.session.log_ring)
    press_e(game, caller)
    run(game, 1)
    assert [ln['text'] for ln in list(caller.session.log_ring)[since:] if ln['kind'] != 'speech'] == ['Row card table']
    assert caller.session.id not in game.core.table_scenes.running


def second_caller(game, tile):
    other = game.connect({'user_id': 2, 'handle': 'Ines', 'node_name': 'G7'})
    create(game, other, archetype=0, card='none', name='Ines')
    game.core.contracts.game.players[other.session.player_id].progress['wake_combat'] = 'skipped'
    game.commit_commerce()
    place(game, other, ROW, tile)
    return other


def test_g7_p8_skips_the_seated_caller_for_barks_and_ambience_and_spends_nothing():
    """Technical lead on #382 (after the creative lead's 7467751651): while a
    scene runs, the P8 emitter skips that caller, for every source; another
    caller is unaffected, and nothing is chosen or spent for the skipped one."""
    game, caller, _ = row()
    other = second_caller(game, (51, 20))
    zone = game.core.world.zones[ROW]
    ambience = game.core.dialogue.ambience
    talker = game.core.characters.sim.world.content.dialogue['row-card-player']
    chosen = []

    def emit(*sessions) -> tuple[dict[str, int], int, int]:
        """One P8 stride over `sessions`: (per session, bark and ambient lines got), barks chosen, ambient_due."""
        voice = ZoneVoice(Random(0), 0)
        def choose(node, tick, rng, **kw):
            chosen.append(node.id)
            return node.barks[0] if node.id == talker.id else None
        voice.barks.choose = choose
        ambience.zones[ROW] = voice
        for client in (caller, other):
            client.session.voice_tick = None
        chosen.clear()
        before = {c.session.id: len(c.session.send_queue) for c in sessions}
        tick = (game.core.clock.now_tick() // TICK_HZ + 1) * TICK_HZ
        ambience.tick(tick, [c.session for c in sessions], lambda session: True)
        got = {c.session.id: sum(1 for frame in list(c.session.send_queue)[before[c.session.id]:] if frame.type == 'log'
                                 for line in frame.data['lines'] if line['kind'] in ('speech', 'ambient'))
               for c in sessions}
        return got, len(chosen), voice.ambient_due

    game.frames_for(caller), game.frames_for(other)
    got, picks, _ = emit(caller)
    assert got[caller.session.id] == 1 and picks  # Before: a line reaches the seated caller.
    press_e(game, caller)
    run(game, 1)
    assert caller.session.id in game.core.table_scenes.running
    got, picks, due = emit(caller)
    assert got == {caller.session.id: 0} and picks == 0 and due == 0  # Alone: nothing chosen, nothing spent.
    got, picks, _ = emit(caller, other)
    assert got[caller.session.id] == 0 and got[other.session.id] >= 1  # The other caller still hears.
    assert ambience.admit(caller.session, game.core.clock.now_tick()) is False
    assert caller.session.voice_tick is None  # The budget isn't spent on a skipped caller.
    place(game, caller, ROW, away(game))
    run(game, 1)
    assert caller.session.id not in game.core.table_scenes.running
    got, _, _ = emit(caller)
    assert got[caller.session.id] == 1  # After: P8 reaches them again.


W24 = 'They deal the same way every night. I like that.'  # walls.json, region (51,18,3,3): the card table.


def test_g7_a_wall_line_due_at_the_table_waits_unfired_for_the_scene_and_a_second_caller_hears_it():
    game, caller, pid = row()
    player = game.core.characters.players[pid]
    player.progress['walls'] = sorted({*player.progress.get('walls', ()), 'w14'})  # Arrival line spent already.
    press_e(game, caller)
    start = len(caller.session.log_ring)
    other = second_caller(game, (53, 20))  # In the same region, not seated.
    game.core.characters.players[other.session.player_id].progress['walls'] = ['w14']  # Same start as the caller.
    while caller.session.id in game.core.table_scenes.running:
        for _ in range(TICK_HZ):
            game.step()
            game.commit_commerce()
            if caller.session.id not in game.core.table_scenes.running:
                break
    assert 'w24' not in player.progress.get('walls', ())  # First contact still pending at the closing.
    assert W24 in [ln['text'] for ln in other.session.log_ring]  # The second caller heard it during the scene.
    run(game, 25)
    lines = list(caller.session.log_ring)[start:]
    texts = [ln['text'] for ln in lines]
    closing = texts.index(CLOSING)
    assert not any(ln['kind'] == 'ambient' for ln in lines[:closing])  # Nothing from P8 inside the scene.
    assert W24 in texts[closing+1:]  # Heard after it, unspent.
    assert 'w24' in player.progress['walls']


def test_g7_the_table_offers_no_e_hint_while_its_scene_plays_and_e_still_does_nothing():
    game, caller, _ = row()
    sim = game.core.characters.sim
    avatar = sim.avatars[caller.session.user_id]
    other = second_caller(game, (51, 20))
    press_e(game, caller)
    run(game, 1)
    running = game.core.table_scenes.running[caller.session.id]
    choice = sim.interaction_target(avatar)
    assert choice.focus is None and choice.value.spec.id == TABLE  # No hint; E still lands on the table.
    other_focus = sim.interaction_target(sim.avatars[other.session.user_id]).focus
    assert (other_focus.verb, other_focus.label) == ('sit at', 'Row card table')  # Only for the seated caller.
    state = (running.at, running.due)
    press_e(game, caller)
    game.step()
    assert (running.at, running.due) == state
    place(game, caller, ROW, away(game))
    run(game, 1)
    seat(game, caller)
    assert sim.interaction_target(avatar).focus.verb == 'sit at'  # Back after the scene.


def rotation_played(record, before: int) -> str | None:
    said = [text for _, text, who in record[before:] if who is not None]
    return next((name for name, lines in zip(ROTATION, DEFAULTS) if said and said[0] == lines[0]), None)


def test_383_a_scene_broken_before_the_first_card_line_keeps_its_rotation_place(monkeypatch):
    """#383 item 1 (review 7488770375): the rotation advanced when the scene
    was picked, so a scene broken in its first second was skipped for good.
    It now advances once the first card player's line is said."""
    game, caller, pid = row()
    record = spoken(game, monkeypatch)
    start = zlib.crc32(pid.encode('utf-8')) % 3
    key = f'{ROW}:{TABLE}'
    player = game.core.characters.players[pid]
    press_e(game, caller)
    run(game, 1)  # Only the opening is said.
    game.core.characters.sim.log(caller.session, 'G7 test alarm.', kind='danger')
    run(game, 2)
    assert caller.session.id not in game.core.table_scenes.running
    assert player.progress.get(KEY, {}).get(key, {}).get('next') is None  # Not advanced.
    before = len(record)
    press_e(game, caller)
    run(game, 40)
    assert rotation_played(record, before) == ROTATION[start]  # The same scene, now heard through.
    assert player.progress[KEY][key]['next'] == (start + 1) % 3
    # Broken after the first card line: that scene counts, and the next E plays the following one.
    before = len(record)
    press_e(game, caller)
    first_gap = ceil(pace_seconds(OPENING) * TICK_HZ)
    run(game, (first_gap + 2) / TICK_HZ)  # The opening and line A are said.
    assert rotation_played(record, before) == ROTATION[(start + 1) % 3]
    place(game, caller, ROW, away(game))
    run(game, 2)
    assert player.progress[KEY][key]['next'] == (start + 2) % 3
