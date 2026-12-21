"""Game 13.4. Meet either person first. The grey glove isn't loot."""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.server.players import Player
from tests.character_helpers import place
from tests.combat.test_firing_view import play
from tests.presentation.budget import Caller
from tests.test_dialogue_runtime import press

HUB = "core-tram-hub"


@pytest.fixture(scope="module")
def hub() -> ContentTree:
    return load_content(Path("src/karst41/content"))


def wait_with_collector(c: Caller) -> str:
    zone = c.game.core.world.zones[HUB]
    worker = next(a for a in zone.actors.values() if a.name == "Fare collector")
    pos = c.game.core.world.free_tile(HUB, (worker.x+1, worker.y))
    place(c.game, c.client, HUB, pos)
    play(c)
    return play(c, "e", 4)


@pytest.mark.parametrize("cook_first", [False, True])
def test_13_4_find_the_glove_without_a_job(hub: ContentTree, cook_first: bool) -> None:
    c = Caller(hub, 80, 24, "256", HUB, presentation=True, start=(67, 5))
    p = c.game.core.characters.players[c.client.session.player_id]
    before = p.chits_hand, dict(p.standing), list(p.inventory)
    if not cook_first:
        assert "small grey glove" in " ".join(wait_with_collector(c).split())
        press(c.game, c.client, "t")  # no knowledge by guessing another caller's key
        assert "told" not in p.progress
        assert "noodle counter" in " ".join(play(c, "g", 3).split())
        play(c, "escape")
        place(c.game, c.client, HUB, (67, 5))
        play(c)
    assert c.display.body["street"]["scene"] == "scene-broth"
    assert "Read the number" in play(c, "e", 4)
    assert "broth stays" in " ".join(play(c, "h").split())
    assert "told" not in p.progress
    assert "Sixty-three" in play(c, "s", 4)
    assert Player.from_record(p.record()).progress["told"] == {"stall": ["sixty-three"]}
    assert "Read the number" not in c.display.previous.screen_text()
    play(c, "b")
    assert "Tell them where the glove is" in wait_with_collector(c)
    assert "Once for each hand" in " ".join(play(c, "t", 4).split())
    assert Player.from_record(p.record()).progress["told"]["hub-collector"] == ["hook"]
    play(c, "escape")
    assert "all ten fingers" in " ".join(play(c, "e", 4).split())
    play(c, "b")
    place(c.game, c.client, HUB, (67, 5))
    play(c)
    assert c.display.body["street"]["scene"] == "scene-hands"
    assert "The hook is bare" in c.display.body["street"]["line"]
    assert "the spoon" in " ".join(play(c, "e", 4).split())
    assert (p.chits_hand, p.standing, p.inventory) == before


def test_13_4_no_private_line_on_failed_commit_or_late_reply(hub: ContentTree) -> None:
    c = Caller(hub, 80, 24, "16", HUB, presentation=True, start=(67, 5))
    g, client = c.game, c.client
    p = g.core.characters.players[client.session.player_id]
    assert "Read the number" in play(c, "e", 4)
    press(g, client, "s")
    assert g.core.commerce.pending and "told" not in p.progress
    g.commit_commerce(error=True)
    play(c)
    assert "told" not in p.progress and "sixty-three" not in c.display.body["detail"].lower()
    press(g, client, "s")
    press(g, client, "b")
    g.commit_commerce()
    play(c)
    assert p.progress["told"] == {"stall": ["sixty-three"]}
    assert c.display.kind == "zone"
    assert "Sixty-three" in play(c, "e", 4)


def test_13_4_only_explicit_personal_exchanges_make_facts(hub: ContentTree) -> None:
    stall = hub.dialogue["stall"]
    bad = replace(stall.offers[0], when=("told stall hours",))
    problem = replace(stall, offers=(bad, *stall.offers[1:]))
    errors = validate(replace(hub, dialogue={**hub.dialogue, "stall": problem}))
    assert "stall has no tell reply" in str(errors)
