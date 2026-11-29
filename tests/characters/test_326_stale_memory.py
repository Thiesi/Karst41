"""#326: remembered terrain from an old map is dropped when the map changed.

Found on #323 (review 7259539557): a character who charted the old Row or
Halo kept the old layout's cells, because both maps kept their size. On
load a zone's memory is kept only if every remembered cell is still the
map's tile there: the template's, or one a declared layout sets (memory
records `tile_id`, which a geometry layer changes). Otherwise the zone's
whole memory goes (technical lead: half an old corridor is worse than
none). No hash: no save that exists today carries one.
"""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from karst41.content.loader import load_content
from karst41.content.schema import TileChange, ZoneLayout
from karst41.server.players import unpack_memory
from karst41.server.world.zone import ZoneInstance
from tests.character_helpers import create, place, state
from tests.harness import HeadlessServer

ROOT = Path(__file__).resolve().parents[2]
HALL, CLINICS = 'vatside-wake-hall', 'vatside-clinics'


def charted(game: HeadlessServer) -> tuple[dict, int]:
    """A character with remembered cells in the hall and Clinic Row, logged out."""
    client = game.connect()
    create(game, client, card='none')
    pid = client.session.player_id
    place(game, client, CLINICS, game.core.world.zones[CLINICS].template.meta.spawn or (77, 3))
    place(game, client, HALL, game.core.world.zones[HALL].template.meta.spawn)
    game.step(2)
    remembered = game.core.characters.sim.avatars[client.session.user_id].perception.remembered
    assert remembered.get(HALL) and remembered.get(CLINICS)
    game.core.sessions.disconnect(client.session)
    return state(game), pid


def resume(content, saved: dict) -> dict:
    game = HeadlessServer(content, character_state=saved)
    back = game.connect()
    return game, game.core.characters.sim.avatars[back.session.user_id].perception.remembered


def relaid(content, zone_id: str, cells: list) -> object:
    """The same zone, same size, with these cells turned to wall or floor."""
    changed = deepcopy(content)
    zone = changed.zones[zone_id]
    grid = [list(row) for row in zone.grid]
    for x, y in cells:
        grid[y][x] = 'floor' if grid[y][x] == 'wall' else 'wall'
    changed.zones[zone_id] = replace(zone, grid=tuple(tuple(row) for row in grid))
    return changed


def test_326_a_zone_relaid_while_away_comes_back_uncharted(game: HeadlessServer) -> None:
    saved, pid = charted(game)
    content = game.core.loop.content
    # Re-lay one remembered hall cell, as an S25c re-layout does: same size.
    blob = saved['players'][0]['progress']['memory'][HALL]
    zone = content.zones[HALL]
    remembered = unpack_memory(blob, zone.width, zone.height)
    cell = next(t for t, key in sorted(remembered.items()) if key == 'floor')
    restarted, memory = resume(relaid(content, HALL, [cell]), saved)
    assert not memory.get(HALL)                                  # The whole hall memory went.
    assert memory.get(CLINICS)                                   # Clinic Row's stayed.
    assert HALL not in restarted.core.characters.players[pid].progress['memory']  # Not kept for next time.


def test_326_an_unchanged_map_keeps_its_memory(game: HeadlessServer) -> None:
    saved, _ = charted(game)
    _, memory = resume(game.core.loop.content, saved)
    assert memory.get(HALL) and memory.get(CLINICS)


def test_326_a_change_in_cells_never_seen_keeps_the_memory(game: HeadlessServer) -> None:
    saved, _ = charted(game)
    content = game.core.loop.content
    zone = content.zones[HALL]
    remembered = unpack_memory(saved['players'][0]['progress']['memory'][HALL], zone.width, zone.height)
    unseen = next((x, y) for y in range(1, zone.height - 1) for x in range(1, zone.width - 1)
                  if (x, y) not in remembered)
    _, memory = resume(relaid(content, HALL, [unseen]), saved)
    assert memory.get(HALL) == remembered


def test_326_a_cell_remembered_under_a_declared_layout_is_still_true() -> None:
    """Memory records tile_id, which a geometry layer changes. Every runtime
    layer (scheduled layouts, contract services, events, interlock pumps and
    gantries) composes one of the zone's declared layouts, and only compose()
    writes zone.geometry; door, shutter and lockdown controls change a door's
    open state, never its tile. So the template plus the declared layouts is
    the whole set of true tiles."""
    content = load_content(ROOT/'src/karst41/content')
    zone = content.zones[HALL]
    floor = next((x, y) for y in range(zone.height) for x in range(zone.width) if zone.grid[y][x] == 'floor')
    layout = ZoneLayout('flooded', (TileChange(floor, 'water'),))
    instance = ZoneInstance(replace(zone, meta=replace(zone.meta, layouts=(*zone.meta.layouts, layout))),
                            content.tiles, 7)
    assert instance.remembers_truly({floor: 'water'})            # Seen while the layout was on.
    assert instance.remembers_truly({floor: 'floor'})            # Seen without it.
    assert not instance.remembers_truly({floor: 'wall'})         # Neither: the map changed.


def test_326_a_door_shut_by_a_control_keeps_the_memory(game: HeadlessServer) -> None:
    """A lockdown or shutter shuts a door object; the tile id stays the map's."""
    zone = game.core.world.zones['core-plaza']
    door = next(o for o in zone.objects.values() if o.spec.kind == 'door' and o.spec.params.get('control'))
    before = zone.tile_id(door.spec.tile)
    zone.set_door(door.spec.id, not door.open)
    assert zone.tile_id(door.spec.tile) == before
    assert zone.remembers_truly({door.spec.tile: zone.tile_id(door.spec.tile)})


def test_326_the_row_charted_before_323_is_dropped_on_the_shipped_row(game: HeadlessServer) -> None:
    """The case #323 found: a character charted the open Row that main shipped
    before #318, then the server restarted on the shipped Row (#323, the
    round-4 demo map, same size). The old map is kept as a fixture, byte for
    byte the pre-#318 `sodium-row.map`; the new one is the shipped content."""
    from karst41.content.formats import parse_map
    shipped = game.core.loop.content
    grid, problems = parse_map((ROOT/'tests/characters/fixtures/sodium-row-pre-318.map').read_text(encoding='utf-8'),
                               'pre-#318 Row', {t.char: t.id for t in shipped.tiles.values()})
    assert not problems
    row = shipped.zones['sodium-row']
    assert (len(grid[0]), len(grid)) == (row.width, row.height)  # Same size, so the blob still loads.
    assert tuple(tuple(r) for r in grid) != row.grid
    old = deepcopy(shipped)
    old.zones['sodium-row'] = replace(row, grid=tuple(tuple(r) for r in grid))
    before = HeadlessServer(old, character_state={})
    client = before.connect()
    create(before, client, card='none')
    pid = client.session.player_id
    place(before, client, 'sodium-row', (20, 12))  # The old Row's open street.
    before.step(2)
    remembered = before.core.characters.sim.avatars[client.session.user_id].perception.remembered.get('sodium-row')
    assert remembered
    before.core.sessions.disconnect(client.session)
    saved = state(before)
    assert not game.core.world.zones['sodium-row'].remembers_truly(remembered)
    restarted, memory = resume(shipped, saved)
    assert not memory.get('sodium-row')
    assert 'sodium-row' not in restarted.core.characters.players[pid].progress['memory']


def test_326_an_event_hazard_seen_before_logout_keeps_the_memory(game: HeadlessServer) -> None:
    """Review 7260650636: an event hazard paints its sites with the hazard
    tile through a layout built on the spot (event_world.py), not a declared
    one. A character who saw it strike remembers `hazard` there; at the next
    login that is still true, and the zone's memory stays."""
    from karst41.server.world.zone import GeometryLayer
    zone_id = 'vatside-clinics'   # Contested: hazards may land on its ground.
    client = game.connect()
    create(game, client, card='none')
    pid = client.session.player_id
    zone = game.core.world.zones[zone_id]
    place(game, client, zone_id, zone.template.meta.spawn or (77, 3))
    actor = game.core.world.actors[pid]
    site = next((actor.x + dx, actor.y) for dx in (2, 3, -2, -3)
                if zone.template.tile_at((actor.x + dx, actor.y)) == 'floor')
    tick = game.clock.now_tick()
    layout = ZoneLayout('event:test:0', (TileChange(site, 'hazard'),), (site,))
    zone.layers['event:test:0'] = GeometryLayer('event:test:0', layout, tick, tick + 10_000)
    zone.compose(tick)
    assert zone.tile_id(site) == 'hazard'
    avatar = game.core.characters.sim.avatars[client.session.user_id]
    avatar.perception.grid_key = None   # Rebuild the view: the strike is seen.
    game.step(2)
    assert avatar.perception.remembered[zone_id].get(site) == 'hazard'
    game.core.sessions.disconnect(client.session)
    saved = state(game)
    _, memory = resume(game.core.loop.content, saved)
    assert memory.get(zone_id) and memory[zone_id].get(site) == 'hazard'
