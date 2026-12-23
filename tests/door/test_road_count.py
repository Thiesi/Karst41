"""Entities 1.11. The two wires are an exchange, not a second recruiter."""

from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from tests.character_helpers import place
from tests.combat.test_firing_view import play
from tests.presentation.budget import Caller

RADIO = "sodium-tin-halo", (31, 14)
STAGE = "sodium-row", (26, 20)


@pytest.fixture(scope="module")
def row() -> ContentTree:
    return load_content(Path("src/karst41/content"))


def listen(c: Caller, desk: tuple[str, tuple[int, int]]) -> str:
    place(c.game, c.client, *desk)
    play(c)
    return " ".join(play(c, "e", 4).split())


@pytest.mark.parametrize("stage_first", [False, True])
def test_1_11_the_two_ends_of_a_wire(row: ContentTree, stage_first: bool) -> None:
    zone, spot = STAGE if stage_first else RADIO
    c = Caller(row, 80, 24, "16", zone, presentation=True, start=spot)
    player = c.game.core.characters.players[c.client.session.player_id]
    player.standing["ferrymen"] = 10
    before = player.chits_hand, player.grade, dict(player.standing), list(player.inventory)
    if not stage_first:
        first = " ".join(play(c, "e", 4).split())
        assert "Standing +10" in first and "What record?" in first
        assert "Tell them what you heard" not in first
        assert "+30" in play(c, "p", 3)
        assert "+30 standing" in c.display.body["detail"]
        play(c, "s", 4)
        # At 80 columns the direction crosses two lines beside the radio.
        # Read the speech column alone, above the log, to check the whole
        # reply without inserting the next line of artwork between words.
        reply = c.display.body["detail"]
        assert "The stage west along the Row has the rest." in reply
        speech = " ".join("".join(cell.glyph for cell in line[35:-1])
                          for line in c.display.previous.cells[1:18])
        assert reply in " ".join(speech.split())
        play(c, "escape")
        stage = listen(c, STAGE)
    else:
        stage = play(c, "e", 4)
    assert "Play the road count" in stage
    assert "Again, Mum" in " ".join(play(c, "s", 4).split())
    assert "Ferrymen" in play(c, "w", 4)
    play(c, "b")
    first = listen(c, RADIO)
    assert "Standing +10" in first and "Tell them what you heard" in first
    assert "What record?" not in first
    assert "me at four" in " ".join(play(c, "e", 4).split())
    assert "Tell them what you heard" not in c.display.previous.screen_text()
    play(c, "escape")
    assert "all the way home" in " ".join(play(c, "e", 4).split())
    play(c, "escape")
    assert "Same child again" in listen(c, STAGE)
    assert (player.chits_hand, player.grade, player.standing, player.inventory) == before
    assert player.faction is None
