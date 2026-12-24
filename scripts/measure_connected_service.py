"""Time return visits with karst41 serve in a separate process.

From a disposable checkout, with the same interpreters as measure_connected_keys.
Local NetBBS and real native doors. No running node or world required.
The driver never accepts a path to a city or credentials. Read the results
in .test-tmp/native-return/service.json before cleaning up the test checkout.
"""
from __future__ import annotations

import argparse
import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any

from accept_s10_netbbs import CombatCaller, Connection, NativeProbe, REPO, wait
from acceptance_settle import FRAME_END, frame_whole
from karst41.admin.client import request
from karst41.server.rules.character import SLEEPER_SECONDS
from measure_connected_evening import (
    CALLERS, KEYS, Server, distribution, finish_replay, join, records,
)
from measure_connected_keys import foot
from netbbs.auth.users import get_user_by_id

END = re.compile(b"|".join(map(re.escape, FRAME_END)))
HEIGHT = {80: 24, 120: 36, 132: 50}
TMP = REPO / ".test-tmp"
ROOT = TMP / "native-return"
CITY = ROOT / "world"
Tile = tuple[int, int]
Record = dict[str, Any]


async def prepare(probe: NativeProbe, count: int) -> tuple[Record, list[str]]:
    """Finish registration before anyone starts walking. Never move a blocker."""
    seats = []
    for name, width, *_ in CALLERS[:count]:
        seats.append(await probe.open(width, HEIGHT[width], name, unread=True,
                                      sixteen=width == 80, truecolor=width == 132))
    # The driver waits if its exact goal is occupied. Someone doubling
    # back from the signature could wait for a caller on the corridor
    # door who in turn needs the signature tile. Let the through traffic
    # pass before the local visitor walks back to the Hall counter.
    async with asyncio.TaskGroup() as group:
        for i, c in enumerate(seats):
            if CALLERS[i][2]:
                group.create_task(join(probe, c, i))
                await asyncio.sleep(3)
    for i, c in enumerate(seats):
        if not CALLERS[i][2]:
            await join(probe, c, i)
    for i, c in enumerate(seats):
        await probe.leave(c, f"out-{i}")
    assert not probe.service.status()["players"] and not probe.moved_aside
    # Game design §2. Leaving a contested street can put a caller in
    # a different zone while we start the separate process. Let that
    # happen in game time before asking where to expect each return.
    if probe.game.sleepers:
        print("Waiting for sleepers to reach safety", flush=True)
        await wait(lambda: not probe.game.sleepers, SLEEPER_SECONDS + 30)
    await probe.service.stop()
    assert not probe.service.exit_code and probe.service.failure is None
    original = records(probe.game)
    assert len({row[0] for row in original.values()}) == len(original) == count
    names = [name for name, *_ in CALLERS[:count]]
    zones = probe.service.world.zones
    return original, [zones[original[name][1]].template.meta.name for name in names]


@asynccontextmanager
async def separate_service() -> AsyncIterator[None]:
    """The first service has drained and released this new installation."""
    assert not (CITY / "run/karst41.pid").exists() and CITY.resolve() == CITY
    env = dict(os.environ, PYTHONPATH=str(REPO / "src"), PYTHONDONTWRITEBYTECODE="1")
    args = ["--tcp"] if os.name == "nt" else []
    child = await asyncio.create_subprocess_exec(
        sys.executable, "-B", "-X", "utf8", "-m", "karst41", "serve", *args,
        "--install-dir", str(CITY), env=env, stdin=asyncio.subprocess.DEVNULL,
    )
    try:
        async with asyncio.timeout(90):
            while child.returncode is None:
                if (CITY / "run/karst41.pid").is_file():
                    try:
                        status = await request(CITY, "status")
                    except (RuntimeError, OSError):
                        pass
                    else:
                        assert not status["players"]
                        break
                await asyncio.sleep(.5)
            else:
                raise RuntimeError(f"Service exited during startup ({child.returncode})")
        yield
    finally:
        # Always wait for our own child. Allow the local status socket to
        # become ready or close while the process is exiting.
        async with asyncio.timeout(60):
            while child.returncode is None:
                try:
                    await request(CITY, "stop")
                    break
                except (RuntimeError, OSError):
                    await asyncio.sleep(.5)
        result = await asyncio.wait_for(child.wait(), 60)
        assert result == 0


async def dial(probe: NativeProbe, i: int, user_id: int, title: str) -> Connection:
    """Return via the actual picker. Do not query the game for a live avatar."""
    width = CALLERS[i][1]
    height = HEIGHT[width]
    probe.accounts.append((get_user_by_id(probe.db, user_id), width == 80))
    reader, writer = await asyncio.open_connection("127.0.0.1", probe.node.port)

    async def send(data: bytes) -> None:
        writer.write(data)
        await writer.drain()

    async def pump() -> None:
        while chunk := await reader.read(65536):
            caller.output.extend(chunk)
            caller.replay()

    try:
        writer.write(b"\xff\xfb\x1f\xff\xfa\x1f" + width.to_bytes(2, "big") +
                     height.to_bytes(2, "big") + b"\xff\xf0")
        term = b"xterm-direct" if width == 132 else b"xterm-256color"
        writer.write(b"\xff\xfb\x18\xff\xfa\x18\x00" + term + b"\xff\xf0")
        if width == 132:
            writer.write(b"\xff\xfb\x27\xff\xfa\x27\x00\x00COLORTERM\x01truecolor\xff\xf0")
        await writer.drain()
        caller = CombatCaller(lambda: reader.read(65536), send, width, height, False)
        await caller.expect("Available doors")
        await caller.write(b"\x1b[B\r")
        await caller.until(lambda: title in caller.screen.screen_text().splitlines()[0]
                           and frame_whole(caller.output), timeout=36)
    except BaseException:
        writer.close()
        await writer.wait_closed()
        raise
    seat = Connection(caller, writer, asyncio.create_task(pump()), None, None)
    probe.connections.append(seat)
    print("Back", i, title, flush=True)
    return seat


async def visit(c: Connection, i: int, until: float) -> Record:
    """Use the same key patterns as the first walk, without access to the game."""
    _, _, _, _, pace, pattern = CALLERS[i]
    await asyncio.sleep(.31 * i)
    start_bytes = len(c.caller.output)
    count = 0
    while time.monotonic() < until:
        for token in pattern.split():
            if token.isdigit():
                await asyncio.sleep(min(float(token), max(0, until - time.monotonic())))
                continue
            key, _, repeat = token.partition("*")
            for _ in range(int(repeat or 1)):
                if time.monotonic() >= until:
                    break
                assert not c.pump.done()
                await c.caller.write(KEYS.get(key, key.encode()))
                count += 1
                await asyncio.sleep(pace)
        pattern = pattern.replace("m 2 a", "p 2")
    return {"seat": i, "keys": count, "bytes": len(c.caller.output) - start_bytes,
            "frames": sum(c.caller.output.count(tail, start_bytes) for tail in FRAME_END)}


def observations(keys: list[tuple[float, Tile, int]],
                 pictures: list[tuple[float, Tile | None]]) -> Record:
    """Compare the first changed picture before the next key with the expected step."""
    hits: list[float] = []
    same = other = 0
    i = 0
    for n, (sent, (x, y), dx) in enumerate(keys):
        next_sent = keys[n+1][0] if n+1 < len(keys) else float("inf")
        first = None
        while i < len(pictures) and pictures[i][0] < next_sent:
            t, mark = pictures[i]
            if sent <= t and mark != (x, y) and first is None:
                first = (t, mark)
            i += 1
        if first is None:
            same += 1
        elif first[1] == (x+dx, y):
            hits.append(1000 * (first[0] - sent))
        else:
            other += 1
    return dict(keys=len(keys), visible=len(hits), unchanged=same, unexpected=other,
                ms=distribution(hits) if hits else None)


def check_observations() -> None:
    """An old screen, a successful turn, a hold and a change in the wrong direction."""
    result = observations(
        [(1., (7, 3), 1), (2., (8, 3), 1), (3., (8, 3), -1)],
        [(.7, (8, 3)), (.9, (7, 3)), (1.05, (7, 3)), (1.17, (8, 3)), (3.1, (9, 3))],
    )
    assert result["visible"] == 1 and result["ms"]["p50"] == 170
    assert result["unchanged"] == result["unexpected"] == 1


class Walk:
    def __init__(self, c: Connection) -> None:
        self.c = c
        self.mark: Tile | None = foot(c.caller.screen)
        assert self.mark is not None
        self.pictures: list[tuple[float, Tile | None]] = [(time.perf_counter(), self.mark)]
        self.keys: list[tuple[float, Tile, int]] = []
        self.chat = 0
        self.reads = 0

    def replay(self) -> None:
        # A read may end mid-frame. Timestamp before painting. Interpret only
        # whole frames. Leave the incomplete tail at the current offset.
        arrived = time.perf_counter()
        self.reads += 1
        caller = self.c.caller
        for match in END.finditer(caller.output, caller.offset):
            stop = match.end()
            caller.screen.write(bytes(caller.output[caller.offset:stop]))
            caller.offset = stop
            self.mark = foot(caller.screen)
            self.pictures.append((arrived, self.mark))
            self.chat += int(any(row.lstrip(" ║│").startswith("Say:")
                                 for row in caller.screen.screen_text().splitlines()))

    async def go(self, until: float) -> None:
        """Pace four visible squares. Turn around if the lane is held."""
        assert self.mark is not None
        x0, y0 = self.mark
        dx = 1
        while time.monotonic() < until:
            assert not self.c.pump.done() and not self.chat and self.mark is not None
            x, y = self.mark
            assert y == y0 and x0-1 <= x <= x0+4, (x0, y0, x, y)
            if x >= x0+3:
                dx = -1
            elif x <= x0:
                dx = 1
            elif self.keys and self.keys[-1][1] == self.mark:
                dx = -dx
            data = KEYS["right" if dx > 0 else "left"]
            self.keys.append((time.perf_counter(), self.mark, dx))
            await self.c.caller.write(data)
            await asyncio.sleep((.44, .57, .83, .68)[len(self.keys) % 4])

    def summary(self) -> Record:
        return dict(**observations(self.keys, self.pictures), chat=self.chat,
                    frames=len(self.pictures)-1, reads=self.reads, first=self.pictures[0][1],
                    last=self.mark)


async def sample(probe: NativeProbe, before: Record, titles: list[str], seconds: int) -> Record:
    count = len(titles)
    seats = []
    for i, (name, *_) in enumerate(CALLERS[:count]):
        seats.append(await dial(probe, i, int(before[name][0]), titles[i]))
    await asyncio.sleep(2)
    first = await request(CITY, "who")
    handles = {row["handle"].casefold() for row in first}
    assert len(first) == count
    assert handles == {f"S10{name}{w}".casefold() for name, w, *_ in CALLERS[:count]}
    assert all(not c.pump.done() for c in seats)
    await wait(lambda: frame_whole(seats[0].caller.output))
    old = [c.caller.replay for c in seats]
    walker = Walk(seats[0])
    seats[0].caller.replay = walker.replay
    for c in seats[1:]:
        c.caller.replay = lambda: None
    status: list[Record] = []

    async def report() -> None:
        r = await request(CITY, "status")
        assert r["players"] == count
        row = dict(s=round(time.monotonic()-start, 1), players=r["players"], zones=r["active_zones"],
                   p50_ms=round(r["tick_p50_ms"], 3), p99_ms=round(r["tick_p99_ms"], 3),
                   paused=r["paused_ticks"], writer_lag_s=r["persistence_lag"])
        status.append(row)
        print("Status", row, "arrows", len(walker.keys), flush=True)

    async def during() -> None:
        for i in range(60, seconds-5, 60):
            await asyncio.sleep(max(0, start+i-time.monotonic()))
            await report()

    start = time.monotonic()
    await report()
    end = start + seconds
    async with asyncio.TaskGroup() as group:
        group.create_task(during())
        group.create_task(walker.go(end))
        visitors = [group.create_task(visit(c, i, end)) for i, c in enumerate(seats[1:], 1)]
    await report()
    await asyncio.sleep(1)
    last = await request(CITY, "who")
    assert {row["handle"].casefold() for row in last} == handles and len(last) == count
    assert min(row["connected_s"] for row in last) >= seconds-1
    assert all(not c.pump.done() for c in seats)
    result = dict(callers=count, seconds=seconds, snapshots=status, walk=walker.summary(),
                  others=[x.result() for x in visitors],
                  zones_at_start=sorted(str(x["zone"]) for x in first),
                  zones_at_end=sorted(str(x["zone"]) for x in last))
    print("Central", result["walk"], flush=True)
    seats[0].caller.replay = old[0]
    for delay in (.72, 1.6):
        for c in seats:
            await c.caller.write(b"\x1b")
        await asyncio.sleep(delay)
    for i, c in enumerate(seats):
        await probe.leave(c, "end-" + str(i))
    final = await request(CITY, "status")
    assert final["players"] == 0 and not probe.connections
    for i, c in enumerate(seats):
        if i:
            finish_replay(c, old[i])
        assert c.caller.screen_done and c.caller.offset <= len(c.caller.output)
    return result


async def run(door_python: Path, count: int, seconds: int) -> None:
    if not __debug__ or REPO != Path.cwd():
        raise SystemExit("Run at the repo root, with assertions enabled.")
    if any(p.is_symlink() or p.is_junction() for p in (TMP, ROOT)):
        raise SystemExit("Use plain directories inside this checkout.")
    check_observations()
    ROOT.mkdir(parents=True, exist_ok=False)
    probe = NativeProbe(ROOT, door_python, False, door_environment={"DOOR_KARST41_PRESENTATION": "1"})
    await probe.start()
    try:
        assert probe.renderer == "present"
        original, titles = await prepare(probe, count)
        async with separate_service():
            result = await sample(probe, original, titles, seconds)
    finally:
        await probe.close()
    assert not probe.errors and not probe.connections and not probe.accounts

    fresh = Server(CITY, tcp=True, freeze_heap=True)
    await fresh.start()
    try:
        after = records(fresh.core.characters)
        assert set(after) == set(original)
        assert all(after[name][0] == original[name][0] for name in original)
    finally:
        await fresh.stop()
    assert not fresh.exit_code and fresh.failure is None
    lead = CALLERS[0][0]
    assert original[lead][1] == after[lead][1] == "core-tram-hub"
    result.update(same_accounts=True, returned_to_bbs=count,
                  same_balances=sum(after[n][3:5] == original[n][3:5] for n in original),
                  same_inventory=sum(after[n][6] == original[n][6] for n in original),
                  first_hub=original[lead][2], last_hub=after[lead][2])
    (ROOT / "service.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("All visitors left through NetBBS and their identities matched on restart.")
    print("Unchanged balances", result["same_balances"], "unchanged bags", result["same_inventory"])
    assert all(c["frames"] and c["keys"] for c in result["others"]), result["others"]
    assert result["walk"]["visible"] and not result["walk"]["chat"], result["walk"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--door-python", type=Path, required=True)
    parser.add_argument("--callers", type=int, choices=(5, 8), required=True)
    parser.add_argument("--seconds", type=int, default=720)
    args = parser.parse_args()
    if not 20 <= args.seconds <= 720:
        parser.error("Choose between 20 and 720 seconds.")
    asyncio.run(run(args.door_python, args.callers, args.seconds))
