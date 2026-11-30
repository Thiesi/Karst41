"""#337 presentation review (7285621471): two reachable defects, live.

1. Both tiles beside Solenne's counter, (59,20) and (59,21), are also next to
   Solenne at (60,20), so E opens her talk page first and her counter's menu
   was unreachable. Her talk page now offers "v Trade" (ref row-solenne), as
   Vesper's does, and buying Pink works from either tile.
2. Vesper's hand-over line used has_contract, which also counts a complete
   job, so she kept asking for the parcel after it was handed over. It is now
   one copy per stage (contract_stage matches exactly), stages 0-3; completion
   sets the stage index to len(stages) (contracts/engine.py:432-434).
"""

from pathlib import Path
from random import Random

import pytest

from karst41.content.loader import load_content
from karst41.server.dialogue import evaluate
from tests.character_helpers import create, place
from tests.harness import HeadlessServer
from tests.test_dialogue_runtime import press
from tests.test_s48e_talker_reach import at, buy_one, talk, toasts

ROW, SOLENNE, SOLENNE_AT = 'sodium-row', 'npc-cast-solenne', (60, 20)
HAND_OVER = ('Terraces, Stairwell C. The parcel hatch sticks. Open it however you like and bring me my '
             'parcel, sweetheart.')


@pytest.fixture(scope='module')
def content():
    return load_content(Path(__file__).parents[1]/'src/karst41/content')


@pytest.mark.parametrize('tile', [(59, 20), (59, 21)])
def test_335_solennes_talk_page_trades_pink_from_both_tiles_beside_her_counter(content, tile):
    game, client, _ = at(content, ROW, SOLENNE, SOLENNE_AT, tile)
    talk(game, client)  # E reaches Solenne first: she stands beside the caller too.
    press(game, client, 'v')
    menu = game.core.commerce.menus.get(client.session.id)
    assert menu is not None and menu.kind == 'vendor' and menu.target == 'row-drug-dealer', toasts(game, client)
    assert game.core.commerce.vendor(client.session, menu.target)[0].id == 'row-solenne'
    assert buy_one(game, client) == 'drug_sable_pink'  # The cheaper of her two, 55 chits.


def vesper_line(game, client) -> str:
    runtime = game.core.dialogue
    talker = game.core.characters.content.dialogue['vesper']
    return evaluate(talker, runtime.facts(client.session, talker), Random(0)).text


def test_335_vesper_hands_over_until_the_parcel_is_delivered_then_stops(content):
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Parcel', 'node_name': '337'})
    create(game, client, card='none')
    owner, pid = game.core.contracts, client.session.player_id
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, client, 'sodium-tin-halo', (34, 9))
    proposal = owner.propose(pid, owner.offer('vesper-first-thing', pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    job = next(j for j in owner.state.engine.instances.values() if j.template == 'vesper-first-thing')
    for stage in range(len(job.stages)):  # Check, release, collect, carry back: the parcel still owed.
        job.index = stage
        assert vesper_line(game, client) == HAND_OVER, stage
    job.index, job.state = len(job.stages), 'complete'  # As the engine leaves it at the hand-over.
    assert vesper_line(game, client) != HAND_OVER  # Handed over, not yet turned in: no more asking.
