"""Short visits between a resident's own seat and a public fixture (§5.5).

Only the active zone has these walkers. Like a patrol, a visit owns no
inventory or lasting entitlement. The resident still owns the same home.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from karst41.content.schema import Spawner, Tile
from karst41.server.clock import TICK_HZ
from karst41.server.npcs.behaviours import Route, route_toward
from karst41.server.npcs.templates import EVALUATION_TICKS
from karst41.server.world.actors import Actor
from karst41.server.world.zone import ZoneInstance


# Game design 5.5, posts and the moving budget. All durations in seconds.
SEAT = (60, 180)
STANDING = (120, 300)
AT_STOP = (5, 20)
GIVE_UP = 5 * TICK_HZ


def at_threshold(actor: Actor, zone: ZoneInstance) -> bool:
    """The door and its approaches (game §5.5) must stay clear."""
    x, y = actor.position
    return any(at in zone.doors for at in
               ((x, y), (x-1, y), (x+1, y), (x, y-1), (x, y+1)))


def weight(kind: str) -> int:
    return {'counter': 50, 'doorway': 30, 'table': 20}[kind]


@dataclass
class Round:
    group: str
    home: Tile
    seated: bool
    crowd: Spawner
    ready: int
    retry: int = 0
    goal: Tile | None = None
    visiting_until: int = 0
    blocked_at: int | None = None
    route: Route = field(default_factory=Route)

    def approach(self, goal: Tile) -> None:
        self.goal = goal
        self.visiting_until = 0
        self.blocked_at = None
        self.route = Route()

    def rest(self, zone: ZoneInstance, tick: int) -> None:
        self.goal = None
        self.visiting_until = 0
        self.blocked_at = None
        self.route = Route()
        self.ready = tick + zone.rng.randint(*(SEAT if self.seated else STANDING)) * TICK_HZ


class Outings:
    def __init__(self) -> None:
        self.rounds: dict[str, Round] = {}

    def prune(self, actors: dict[str, Actor]) -> None:
        if self.rounds:
            self.rounds = {aid: r for aid, r in self.rounds.items() if aid in actors}

    def start(self, actor: Actor, zone: ZoneInstance, tick: int, sp: Spawner) -> None:
        home = tuple(actor.behaviour['home'])
        seated = next(post.seated for post in sp.posts if post.tile == home)
        current = Round(sp.poses_as or sp.id, home, seated, sp, tick)
        current.rest(zone, tick)
        # When the room wakes, the customer was already here. A fresh
        # table of six must not all start their first minute together.
        current.ready = zone.rng.randint(tick, current.ready)
        self.rounds[actor.id] = current

    def begin(self, current: Round, actor: Actor, zone: ZoneInstance, tick: int) -> None:
        # Keep one slot for both legs. That leaves a way home even when
        # another member's hold ends while this one is still at the bar.
        current.retry = tick + EVALUATION_TICKS
        active = [r for aid, r in self.rounds.items()
                  if r.goal is not None and aid in zone.actors]
        if (len(active) >= zone.template.meta.moving_budget
                or any(r.group == current.group for r in active)):
            return
        if actor.position != current.home:
            current.approach(current.home)
            return
        taken = {a.position for a in zone.actors.values()} | {r.goal for r in active}
        stops = [v for v in current.crowd.visits
                 if v.tile not in taken and zone.can_enter(actor, v.tile)]
        if stops:
            visit = zone.rng.choices(stops, weights=[weight(v.kind) for v in stops])[0]
            current.approach(visit.tile)

    def step(self, actor: Actor, zone: ZoneInstance, tick: int, avoid: set[Tile],
             in_reach: Callable[[Actor, ZoneInstance, int], list[Tile]]) -> None:
        current = self.rounds.get(actor.id)
        if current is None:
            sp = next(s for s in zone.template.meta.spawners if s.id == actor.behaviour['spawner'])
            self.start(actor, zone, tick, sp)
            current = self.rounds[actor.id]
        if actor.position == current.goal:
            if current.goal == current.home:
                current.rest(zone, tick)
                return
            if not current.visiting_until:
                current.visiting_until = tick + zone.rng.randint(*AT_STOP) * TICK_HZ
            if tick < current.visiting_until:
                return
        if current.goal is None:
            if tick < current.retry or (tick < current.ready and actor.position == current.home):
                return

        # An active caller or a conversation can keep someone close. A
        # resident crossing a door still has to clear the threshold.
        if not at_threshold(actor, zone) and in_reach(actor, zone, tick):
            current.blocked_at = None
            return
        if current.goal is None:
            self.begin(current, actor, zone, tick)
            if current.goal is None:
                return
        elif current.visiting_until:
            current.approach(current.home)
        if tick < actor.cooldowns.get('move', 0):
            return
        if route_toward(actor, zone, current.goal, tick, current.route, avoid, slide=False):
            current.blocked_at = None
        elif current.blocked_at is None:
            current.blocked_at = tick
        elif tick - current.blocked_at >= GIVE_UP:
            # Abandon a blocked outward leg. Release a stranded returner's
            # slot too, so another person can go while the way home clears.
            current.goal = None
            current.retry = tick + GIVE_UP
            current.blocked_at = None
