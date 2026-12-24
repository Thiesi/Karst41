"""The Tin Halo is the last line of the opening (#220, beat 10)."""

from tests.character_helpers import create_in_the_opening, place
from tests.harness import FakeClient, HeadlessServer
from tests.server.test_350_4e_vesper_after_run import FIRST, talk


def redial(game: HeadlessServer, client: FakeClient) -> FakeClient:
    game.core.sessions.disconnect(client.session)
    game.commit_characters()
    caller = game.connect()
    game.step(2)
    assert caller.session.player_id == client.session.player_id
    return caller


def test_a_meeting_closes_the_saved_opening_as_well_as_the_live_one(game: HeadlessServer) -> None:
    caller = game.connect()
    create_in_the_opening(game, caller)
    player = game.core.characters.players[caller.session.player_id]
    assert player.progress["errand"]
    # Settle a different page before Vesper. A transfer can replace the
    # stored dict without stopping the speech runner.
    place(game, caller, "vatside-wake-hall", (34, 18))
    dialogue = game.core.dialogue
    contact = next(c for actor in game.core.world.zones["vatside-wake-hall"].actors.values()
                   if (c := dialogue.contact(caller.session, actor.id)) and c.talker == "okafor")
    dialogue.open(caller.session, contact, game.clock.now_tick())
    game.commit_commerce()
    assert caller.session.id in dialogue.menus
    dialogue.close(caller.session)
    assert talk(game, caller) in FIRST
    assert "errand" not in player.progress
    assert player.progress["opening"]["done"] and not player.progress["opening"]["queue"]
    place(game, caller, "vatside-wake-hall", (6, 5))
    caller = redial(game, caller)
    assert caller.session.id not in game.core.opening.states
    assert not game.core.opening.live(player.id)


def test_sign_off_on_the_way_then_finish_the_errand_without_a_runner(game: HeadlessServer) -> None:
    caller = game.connect()
    create_in_the_opening(game, caller)
    place(game, caller, "vatside-clinics", (2, 3))
    caller = redial(game, caller)
    player = game.core.characters.players[caller.session.player_id]
    assert player.progress["errand"]
    assert not game.core.opening.live(player.id)
    assert talk(game, caller) in FIRST
    assert "errand" not in player.progress


def test_a_failed_introduction_keeps_the_card(game: HeadlessServer) -> None:
    caller = game.connect()
    create_in_the_opening(game, caller)
    player = game.core.characters.players[caller.session.player_id]
    assert talk(game, caller, error=True) == ""
    assert player.progress["errand"] and game.core.opening.live(player.id)
    assert talk(game, caller) in FIRST
    assert "errand" not in player.progress


def test_old_arrival_with_a_meeting_and_a_stale_card(game: HeadlessServer) -> None:
    caller = game.connect()
    create_in_the_opening(game, caller)
    player = game.core.characters.players[caller.session.player_id]
    player.progress["met_talkers"] = ["vesper"]
    assert player.progress["errand"]
    caller = redial(game, caller)
    assert "errand" not in player.progress and player.progress["opening"]["done"]
    assert caller.session.id not in game.core.opening.states
