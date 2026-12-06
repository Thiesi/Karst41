"""Deterministic inputs through the production character core."""

from copy import deepcopy
from typing import Any
from karst41.server.protocol import Frame
from tests.harness import FakeClient, HeadlessServer


def act(game: HeadlessServer, client: FakeClient, frame: Frame) -> None:
    if frame.type == "intent" and frame.data.get("name") == "menu_select":
        frame = Frame("intent", {"request_id": f"test-{game.clock.now_tick()}", "expected_revision": client.session.view_revision, **frame.data})
    client.send(frame)
    game.step(2)


def read_record(game: HeadlessServer, client: FakeClient) -> None:
    """Open the decant record over the hall, as E at the street door does."""
    game.step()
    assert game.core.characters.open_record(client.session, "door")
    game.step(2)


def create_in_the_opening(game: HeadlessServer, client: FakeClient, name: str = "Noor") -> None:
    """Character creation with the opening still live (unlike `create`)."""
    manager = game.core.characters
    game.step()
    manager.take_card(client.session, "unmoored")
    assert manager.open_record(client.session, "door")
    game.step(4)
    act(game, client, Frame("intent", {"name": "menu_select", "args": {}}))
    act(game, client, Frame("line", {"id": manager.wakes[client.session.id].prompt_id, "text": name}))
    game.commit_characters()
    game.step()
    game.commit_characters()
    player = manager.players[client.session.player_id]
    assert player.name == name and not player.progress["opening"].get("done")


def create(game: HeadlessServer, client: FakeClient, archetype: int = 1, name: str = "", card: str = "unmoored", commit: bool = True) -> list[dict[str, Any]]:
    """The S48 opening's direct path: take a card at the table, open the
    decant record (as E at the door would), choose a template and a name."""
    manager = game.core.characters
    # The direct creation path (#220 section 7): the opening's script is
    # finished first, so a test's character carries no scripted lines,
    # errand or one-time hints, and no voice budget spent. The scene has
    # its own tests.
    opening = getattr(game.core, "opening", None)
    state = opening.states.get(client.session.id) if opening else None
    if state is not None:
        opening.finish(state)
        client.session.voice_tick = None
    game.step()
    manager.take_card(client.session, card)
    assert (manager.open_record(client.session, "door")
            or manager.wakes[client.session.id].stage == "record"), "no unread body to read a record for"
    # Four ticks: the same count the pre-S48 menus took (briefing skip and
    # card select), so tick-stamped fixtures such as the S43 traces still line up.
    game.step(4)
    for _ in range(archetype):
        act(game, client, Frame("intent", {"name": "menu_cursor", "args": {"delta": 1}}))
    act(game, client, Frame("intent", {"name": "menu_select", "args": {}}))
    wake = manager.wakes[client.session.id]
    act(game, client, Frame("line", {"id": wake.prompt_id, "text": name}))
    if not commit:
        return []
    effects = game.commit_characters()
    game.step()
    game.commit_characters()
    player = manager.players.get(client.session.player_id)
    if player is not None:
        player.progress.pop("opening", None)
    return effects


def state(game: HeadlessServer) -> dict[str, Any]:
    manager = game.core.characters
    return deepcopy({"players": [p.record() for p in manager.players.values() if p.id not in manager.unread_ids],
                     "identities": manager.identities,
                     "serial": manager.serial, "cap": manager.cap,
                     "items": [item.record() for item in manager.items.values()]})


def place(game: HeadlessServer, client: FakeClient, zone_id: str, tile: tuple[int, int]) -> None:
    manager = game.core.characters
    avatar = manager.sim.avatars[client.session.user_id]
    if avatar.actor.zone:
        game.core.world.zones[avatar.actor.zone].deactivate(client.session.id, game.clock.now_tick())
    game.core.world.enter(avatar.actor, zone_id, tile)
    avatar.zone = client.session.subscribed = zone_id
    game.core.world.zones[zone_id].activate(client.session.id, game.clock.now_tick())
    game.step()
