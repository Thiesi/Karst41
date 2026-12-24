"""Rehearse five callers, then eight, on a private native NetBBS node.

Development measurement only. Uses the same local setup as accept_s48e.
Real time, ordinary keys, no fixtures in the world. The proof uses the
server positions to choose the next arrow en route to each starting spot.
The timed part plays short sequences of keys. Traffic can change what
those keys do. Check the per-caller results as well as the timings.
"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from collections.abc import Callable
import json
from pathlib import Path
import time
from typing import Any

from accept_s10_netbbs import Connection, NativeProbe, REPO, settle, wait
from karst41.server.app import Server
from karst41.server.characters import Characters

CLINIC, PLAZA, ROW = "vatside-clinics", "core-plaza", "sodium-row"
WALK = CLINIC, PLAZA
# Name, columns, route from the Hall, starting tile, key interval, actions.
# A lone integer is time to read, in seconds. No clock changes.
CALLERS = (
    ("Chalk", 80, (*WALK, "core-tram-hub"), (22, 23), .255,
     "right*13 1 m r 3 esc 1 esc 1 left*13 1 , 2 , 1"),
    ("Nutmeg", 132, WALK, (76, 5), .442,
     "e 2 down 2 up 2 b 1 i 3 b 1 p 4 b 1"),
    ("Rivet", 120, (*WALK, "terraces-blocks"), (49, 5), .361,
     "e 2 t 3 b 1 right*6 1 q j 3 b 1 b 1 left*6 1"),
    ("Carnet", 80, (CLINIC,), (17, 8), .504,
     "j 3 right 1 right 2 left 1 left 1 j 2 f9 4 b 1"),
    ("Stitch", 132, (), (12, 5), .600,
     "e 2 m 2 a 2 b 1 q j 3 b 1 b 1 p 3 b 1"),
    ("Reel", 120, (*WALK, ROW, "sodium-tin-halo"), (34, 10), .642,
     "e 3 h 3 b 1 i 2 b 1 , 1 right 1 , 1"),
    ("Plait", 80, (*WALK, "core-precinct"), (22, 17), .279,
     "right*8 1 up 1 left*8 1 down 1 = 2 p 2 b 1 = 1"),
    ("Cobalt", 132, (*WALK, ROW), (24, 12), .301,
     "right*17 1 , 2 , 1 left*17 1 q 3 b 1"),
)
KEYS = {"left": b"\x1b[D", "right": b"\x1b[C", "up": b"\x1b[A",
        "down": b"\x1b[B", "esc": b"\x1b", "f9": b"\x1b[20~"}
SECONDS = 85


def distribution(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    return {f"p{q}": round(ordered[(len(ordered) * q + 99) // 100 - 1], 3)
            for q in (50, 95, 99, 100)}


def records(game: Characters) -> dict[str, Any]:
    """Compare privately in memory. No account IDs or choice texts in the report."""
    return {p.name: (p.bbs_user_id, p.zone, p.tile, p.chits_hand, p.chits_bank, p.xp,
                     sorted(p.inventory), sorted(p.progress.get("met_talkers", ())),
                     p.progress.get("told", {}), sorted(p.progress.get("seen_zones", ())))
            for p in game.players.values()}


async def walk(probe: NativeProbe, c: Connection, tile: tuple[int, int]) -> None:
    # A callback even at a fixed address. Never move a blocker out of the way.
    await probe.walk(c, lambda: tile)
    await settle(c.session, c.caller)


async def join(probe: NativeProbe, c: Connection, i: int) -> None:
    name, width, stops, tile, _, _ = CALLERS[i]
    assert c.session.caps["tier"] == {80: "16", 120: "256", 132: "truecolor"}[width]
    await walk(probe, c, (37, 16))
    await c.caller.write(b"e")
    await wait(lambda: "DECANT RECORD" in c.caller.screen.screen_text(), 10)
    await settle(c.session, c.caller)
    await c.caller.write(b"\r")
    await wait(lambda: "Name (Enter signs" in c.caller.screen.screen_text(), 10)
    await c.caller.write(name.encode() + b"\r")
    sid = c.session.id
    game = probe.game
    await wait(lambda: c.session.player_id in game.players and not game.unread(c.session.player_id), 15)
    await settle(c.session, c.caller)
    for stop in stops:
        origin = c.avatar.zone
        zone = game.world.zones[origin]
        ex = next(e for e in zone.template.meta.exits if e.target_zone == stop)
        await walk(probe, c, ex.tile)
        if c.avatar.zone == origin:
            def at_exit() -> bool:
                body = (game.sim.views[sid].previous or {}).get("body", {})
                return (body.get("focus") or {}).get("id") == ex.id

            await wait(at_exit, 8)
            await c.caller.write(b"e")
        await wait(lambda: c.avatar.zone == stop, 16)
        await settle(c.session, c.caller)
    await walk(probe, c, tile)
    print(name, c.avatar.zone, c.avatar.actor.position, flush=True)


async def actions(c: Connection, i: int, end: float) -> dict[str, Any]:
    name, _, _, _, pace, pattern = CALLERS[i]
    await asyncio.sleep(.31 * i)
    start_bytes = len(c.caller.output)
    rev = c.session.view_revision
    before = c.avatar.actor.position
    steps = count = 0
    while time.monotonic() < end:
        for token in pattern.split():
            if token.isdigit():
                await asyncio.sleep(min(float(token), max(0, end - time.monotonic())))
                continue
            key, _, repeat = token.partition("*")
            for _ in range(int(repeat or 1)):
                if time.monotonic() >= end:
                    break
                assert not c.session.closed and not c.pump.done()
                await c.caller.write(KEYS.get(key, key.encode()))
                count += 1
                await asyncio.sleep(pace)
                after = c.avatar.actor.position
                steps += int(after != before)
                before = after
        pattern = pattern.replace("m 2 a", "p 2")
    return {"name": name, "zone": c.avatar.zone, "tier": c.session.caps["tier"],
            "keys": count, "position_changes": steps, "views": c.session.view_revision - rev,
            "bytes": len(c.caller.output) - start_bytes}


async def sample(probe: NativeProbe, seats: list[Connection]) -> dict[str, Any]:
    service = probe.service
    loop = service.core.loop
    times: list[tuple[int, float]] = []

    def boundary(phase: str, tick: int) -> None:
        if phase == "inputs_done":
            times.append((tick, time.perf_counter()))

    assert loop.phase_observer is None and service.status()["players"] == len(seats)
    print("Sampling", len(seats), "callers", flush=True)
    start = time.monotonic()
    loop.phase_observer = boundary
    try:
        visitors = await asyncio.gather(*(actions(c, i, start + SECONDS) for i, c in enumerate(seats)))
    finally:
        loop.phase_observer = None
    elapsed = time.monotonic() - start
    assert len(loop.timings) >= len(times) > 10
    ticks = list(loop.timings)[-len(times):]
    status = service.status()
    assert status["players"] == len(seats)
    for i, c in enumerate(seats):
        assert not c.session.closed and not c.pump.done()
        assert c.avatar.actor.id == c.session.player_id
        assert probe.game.players[c.session.player_id].name == CALLERS[i][0]
    gaps = Counter(b[0] - a[0] for a, b in zip(times, times[1:]))
    intervals = [(b[1] - a[1]) * 1000 for a, b in zip(times, times[1:])]
    print("Server step", distribution(ticks), "clock ticks between steps", dict(gaps), flush=True)
    return {"callers": len(seats), "seconds": round(elapsed, 2), "steps": len(ticks),
            "tick_ms": distribution(ticks), "interval_ms": distribution(intervals),
            "tick_jumps": dict(gaps), "steps_over_40_ms": sum(t > 40 for t in ticks),
            "paused_ticks": status["paused_ticks"], "visits": visitors}


def finish_replay(c: Connection, replay: Callable[[], None]) -> None:
    """Feed the test terminal in transport-sized chunks before its exit check."""
    caller = c.caller
    caller.replay = replay
    assert caller.offset is not None
    end = caller.output.find(b"\x1b[?1049l", caller.offset)
    assert end >= 0
    # The proof reader consumes a string one cell at a time. Passing a whole
    # evening in one call would make copying the unread tail quadratic. Its
    # incremental decoder keeps incomplete characters and escape sequences.
    while end - caller.offset > 4096:
        start = caller.offset
        caller.screen.write(bytes(caller.output[start:start + 4096]))
        caller.offset += 4096
    caller.replay()


async def run(door_python: Path, live_replay: bool) -> None:
    tmp = REPO / ".test-tmp"
    root = tmp / "native-evening"
    if not __debug__:
        raise SystemExit("Run with assertions enabled.")
    if any(p.is_symlink() or p.is_junction() for p in (tmp, root)):
        raise SystemExit("Use plain directories inside this checkout.")
    root.mkdir(parents=True, exist_ok=False)
    probe = NativeProbe(root, door_python, False, door_environment={"DOOR_KARST41_PRESENTATION": "1"})
    await probe.start()
    seats: list[Connection] = []
    results: list[dict[str, Any]] = []
    replay: dict[str, Callable[[], None]] = {}
    try:
        assert probe.renderer == "present"
        for total in (5, 8):
            async with asyncio.TaskGroup() as group:
                for i in range(len(seats), total):
                    name, w = CALLERS[i][:2]
                    h = {80: 24, 120: 36, 132: 50}[w]
                    c = await probe.open(w, h, name, unread=True, sixteen=w == 80, truecolor=w == 132)
                    seats.append(c)
                    group.create_task(join(probe, c, i))
                    await asyncio.sleep(.8)
            await asyncio.sleep(2)
            # The node, service and proof share a Python event loop. Keep
            # draining every byte from the real door. Postpone interpreting
            # the proof's extra screen copy until after shutdown. The other
            # option includes the effect of this extra work on scheduling.
            if not live_replay:
                for c in seats:
                    if c.session.id not in replay:
                        replay[c.session.id] = c.caller.replay
                        c.caller.replay = lambda: None
            results.append(await sample(probe, seats))
            for delay in (.72, 1.6):
                for c in seats:
                    await c.caller.write(b"\x1b")
                await asyncio.sleep(delay)
        for i, c in enumerate(seats):
            await probe.leave(c, "done-" + CALLERS[i][0])
        assert probe.service.status()["players"] == 0
        await asyncio.sleep(3)
    finally:
        await probe.close()
    assert not probe.errors and not probe.moved_aside
    assert not probe.service.exit_code and probe.service.failure is None
    original = records(probe.game)
    assert len({row[0] for row in original.values()}) == len(original) == len(CALLERS)
    fresh = Server(root / "world", tcp=True, freeze_heap=True)
    await fresh.start()
    try:
        assert original == records(fresh.core.characters)
    finally:
        await fresh.stop()
    assert not fresh.exit_code and fresh.failure is None
    for i, c in enumerate(seats):
        if c.session.id in replay:
            finish_replay(c, replay[c.session.id])
            probe.save(c, "done-" + CALLERS[i][0])
        assert c.caller.screen_done and c.caller.offset <= len(c.caller.output)
    report = {"restart_matches": True, "live_replay": live_replay, "windows": results}
    (root / "traffic.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("All callers returned to NetBBS and their records matched on restart.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--door-python", type=Path, required=True)
    parser.add_argument("--live-replay", action="store_true",
                        help="Draw the probe's copies on the service loop.")
    args = parser.parse_args()
    asyncio.run(run(args.door_python, args.live_replay))
