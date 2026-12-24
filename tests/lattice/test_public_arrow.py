"""Game 6.1 and terminal UI 3. One tap in the last three ticks."""
import pytest

from karst41.server.lattice.presence import NEXT_ARROW_TICKS
from karst41.server.protocol import Frame
from tests.door.test_360_room_move_progress import make_runner, screen, view
from tests.fake_terminal import FakeTerminal
from tests.presentation.test_client_foundations import display

ROW = "lat-sodium-row"
BAR = "lat-sodium-row-c03"
LIGHTS = "lat-sodium-row-c04"
UPSTAIRS = "lat-sodium-row-c05"
TABS = "lat-sodium-row-c12"


def press(runner: tuple, key: str) -> None:
    _, game, caller, *_ = runner
    caller.send(Frame("key", {"k": key, "t": 0}))
    game.step()


def tap(runner: tuple, key: str = "right", left: int = 3) -> None:
    _, game, _, _, me = runner
    game.step(me.move_until - game.clock.now_tick() - left - 1)
    press(runner, key)


@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
def test_two_actual_links_with_one_early_arrow(size: tuple[int, int]) -> None:
    runner = make_runner(None)
    tree, game, caller, lat, me = runner
    model = display(tree, *size, tier="16" if size[0] == 80 else "truecolor")
    model.paint.pictures.sources = tree.pictures
    terminal = FakeTerminal(*size)

    def shown() -> str:
        return screen(model, view(runner), game.clock.now_tick(), *size, terminal=terminal)

    assert NEXT_ARROW_TICKS == 3
    press(runner, "right")
    duration, first = me.move_until - me.move_started, me.move_until
    assert duration > 4 and me.destination == (ROW, LIGHTS)
    assert "in the last 0.3 s" in shown()
    tap(runner, left=4)
    assert not me.next_arrow
    press(runner, "right")
    assert game.clock.now_tick() == first - 3 and me.cell == BAR
    assert me.move_until == first and me.destination == (ROW, LIGHTS)
    assert me.next_arrow and me.next_arrow.cell == UPSTAIRS
    text = shown()
    assert "Then Upstairs Line" in text and "Esc drops both" in text
    assert "House Lights  0.3 s" in text and "E uplink" not in text
    game.step(2)
    assert me.cell == BAR
    game.step()
    assert me.cell == LIGHTS and me.destination == (ROW, UPSTAIRS)
    assert me.move_started == first and me.move_until == first + duration and not me.next_arrow
    game.step(duration - 1)
    assert me.cell == LIGHTS
    game.step()
    assert me.cell == UPSTAIRS and not me.destination and not me.next_arrow
    arrived = shown()
    assert "Upstairs Line" in arrived and "Arrows links" in arrived
    assert "Then Upstairs Line" not in arrived and "E uplink" not in arrived
    assert not view(runner)["hint"].startswith("E ")  # No socket at this stop.
    logs = [line["text"] for f in game.frames_for(caller) if f.type == "log" for line in f.data["lines"]]
    for name in ("House Lights", "Upstairs Line"):
        assert logs.count("You enter " + name + ".") == 1

    # Go back one step and pair the next two. The real uplink is west of
    # the bar. Its key must reappear on arrival, never on the way there.
    uplink = "lat-sodium-row-c02"
    press(runner, "left")
    game.step(me.move_until - game.clock.now_tick())
    assert me.cell == LIGHTS
    press(runner, "left")
    tap(runner, "left")
    assert me.next_arrow and me.next_arrow.cell == uplink
    assert "Then Core uplink" in shown()
    game.step(me.move_until - game.clock.now_tick())
    assert me.cell == BAR and me.destination == (ROW, uplink)
    assert "E to Core" not in shown()
    game.step(me.move_until - game.clock.now_tick())
    assert me.cell == uplink and not me.destination and "E to Core" in shown()
    press(runner, "e")
    assert me.destination == ("lat-core", "lat-core-c09")


@pytest.mark.parametrize("stop", ["escape", "e", "hit", "rig", "turn", "pin", "disconnect"])
def test_a_late_tap_does_not_bind_the_next_action(stop: str) -> None:
    runner = make_runner(None)
    _, game, caller, lat, me = runner
    press(runner, "right")
    tap(runner)
    assert me.next_arrow
    if stop == "hit":
        me.hit_serial += 1
    elif stop == "pin":
        me.pinned_until = me.move_until + 1
    elif stop == "disconnect":
        game.core.sessions.disconnect(caller.session)
    else:
        press(runner, {"rig": "r", "turn": "down"}.get(stop, stop))
        if stop == "turn":
            assert me.next_arrow and me.next_arrow.cell == TABS
        else:
            assert not me.next_arrow
        if stop == "e":
            assert caller.session.id not in lat.encounters.menus
    game.step(15)
    if stop == "disconnect":
        assert me.player_id not in lat.presences
    else:
        assert me.cell == {"escape": BAR, "turn": TABS}.get(stop, LIGHTS)
        assert not me.destination and not me.next_arrow


def test_a_second_arrow_cannot_find_a_gate_a_hidden_cell_or_another_district() -> None:
    runner = make_runner(None)
    _, game, c, lat, me = runner
    # Public Sign Grid has a hidden branch below. Even knowing that
    # branch should not make it an eligible second step.
    press(runner, "down")
    assert me.destination == (ROW, "lat-sodium-row-c11")
    assert lat.reveal(game.core.characters.players[me.player_id], ROW, "lat-sodium-row-c19")
    tap(runner, "down")
    assert not me.next_arrow
    press(runner, "escape")
    me.cell = "lat-sodium-row-c06"
    press(runner, "right")
    tap(runner, "down")  # Public Quarter Tone, then gated Halo Security.
    assert not me.next_arrow and me.destination == (ROW, "lat-sodium-row-c07")
    press(runner, "escape")
    me.cell = "lat-sodium-row-c02"
    press(runner, "e")
    assert me.destination[0] == "lat-core"
    tap(runner)
    assert not me.next_arrow and "public link" not in view(runner)["hint"]


def test_dont_choose_a_room_until_you_arrive() -> None:
    runner = make_runner()
    _, game, caller, lat, me = runner
    press(runner, "up")
    assert me.room_destination == "room-1"
    tap(runner, "up")
    assert not me.next_arrow and "E room" not in view(runner)["hint"]
    press(runner, "e")
    assert caller.session.id not in lat.encounters.menus
    game.step(3)
    assert not me.room_destination and me.room == "room-1"
