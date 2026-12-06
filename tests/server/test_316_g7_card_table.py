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


def test_g7_the_scene_bodies_dont_bark_at_its_caller_while_it_runs_and_do_after(monkeypatch):
    """Ruling (b): held for the seated caller only, and only while the scene
    runs; another caller beside them hears the barks as usual."""
    game, caller, _ = row()
    other = game.connect({'user_id': 2, 'handle': 'Ines', 'node_name': 'G7'})
    create(game, other, archetype=0, card='none', name='Ines')
    game.core.contracts.game.players[other.session.player_id].progress['wake_combat'] = 'skipped'
    game.commit_commerce()
    place(game, other, ROW, (51, 20))
    zone = game.core.world.zones[ROW]
    ambience = game.core.dialogue.ambience
    talker = game.core.characters.sim.world.content.dialogue['row-card-player']
    monkeypatch.setattr(ambience, 'admit', lambda session, tick: True)

    def barks_to(session) -> int:
        voice = ZoneVoice(Random(0), 0)
        voice.barks.choose = lambda node, tick, rng, **kw: node.barks[0] if node.id == talker.id else None
        avatars = game.core.characters.sim.avatars
        callers = [(s.session, avatars[s.session.user_id].actor) for s in (caller, other)]
        since = len(session.send_queue)
        ambience._barks(zone, voice, callers, game.core.clock.now_tick())
        return sum(1 for frame in list(session.send_queue)[since:] if frame.type == 'log'
                   for line in frame.data['lines'] if line['text'].endswith(talker.barks[0].text))

    game.frames_for(caller), game.frames_for(other)
    assert (barks_to(caller.session), barks_to(other.session)) == (2, 2)  # Before: both bodies reach both.
    press_e(game, caller)
    run(game, 1)
    assert caller.session.id in game.core.table_scenes.running
    assert (barks_to(caller.session), barks_to(other.session)) == (0, 2)  # During: held for the seated caller only.
    place(game, caller, ROW, away(game))
    run(game, 1)
    assert caller.session.id not in game.core.table_scenes.running
    assert (barks_to(caller.session), barks_to(other.session)) == (2, 2)  # After: they resume.
