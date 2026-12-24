"""Game §§9 and 13.4. One asks the questions, the other carries the parcel."""

import pytest

from karst41.content.loader import ContentTree
from karst41.server.protocol import Frame
from tests.character_helpers import place
from tests.presentation.test_crew_paper import JOBS, Table, tree
from tests.server.test_316_stumble_batch import beside_vesper


def test_crew_can_hear_about_the_envelope_without_hearing_the_words(tree: ContentTree) -> None:
    t = Table(tree, 1)
    iid = t.start()
    t.key(t.one, 'b')
    t.key(t.two, 'b')
    place(t.game, t.a, 'sodium-tin-halo', (34, 9))
    place(t.game, t.b, 'sodium-tin-halo', (35, 9))
    owner = t.owner
    for error in (True, False):
        stage = owner.state.engine.instances[iid].stages[0]
        owner.actions.perform(t.one, iid, stage.targets[0])
        with pytest.raises(ValueError, match="No change from that key"):
            owner.actions.perform(t.two, iid, stage.targets[0])
        assert not any('Guard the carrier' in d['text'] for d in t.two.log_ring)
        assert t.game.commit_commerce(error=error)
    reports = [d for d in t.two.log_ring if 'Guard the carrier' in d['text']]
    assert len(reports) == 1 and reports[0]['text'].startswith("Crew report: Vesper's envelope")
    assert stage.stage.speech and not any(stage.stage.speech in d['text'] for d in t.two.log_ring)
    assert owner.actions.carried(owner.game.players[t.pa], iid, 'story_vesper_envelope')
    assert not owner.actions.carried(owner.game.players[t.pb], iid, 'story_vesper_envelope')


def waiting(tree: ContentTree) -> tuple[Table, str]:
    t = Table(tree)
    iid = t.start()
    t.key(t.one, 'b')
    t.key(t.two, 'b')
    g, owner = t.game, t.owner
    place(g, t.b, 'terraces-blocks', (71, 25))
    for index in range(3):
        if index == 2:
            place(g, t.b, 'terraces-blocks', (72, 24))
        step = owner.state.engine.instances[iid].stages[index]
        owner.actions.perform(t.two, iid, step.targets[0])
        if index == 1:
            g.step(50)
        g.commit_commerce()
        assert owner.state.engine.instances[iid].index == index + 1
        report = step.stage.receipt_line
        assert report and any(line['text'] == 'Crew report: ' + report for line in t.one.log_ring)
        assert any(line['text'] == report for line in t.two.log_ring)
    place(g, t.b, 'sodium-tin-halo', (35, 11))
    g.step(33)
    g.commit_commerce()
    beside_vesper(g, t.a)
    for client in (t.a, t.b):
        g.frames_for(client)
    return t, iid


def press(t: Table, key: str, *, carrying: bool = False) -> None:
    client = t.b if carrying else t.a
    client.send(Frame('key', {'k': key, 't': 0}))
    t.game.step()


@pytest.mark.parametrize('reply', ['open', 'asked', 'failed', 'closed'])
def test_only_the_original_greeting_follows_a_successful_delivery(tree: ContentTree, reply: str) -> None:
    t, iid = waiting(tree)
    g = t.game
    menus = g.core.dialogue.menus
    press(t, 'e')
    g.commit_commerce()
    page = menus[t.one.id]
    assert 'carrying the parcel' in page.line
    if reply == 'asked':
        press(t, 'r')
        assert page.asked
    elif reply == 'closed':
        press(t, 'escape')
    before = page.line
    press(t, 'e', carrying=True)
    assert page.line == before
    assert g.commit_commerce(error=reply == 'failed')
    for _ in range(4):
        g.step()
        g.commit_commerce()
    assert (t.owner.state.engine.instances[iid].state == 'complete') == (reply != 'failed')
    assert (t.one.id in menus) == (reply != 'closed')
    if reply == 'open':
        assert "My parcel's in." in page.line
        assert sum(page.line in line['text'] for line in t.one.log_ring) == 1
        assert page.line in t.owner.game.players[t.pa].progress['heard_lines']['vesper']
    else:
        assert page.line == before
    assert not any('My parcel. That hatch' in l['text'] for l in t.one.log_ring)


@pytest.mark.parametrize('which', range(4))
@pytest.mark.parametrize('worker', ['paid', 'no-step', 'helper', 'asked'])
def test_the_giver_finishes_the_sentence_inside_the_same_conversation(
    tree: ContentTree, which: int, worker: str,
) -> None:
    t = Table(tree, which)
    if worker == 'helper':
        t.owner.state.engine.completed[t.pb].add(JOBS[which])
    iid = t.start()
    t.complete(iid, t.pa, *([t.pb] if worker != 'no-step' else []))
    t.key(t.two, 'b')
    g = t.game
    beside_vesper(g, t.b)
    press(t, 'e', carrying=True)
    g.commit_commerce()
    page = g.core.dialogue.menus[t.two.id]
    assert page.order == iid
    if worker == 'asked':
        press(t, 'r', carrying=True)
        assert page.asked and not page.order
    first = page.line
    for fail in (True, False):
        t.owner.claim(iid, t.pa)
        assert page.line == first
        assert g.commit_commerce(error=fail)
        g.step(3)
        if fail:
            assert page.line == first
    signing = tree.contracts[JOBS[which]].signing
    assert signing and signing.paid != signing.unpaid
    expected = first if worker == 'asked' else signing.paid if worker == 'paid' else signing.unpaid
    assert g.core.dialogue.menus[t.two.id] is page and page.line == expected
    assert sum(expected in record['text'] for record in t.two.log_ring) == 1
    assert not any(expected in record['text'] for record in t.one.log_ring)
    assert (t.pb in t.owner.state.engine.instances[iid].paid) == (worker in ('paid', 'asked'))
    assert t.two.id not in t.panels.menus and not page.order


def parallel_copies(tree: ContentTree) -> tuple[Table, str, str]:
    """One worker signs alone, then accepts the other's crew proposal."""
    t = Table(tree)
    t.key(t.one, 'a', 'y')
    assert t.game.commit_commerce()
    t.key(t.two, 'c')
    t.key(t.one, 'a')
    t.key(t.two, 's', 'y')
    assert t.game.commit_commerce()
    solo, crew = t.owner.state.engine.instances
    t.key(t.one, 'b')
    beside_vesper(t.game, t.a)
    return t, solo, crew


@pytest.mark.parametrize('reverse', [False, True])
@pytest.mark.parametrize('earned', ['solo', 'crew'])
def test_parallel_papers_never_mix_the_stage_wage_or_receipt(
    tree: ContentTree, reverse: bool, earned: str,
) -> None:
    t, solo, crew = parallel_copies(tree)
    engine = t.owner.state.engine
    if reverse:
        engine.instances = dict(reversed(engine.instances.items()))
    if earned == 'solo':
        t.complete(solo, t.pa)
        t.complete(crew, t.pb)  # No share here for the solo worker.
        order, claimant = solo, t.pa
    else:
        t.complete(crew, t.pa, t.pb)  # The solo paper is still at the latch.
        order, claimant = crew, t.pb
    press(t, 'e')
    t.game.commit_commerce()
    page = t.game.core.dialogue.menus[t.one.id]
    assert page.order == order
    assert "See who's on the pay sheet?" in page.line
    before = page.line
    for failed in (True, False):
        t.owner.claim(order, claimant)
        assert t.game.commit_commerce(error=failed)
        t.game.step(3)
        if failed:
            assert page.line == before and page.order == order
    assert page.line == tree.contracts[JOBS[0]].signing.paid and not page.order
    assert t.pa in t.owner.state.engine.instances[order].paid
    if earned == 'crew':
        t.complete(solo, t.pa)
    # Signing two papers never means collecting two wages.
    press(t, 'escape')
    press(t, 'e')
    t.game.commit_commerce()
    other = crew if order == solo else solo
    next_page = t.game.core.dialogue.menus[t.one.id]
    assert next_page.order == other and 'Nothing on your copy' in next_page.line
    t.owner.claim(other, t.pa)
    assert t.game.commit_commerce()
    t.game.step(3)
    assert t.pa not in t.owner.state.engine.instances[other].paid
    assert next_page.line == tree.contracts[JOBS[0]].signing.unpaid


def test_a_wage_on_another_copy_changes_the_open_quote_only_once(tree: ContentTree) -> None:
    t, solo, crew = parallel_copies(tree)
    t.complete(solo, t.pa)
    t.complete(crew, t.pa, t.pb)
    press(t, 'e')
    t.game.commit_commerce()
    page = t.game.core.dialogue.menus[t.one.id]
    assert page.order == solo and "See who's on the pay sheet?" in page.line
    before = page.line
    for failed in (True, False):
        t.owner.claim(crew, t.pb)
        assert t.game.commit_commerce(error=failed)
        t.game.step(3)
        if failed:
            assert page.line == before
    assert page.order == solo and 'Nothing on your copy' in page.line
    assert t.pa in t.owner.state.engine.instances[crew].paid
    t.owner.game.touch(t.pa)
    t.game.step(3)
    assert sum(page.line in record['text'] for record in t.one.log_ring) == 1


def test_a_second_delivery_cannot_steal_an_open_greeting(tree: ContentTree) -> None:
    t, solo, crew = parallel_copies(tree)
    press(t, 'e')
    t.game.commit_commerce()
    page = t.game.core.dialogue.menus[t.one.id]
    assert page.order == solo
    first = page.line
    t.complete(crew, t.pb)
    t.owner.game.touch(t.pa)
    t.game.step(3)
    assert page.order == solo and page.line == first
    t.owner.claim(crew, t.pb)
    assert t.game.commit_commerce()
    t.game.step(3)
    assert page.order == solo and page.line == first


@pytest.mark.parametrize('change', ['counter', 'speaker', 'attempt', 'key', 'delay', 'hit'])
def test_only_the_same_bound_handover_can_follow_an_introduction(tree: ContentTree, change: str) -> None:
    t, iid = waiting(tree)
    game = t.game
    writer = game.core.commerce
    job = t.owner.state.engine.instances[iid]
    if change == 'speaker':
        vesper = game.core.world.actors[t.owner.sim.street_body(t.one)['focus']['id']]
        place(game, t.b, vesper.zone, (vesper.x-1, vesper.y+1))
        game.step(2)
        assert t.owner.sim.street_body(t.two)['focus']['id'] == vesper.id
    item = next(i.id for i in writer.items.values() if i.owner == t.pb and i.mission == iid)
    press(t, 'e')
    assert writer.record_owner == t.pa
    press(t, 'e', carrying=True)
    assert writer.player_queued() == 1 and job.index == 3 and item in writer.items
    press(t, 'e', carrying=True)
    assert writer.player_queued() == 1
    if change == 'key':
        press(t, 'escape', carrying=True)
    elif change == 'hit':
        game.core.world.actors[t.pb].behaviour['hit_serial'] = 7
    elif change == 'attempt':
        job.stages[3].attempt += 1
    elif change == 'delay':
        game.step(11)
    assert game.commit_commerce()
    for _ in range(5):
        game.step()
        game.commit_commerce()
    delivered = change in ('counter', 'speaker')
    assert (t.owner.state.engine.instances[iid].index == 4) == delivered
    assert (item in writer.items) != delivered
    assert not writer.pending and not writer.player_queued()
    assert ('pay sheet' in game.core.dialogue.menus[t.one.id].line) == delivered
