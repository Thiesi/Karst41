"""Run the project walking and CPU workloads against the illustrated caller.

Use the same host and interpreter to compare runs. The frame checks use
simulated time. Activity samples use the existing real-time CPU meter.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from karst41.content.loader import load_content, ContentTree
from tests.presentation.budget import MIX, activity, frames, hourly

STREETS = {
    "sodium-row": (12, 11),
    "sodium-tin-halo": (8, 10),
    "terraces-blocks": (45, 3),
    "vatside-clinics": (14, 3),
    "core-tram-hub": (18, 28),
    "core-plaza": (11, 6),
}
# Over a full minute a pedestrian uses the short test lane on the Row.
# Keep both the spawner and the all-steps check. Move the longer walk.
MIX_ROW = (10, 13)
WINDOWS = [(80, 24), (120, 36), (132, 50)]
TIERS = ("16", "256", "truecolor")


def walk(content: ContentTree, width: int, height: int, tier: str) -> None:
    for zone, start in STREETS.items():
        run = frames(content, width, height, tier, presentation=True, zone=zone, start=start)
        if run["successful_moves"] != 40:
            raise RuntimeError(f"{zone} at {start} moved {run['successful_moves']} times")
        print(json.dumps({"cells": [width, height], "tier": tier, "zone": zone, "start": start,
                          "moves": run["successful_moves"], "cpu_ms": run["door_cpu_ms"],
                          "bytes": sum(s["bytes"] for s in run["samples"] if s),
                          "max_delta_16_kib": run["delta_16kib_pass"],
                          "p95_100_ms": run["render_p95_100ms_pass"],
                          **run["summary"]}), flush=True)


def play(content: ContentTree, width: int, height: int, tier: str, seconds: int) -> None:
    # V1's weights and cadence. Both streets have pictures in this build.
    activities: dict[str, Any] = {}
    for what in MIX:
        zone = "sodium-row" if what == "walking where there is no scene" else "sodium-tin-halo"
        start = MIX_ROW if zone == "sodium-row" else STREETS[zone]
        run = activity(content, width, height, tier, what, seconds, presentation=True,
                       zone=zone, start=start)
        print(json.dumps({"cells": [width, height], "tier": tier, "activity": what,
                          "start": start, **run}), flush=True)
        activities[what] = run
    print(json.dumps({"cells": [width, height], "tier": tier, "seconds_each": seconds,
                      "cpu_s_per_hour": hourly(activities)}), flush=True)


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    sizes = {f"{width}x{height}": (width, height) for width, height in WINDOWS}
    parser.add_argument("--size", choices=sizes)
    parser.add_argument("--tier", choices=TIERS)
    parser.add_argument("--mix", type=int, metavar="SECONDS",
                        help="Measure the four activities for this long each instead of the six walks")
    args = parser.parse_args()
    if args.mix is not None and args.mix < 1:
        parser.error("--mix needs at least one second")
    content = load_content(ROOT / "src/karst41/content")
    for width, height in ([sizes[args.size]] if args.size else WINDOWS):
        for tier in ([args.tier] if args.tier else TIERS):
            if args.mix:
                play(content, width, height, tier, args.mix)
            else:
                walk(content, width, height, tier)


if __name__ == "__main__":
    main()
