"""UI 11 and game 9.1. A page is local. A reply is a private transaction."""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.door.cells import display_width
from karst41.server.protocol import Frame, encode
from tests.character_helpers import place
from tests.presentation.test_city_diagram import BLOCK, CLINIC, HALO
from tests.presentation.test_crew_paper import JOBS
from tests.server.test_316_g1_night_jobs import take
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2] / "src/karst41/content")


def carrying(city: ContentTree, index: int, size: tuple[int, int]) -> Reader:
    r = Reader(city, HALO, (34, 11), size, residents=True)
    pid, owner = r.session.player_id, r.game.core.contracts
    owner.state.engine.completed.setdefault(pid, set()).update(JOBS[:index])
    r.player.progress["wake_combat"] = "skipped"
    iid = take(r.game, r.client, owner, pid, JOBS[index])
    job = owner.state.engine.instances[iid]
    if not index:
        place(r.game, r.client, BLOCK, (71, 25))
    for step in range(1 if index else 3):
        owner.actions.perform(r.session, iid, job.stages[step].targets[0])
        if step == 1:
            r.game.step(50)
            r.pump()
        assert r.game.commit_commerce()
    r.advance()
    return r


@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
def test_a_sealed_delivery_and_the_person_who_knows_what_it_means(
        city: ContentTree, index: int, size: tuple[int, int]) -> None:
    r = carrying(city, index, size)
    display = r.display
    before = r.manager.players[r.session.player_id].inventory.copy()
    action = display.body["objective"]["inspect"]
    r.go("q")
    r.advance()
    # Readable even in the beat immediately after collecting the parcel.
    assert "H " + action in r.screen()
    view = display.body["study"]
    assert view["turns"][0][0] == action and not view["heard"]
    assert len(encode(Frame("view", {"rev": 1, "kind": "menu", "body": display.body}))) < 16384
    for i, key in enumerate(("h", "enter", "right")):
        r.go(key)
        r.advance()
        assert display.hand_turn == i and "_turn" not in display.body
        text = r.screen()
        assert view["name"] in text and "Esc/B put back" in text
        label, line = view["turns"][i]
        assert label in text and all(word in text for word in line.split())
        assert all(display_width(s) == size[0] for s in text.splitlines())
        if i == 1 and index:
            assert view["reader"] in text and "VALUE" in text
        if i == 2:
            assert all(word in text for word in view["note"].split())
        for wrong in ("w", "d", "x", "q", "f", "y"):
            assert display.key(wrong, r.now()) == []
    r.go("enter")
    assert display.hand_turn is None and display.body["study"] == view
    r.go("b")
    place(r.game, r.client, CLINIC if index else BLOCK, (17, 3) if index else (70, 25))
    r.advance()
    r.go(",")
    r.go("e")
    r.advance()
    assert ("Complaints clerk" if index else "Mrs. Oduya") in display.body["title"]
    choice = "k" if index else "s"
    assert choice in {a["key"] for a in display.body["actions"]}
    r.go(choice)
    r.advance()
    assert choice not in {a["key"] for a in display.body["actions"]}
    assert ("Somebody wants you found." if index else "Saves the other person") in display.body["detail"]
    assert before == r.manager.players[r.session.player_id].inventory
    r.go("b")
    r.go("i")
    for _ in display.body["rows"]:
        if "study" in display.body:
            break
        r.go("down")
    reread = display.body["study"]
    assert reread["heard"] and reread["note"] != view["note"]
    assert reread["name"] == view["name"]
    r.go("H")
    r.go("left")
    r.advance()
    assert display.hand_turn == 2
    assert all(word in r.screen() for word in reread["note"].split())
    assert before == r.manager.players[r.session.player_id].inventory
    # Losing custody or leaving the menu puts the page away.
    rev = display.revision
    display.receive(Frame("delta", {"base": rev, "rev": rev+1,
                                   "ops": [{"op": "remove", "path": "/body/study"}]}), r.now())
    assert display.hand_turn is None and not display.resync_pending


def test_a_bad_close_up_cannot_ship(city: ContentTree) -> None:
    key = "story_stuck_door_package"
    item = city.items[key]
    study = item.study
    assert study
    invalid = replace(study, picture=replace(study.picture, rows=study.picture.rows[:-2]),
                      turns=study.turns[:2], reply="other", invitation="   ", memory="long " * 34)
    tree = replace(city, items={**city.items, key: replace(item, study=invalid)})
    problems = [p.message for p in validate(tree) if "study" in p.message]
    assert len(problems) == 5, problems
