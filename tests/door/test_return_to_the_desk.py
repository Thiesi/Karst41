"""A personal meeting, a question on return and the other side of a card."""

from dataclasses import replace
from itertools import product
from pathlib import Path
from random import Random

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.schema import Offer
from karst41.content.validate import _offer_rows, validate
from karst41.server.dialogue import Facts, eligible_offers, evaluate
from karst41.server.rules.character import UNREAD
from karst41.server.players import Player
from karst41.server.protocol import Frame
from tests.character_helpers import create, place
from tests.presentation.test_plaza import press
from tests.test_s48b_hub_cast import COUNTERS, near
from tests.world.test_on_foot import Reader

HALL = "vatside-wake-hall"
HALO = "sodium-tin-halo"
DOCTOR = "vantongeren"


@pytest.fixture(scope="module")
def ward() -> ContentTree:
    return load_content(Path("src/karst41/content"))


def test_a_meeting_and_a_reply_cannot_save_the_same_row_twice(ward: ContentTree) -> None:
    node = ward.dialogue[DOCTOR]
    page = [o for o in node.offers if not o.follow]
    assert _offer_rows(page) == 8
    for named, met, warm, aside in product((False, True), repeat=4):
        facts = Facts(archetype="ghost" if named else UNREAD, met=frozenset({"vesper"} if met else ()),
                      told={DOCTOR: tuple(s for s, yes in (("warm", warm), ("aside", aside)) if yes)})
        assert len(eligible_offers(node, facts)) <= 8
    overlap = ("met vesper", "told vantongeren warm")
    opposite = tuple("not_" + condition for condition in overlap)
    rows = [Offer("ask", "One", k, "tea") for k in "abcdefgh"]
    rows += [replace(rows[0], when=pair) for pair in (overlap, opposite)]
    assert _offer_rows(rows) == 9
    bad = replace(node, offers=(*node.offers, replace(rows[0], hotkey="z", asks="One more?")))
    assert any("9 offers" in str(problem) for problem in
               validate(replace(ward, dialogue={**ward.dialogue, DOCTOR: bad})))


def test_only_a_public_speaker_can_answer_with_a_gesture(ward: ContentTree) -> None:
    node = ward.dialogue[DOCTOR]
    recruit, *others = node.offers
    assert recruit.kind == "recruit"
    bad = replace(node, offers=(replace(recruit, narrated=True), *others))
    assert any("a narrated reply" in str(problem) for problem in
               validate(replace(ward, dialogue={**ward.dialogue, DOCTOR: bad})))


def test_the_doctor_knows_the_way_back_and_still_warns_of_danger(ward: ContentTree) -> None:
    node = ward.dialogue[DOCTOR]
    met = Facts(met=frozenset({DOCTOR, "vesper"}), completed=frozenset({"vesper-night-drones"}))
    assert evaluate(node, met, Random(0)).id == "home"
    held = replace(met, told={"bedside": ("steady",)})
    assert evaluate(node, held, Random(0)).id == "chair"
    assert evaluate(node, replace(held, marked=True), Random(0)).id == "marked"
    assert evaluate(node, replace(held, enemy=True), Random(0)).id == "enemy"


@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
@pytest.mark.parametrize("key,reply,phrase", [("f", "whorl", "six washes"), ("x", "corner", "shut it again")])
def test_the_second_card_belongs_to_the_returning_visitor(
        ward: ContentTree, size: tuple[int, int], key: str, reply: str, phrase: str) -> None:
    r = Reader(ward, HALL, (13, 5), size, residents=True)
    g = r.game
    node = ward.dialogue[DOCTOR]

    def offers() -> set[str]:
        return {action["key"] for action in r.display.body["actions"]}

    assert "Ask about Vesper" in press(r, "e")
    assert "v" in offers() and "l" not in offers()
    assert "Who" in press(r, "v") and "I find out who lasted." in r.display.body["detail"]
    press(r, "b")
    place(g, r.client, HALO, (34, 12))
    for _ in range(30):
        r.advance()
    zone = g.core.world.zones[HALO]
    broker = next(a for a in zone.actors.values() if a.behaviour.get("template") == COUNTERS["vesper"])
    place(g, r.client, HALO, near(zone, broker.position))
    r.advance()
    assert "Vesper" in press(r, "e")
    assert "vesper" in r.player.progress["met_talkers"]
    press(r, "b")

    other = g.connect({"user_id": 88, "handle": "Other", "node_name": "Test"})
    create(g, other, name="Clove", card="none")
    place(g, other, HALL, (14, 6))
    place(g, r.client, HALL, (13, 5))
    r.advance()
    assert "How do you keep count?" in press(r, "e")
    assert "l" in offers() and "v" not in offers()
    question = press(r, "l")
    assert "Leave a thumbprint" in question and "Take my card back" in question
    assert offers() == {"f", "x"}

    r.client.send(Frame("key", {"k": key, "t": 0}))
    g.step()
    assert g.commit_commerce(error=True)
    for _ in range(5):
        r.advance()
    assert reply not in r.player.progress.get("told", {}).get(DOCTOR, ())
    assert offers() == {"f", "x"}
    answer = press(r, key)
    detail = r.display.body["detail"]
    assert answer.count(detail[:14]) == 1
    delivered = next(line for line in r.display.logs if line.get("id") == r.display.body["said"])
    assert delivered["text"] == detail and delivered["kind"] == "system" and not delivered.get("speaker")
    assert Player.from_record(r.player.record()).progress["told"][DOCTOR] == [reply]
    assert not offers().intersection({"v", "l", "f", "x"})
    view = press(r, "escape")
    street = r.display.body["street"]
    assert street["scene"] == "scene-ilse-" + reply and street["personal"] and street["sheet"]
    assert "TINHALO" in view.replace(" ", "")
    assert r.player.name in "\n".join(view.splitlines()[1:11]) and street["line"] in view
    visitor_street = r.manager.sim.views[other.session.id].previous["body"]["street"]
    assert "sheet" not in visitor_street and "ilse" not in visitor_street.get("scene", "")
    help_page = press(r, "?")
    assert "THIS SCREEN" in help_page and "KEYS" in help_page
    cover = "\n".join(help_page.splitlines()[1:15])
    if size[1] == 50:
        assert "TINHALO" in cover.replace(" ", "") and r.player.name in cover
        assert "Clove" not in cover
    else:
        assert "TINHALO" not in cover.replace(" ", "")
    assert street["scene"] not in r.display.paint.pictures.sources
    press(r, "escape")
    press(r, "e")
    assert phrase in r.display.body["detail"]
    visitor = g.core.dialogue.facts(other.session, node)
    assert "vesper" not in visitor.met and not visitor.told.get(DOCTOR)
    assert {o.hotkey for o in eligible_offers(node, visitor)}.intersection({"v", "l"}) == {"v"}
