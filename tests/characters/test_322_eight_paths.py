"""#322: the presentation lead's eight newcomer paths (7253134075), against
main's lines on the same paths (20adec53).

Acceptance (technical lead, 2026-11-29): nothing main speaks is lost, stale
prompts excepted; owed anchors finish outside the hall with the hall label
(option (b)); 9.3 is the first line after the template is read, and is said
inside the record whenever the name takes longer than the line in progress.
Each path walks with the real keys of `tests/test_s48e_evening.py`, as Noor
(80x24, Hardline) and as Ilse (132x50, Cantor), the lead's two callers.
"""

from typing import Any

import pytest

from karst41.server.clock import TICK_HZ
from karst41.server.script import pace_ticks
import tests.test_s48e_evening as E

PATHS = ("reader", "reader15", "reader30", "p5", "p5quick", "walkon", "recordnow", "fightquit")
# What main 20adec53 says on each path (Noor, 80x24, Hardline), opening lines
# only; beats 1, 4 and 5 are not in question.
MAIN = {
    "reader": {"2.1", "2.2", "2.3", "3.1", "3.3", "6.0", "6.1", "6.2", "6.6", "6.8", "7.1", "9.8"},
    "reader15": {"2.1", "2.2", "2.3", "3.1", "3.3", "6.0", "6.1", "6.2", "6.6", "6.8", "7.1", "9.1", "9.8", "9.9", "9.10"},
    "reader30": {"2.1", "2.2", "2.3", "3.1", "3.3", "6.0", "6.1", "6.2", "6.6", "6.8", "7.1", "9.1", "9.3", "9.8", "9.9"},
    "p5": {"2.1", "2.2", "2.3", "3.1", "3.3", "6.0", "6.1", "6.2", "6.6", "6.8", "7.1", "9.2", "9.3", "9.8"},
    "p5quick": {"2.1", "2.2", "2.3", "3.1", "3.3", "6.0", "6.1", "6.2", "6.6", "6.8", "7.1"},
    "walkon": {"2.1", "3.1", "6.0", "6.1", "6.8"},
    "recordnow": {"2.1", "3.1", "6.0", "6.1", "6.8"},
    "fightquit": {"2.1", "2.2", "3.1", "3.3", "6.0", "6.1", "6.2", "6.3", "6.8"},
}
# Stale prompts, skipped once their action is done, count as not lost
# (ruling 4): 9.1, 9.2 and 9.7, 7.2 and 7.1 once jacked in or out of the hall
# (creative lead, option (b)), 10.2 once on Clinic Row.
STALE = {"9.1", "9.2", "9.7", "7.1", "7.2", "10.2"}
ANCHORS = {"2.1", "3.1", "3.3", "6.2", "6.5"}
CALLERS = {"Noor": (80, 24, 0, {"9.3", "9.3s"}, "9.10h"), "Ilse": (132, 50, 2, {"9.5"}, "9.10c")}
RUNS = [(path, who) for path in PATHS for who in CALLERS]


def tail(who: str) -> list[str]:
    return ["9.8", "9.9", "9.10", CALLERS[who][4], "9.11"]


def main_lines(path: str, who: str) -> set[str]:
    """Main's lines for this caller: the same IDs, the template's own answer."""
    answer = {"Noor": "9.3", "Ilse": "9.5"}[who]  # Main's Noor took the hit: 9.3, not 9.3s.
    return {answer if lid == "9.3" else lid for lid in MAIN[path]}


def walk_path(path: str, who: str) -> dict[str, Any]:
    width, height, archetype = CALLERS[who][:3]
    walk = E.Walk()
    caller = E.Caller(walk.game, 1, who, width, height, walk.seen)
    walk.callers.append(caller)
    game, opening = walk.game, walk.game.core.opening
    wake = game.core.characters.wakes[caller.session.id]
    said: list[tuple[str, int, str, bool]] = []
    pushed: dict[str, int] = {}
    say, push = opening.say, opening.push

    def spy_say(session, state, ln):
        said.append((ln.id, game.clock.now_tick(), ln.kind, opening.in_hall(session)))
        say(session, state, ln)

    def spy_push(session, name, value=True):
        pushed.setdefault(name, game.clock.now_tick())
        push(session, name, value)
    opening.say, opening.push = spy_say, spy_push
    pause = lambda seconds: walk.tick(round(seconds * TICK_HZ))
    pause(25 if path not in ("recordnow", "walkon") else 3)
    walk.first_screen(caller)
    if path == "recordnow":
        walk.door(caller)
        walk.record(caller, archetype)
        walk.route(caller, "vatside-clinics")
    elif path == "walkon":
        walk.walk(caller, (21, 14))
        pause(1)
        walk.door(caller)
        walk.record(caller, archetype)
        walk.route(caller, "vatside-clinics")
    elif path == "fightquit":
        walk.walk(caller, (21, 14))
        for _ in range(300):
            walk.tick(3)
            if "first_hit" in pushed:
                break
        pause(2)
        walk.door(caller)
        pause(10)
        walk.record(caller, archetype)
        pause(10)
        walk.route(caller, "vatside-clinics")
    elif path.startswith("p5"):
        pause(8)
        walk.drone(caller, skip=False)
        pause(10)
        walk.door(caller)
        pause(0 if path == "p5quick" else 45)
        walk.record(caller, archetype)
        pause(0 if path == "p5quick" else 6)
        walk.route(caller, "vatside-clinics")
    else:
        pause(8)
        walk.drone(caller, skip=False)
        pause(10)
        walk.terminal(caller)
        pause({"reader": 6, "reader15": 15, "reader30": 30}[path])
        walk.record(caller, archetype)
        pause(6)
        walk.route(caller, "vatside-clinics")
    pause(70)
    state = opening.states.get(caller.session.id)
    return {"said": said, "pushed": pushed, "log": list(caller.log), "state": state, "wake": wake}


@pytest.fixture(scope="module")
def runs() -> dict[tuple[str, str], dict[str, Any]]:
    return {run: walk_path(*run) for run in RUNS}


@pytest.mark.parametrize("path, who", RUNS)
def test_322_nothing_main_says_is_lost(runs, path, who) -> None:
    heard = {lid for lid, *_ in runs[path, who]["said"]}
    lost = main_lines(path, who) - heard - STALE
    if path == "fightquit":
        # 6.3 waits for 6.2, which waits for the fight's end (ruling 1); the
        # record then opens and 6.3 is stale (2026-11-15). Reported to the
        # technical lead with #322's option (b).
        lost -= {"6.3"}
    assert not lost, (path, sorted(lost))
    assert [lid for lid, *_ in runs[path, who]["said"] if lid in tail(who)] == tail(who)  # The record's tail, whole, in order.


@pytest.mark.parametrize("path, who", RUNS)
def test_322_owed_anchors_finish_outside_with_the_hall_label(runs, path, who) -> None:
    run = runs[path, who]
    outside = [(lid, kind) for lid, _, kind, inside in run["said"] if not inside]
    for line in run["log"]:
        if line.get("script") and line.get("kind") == "speech":
            inside = next(i for lid, _, _, i in run["said"] if lid == line["script"])
            assert line["speaker"].endswith(" (hall)") != inside, line   # Labelled outside only.
            assert line["text"].startswith(line["speaker"] + ": ")
    owed = ANCHORS & main_lines(path, who)
    assert owed <= {lid for lid, *_ in run["said"]}, (path, owed)
    assert "7.1" not in {lid for lid, _ in outside}                    # 7.1 never on the street.
    assert "10.2" not in {lid for lid, _ in outside}                   # Stale on Clinic Row.
    assert not run["state"] or not run["state"]["queue"]               # Everything owed or due finished.


@pytest.mark.parametrize("path, who", RUNS)
def test_322_the_template_answer_is_the_first_line_after_the_choice(runs, path, who) -> None:
    run = runs[path, who]
    chose, named = run["pushed"]["template_read"], run["pushed"]["name_entered"]
    speech = [(lid, tick, inside) for lid, tick, kind, inside in run["said"] if kind == "speech"]
    after = [s for s in speech if s[1] >= chose]
    assert after and after[0][0] in CALLERS[who][3], (path, after[:3])
    before = [s for s in speech if s[1] < chose]
    # The line in progress when the template was read, if any, plays out first.
    free = max([chose] + [tick + pace_ticks(run_text(lid)) for lid, tick, _ in before[-1:]])
    if free < named:
        assert after[0][1] <= named, (path, after[0], free, named)    # Inside the record.


def run_text(lid: str) -> str:
    from karst41.content.loader import load_content
    global CONTENT
    try:
        CONTENT
    except NameError:
        CONTENT = load_content(E.ROOT/"src/karst41/content")
    return next(ln.text for b in CONTENT.scripts["wake-opening"].beats for ln in b.lines if ln.id == lid)


@pytest.mark.parametrize("path, who", RUNS)
def test_322_7_1_is_never_said_once_the_record_is_open(runs, path, who) -> None:
    """Technical lead (2026-11-29): 7.1 is a prompt, stale once the record is
    open, at a jack-in or at the hall exit, whichever comes first (P5 has no
    jack-in)."""
    run = runs[path, who]
    opened = run["pushed"]["record_opened"]
    assert not [tick for lid, tick, *_ in run["said"] if lid == "7.1" and tick >= opened], path
    assert not [tick for lid, tick, *_ in run["said"]
                if lid == "7.1" and "jacked_in" in run["pushed"] and tick >= run["pushed"]["jacked_in"]], path


@pytest.mark.parametrize("path, who", RUNS)
def test_322_6_5_comes_only_straight_after_6_2(runs, path, who) -> None:
    """Technical lead (2026-11-29): 6.5 points back at the voice just heard,
    so no other speech comes between 6.2 and 6.5; otherwise it is skipped."""
    speech = [lid for lid, _, kind, _ in runs[path, who]["said"] if kind == "speech"]
    if "6.5" in speech:
        assert speech[speech.index("6.5") - 1] == "6.2", (path, speech)
