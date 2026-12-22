"""UI 11 and game 7.5, 9.1. One desk, five slips and a public notice."""

from dataclasses import replace

from karst41.content.loader import ContentTree
from karst41.server.contracts.postings import itinerary
from tests.character_helpers import place
from tests.presentation.test_crew_paper import Table, tree


def counter(tree: ContentTree) -> Table:
    t = Table(tree)
    t.key(t.one, 'b')
    place(t.game, t.a, 'vatside-clinics', (17, 7))
    t.game.step(4)
    t.game.commit_commerce()
    t.key(t.one, 'e')
    return t


def test_a_count_belongs_to_the_drones_and_each_slip_has_its_own_number(tree: ContentTree) -> None:
    t = counter(tree)
    owner = t.owner
    offers = owner.offers('sablier')
    panel = owner.panels.menus[t.one.id]
    board = t.board(t.one)
    assert panel.cursor == 1
    assert {a['key'] for a in board['actions']} >= {'a', 'c'}
    assert [r['id'] for r in board['rows']] == ['service:cold-chain', *(o.id for o in offers)]
    assert [r['cells'][0] for r in board['rows'][1:]] == ['Slip '+str(i) for i in range(1, 6)]
    assert len({o.template for o in offers}) < len(offers)
    for w, h in ((80, 24), (132, 50)):
        assert 'a solo' in t.picture(t.one, w, h)
    offer = next(o for o in offers if o.template == 'sablier-commission-escort')
    job = tree.contracts[offer.template]
    stop, desk = itinerary(job, offer, 2, t.panels.place)
    assert stop == 'Meet   2 x Courier drone at Public terminal (Clinic west), Clinic Row'
    assert desk == "To   Vantongeren's desk, Wake Hall"


def test_a_fault_cannot_pocket_the_page_in_your_hands(tree: ContentTree) -> None:
    t = counter(tree)
    sid = 'cold-chain'
    owner = t.owner
    panel = t.panels.menus[t.one.id]
    first = t.board(t.one)
    panel.cursor = 0
    assert 'Running' in t.words(t.one)
    assert 'reward' not in t.words(t.one) and 'unavailable' not in t.words(t.one)
    panel.cursor = 1
    services = owner.state.services
    services.advance(owner.now(), 3600)
    assert services.nodes[sid].state == 'fault'
    assert t.board(t.one)['detail'] == first['detail'] and panel.cursor == 1
    t.key(t.one, 'b', 'e')
    panel = owner.panels.menus[t.one.id]
    assert panel.cursor == 0
    for w, h in ((80, 24), (100, 24), (132, 50)):
        small = t.picture(t.one, w, h)
        assert 'Esc/B back' in small and '...' not in small
        assert '1 solo' in small and '3 crew' in small
        pages = [t.words(t.one)]
        for _ in range(1, t.board(t.one)['pages']):
            assert '] more' in t.picture(t.one, w, h)
            t.key(t.one, ']')
            assert '...' not in t.picture(t.one, w, h)
            pages.append(t.words(t.one))
        card = ' '.join(pages)
        assert '1 solo 3 crew Visitor service fee -10%' in card
        assert '2 solo 4 crew Worker service fee -20%' in card
        assert '220 chits' in card and 'Return:' in card
        panel.page = 0

    node = services.reserve(sid, 'reserve', (t.pb,), owner.now(), services.nodes[sid].revision)
    held = t.words(t.one)
    assert 'Corin' in held and 'Reserved: Worker service fee -20%' in held
    assert 'Visitor service fee' not in held and 'Your reward' not in held
    services.nodes[sid] = replace(node, state='allocated', allocation_expires=owner.now()+70)
    live = t.words(t.one)
    assert 'Repaired' in live and 'Expiry: 70 s' in live
    assert 'Worker service fee -20%' in live and 'Visitor service fee' not in live
    assert 'unavailable' not in live and 'Your reward' not in live
    assert {a['key'] for a in t.board(t.one)['actions']}.isdisjoint('1234')
