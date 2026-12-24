"""The opening at the pace of the caller, including a long look at the ceiling."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.door.doorinfo import DoorInfo
from karst41.door.model import Display
from karst41.server.protocol import Frame
from tests.character_helpers import act, place
from tests.characters.test_s48c1b_lessons import approach, fight
from tests.harness import FakeClient, HeadlessServer
from tests.test_dialogue_runtime import press

HALL = "vatside-wake-hall"


@pytest.fixture(scope="module")
def ward() -> ContentTree:
    return load_content(Path("src/karst41/content"))


def view(game: HeadlessServer, client: FakeClient) -> dict[str, Any]:
    return game.core.characters.sim.views[client.session.id].previous["body"]


@pytest.mark.parametrize("w,h,tier", [(80, 24, "16"), (100, 30, "256"), (132, 50, "truecolor")])
def test_4_walk_at_your_own_pace(ward: ContentTree, info: DoorInfo, w: int, h: int, tier: str) -> None:
    game = HeadlessServer(ward, character_state={})
    caller = game.connect(width=w, height=h)
    session = caller.session
    display = Display(replace(info, width=w, height=h, color_depth=tier), presentation=True)
    manager = game.core.characters

    def read(ticks: int = 2) -> str:
        game.step(ticks)
        now = game.clock.now_tick() * .1
        for frame in game.frames_for(caller):
            display.receive(frame, now)
        display.render(now)
        return " ".join(display.previous.screen_text().split())

    first = read()
    assert "FIRST STEPS" in first and "E feel the rail" in first
    assert "on_foot" not in display.body
    assert not manager.sim.ways(HALL, session)
    press(game, caller, "e")
    close = read()
    assert display.body["still"]["picture"] == "scene-grip"
    assert {"h", "v", "o", "t"} == {a["key"] for a in display.body["actions"]}
    assert "Two pulses." in close and "Hold on" in close
    rail = next(line for line in display.logs if 'Two pulses.' in line.get('text', ''))
    assert rail['kind'] == 'system' and not rail.get('speaker') and 'Gurney rail:' not in rail['text']
    press(game, caller, "t")
    assert "LEASE OF LABOUR" in read()
    press(game, caller, "v")
    assert "a laugh" in read()
    press(game, caller, "s")  # The later reply has no effect on a provisional body.
    assert "a laugh" in read()
    assert not game.commit_commerce()
    assert "told" not in manager.players[session.player_id].progress
    assert "bedside" in manager.wakes[session.id].met
    press(game, caller, "b")
    floor = read(240)
    assert "FIRST STEPS" in floor and "↓ Cards" in floor and "→ Desk" in floor
    assert "Ask who names you" in floor and "E feel the rail" not in floor
    place(game, caller, HALL, (11, 5))
    near = read()
    assert "E ask the doctor" not in near
    assert view(game, caller)["focus"]["label"] != "Dr. Ilse Vantongeren"
    assert "Look for glasses" in near or "E look in drawer" in near
    place(game, caller, HALL, (13, 5))
    press(game, caller, "e")
    assert "Who names us?" in read() and "Sablier terms" not in display.previous.screen_text()
    press(game, caller, "m")
    read()
    # Read the prose column only. A line break can have a face on its left.
    rows = display.previous.screen_text().splitlines()
    start, left = next((i, row.index("A pattern")) for i, row in enumerate(rows) if "A pattern" in row)
    answer = " ".join(" ".join(row[left:-1] for row in rows[start:start+6]).split())
    assert next(line.text for line in ward.dialogue["vantongeren"].lines if line.id == "ask-earlier") in answer
    press(game, caller, "j")
    assert not game.core.factions.menus and not game.commit_commerce()
    press(game, caller, "b")
    place(game, caller, HALL, (8, 10))
    assert view(game, caller)["street"]["scene"] == "scene-rack"
    press(game, caller, "e")
    first_card = read()
    assert "One card" in first_card and "Start at +10 standing." in first_card
    act(game, caller, Frame("intent", {"name": "menu_select", "args": {}}))
    assert "Halvard-Ostrom card" in read()
    assert manager.players[session.player_id].standing.get("halvard", 0) == 0
    press(game, caller, "e")
    assert "At naming, +10" in read()
    assert not manager.menu_open(session)
    # From the doctor's elbow the steel door is out of sight. The turn
    # must work even if you reached the wall first or walked past it.
    for x, y, direction in ((13, 5, "↓"), (19, 5, "↓"), (17, 10, "↓"),
                            (18, 12, "↓"), (19, 13, "↓"), (19, 15, "↑"), (6, 18, "↑")):
        place(game, caller, HALL, (x, y))
        edge = read()
        assert f"{direction} to the gold stripe" in edge and "Then right to RANGE" in edge
        assert ("E ask the doctor" in edge) == (x == 13)
        if x == 13:
            assert view(game, caller)["focus"]["label"] == "Dr. Ilse Vantongeren"
    for x in (4, 17, 19):
        place(game, caller, HALL, (x, 14))
        assert "→ through the door" in read()
    place(game, caller, HALL, (34, 15))
    screen = read()
    assert view(game, caller)["street"]["scene"] == "scene-chair"
    assert "J practice" in screen
    assert view(game, caller)["jack_focus"]["id"] == "wake-terminal"
    assert sum(label == "Clinic Row" for _, _, label in view(game, caller)["street"]["labels"]) <= 1
    press(game, caller, "e")
    read()
    act(game, caller, Frame("intent", {"name": "menu_select", "args": {}}))
    assert "CARD Halvard-Ostrom / +10 standing" in read()
    assert manager.unread(session.player_id) and not manager.card_taken(session.user_id)


def test_4_the_other_side_of_the_bed_needs_beas_lesson_and_a_commit(ward: ContentTree) -> None:
    from karst41.server.players import Player
    from tests.presentation.test_plaza import press as key
    from tests.world.test_on_foot import Reader
    r = Reader(ward, HALL, (6, 5))
    key(r, "e")
    assert {a["key"] for a in r.display.body["actions"]} == {"m"}
    key(r, "escape")
    r.player.progress["told"] = {"okafor": ["ask-copy"]}
    r.game.core.dialogue.forget(r.session)
    key(r, "e")
    assert {a["key"] for a in r.display.body["actions"]} == {"s", "m"}
    r.client.send(Frame("key", {"k": "s", "t": 0}))
    r.game.step()
    r.game.commit_commerce(error=True)
    for _ in range(6):
        r.advance()
    assert "bedside" not in r.player.progress["told"] and "keepsake" not in r.display.body
    paper = key(r, "s")
    assert r.display.body["keepsake"]["picture"] == "scene-next-hand" and "Q then J" in paper
    assert {a["key"] for a in r.display.body["actions"]} == {"c", "m"}
    assert "[C]" in paper and "[M]" in paper and paper.count("You tell them.") == 1
    assert sum(line["text"].startswith("You tell them.") for line in r.display.logs) == 1
    assert "grip" in key(r, "c")
    key(r, "escape")
    assert r.display.body["street"]["scene"] == "scene-next-hand"
    assert r.display.body["street"]["personal"]
    assert not any(line.get("speaker") == "Gurney rail" for line in r.display.logs)
    assert Player.from_record(r.player.record()).progress["told"]["bedside"] == ["steady"]
    key(r, "q")
    assert "The other side of the bed" in key(r, "j")


def test_4_the_last_shot_is_not_a_request_for_another_target(ward: ContentTree) -> None:
    game = HeadlessServer(ward, character_state={})
    caller = game.connect()
    game.step(2)
    approach(game, caller)
    assert view(game, caller)["street"]["scene"] == "scene-range"
    assert "PISTOL / LOAN" in view(game, caller)["street"]["direction"]
    fight(game, caller)
    game.step(20)
    for _ in range(10):
        press(game, caller, "f")
    lines = [line["text"] for line in caller.session.log_ring]
    assert not any("Select a visible target" in text for text in lines)
    assert game.core.characters.wakes[caller.session.id].lessons["drone"] == "done"
    wake = game.core.characters.wakes[caller.session.id]
    assert wake.punches().endswith("H")
    assert "grip" not in view(game, caller)["street"]
    street = view(game, caller)["street"]
    assert street["range_copy"] == wake.punches()
    assert sum("strip of paper" in line for line in lines) == 1

    from tests.fake_terminal import FakeTerminal
    from tests.presentation.test_client_foundations import display
    model = display(ward, 80, 24, tier='16')
    terminal = FakeTerminal(80, 24)
    for frame in game.frames_for(caller):
        model.receive(frame, 20)
    terminal.write(model.render(20.3)[0])
    page = terminal.screen_text()
    marks = ''.join('■' if mark == 'H' else '│' for mark in wake.punches())
    assert 'PAPER  ' + marks in page and '■ hit   │ miss' in page
    assert 'DRONE DOWN' in page and 'Full HP at signing' in page
    assert 'YOU CAN STOP' not in page and 'picks the drone' not in page
    place(game, caller, HALL, (6, 6))
    game.step(2)
    assert 'range_copy' not in view(game, caller)["street"]


def test_4_take_the_address_past_the_optional_jack(ward: ContentTree) -> None:
    from tests.character_helpers import create_in_the_opening

    game = HeadlessServer(ward, character_state={})
    caller = game.connect()
    create_in_the_opening(game, caller)
    place(game, caller, HALL, (35, 17))
    body = view(game, caller)
    assert body["focus"]["label"] == "Nurse Bea Okafor"
    assert "E ask Bea the way" in body["street"]["direction"]
    for x in (37, 38):
        place(game, caller, HALL, (x, 16))
        body = view(game, caller)
        assert body["focus"]["id"] == "to-clinics"
        assert body["street"]["scene"] == "scene-ward-door"
        assert body["street"]["night"] and "Wreckage" in body["street"]["line"]
        assert list(body["street"]["sheet"]) == ["scene-ward-door"]
        assert body["street"]["direction"] == [
            "TO THE TIN HALO", "E to Clinic Row", "Across the Plaza", "Take the Neon Stair"]
    press(game, caller, "e")
    game.step(2)
    assert view(game, caller)["me"]["zone"] == "vatside-clinics"


@pytest.mark.parametrize("w,h,tier", [(80, 24, "16"), (120, 36, "256"), (132, 50, "truecolor")])
def test_4_the_pistol_knows_before_you_sign(
        ward: ContentTree, w: int, h: int, tier: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from karst41.server.wake import Wake
    from tests.characters.test_s48c1b_lessons import drone_of
    from tests.fake_terminal import FakeTerminal
    from tests.presentation.test_client_foundations import display

    game = HeadlessServer(ward, character_state={})
    caller = game.connect(width=w, height=h)
    neighbour = game.connect({"user_id": 2, "handle": "Hatch界"}, width=w, height=h)
    game.step(2)
    approach(game, caller)
    place(game, neighbour, HALL, (24, 14))
    game.step(3)
    manager = game.core.characters
    pid = caller.session.player_id
    actor = game.core.world.actors[pid]
    wake = manager.wakes[caller.session.id]
    assert drone_of(game, neighbour.session.player_id)
    actor.target = drone_of(game, pid).id
    combat = game.core.combat
    combat.fire(pid)
    assert not wake.punches() and not wake.lessons.get('fired')
    assert "grip" not in view(game, caller)["street"]
    game.step(20)
    # Force just our two rolls. The rest of the zone runs normally.
    for roll, expected in ((.999, "M"), (0., "MH")):
        for tick in range(60):
            with monkeypatch.context() as mp:
                mp.setattr(game.core.world.zones[HALL].rng, 'random', lambda: roll)
                combat.fire(pid)
            game.step()
            if wake.punches() == expected:
                break
        assert wake.punches() == expected
        assert actor.behaviour["last_shot"][-1] == ("Hit" if expected.endswith('H') else "Miss")
    game.step(2)
    assert view(game, caller)["street"]["grip"] == "MH"
    assert "grip" not in view(game, neighbour)["street"]
    assert "PISTOL / LOAN" in view(game, neighbour)["street"]["direction"]
    assert not manager.wakes[neighbour.session.id].punches()

    model = display(ward, w, h, tier=tier)
    terminal = FakeTerminal(w, h)
    for frame in game.frames_for(caller):
        model.receive(frame, 20)
    terminal.write(model.render(20.3)[0])
    page = terminal.screen_text()
    assert "│■  HIT" in page and "YOU CAN STOP" in page and "B return pistol" in page
    assert "picks the drone" not in page
    if h == 50:
        assert "TRIGGER RECORD" in page
    press(game, caller, "b")
    game.step(2)
    assert any("strip of paper" in line["text"] for line in caller.session.log_ring)
    assert "grip" not in view(game, caller)["street"]
    assert view(game, caller)["street"]["range_copy"] == "MH"
    assert "range_copy" not in view(game, neighbour)["street"]
    for frame in game.frames_for(caller):
        model.receive(frame, 21)
    terminal.write(model.render(21.3)[0])
    assert "PAPER  │■" in terminal.screen_text() and "YOU CAN STOP" not in terminal.screen_text()
    assert drone_of(game, pid) is None and drone_of(game, neighbour.session.player_id)
    assert not any("strip of paper" in line["text"] for line in neighbour.session.log_ring)
    restored = Wake.restore(manager.identities[caller.session.user_id]["wake"])
    assert restored.punches() == "MH" and restored.lessons["drone"] == "skipped"
    restored.stage = "name"
    restored.card = "halvard"
    model.receive(Frame("view", {"rev": 999, **restored.body(ward, "Hatch界", w, h)}), 22)
    terminal.write(model.render(22.5)[0])
    paper = " ".join(terminal.screen_text().split())
    assert "RANGE │■" in paper and "They know how you shoot." in paper
    assert all(text in paper for text in ("HIT", "MISS", "CARD Halvard-Ostrom", "90 days", "NAME"))


def test_4_the_last_twelve_are_all_the_band_keeps() -> None:
    from karst41.server.wake import Wake

    wake = Wake.restore({"lessons": {"fired": True}})
    assert not wake.punches()
    for hit in [True] * 22 + [False] * 7:
        wake.punch(hit)
    assert wake.punches() == "H" * 5 + "M" * 7


def test_4_ghost_can_tell_their_own_rig_from_the_hall_terminal(ward: ContentTree) -> None:
    from tests.character_helpers import create_in_the_opening

    game = HeadlessServer(ward, character_state={})
    caller = game.connect()
    create_in_the_opening(game, caller)
    player = game.core.characters.players[caller.session.player_id]
    player.archetype = "ghost"
    place(game, caller, HALL, (33, 14))
    body = view(game, caller)
    assert body["jack_focus"]["id"] == player.id
    assert "J live city" in body["street"]["direction"]
    place(game, caller, HALL, (34, 15))
    body = view(game, caller)
    assert body["jack_focus"]["id"] == "wake-terminal"
    assert "J practice" in body["street"]["direction"]


@pytest.mark.parametrize("w,h,tier", [(80, 24, "16"), (120, 36, "256"), (132, 50, "truecolor")])
def test_the_name_on_the_band_picks_out_one_visible_face(
        ward: ContentTree, info: DoorInfo, w: int, h: int, tier: str) -> None:
    from tests.character_helpers import create_in_the_opening
    game = HeadlessServer(ward, character_state={})
    caller = game.connect(width=w, height=h)
    create_in_the_opening(game, caller)
    display = Display(replace(info, width=w, height=h, color_depth=tier), presentation=True)
    session = caller.session
    place(game, caller, HALL, (35, 14))
    assert "recognise" not in view(game, caller)["street"]
    game.core.opening.push(session, "lifted")
    game.step(2)
    now = game.clock.now_tick() * .1
    for frame in game.frames_for(caller):
        display.receive(frame, now)
    display.prompt = display.key_prompt = None
    display.render(now)
    body = display.body
    bea = next(p["id"] for p in body["nearby"] if p["name"] == "Nurse Bea Okafor")
    assert body["focus"]["id"] == "wake-outfitter"
    assert body["street"]["recognise"] == bea
    page = display.previous.screen_text()
    assert "Ask Bea about it" in page and "[,] Nurse Bea Okafor" in page
    # The local view cancels any simultaneous walk. From here even E
    # cannot issue a talk intent across the gap.
    stop = [Frame("intent", {"name": "walk_stop", "args": {}})]
    assert display.key(",", now + .1) == stop and display.observing == bea
    assert display.key("e", now + .2) == stop
    player = game.core.characters.players[session.player_id]
    player.progress.setdefault("told", {})["okafor"] = ["finger"]
    game.step(2)
    after = view(game, caller)["street"]
    assert "Bea held on too." in after["direction"] and "recognise" not in after


def test_4_offer_the_key_where_it_works(ward: ContentTree) -> None:
    game = HeadlessServer(ward, character_state={})
    caller = game.connect()
    game.step(2)

    def at(x: int, y: int) -> list[str]:
        place(game, caller, HALL, (x, y))
        return view(game, caller)["street"]["direction"]

    for point in ((6, 9), (12, 10), (10, 11)):
        assert "Stand beside the $" in at(*point)
        assert not view(game, caller).get("focus")
    for point in ((7, 9), (9, 9), (8, 10)):
        assert "E read the cards" in at(*point)
        assert view(game, caller)["focus"]["id"] == "recruiter-cards"
    assert "E read your record" in at(33, 14)
    both = at(34, 15)
    assert "J practice" in both and "E read your record" in both
    assert "E read your record" not in at(36, 16)


def test_4_all_directions_fit_all_keymaps_on_the_smallest_call(ward: ContentTree) -> None:
    script = ward.scripts["wake-opening"]
    bad = replace(script.signs[0], focus="pension-desk", ask="Missing nurse", lines=("x" * 21, "{missing_key}"),
                  after_meeting="not-in-the-hall", region=replace(script.signs[0].region, x=-1))
    errors = str(validate(replace(ward, scripts={script.id: replace(script, signs=(bad,))})))
    assert "rectangle inside the hall" in errors
    assert "unknown fixture 'pension-desk'" in errors
    assert "unknown face 'Missing nurse'" in errors
    assert "unknown meeting 'not-in-the-hall'" in errors
    assert "20 at most" in errors and "unknown key" in errors
