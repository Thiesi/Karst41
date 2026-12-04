"""#368: the 132x50 NOW section keeps every word of the turn-in label.

The presentation lead's play-through (7398910206) found the presentation
renderer's NOW section at 132x50 reading "return to the Tin / Halo or
Vesper's", with "board" dropped by the 2-row whole-word wrap
(`door/chrome.py` `objective_rows`). The technical lead's ruling
(7398925861), to the presentation lead's design: when 2 rows would drop a
word, the label gets a third row. Labels that fit in 2 rows are unchanged.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.door.cells import CellBuffer, display_width
from karst41.door.chrome import objective_rows
from karst41.door.palette import Palette
from karst41.door.present import zone as drawing
from karst41.door.present.paint import Paint
from karst41.layout import compute
from tests.character_helpers import create, place
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
CONTENT = load_content(ROOT/'src/karst41/content')
TURN_IN = "return to the Tin Halo or Vesper's board"


def turnin_body(zone: str, tile: tuple[int, int]) -> dict:
    """A 132x50 zone view for a player holding one completed Tin Halo job."""
    content = deepcopy(CONTENT)
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    game = HeadlessServer(content, character_state={})
    caller = game.connect(width=132, height=50)
    create(game, caller, archetype=0, card='none')
    owner, pid = game.core.contracts, caller.session.player_id
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, caller, 'sodium-tin-halo', (10, 14))
    game.step(3)
    engine = owner.state.engine
    proposal = owner.propose(pid, engine.offer(engine.templates['vesper-local-hack'], 'o-368-now', owner.now()+3600), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    [instance] = owner.state.engine.instances.values()
    instance.index, instance.state = len(instance.stages), 'complete'  # Its stages taken as done.
    instance.contributions.add(pid)
    place(game, caller, zone, tile)
    game.step(2)
    body = deepcopy(game.core.characters.sim.views[caller.session.id].previous['body'])
    assert body['objective']['next_action'] == TURN_IN
    return body


def now_rows(body: dict) -> list[str]:
    """The presentation renderer's side-panel rows from NOW to the next section."""
    layout = compute(132, 50)
    buffer = CellBuffer(132, 50)
    drawing.render(buffer, body, layout, Paint(Palette(asdict(CONTENT.palette), 'truecolor')))
    side = layout.side
    rows = [''.join(buffer.cells[y][x].glyph for x in range(side.x, side.right)).strip()
            for y in range(side.y, side.bottom)]
    start = next(i for i, text in enumerate(rows) if 'NOW' in text and text.startswith('─'))
    end = next(i for i in range(start+1, len(rows)) if rows[i].startswith('─'))
    return rows[start+1:end]


@pytest.mark.parametrize('where', [('sodium-tin-halo', (10, 14)), ('vatside-clinics', (17, 9))],
                         ids=['tin-halo', 'clinics'])
def test_368_the_132x50_now_section_keeps_the_whole_turn_in_label(where):
    rows = now_rows(turnin_body(*where))
    words = ' '.join(rows).split(' ')
    label = TURN_IN.split(' ')
    assert any(words[i:i+len(label)] == label for i in range(len(words))), rows


def test_368_a_label_that_two_rows_would_cut_gets_a_third_and_two_row_labels_are_unchanged():
    width = compute(132, 50).side.width - 1
    three = [text for text, part in objective_rows({'next_action': TURN_IN}, width) if part == 'label']
    assert ' '.join(three) == TURN_IN and len(three) == 3
    assert all(display_width(text) <= width for text in three)
    two = [text for text, part in objective_rows({'next_action': 'Inspect the selected notice seals'}, width)
           if part == 'label']
    assert two == ['Inspect the selected', 'notice seals']
