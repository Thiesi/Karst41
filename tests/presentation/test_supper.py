"""Game §13.4. What you did with your peas stays at your own place."""
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place, state
from tests.harness import HeadlessServer
from tests.presentation.test_plaza import press
from tests.world.test_on_foot import Reader

LOBBY = "terraces-lobby"
HOST = "lobby-host"
COUNTER = "stairwell-c-haskell"


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path("src/karst41/content"))


def guest(city: ContentTree, size: tuple[int, int]) -> Reader:
    r = Reader(city, LOBBY, (19, 16), size, residents=True)
    r.player.progress.update(opening={"hints": [], "done": True},
                             hints_seen=["shift-runs", "read-back"])
    for _ in range(10):
        r.advance()
    return r


def keys(r: Reader) -> set[str]:
    return {entry["key"] for entry in r.display.body.get("actions", ())}


@pytest.mark.parametrize("size", [(80, 24), (120, 36), (132, 50)])
@pytest.mark.parametrize("key,meal,title,scene,answer,heard,greeting", [
    ("l", "tram", "The last passenger", "scene-lines", "d", "driver", "saucer"),
    ("m", "mash", "Nothing left to count", "scene-soup", "m", "peace", "pot cooling"),
])
def test_the_lid_is_not_a_lease(
    city: ContentTree, size: tuple[int, int], key: str, meal: str, title: str, scene: str,
    answer: str, heard: str, greeting: str,
) -> None:
    r = guest(city, size)
    before = r.player.chits_hand, r.player.xp, list(r.player.inventory)
    assert r.display.body["street"]["scene"] == "scene-supper"
    street = r.screen()
    assert "Sit down" in street and "Woman with a pan" in street
    assert "☻ pan ~" not in street
    table = press(r, "e")
    assert "blue bowl" in table
    assert "FOR SALE under the salt" in table and "COME ANYWAY on the back" in table
    assert "chairs" in press(r, "t")
    assert "empty tin" in press(r, "n")
    notice = press(r, "r")
    assert "MAIL FOR" in notice and "ALL TENANTS" in notice and "comes for soup" in notice
    assert "tram cars" in press(r, "h")
    press(r, "s")
    assert keys(r) == {"l", "m"}
    press(r, "escape")
    assert not r.player.progress.get("told")
    press(r, "e")
    press(r, "s")
    screen = press(r, key)
    picture = "scene-crust" if meal == "tram" else "scene-spoonful"
    assert title in screen and r.display.body["keepsake"]["picture"] == picture
    assert not keys(r).intersection({"s", "l", "m"})
    press(r, "escape")
    assert r.display.body["street"]["scene"] == scene
    assert r.player.progress["told"] == {HOST: [meal]}
    press(r, "q")
    assert title in press(r, "j")
    press(r, "escape")
    press(r, "escape")
    place(r.game, r.client, "terraces-blocks", (76, 27))
    for _ in range(8):
        r.advance()
    assert r.display.body["focus"]["label"] == "Haskell"
    assert "Haskell" in press(r, "e")
    assert keys(r) == {"f", answer}
    press(r, answer)
    assert keys(r) == {"f"}
    press(r, "escape")
    place(r.game, r.client, LOBBY, (20, 16))
    for _ in range(8):
        r.advance()
    assert r.display.body["street"]["scene"] == scene
    words = press(r, "e")
    assert greeting in words and r.player.name in words
    assert not keys(r).intersection({"s", "l", "m"})
    assert (r.player.chits_hand, r.player.xp, r.player.inventory) == before
    again = HeadlessServer(city, character_state=state(r.game)).core.characters.players[r.player.id]
    assert again.progress["told"] == {HOST: [meal], COUNTER: [heard]}
    assert again.progress["print_order"] == [f"print:lobby-host:{meal}"]


def test_a_failed_save_and_a_neighbour_at_the_same_table(city: ContentTree) -> None:
    r = guest(city, (80, 24))
    other = r.game.connect({"user_id": 2, "handle": "Etta界", "node_name": "Supper"})
    create(r.game, other, name="Etta界", card="none")
    place(r.game, other, LOBBY, (21, 16))
    press(r, "e")
    press(r, "s")
    act(r.game, r.client, Frame("key", {"k": "l", "t": 0}))
    assert r.game.commit_commerce(error=True)
    for _ in range(8):
        r.advance()
    assert not r.player.progress.get("told") and not r.player.progress.get("print_order")
    assert keys(r) == {"l", "m"} and "keepsake" not in r.display.body
    press(r, "l")
    press(r, "escape")
    sim = r.manager.sim
    assert r.display.body["street"]["scene"] == "scene-lines"
    assert sim.street_body(other.session)["street"]["scene"] == "scene-supper"
    for key in ("e", "s", "m"):
        act(r.game, other, Frame("key", {"k": key, "t": 0}))
        r.game.commit_commerce()
        for _ in range(6):
            r.advance()
    page = sim.external_views[other.session.id][1]
    assert page["keepsake"]["reader"] == "Etta界" and page["keepsake"]["title"] == "Nothing left to count"
    assert "last passenger" not in str(page)
    act(r.game, other, Frame("key", {"k": "escape", "t": 0}))
    for _ in range(8):
        r.advance()
    assert sim.street_body(other.session)["street"]["scene"] == "scene-soup"
    assert r.display.body["street"]["scene"] == "scene-lines"
    saved = state(r.game)
    saved["players"].reverse()
    new = HeadlessServer(city, character_state=saved).core.characters
    assert new.players[other.session.player_id].progress["told"] == {HOST: ["mash"]}
    assert new.players[r.player.id].progress["told"] == {HOST: ["tram"]}
