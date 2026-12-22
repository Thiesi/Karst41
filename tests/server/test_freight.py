"""Game §§3.4, 5.6, 12. A Warden can file a Wake as freight."""
from datetime import timedelta
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.server.manifest import INBOUND
from karst41.server.players import Player
from karst41.server.protocol import Frame
from tests.character_helpers import place
from tests.presentation.test_plaza import press
from tests.server.test_316_g1_night_jobs import take
from tests.server.test_event_engine import advance, force
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2]/'src/karst41/content')


CLINIC = 'vatside-clinics'
ROW = 'sodium-row'
PLAZA = 'core-plaza'
JOBS = ('vesper-first-thing', 'vesper-night-envelope', 'vesper-night-ledger', 'vesper-night-drones')


def checkpoint(city: ContentTree, size: tuple[int, int] = (80, 24), errand: bool = True) -> Reader:
    r = Reader(city, CLINIC, (77, 2), size, errand, residents=True)
    r.player.progress.update(opening={'hints': [], 'done': True},
                             hints_seen=['shift-runs', 'read-back'])
    for _ in range(10):
        r.advance()
    assert force(r.game, 'curfew')[0][0]['ok']
    advance(r.game, 7)
    for _ in range(8):
        r.advance()
    return r


@pytest.mark.parametrize('size', [(80, 24), (94, 29), (120, 36), (132, 50)])
def test_choose_one_crossing_at_the_checkpoint(city: ContentTree, size: tuple[int, int]) -> None:
    r = checkpoint(city, size)
    ev = r.game.core.events
    ex = next(e for e in city.zones[CLINIC].meta.exits if e.target_zone == PLAZA)
    assert ev.travel_refusal(r.session, ex) == INBOUND and not ev.views.menus
    assert r.display.body['street']['scene'] == 'scene-checkpoint'
    assert 'FREIGHT' in r.screen() and 'request entry' in r.screen()
    offer = press(r, 'e')
    assert all(t in offer for t in (r.player.name, "Sablier property", "Sign as freight", "Esc/B",
                                    "record", "UTC", "No fee"))
    press(r, 'escape')
    assert r.actor.zone == CLINIC and not r.player.progress.get('freight')
    money = r.player.chits_hand
    press(r, 'e')
    assert 'Filed as freight' in press(r, 'f')
    assert r.actor.zone == CLINIC and r.player.chits_hand == money
    assert ev.travel_refusal(r.session, ex) is None
    assert 'show papers' in r.screen() and 'One entry' in r.screen()
    assert not r.game.core.dialogue.facts(r.session, None).shipped
    stub = Player.from_record(r.player.record())
    assert stub.progress['freight']['introduction']['to'] == PLAZA
    press(r, 'e')
    assert r.actor.zone == PLAZA
    assert r.player.progress['freight'] == {'introduction': {}}
    assert r.game.core.dialogue.facts(r.session, None).shipped
    assert 'Filed as freight' in press(r, 'p')
    assert 'Crossings on file' in press(r, 'down')
    press(r, 'escape')
    # Passengers can always leave. A spent slip cannot be used again.
    back = next(e for e in city.zones[PLAZA].meta.exits if e.target_zone == CLINIC)
    assert ev.travel_refusal(r.session, back) is None
    place(r.game, r.client, CLINIC, (77, 2))
    assert ev.travel_refusal(r.session, ex) == INBOUND
    assert 'Sign as freight' not in press(r, 'e')
    assert r.actor.zone == CLINIC
    # The paper can have two signatures. No second crossing.
    # Dolf can also discuss the last inscription. Both offers must fit.
    r.game.core.contracts.state.engine.completed[r.player.id] = set(JOBS)
    r.player.progress['inscriptions'] = {'vesper-night-drones': 'debt'}
    place(r.game, r.client, 'sodium-tin-halo', (24, 7))
    for _ in range(8):
        r.advance()
    assert 'I came through as freight' in press(r, 'e')
    assert 'Show him your copy' in r.screen()
    both = press(r, 't')
    assert all(term in both for term in ('RECEIVED BY', 'CONTENTS', 'Q then J', 'In good order'))
    assert both.count(r.player.name) >= 2
    assert 'Show him your copy' in both and 'Esc/B' in both
    press(r, 'escape')
    assert 'I came through as freight' not in press(r, 'e')


def test_bill_cannot_be_forged_or_used_against_a_ban(city: ContentTree) -> None:
    r = checkpoint(city)
    owner = r.game.core.events
    press(r, 'e')
    sid = r.session.id
    # A choice bound to a previous form cannot sign the next one.
    prior, = r.display.key('f', r.now())
    press(r, 'escape')
    press(r, 'e')
    r.client.send(prior)
    r.advance()
    assert sid in owner.views.menus and not r.player.progress.get('freight')
    action, = r.display.key('f', r.now())
    stale = Frame('intent', {**action.data, 'expected_revision': 1})
    for frame in (Frame('key', {'k': 'f', 't': 0}), stale):
        r.client.send(frame)
        r.advance()
        assert sid in owner.views.menus and not r.player.progress.get('freight')
    action, = r.display.key('f', r.now())
    r.client.send(action)
    r.game.step()
    assert r.game.commit_commerce(error=True)
    assert not r.player.progress.get('freight')
    for _ in range(3):
        r.advance()
    press(r, 'f')
    form = r.player.progress['freight']['introduction']
    assert form
    incoming = next(e for e in city.zones[CLINIC].meta.exits if e.target_zone == PLAZA)
    tram = next(e for e in city.zones[CLINIC].meta.exits if e.kind == 'tram')
    assert owner.travel_refusal(r.session, tram) == INBOUND
    assert not owner.inbound(r.session, tram)[1]
    future = (r.game.clock.now_utc()+timedelta(days=1)).isoformat()
    for flag in ('marked_until', 'warden_heat_until', 'legal_at'):
        setattr(r.player, flag, future)
        assert owner.travel_refusal(r.session, incoming) == INBOUND
        assert not owner.inbound(r.session, incoming)[1]
        setattr(r.player, flag, None)
    r.actor.marked = True
    assert owner.travel_refusal(r.session, incoming) == INBOUND
    r.actor.marked = False
    r.player.progress['errand'] = False
    assert owner.travel_refusal(r.session, incoming) == INBOUND
    r.player.progress['errand'] = True
    assert owner.travel_refusal(r.session, incoming) is None
    owner.sim.locked_exits.add((CLINIC, incoming.id))
    press(r, 'e')
    assert r.actor.zone == CLINIC and r.player.progress['freight']['introduction'] == form


def test_the_first_job_is_on_hold_for_heat_not_the_full_hour(city: ContentTree) -> None:
    r = checkpoint(city)
    ev = r.game.core.events
    entry = next(e for e in city.zones[CLINIC].meta.exits if e.target_zone == PLAZA)
    r.player.warden_heat_until = (r.game.clock.now_utc()+timedelta(seconds=36)).isoformat()
    r.session.needs_full_view = True
    for _ in range(5):
        r.advance()
    assert 'Warden heat. Ask for freight again in 36s.' in r.screen()
    assert not ev.inbound(r.session, entry)[1] and ev.travel_refusal(r.session, entry) == INBOUND
    screen = press(r, 'e')
    assert 'Curfew. Warden heat.' in screen and r.session.id not in ev.views.menus
    assert r.actor.zone == CLINIC and not r.player.progress.get('freight')
    for hold in ('mark', 'no errand', 'long heat'):
        if hold == 'mark':
            r.actor.marked = True
        elif hold == 'no errand':
            r.actor.marked = False
            r.player.progress['errand'] = False
        else:
            r.player.progress['errand'] = True
            r.player.warden_heat_until = (r.game.clock.now_utc()+timedelta(hours=2)).isoformat()
        body = {'focus': {'id': entry.id}, 'street': {'line': ''}, 'escape': {'routes': [entry.id]}}
        ev.views.grille(r.session, body)
        assert 'Gate opens' in body['street']['glance']
    r.player.warden_heat_until = (r.game.clock.now_utc()+timedelta(seconds=1)).isoformat()
    advance(r.game, 2)
    for _ in range(5):
        r.advance()
    assert 'Sign as freight' in press(r, 'e')


def test_waiting_for_the_gate_to_open_does_not_spend_your_form(city: ContentTree) -> None:
    r = checkpoint(city)
    ev = r.game.core.events
    press(r, 'e')
    press(r, 'f')
    ev.admin('event.cancel', {'plan': next(p.id for p in ev.active() if p.template == 'curfew')},
             lambda reply: None)
    r.game.commit_commerce()
    for _ in range(8):
        r.advance()
    assert r.display.body['focus']['verb'] == 'go to'
    assert r.display.body['street'].get('scene') != 'scene-checkpoint'
    press(r, 'e')
    assert r.actor.zone == PLAZA and r.player.progress['freight']['introduction']['to'] == PLAZA
    assert not r.game.core.dialogue.facts(r.session, None).shipped


def test_no_filing_when_the_person_left_or_the_restriction_lifts(city: ContentTree) -> None:
    r = checkpoint(city)
    ev = r.game.core.events
    press(r, 'e')
    action, = r.display.key('f', r.now())
    place(r.game, r.client, CLINIC, (63, 2))
    r.client.send(action)
    for _ in range(8):
        r.advance()
    assert not r.player.progress.get('freight') and r.session.id not in ev.views.menus
    place(r.game, r.client, CLINIC, (77, 2))
    for _ in range(8):
        r.advance()
    press(r, 'e')
    action, = r.display.key('f', r.now())
    ev.admin('event.cancel', {'plan': next(p.id for p in ev.active() if p.template == 'curfew')},
             lambda reply: None)
    r.game.commit_commerce()
    r.client.send(action)
    for _ in range(10):
        r.advance()
    assert not r.player.progress.get('freight') and r.session.id not in ev.views.menus
    press(r, 'e')
    assert r.actor.zone == PLAZA and not r.player.progress.get('freight')


@pytest.mark.parametrize('i,stage', [(0, 0), (1, 1), (2, 0), (3, 0)])
def test_only_on_the_signed_route_and_its_payable_return(city: ContentTree, i: int, stage: int) -> None:
    r = checkpoint(city, errand=False)
    ev, jobs, pid = r.game.core.events, r.game.core.contracts, r.player.id
    outside = next(e for e in city.zones[ROW].meta.exits if e.target_zone == PLAZA)
    place(r.game, r.client, ROW, outside.tile)
    assert not ev.inbound(r.session, outside)[1]
    jobs.state.engine.completed[pid] = set(JOBS[:i])
    iid = take(r.game, r.client, jobs, pid, JOBS[i])
    job = jobs.state.engine.instances[iid]
    job.index = stage
    f = ev.inbound(r.session, outside)[1]
    assert f and f.leg == JOBS[i] + '/out'
    assert f.task == city.contracts[JOBS[i]].name
    job.withdrawn.add(pid)
    assert not ev.inbound(r.session, outside)[1]
    job.withdrawn.clear()
    r.player.progress.setdefault('freight', {})[f.leg] = f.route()
    assert ev.travel_refusal(r.session, outside) is None
    job.state = 'complete'
    assert ev.travel_refusal(r.session, outside) == INBOUND
    job.contributions.add(pid)
    source = CLINIC if i == 1 else 'terraces-blocks'
    coming = next(e for e in city.zones[source].meta.exits if e.target_zone == PLAZA)
    place(r.game, r.client, source, coming.tile)
    back = ev.inbound(r.session, coming)[1]
    assert back and back.leg == JOBS[i] + '/return'
    job.paid.add(pid)
    assert not ev.inbound(r.session, coming)[1]
