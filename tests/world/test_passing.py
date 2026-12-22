"""Game 5.2. Two guided walks. Oncoming and bound for the same stairs."""
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.server.protocol import Frame
from karst41.server.world import on_foot, simulation
from tests.character_helpers import create, place
from tests.harness import FakeClient
from tests.world.test_on_foot import Reader

HUB = 'core-tram-hub'


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path("src/karst41/content"))


@pytest.mark.parametrize("lead", [-6, -4, 0, 4, 6])
def test_two_live_callers_keep_their_own_feet_and_pass(city: ContentTree, lead: int) -> None:
    r = Reader(city, HUB, (24, 15))
    g = r.game
    peer = g.connect({"user_id": 2, "handle": "Wax", "node_name": "P2"})
    create(g, peer, name="Wax", card="none")
    place(g, peer, HUB, (39, 15))
    g.commit_commerce()
    sim = r.manager.sim
    other = sim.avatars[peer.session.user_id]

    def step() -> None:
        a, b = r.actor.position, other.actor.position
        r.advance()
        g.frames_for(peer)
        peer.send(Frame("ack", {"rev": peer.session.view_revision}))
        # No swaps, no movement through someone, no second step.
        assert r.actor.position not in (b, other.actor.position)
        assert on_foot.distance(r.actor.position, a) <= 1
        assert on_foot.distance(other.actor.position, b) <= 1

    def choose(who: FakeClient, key: str) -> None:
        cursor = sim.maps[who.session.id][0]
        who.send(Frame("intent", {"name": "menu_select", "expected_revision": who.session.view_revision,
                                   "args": {"row": f"sign-{cursor}", "key": key},
                                   "request_id": str(g.clock.now_tick())}))

    for _ in range(10):
        step()
    for caller in (r.client, peer):
        caller.send(Frame("key", {"k": "m", "t": 0}))
    step()
    for a, b in (("w", "w"), ("5", "2")):
        choose(r.client, a)
        choose(peer, b)
        step()
    choose(r.client if lead >= 0 else peer, "enter")
    for _ in range(abs(lead)):
        step()
    choose(peer if lead >= 0 else r.client, "enter")
    step()
    assert r.avatar.walking and other.walking
    a_walk, b_walk = r.avatar.walking, other.walking
    for _ in range(150):
        step()
        if not (r.avatar.walking or other.walking):
            break
    assert not (r.avatar.walking or other.walking)
    assert on_foot.distance(r.actor.position, (67, 4)) <= 1
    assert on_foot.distance(other.actor.position, (24, 14)) <= 1
    assert max(a_walk.detours, b_walk.detours) <= 2
    for who in (r.client, peer):
        assert not any("No clear path" in item["text"] for item in who.session.log_ring)


def test_dont_probe_an_unexplained_refusal(city: ContentTree, monkeypatch: pytest.MonkeyPatch) -> None:
    r = Reader(city, HUB, (24, 15))
    for k in ("m", "w", "5", "enter"):
        r.go(k)
    assert r.avatar.walking
    attempts = 0

    def refuse(*args: object, **kwargs: object) -> bool:
        nonlocal attempts
        attempts += 1
        return False

    monkeypatch.setattr(simulation, "move", refuse)
    for _ in range(5):
        r.advance()
    assert r.actor.position == (24, 15) and attempts == 1
    assert not r.avatar.walking
    assert "No clear path" in r.screen()


@pytest.mark.parametrize('residents,stop', [
    (False, ''), (True, ''), (False, 'escape'), (False, 'hurt'),
])
def test_5_2_walk_abreast_from_clinic_row_to_the_neon_stair(
        city: ContentTree, residents: bool, stop: str) -> None:
    # Walk fourteen. On the outer curve we used to spend all six
    # detours on each other, even with no one else in the Plaza.
    r = Reader(city, 'core-plaza', (87, 2), residents=residents, errand=True)
    g = r.game
    peer = g.connect({'user_id': 2, 'handle': 'Wax', 'node_name': 'P2'}, width=132, height=50)
    create(g, peer, name='Wax', card='none')
    place(g, peer, 'core-plaza', (88, 2))
    g.commit_commerce()
    sim = r.manager.sim
    other = sim.avatars[peer.session.user_id]
    r.manager.players[peer.session.player_id].progress['errand'] = True

    def step() -> None:
        a, b = r.actor.position, other.actor.position
        r.advance()
        g.frames_for(peer)
        peer.send(Frame('ack', {'rev': peer.session.view_revision}))
        assert r.actor.position not in (b, other.actor.position)
        assert on_foot.distance(r.actor.position, a) <= 1
        assert on_foot.distance(other.actor.position, b) <= 1

    for _ in range(10):
        step()
    r.actor.stamina, other.actor.stamina = 70, 77
    for caller in (r.client, peer):
        caller.send(Frame('intent', {'name': 'walk_route', 'args': {}}))
    step()
    inside, outside = r.avatar.walking, other.walking
    assert inside and outside
    step()
    for caller in (r.client, peer):
        caller.send(Frame('intent', {'name': 'walk_pace', 'args': {}}))
    for _ in range(125):
        if not (r.avatar.walking or other.walking):
            break
        if outside.passing:
            assert sim.street_body(peer.session)['walking']['waiting']
            if stop:
                here = other.actor.position
                if stop == 'hurt':
                    other.actor.health -= 1
                else:
                    peer.send(Frame('key', {'k': stop, 't': 0}))
                step()
                assert not other.walking and other.actor.position == here
                return
        step()
    assert not stop and not (r.avatar.walking or other.walking)
    assert 0 < outside.gave_way <= 2 and max(inside.detours, outside.detours) <= 6
    for av, caller in ((r.avatar, r.client), (other, peer)):
        assert av.actor.zone == 'core-plaza'
        assert on_foot.distance(av.actor.position, (62, 37)) == 1
        assert sim.street_body(caller.session)['focus']['label'] == 'Sodium Row'
        assert not any('No clear path' in item['text'] for item in caller.session.log_ring)
