"""Repeat busy walks in up to six opening locations, from the checkout being measured.

Local comparison only. No database, sockets, real-time pacing or terminal.
The simulation runs under the headless harness. The wall timer surrounds a
step, including view production. It excludes the separate encoding below.
This is not the native S11 check or the mixed hour proposed for S29.
"""

from __future__ import annotations

from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import sys
import time

# The same probe can be run from an archived original tree.
ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from karst41.content.loader import load_content
from karst41.server.protocol import Frame, encode
from tests.character_helpers import create, place
from tests.harness import FakeClient, HeadlessServer

PLACES = (
    ("vatside-clinics", (9, 3)), ("core-plaza", (47, 21)), ("sodium-row", (16, 5)),
    ("sodium-tin-halo", (8, 10)), ("terraces-blocks", (45, 3)), ("core-tram-hub", (18, 28)),
)
CALLERS, WARM, SAMPLES = 16, 20, 300


def distribution(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    if not ordered:
        return {}
    return {f"p{p}": round(ordered[(len(ordered) * p + 99) // 100 - 1], 3)
            for p in (50, 95, 99, 100)}


def drain(game: HeadlessServer, client: FakeClient) -> list[Frame]:
    frames = game.frames_for(client)
    assert not client.session.closed
    client.session.acknowledge(client.session.view_revision)
    return frames


def measure(width: int, height: int, callers: int = CALLERS) -> dict[str, object]:
    game = HeadlessServer(load_content(ROOT / "src/karst41/content"), character_state={})
    clients: list[FakeClient] = []
    actors = []
    for i in range(callers):
        name = f"Person{chr(65+i)}"
        client = game.connect({"user_id": i+1, "handle": name, "node_name": "lab"},
                              width=width, height=height)
        assert client.session is not None
        clients.append(client)
        create(game, client, archetype=0, name=name, card="none")
        actor = game.core.characters.sim.avatars[client.session.user_id].actor
        zone, start = PLACES[i % len(PLACES)]
        place(game, client, zone, game.core.world.free_tile(zone, start, actor))
        actors.append(actor)
        for caller in clients:
            drain(game, caller)
        game.commit_commerce()

    samples: list[float] = []
    deltas: list[float] = []
    full = 0
    trace, frames = hashlib.sha256(), hashlib.sha256()
    moves = [0] * callers
    for tick in range(-WARM, SAMPLES):
        before = [actor.position for actor in actors]
        for j, client in enumerate(clients):
            phase = tick + j
            if phase % 2 == 0:
                key = "right" if phase % 8 < 4 else "left"
                client.send(Frame("key", {"k": key, "t": 0}))
        start_ns = time.perf_counter_ns()
        game.step()
        elapsed = (time.perf_counter_ns() - start_ns) / 1e6
        game.commit_characters()
        game.commit_commerce()
        sent = [(frame.type, encode(frame)) for client in clients for frame in drain(game, client)]
        if tick < 0:
            continue
        samples.append(elapsed)
        for j, actor in enumerate(actors):
            moves[j] += actor.position != before[j]
            trace.update(str((actor.position, actor.health)).encode())
        for kind, data in sent:
            frames.update(data)
            if kind == "delta":
                deltas.append(len(data))
            elif kind == "view":
                full += 1
    assert min(moves) > 0
    return {"size": [width, height], "callers": callers, "zones": sorted({a.zone for a in actors}),
            "steps": len(samples), "moves": moves, "trace": trace.hexdigest(), "frames": frames.hexdigest(),
            "tick_ms": distribution(samples), "views": full, "deltas": len(deltas),
            "delta_bytes": distribution(deltas)}


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--size", choices=("80x24", "132x50"), default="80x24")
    parser.add_argument("--callers", type=int, choices=(5, 6, 7, 8, 16), default=CALLERS,
                        help="Five through eight for the first audience, sixteen to stress the service.")
    args = parser.parse_args()
    width, height = map(int, args.size.split("x"))
    print(json.dumps(measure(width, height, args.callers), indent=2))


if __name__ == "__main__":
    main()
