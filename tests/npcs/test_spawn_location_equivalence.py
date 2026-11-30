"""#194: Spawners.location picks the same tile with the same RNG draws, cheaper.

The original built `occupied | reserved` once per candidate tile. On the
Row's 92x24 regular region that was 2208 unions per spawn, about 13 ms in
S11. The new code builds it once. This test runs the original, frozen
here, against the new one on the shipped Sodium Row spawners, across many
occupancy and player layouts, each from an identical RNG state.
"""

from __future__ import annotations

import random
import time
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import load_content
from karst41.server.npcs import spawn
from karst41.server.npcs.spawn import SPAWN_CLEARANCE
from tests.harness import HeadlessServer


def reference_location(spawners: Any, zone: Any, spawner: Any) -> Any:
    # #319 adds posts to the rule both sides follow: a posted spawner's
    # candidates are its posts, and a resident away still owns its home.
    candidates = ([post.tile for post in spawner.posts] if spawner.posts
                  else spawner.region.tiles() if spawner.region else [spawner.tile])
    occupied = {a.position for a in zone.actors.values() if not a.behaviour.get("training")}
    if spawner.posts:
        occupied |= {tuple(a.behaviour["home"]) for a in zone.actors.values() if a.behaviour.get("posted")}
    reserved = spawners.reserved(zone)
    candidates = [t for t in candidates if t is not None and zone.can_enter(None, t)
                  and not zone.tiles[zone.tile_id(t)].hazard and t not in occupied | reserved]
    players = [a.position for a in zone.actors.values() if a.kind == "player"]
    if players and candidates:
        clearance = {t: min(max(abs(t[0]-p[0]), abs(t[1]-p[1])) for p in players) for t in candidates}
        preferred = [t for t in candidates if clearance[t] > SPAWN_CLEARANCE]
        farthest = max(clearance.values())
        candidates = preferred or [t for t in candidates if clearance[t] == farthest]
    return zone.rng.choice(candidates) if candidates else None


@pytest.fixture(scope="module")
def row() -> Any:
    content = load_content(Path(__file__).parents[2] / "src/karst41/content")
    game = HeadlessServer(content, character_state={})
    client = game.connect()
    game.step()
    zone = game.core.world.zones["sodium-row"]
    return game, zone, client


def test_the_same_tile_and_the_same_rng_draws_across_layouts(row: Any) -> None:
    game, zone, _ = row
    spawners = game.core.npcs.spawners
    shuffle = random.Random(194)
    actors = list(zone.actors.values())
    wall = next(key for key, tile in zone.tiles.items() if not tile.passable)
    doors = list(zone.doors.values())
    saved = (dict(zone.geometry), zone.geometry_revision, [door.open for door in doors])
    for layout in range(60):
        for actor in actors:  # Move the cast around (positions only; the zone's own state is untouched).
            actor.x, actor.y = shuffle.randrange(zone.template.width), shuffle.randrange(zone.template.height)
        if layout % 7 == 3 and doors:  # A door changes state: the cached ground must follow.
            door = shuffle.choice(doors)
            door.open = not door.open
        if layout % 11 == 5:  # The map changes: new geometry, new revision.
            zone.geometry = {**zone.geometry, **{(shuffle.randrange(3, 95), shuffle.randrange(3, 27)): wall
                                                 for _ in range(40)}}
            zone.geometry_revision += 1
        for spec in zone.template.meta.spawners:
            state = zone.rng.getstate()
            expected = reference_location(spawners, zone, spec)
            after_reference = zone.rng.getstate()
            zone.rng.setstate(state)
            assert spawners.location(zone, spec) == expected, (layout, spec.id)
            assert zone.rng.getstate() == after_reference, "the same RNG draws"
    zone.geometry, zone.geometry_revision = saved[0], saved[1]
    for door, opened in zip(doors, saved[2]):
        door.open = opened


def test_the_rows_regular_region_is_now_cheap(row: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """With an S11-like crowd on the Row (stand-ins: only their positions are read)."""
    from types import SimpleNamespace
    # tests/conftest.py turns spawn.CHECK_REUSE on for the whole suite (#277): every
    # ground cache hit then re-walks the region to compare, which is exactly the cost
    # this timing measures the absence of. Time the production path, with it off.
    # (Equivalence is checked elsewhere, with the guard on.)
    monkeypatch.setattr(spawn, "CHECK_REUSE", False)
    game, zone, _ = row
    spawners = game.core.npcs.spawners
    regular = next(sp for sp in zone.template.meta.spawners if sp.id == "sodium-regular")
    crowd = {f"stand-in:{n}": SimpleNamespace(position=(10 + n % 80, 5 + n // 80 * 3), behaviour={}, kind="npc")
             for n in range(60)}
    zone.actors.update(crowd)
    state = zone.rng.getstate()

    def timed(function: Any) -> float:
        zone.rng.setstate(state)
        began = time.perf_counter()
        for _ in range(20):
            function(zone, regular)
        return (time.perf_counter() - began) / 20 * 1000
    old = timed(lambda z, s: reference_location(spawners, z, s))
    new = timed(spawners.location)
    for key in crowd:
        del zone.actors[key]
    print(f"sodium-regular location with 60 actors: {old:.2f} ms -> {new:.2f} ms")
    assert new < old / 2, (old, new)


def test_a_rebuilt_zone_instance_never_uses_the_old_instances_ground(row: Any) -> None:
    """Technical lead: a new instance at geometry revision 0 with different geometry starts cold."""
    from karst41.server.world.zone import ZoneInstance
    game, zone, _ = row
    spawners = game.core.npcs.spawners
    regular = next(sp for sp in zone.template.meta.spawners if sp.id == "sodium-regular")
    spawners.location(zone, regular)  # Fill the cache from the old instance.
    wall = next(key for key, tile in zone.tiles.items() if not tile.passable)
    rebuilt = ZoneInstance(zone.template, zone.tiles, zone.seed)  # Same template, revision 0...
    rebuilt.geometry = {(x, y): wall for x in range(3, 60) for y in range(3, 27)}  # ...different geometry.
    rebuilt.geometry_revision = zone.geometry_revision  # The same revision number as the cached state.
    for _ in range(5):
        state = rebuilt.rng.getstate()
        expected = reference_location(spawners, rebuilt, regular)
        rebuilt.rng.setstate(state)
        assert spawners.location(rebuilt, regular) == expected
        assert expected is None or expected[0] >= 60, "never a tile the new geometry walls off"


def zones_with_spawners() -> list[str]:
    content = load_content(Path(__file__).parents[2] / "src/karst41/content")
    return sorted(zid for zid, zone in content.zones.items() if zone.meta.spawners)


@pytest.mark.parametrize("zone_id", zones_with_spawners())
def test_every_shipped_spawner_in_every_zone_picks_mains_tile(zone_id: str) -> None:
    """Technical lead, after #276: the Row's equivalence, extended to every shipped zone and spawner."""
    from types import SimpleNamespace
    content = load_content(Path(__file__).parents[2] / "src/karst41/content")
    game = HeadlessServer(content, character_state={})
    game.connect()
    game.step()
    zone = game.core.world.zones[zone_id]
    spawners = game.core.npcs.spawners
    specs = [*zone.template.meta.spawners, *spawners.extra(zone)]
    assert specs
    shuffle = random.Random(f"194:{zone_id}")
    width, height = zone.template.width, zone.template.height
    wall = next(key for key, tile in zone.tiles.items() if not tile.passable)
    doors = list(zone.doors.values())
    saved = (dict(zone.actors), dict(zone.geometry), zone.geometry_revision, [door.open for door in doors])
    try:
        for layout in range(30):
            zone.actors.clear()
            zone.actors.update(saved[0])
            for n in range(shuffle.randrange(0, 40)):  # A crowd: only positions, behaviour and kind are read.
                zone.actors[f"stand-in:{n}"] = SimpleNamespace(
                    position=(shuffle.randrange(width), shuffle.randrange(height)), behaviour={}, kind="npc")
            if layout % 2:  # A player in the zone, so the clearance rule runs.
                zone.actors["stand-in:player"] = SimpleNamespace(
                    position=(shuffle.randrange(width), shuffle.randrange(height)), behaviour={}, kind="player")
            if layout % 7 == 3 and doors:
                door = shuffle.choice(doors)
                door.open = not door.open
            if layout % 11 == 5:
                zone.geometry = {**zone.geometry, **{(shuffle.randrange(width), shuffle.randrange(height)): wall
                                                     for _ in range(max(8, width * height // 60))}}
                zone.geometry_revision += 1
            for spec in specs:
                state = zone.rng.getstate()
                expected = reference_location(spawners, zone, spec)
                after = zone.rng.getstate()
                zone.rng.setstate(state)
                assert spawners.location(zone, spec) == expected, (zone_id, layout, spec.id)
                assert zone.rng.getstate() == after, (zone_id, layout, spec.id, "RNG draws differ")
    finally:
        zone.actors.clear()
        zone.actors.update(saved[0])
        zone.geometry, zone.geometry_revision = saved[1], saved[2]
        for door, opened in zip(doors, saved[3]):
            door.open = opened
