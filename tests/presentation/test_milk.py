"""Game 13.4. One familiar face, two tastes. The delivery stays a delivery."""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.server.dialogue import Facts, eligible_offers
from karst41.server.players import Player
from karst41.server.rules.character import UNREAD
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def ward() -> ContentTree:
    return load_content(Path(__file__).parents[2] / "src/karst41/content")


def test_only_a_signed_courier_gets_a_cup(ward: ContentTree) -> None:
    doctor = ward.dialogue["vantongeren"]
    paid = Facts(completed=frozenset({"sablier-commission-escort"}))
    for other in (Facts(), replace(paid, archetype=UNREAD), replace(paid, completed=frozenset(),
                                                                  contracts={"sablier-commission-escort": 1})):
        assert not eligible_offers(doctor, other, "ask-earlier")
    assert {o.hotkey for o in eligible_offers(doctor, paid, "ask-earlier")} == set("wnt")


def test_the_doctors_chair_keeps_the_eight_choice_limit(ward: ContentTree) -> None:
    node = ward.dialogue["vantongeren"]
    assert not [p for p in validate(ward) if "talk page" in p.message]
    for archetype in (UNREAD, "operator"):
        for answers in ([], ["warm"], ["aside"], ["warm", "aside"]):
            facts = Facts(archetype=archetype, told={node.id: answers})
            page = eligible_offers(node, facts)
            assert len(page) == (8 if answers else 7)
            keys = {o.hotkey for o in page}
            assert ("i" if archetype == UNREAD else "s") in keys
            assert not {"a", "p"} <= keys
    # Remove just the explicit exclusion. An old record could say both.
    offers = tuple(replace(o, when=("told vantongeren warm",)) if o.ref == "pencil" else o
                   for o in node.offers)
    bad = replace(ward, dialogue={**ward.dialogue, node.id: replace(node, offers=offers)})
    assert any("9 offers" in p.message for p in validate(bad))


@pytest.mark.parametrize("size,key,memory,cup,answer", [
    ((80, 24), "w", "warm", "Your name", "on the motor"),
    ((80, 24), "n", "aside", "Tea so dark", "Tea. Black."),
    ((132, 50), "n", "aside", "Tea so dark", "Tea. Black."),
])
def test_milk_is_a_preference_you_can_leave_undecided(
        ward: ContentTree, size: tuple[int, int], key: str, memory: str, cup: str, answer: str) -> None:
    r = Reader(ward, "vatside-wake-hall", (12, 6), size=size, residents=True)
    r.game.core.contracts.state.engine.completed.setdefault(r.actor.id, set()).add("sablier-commission-escort")
    r.manager.touch(r.actor.id)  # As on other committed changes of dialogue facts.
    r.session.needs_full_view = True
    r.advance()

    def read(key: str) -> None:
        r.go(key)
        for _ in range(3):
            r.advance()

    def options() -> set[str]:
        return {offer["key"] for offer in r.display.body["actions"]}

    assert "Milk for the ward" in r.display.body["street"]["line"]
    read("e")
    assert "Milk for nights" in r.screen() and "m" in options()
    read("m")
    assert options() == set("wnt") and "smell of milk" in r.display.body["detail"]
    assert all(word in r.screen() for word in ("chin", "smell", "milk", "sip", "away", "cool"))
    assert "You might like milk" not in r.screen()
    read("t")
    assert "m" in options()
    read("m")
    assert options() == set("wnt")
    read(key)
    assert r.display.body["keepsake"]["picture"] == "scene-enamel"
    assert "Kept in your journal" in r.screen() and r.screen().count(r.player.name) >= 2
    assert "Esc/B" in r.screen() and "[M]" in r.screen()
    # The next question changes before you get up from the chair.
    new, other, word = ("p", "a", "stripes") if key == "w" else ("a", "p", "sugars")
    assert new in options() and other not in options()
    for action in r.display.body["actions"]:
        assert f"[{action['key'].upper()}]" in r.screen()
        assert action["label"] in r.screen()
    read(new)
    assert word in r.display.body["detail"] and word in " ".join(r.screen().split())
    read("escape")
    assert cup in r.display.body["street"]["line"]
    restored = Player.from_record(r.player.record())
    assert restored.progress["print_order"] == ["print:vantongeren:" + memory]
    saved = restored.progress["told"]["vantongeren"]
    assert memory in saved and len(set(saved) & {"warm", "aside"}) == 1
    read("e")
    assert answer in r.game.core.dialogue.menus[r.session.id].line
    read("m")
    assert not options() & set("wnt")
    assert new in options() and other not in options()
    read(new)
    assert word in r.display.body["detail"]
