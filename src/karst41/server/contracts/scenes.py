"""Game 9.3: reconstruct mission-owned bodies from committed objectives."""

from collections import deque
from dataclasses import asdict
from typing import Any

from karst41.server.contracts.engine import Fact, Instance, Progress
from karst41.server.npcs.behaviours import Route, route_toward
from karst41.server.npcs.templates import EVALUATION_TICKS, make_actor
from karst41.server.world.actors import Actor


class Scenes:
    def __init__(self, owner: Any) -> None:
        self.owner, self.world, self.game = owner, owner.world, owner.game

    @staticmethod
    def unit(instance: Instance, progress: Progress, index: int) -> str:
        return f'{instance.id}:npc:{progress.stage.id}:{progress.attempt}:{index}'

    def waiting(self, instance: Instance, progress: Progress) -> tuple[int, ...] | None:
        """Uncollected units, from the crew's saved agreements alone.
        An empty tuple means head for the desk. No position or sight
        information about an unseen escort is needed or supplied.
        """
        if (progress.stage.verb != 'escort' or not progress.stage.destination
                or instance.runtime.get('event_plan')):
            return None
        roster = {p.player for p in instance.roster} - instance.withdrawn
        signed = instance.runtime.get('actors', {})
        return tuple(i for i in range(len(progress.targets))
                     if (unit := self.unit(instance, progress, i)) not in progress.subjects
                     and signed.get(unit, {}).get('escort') not in roster)

    def checkpoint(self) -> None:
        for actor in self.world.actors.values():
            iid = actor.behaviour.get('mission')
            instance = self.owner.state.engine.instances.get(iid)
            if instance and actor.behaviour.get('contract_target'):
                instance.runtime.setdefault('actors', {})[actor.id] = {
                    'zone': actor.zone, 'tile': actor.position, 'health': actor.health,
                    'shock': actor.shock, 'escort': actor.behaviour.get('escort')}

    def current(self, actor: Actor) -> bool:
        instance = self.owner.state.engine.instances.get(actor.behaviour.get('mission'))
        if not instance or instance.state != 'active':
            return False
        progress = instance.stages[instance.index]
        return (progress.stage.id == actor.behaviour.get('contract_stage')
                and progress.attempt == actor.behaviour.get('contract_attempt')
                and actor.id not in progress.subjects)

    def reconcile(self) -> None:
        # Run after source callbacks, never from the draft installer: NPC
        # death retirement still needs the original body's zone there.
        for actor in tuple(self.world.actors.values()):
            if not actor.behaviour.get('contract_target'):
                continue
            if actor.id in self.game.npcs.pending_deaths:
                continue
            if not self.current(actor):
                self.world.leave(actor)
            else:
                instance = self.owner.state.engine.instances[actor.behaviour['mission']]
                actor.behaviour['mission_roster'] = tuple(p.player for p in instance.roster
                                                         if p.player not in instance.withdrawn)
                if actor.behaviour.get('escort') not in actor.behaviour['mission_roster']:
                    actor.behaviour.pop('escort', None)
        for instance in self.owner.state.engine.instances.values():
            if instance.state != 'active':
                continue
            if instance.runtime.get('event_plan'):
                continue  # S24 owns the public body and its shared source facts.
            progress = instance.stages[instance.index]
            if progress.stage.verb not in ('clear', 'escort'):
                continue
            for index, target in enumerate(progress.targets):
                if not target.npc or not target.zone or target.zone not in self.world.zones:
                    continue
                aid = self.unit(instance, progress, index)
                if aid in progress.subjects or aid in self.world.actors:
                    continue
                roster = tuple(p.player for p in instance.roster if p.player not in instance.withdrawn)
                saved = instance.runtime.get('actors', {}).get(aid, {})
                zone = str(saved.get('zone') or target.zone)
                # Bodies sleep with their zone and reappear from the last
                # committed checkpoint; another crew never wakes this scene.
                if not any(pid in self.world.actors and self.world.actors[pid].zone == zone for pid in roster):
                    continue
                origin = target.tile
                if origin is None and target.object in self.world.zones[zone].objects:
                    origin = self.world.zones[zone].objects[target.object].spec.tile
                start = tuple(origin or self.world.zones[zone].template.meta.spawn or (1, 1))
                tile = tuple(saved.get('tile', start))
                # `leash` is the mission tile, rebuilt the same on every wake (#316 G1
                # ruling 3); `home` is the tile the body wakes on.
                actor = make_actor(self.owner.content.npcs[target.npc], aid, {
                    'mission': instance.id, 'mission_roster': roster,
                    'contract_stage': progress.stage.id, 'contract_attempt': progress.attempt,
                    'contract_target': asdict(target), 'willing': progress.stage.verb == 'escort',
                    'home': tile, 'leash': start, 'phase': index % EVALUATION_TICKS})
                destination = progress.stage.destination
                if destination and destination.zone in self.world.zones:
                    stop = self.world.zones[destination.zone].objects.get(destination.object)
                    handover = stop.spec.tile if stop else destination.tile
                    if handover:
                        # Only the public counter, never a worker's last position.
                        actor.behaviour['handover'] = (destination.zone, handover)
                actor.owner = roster[0] if roster else None
                actor.health = max(1, int(saved.get('health', actor.health)))
                actor.shock = float(saved.get('shock', 0))
                if saved.get('escort') in roster:
                    actor.behaviour['escort'] = saved['escort']
                tile = self.world.free_tile(zone, tile, actor)
                self.world.enter(actor, zone, tile)

    def route(self, source: str, destination: str) -> Any:
        """A willing escort uses ordinary public walking exits."""
        pending = deque([(source, None)])
        seen = {source}
        while pending:
            zone, first = pending.popleft()
            for exit in self.world.zones[zone].template.meta.exits:
                if exit.hidden or exit.requirement or exit.kind == 'tram' or exit.target_zone in seen:
                    continue
                if exit.target_zone == destination:
                    return first or exit
                seen.add(exit.target_zone)
                pending.append((exit.target_zone, first or exit))
        return None

    def escorts(self, tick: int) -> None:
        for actor in tuple(self.world.actors.values()):
            if not actor.behaviour.get('contract_target') or not actor.behaviour.get('willing') or not self.current(actor):
                continue
            instance = self.owner.state.engine.instances[actor.behaviour['mission']]
            progress = instance.stages[instance.index]
            destination = progress.stage.destination
            leader = self.world.actors.get(actor.behaviour.get('escort'))
            if not leader or leader.id in instance.withdrawn:
                continue
            if actor.zone != leader.zone and leader.zone:
                exit = self.route(actor.zone, leader.zone)
                if exit:
                    if actor.position == exit.tile:
                        tile = self.world.free_tile(exit.target_zone, exit.target_tile, actor)
                        self.world.enter(actor, exit.target_zone, tile)
                        self.game.npcs.routes.pop(actor.id, None)
                    else:
                        # Keep walking after the leader crosses a door. A
                        # greedy slide can circle the same building forever.
                        zone = self.world.zones[actor.zone]
                        route_toward(actor, zone, exit.tile, tick,
                                     self.game.npcs.routes.setdefault(actor.id, Route()))
            if not destination or destination.zone != actor.zone:
                continue
            tile = destination.tile
            if destination.object:
                obj = self.world.zones[actor.zone].objects.get(destination.object)
                tile = obj.spec.tile if obj else None
            if tile and max(abs(actor.x-tile[0]), abs(actor.y-tile[1])) <= 1:
                if self.owner.commerce.pending:
                    continue
                self.owner.commerce.settle(None, {}, self.owner.commerce.items, self.owner.commerce.caches,
                    self.owner.commerce.serial, lambda success, body=actor: self.world.leave(body) if success else None)
                self.owner.source_fact(self.owner.commerce.outbox[-1], Fact(leader.id, 'escort', 'arrived',
                    progress.stage.target, actor.id, actor.id+':arrived', instance=instance.id,
                    stage=progress.stage.id, attempt=progress.attempt))
