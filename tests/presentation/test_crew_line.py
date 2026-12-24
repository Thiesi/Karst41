"""Game 10 and terminal UI 2.4. One live line per person, one pair of eyes."""

from dataclasses import asdict
from typing import Any

import pytest

from karst41.door.cells import CellBuffer
from karst41.door.palette import Palette
from karst41.door.present.paint import Paint
from karst41.door.present.screen import render
from karst41.layout import compute
from karst41.server.clock import TICK_HZ
from karst41.server.crew_engine import CrewMenu
from karst41.server.crews import GUARD_SECONDS, GUARD_TILES
from karst41.server.lattice.presence import Presence
from karst41.server.protocol import Frame, encode
from karst41.server.sessions import choice_state
from tests.character_helpers import place
from tests.harness import FakeClient, HeadlessServer
from tests.server.test_crews import callers, content, invite


Party = tuple[HeadlessServer, FakeClient, FakeClient, FakeClient]


def image(game: HeadlessServer, body: dict[str, Any], kind: str = 'menu',
          w: int = 80, h: int = 24) -> str:
    palette = Palette(asdict(game.core.crews.content.palette), '16')
    paint = Paint(palette)
    paint.pictures.sources = game.core.crews.content.pictures
    encode(Frame('view', {'rev': 1, 'kind': kind, 'body': body}))
    buf = CellBuffer(w, h, palette.style())
    render(buf, compute(w, h), paint, kind, body, [], body.get('hint', ''), 0., handle='Sleeve界')
    assert buf.cells[-1][-1].glyph == ' '
    return buf.screen_text()


def digest(body: dict[str, Any]) -> str | None:
    return choice_state(Frame('view', {'rev': 1, 'kind': 'menu', 'body': body}))


def test_two_calls_cross_but_you_see_one_person_and_one_decision(callers: Party) -> None:
    game, a, b, _ = callers
    crews = game.core.crews
    show = CrewMenu(0, game.clock.now_tick())
    crews.perform(a.session, 'invite', b.session.player_id)
    waiting = crews.body(a.session, show)
    assert 'WAITING FOR' in image(game, waiting)
    assert not waiting['actions']  # Neither I to send again nor T before anyone joins.
    first = crews.body(b.session, show)
    assert [r['link'] for r in first['rows']] == ['in', 'free']
    assert [r['key'] for r in first['actions']] == ['a', 'd']
    for w, h in ((80, 24), (120, 36), (132, 50)):
        page = image(game, first, w=w, h=h)
        for word in ('INVITATION FROM', 'Caller界1', '60s remaining', '[A] accept', '[D] decline',
                     'Crews end on a service restart.'):
            assert word in page
    game.clock.advance(TICK_HZ*3)
    latest = crews.body(b.session, show)
    assert '57s remaining' in image(game, latest)
    assert first != latest and digest(first) == digest(latest)
    crews.perform(b.session, 'invite', a.session.player_id)
    cross = crews.body(a.session, show)
    assert [r['link'] for r in cross['rows']] == ['in', 'free']
    assert digest(cross) != digest(waiting)
    crews.perform(a.session, 'decline', cross['rows'][0]['id'])
    assert crews.body(a.session, show)['rows'][0]['link'] == 'out'
    assert not crews.crew_id(a.session.player_id)
    game.clock.advance(60*TICK_HZ)
    assert all(r['link'] == 'free' for r in crews.body(a.session, show)['rows'])


def test_ten_seconds_in_sight_then_stay_by_the_body(callers: Party) -> None:
    game, a, b, c = callers
    invite(game, a, b)
    crews = game.core.crews
    pa, pb = a.session.player_id, b.session.player_id
    assert (GUARD_TILES, GUARD_SECONDS) == (6, 10)
    crews.perform(a.session, 'beacon', pb)
    game.step()
    show = CrewMenu(1, game.clock.now_tick())
    first = crews.body(a.session, show)
    assert first['rows'][1]['guard'] == '10s remaining'
    assert first['rows'][0]['self'] and not first['rows'][1]['self']
    game.clock.advance(9*TICK_HZ)
    game.step()
    latest = crews.body(a.session, show)
    assert latest['rows'][1]['guard'] == '1s remaining'
    assert digest(first) == digest(latest)
    assert (pb, pa) not in crews.guarded_at
    game.clock.advance(TICK_HZ)
    game.step()
    assert (pb, pa) in crews.guarded_at
    ready = crews.body(a.session, show)
    assert digest(latest) != digest(ready)
    for w, h in ((80, 24), (106, 27), (132, 50)):
        page = image(game, ready, w=w, h=h)
        assert 'ON GUARD' in page and 'Route: here' in page and 'HP' in page
        for action in ready['actions']:
            assert '[' + action['key'].upper() + '] ' + action['label'] in page
        assert '[Esc/B] back' in page
        if h >= 36:
            assert page.count('▄███▄') == 5 and page.count('▐█▌') == 3
    body = crews.sim.views[a.session.id].previous['body']
    street = image(game, body, 'zone')
    assert 'CREW  On guard' in street and 'Caller界2' in street
    assert not crews.roster(c.session.player_id)
    presence = Presence('live', pb, 'lat-core', 'entry', (), integrity=75, integrity_max=150)
    crews.lat.presences[pb] = presence
    wired = image(game, crews.body(a.session, show))
    assert 'JACKED IN' in wired and 'INT' in wired and '50%' in wired and 'ON GUARD' in wired
    assert not crews.roster(pb)[0]['guard']  # No local eyes on the other end.
    del crews.lat.presences[pb]
    # Do not publish even an old, still warm guard record through privacy or cover.
    other = crews.world.actors[pb]
    other.behaviour['private_owner'] = pb
    row = crews.roster(pa)[1]
    assert row['zone'] == 'private' and not row['guard'] and not row['direction']
    other.behaviour.pop('private_owner')
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(crews.combat, 'visible', lambda *_: False)
        assert not crews.roster(pa)[1]['guard']
    place(game, b, 'sodium-tin-halo', (34, 11))
    assert not crews.roster(pa)[1]['guard']
    place(game, b, 'vatside-wake-hall', (10, 10))
    assert crews.roster(pa)[1]['guard'] == 'ready'  # Guard credit lasts a minute.


def test_beacon_gets_the_small_panel_and_a_remote_street_gets_a_route(callers: Party) -> None:
    game, a, b, c = callers
    invite(game, a, b)
    invite(game, a, c)
    crews = game.core.crews
    place(game, c, 'sodium-tin-halo', (34, 11))
    crews.perform(a.session, 'beacon', c.session.player_id)
    a.session.caps.update(width=80, height=24)
    game.step(2)
    body = crews.sim.views[a.session.id].previous['body']
    page = image(game, body, 'zone')
    other = next(row for row in body['crew'] if row['beacon'])
    assert other['direction'] == 'Clinic Row'
    assert '♦Caller界3' in page and '→ Clinic Row' in page
    assert 'The Tin Halo' in page and '+Caller界1' not in page
    screen = CrewMenu(2, game.clock.now_tick(), ('kick', c.session.player_id))
    check = image(game, crews.body(a.session, screen))
    assert 'Confirm kick Caller界3?' in check
    assert '[Y] confirm' in check and '[Esc/B] cancel' in check and '↑↓ select' not in check


def test_the_crew_key_and_the_log_both_fit_the_smallest_street_guide(callers: Party) -> None:
    from karst41.door.present import handbook

    game, a, *_ = callers
    game.step(2)
    crews = game.core.crews
    body = crews.sim.views[a.session.id].previous['body']
    layout = compute(80, 24)
    guide, _ = handbook.pages(body, [], crews.sim.keymap, a.session.keymap_id, layout, '',
                              look=True, plan=True)
    palette = Palette(asdict(crews.content.palette), '16')
    buf = CellBuffer(80, 24, palette.style())
    handbook.draw(buf, layout, Paint(palette), guide, 3)
    screen = buf.screen_text()
    assert 'crew or invite' in screen and 'read the log' in screen and 'Getting around' in screen
