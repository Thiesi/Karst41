"""Game §§9.3 and 13.4. A hand mirror, two different ways of holding it."""
from dataclasses import replace
from pathlib import Path
from random import Random

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.server.dialogue import Facts, eligible_offers, evaluate
from karst41.server.protocol import Frame
from karst41.server.rules.character import UNREAD
from tests.character_helpers import act, create, place, state
from tests.harness import HeadlessServer
from tests.presentation.test_board_paper import post
from tests.presentation.test_crew_paper import Table
from tests.presentation.test_plaza import press
from tests.world.test_on_foot import Reader

HALL = "vatside-wake-hall"
JOB = "ferrymen-commission-escort"
DOCTOR = "vantongeren"


@pytest.fixture(scope="module")
def ward() -> ContentTree:
    return load_content(Path("src/karst41/content"))


def test_a_signature_is_not_a_delivery(ward: ContentTree) -> None:
    node = ward.dialogue[DOCTOR]
    signed = Facts(contracts={JOB: 0})
    delivered = replace(signed, awaiting_pay=frozenset({JOB}))
    for f in (Facts(), signed, replace(delivered, archetype=UNREAD)):
        assert not eligible_offers(node, f, "ask-name")
        assert evaluate(node, f, Random(0)).id != "mirror"
    assert evaluate(node, delivered, Random(0)).id == "mirror"
    assert {o.hotkey for o in eligible_offers(node, delivered, "ask-name")} == {"g", "r"}
    assert evaluate(node, replace(delivered, marked=True), Random(0)).id == "marked"
    assert evaluate(node, replace(delivered, enemy=True), Random(0)).id == "enemy"


@pytest.mark.parametrize("second", [(11, 5), (13, 5)])
def test_both_couriers_must_arrive_before_the_glass_does(
        ward: ContentTree, second: tuple[int, int]) -> None:
    t = Table(ward, 4)
    post(t, JOB)
    iid = t.start()
    t.key(t.one, "b")
    t.key(t.two, "b")
    for caller, x in ((t.a, 17), (t.b, 18)):
        place(t.game, caller, "vatside-clinics", (x, 7))
    t.game.step(4)
    t.game.commit_commerce()
    for visitor in (t.one, t.two):
        assert t.owner.actions.interact_npc(visitor, iid)
        assert t.game.commit_commerce()
    place(t.game, t.a, HALL, (12, 6))
    # The second visitor can come up on either side of the desk.
    place(t.game, t.b, HALL, second)
    node = ward.dialogue[DOCTOR]
    for _ in range(260):
        t.game.step()
        for visitor in (t.one, t.two):
            before = t.game.core.dialogue.facts(visitor, node)
            assert not eligible_offers(node, before, "ask-name")
        t.game.commit_commerce()
        if t.owner.state.engine.instances[iid].state == "complete":
            break
    assert t.owner.state.engine.instances[iid].state == "complete"
    t.game.step(2)
    for visitor in (t.one, t.two):
        after = t.game.core.dialogue.facts(visitor, node)
        assert JOB in after.awaiting_pay and JOB not in after.completed
        assert evaluate(node, after, Random(0)).id == "mirror"
        assert t.owner.sim.street_body(visitor)["street"]["scene"] == "scene-mirror-lamp"


def visitor(ward: ContentTree, size: tuple[int, int]) -> Reader:
    r = Reader(ward, HALL, (13, 5), size, residents=True)
    r.game.core.contracts.state.engine.completed.setdefault(r.actor.id, set()).add(JOB)
    r.manager.touch(r.actor.id)
    r.session.needs_full_view = True
    for _ in range(5):
        r.advance()
    return r


def keys(r: Reader) -> set[str]:
    return {offer["key"] for offer in r.display.body.get("actions", ())}


@pytest.mark.parametrize("size", [(80, 24), (120, 36), (132, 50)])
@pytest.mark.parametrize("key,reply,phrase,second,coda", [
    ("g", "glint", "pillow", "p", "Can they see us?"),
    ("r", "twice", "smile", "n", "Two syllables"),
])
def test_the_return_to_the_rail(ward: ContentTree, size: tuple[int, int],
                                key: str, reply: str, phrase: str, second: str, coda: str) -> None:
    r = visitor(ward, size)
    before = r.player.chits_hand, r.player.xp, list(r.player.inventory)
    assert r.display.body["street"]["scene"] == "scene-mirror-lamp"
    assert "Ferrymen" in press(r, "e")
    assert "Say it again" in r.screen()
    question = press(r, "s")
    assert keys(r) == {"g", "r"} and "sky" in question and "twice" in question
    press(r, "escape")
    assert not r.player.progress.get("told")
    press(r, "e")
    press(r, "s")
    press(r, key)
    assert r.player.progress["told"] == {DOCTOR: [reply]}
    assert not keys(r).intersection({"g", "r"})
    press(r, "escape")
    street = r.display.body["street"]
    assert street["scene"] == "scene-mirror-" + reply and street["personal"]
    assert list(street["sheet"]) == [street["scene"]]
    press(r, "e")
    assert "Ferrymen" not in r.display.body["detail"]
    press(r, "s")
    assert not keys(r).intersection({"g", "r"})
    press(r, "escape")
    place(r.game, r.client, HALL, (6, 5))
    for _ in range(5):
        r.advance()
    assert r.display.body["street"]["scene"] == street["scene"]
    press(r, "e")
    assert keys(r) == {"m", key}
    assert phrase in press(r, key)
    press(r, "escape")
    # Later, the other side of the same rail. When the rail is in use
    # the hand and cup take precedence. Both stories still have a voice.
    r.player.progress["told"]["okafor"] = ["ask-copy"]
    r.manager.touch(r.actor.id)
    press(r, "e")
    press(r, "s")
    assert second in keys(r) and key not in keys(r)
    answer = press(r, second)
    assert coda in " ".join(answer.split()) and coda in r.display.body["detail"]
    press(r, "escape")
    assert r.display.body["street"]["scene"] == "scene-next-hand"
    assert (r.player.chits_hand, r.player.xp, r.player.inventory) == before
    saved = HeadlessServer(ward, character_state=state(r.game)).core.characters.players[r.player.id]
    assert saved.progress["told"][DOCTOR] == [reply]
    assert saved.progress["told"]["bedside"] == ["steady"]


def test_neighbour_and_failed_write_never_get_the_reflection(ward: ContentTree) -> None:
    r = visitor(ward, (80, 24))
    other = r.game.connect({"user_id": 2, "handle": "Etta界", "node_name": "Tray"})
    create(r.game, other, name="Etta界", card="none")
    place(r.game, other, HALL, (14, 6))
    press(r, "e")
    press(r, "s")
    act(r.game, r.client, Frame("key", {"k": "r", "t": 0}))
    assert r.game.commit_commerce(error=True)
    for _ in range(8):
        r.advance()
    assert not r.player.progress.get("told") and keys(r) == {"g", "r"}
    press(r, "escape")
    assert r.display.body["street"]["scene"] == "scene-mirror-lamp"
    press(r, "e")
    press(r, "s")
    press(r, "g")
    press(r, "escape")
    assert r.display.body["street"]["scene"] == "scene-mirror-glint"
    assert "sheet" not in r.manager.sim.street_body(other.session)["street"]
    data = r.game.core.dialogue.facts(other.session, ward.dialogue[DOCTOR])
    assert not eligible_offers(ward.dialogue[DOCTOR], data, "ask-name")
    assert not data.told.get(DOCTOR)


def test_one_desk_holds_the_cup_the_card_and_the_mirror(ward: ContentTree) -> None:
    r = visitor(ward, (80, 24))
    r.game.core.contracts.state.engine.completed[r.actor.id].add("sablier-commission-escort")
    r.player.progress.setdefault("met_talkers", []).append("vesper")
    r.manager.touch(r.actor.id)
    for _ in range(5):
        r.advance()
    assert "Ferrymen" in press(r, "e")
    assert {"l", "s", "m"} <= keys(r)
    for key in ("s", "r", "escape"):
        press(r, key)
    assert "Milk for the ward" in r.display.body["street"]["line"]
    assert "Milk for nights" in press(r, "e")
    for key in ("m", "w", "escape"):
        press(r, key)
    assert "Your name goes round" in r.display.body["street"]["line"]
    for key in ("e", "l", "f", "escape"):
        press(r, key)
    assert set(r.player.progress["told"][DOCTOR]) == {"twice", "warm", "whorl"}
    assert "Your name goes round" in r.display.body["street"]["line"]
    for pos, scene in (((13, 7), "ilse-whorl"), ((10, 6), "mirror-twice"), ((6, 5), "mirror-twice")):
        place(r.game, r.client, HALL, pos)
        for _ in range(5):
            r.advance()
        assert r.display.body["street"]["scene"] == "scene-" + scene
