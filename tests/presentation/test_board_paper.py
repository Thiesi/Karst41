"""Game 9.1, UI 11. The work, rate and credit on a timed commission."""

from collections import Counter
from dataclasses import asdict, replace

from karst41.content.loader import ContentTree
from karst41.content.validate import validate
from karst41.server.contracts.engine import Engine, Offer, Participant, draw_targets
from karst41.server.contracts.postings import itinerary
from tests.presentation.test_crew_paper import Table, tree


def paper(screen: str, heading: str) -> str:
    """Read the printed column. The drawing occupies the other column."""
    lines = screen.splitlines()
    top = next(i for i, line in enumerate(lines) if heading+'   /' in line)
    left = lines[top].index(heading+'   /')
    return ' '.join(' '.join(line[left:-1] for line in lines[top:]).split())


def post(t: Table, name: str) -> Offer:
    """Replace the top slip. Keep the epoch and normal offer checks."""
    engine = t.owner.state.engine
    first = engine.board('vesper', t.owner.now())[0]
    offer = engine.offer(engine.templates[name], first.id, first.until)
    engine.boards['vesper']['offers'][0] = asdict(offer)
    return offer


def test_each_posted_job_names_this_draw_without_taking_a_slot(tree: ContentTree) -> None:
    t = Table(tree, 4)
    posted = [j for j in tree.contracts.values() if not (j.story or j.event_only or j.service)]
    assert len(posted) == len({j.pitch for j in posted}) == len({j.stages[-1].receipt_line for j in posted}) == 30
    people = tuple(Participant(str(i), str(i)) for i in range(5))
    for job in posted:
        assert job.post_route and job.illustration in tree.pictures
        for n in range(1, 6):
            engine = Engine('proof', {job.id: job})
            offer = engine.offer(job, f'{job.id}:{n}', 1800)
            before = engine.record()
            lines = itinerary(job, offer, n, t.panels.place)
            draw = draw_targets(job, offer, n)
            assert engine.record() == before
            signed = engine.accept(offer, people[:n], 0)
            assert [p.targets for p in signed.stages] == [p.targets for p in draw]
            for progress in signed.stages:
                for stop, count in Counter(progress.targets).items():
                    where = t.panels.place(stop)
                    label = (f'{count} x ' if count > 1 else '')+where
                    assert where and any(line.endswith(label) for line in lines), (job.id, n, label)
                    assert not any(key in ' '.join(lines) for key in (stop.zone, stop.core, stop.object) if key)
                if goal := progress.stage.destination:
                    assert 'To   '+t.panels.place(goal) in lines
        offer = post(t, job.id)
        t.key(t.one, 'a')
        for w, h in ((80, 24), (100, 24), (132, 50)):
            picture = paper(t.picture(t.one, w, h), 'SIGN')
            assert 'SIGN / Lune界' in picture and 'y sign' in picture, (job.id, w)
            assert job.name in picture and '220 chits' in picture and '60 min' in picture
            for line in itinerary(job, offer, 1, t.panels.place):
                assert ' '.join(line.split()) in picture, (job.id, line, picture)
            assert 'Listed route' not in picture
        t.key(t.one, 'escape')
        assert not t.owner.proposals and not t.owner.state.engine.instances


def test_crew_sees_its_own_stops_terms_and_receipt_after_payment(tree: ContentTree) -> None:
    t = Table(tree, 4)
    offer = post(t, 'kestrel-commission-hack')
    job = tree.contracts[offer.template]
    stops = itinerary(job, offer, 2, t.panels.place)
    assert len(stops) == 2 and len(set(stops)) == 2
    assert '220 chits' in t.words(t.one) and 'Operator rate' in t.words(t.one)
    t.key(t.one, 'c')
    proposal, = t.owner.proposals.values()
    assert proposal.consent == {t.pa}
    for session, rate in ((t.one, 275), (t.two, 250)):
        t.picture(session)
        words = t.words(session)
        assert f'{rate} chits' in words and 'Waiting for Corin.' in words
        assert 'stand guard' in words and '60 min' in words
        assert all(' '.join(stop.split()) in words for stop in stops)
    t.key(t.two, 'a')
    t.key(t.one, 's')
    assert all(' '.join(stop.split()) in t.words(t.one) for stop in stops)
    assert 'All signed.' in t.words(t.one)
    t.key(t.one, 'y')
    assert t.game.commit_commerce()
    instance, = t.owner.state.engine.instances.values()
    assert 'Deadline: 3600 s' in t.words(t.two)
    assert 'stand guard' in t.words(t.two)
    t.key(t.two, 'n')
    assert job.pitch[0] in t.words(t.two)
    t.key(t.two, 'n')
    t.complete(instance.id, t.pa)
    assert 'T to turn it in here' in t.words(t.two)
    assert 'You get no pay' in t.words(t.two)
    t.key(t.two, 't')
    assert 'Nothing on your copy' in t.words(t.two)
    t.key(t.two, 'b')
    for error in (True, False):
        t.key(t.one, 't')
        assert '275 chits' in t.words(t.one) and 'Deadline:' in t.words(t.one)
        t.key(t.one, 'y')
        assert 'receipt' not in t.board(t.one)
        assert t.game.commit_commerce(error=error)
        assert ('receipt' in t.board(t.one)) != error
        assert 'receipt' not in t.board(t.two)
    for w, h in ((80, 24), (120, 36)):
        text = paper(t.picture(t.one, w, h), 'PAID')
        assert 'PAID / Lune界' in text and '275 chits' in text
        assert job.pitch[0] in text and instance.stages[-1].stage.receipt_line in text
    t.key(t.one, 'enter')
    assert 'Paid on this slip' in t.words(t.one)
    assert {'a', 'c'}.isdisjoint(a['key'] for a in t.board(t.one)['actions'])
    t.key(t.one, 'd')
    assert instance.stages[-1].stage.receipt_line in t.words(t.one)


def test_the_other_end_of_the_counter_gets_its_own_paid_slip(tree: ContentTree) -> None:
    t = Table(tree, 4)
    post(t, 'kestrel-commission-hack')
    iid = t.start()
    t.complete(iid, t.pa, t.pb)
    for error in (True, False):
        assert 'Your work is in the book.' in t.words(t.two)
        t.key(t.one, 't', 'y')
        assert 'receipt' not in t.board(t.two)
        assert t.game.commit_commerce(error=error)
        assert ('receipt' in t.board(t.two)) != error
    assert 'PAID / Corin' in paper(t.picture(t.two), 'PAID')
    assert '250 chits' in t.words(t.two) and '275 chits' in t.words(t.one)
    assert 'Q then D' not in t.two.log_ring[-1]['text']


def test_selecting_the_same_post_and_an_expired_signature_are_inert(tree: ContentTree) -> None:
    t = Table(tree, 4)
    offer = post(t, 'wardens-commission-clear')
    assert '4 x' in t.words(t.one)
    t.key(t.one, 'c')
    t.panels.act(t.two, t.panels.menus[t.two.id], 'c', offer.id)
    proposal, = t.owner.proposals.values()
    assert proposal.consent == {t.pa}
    assert '6 x' in t.words(t.two)
    t.key(t.two, 'a')
    t.key(t.one, 's')
    assert 'signature' in t.board(t.one)
    proposal.offer = replace(offer, until=t.owner.now())
    assert 'signature' not in t.board(t.one) and not t.board(t.one)['actions']
    t.key(t.one, 'y')
    assert not t.game.commit_commerce() and not t.owner.state.engine.instances


def test_only_public_commissions_can_opt_in(tree: ContentTree) -> None:
    job = tree.contracts['vesper-local-hack']
    for broken in (replace(job, story=True), replace(job, pitch=()), replace(job, illustration=''),
                   replace(job, stages=(replace(job.stages[0], receipt_line=''),))):
        changed = replace(tree, contracts={**tree.contracts, job.id: broken})
        assert any('a posted route needs' in str(item) for item in validate(changed))
