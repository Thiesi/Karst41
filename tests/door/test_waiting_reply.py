"""Game 13.4. Someone else signing must not swallow a line of dialogue."""
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.combat.test_firing_view import play
from tests.harness import FakeClient
from tests.presentation.budget import Caller
from tests.presentation.test_mailbox import CLOTH, LOBBY, at_slots
from tests.test_dialogue_runtime import press

HUB = "core-tram-hub"


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path("src/karst41/content"))


def counter(city: ContentTree) -> tuple[Caller, FakeClient]:
    c = Caller(city, 80, 24, "16", HUB, presentation=True, start=(67, 5))
    g = c.game
    peer = g.connect({"user_id": 2, "handle": "Wax", "node_name": "P2"})
    create(g, peer, name="Wax", card="none")
    place(g, peer, HUB, (68, 5))
    g.commit_commerce()
    assert "Read the number" in play(c, "e", 4)
    assert not g.core.commerce.pending
    press(g, peer, "e")  # Someone else meets the cook. Wait on their write.
    assert g.core.commerce.pending
    assert g.core.commerce.outbox[0]["player_id"] == peer.session.player_id
    return c, peer


@pytest.mark.parametrize("via", ["hotkey", "menu", "earlier_failure"])
def test_a_reply_waits_for_the_other_caller(city: ContentTree, via: str) -> None:
    c, peer = counter(city)
    g, client = c.game, c.client
    commerce = g.core.commerce
    p = g.core.characters.players[client.session.player_id]
    q = g.core.characters.players[peer.session.player_id]
    if via == "menu":
        act(g, client, Frame("intent", {"name": "menu_select", "args": {"key": "s"}}))
    else:
        press(g, client, "s")
    press(g, client, "s")  # Key repeat cannot take another place.
    assert commerce.player_queued() == 1
    assert "told" not in p.progress and "told" not in q.progress
    assert not any("Sixty-three" in item["text"] for item in client.session.log_ring)
    first = commerce.outbox.pop(0)
    commerce.committed(first, via != "earlier_failure")
    assert commerce.player_queued() == 0
    assert "told" not in p.progress
    assert len(commerce.outbox) == 1 and commerce.outbox[0]["player_id"] == p.id
    assert len(g.commit_commerce()) == 1
    assert "Sixty-three" in play(c)
    assert p.progress["told"] == {"stall": ["sixty-three"]} and "told" not in q.progress
    assert sum("Sixty-three" in item["text"] for item in client.session.log_ring) == 1
    assert not any("Sixty-three" in item["text"] for item in peer.session.log_ring)


@pytest.mark.parametrize("change", ["back", "other", "hit", "away", "delete", "unread", "late", "failed"])
def test_waiting_cannot_take_over_or_do_the_wrong_work(city: ContentTree, change: str) -> None:
    c, peer = counter(city)
    g, client = c.game, c.client
    commerce = g.core.commerce
    p = g.core.characters.players[client.session.player_id]
    press(g, client, "s")
    assert commerce.player_queued() == 1
    if change == "back":
        press(g, client, "b")
    elif change == "other":
        press(g, client, "h")
    elif change == "hit":
        c.avatar.actor.behaviour["hit_serial"] = 1
    elif change == "away":
        place(g, client, HUB, (21, 25))
    elif change == "delete":
        g.core.characters.deleting.add(p.id)
    elif change == "unread":
        g.core.characters.unread_ids.add(p.id)
    elif change == "late":
        client.session.closed = True
    else:
        # The second write also has to land. Refuse it.
        commerce.committed(commerce.outbox.pop(0), True)
        assert len(commerce.outbox) == 1
    assert len(g.commit_commerce(error=change == "failed")) == 1
    assert commerce.player_queued() == 0 and not commerce.pending
    assert "told" not in p.progress
    assert not any("Sixty-three" in item["text"] for item in client.session.log_ring)
    if change == "other":
        assert "broth stays" in " ".join(play(c).split())
    elif change == "back":
        play(c)
        assert c.display.kind == "zone"


def test_held_key_while_our_own_signature_lands(city: ContentTree) -> None:
    c, _ = counter(city)
    g, client = c.game, c.client
    g.commit_commerce()
    play(c)
    for _ in range(6):
        press(g, client, "s")
    assert len(g.core.commerce.outbox) == 1
    assert g.core.commerce.player_queued() <= 1
    assert len(g.commit_commerce()) == 1
    assert g.core.commerce.player_queued() == 0
    assert "Sixty-three" in play(c)
    assert sum("Sixty-three" in item["text"] for item in client.session.log_ring) == 1


def test_a_public_stitch_never_waits_behind_another(city: ContentTree) -> None:
    r = at_slots(city)
    g = r.game
    peer = g.connect({"user_id": 2, "handle": "Wax", "node_name": "P2"})
    create(g, peer, name="Wax", card="none")
    place(g, peer, LOBBY, (9, 16))
    for _ in range(10):
        r.advance()
    r.go("e")
    for _ in range(6):
        r.advance()
    assert "Everyone sees" in r.screen()
    press(g, peer, "e")
    g.commit_commerce()
    g.step(6)
    press(g, peer, "s")
    assert g.core.commerce.pending
    press(g, r.client, "w")
    assert not g.core.commerce.player_queued()
    assert len(g.commit_commerce()) == 1
    assert not r.player.progress.get("told")
    assert g.core.characters.sim.quilts.totals[LOBBY][CLOTH] == (0, 1, 0)
