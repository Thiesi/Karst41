"""#316 batch 3a (newcomer run 7425671450, section 4): the legacy renderer's first-screen hint row.

At 80x24 the legacy renderer showed the generic key row cut at `I invento...`
on the opening's first screen, while the presentation renderer showed the
lesson. Legacy now chooses as the presentation renderer does: the lesson
leads, and otherwise whole help groups drop instead of the row being cut.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.door.model import Display
from tests.character_helpers import place
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer

CONTENT = load_content(Path(__file__).parents[2]/'src/karst41/content')
LESSON = 'Arrow keys walk. Follow the line on the floor.  ? help'


def hint_row(info, ticks: int, presentation: bool, *, clear: bool = False) -> str:
    game = HeadlessServer(CONTENT, character_state={})
    client = game.connect(width=80, height=24)
    game.step(ticks)
    if clear:
        # The bed now has an action. Keep the unoccupied floor case too.
        place(game, client, 'vatside-wake-hall', (4, 6))
    display = Display(replace(info, width=80, height=24), presentation=presentation)
    for frame in game.frames_for(client):
        display.receive(frame, 0)
    display.toast = None
    terminal = FakeTerminal(80, 24)
    terminal.write(display.render(0)[0])
    return terminal.screen_text().split('\n')[-2].strip('│║ ')


@pytest.mark.parametrize('presentation', [False, True], ids=['legacy', 'present'])
def test_the_first_screen_shows_the_lesson_in_both_renderers(info, presentation):
    assert hint_row(info, 1, presentation) == (
        'Arrow keys walk. Follow the line on the floor.  E inspect Gurney rail  ? help')
    assert hint_row(info, 1, presentation, clear=True) == LESSON


def test_both_drop_whole_groups_and_the_quiet_street_offers_exploration(info):
    assert hint_row(info, 200, False) == (
        'E inspect Gurney rail  ? help  Tab target  F fire  X weapon  1-5 quick')
    assert hint_row(info, 200, True) == (
        'E inspect Gurney rail  ? help  ↑↓←→ walk  , people  Q jobs  I kit  M map')
    legacy, present = hint_row(info, 200, False, clear=True), hint_row(info, 200, True, clear=True)
    assert '...' not in legacy and legacy.endswith('E interact')
    assert legacy == '? help  Tab target  F fire  X weapon  1-5 quick  V abilities  E interact'
    assert present == '? help  E interact  ↑↓←→ walk  , people  Q jobs  I kit  M map  P record'
