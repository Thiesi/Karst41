"""#367 (#316 step 5): the Row 3 note is whole on the first frame at 80x24.

The presentation lead's play-through (7392136051) found the note pushed out
of the 3-row log in the same tick by the jack-in's own lines. The technical
lead's ruling (7392164854): the note is the last line the jack-in writes,
after "You enter … resolves.", still once, log-only and never blocking.
The case is a character whose first Row 3 jack-in comes after the first job,
which is also their first jack-in, so the ritual and the wall line come too.
"""

from __future__ import annotations

from dataclasses import asdict, replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.door.model import Display
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
NOTE_ROWS = ("If you're reading this on the Row, you're one street short, kid.",
             "keeps leaving me on terminals. I don't mind. Gets me out. //99")


def first_frame(info, width: int, height: int, presentation: bool) -> str:
    content = load_content(ROOT/'src/karst41/content')
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    game = HeadlessServer(content, character_state={})
    caller = game.connect(width=width, height=height)
    create(game, caller, archetype=0, card='none', name='Noor')
    game.frames_for(caller)  # The creation screens are not part of this frame.
    pid = caller.session.player_id
    game.core.contracts.game.players[pid].progress['wake_combat'] = 'skipped'
    game.core.contracts.state.engine.completed.setdefault(pid, set()).add('vesper-first-thing')
    game.commit_commerce()
    place(game, caller, 'sodium-row', (84, 3))
    game.commit_commerce()
    display = Display(replace(info, width=width, height=height, color_depth='256'), presentation=presentation)
    display.receive(Frame('welcome', {'keymap': asdict(content.keymaps), 'palette': asdict(content.palette)}), 0)
    for frame in game.frames_for(caller):
        display.receive(frame, 0)
    act(game, caller, Frame('key', {'k': 'j', 't': 0}))
    game.step(1)  # The tick that carries the jack-in's lines and the first visit's XP.
    game.commit_commerce()
    assert pid in game.core.lattice.presences
    for frame in game.frames_for(caller):
        display.receive(frame, 1)
    display.toast = None
    terminal = FakeTerminal(width, height)
    terminal.write(display.render(1)[0])
    return terminal.screen_text()


@pytest.mark.parametrize('presentation', [True, False], ids=['presentation', 'classic'])
def test_the_note_is_whole_on_the_first_frame_at_80x24(info, presentation):
    screen = first_frame(info, 80, 24, presentation)
    assert all(row in screen for row in NOTE_ROWS), screen
