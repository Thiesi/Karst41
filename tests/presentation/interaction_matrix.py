"""Execute actual E/J handlers over authored tiles, without stepping NPCs.

This driver also runs unchanged against the pre-P3 source in an independent
process. Its outcome digest pins behavior as well as comparing queries with
the consuming handler. Matrix positions are input fixtures, including an
object's own tile when it is not walkable; they are not movement acceptance.
"""

from collections import Counter
from copy import deepcopy
from random import Random
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from typing import Any
from collections.abc import Callable

from karst41.content.loader import load_content
from karst41.server.bus import Event
from karst41.server.lattice.presence import Presence
from karst41.server.protocol import Frame
from tests.character_helpers import create
from tests.harness import HeadlessServer


ORDER = ('wake', 'events', 'market', 'contracts', 'factions', 'crews', 'relays',
         'apartments', 'progression', 'lattice', 'interlock', 'combat',
         'fabrication', 'commerce', 'npcs', 'chat', 'terminal', 'characters')

# #211: generated salvage nodes, walked after the authored tiles as added
# cases (zone id suffixed `+salvage`), so every earlier row stays byte-identical.
# One node beside an exit, one alone, one empty beside the other exit.
SALVAGE_ZONE = 'fx-open'
SALVAGE_NODES = {'p3-node-exit': ((2, 6), 'hull', 3), 'p3-node-alone': ((32, 9), 'optics', 2),
                 'p3-node-empty': ((2, 14), 'hull', 0)}


def matrix_content(root: Path) -> tuple[Any, list[str]]:
    content = load_content(root/'src/karst41/content')
    fixture = load_content(root/'tests/fixtures/world')
    # Add the fixture world to the complete game, preserving shipped records
    # with shared catalog ids. This exercises the same subsystem composition.
    for name in ('zones', 'sectors', 'cores', 'items', 'programs', 'ice', 'npcs',
                 'factions', 'vendors', 'contracts', 'text', 'tiles'):
        target = getattr(content, name)
        for key, value in getattr(fixture, name).items():
            target.setdefault(key, value)
    hubs = json.loads((root/'src/karst41/content/bundles/m1-zone-preview.json').read_text())['members']['zones']
    assert len(hubs) == 10
    return content, sorted([*hubs, *fixture.zones])


def outcome(game: HeadlessServer, client: Any, consumed: str) -> dict[str, Any]:
    core, session = game.core, client.session
    sim, lat = core.characters.sim, core.lattice
    avatar = sim.avatars[session.user_id]
    actor = avatar.actor
    zone = core.world.zones[actor.zone or avatar.zone]
    menus = {}
    for name, mapping in (
        ('market', core.market.views.menus),
        ('commerce', core.commerce.menus), ('housing', core.apartments.menus),
        ('factions', core.factions.menus), ('contracts', core.contracts.panels.menus),
        ('relays', core.relays.views.menus), ('workshop', core.fabrication.menus),
        ('hardware', lat.interlock.menus), ('encounter', lat.encounters.menus)):
        value = mapping.get(session.id)
        if value is not None:
            menus[name] = asdict(value) if hasattr(value, '__dataclass_fields__') else value
    presence = lat.presences.get(session.player_id)
    return {
        'handler': consumed, 'menus': menus,
        'body': [actor.zone, *actor.position, actor.stance, actor.health, actor.stamina],
        'presence': ([presence.sector, presence.cell, presence.instance, presence.room,
                      presence.loaned_rig, asdict(presence.escape) if presence.escape else None]
                     if presence else None),
        'travel': avatar.travel.exit.id if avatar.travel else None,
        # S38 adds only a first-arrival place line to these unchanged E/J
        # outcomes. Keep the independent pre-P3 digest; the new line is
        # separately asserted by S38's presentation/native tests.
        'logs': [line['text'] for line in session.log_ring
                 if not (line.get('kind') == 'place'
                         and zone.template.meta.truce
                         and line['text'] == "Nobody draws on " + zone.template.meta.name
                         + ". " + core.characters.content.factions[zone.template.meta.truce].short
                         + " makes sure of it.")],
        'pending': bool(core.commerce.pending), 'waiting': len(core.commerce.waiting),
    }


def run_matrix(root: Path, *, verify: bool = True,
               inspect_focus: Callable[[Any, Any, Any], None] | None = None) -> tuple[dict[str, Any], list[Any]]:
    content, zones = matrix_content(root)
    game = HeadlessServer(content, character_state={})
    client = game.connect()
    create(game, client, archetype=0, name='Matrix界', card='none')
    game.commit_characters()
    game.commit_commerce()
    # This is an interaction fixture, not spawn-placement acceptance.
    # Pin the original pre-P3 scene independently of ambient spawn RNG.
    # A9 ruling #115/6701887236 keeps every outcome and the frozen hash.
    zone = game.core.world.zones['vatside-wake-hall']
    npc_scene = (
        ('npc-sablier-orderly', ((10, 4), (13, 3))),
        ('npc-vendor-vatside-wake-hall-wake-outfitter', ((34, 16),)),
    )
    for template, positions in npc_scene:
        actors = sorted((a for a in zone.actors.values()
                         if a.behaviour.get('template') == template), key=lambda a: a.id)
        assert len(actors) == len(positions), (template, len(actors), positions)
        for actor, tile in zip(actors, positions):
            game.core.world.enter(actor, zone.id, tile)
    core, session = game.core, client.session
    sim, lat = core.characters.sim, core.lattice
    avatar = sim.avatars[session.user_id]
    body = avatar.actor
    saved_player = deepcopy(core.characters.players[session.player_id])
    saved_actor = deepcopy(body.__dict__)
    saved_objects = {zid: {oid: deepcopy(obj.__dict__) for oid, obj in zone.objects.items()}
                     for zid, zone in core.world.zones.items()}
    saved_leases = deepcopy(core.apartments.state)
    mappings = [core.events.views.menus, core.market.views.menus, core.market.views.prompts,
                core.contracts.panels.menus, core.factions.menus, core.crews.menus,
                core.relays.views.menus, core.apartments.menus, core.apartments.prompts,
                core.progression.menus, core.progression.clinics.menus,
                core.progression.drones.menus, core.combat.menus, core.fabrication.menus,
                core.commerce.menus, core.commerce.prompts, core.npcs.menus,
                core.chat.sitreps, core.characters.screens, core.characters.wakes,
                sim.maps, sim.external_views, lat.presences, lat.transitions,
                lat.encounters.menus, lat.interlock.menus, lat.interlock.log_menus]
    # Observe the actual return values, independently of Core's resolver.
    observed: list[str] = []
    owners = {name: getattr(core, name) for name in ORDER
              if name not in ('wake', 'interlock', 'terminal', 'characters')}
    owners.update(wake=core.characters, interlock=lat.interlock, terminal=core.market.views, characters=core.characters)
    for name in ORDER:
        owner = owners[name]
        attr = {'terminal': 'terminal_input', 'wake': 'wake_input'}.get(name, 'input')
        original = getattr(owner, attr)
        def record(*args: Any, _fn: Any = original, _name: str = name, **kwargs: Any) -> Any:
            result = _fn(*args, **kwargs)
            if result or _name == 'characters':
                observed.append(_name)
            return result
        setattr(owner, attr, record)
    # A core that installs its handlers at startup must bind the
    # instrumented methods too. The pre-P3 tree looks them up on use.
    if hasattr(core, 'bind_input_routes'):
        core.bind_input_routes()

    rows = []
    counts: Counter[str] = Counter()

    def around(zone: Any, points: Any) -> list[tuple[int, int]]:
        return sorted({(x+dx, y+dy) for x, y in points for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                       if 0 <= x+dx < zone.template.width and 0 <= y+dy < zone.template.height})

    def walk(zid: str, label: str, points: list[tuple[int, int]]) -> None:
        zone = core.world.zones[zid]
        for tile in points:
            for jacked in (False, True):
                for action in ('interact', 'jack'):
                    for transport in ('key', 'intent'):
                        for mapping in mappings:
                            mapping.clear()
                        core.commerce.outbox.clear()
                        core.fabrication.channels.clear()
                        core.commerce.waiting.clear()
                        core.commerce.pending = None
                        core.characters.outbox.clear()
                        core.apartments.state.clear()
                        core.apartments.state.update(deepcopy(saved_leases))
                        core.characters.players[session.player_id] = deepcopy(saved_player)
                        # Leave from the actual post-input zone before restoring
                        # the actor's fields; World owns zone membership.
                        core.world.leave(body)
                        body.__dict__.update(deepcopy(saved_actor))
                        body.zone, body.x, body.y = zid, *tile
                        core.world.actors[body.id] = body
                        zone.actors[body.id] = body
                        avatar.zone, avatar.travel = zid, None
                        session.subscribed = zid
                        session.pending_prompts.clear()
                        session.log_ring.clear()
                        session.send_queue.clear()
                        session.closed = False
                        for oid, state in saved_objects[zid].items():
                            zone.objects[oid].__dict__.update(deepcopy(state))
                        if jacked:
                            sector = zone.template.meta.sector or 'fx-sector'
                            lat.presences[session.player_id] = Presence(body.id+':presence', body.id, sector,
                                lat.sectors.entrance(sector), ('prg_pick', 'prg_umbrella', None), loaned_rig=True)
                            body.stance = 'jacked'
                        frame = (Frame('key', {'k': 'e' if action == 'interact' else 'j', 't': 0})
                                 if transport == 'key' else Frame('intent', {'name': action, 'args': {}}))
                        observed.clear()
                        prediction = core.resolve_interaction(session, frame) if verify else None
                        if inspect_focus is not None:
                            inspect_focus(core, session, prediction)
                        core._echo(Event('input', {'session': session, 'frame': frame, 'tick': game.clock.now_tick()}))
                        assert len(observed) == 1, (zid, tile, jacked, action, observed)
                        actual = observed[0]
                        if verify:
                            assert prediction is not None and prediction.route.name == actual, (
                                zid, tile, jacked, action, transport,
                                prediction.route.name if prediction else None, actual)
                        result = outcome(game, client, actual)
                        rows.append([label, tile, jacked, action, transport, result])
                        counts[actual] += 1

    for zid in zones:
        zone = core.world.zones[zid]
        points = {obj.spec.tile for obj in zone.objects.values()}
        if zid == 'vatside-clinics':
            # Exercise the former pharmacy position as well. In particular
            # E one square west of the public jack must still operate it.
            points.add((50, 9))
        points.update(ex.tile for ex in zone.template.meta.exits)
        points.update(actor.position for actor in zone.actors.values() if actor is not body)
        walk(zid, zid, around(zone, points))
    if SALVAGE_ZONE in zones:
        salvage = core.salvage
        salvage.state['zones'][SALVAGE_ZONE] = {'ring': 1, 'respawn_at': salvage.uptime+600, 'rng': Random(42).getstate(),
            'nodes': {oid: {'tile': list(tile), 'grade': grade, 'units': units}
                      for oid, (tile, grade, units) in SALVAGE_NODES.items()}}
        salvage.sync()
        zone = core.world.zones[SALVAGE_ZONE]
        saved_objects[SALVAGE_ZONE] = {oid: deepcopy(obj.__dict__) for oid, obj in zone.objects.items()}
        walk(SALVAGE_ZONE, SALVAGE_ZONE+'+salvage', around(zone, [tile for tile, _, _ in SALVAGE_NODES.values()]))
    encoded = json.dumps(rows, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()
    return {'sha256': sha256(encoded).hexdigest(), 'cases': len(rows), 'zones': zones,
            'handlers': dict(sorted(counts.items()))}, rows
