"""Session-to-world adapter for the deterministic S03 tick loop."""

from karst41.server.interaction import Focus, Interaction, interact, key_action, object_interaction
from dataclasses import dataclass, field, replace
from typing import Any, Literal
from collections.abc import Callable, Mapping, Sequence

from karst41.layout import compute as screen_layout
from karst41.hints import focus_context, key_name, keymap_named, mark_tiles, street_keys
from karst41.server.world import on_foot
from karst41.server.clock import Clock, TICK_HZ
from karst41.server.loop import TickContext
from karst41.server.protocol import Frame, LogKind
from karst41.server.guidance import marked
from karst41 import truce_text
from karst41.server.sessions import Session, Sessions
from karst41.server.views.delta import ViewStore
from karst41.server.views.zone_view import Perception, build
from karst41.server.views import by_street, looks, presentation, tram
from karst41.server.world.actors import Actor
from karst41.server.world.movement import direction, move, regenerate
from karst41.server.world.quilts import Quilts
from karst41.server.world.registry import World
from karst41.server.world.exits import DepartureHolds, Travel, permitted, schedule
from karst41.server.world.city import Bookmark, connections, first_sign, itinerary, overview, page_lines, stops
from karst41.server.wake import wrapped
from karst41.content.schema import Exit

NIGHT_START_HOUR = 20  # Entity model 1.1: night lighting 20:00-06:00.
NIGHT_END_HOUR = 6
ON_FOOT = -1  # Local sign directory, a subpage of the city map.
DEPARTURES = -2  # A local directory limited to the public tram gates.
ROUNDS = -3  # Public work stops on the local tram clock.
MENU_TIMEOUT_SECONDS = 60  # Terminal UI §4: contested/open menu timeout.


@dataclass
class Avatar:
    actor: Actor
    zone: str
    perception: Perception = field(default_factory=Perception)
    seen_zones: set[str] = field(default_factory=set)
    travel: Travel | None = None
    approached: set[tuple[str, str]] = field(default_factory=set)
    """#316 batch: (zone, object) boundaries already announced on this approach."""
    walking: on_foot.Walk | None = None  # Transient. Never restored after a drop.


def boundary_text(obj: Any) -> str:
    """#316 step 5: a boundary may answer in its own words."""
    return str(obj.spec.params.get("unavailable_text") or "Construction blocks this route.")


class ZoneSimulation:
    def __init__(self, world: World, sessions: Sessions, clock: Clock, spawn_zone: str,
                 keymap: dict[str, Any]) -> None:
        if spawn_zone not in world.zones or world.zones[spawn_zone].template.meta.spawn is None:
            raise ValueError("spawn zone must exist and declare a passable spawn tile")
        self.world, self.sessions, self.clock = world, sessions, clock
        self.spawn_zone = spawn_zone
        self.keymap = keymap
        self.avatars: dict[str, Avatar] = {}
        self.views: dict[str, ViewStore] = {}
        self.published: dict[str, tuple[object, ...]] = {}
        self.serial = 0
        self.me_provider: Callable[[Session], dict[str, Any]] = lambda session: {}
        self.heat_provider: Callable[[Session, float], int] = lambda session, now: 0
        self.target_provider: Callable[[Actor], dict[str, Any] | None] | None = None
        self.personal_sign: Callable[[Session], on_foot.Sign | None] = lambda session: None
        self.can_guide: Callable[[Session], bool] = lambda session: True
        self.office_note: Callable[[Session, bool], str] = lambda session, open_now: ""
        self.sight_clock: Callable[[Actor, int], object] | None = None
        self.sight_provider: Callable[[Actor, Session, dict[str, Any], int], dict[str, str] | None] | None = None
        self.cover_relation_provider: Callable[[Actor, Actor, bool], str] | None = None
        self.interaction_provider: Callable[[Session], tuple[dict[str, str] | None, dict[str, str] | None]] = lambda session: (None, None)
        self.access_provider: Callable[[Session], dict[str, Any]] = lambda session: {}
        # S48d: the wall voice hears every caller input's outcome.
        self.voice_input: Callable[[Session, str, int], None] = lambda session, outcome, tick: None
        self.maps: dict[str, tuple[int, int | None]] = {}
        self.map_opened: dict[str, int] = {}
        # A bookmark reselects a destination on M. It never advances
        # the walk and never takes the job's movement key.
        self.bookmarks: dict[str, Bookmark] = {}
        self.arrivals: dict[str, on_foot.Walk] = {}
        self.overlays: dict[str, object] = {}
        self.external_views: dict[str, tuple[str, dict[str, Any]]] = {}
        self.return_frame: Callable[[Session, int], int] | None = None
        self.departures = DepartureHolds()
        self.quilts = Quilts(world.content)
        self.locked_exits: set[tuple[str, str]] = set()  # S15-owned control state.
        self.arrival_hook: Callable[[Session, Avatar], None] = lambda session, avatar: None
        self.scout_provider: Callable[[Session], tuple[set[tuple[int,int]],set[str]]] = lambda session:(set(),set())
        self.crew_view: Callable[[Session, dict[str, Any]], None] = lambda session, body: None
        # #316 batch 3b: NEARBY's speech marks (cached; recomputed only on a facts change).
        self.told_provider: Callable[[Session], Mapping[str, Sequence[str]] | None] = lambda session: None
        self.remembers: Callable[[Session, tuple[str, ...]], bool] = lambda session, when: False
        self.speech_provider: Callable[[Session], Any] = lambda session: None
        # #316 G7: True when E on an object is taken (a table scene); else E logs its look or name.
        self.use_object: Callable[[Session, Avatar, Any], bool] = lambda session, avatar, obj: False
        # #316 G7: True hides an object's E hint (a table while its scene plays); E still reaches it.
        self.hides_focus: Callable[[Avatar, Any], bool] = lambda avatar, obj: False
        self.fare_menu: Callable[[Session, Any], bool] = lambda session, exit: False
        self.travel_refusal: Callable[[Session, Exit], str | None] = lambda session, exit: None
        self.yield_to_owner: Callable[[Actor, Actor, int], bool] | None = None
        self.on_board: Callable[[Session, Exit], None] = lambda s, e: None
        self.gate_verb: Callable[[Session, Exit], str] = lambda s, e: ''
        self.refusal_notice: Callable[[Session, Exit, str], None] = lambda s, e, text: self.log(s, text)
        self.pvp_provider: Callable[[Actor], bool] = lambda actor: bool(
            actor.zone in self.world.zones and self.world.zones[actor.zone].safety_at(actor.position) == "open")

    def place_context(self, actor: Actor) -> dict[str, Any]:
        zone = self.world.zones.get(actor.zone)
        return {"district": zone.template.meta.district if zone else None,
                "pvp": self.pvp_provider(actor),
                **({"truce": self.world.content.factions[zone.template.meta.truce].short,
                    "truce_text": self.world.content.factions[zone.template.meta.truce].short + " keeps the peace here."}
                   if zone and zone.template.meta.truce else {})}

    def speak(self, session: Session, speaker: Actor, text: str, *, replay: bool = True) -> None:
        """Speech metadata uses the same disclosure as the recipient's view."""
        viewer = self.avatars[session.user_id].actor
        label = presentation.name(speaker, viewer, self.world.content)
        session.emit(f"{label}: {text}", kind="speech", channel="zone", role="chan_zone",
                     at=self.clock.now_utc().isoformat(), speaker=label,
                     speaker_role=presentation.presented_class(speaker, viewer, self.world.content),
                     replay=replay)

    def discover(self, session: Session, avatar: Avatar) -> None:
        if avatar.zone in avatar.seen_zones:
            return
        avatar.seen_zones.add(avatar.zone)
        zone = self.world.zones[avatar.zone]
        for asset_id in zone.template.meta.lore[:1]:
            asset = self.world.content.text.get(asset_id)
            if asset:
                # S25b TR-9: keep the complete paragraph in world history.
                # P4 supplies its presentation kind without restoring a toast.
                paragraph = asset.body.strip().split('\n\n', 1)[0]
                self.log(session, ' '.join(paragraph.splitlines()), kind="place")

        if zone.template.meta.truce:
            keeper = self.world.content.factions[zone.template.meta.truce].short
            self.log(session, f"Nobody draws on {zone.template.meta.name}. {keeper} makes sure of it.", kind="place")
            # S44 (UI 2.1): the price, once per character, before it is paid.
            # Exempt from any new-Wake notice quiet: it warns before a cost.
            session.emit(truce_text.arrival(keeper),
                         kind="notice", channel="system", role="warning",
                         at=self.clock.now_utc().isoformat(), price=True)

    def reset_view(self, session: Session, avatar: Avatar) -> None:
        avatar.walking = None
        avatar.perception.viewport = avatar.perception.grid_key = None
        self.views[session.id] = ViewStore()
        self.published.pop(session.id, None)
        self.overlays.pop(session.id, None)
        session.needs_full_view = True

    def feedback(self, session: Session, text: str, *, confirmation: bool = False,
                 channel: Literal["zone", "system"] = "zone",
                 kind: Literal["system", "reward"] = "system") -> None:
        """One reply, two surfaces. Both frames travel in the same beat."""
        session.emit(text, kind=kind, channel=channel, role="chan_zone" if channel == "zone" else "chan_sys",
                     at=self.clock.now_utc().isoformat())
        banner: dict[str, Any] = {"text": text, "role": "ui_text", "seconds": 4, "logged": True}
        if confirmation:
            banner["kind"] = "confirmation"
        session.send(Frame("toast", banner))

    def log(self, session: Session, text: str, *, kind: LogKind = "system") -> None:
        session.emit(text, kind=kind, channel="zone", role="chan_zone",
                     at=self.clock.now_utc().isoformat())

    def transition(self, session: Session, avatar: Avatar, now: float, tick: int) -> None:
        travel = avatar.travel
        if travel is None:
            return
        if travel.exit.kind == "tram" and not travel.departed:
            self.departures.apply((avatar.zone, travel.exit.id), travel)
        if now >= travel.departure and not travel.departed:
            self.world.zones[avatar.zone].deactivate(session.id, tick)
            self.arrivals.pop(session.id, None)
            self.world.leave(avatar.actor)
            travel.departed = True
            if travel.exit.kind == "tram":
                self.log(session, "The tram hums.")
            self.reset_view(session, avatar)
        if travel.departed and now >= travel.arrival:
            target = travel.exit.target_zone
            try:
                tile = self.world.free_tile(target, travel.exit.target_tile)
            except ValueError:
                # A temporarily occupied arrival never crashes the tick or
                # drops the body. Retry while absent from both zones.
                return
            self.world.enter(avatar.actor, target, tile)
            avatar.zone = session.subscribed = target
            self.world.zones[target].activate(session.id, tick)
            avatar.travel = None
            self.reset_view(session, avatar)
            if self.bookmarks.get(session.id) == Bookmark(target):
                self.bookmarks.pop(session.id)
            self.arrival_hook(session, avatar)
            self.log(session, "You arrive at " + self.world.zones[target].template.meta.name + ".")
            self.discover(session, avatar)

    def interaction_target(self, avatar: Avatar, *, street: bool = False) -> Interaction:
        zone = self.world.zones[avatar.zone]
        actor = avatar.actor
        adjacent = lambda tile: max(abs(tile[0]-actor.x), abs(tile[1]-actor.y)) <= 1
        candidates = [ex for ex in zone.template.meta.exits
                      if (not ex.hidden or not street and ex.tile == actor.position)
                      and (ex.tile == actor.position if street else adjacent(ex.tile))
                      and (not street or ex.kind == 'street')]
        candidates.sort(key=lambda ex: (ex.tile != actor.position, ex.id))
        if candidates:
            ex = candidates[0]
            destination = self.world.zones.get(ex.target_zone)
            verb = 'board for' if ex.kind == 'tram' else 'go to'
            focus = Focus(ex.id, destination.template.meta.name, verb) if destination else None
            return Interaction(focus, ex, ex.tile)
        if not street:
            # #211: an empty salvage node is not an E target here either.
            objects = sorted((obj for obj in zone.adjacent_objects(actor.position)
                              if not (obj.spec.kind == 'salvage_node' and obj.state.get('units', 0) < 1)),
                             key=lambda obj: (obj.spec.tile != actor.position, obj.spec.id))
            if objects:
                obj = objects[0]
                if self.hides_focus(avatar, obj):
                    return Interaction(None, obj, obj.spec.tile)
                if (obj.spec.kind == "vendor" and obj.spec.params.get("placard")
                        and obj.spec.tile in actor.visible and self.world.object_access(actor, obj.spec)):
                    return replace(object_interaction(obj, "inspect"), kind="placard")
                verb = 'read' if obj.spec.params.get('timetable') else 'inspect'
                if obj.spec.kind in ('door', 'apartment_door', 'gate', 'shutter'):
                    verb = ('inspect' if obj.spec.params.get('unavailable_target')
                            and obj.spec.params.get('inspect_verb') else 'use')
                    # The street's always-open counters have a notice
                    # instead of a latch. Never infer door state out of sight.
                    if (obj.spec.tile in actor.visible and not obj.spec.params.get('unavailable_target')
                            and not obj.spec.params.get('locked')):
                        verb = 'close' if obj.open else 'open'
                        if obj.open and obj.spec.params.get('placard'):
                            verb = 'read'
                return object_interaction(obj, verb)
        return Interaction()

    def interaction(self, session: Session, frame: Frame) -> Interaction:
        avatar = self.avatars.get(session.user_id)
        if (session.role != 'caller' or avatar is None or avatar.travel or session.id in self.maps
                or not (interact(frame) or key_action(self.keymap, session, frame) == 'interact')):
            return Interaction()
        choice = self.interaction_target(avatar)
        if choice.value is None and not avatar.walking:
            look = self.world.content.looks.get(avatar.zone)
            if look and look.cutaways:
                sight = looks.under_hand(look, avatar.actor.position, self.told_provider(session))
                if sight and sight.touch:
                    verb, name, line = sight.touch
                    return Interaction(Focus(sight.picture, name, verb), line, avatar.actor.position, kind="touch")
        if choice.focus and isinstance(choice.value, Exit) and (verb := self.gate_verb(session, choice.value)):
            return replace(choice, focus=replace(choice.focus, verb=verb))
        return choice

    def interact(self, session: Session, avatar: Avatar, tick: int, *, street: bool = False, choice: Interaction | None = None) -> None:
        zone = self.world.zones[avatar.zone]
        actor = avatar.actor
        choice = choice or self.interaction_target(avatar, street=street)
        if isinstance(choice.value, Exit):
            ex = choice.value
            if ex.target_zone not in self.world.zones:
                self.log(session, "Construction blocks this route.")
            elif (zone.id, ex.id) in self.locked_exits:
                self.log(session, "The controls keep this route locked.")
            elif not permitted(ex, self.access_provider(session)):
                self.log(session, ex.locked_text or "You do not meet this exit's requirement.")
            elif reason := self.travel_refusal(session, ex):
                self.refusal_notice(session, ex, reason)
            elif self.fare_menu(session, ex):
                pass
            else:
                self.on_board(session, ex)
                avatar.travel = schedule(ex, self.clock.now_utc().timestamp())
                self.reset_view(session, avatar)
                self.transition(session, avatar, self.clock.now_utc().timestamp(), tick)
            return
        if street:
            return
        if choice.kind == "touch":
            self.log(session, choice.value, kind="place")
            return
        if choice.value is not None:
            obj = choice.value
            if obj.spec.params.get("unavailable_target"):
                self.log(session, boundary_text(obj))
            elif obj.spec.kind in ("door", "apartment_door", "gate", "shutter") and obj.spec.params.get("locked") and not obj.open:
                self.log(session, "The door is locked. Its core controls the latch.")
            elif obj.spec.kind in ("door", "apartment_door", "gate", "shutter"):
                if obj.open and (notice := obj.spec.params.get("placard")):
                    if obj.spec.tile in avatar.actor.visible:
                        self.log(session, str(notice))
                elif not zone.set_door(obj.spec.id, not obj.open):
                    self.log(session, "The door won't move.")
            elif choice.kind == "placard":
                if obj.spec.tile in actor.visible and self.world.object_access(actor, obj.spec):
                    self.log(session, str(obj.spec.params["placard"]), kind="place")
            elif obj.spec.params.get("timetable") and self.world.object_access(actor, obj.spec):
                self.maps[session.id] = (0, DEPARTURES)
                self.map_opened[session.id] = tick
            elif not self.use_object(session, avatar, obj):  # #316 G7: a table scene, when it takes E.
                # #316 step 2 (G6): a fixture's `look` is what you see; anything else logs its name.
                self.log(session, str(obj.spec.params.get("look") or obj.spec.params.get("name", obj.spec.id)))
        elif self.street_body(session).get("walking"):
            self.log(session, "You stop. Nothing within reach yet.")

    def connect(self, session: Session) -> None:
        if session.role != "caller":
            return
        avatar = self.avatars.get(session.user_id)
        if avatar is not None and session.player_id != avatar.actor.id:
            avatar = None
        if avatar is None:
            self.serial += 1
            avatar = Avatar(Actor(f"{self.sessions.origin}:actor:{self.serial}", session.door_info["handle"],
                                  session.door_info["handle"]), self.spawn_zone)
            self.avatars[session.user_id] = avatar
            tile = self.world.zones[avatar.zone].template.meta.spawn
        else:
            tile = avatar.actor.position
            avatar.actor.name = avatar.actor.handle = session.door_info["handle"]
        self.world.enter(avatar.actor, avatar.zone, self.world.free_tile(avatar.zone, tile))
        session.player_id = avatar.actor.id
        session.subscribed = avatar.zone
        self.world.zones[avatar.zone].activate(session.id, self.clock.now_tick())
        # A new terminal needs a full view, while sight memory belongs to the
        # short-lived reconnect avatar (persistent character memory is S07).
        avatar.perception.viewport = None
        self.views[session.id] = ViewStore()
        self.discover(session, avatar)

    def disconnect(self, session: Session) -> None:
        self.stop_walking(session)
        self.arrivals.pop(session.id, None)
        self.views.pop(session.id, None)
        self.published.pop(session.id, None)
        self.maps.pop(session.id, None)
        self.map_opened.pop(session.id, None)
        self.bookmarks.pop(session.id, None)
        self.overlays.pop(session.id, None)
        avatar = self.avatars.get(session.user_id)
        if session.role != "caller" or avatar is None or avatar.actor.id != session.player_id:
            return
        if avatar.actor.zone is not None:
            avatar.zone = avatar.actor.zone
            self.world.zones[avatar.zone].deactivate(session.id, self.clock.now_tick())
            self.world.leave(avatar.actor)

    def input(self, session: Session, frame: Frame, tick: int, *, interaction: Interaction | None = None) -> None:
        avatar = self.avatars.get(session.user_id)
        if session.role != "caller" or avatar is None:
            return
        action = frame.data.get("name", "") if frame.type == "intent" else ""
        if frame.type == "key":
            selected = session.keymap_id
            table = next((item for item in self.keymap.get("keymaps", []) if item["id"] == selected), None)
            if table is not None:
                action = next((name for name, keys in table["bindings"].items() if frame.data["k"] in keys), "")
        key = frame.data.get("k", "") if frame.type == "key" else ""
        outcome = self.walk(session, avatar, frame, action, key, tick, interaction)
        self.voice_input(session, outcome, tick)

    def change_pace(self, session: Session) -> bool:
        """One stretch on the route already chosen. No standing preference."""
        avatar = self.avatars.get(session.user_id)
        if not avatar or avatar.actor.id != session.player_id or not avatar.walking:
            return False
        avatar.walking.running = not avatar.walking.running
        self.published.pop(session.id, None)
        return True

    def stop_walking(self, session: Session) -> bool:
        avatar = self.avatars.get(session.user_id)
        if avatar and avatar.walking and avatar.actor.id == session.player_id:
            avatar.walking = None
            self.published.pop(session.id, None)
            return True
        return False

    def arrival(self, session: Session) -> on_foot.Walk | None:
        """A tie-break between live E choices, never an action or a grant.

        Remember the sign or person until the caller steps away. A menu
        can redraw the street (notably signing at a checkpoint). Position
        and normal contact rules still apply on every prediction and E.
        """
        stop = self.arrivals.get(session.id)
        avatar = self.avatars.get(session.user_id)
        if (stop and avatar and not avatar.travel and avatar.actor.id == session.player_id
                and stop.zone == avatar.actor.zone and stop.here == avatar.actor.position):
            return stop
        return None

    def at_chosen_table(self, session: Session, stop: on_foot.Walk) -> bool:
        """Game 5.6. A directory seat can put the table ahead of a visitor."""
        look = self.world.content.looks.get(stop.zone)
        if not look or len(stop.goals) != 1:
            return False
        goal = stop.goals[0]
        if not any(sign[:2] == goal and sign[2] == stop.title for sign in look.ways):
            return False
        told = self.told_provider(session)
        table = looks.under_hand(look, stop.here, told)
        return table is not None and table is looks.under_hand(look, goal, told)

    def ways(self, zone: str, session: Session | None = None) -> tuple[on_foot.Sign, ...]:
        if session and not self.can_guide(session):
            return ()
        look = self.world.content.looks.get(zone)
        public = look.ways if look else ()
        if (look and session and (av := self.avatars.get(session.user_id)) and av.actor.zone == zone):
            if look.entrances:
                public = tuple(on_foot.entrance(sign, look.entrances, av.actor.position) for sign in public)
            if look.familiar:
                known = av.perception.remembered.get(zone, {})
                public += tuple(sign for sign in look.familiar if sign[:2] in known)
        # A temporary personal destination is always last. Its expiry can
        # never redirect an earlier Enter onto a different row.
        if public and session and (entry := self.personal_sign(session)):
            return (*public, entry)
        return public

    def street_body(self, session: Session) -> dict[str, Any]:
        view = self.views.get(session.id)
        last = view.previous if view else None
        return last["body"] if last and last.get("kind") == "zone" else {}

    def follow(self, session: Session, avatar: Avatar) -> None:
        body = self.street_body(session)
        if (not body or body["me"]["zone"] != avatar.zone or session.id in self.external_views
                or not body.get("on_foot")):
            return
        look = self.world.content.looks.get(avatar.zone)
        walk = on_foot.marked_walk(avatar.actor, body, look)
        if walk is None:
            if self.ways(avatar.zone, session):
                self.maps[session.id] = (0, ON_FOOT)
                self.map_opened[session.id] = self.clock.now_tick()
            return
        if on_foot.at_goal(walk):
            self.arrivals[session.id] = walk
            self.log(session, "The mark is within reach.")
        elif on_foot.interrupted(body):
            self.log(session, "Keep your eyes on the street. Use the movement keys.")
        else:
            walk.started = self.clock.now_tick()
            avatar.walking = walk
            self.published.pop(session.id, None)

    def toward(self, session: Session, avatar: Avatar, target: object) -> None:
        """Walk up to someone in sight. Each adjustment needs a new sighting.

        Take the coordinate from the actual published street. A stale
        request can neither follow someone out of sight nor talk or
        interact. No look, profile, contact list or faction grants reach.
        """
        body = self.street_body(session)
        if (not isinstance(target, str) or not body or body["me"]["zone"] != avatar.zone
                or session.id in self.external_views or on_foot.interrupted(body)
                or not body.get("on_foot") or target not in body["street"].get("people", {})):
            return
        entry = next((a for a in body["actors"] if a["id"] == target), None)
        person = next((n for n in body["nearby"] if n["id"] == target), None)
        if entry is None or person is None:
            return
        seen = entry["x"], entry["y"]
        actor = avatar.actor
        if seen not in actor.visible:
            return
        walk = on_foot.Walk(avatar.zone, actor.position, actor.health, person["name"], (seen,), False,
                            person=target)
        if on_foot.at_goal(walk):
            self.arrivals[session.id] = walk
        else:
            walk.started = self.clock.now_tick()
            avatar.walking = walk
            self.published.pop(session.id, None)

    def advance_walk(self, session: Session, avatar: Avatar, tick: int) -> None:
        walk, actor = avatar.walking, avatar.actor
        if not walk:
            return
        if tick == walk.started:
            return  # Publish the choice before the first step.
        body = self.street_body(session)
        if (avatar.travel or actor.zone != walk.zone or avatar.zone != walk.zone
                or actor.position != walk.here or actor.health < walk.hp
                or actor.stance in ("down", "dead", "sleeper", "jacked")
                or tick < actor.cooldowns.get("knockdown", 0) or actor.behaviour.get("channel")
                or session.id in self.maps or session.id in self.external_views):
            self.stop_walking(session)
            return
        # A map choice returns to the street first. Never walk blind
        # behind another view or advance while a snapshot is outstanding.
        if (not body or not body.get("walking") or body["me"]["zone"] != walk.zone
                or session.needs_full_view):
            self.stop_walking(session)
            return
        if on_foot.interrupted(body):
            self.stop_walking(session)
            return
        if walk.following:
            goals = tuple(mark_tiles(body))
            if goals != walk.goals and not on_foot.through_door(walk, actor, body, goals):
                self.stop_walking(session)
                return
            if on_foot.at_goal(walk):
                self.arrivals[session.id] = walk
                self.stop_walking(session)
                if walk.desks:
                    self.log(session, "You're at the door. Look inside for the counter.")
                return
        if walk.person:
            old = walk.goals
            if not on_foot.in_sight(walk, actor, body):
                self.stop_walking(session)
                self.log(session, f"{walk.title} has moved on. Look around again.")
                return
            if on_foot.at_goal(walk):
                self.arrivals[session.id] = walk
                self.stop_walking(session)
                return
            if old != walk.goals:
                self.published.pop(session.id, None)
        if on_foot.make_room(walk, actor, body, avatar.perception) and on_foot.at_goal(walk):
            self.arrivals[session.id] = walk
            self.stop_walking(session)
            return
        if walk.counter:
            # From the pavement the sign promises a shop, never its
            # contents. Continue only to a vendor on the actual view.
            visible = next(((o["x"], o["y"]) for o in body["objects"]
                            if o["id"] == walk.counter and (o["x"], o["y"]) in actor.visible), None)
            # You can glimpse a till diagonally through the entrance
            # without seeing a walkable path. Keep the route to the door
            # until you are at least as close to the till as the door is.
            if visible and on_foot.desk_in_view(actor, walk.goals[0], visible):
                walk.goals = (visible,)
                walk.counter = ""
                # Stand square to the counter. From a diagonal both
                # a neighbouring till and the counter can be in reach.
                x, y = visible
                walk.landings = (visible, (x, y + 1), (x, y - 1), (x + 1, y), (x - 1, y))
                walk.steps = ()
            if on_foot.at_goal(walk):
                self.arrivals[session.id] = walk
                self.stop_walking(session)
                if walk.counter:
                    self.log(session, "You're at the door. Look inside for the counter.")
                return
        if tick < actor.cooldowns.get("move", 0):
            return
        zone = self.world.zones[walk.zone]
        step = on_foot.next_step(zone, avatar.perception, actor, walk, body)
        if walk.passing:
            self.published.pop(session.id, None)
            return
        if walk.crowd:
            # Game 5.2. Hold for up to one second on the pavement.
            # No reserved step. On any opening, recheck as usual.
            if not walk.wait_until:
                walk.wait_until = tick + TICK_HZ
                self.published.pop(session.id, None)
            if tick < walk.wait_until:
                return
            self.stop_walking(session)
            self.log(session, "Still crowded. Try again when there's room.")
            return
        if walk.wait_until:
            walk.wait_until = 0
            self.published.pop(session.id, None)
        if (not step or step[0] not in actor.visible or zone.tiles[zone.tile_id(step[0])].hazard
                or zone.safety_at(step[0]) == 'open'):
            self.stop_walking(session)
            self.log(session, "No clear path from here. Pick your next step.")
            return
        if not move(actor, zone, step[1], tick, sprint=walk.running):
            walk.yielded = True  # Check the caller's next view before giving up.
            return
        # Game §§3.1, 5.2. Movement already spent the actual cost or
        # took an ordinary step. Don't spend freshly recovered stamina
        # on another sprint unless asked.
        if walk.running and actor.last_sprint_tick != tick:
            walk.running = False
        self.approach(session, avatar, zone)
        self.voice_input(session, "moved", tick)
        walk.here = actor.position
        walk.steps = walk.steps[1:]
        if not walk.counter and not walk.desks and on_foot.at_goal(walk):
            self.arrivals[session.id] = walk
            self.stop_walking(session)

    def foot_input(self, session: Session, avatar: Avatar, frame: Frame,
                   action: str, cursor: int, page: int = ON_FOOT) -> None:
        office = page == DEPARTURES
        if page == ROUNDS:
            if not self.can_guide(session):
                return
            signs, prefix = tram.round_stops(self.world.content, avatar.zone), "post-"
        else:
            signs = tram.gates(self.world.content, avatar.zone) if office else self.ways(avatar.zone, session)
            prefix = "gate-" if office else "sign-"
        args = frame.data.get("args", {})
        if action == "menu_cursor" and type(args.get("delta")) is int:
            self.maps[session.id] = (max(0, min(len(signs)-1, cursor + args["delta"])), page)
        elif (action == "menu_select" and 0 <= cursor < len(signs)
              and args.get("row") == f"{prefix}{cursor}" and session.fresh(frame.data.get("expected_revision"))):
            key = args.get("key", "enter")
            if office and key == "l":
                self.office_note(session, True)
                return
            if key != "enter":
                if not office and type(key) is str and len(key) == 1 and key in "1234567890":
                    selected = (int(key) - 1) % 10
                    if selected < len(signs) <= 10:
                        self.maps[session.id] = (selected, page)
                return
            self.bookmarks.pop(session.id, None)
            self.start_walk(session, avatar, signs[cursor])

    def start_walk(self, session: Session, avatar: Avatar, sign: on_foot.Sign) -> None:
        x, y, label, _ = sign
        self.maps.pop(session.id)
        self.map_opened.pop(session.id, None)
        self.reset_view(session, avatar)
        actor = avatar.actor
        look = self.world.content.looks[avatar.zone]
        # Only a posted sign may pick a side of the counter.
        counter = look.counters.get(label, "") if sign in look.ways else ""
        places = look.landings.get(label, ()) if sign in look.ways else ()
        walk = on_foot.Walk(avatar.zone, actor.position, actor.health, label, ((x, y),), False,
                            landings=((x, y),) if counter else places, counter=counter)
        if not counter and on_foot.at_goal(walk):
            self.arrivals[session.id] = walk
            self.log(session, "You are already beside it.")
        else:
            walk.started = self.clock.now_tick()
            avatar.walking = walk

    def first_leg(self, session: Session, avatar: Avatar, frame: Frame, cursor: int) -> None:
        """Rebuild from the caller's visits. Never accept a path or a tile."""
        content = self.world.content
        known = stops(content, avatar.zone, avatar.seen_zones)
        if (not 0 <= cursor < len(known) or frame.data.get("args", {}).get("row") != known[cursor]
                or not session.fresh(frame.data.get("expected_revision"))):
            return
        path = itinerary(connections(content, known), avatar.zone, known[cursor])
        if sign := first_sign(content, avatar.zone, path, self.ways(avatar.zone, session)):
            # Resuming the same trip at M keeps its last street sign.
            current = self.bookmarks.get(session.id)
            if not current or current.zone != path[-1]:
                self.bookmarks[session.id] = Bookmark(path[-1])
            self.start_walk(session, avatar, sign)

    def posted_turn(self, session: Session, avatar: Avatar,
                    trip: Bookmark) -> tuple[on_foot.Sign, str, bool] | None:
        """One posted sign, using only visited streets and the caller's own chart."""
        content = self.world.content
        known = stops(content, avatar.zone, avatar.seen_zones)
        if trip.zone not in known or not self.can_guide(session):
            return None
        if trip.sign:
            # A paper can suggest a fixed public sign. No personal drop,
            # live counter, direction to a body, or unseen part of the ward.
            look = content.looks.get(trip.zone)
            if not look:
                return None
            memory = avatar.perception.remembered.get(trip.zone, {})
            final = next((s for s in look.ways + look.familiar
                          if s[2] == trip.sign and (s in look.ways or s[:2] in memory)), None)
            if not final:
                return None
            if trip.zone == avatar.zone:
                return on_foot.entrance(final, look.entrances, avatar.actor.position), trip.sign, False
        path = itinerary(connections(content, known), avatar.zone, trip.zone)
        sign = first_sign(content, avatar.zone, path, self.ways(avatar.zone, session))
        if not sign:
            return None
        return sign, content.zones[trip.zone].meta.name, len(path) > 2


    def visit(self, body: dict[str, Any], sign: str, reader: str) -> None:
        """At the sign pick out a familiar face only among the ones already on the glass."""
        body["lesson"].update(text="At " + sign + "  Esc clears", short="At " + sign, visit=True)
        by_street.recognise(body, self.world.content.dialogue[reader].name)

    def journey(self, session: Session, avatar: Avatar, body: dict[str, Any], trip: Bookmark) -> None:
        """Fill an empty address slot from the same visited chart as M, G.

        The caller gets a fresh mark in each street. A job, Vantongeren's
        card or a danger always takes precedence. Nothing starts a step.
        """
        if body.get("objective") or body.get("lesson") or on_foot.interrupted(body):
            return
        if step := self.posted_turn(session, avatar, trip):
            notice, title, indirect = step
            via = notice[2]
            lead = title + " via " + via if indirect else "To " + title
            body["lesson"] = {
                "text": lead + "  Esc clears", "short": "To " + title,
                "marks": marked(self.world, avatar.zone, (notice[:2],)).mark_list(),
                "route": via, "trip": True,
            }

    def foot_view(self, session: Session, avatar: Avatar, body: dict[str, Any]) -> None:
        if not body.get("street") or avatar.travel or not self.can_guide(session):
            return
        keymap = keymap_named(self.world.content.keymaps, session.keymap_id)
        keys = keymap.bindings.get("walk_route", ()) if keymap else ()
        if not keys:
            return
        if trip := self.bookmarks.get(session.id):
            if trip.reader and trip.exchange in (self.told_provider(session) or {}).get(trip.reader, ()):
                self.bookmarks.pop(session.id)
            else:
                self.journey(session, avatar, body, trip)
        marks = mark_tiles(body)
        local = self.ways(avatar.zone)
        if marks or local:
            body["on_foot"] = {"key": key_name(keys[0]), "mark": bool(marks)}
            look = self.world.content.looks.get(avatar.zone)
            if marks and (walk := on_foot.marked_walk(avatar.actor, body, look)) and on_foot.at_goal(walk):
                if (trip and trip.reader and trip.zone == avatar.zone
                        and (body.get("lesson") or {}).get("trip")):
                    self.visit(body, trip.sign, trip.reader)
                # The first press beside a mark can switch E away from
                # a bystander. Do not keep inviting the same press.
                stop = self.arrival(session)
                if stop and stop.goals == walk.goals and (stop.following or (body.get("lesson") or {}).get("trip")):
                    body["on_foot"]["reached"] = True
                else:
                    body["on_foot"]["close"] = True
            if local and (binding := keymap.bindings.get("map")):
                body["on_foot"]["map"] = key_name(binding[0])
        if walk := avatar.walking:
            body["walking"] = {"title": walk.title,
                               "trail": [list(tile) for tile, _ in walk.steps[:7]]}
            if walk.crowd or walk.passing:
                body["walking"]["waiting"] = True
            elif (walk.steps and not (walk.desks or walk.counter or walk.yielded)
                  and on_foot.at_goal(walk, walk.steps[-1][0])):
                body["walking"]["steps"] = len(walk.steps)
            if pace := keymap.bindings.get("walk_pace"):
                body["walking"].update(pace=key_name(pace[0]), running=walk.running)

    def walk(self, session: Session, avatar: Any, frame: Frame, action: str, key: str, tick: int,
             interaction: Interaction | None) -> str:
        """The input itself; returns S48d's outcome for the wall voice: `moved`,
        `bump` (into terrain), `held` (a move refused otherwise) or `other`."""
        if avatar.travel:
            leaving_platform = key in ("escape", "b", "B") or action in ("move", "sprint") or action.startswith(("move_", "sprint_"))
            if not avatar.travel.departed and leaving_platform:
                avatar.travel = None
                self.reset_view(session, avatar)
                if key in ("escape", "b", "B"):
                    return "other"
            else:
                if key == "escape":
                    session.send(Frame("toast", {"text": "The log remains below. Your journey continues.", "role": "ui_text", "seconds": 8}))
                if action == "resync":
                    session.needs_full_view = True
                return "other"
        if session.id in self.maps:
            cursor, page = self.maps[session.id]
            if action == "menu_close" or key in ("escape", "b", "B"):
                self.maps.pop(session.id, None)
                self.map_opened.pop(session.id, None)
                self.reset_view(session, avatar)
            elif (action == "menu_select" and page in (None, ON_FOOT, DEPARTURES)
                  and frame.data.get("args", {}).get("key") == "r"
                  and self.can_guide(session) and tram.round_stops(self.world.content, avatar.zone)
                  and session.fresh(frame.data.get("expected_revision"))):
                self.maps[session.id] = (0, ROUNDS)
            elif page in (ON_FOOT, DEPARTURES, ROUNDS):
                self.foot_input(session, avatar, frame, action, cursor, page)
            elif (action == "menu_select" and frame.data.get("args", {}).get("key") == "w"
                  and self.ways(avatar.zone, session) and session.fresh(frame.data.get("expected_revision"))):
                self.maps[session.id] = (0, ON_FOOT)
            elif action == "menu_select" and page is None and frame.data.get("args", {}).get("key") == "g":
                self.first_leg(session, avatar, frame, cursor)
            elif action == "menu_cursor":
                count = len(stops(self.world.content, avatar.zone, avatar.seen_zones))
                delta = frame.data.get("args", {}).get("delta", 0)
                if type(delta) is int:
                    end = cursor + delta
                    self.maps[session.id] = (end % count if abs(delta) == 1 else max(0, min(count-1, end)), None)
            elif action == "menu_select":
                self.maps[session.id] = (cursor, 0)
            elif page is not None and key:
                delta = -1 if key in ("pageup", "pgup", "up") else 1
                self.maps[session.id] = (cursor, max(0, page + delta))
            return "other"
        if key == "escape" and (self.street_body(session).get("lesson") or {}).get("trip"):
            self.bookmarks.pop(session.id, None)
            self.published.pop(session.id, None)
        elif action == "walk_near":
            self.toward(session, avatar, frame.data.get("args", {}).get("target"))
        elif action == "walk_route":
            self.follow(session, avatar)
        elif action == "map" or key in ("m", "M"):
            known = stops(self.world.content, avatar.zone, avatar.seen_zones)
            selected = self.bookmarks.get(session.id, Bookmark(avatar.zone)).zone
            self.maps[session.id] = (known.index(selected if selected in known else avatar.zone), None)
            self.map_opened[session.id] = tick
        elif action == "interact" or key in ("e", "E"):
            self.interact(session, avatar, tick, choice=interaction)
        elif action == "resync":
            session.needs_full_view = True
        else:
            vector = frame.data.get("args", {}).get("dir")
            if action.startswith("move_"):
                vector, action = action[5:], "move"
            elif action.startswith("sprint_"):
                vector, action = action[7:], "sprint"
            if action in ("move", "sprint") and isinstance(vector, str):
                actor = avatar.actor
                if actor.zone in self.world.zones:
                    zone = self.world.zones[actor.zone]
                    if move(actor, zone, vector, tick, action == "sprint",
                            yield_to_owner=self.yield_to_owner):
                        self.arrivals.pop(session.id, None)
                        self.interact(session, avatar, tick, street=True)
                        if avatar.actor.zone == zone.id:
                            self.approach(session, avatar, zone)
                        return "moved"
                    return "bump" if self.into_terrain(actor, zone, vector, tick) else "held"
        return "other"

    def approach(self, session: Session, avatar: Avatar, zone: Any) -> None:
        """#316 batch (technical lead 7416902997): stepping onto a boundary
        door logs its line once per approach. The approach ends when the
        caller is out of the door's reach (more than one step, diagonals
        included, as `interaction_target` counts adjacent)."""
        actor = avatar.actor
        def near(tile: tuple[int, int]) -> bool:
            return max(abs(tile[0]-actor.x), abs(tile[1]-actor.y)) <= 1
        if avatar.approached:
            avatar.approached = {key for key in avatar.approached if key[0] == zone.id
                                 and key[1] in zone.objects and near(zone.objects[key[1]].spec.tile)}
        for obj in zone.objects.values():
            if (obj.spec.tile == actor.position and obj.spec.params.get("unavailable_target")
                    and (zone.id, obj.spec.id) not in avatar.approached):
                avatar.approached.add((zone.id, obj.spec.id))
                self.log(session, boundary_text(obj))

    @staticmethod
    def into_terrain(actor: Any, zone: Any, vector: str, tick: int) -> bool:
        """S48d: a refused move was a walk into a wall, not a cooldown, a body or an actor."""
        step = direction(vector)
        if step is None or actor.stance in ("down", "dead", "sleeper", "jacked"):
            return False
        if tick < max(actor.cooldowns.get("move", 0), actor.cooldowns.get("knockdown", 0)):
            return False
        return not zone.can_enter(actor, (actor.x + step[0], actor.y + step[1]))


    def tick(self, ctx: TickContext) -> None:
        for session in tuple(self.sessions.active.values()):
            if session.closed:
                self.sessions.disconnect(session)
        live = {s.user_id for s in self.sessions.active.values() if s.role == "caller"}
        now = self.clock.now_utc().timestamp()
        for session in tuple(self.sessions.active.values()):
            avatar = self.avatars.get(session.user_id)
            if avatar and not session.closed:
                self.transition(session, avatar, now, ctx.tick)
                if avatar.walking or session.id in self.arrivals and not self.arrival(session):
                    self.arrivals.pop(session.id, None)
                if avatar.walking:
                    self.advance_walk(session, avatar, ctx.tick)
                # UI §4: menus do not pause a body in dangerous streets.
                if (session.id in self.maps and ctx.tick - self.map_opened[session.id] >= MENU_TIMEOUT_SECONDS * TICK_HZ
                        and self.world.zones[avatar.zone].allows_hostile(avatar.actor.position)):
                    self.maps.pop(session.id)
                    self.map_opened.pop(session.id)
                    self.reset_view(session, avatar)
                    session.send(Frame("toast", {"text": "Your map closes. The street is not protected.",
                                                  "role": "ui_text", "seconds": 8}))
        for user_id in set(self.avatars) - live - self.sessions.retired.keys():
            del self.avatars[user_id]
        for zone in self.world.zones.values():
            if zone.dormant:
                continue
            elapsed = zone.wake(ctx.tick)
            zone.compose(ctx.tick)
            for actor in zone.actors.values():
                if regenerate(actor, elapsed, ctx.tick):
                    zone.revision += 1

    def tram_cars(self, now: float) -> dict[tuple[str, str, float], list[Actor]]:
        """Only for this publication. Never a passenger list in a save or a zone."""
        cars: dict[tuple[str, str, float], list[Actor]] = {}
        for session in self.sessions.active.values():
            if session.closed or session.role != 'caller' or session.id not in self.views:
                continue
            passenger = self.avatars.get(session.user_id)
            if not passenger or not (trip := passenger.travel):
                continue
            if trip.exit.kind != 'tram' or not trip.departed or not trip.departure <= now < trip.arrival:
                continue
            actor = passenger.actor
            if (actor.zone is not None or actor.kind != 'player' or actor.id != session.player_id
                    or actor.behaviour.get('training')):
                continue
            key = passenger.zone, trip.exit.id, trip.departure
            cars.setdefault(key, []).append(actor)
        return cars

    def publish(self, ctx: TickContext) -> None:
        node_time = self.clock.now_local()
        now = self.clock.now_utc().timestamp()
        night = node_time.hour >= NIGHT_START_HOUR or node_time.hour < NIGHT_END_HOUR
        cars: dict[tuple[str, str, float], list[Actor]] | None = None
        for session in ctx.sessions:
            if session.id not in self.views or session.closed:
                continue
            avatar = self.avatars[session.user_id]
            overlay = None
            kind = "text"
            if session.id in self.external_views:
                kind, overlay = self.external_views[session.id]
            elif avatar.travel and avatar.travel.exit.kind == "tram":
                if avatar.travel.departed:
                    overlay = tram.carriage(self.world.content, avatar.zone, avatar.travel, now, night)
                    if cars is None:
                        cars = self.tram_cars(now)
                    key = avatar.zone, avatar.travel.exit.id, avatar.travel.departure
                    if (car := cars.get(key)) and len(car) > 1:
                        if names := tram.companions(self.world.content, avatar.actor, car):
                            overlay['ride']['companions'] = names
                # Waiting is still part of the street. People and warnings
                # can reach the rider right up to the moment the door shuts.
            elif avatar.travel:
                ride = avatar.travel
                overlay = {"title": "TRAVEL",
                           "lines": ["You travel between zones." if ride.departed else "You wait on the platform.",
                                     "Arrival follows departure." if ride.departed else f"Departure in {max(0, int(ride.departure - now))} s."],
                           "hint": "Esc shows the log. The journey continues. Ctrl-X leaves." if ride.departed
                                   else "Move or Esc/B cancels boarding. Ctrl-X leaves."}
            elif session.id in self.maps:
                cursor, page = self.maps[session.id]
                ways = self.ways(avatar.zone, session)
                body = overview(self.world.content, avatar.zone, avatar.seen_zones, cursor, session.caps["width"], ways)
                if body.get("chart", {}).get("sign"):
                    keymap = keymap_named(self.world.content.keymaps, session.keymap_id)
                    keys = keymap.bindings.get("walk_route", ()) if keymap else ()
                    body["chart"]["walk"] = key_name(keys[0]) if keys else ""
                posts = tram.round_stops(self.world.content, avatar.zone) if page == ROUNDS and ways else ()
                if page == ROUNDS and not posts:
                    cursor, page = self.maps[session.id] = (0, None)
                if page == DEPARTURES and not tram.gates(self.world.content, avatar.zone):
                    # An involuntary move can take the counter out of the picture.
                    cursor, page = self.maps[session.id] = (0, None)
                if page == DEPARTURES:
                    kind, overlay = "menu", tram.office(self.world.content, avatar.zone, self.departures,
                                                        now, night, avatar.actor.position, cursor)
                    if label := self.office_note(session, False):
                        overlay["actions"].append({"key": "l", "label": label})
                        overlay["hint"] = f"Up/Down  Enter walk  L {label}  Esc/B back"
                elif page in (ON_FOOT, ROUNDS) and ways:
                    ways = posts or ways
                    kind = "menu"
                    if cursor >= len(ways):  # A personal note has expired.
                        cursor = len(ways) - 1
                        self.maps[session.id] = cursor, page
                    overlay = on_foot.directory(self.world.zones[avatar.zone], avatar.perception,
                                                ways, avatar.actor.position, cursor)
                    if posts:
                        tram.rounds(self.world.content, avatar.zone, self.departures, now, posts, overlay)
                elif page is None:
                    kind, overlay = "menu", body
                else:
                    text_page = screen_layout(session.caps["width"], session.caps["height"]).city
                    lines = page_lines(body["detail"], text_page.width)
                    count = text_page.rows
                    pages = max(1, (len(lines) + count - 1) // count)
                    page = min(page, pages - 1)
                    self.maps[session.id] = cursor, page
                    overlay = {"title": body["title"], "lines": lines[page*count:(page+1)*count],
                               "page": page+1, "pages": pages, "hint": "PgUp/PgDn reads  Esc/B returns to the street"}
                if (page in (DEPARTURES, ON_FOOT) and ways and overlay
                        and self.world.content.looks[avatar.zone].rounds):
                    overlay["actions"].append({"key": "r", "label": "staff rounds"})
                    overlay["hint"] += "  R staff rounds"
            if overlay is not None:
                overlay = {**overlay, "me": {**overlay.get("me", {}), **self.place_context(avatar.actor)}}
                if kind == "lattice" or "ride" in overlay:
                    if kind == "lattice":
                        overlay["focus"], overlay["jack_focus"] = self.interaction_provider(session)
                    if self.views[session.id].publish(session, overlay, ctx.tick, kind=kind):
                        self.overlays[session.id] = kind, overlay
                    continue
                if (kind, overlay) != self.overlays.get(session.id) or session.needs_full_view:
                    if session.publish_view(Frame("view", {"rev": session.view_revision+1, "kind": kind, "body": overlay}), None, ctx.tick):
                        self.overlays[session.id] = kind, overlay
                        # A later delta must use this displayed document as
                        # its base. Resume with a snapshot after any menu/text
                        # overlay, rather than patching stale zone/sector data.
                        self.views[session.id] = ViewStore()
                continue
            zone = self.world.zones[avatar.zone]
            local = self.clock.now_local(session.door_info.get("timezone")).strftime("%H:%M")
            focus, jack_focus = (None, None) if avatar.travel else self.interaction_provider(session)
            services = tram.board(self.world.content, avatar.zone, self.departures, now, avatar.travel)
            # Like inventory, durable dialogue replaces the player's record
            # on commit. Only the matching observation goes over the wire.
            told = self.told_provider(session)
            quilts = self.quilts.totals.get(zone.id)
            heat = self.heat_provider(session, now)
            returning = self.return_frame(session, ctx.tick) if self.return_frame else 0
            stamp = (zone.id, zone.revision, local, night, session.caps["width"], session.caps["height"], focus, jack_focus,
                     services, bool(avatar.travel), by_street.period(ctx.tick, zone.id),
                     self.sight_clock(avatar.actor, ctx.tick) if self.sight_clock else None,
                     ctx.tick if zone.layers or avatar.actor.behaviour.get("channel") else None,
                     quilts, told, heat, returning, self.speech_provider(session))
            if stamp == self.published.get(session.id) and not session.needs_full_view:
                continue
            scouted,scouted_actors = self.scout_provider(session)
            body = build(avatar.actor, zone, avatar.perception, self.world.content,
                         session.caps["width"], session.caps["height"], local, night, ctx.tick,
                         scouted, scouted_actors, self.cover_relation_provider, told, quilts, heat=heat,
                         remembers=lambda when: self.remembers(session, when))
            if returning and avatar.actor.stance == "normal":
                body["transition"] = {"direction": "out", "frame": returning}
            body["me"].update(self.me_provider(session))
            body["me"].update(self.place_context(avatar.actor))
            if self.target_provider:
                body["target"] = self.target_provider(avatar.actor)
                if self.sight_provider and (sight := self.sight_provider(avatar.actor, session, body, ctx.tick)):
                    body["aim"] = sight
                weapons, inventory = street_keys(self.keymap, session.keymap_id)
                body["hint"] = weapons + "E interact  " + inventory + "  ? help"
                remaining = max(0,avatar.actor.cooldowns.get("weapon",0)-ctx.tick)/TICK_HZ
                if remaining: body["hint"] = f"Weapon {remaining:.1f}s  " + body["hint"]
            # The ward strip uses these same authorized E and J choices.
            body['focus'], body['jack_focus'] = focus, jack_focus
            self.crew_view(session, body)
            if services:
                body["timetable"] = services
                if not avatar.travel:
                    tram.recognise(self.world.content, avatar.zone, body, told, self.arrival(session))
            if avatar.travel:
                stop = self.world.content.zones[avatar.travel.exit.target_zone].meta.name
                body["boarding"] = stop
                look = self.world.content.looks.get(avatar.zone)
                service = look.services.get(avatar.travel.exit.id) if look else None
                if service and service.notices and services:
                    body["notices"] = [list(pair) for pair in service.notices]
                seconds = max(0, int(avatar.travel.departure - int(now)))
                body["hint"] = f"{stop} in {seconds}s  Move or Esc/B cancels boarding. Ctrl-X leaves."
            elif channel := avatar.actor.behaviour.get("channel"):
                body["me"]["channel"] = dict(channel)
                body["hint"] = f"{channel['label']} {channel['remaining']:.1f}s  Stay still; Esc/B cancels."
            elif focus or jack_focus:
                groups = focus_context(focus, jack_focus, 'Ctrl-O' if session.keymap_id == 'vi' else 'J')
                context = '  '.join((prefix+' '+label).rstrip() for prefix, label in groups)
                body['hint'] = context + '  ' + body['hint'].replace('E interact  ', '')
            self.foot_view(session, avatar, body)
            # The build may have recomputed the speech marks for a changed NEARBY.
            stamp = stamp[:-1] + (self.speech_provider(session),)
            if self.views[session.id].publish(session, body, ctx.tick):
                self.published[session.id] = stamp
            elif body == (self.views[session.id].previous or {}).get("body"):
                self.published[session.id] = stamp
