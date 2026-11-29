"""The opening follow-up (#316; creative lead's pick (a), technical lead's
rulings): the record's lines already due survive begin()'s drop and the hall
drop and finish in order and pace; the street's first voice waits for the
last of them; a prompt whose action is done is skipped; 6.2 waits for the
fight to end."""

import pytest

from karst41.server.protocol import Frame
from tests.character_helpers import act, place
from tests.characters.test_s48c1b_lessons import armed_and_warned, fight
from tests.harness import HeadlessServer

HALL, BY_OKAFOR, STREET = "vatside-wake-hall", (34, 18), ("vatside-clinics", (30, 18))
FLOOR_LINE = ((5, 10), (8, 10), (20, 14))
PROMPTS = {"9.1", "9.2", "9.7"}              # Stale once the template is read / the name entered.
DUE = ["9.3", "9.8", "9.9", "9.10", "9.10h", "9.11"]  # Template 0 (Hardline) on these paths.


def walk_to_record(game: HeadlessServer, client, reading: int) -> None:
    """25 s on the first screen, the floor line, the drone, the record at Okafor."""
    game.step(250)
    for tile in FLOOR_LINE:
        place(game, client, HALL, game.core.world.free_tile(HALL, tile))
        game.step(5)
    armed_and_warned(game, client)
    fight(game, client)
    place(game, client, HALL, BY_OKAFOR)
    act(game, client, Frame("key", {"k": "e", "t": 0}))
    game.step(reading)


def choose_and_name(game: HeadlessServer, client) -> None:
    act(game, client, Frame("intent", {"name": "menu_select", "args": {}}))
    wake = game.core.characters.wakes[client.session.id]
    for _ in range(600):
        if wake.stage == "name" and wake.prompt_id:
            break
        game.step()
    act(game, client, Frame("line", {"id": wake.prompt_id, "text": "Noor"}))
    game.step(1)
    game.commit_characters()


@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
@pytest.mark.parametrize("reading", [2, 10, 150], ids=["fast-chooser", "newcomer", "reads-15s"])
def test_followup_the_record_finishes_outside_and_the_street_waits_for_it(game: HeadlessServer, size, reading) -> None:
    client = game.connect(width=size[0], height=size[1])
    opening = game.core.opening
    state = opening.states[client.session.id]
    walk_to_record(game, client, reading)
    choose_and_name(game, client)
    for _ in range(400):                                              # Out as soon as the door opens.
        game.step()
        if "9.9" in state["spoken"]:
            break
    inside = list(state["spoken"])
    assert "9.9" in inside                                            # 9.9 is always heard.
    place(game, client, *STREET)
    tick = game.core.clock.now_tick
    holds = []
    for _ in range(600):
        game.step()
        holds.append(opening.holds_speech(client.session, tick()))
    spoken = state["spoken"]
    assert [lid for lid in spoken if lid in DUE] == DUE               # Nothing due is lost; order kept.
    assert [lid for lid in spoken if lid not in inside]               # Some finished outside.
    assert not PROMPTS & set(spoken)                                  # Stale prompts skipped.
    assert {"2.1", "3.1", "3.3", "6.2"} <= set(spoken)                # #321's owed anchors still heard.
    assert not state["queue"] and not state.get("deferred")
    assert holds[0] and not holds[-1]                                 # Barks wait, then the street speaks.


def test_followup_nothing_new_is_triggered_outside_the_hall(game: HeadlessServer) -> None:
    client = game.connect()
    game.step(2)
    opening = game.core.opening
    state = opening.states[client.session.id]
    place(game, client, *STREET)
    game.step(2)
    opening.fire(client.session, state, "record_opened", None)         # A record trigger, outside.
    assert not [q for q in state["queue"] if q[0] in ("9.1", "9.2")]
    assert "record_opened" in state["seen"]


def test_followup_a_prompt_is_stale_once_its_action_is_done(game: HeadlessServer) -> None:
    client = game.connect()
    game.step(2)
    opening = game.core.opening
    state = opening.states[client.session.id]
    nine_two, nine_seven = opening.lines["9.2"][1], opening.lines["9.7"][1]
    assert not opening.done_prompt(state, nine_two) and not opening.done_prompt(state, nine_seven)
    state.setdefault("seen", []).append("template_read")
    assert opening.done_prompt(state, nine_two) and not opening.done_prompt(state, nine_seven)
    state["seen"].append("name_entered")
    assert opening.done_prompt(state, nine_seven)
    assert not opening.done_prompt(state, opening.lines["9.3"][1])     # A reaction is never a stale prompt.


def test_followup_6_2_waits_for_the_fight_to_end(game: HeadlessServer) -> None:
    client = game.connect()
    state = game.core.opening.states[client.session.id]
    armed_and_warned(game, client)                                    # The first hit has landed.
    game.step(50)
    assert "6.2" not in state["spoken"]
    fight(game, client)
    game.step(5)
    assert "6.2" in state["spoken"]


def test_followup_record_lines_survive_the_door_beat(game: HeadlessServer) -> None:
    """begin()'s drop when the-door begins keeps the record beat's lines."""
    client = game.connect()
    game.step(2)
    opening = game.core.opening
    state = opening.states[client.session.id]
    record, door = opening.record_beat, opening.record_beat + 1
    state["queue"] = [["9.3", record, 0], ["5.1", 4, 0]]
    opening.begin(client.session, state, door)
    ids = [q[0] for q in state["queue"]]
    assert "9.3" in ids and "5.1" not in ids


# --- Technical lead's beat 6 and 7 rulings ---------------------------------

def test_followup_on_a_skip_the_doctor_starts_once_the_drone_cannot_act(game: HeadlessServer) -> None:
    from tests.characters.test_s48c1b_lessons import approach
    client = game.connect()
    state = game.core.opening.states[client.session.id]
    game.step(2)
    approach(game, client)
    act(game, client, Frame("key", {"k": "b", "t": 0}))              # Walks past it: drone_skipped.
    assert not game.core.characters.training_drone_can_act(client.session.player_id)
    game.step(250)
    assert [lid for lid in state["spoken"] if lid in ("6.2", "6.3", "6.4", "6.5")] == ["6.2", "6.5", "6.3", "6.4"]


@pytest.mark.parametrize("record_after", [None, 300], ids=["walks-away", "record-30s-later"])
def test_followup_walking_away_mid_fight_the_doctor_follows_the_disarm(game: HeadlessServer, record_after) -> None:
    """Technical lead (6.2 on drone_down, drone_skipped or disarmed): walking
    away mid-fight ends the training fight without drone_down or
    drone_skipped; the pistol reels back (disarmed), and the doctor's chain
    follows it in order."""
    client = game.connect()
    state = game.core.opening.states[client.session.id]
    armed_and_warned(game, client)
    place(game, client, HALL, BY_OKAFOR)                              # Out of the drone's reach.
    game.step(2)
    assert "6.8" in state["spoken"] and "6.2" not in state["spoken"][:state["spoken"].index("6.8")]
    if record_after is not None:
        game.step(record_after)
        act(game, client, Frame("key", {"k": "e", "t": 0}))
    game.step(400)
    chain = [lid for lid in state["spoken"] if lid in ("6.2", "6.3", "6.4", "6.5")]
    assert chain == ["6.2", "6.5", "6.3", "6.4"]
    assert state["spoken"].index("6.8") < state["spoken"].index("6.2")


def test_followup_record_right_after_walking_away_keeps_6_2_and_6_5(game: HeadlessServer) -> None:
    """Technical lead's ruling (a), 6.5 an anchor: the record opens 0.3 s after
    the disarm. 6.2 and 6.5, owed, play first under the record, 6.5 right
    after 6.2 (main speaks both at the first hit); 6.3 and 6.4, non-anchor
    followers, are stale once the record opens (2026-11-15 ruling)."""
    client = game.connect()
    state = game.core.opening.states[client.session.id]
    armed_and_warned(game, client)
    place(game, client, HALL, BY_OKAFOR)
    game.step(5)
    act(game, client, Frame("key", {"k": "e", "t": 0}))              # The record, right away.
    game.step(400)
    spoken = state["spoken"]
    assert {"6.8", "6.2", "6.5"} <= set(spoken)
    assert spoken.index("6.5") == spoken.index("6.2") + 1
    assert not {"6.3", "6.4"} & set(spoken)


@pytest.mark.parametrize("jacks_in", [False, True], ids=["walks-on", "jacks-in"])
def test_followup_walking_on_the_doctor_finishes_before_okafor(game: HeadlessServer, jacks_in: bool) -> None:
    """7.1 and 7.2 queue after the doctor and never interleave; both are
    stale prompts once the player has jacked in (7.1: creative lead,
    #322 option (b), superseding "7.1 always heard")."""
    client = game.connect()
    opening = game.core.opening
    state = opening.states[client.session.id]
    armed_and_warned(game, client)
    fight(game, client)
    for tile in ((27, 14), (35, 15)):                                 # Straight on into 7.1's and 7.2's tiles.
        place(game, client, HALL, game.core.world.free_tile(HALL, tile))
        game.step(3)
    if jacks_in:
        opening.push(client.session, "jacked_in")
    game.step(500)
    order = [lid for lid in state["spoken"] if lid in ("6.2", "6.3", "6.4", "6.5", "7.1", "7.2")]
    assert order == ["6.2", "6.5", "6.3", "6.4"] + ([] if jacks_in else ["7.1", "7.2"])


@pytest.mark.parametrize("reading", [2, 10, 150], ids=["fast-chooser", "newcomer", "reads-15s"])
def test_followup_the_arrival_paragraph_is_read_before_a_survivor_speaks(game: HeadlessServer, reading) -> None:
    """#322's S25b failure: out of the hall the moment 9.9 opens the door, the
    record's lines still due wait the arrival paragraph's own pace (#317), so
    Clinic Row's paragraph is never pushed off the 80x24 log unread; they then
    keep their spacing and order."""
    from karst41.server.script import pace_ticks
    from karst41.server.clock import TICK_HZ
    from datetime import datetime
    client = game.connect(width=80, height=24)
    state = game.core.opening.states[client.session.id]
    walk_to_record(game, client, reading)
    choose_and_name(game, client)
    for _ in range(400):
        game.step()
        if "9.9" in state["spoken"]:
            break
    door = next(e for e in game.core.world.zones[HALL].template.meta.exits if e.target_zone == "vatside-clinics")
    place(game, client, HALL, tuple(door.tile))
    game.step(2)
    seen = len(client.session.log_ring)
    act(game, client, Frame("key", {"k": "e", "t": 0}))
    game.step(300)
    lines = list(client.session.log_ring)[seen:]
    paragraph = next(line for line in lines if line.get("kind") == "place")
    after = [line for line in lines if line.get("script")]
    assert after, "nothing was left to finish outside"
    record = [line["script"] for line in after if line["script"] in DUE]
    assert record == DUE[-len(record):]                               # The rest of the record, in order.
    assert after[-1]["script"] == "10.1"                              # Its tail last (#322).
    gap = (datetime.fromisoformat(after[0]["at"]) - datetime.fromisoformat(paragraph["at"])).total_seconds()
    assert gap >= pace_ticks(paragraph["text"]) / TICK_HZ - 0.1


def test_followup_a_kept_7_1_leaves_the_queue_once_the_record_opens(game: HeadlessServer) -> None:
    """#322 (technical lead, 2026-11-29): on P5 there is no jack-in, so 7.1,
    kept behind the doctor, used to wait silently under the record and hold
    the hall's speech; it is stale once the record is open."""
    client = game.connect()
    game.step(2)
    opening = game.core.opening
    state = opening.states[client.session.id]
    terminal = opening.script.beats.index(next(b for b in opening.script.beats if b.id == "the-terminal"))
    state["beat"], state["queue"], state["kept"] = terminal, [["7.1", terminal, 0]], ["7.1"]
    assert not opening.stale(state, "7.1")                            # Before the record: still due.
    state["beat"] = opening.record_beat
    opening.speak_next(client.session, state, game.core.clock.now_tick())
    assert not state["queue"] and "7.1" not in state["spoken"]


def test_followup_6_5_is_skipped_when_another_line_comes_between(game: HeadlessServer) -> None:
    """#322 (technical lead): 6.5 is said only straight after 6.2."""
    client = game.connect()
    game.step(2)
    opening = game.core.opening
    state = opening.states[client.session.id]
    six_five = opening.lines["6.5"][1]
    state["spoken"] += ["6.2"]
    assert not opening.apart(state, six_five)
    state["spoken"] += ["9.3s"]
    assert opening.apart(state, six_five)


# --- #322 review bound (technical lead, 2026-11-29) --------------------------

def leave_with_survivors(game: HeadlessServer, client) -> dict:
    """The fast path: the record at once, named, out through the hall door
    the moment it lets you, so owed anchors and the record are still due."""
    state = game.core.opening.states[client.session.id]
    walk_to_record(game, client, 2)
    choose_and_name(game, client)
    door = next(e for e in game.core.world.zones[HALL].template.meta.exits if e.target_zone == "vatside-clinics")
    place(game, client, HALL, tuple(door.tile))
    game.step(2)
    act(game, client, Frame("key", {"k": "e", "t": 0}))
    game.step(1)
    assert game.core.world.actors[client.session.player_id].zone == "vatside-clinics"
    assert state["queue"], "nothing was left to finish outside"
    return state


def shop(game: HeadlessServer, client) -> None:
    """Open a commerce menu with its key (I, the inventory: the same
    `commerce.menus` gate as a vendor's). Clinic Row is contested, so a menu
    there times out after 60 s; a player who keeps at it opens it again."""
    if client.session.id in game.core.commerce.menus:
        close_menu(game, client)
    act(game, client, Frame("key", {"k": "i", "t": 0}))
    assert client.session.id in game.core.commerce.menus


def close_menu(game: HeadlessServer, client) -> None:
    act(game, client, Frame("intent", {"name": "menu_close", "args": {}}))  # What the door sends for Esc.
    assert client.session.id not in game.core.commerce.menus


def test_followup_a_menu_on_the_street_does_not_mute_it_and_the_survivor_waits(game: HeadlessServer) -> None:
    """(1) A survivor held by a gate (an open commerce menu) leaves the street
    free; it plays once the menu closes, at pace."""
    client = game.connect()
    opening, commerce = game.core.opening, game.core.commerce
    state = leave_with_survivors(game, client)
    shop(game, client)
    spoken = len(state["spoken"])
    for _ in range(300):
        game.step()
        assert client.session.id in commerce.menus
        assert not opening.holds_speech(client.session, game.core.clock.now_tick())  # The street may speak.
    speech = [lid for lid in state["spoken"][spoken:] if opening.lines[lid][1].kind == "speech"]
    assert not speech and state["queue"]                              # Held, not lost.
    close_menu(game, client)
    game.step(150)
    assert [lid for lid in state["spoken"][spoken:] if opening.lines[lid][1].kind == "speech"]


def test_followup_survivors_still_owed_120_s_after_the_exit_are_dropped(game: HeadlessServer) -> None:
    """(2) Player-gated, not a loss of a line main speaks: main dropped them
    all at the exit."""
    from karst41.server.script import SURVIVOR_SECONDS
    from karst41.server.clock import TICK_HZ
    client = game.connect()
    opening, commerce = game.core.opening, game.core.commerce
    state = leave_with_survivors(game, client)
    for _ in range(SURVIVOR_SECONDS * TICK_HZ // 500):
        shop(game, client)                                            # Keeps shopping.
        game.step(500)
    shop(game, client)
    game.step(SURVIVOR_SECONDS * TICK_HZ % 500 - 25)
    assert state["queue"]                                             # Still owed just before.
    game.step(30)
    assert not state["queue"] and not state.get("deferred")
    close_menu(game, client)
    spoken = len(state["spoken"])
    game.step(100)
    assert state["spoken"][spoken:] == []
    assert not opening.holds_speech(client.session, game.core.clock.now_tick())


def test_followup_a_resume_outside_the_hall_drops_the_survivors(game: HeadlessServer) -> None:
    """(3) The runner's resume path (stop, then start with the stored state,
    as a reconnect attaches it): the moment has passed."""
    client = game.connect()
    opening = game.core.opening
    state = leave_with_survivors(game, client)
    kept = opening.stop(client.session)
    assert kept is state and state["queue"]
    opening.start(client.session, state)
    spoken = len(state["spoken"])
    game.step(2)
    assert not state["queue"] and not state.get("deferred")
    game.step(200)
    assert state["spoken"][spoken:] == []
