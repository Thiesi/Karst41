"""Explicit S18 acceptance geography; never loaded by a production world.

Three room anchors temporarily occupy spare Wake floors. S25 owns the
24-door Terraces pool and its lobby and sector allocation.
"""

import json
from pathlib import Path


def build_fixture(shipped: Path, local: Path) -> None:
    directory = local/"zones"
    directory.mkdir(parents=True, exist_ok=True)
    zone = json.loads((shipped/"zones/vatside-wake-hall.json").read_text(encoding="utf-8"))
    # The fixture keeps its original three room sites. In the live hall
    # the sealed northeast bay now holds machinery. Restore just that
    # bay to the S18 test floor and keep the fixture uncharted.
    zone.pop("charted", None)
    zone.pop("public", None)
    sector = json.loads((shipped/"sectors/lat-terraces.json").read_text(encoding="utf-8"))
    cells = [c["id"] for c in sector["cells"] if not c.get("core_id") and not c.get("core_placeholder")
             and c.get("access_kind", "public") == "public"]
    for index, (class_id, origin, door, doorstep, vestibule) in enumerate((
        ("apt_terrace_cell", [2, 13], [4, 12], [4, 11], [2, 0]),
        ("apt_terrace_flat", [12, 13], [14, 12], [14, 11], [2, 0]),
        ("apt_terrace_corner", [23, 2], [25, 6], [25, 7], [2, 3]),
    )):
        zone["objects"].append({"id": f"fixture-home-{index+1}", "tile": door,
            "kind": "apartment_door", "params": {"name": f"FIXTURE home {index+1}", "open": False},
            "housing": {"class_id": class_id, "room": "apartment", "origin": origin,
                "sector": "lat-terraces", "cell": cells[index], "doorstep": doorstep, "vestibule": vestibule}})
    zone["objects"].extend([
        {"id": "fixture-letting", "tile": [6, 8], "kind": "terminal", "params": {"letting": True, "name": "FIXTURE letting"}},
        {"id": "fixture-bank", "tile": [9, 8], "kind": "bank", "params": {"name": "FIXTURE Kestrel impound"}},
    ])
    (directory/"vatside-wake-hall.json").write_text(json.dumps(zone, indent=2)+"\n", encoding="utf-8")
    rows = (shipped/"zones/vatside-wake-hall.map").read_text(encoding="utf-8").splitlines()
    for y in range(1, 11):
        rows[y] = rows[y][:21] + "."*18 + rows[y][39:]
    (directory/"vatside-wake-hall.map").write_text("\n".join(rows)+"\n", encoding="utf-8", newline="\n")
    # Never carry a public illustration across private apartment floors.
    look = json.loads((shipped/"looks/vatside-wake-hall.json").read_text(encoding="utf-8"))
    for feature in ("facades", "ways", "familiar", "landings", "entrances", "counters"):
        look.pop(feature, None)
    (local/"looks").mkdir(exist_ok=True)
    (local/"looks/vatside-wake-hall.json").write_text(json.dumps(look, indent=2)+"\n", encoding="utf-8")
    # Keep the story and its reader, but the sign by Nurse Okafor
    # no longer has a public directory to point into on this map.
    jobs = json.loads((shipped/"contracts.json").read_text(encoding="utf-8"))
    for job in jobs["contracts"]:
        for line in job.get("inscriptions", ()):
            if line.get("address") == ["vatside-wake-hall", "Nurse Okafor"]:
                del line["address"]
    (local/"contracts.json").write_text(json.dumps(jobs, indent=2)+"\n", encoding="utf-8")
