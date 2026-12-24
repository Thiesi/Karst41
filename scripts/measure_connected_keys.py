"""Time ordinary arrows through a private local NetBBS node.

Run from the root of the game checkout. See docs/experiment/verification.md.
The observer records receive boundaries. Decode screens after shutdown
to avoid timing an extra terminal emulator on the service's event loop.
"""
from __future__ import annotations

import argparse
import asyncio
from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import time
from typing import Any

from acceptance_settle import FRAME_END
from measure_connected_evening import (
    CALLERS, KEYS, REPO, Connection, NativeProbe, Server, actions, distribution,
    finish_replay, join, records, settle,
)
from tests.fake_terminal import FakeTerminal


def foot(screen: FakeTerminal) -> tuple[int, int] | None:
    marks = [(x, y) for y, row in enumerate(screen.grid)
             for x, glyph in enumerate(row) if glyph == "@"]
    return marks[0] if len(marks) == 1 else None


@dataclass
class Arrow:
    sent: float
    tile: tuple[int, int]
    dx: int
    after: tuple[int, int] | None = None


@dataclass
class Wire:
    # Each entry records the byte count at receipt and the read timestamp.
    reads: list[tuple[int, float]] = field(default_factory=list)
    last_frame: int = 0
    strokes: list[Arrow] = field(default_factory=list)

    async def pace(self, c: Connection, deadline: float) -> None:
        """Pace a short stretch of Central without horizontal scrolling."""
        actor = c.avatar.actor
        assert actor.position == (22, 23)
        dx = 1
        while time.monotonic() < deadline:
            assert not c.pump.done() and not c.session.closed
            x, y = actor.position
            assert 22 <= x <= 25 and y == 23
            if x == 25:
                dx = -1
            if x == 22:
                dx = 1
            key = KEYS["right" if dx > 0 else "left"]
            stroke = Arrow(time.perf_counter(), (x, y), dx)
            await c.caller.write(key)
            self.strokes.append(stroke)
            await asyncio.sleep((.44, .57, .83, .68)[len(self.strokes) % 4])
            stroke.after = actor.position

    def analyse(self, screen: FakeTerminal, raw: bytearray, start: int,
                until: int) -> dict[str, Any]:
        """Only count a response if the move is visible before the following key."""
        assert self.strokes and self.reads and self.reads[-1][0] >= until
        anchor = foot(screen)
        assert anchor is not None, "Start with one visible caller at Central"
        tx, ty = self.strokes[0].tile
        # The cursor tail identifies whole frames. A read may contain a
        # fraction of a frame, one entire frame or several at once.
        ends = re.compile(b"|".join(map(re.escape, FRAME_END)))
        pictures: list[tuple[float, tuple[int, int] | None]] = [(0., anchor)]
        chat = 0
        for match in ends.finditer(raw, start, until):
            stop = match.end()
            screen.write(bytes(raw[start:stop]))
            start = stop
            received = self.reads[bisect_left(self.reads, (stop,))][1]
            pictures.append((received, foot(screen)))
            if any(row.lstrip(" ║│").startswith("Say:") for row in screen.screen_text().splitlines()):
                chat += 1
        self.last_frame = start
        stamps = [at for at, _ in pictures]
        counts: Counter[str] = Counter()
        observed: list[float] = []
        for i, stroke in enumerate(self.strokes):
            x, y = stroke.tile
            dx = stroke.dx
            before = (x - tx + anchor[0], y - ty + anchor[1])
            target = (before[0] + dx, before[1])
            next_key = self.strokes[i+1].sent if i+1 < len(self.strokes) else float("inf")
            lo, hi = bisect_left(stamps, stroke.sent), bisect_left(stamps, next_key)
            if stroke.after == stroke.tile:
                counts["no_step"] += 1
            elif stroke.after != (x+dx, y):
                counts["other_move"] += 1
            elif pictures[lo-1][1] != before:
                counts["start_unconfirmed"] += 1
            else:
                hit = next((t for t, mark in pictures[lo:hi] if mark == target), None)
                if hit is None:
                    counts["no_picture_before_next_key"] += 1
                else:
                    observed.append(1000 * (hit - stroke.sent))
        assert len(observed) + sum(counts.values()) == len(self.strokes)
        return {"sent": len(self.strokes), "pictured": len(observed),
                "exceptions": dict(counts), "chat_frames": chat,
                "reads": sum(size <= until for size, _ in self.reads),
                "frames": len(pictures)-1,
                "ms": distribution(observed) if observed else None}


def check_meter() -> None:
    """An old picture, a fragmented step, a stalled key and a late reply."""
    old, step, back, say = (b"\x1b[3;4H@" + FRAME_END[0],
                            b"\x1b[3;4H @" + FRAME_END[0],
                            b"\x1b[3;4H@ " + FRAME_END[0],
                            "\x1b[7;1H║Say:".encode() + FRAME_END[1])
    screen = FakeTerminal()
    screen.write(old)
    raw = bytearray(old + step + say + back + b"\x1b[")
    # Old picture and the first part of the redraw arrive together.
    # The last key gets a whole reply only after the next key.
    a = len(old + step)
    wire = Wire(reads=[(a-2, 1.028), (a, 1.146), (len(raw), 4.12)],
                strokes=[Arrow(1., (22, 23), 1, (23, 23)),
                         Arrow(2., (23, 23), -1, (23, 23)),
                         Arrow(3., (23, 23), -1, (22, 23)),
                         Arrow(4., (22, 23), 1, (23, 23))])
    report = wire.analyse(screen, raw, 0, len(raw))
    assert report["pictured"] == 1 and report["ms"]["p50"] == 146
    assert report["chat_frames"] == 2 and report["frames"] == 4
    assert report["exceptions"] == {
        "no_step": 1, "no_picture_before_next_key": 1, "start_unconfirmed": 1}
    assert wire.last_frame == len(raw)-2


async def measure(probe: NativeProbe, seats: list[Connection], wire: Wire,
                  seconds: int) -> dict[str, Any]:
    service = probe.service
    loop = service.core.loop
    times: list[tuple[int, float]] = []

    def boundary(phase: str, tick: int) -> None:
        if phase == "inputs_done":
            times.append((tick, time.perf_counter()))

    assert loop.phase_observer is None and service.status()["players"] == len(seats)
    t0 = time.monotonic()
    stop = t0 + seconds
    print("Sampling", len(seats), "for", seconds, flush=True)
    loop.phase_observer = boundary
    try:
        visitors = await asyncio.gather(wire.pace(seats[0], stop), *(
            actions(c, i, stop) for i, c in enumerate(seats[1:], 1)))
    finally:
        loop.phase_observer = None
    wall = time.monotonic() - t0
    assert len(loop.timings) >= len(times) > 10
    ticks = list(loop.timings)[-len(times):]
    status = service.status()
    assert status["players"] == len(seats)
    for i, c in enumerate(seats):
        assert not c.session.closed and not c.pump.done()
        assert c.avatar.actor.id == c.session.player_id
        assert probe.game.players[c.session.player_id].name == CALLERS[i][0]
    gaps = Counter(b[0] - a[0] for a, b in zip(times, times[1:]))
    interval = [(b[1] - a[1]) * 1000 for a, b in zip(times, times[1:])]
    print("Server step", distribution(ticks), "clock ticks between steps", dict(gaps), flush=True)
    return {"callers": len(seats), "seconds": round(wall, 2), "steps": len(ticks),
            "tick_ms": distribution(ticks), "interval_ms": distribution(interval),
            "tick_jumps": dict(gaps), "steps_over_40_ms": sum(t > 40 for t in ticks),
            "paused_ticks": status["paused_ticks"], "companions": visitors[1:]}


async def inspect_steps(probe: NativeProbe, seats: list[Connection], wire: Wire,
                        seconds: int) -> dict[str, Any]:
    """Observe the movement result. Leave both actor and clock to the service."""
    from unittest.mock import patch
    from karst41.server.world.movement import blocks, direction

    sim = probe.game.sim
    walk = sim.walk
    moves: list[tuple[int, str, float]] = []

    def observe(session: Any, avatar: Any, frame: Any, action: str, key: str,
                tick: int, interaction: Any) -> str:
        result = walk(session, avatar, frame, action, key, tick, interaction)
        if session is not seats[0].session:
            return result
        vector = direction(action.removeprefix("move_") if action.startswith("move_")
                           else frame.data.get("args", {}).get("dir"))
        if vector in ((1, 0), (-1, 0)):
            outcome = result
            if result == "held":
                actor = avatar.actor
                zone = sim.world.zones[actor.zone]
                target = actor.x + vector[0], actor.y
                if tick < max(actor.cooldowns.get("move", 0), actor.cooldowns.get("knockdown", 0)):
                    outcome = "cooldown"
                elif any(blocks(actor, other, target) for other in zone.actors.values()):
                    outcome = "occupied"
            moves.append((vector[0], outcome, time.perf_counter()))
        return result

    with patch.object(sim, "walk", observe):
        result = await measure(probe, seats, wire, seconds)
    matched = [m[0] for m in moves] == [s.dx for s in wire.strokes]
    report = {"same_directions": matched, "outcomes": dict(Counter(m[1] for m in moves))}
    if matched:
        report["key_to_service_ms"] = distribution(
            [(m[2] - s.sent) * 1000 for m, s in zip(moves, wire.strokes)])
    result["service"] = report
    print("Central decisions", report, flush=True)
    return result


async def run(door_python: Path, count: int, seconds: int, explain: bool) -> None:
    tmp = REPO / ".test-tmp"
    root = tmp / "native-keys"
    if not __debug__ or REPO != Path.cwd():
        raise SystemExit("Run at the repo root, with assertions enabled.")
    check_meter()
    if any(p.is_symlink() or p.is_junction() for p in (tmp, root)):
        raise SystemExit("Use plain directories inside this checkout.")
    root.mkdir(parents=True, exist_ok=False)
    probe = NativeProbe(root, door_python, False, door_environment={"DOOR_KARST41_PRESENTATION": "1"})
    await probe.start()
    seats: list[Connection] = []
    wire = Wire()
    try:
        assert probe.renderer == "present"
        async with asyncio.TaskGroup() as group:
            for i, (name, w, *_) in enumerate(CALLERS[:count]):
                h = {80: 24, 120: 36, 132: 50}[w]
                c = await probe.open(w, h, name, unread=True, sixteen=w == 80, truecolor=w == 132)
                seats.append(c)
                group.create_task(join(probe, c, i))
                await asyncio.sleep(.8)
        await asyncio.sleep(2)
        lead = seats[0]
        caller = lead.caller
        await settle(lead.session, caller)
        assert foot(caller.screen) is not None
        start = caller.offset
        assert start == len(caller.output)
        replay = [c.caller.replay for c in seats]
        for c in seats[1:]:
            c.caller.replay = lambda: None

        def received() -> None:
            wire.reads.append((len(caller.output), time.perf_counter()))

        caller.replay = received
        sample = inspect_steps if explain else measure
        result = await sample(probe, seats, wire, seconds)
        await asyncio.sleep(.8)
        end = len(caller.output)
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
    assert len({row[0] for row in original.values()}) == len(original) == count
    fresh = Server(root / "world", tcp=True, freeze_heap=True)
    await fresh.start()
    try:
        assert original == records(fresh.core.characters)
    finally:
        await fresh.stop()
    assert not fresh.exit_code and fresh.failure is None
    result["restart_matches"] = True
    lead_screen = caller.screen
    assert start == caller.offset
    result["walk"] = wire.analyse(lead_screen, caller.output, start, end)
    # Resume the same incremental terminal at the last decoded frame.
    caller.offset = wire.last_frame
    for i, c in enumerate(seats):
        finish_replay(c, replay[i])
        assert c.caller.screen_done and c.caller.offset <= len(c.caller.output)
    (root / "keys.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("Central", result["walk"])
    print("All callers returned to NetBBS and their records matched on restart.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--door-python", type=Path, required=True)
    parser.add_argument("--callers", type=int, choices=(5, 8), required=True)
    parser.add_argument("--seconds", type=int, default=360)
    parser.add_argument("--explain", action="store_true",
                        help="Also count observed movement outcomes.")
    args = parser.parse_args()
    if not 10 <= args.seconds <= 480:
        parser.error("Choose between 10 and 480 seconds.")
    asyncio.run(run(args.door_python, args.callers, args.seconds, args.explain))
