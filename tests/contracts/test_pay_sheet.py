"""UI §11. From a question at the bar to one personal pay sheet."""

from dataclasses import replace

import pytest

from karst41.content.loader import ContentTree
from karst41.server.protocol import Frame
from tests.contracts.test_at_the_bar import press
from tests.presentation.test_crew_paper import JOBS, Table, tree
from tests.server.test_316_stumble_batch import beside_vesper


def at_desk(t: Table) -> None:
    t.key(t.one, 'b')
    beside_vesper(t.game, t.a)
    press(t, 'e')
    t.game.commit_commerce()
    t.game.step(3)
    assert t.one.id in t.game.core.dialogue.menus


def actions(t: Table) -> dict[str, str]:
    kind, body = t.owner.sim.external_views[t.one.id]
    assert kind == 'menu' and body['kind'] == 'talker'
    return {offer['key']: offer['label'] for offer in body['actions']}


@pytest.mark.parametrize('which', range(4))
@pytest.mark.parametrize('crew', [False, True])
def test_11_counter_and_board_show_the_same_offer(tree: ContentTree, which: int, crew: bool) -> None:
    t = Table(tree, which, crew)
    if crew:
        iid = t.start()
    else:
        t.key(t.one, 'a', 'y')
        assert t.game.commit_commerce()
        iid = next(i for i, job in t.owner.state.engine.instances.items() if job.state == 'active')
    t.complete(iid, t.pa, *([t.pb] if crew else []))
    at_desk(t)
    player = t.owner.game.players[t.pa]
    before = player.chits_hand, player.xp
    assert actions(t)['t'] == 'See my pay sheet'
    assert actions(t)['c'] == 'Work board'
    press(t, 'r')
    assert t.game.core.dialogue.menus[t.one.id].asked
    assert actions(t)['t'] == 'See my pay sheet'
    press(t, 't')
    assert not t.game.commit_commerce()
    panel = t.panels.menus[t.one.id]
    assert panel.confirmation == ('turn-in', iid, '')
    terms = t.board(t.one)['signature']
    assert bool(terms.get('crew')) == crew and terms['worker'] == player.name
    assert 'y turn in' in t.picture(t.one)
    t.key(t.one, 'escape')
    assert not panel.confirmation and not t.game.commit_commerce()
    assert before == (player.chits_hand, player.xp)
    t.key(t.one, 't')
    assert t.board(t.one)['signature'] == terms
    t.key(t.one, 'y')
    assert t.game.commit_commerce(error=True)
    assert before == (player.chits_hand, player.xp)
    assert 'receipt' not in t.board(t.one)
    at_desk(t)
    press(t, 't')
    t.key(t.one, 'y')
    assert 'receipt' not in t.board(t.one)
    assert t.game.commit_commerce()
    assert t.board(t.one)['receipt']['name'] == player.name
    assert t.pa in t.owner.state.engine.instances[iid].paid
    at_desk(t)
    assert 't' not in actions(t)
    press(t, 't')
    assert t.one.id not in t.panels.menus
    assert not t.game.commit_commerce()


@pytest.mark.parametrize('problem', ['in progress', 'no share', 'helper', 'withdrawn', 'other clerk',
                                      'two ready', 'other options', 'refusal', 'no free key', 'full page'])
def test_11_let_the_board_handle_every_other_case(tree: ContentTree, problem: str) -> None:
    t = Table(tree)
    if problem == 'helper':
        t.owner.state.engine.completed[t.pa].add(JOBS[0])
        # Only the worker on a first visit can propose this order.
        t.key(t.two, 'c')
        t.key(t.one, 'a')
        t.key(t.two, 's', 'y')
        assert t.game.commit_commerce()
        iid = next(i for i, job in t.owner.state.engine.instances.items() if job.state == 'active')
    else:
        iid = t.start()
    orders = t.owner.state.engine.instances
    job = orders[iid]
    if problem != 'in progress':
        t.complete(iid, t.pb, *([t.pa] if problem != 'no share' else []))
    if problem == 'withdrawn':
        job.withdrawn.add(t.pa)
    if problem == 'other clerk':
        job.giver = 'choir'
    if problem == 'two ready':
        orders['other'] = replace(job, id='other')
    if problem == 'other options':
        job.options = {'alternate': {'label': 'another choice'}}
    at_desk(t)
    runtime = t.game.core.dialogue
    talker = tree.dialogue['vesper']
    if problem == 'refusal':
        t.game.core.commerce.service_refusal = lambda *_: 'Come back another time.'
    if problem in ('no free key', 'full page'):
        regular = tuple(runtime.offers(t.one, talker))
        side = next(o for o in regular if o.kind == 'ask')
        extra = ('t',) if problem == 'no free key' else ('h', 'j', 'l', 'm')
        talker = replace(talker, offers=tuple(o for o in regular if o.hotkey != 't')
                         + tuple(replace(side, hotkey=k) for k in extra))
    available = runtime.offers(t.one, talker)
    assert any(o.hotkey == 'c' for o in available)
    assert not any(o.kind == 'contract' and o.hotkey == 't' for o in available)


def test_a_late_t_cannot_use_an_old_frame_or_a_departed_speaker(tree: ContentTree) -> None:
    t = Table(tree)
    iid = t.start()
    t.complete(iid, t.pa, t.pb)
    at_desk(t)
    assert 't' in actions(t)
    page = t.game.core.dialogue.menus[t.one.id]
    t.a.send(Frame('intent', {'name': 'menu_select', 'args': {'key': 't', 'row': ''},
                              'expected_revision': t.one.view_revision + 2, 'request_id': 'later'}))
    t.game.step(2)
    assert t.one.id not in t.panels.menus and t.game.core.dialogue.menus[t.one.id] is page
    speaker = t.game.core.world.actors[page.contact.target]
    speaker.x -= 6
    press(t, 't')
    assert t.one.id not in t.panels.menus and not t.game.commit_commerce()
