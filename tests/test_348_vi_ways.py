"""#348: an objective's ways and a stage's cost name the caller's keys.

The engine named the J way "J" for every caller (contract_engine.py:226),
and the release-latch cost read "E: … J: …" (contracts.json:63). Under the
vi keymap jack-in is Ctrl-O (core.py:338, keymaps.json), so the row showed
"J loan terminal 3s", and at 132x50 the legacy row also kept "Ctrl-O jack in
…", because the #334 dedup compared against "J". The keys now come from the
caller's keymap through `hints.resolve_keys`, the lookup the lessons and the
journal use. The original renderer retains its main reference
(7a9cf307, #348 7303676547). On the illustrated street the objective
has its own line. Both actionable prices stay next to the caller's
keys, including on wide screens.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.door.doorinfo import DoorInfo
from karst41.door.layout import compute
from karst41.door.model import Display
from karst41.hints import keymap_named
from karst41.server.clock import TICK_HZ
from karst41.server.contracts.panels import Panel
from tests.character_helpers import create, place
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[1]
COST = 'manual 5 s, no fee. {J}: adjacent loan terminal, flip 3 s, trace 0. Both sheltered.'


@pytest.fixture(scope='module')
def content():
    tree = load_content(ROOT/'src/karst41/content')
    tree.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in tree.zones.items()}
    return tree


def at_the_latch(content, width, height, keymap):
    """Vesper's job at stage 1 (release-latch), the caller on the loan terminal's tile (71,25)."""
    game = HeadlessServer(content, character_state={})
    raw = {'user_id': 1, 'handle': 'Courier', 'node_name': 'S348'}
    caller = game.connect(raw, width=width, height=height)
    create(game, caller, archetype=0, card='none')
    caller.session.keymap_id = keymap
    owner, pid = game.core.contracts, caller.session.player_id
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, caller, 'sodium-tin-halo', (34, 9))
    proposal = owner.propose(pid, owner.offer('vesper-first-thing', pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    iid = next(iid for iid, j in owner.state.engine.instances.items() if j.template == 'vesper-first-thing')
    place(game, caller, 'terraces-blocks', (71, 25))
    owner.actions.perform(caller.session, iid, owner.state.engine.instances[iid].stages[0].targets[0])
    game.step(5)
    game.commit_commerce()
    assert owner.state.engine.instances[iid].index == 1
    return game, caller, raw, owner, iid


def hint_row(game, caller, raw, width, height, keymap, presentation) -> str:
    folder = Path('.')
    info = DoorInfo(folder/'door_info.json', folder, raw, width, height, '256', 3600)
    model, terminal = Display(info, presentation=presentation), FakeTerminal(width, height)
    # Read the actual bindings from this session before the full view.
    # Otherwise Q, I and the movement hints disappear from the test.
    welcome = next(frame for frame in game.frames_for(caller) if frame.type == 'welcome')
    model.receive(welcome, 0)
    model.selected_keymap = keymap
    caller.session.needs_full_view = True
    game.step()
    now = game.clock.now_tick()/TICK_HZ
    for frame in game.frames_for(caller):
        model.receive(frame, now)
    model.update(now, now)
    out, _ = model.render(now)
    terminal.write(out)
    if presentation:
        text = terminal.screen_text()
        assert 'Release the parcel' in text or 'Release the' in text and 'parcel hatch' in text
    return terminal.screen_text().splitlines()[compute(width, height).hint.y][1:-1].rstrip()


ROWS = {
    # Arrows. Both presentations keep the original two prices.
    (80, 24, 'arrows', False): 'Next: Release the parcel hatch  E by hand 5s  J loan terminal 3s  ? help',
    (80, 24, 'arrows', True): 'E by hand 5s  J loan terminal 3s  F9 services  Q jobs  ? help  M W places',
    (132, 50, 'arrows', False): ('Next: Release the parcel hatch  E by hand 5s  J loan terminal 3s  ? help  Q jobs  '
                                 'F8 relays  F9 services'),
    (132, 50, 'arrows', True): 'E by hand 5s  J loan terminal 3s  F9 services  Q jobs  ? help  M W places  I kit',
    # Vi: the J way is Ctrl-O, and the 132x50 legacy row no longer repeats the jack-in key.
    (80, 24, 'vi', False): 'Next: Release the parcel hatch  E by hand 5s  Ctrl-O loan terminal 3s  ? help',
    (80, 24, 'vi', True): 'E by hand 5s  Ctrl-O loan terminal 3s  F9 services  q jobs  ? help  M W places',
    (132, 50, 'vi', False): ('Next: Release the parcel hatch  E by hand 5s  Ctrl-O loan terminal 3s  ? help  Q jobs  '
                             'F8 relays  F9 services'),
    (132, 50, 'vi', True): 'E by hand 5s  Ctrl-O loan terminal 3s  F9 services  q jobs  ? help  M W places  i kit',
}


@pytest.mark.parametrize('width, height, keymap, presentation', list(ROWS))
def test_the_hint_row_names_the_callers_keys(content, width, height, keymap, presentation):
    game, caller, raw, owner, iid = at_the_latch(content, width, height, keymap)
    row = hint_row(game, caller, raw, width, height, keymap, presentation)
    assert row == ROWS[(width, height, keymap, presentation)], row
    if keymap == 'vi':
        assert ' J ' not in row+' '  # Never a J under vi.


@pytest.mark.parametrize('keymap, e, j', [('arrows', 'E', 'J'), ('vi', 'E', 'Ctrl-O')])
def test_the_ways_and_the_objective_cost_carry_the_callers_keys(content, keymap, e, j):
    game, caller, raw, owner, iid = at_the_latch(content, 80, 24, keymap)
    caller.session.needs_full_view = True
    game.step()
    objective = game.core.characters.sim.views[caller.session.id].previous['body']['objective']
    assert [(w['key'], w['label']) for w in objective['approach']] == [(e, 'by hand'), (j, 'loan terminal')]
    assert objective['cost'] == f'5s {e}: '+COST.format(J=j)


@pytest.mark.parametrize('keymap, e, j', [('arrows', 'E', 'J'), ('vi', 'E', 'Ctrl-O')])
def test_the_jobs_detail_action_line_carries_the_callers_keys(content, keymap, e, j):
    game, caller, raw, owner, iid = at_the_latch(content, 80, 24, keymap)
    lines = owner.panels.card(caller.session, Panel(game.clock.now_tick()), iid)[0]
    assert f'Action: 5 s; {e}: '+COST.format(J=j) in lines, lines


def test_an_unknown_keymap_id_reads_as_the_default(content):
    # A session's keymap id names one of keymaps.json's tables; anything else
    # reads as the default it starts with, never as raw action names.
    assert keymap_named(content.keymaps, 'no-such-map').id == 'arrows'
    assert keymap_named(content.keymaps, 'vi').id == 'vi'
