"""#337 presentation review (7285621471): two reachable defects, live.

1. Both tiles beside Solenne's counter, (59,20) and (59,21), are also next to
   Solenne at (60,20), so E opens her talk page first and her counter's menu
   was unreachable. Her talk page now offers "v Trade" (ref row-solenne), as
   Vesper's does, and buying Pink works from either tile.
2. Vesper's hand-over line used has_contract, which also counts a complete
   job. Check her live greeting at each step. The hatch changes her
   instructions, the pickup changes them again, and the hand-over
   at index 4 must stop every request and lead to pay.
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
# The exact wording of 0 through 3 is pinned in the companion content
# test. Check each of those same lines against the actual running job.
PARCEL = tuple(f'job-in-hand-{stage}' for stage in range(4))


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
    return evaluate(talker, runtime.facts(client.session, talker), Random(0)).id


def test_335_vesper_hands_over_until_the_parcel_is_delivered_then_stops(content):
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Parcel', 'node_name': '337'})
    create(game, client, card='none')
    owner, pid = game.core.contracts, client.session.player_id
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, client, 'sodium-tin-halo', (34, 9))
    assert vesper_line(game, client) == 'first-card'
    proposal = owner.propose(pid, owner.offer('vesper-first-thing', pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    job = next(j for j in owner.state.engine.instances.values() if j.template == 'vesper-first-thing')
    assert len(job.stages) == len(PARCEL)
    for stage, expected in enumerate(PARCEL):  # Check, release, collect and return.
        job.index = stage
        assert vesper_line(game, client) == expected, stage
    job.index, job.state = len(job.stages), 'complete'
    assert vesper_line(game, client) == 'paper-due'
    greeting = next(line for line in content.dialogue['vesper'].lines if line.id == 'paper-due')
    assert greeting.text == ("My parcel's in. See who's on the pay sheet? Work board. Turn it in there. "
                             "I want to show you what your name looks like in print.")
