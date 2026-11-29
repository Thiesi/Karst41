"""#318 / review 7256521353 note 1: a saved tile no walk can reach is not
where a character resumes.

The demo map seals the Halo's back room (x 26-34, y 2-3) behind
`halo-back-room`, a locked door without a latch. A character saved there on
the old open Halo would come back shut in. Technical lead's ruling on #323:
at login, a saved tile outside the zone's reachable component recovers
through the spawn, as an unsafe tile does. "Reachable" is walking terrain
of the template: a door counts as walkable unless it is `locked` and not
open. Apartment and Lattice-controlled doors count as walkable, because a
resident or a Lattice action can open them (technical lead, agreed on
#323), so a resident in their own apartment stays put.
"""

from collections import deque
from dataclasses import replace
from pathlib import Path

from karst41.content.loader import load_content
from karst41.content.schema import ObjectSpec
from karst41.server.world.zone import ZoneInstance
from tests.character_helpers import create, place, state
from tests.harness import HeadlessServer

ROOT = Path(__file__).resolve().parents[2]
HALO = 'sodium-tin-halo'
BACK_ROOM = {(x, y) for x in range(26, 35) for y in (2, 3)} - {(34, 3)}  # 17 floor tiles.


def resume_at(game: HeadlessServer, zone: str, tile: tuple[int, int]) -> tuple[int, int]:
    client = game.connect()
    create(game, client, card='none')
    pid = client.session.player_id
    place(game, client, zone, tile)
    assert game.core.world.actors[pid].position == tile
    game.core.sessions.disconnect(client.session)
    restarted = HeadlessServer(game.core.loop.content, character_state=state(game))
    back = restarted.connect()
    assert back.session.player_id == pid
    return restarted.core.world.actors[pid].position


def walk_component(zone: ZoneInstance, start: tuple[int, int]) -> set[tuple[int, int]]:
    """What the live zone lets you walk to, doors as they are now."""
    seen, pending = {start}, deque([start])
    while pending:
        x, y = pending.popleft()
        for tile in ((x + 1, y), (x, y + 1), (x - 1, y), (x, y - 1)):
            if tile not in seen and zone.passable(tile):
                seen.add(tile)
                pending.append(tile)
    return seen


def test_318_a_character_saved_in_the_sealed_back_room_resumes_where_it_can_walk(game: HeadlessServer) -> None:
    zone = game.core.world.zones[HALO]
    assert (28, 2) in BACK_ROOM and zone.passable((28, 2))  # Floor, so free_tile alone kept it.
    position = resume_at(game, HALO, (28, 2))
    assert position not in BACK_ROOM, position
    assert position in walk_component(zone, zone.template.meta.spawn)


def test_318_an_ordinary_saved_tile_is_kept(game: HeadlessServer) -> None:
    assert resume_at(game, HALO, (12, 12)) == (12, 12)


def halo_with_back_door(kind: str, params: dict) -> ZoneInstance:
    content = load_content(ROOT/'src/karst41/content')
    zone = content.zones[HALO]
    objects = tuple(replace(o, kind=kind, params={'name': 'Halo back room', **params})
                    if o.id == 'halo-back-room' else o for o in zone.meta.objects)
    return ZoneInstance(replace(zone, meta=replace(zone.meta, objects=objects)), content.tiles, 7)


def test_318_only_a_locked_door_seals_a_room() -> None:
    """The door rule, on the Halo's own back room."""
    assert not BACK_ROOM & halo_with_back_door('door', {'open': False, 'locked': True}).reachable()
    # A resident's key opens an apartment door: its interior is not stranded.
    assert BACK_ROOM <= halo_with_back_door('apartment_door', {}).reachable()
    # A Lattice-controlled door can be opened from the Lattice.
    assert BACK_ROOM <= halo_with_back_door('door', {'open': False, 'control': 'back-door'}).reachable()
    # A shut but unlocked door is opened by anyone.
    assert BACK_ROOM <= halo_with_back_door('door', {'open': False}).reachable()


def test_318_a_landing_counts_as_reachable_ground() -> None:
    zone = halo_with_back_door('door', {'open': False, 'locked': True})
    assert (28, 2) not in zone.reachable()
    assert (28, 2) in zone.reachable(frozenset({(28, 2)}))  # Travel that lands inside reaches it.


def test_318_the_component_is_cached_per_template_and_rebuilt_when_the_map_changes() -> None:
    zone = halo_with_back_door('door', {'open': False, 'locked': True})
    first = zone.reachable()
    assert zone.reachable() is first
    door = next(o for o in zone.template.meta.objects if o.id == 'halo-back-room')
    opened = replace(door, params={'name': 'Halo back room', 'open': True})
    zone.template = replace(zone.template, meta=replace(zone.template.meta, objects=tuple(
        opened if o.id == door.id else o for o in zone.template.meta.objects)))
    assert BACK_ROOM <= zone.reachable()


def test_318_only_the_halo_back_room_is_sealed_by_a_locked_door() -> None:
    """The technical lead's inventory: every region a locked door seals off,
    in every shipped zone (zone, door, floor tiles), so we know whom the rule
    can relocate. Floor no door leads to at all is listed apart."""
    content = load_content(ROOT/'src/karst41/content')
    sealed: dict[tuple[str, str], int] = {}
    for zid, template in content.zones.items():
        zone = ZoneInstance(template, content.tiles, 7)
        locked = [o for o in template.meta.objects if o.params.get('locked') and not o.params.get('open')]
        if not locked:
            continue
        reached = zone.reachable()
        unlocked = ZoneInstance(replace(template, meta=replace(template.meta, objects=tuple(
            replace(o, params={**o.params, 'locked': False}) for o in template.meta.objects))), content.tiles, 7)
        freed = unlocked.reachable() - reached - {o.tile for o in locked}
        for door in locked:
            sealed[zid, door.id] = len(freed)
    assert sealed == {(HALO, 'halo-back-room'): 17}
