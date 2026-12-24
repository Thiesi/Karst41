"""Shared socket-free protocol application for real and headless clients."""

from collections.abc import Callable
from typing import Any

from karst41.content.schema import Exit
from karst41.picture import album
from karst41.server.interaction import InputRoute, Interaction, ResolvedInteraction, interact, key_action
from karst41.server.world.sight import private_visible, sees_actor, sight_radius, visible_tiles
from karst41.server import admin_endpoint
from karst41.server.auth import Authenticator
from karst41.server.bus import Event, EventBus
from karst41.server.clock import Clock, TICK_HZ
from karst41.server.loop import TickLoop
from karst41.server.protocol import Frame, ProtocolError, encode, validate
from karst41.server.sessions import INPUTS_PER_SECOND, Session, Sessions
from karst41.server.world.registry import World
from karst41.server.world.simulation import NIGHT_END_HOUR, NIGHT_START_HOUR, ZoneSimulation
from karst41.server.characters import Characters
from karst41.server.chat import Chat
from karst41.server.commerce import Commerce
from karst41.server.combat.engine import Combat
from karst41.server.npcs.engine import Npcs
from karst41.server.lattice.engine import Lattice
from karst41.server.progression_engine import ProgressionEngine
from karst41.server.fabrication import Fabrication
from karst41.server.salvage import Salvage
from karst41.server.housing_geometry import HousingGeometry
from karst41.server.apartments import Apartments
from karst41.server.faction_engine import Factions
from karst41.version import PACKAGE_VERSION, PROTOCOL_MAJOR


class Core:
    def __init__(self, clock: Clock, origin: str, auth: Authenticator,
                 keymap: dict[str, Any] | None = None, palette: dict[str, Any] | None = None,
                 motd: str = "", content: Any = None, world: World | None = None,
                 spawn_zone: str | None = None, character_state: dict[str, Any] | None = None) -> None:
        self.clock = clock
        self.auth = auth
        self.sessions = Sessions(clock, origin)
        self.bus = EventBus()
        self.loop = TickLoop(clock, self.bus, self.sessions, content)
        self.keymap = keymap or {}
        self.palette = palette or {}
        self.motd = motd
        self.pictures = album(getattr(content, "pictures", {}))
        self.stop_requested = False
        self._opening_keys: dict[str, str] = {}
        self.status_provider: Callable[[], dict[str, Any]] = self.status
        self.audit: Callable[[dict[str, Any]], None] = lambda row: None
        # S47: the live server's audit commits off the loop; `then` runs on its durable result.
        self.audited: Callable[[dict[str, Any], Callable[[], None]], None] = lambda row, then: (self.audit(row), then())
        self.bus.subscribe("input", self._echo)
        self.world = world
        self.housing_geometry = HousingGeometry(world, clock, character_state.get("interlock", {})) if world and character_state is not None else None
        self.characters = Characters(world, self.sessions, clock, content, self.keymap, character_state) if character_state is not None else None
        self.simulation = ZoneSimulation(world, self.sessions, clock, spawn_zone, self.keymap) if world is not None and spawn_zone else None
        if self.simulation is not None:
            self.sessions.on_disconnect = self.simulation.disconnect
            self.loop.subsystems.append(self.simulation)
            self.loop.publishers.append(self.simulation.publish)
        if self.characters is not None:
            self.sessions.on_disconnect = self.characters.disconnect
            self.loop.subsystems.append(self.characters)
            self.loop.publishers.append(self.characters.publish)
        sim = self.characters.sim if self.characters else self.simulation
        if sim is not None:
            sim.interaction_provider = self.interaction_views
        self.chat = Chat(self.sessions, sim, clock, self.characters) if sim else None
        if self.chat:
            self.loop.subsystems.append(self.chat)
        self.commerce = Commerce(self.characters, character_state.get("commerce", {})) if self.characters else None
        if self.commerce:
            self.loop.subsystems.append(self.commerce)
        self.combat = Combat(self.commerce) if self.commerce else None
        if self.combat:
            self.loop.subsystems.append(self.combat)
        self.npcs = Npcs(self.combat, character_state.get("npcs", {})) if self.combat else None
        if self.npcs:
            self.loop.subsystems.append(self.npcs)
        self.lattice = Lattice(self.combat, character_state) if self.combat else None
        if self.lattice:
            if self.npcs:
                self.lattice.encounters.dispatch = lambda player: self.npcs.dispatch(self.combat.actor(player))
            self.loop.subsystems.append(self.lattice)
            self.loop.subsystems.append(self.lattice.interlock)
            self.sessions.on_disconnect = self._disconnect_character
            if self.chat:
                self.chat.lattice_at = self.lattice.location
                self.lattice.social_overlay = lambda session: session.id in self.chat.sitreps
                self.chat.reported_location = self.lattice.encounters.reported_location
                self.lattice.encounters.report = self.lattice.encounters.publish_report
        self.progression = ProgressionEngine(self.commerce,self.lattice) if self.commerce else None
        if self.progression:
            self.loop.subsystems.append(self.progression)
        self.salvage = Salvage(self.commerce, character_state.get("salvage", {})) if self.progression else None
        self.fabrication = Fabrication(self.progression, self.salvage) if self.progression else None
        if self.fabrication:
            self.loop.subsystems.append(self.fabrication)
        self.apartments = Apartments(self.progression, self.housing_geometry) if self.progression else None
        if self.apartments:
            self.loop.subsystems.append(self.apartments)
        self.factions = Factions(self.progression) if self.progression else None
        if self.factions:
            self.loop.subsystems.append(self.factions)
            self.npcs.curfew = lambda zone: self.factions.curfew(zone)
            self.chat.rank_of = lambda session: self.factions.rank_of(session)
            self.chat.status_of = self.factions.status_of
            reported = self.chat.reported_location
            self.chat.reported_location = lambda viewer, target: reported(viewer, target) or self.factions.inspector_location(viewer, target)
            self.combat.faction_vat = self.factions.vat
        from karst41.server.crew_engine import Crews
        self.crews = Crews(self.progression, self.chat) if self.progression else None
        if self.crews:
            self.loop.subsystems.append(self.crews)
            social = self.lattice.social_overlay
            self.lattice.social_overlay = lambda session, previous=social: previous(session) or session.id in self.crews.menus
        from karst41.server.contract_engine import Contracts
        self.contracts = Contracts(self.progression, character_state.get('contracts', {})) if self.progression else None
        if self.contracts:
            self.loop.subsystems.append(self.contracts)
            social = self.lattice.social_overlay
            self.lattice.social_overlay = lambda session, previous=social: previous(session) or session.id in self.contracts.panels.menus
        from karst41.server.relay_engine import Relays
        self.relays = Relays(self, character_state.get('relays', {})) if self.progression else None
        if self.relays:
            self.loop.subsystems.append(self.relays)
            social = self.lattice.social_overlay
            self.lattice.social_overlay = lambda session, previous=social: previous(session) or session.id in self.relays.views.menus
        from karst41.server.market_engine import Trading
        self.market = Trading(self, character_state) if self.relays else None
        if self.market:
            self.loop.subsystems.append(self.market)
            social = self.lattice.social_overlay
            self.lattice.social_overlay = lambda session, previous=social: previous(session) or session.id in self.market.views.menus
        from karst41.server.event_engine import Events
        self.events = Events(self, character_state.get('events', {})) if self.market else None
        if self.events:
            self.loop.subsystems.append(self.events)
            social = self.lattice.social_overlay
            self.lattice.social_overlay = lambda session, previous=social: previous(session) or session.id in self.events.views.menus
        from karst41.server.dialogue_runtime import Dialogue
        self.dialogue = Dialogue(self) if self.contracts else None
        if self.dialogue:
            self.contracts.dialogue = self.dialogue
            self.loop.subsystems.append(self.dialogue)
            social = self.lattice.social_overlay
            self.lattice.social_overlay = lambda session, previous=social: previous(session) or session.id in self.dialogue.menus
            self.lattice.terminal_note = self.dialogue.terminal_note
            self.lattice.cell_note = self.dialogue.cell_note
        from karst41.server.truce import Truce
        self.truce = Truce(self) if self.dialogue else None
        if self.truce:
            self.loop.subsystems.append(self.truce)
        # S48c2: the opening's beats runner (#220 section 4).
        from karst41.server.script import Opening
        self.opening = Opening(self) if self.characters is not None else None
        if self.opening:
            self.characters.opening_start = self.opening.start
            self.characters.opening_stop = self.opening.stop
            self.characters.opening_live = self.opening.live
            self.loop.subsystems.append(self.opening)
            if self.dialogue is not None:  # #258: barks wait behind a due script line.
                self.dialogue.ambience.script_holds = self.opening.holds_speech
            decorate = self.characters.sim.crew_view
            def opening_view(session: Session, body: dict[str, Any], _previous=decorate) -> None:
                _previous(session, body)
                self.opening.decorate(session, body)
            self.characters.sim.crew_view = opening_view
            if self.lattice is not None:
                lattice_view = self.lattice.encounters.view
                def opening_network(session: Session, presence: Any, body: dict[str, Any], _previous=lattice_view):
                    kind, document = _previous(session, presence, body)
                    if kind == 'lattice':
                        self.opening.decorate(session, document)
                    return kind, document
                self.lattice.encounters.view = opening_network
        # #316 batch 3b: NEARBY's speech mark, after the crew and opening decorators.
        if self.dialogue is not None and self.characters is not None:
            speech_view = self.characters.sim.crew_view
            def speech_decorated(session: Session, body: dict[str, Any], _previous=speech_view) -> None:
                _previous(session, body)
                self.dialogue.decorate(session, body)
            self.characters.sim.crew_view = speech_decorated
            self.characters.sim.speech_provider = self.dialogue.speech_marks
            self.characters.sim.told_provider = self.dialogue.told
            self.characters.sim.remembers = self.dialogue.remembers
            self.characters.sim.office_note = self.dialogue.office
        # #316 G7: a scene at a table, per caller (the Row card table).
        from karst41.server.table_scene import TableScenes
        self.table_scenes = TableScenes(self) if self.dialogue is not None and self.characters is not None else None
        if self.table_scenes is not None:
            self.loop.subsystems.append(self.table_scenes)
            self.characters.sim.use_object = self.table_scenes.use
            self.characters.sim.hides_focus = self.table_scenes.hides_focus
            self.dialogue.ambience.paused = self.table_scenes.paused
        # S48d: a voice in the walls, through P8's emitter and its stride.
        from karst41.server.walls import Walls
        self.walls = Walls(self, self.dialogue.ambience) if self.dialogue is not None and self.characters is not None else None
        if self.walls is not None:
            self.dialogue.ambience.walls = self.walls
            self.characters.sim.voice_input = self.walls.input
            self.characters.voice_event = self.walls.event
        # #288: every template spawner's ground is walked here, at start-up and
        # before the heap freeze, not on the tick its zone first wakes.
        if self.npcs is not None:
            self.npcs.spawners.prewarm(self.world.zones.values())
        # The owners are installed for the life of this core. Keep the
        # bindings, never a choice or the set of routes a body can use.
        self.bind_input_routes()

    def _disconnect_character(self, session: Session) -> None:
        self._opening_keys.pop(session.id, None)
        if self.commerce:
            self.commerce.reach.pop(session.id, None)
        if self.dialogue:
            self.dialogue.close(session)
            self.dialogue.forget(session)
        if getattr(self, 'table_scenes', None) is not None:
            self.table_scenes.forget(session)
        if self.events:
            self.events.views.close(session)
        if self.market:
            self.market.views.close(session)
        if self.relays:
            self.relays.disconnect(session.player_id)
            self.relays.views.close(session)
        if self.contracts:
            self.contracts.disconnect(session)
        if self.crews:
            self.crews.disconnect(session)
        if self.lattice:
            if self.lattice.disconnect(session):
                return  # The bounded escape still owns this physical body.
        if self.characters:
            self.characters.disconnect(session)

    def connect(self, frame: Frame) -> Session:
        if frame.type != "hello":
            raise ProtocolError("hello must be first")
        validate(frame.type, frame.data, "client")
        role = self.auth.authenticate(frame.data["door_info"], frame.data["hmac"])
        session = self.sessions.connect(role, frame.data["door_info"], frame.data["caps"])
        session.chat_managed = self.chat is not None
        session.market_managed = self.market is not None
        welcome: dict[str, Any] = {
            "proto": PROTOCOL_MAJOR, "server_version": PACKAGE_VERSION,
            "player": self.characters.summary(session.user_id) if self.characters and role == "caller" else None,
            "keymap": self.keymap, "palette": self.palette, "motd": self.motd}
        if role == "caller" and self.pictures:
            # One public, non-positional album on the local connection.
            # An oversized operator pack must never prevent an ordinary
            # login or require increasing the frame limit.
            welcome["pictures"] = self.pictures
            try:
                encode(Frame("welcome", welcome))
            except ProtocolError:
                del welcome["pictures"]
        session.send(Frame("welcome", welcome))
        # Replay historical lines before attach can emit a new place line.
        # Otherwise that line is delivered twice and precedes older history.
        session.replay_log()
        if self.simulation is not None:
            self.simulation.connect(session)
        if self.characters is not None:
            self.characters.connect(session)
        return session

    def receive(self, session: Session, frame: Frame) -> None:
        if session.closed:
            return
        try:
            validate(frame.type, frame.data, "client")
        except (ValueError, TypeError):
            session.send(Frame("bye", {"reason": "protocol", "text": "Invalid frame."}))
            return
        if frame.type.startswith(("admin.", "peer.")):
            if session.role != "operator" or frame.type.startswith("peer."):
                session.send(Frame("bye", {"reason": "forbidden", "text": "Operator credential required."}))
            else:
                session.enqueue(frame, self.clock.now_tick())
        elif frame.type == "hello":
            session.send(Frame("bye", {"reason": "protocol", "text": "Hello already received."}))
        elif frame.type == "bye":
            session.send(Frame("bye", {"reason": "logout", "text": "You disconnect."}))
        elif frame.type == "ack":
            session.acknowledge(frame.data["rev"])
        elif frame.type == "ping":
            if session.allow("input", self.clock.now_tick(), INPUTS_PER_SECOND, 1):
                session.send(Frame("pong", {"t": frame.data["t"]}))
        elif frame.type == "resize":
            if session.allow("input", self.clock.now_tick(), INPUTS_PER_SECOND, 1):
                session.caps.update(frame.data)
                session.needs_full_view = True
        else:
            session.enqueue(frame, self.clock.now_tick())

    def input_routes(self) -> list[InputRoute]:
        """The existing priority, shared by focus and all input dispatch."""
        return self._routes.copy()

    def bind_input_routes(self) -> None:
        """Bind the installed subsystems, including any method wrappers."""
        # S48c1: the Wake's record, name and card table come first, over the hall.
        wake = [InputRoute('wake', self.characters.wake_input, self.characters.wake_interaction)] if self.characters else []
        routes = wake + [InputRoute(name, owner.input, owner.interaction) for name, owner in (
            ('events', self.events), ('market', self.market), ('contracts', self.contracts),
            ('factions', self.factions), ('crews', self.crews), ('relays', self.relays),
            ('apartments', self.apartments), ('progression', self.progression),
            ('lattice', self.lattice), ('interlock', self.lattice.interlock if self.lattice else None),
            ('combat', self.combat), ('fabrication', self.fabrication), ('commerce', self.commerce),
            ('npcs', self.npcs), ('chat', self.chat)) if owner is not None]
        if self.lattice:
            # One fallback after counters and conversations. J still belongs
            # to the Lattice, including at a terminal with a public desk.
            terminals = self.market.views if self.market else self.lattice
            routes.append(InputRoute('terminal', terminals.terminal_input, terminals.terminal_interaction))
        if self.simulation is not None:
            routes.append(InputRoute('simulation', self.simulation.input, self.simulation.interaction, True))
        elif self.characters is not None:
            routes.append(InputRoute('characters', self.characters.input, self.characters.interaction, True))
        self._routes = routes

    # S48c1: an unread body (before the decant record) reaches only the hall's
    # own systems; trade, housing, crews and the rest wait for the record.
    UNREAD_ROUTES = frozenset(('wake', 'contracts', 'lattice', 'interlock', 'combat', 'chat',
                               'terminal', 'simulation', 'characters'))

    def routes_for(self, session: Session) -> list[InputRoute]:
        routes = self.input_routes()
        if self.characters is not None and self.characters.unread(session.player_id):
            routes = [route for route in routes if route.name in self.UNREAD_ROUTES]
        return routes

    def resolve_interaction(self, session: Session, frame: Frame,
                            routes: list[InputRoute] | None = None) -> ResolvedInteraction | None:
        # Game 5.6 / architecture 5.5.2 (#211). An exit underfoot can
        # pass physical dialogue, adjacent commerce and adjacent salvage.
        # A posted exit or desk explicitly walked to can pass a bystander
        # or a nearby inspection. No promotion past using the latch.
        # Even an empty open-screen marker remains a barrier.
        sim = self.characters.sim if self.characters else self.simulation
        avatar = sim.avatars.get(session.user_id) if sim else None
        promote = avatar is not None and (interact(frame) or key_action(self.keymap, session, frame) == 'interact')
        first: ResolvedInteraction | None = None
        stop = sim.arrival(session) if promote else None
        guided = stop is not None and not stop.person
        underfoot = True
        for index, route in enumerate(self.routes_for(session) if routes is None else routes):
            choice = route.query(session, frame)
            if choice is None:
                continue
            result = ResolvedInteraction(index, route, choice)
            if first is None:
                first = result
            if not promote:
                return first
            # Game 5.4, 5.6. A passer-by must not take the five-second
            # rescue window. Combat alone decides if the lift is legal.
            if (choice.kind == 'rescue' and first.choice.kind == 'dialogue'
                    and first.choice.actor_id and first.choice.tile is not None):
                return result
            if isinstance(choice.value, Exit):
                if underfoot and choice.tile == avatar.actor.position:
                    return result
                if guided and not choice.value.hidden and choice.tile in stop.goals:
                    return result
                return first
            if (guided and not stop.following and choice.kind == 'touch'
                    and first.choice.kind == 'dialogue' and first.choice.actor_id
                    and sim.at_chosen_table(session, stop)):
                return result
            if (guided and not stop.following and choice.kind == 'placard' and choice.tile in stop.goals
                    and first.choice.kind == 'hardware' and first.choice.tile != avatar.actor.position):
                # The public notice at the chosen window wins over nearby
                # machinery. A person serving here still gets the first word.
                return result
            if (guided and not stop.following and choice.focus and choice.tile in stop.goals
                    and choice.tile in avatar.actor.visible
                    and (choice.kind in ('hardware', 'vendor', 'desk') or route.name == 'commerce')
                    and (look := sim.world.content.looks.get(stop.zone))
                    and look.self_service.get(stop.title) == choice.focus.id):
                # The sign explicitly names a machine or counter. Ordinary
                # staffed shops keep the person who can talk as well as sell.
                obj = sim.world.zones[stop.zone].objects.get(choice.focus.id)
                if obj and sim.world.object_access(avatar.actor, obj.spec):
                    return result
            if choice.kind == 'dialogue' and choice.tile is not None:
                if not choice.actor_id:
                    guided = False
            elif (choice.kind == 'hardware' and choice.tile is not None
                  and choice.tile != avatar.actor.position):
                underfoot = False
            elif ((route.name == 'commerce' or choice.kind in ('vendor', 'salvage'))
                  and choice.value is not None and choice.tile is not None and choice.tile != avatar.actor.position):
                guided = False
            else:
                return first
            if not (underfoot or guided):
                return first
        return first

    def interaction_views(self, session: Session) -> tuple[dict[str, str] | None, dict[str, str] | None]:
        sim = self.characters.sim if self.characters else self.simulation
        if sim is None or session.user_id not in sim.avatars:
            return None, None
        actor = sim.avatars[session.user_id].actor
        zone = sim.world.zones.get(actor.zone)
        if zone is None:
            return None, None
        hour = self.clock.now_local().hour
        radius = sight_radius(actor, zone, hour >= NIGHT_START_HOUR or hour < NIGHT_END_HOUR)
        visible = visible_tiles(actor, zone, radius)
        def disclose(result: ResolvedInteraction | None) -> dict[str, str] | None:
            if result is None or result.choice.focus is None:
                return None
            choice = result.choice
            if choice.tile is not None and choice.tile not in visible:
                return None
            if choice.actor_id:
                other = sim.world.actors.get(choice.actor_id)
                if other is None or not private_visible(actor, other) or not sees_actor(actor, other, visible, radius):
                    return None
            return choice.focus.record()
        e = Frame('key', {'k': 'e'})
        jack = Frame('key', {'k': 'ctrl-o' if session.keymap_id == 'vi' else 'j'})
        # #277 (D4): one route list for both resolutions. Queries are pure
        # (architecture 5.5.2), so E's can't change what J's route list would be.
        routes = self.routes_for(session)
        return (disclose(self.resolve_interaction(session, e, routes)),
                disclose(self.resolve_interaction(session, jack, routes)))

    def _wait_to_open(self, session: Session, frame: Frame, selected: ResolvedInteraction,
                      action: str, tick: int) -> bool:
        """Queue one introduction, fixed jack or bound story delivery.

        Keep no proposed result. A new key cancels while we wait. Re-run
        the whole choice, including the other services that could now
        own the key. Only the original handler can start the action.
        """
        sid, pid = session.id, session.player_id
        owner = self.commerce.record_owner
        if (not owner or owner == pid or frame.type != 'key' or sid in self._opening_keys
                or not self.characters or not self.lattice or not self.combat):
            return False
        game = self.characters
        sim = game.sim
        avatar = sim.avatars.get(session.user_id)
        if not avatar or avatar.actor.id != pid or pid not in game.players or game.unread(pid):
            return False
        actor = avatar.actor
        choice = selected.choice
        parcel = None
        if choice.kind == 'dialogue' and selected.route.name == 'contracts':
            # Only authored contacts. A plain NPC has no meeting to save.
            if choice.value.talker in game.players[pid].progress.get('met_talkers', ()):
                return False
        elif action == 'interact' and selected.route.name == 'contracts':
            parcel = self.contracts.actions.handover(session, choice)
            if parcel is None:
                return False
        elif action == 'jack' and selected.route.name == 'lattice':
            choice = self.lattice.jack_target(session)
            if not choice.focus or choice.actor_id or not choice.value:
                return False  # Never queue a portable rig or a moving Relay.
        else:
            return False

        def ready() -> bool:
            view = sim.external_views.get(sid)
            return (self.sessions.active.get(sid) is session and not session.closed
                    and not self.stop_requested and session.player_id == pid and pid in game.players
                    and pid not in game.deleting and not game.unread(pid)
                    and sim.avatars.get(session.user_id) is avatar and avatar.actor is actor
                    and not avatar.travel and not session.pending_prompts and pid not in self.combat.casts
                    and sid not in sim.maps and sid not in game.screens
                    and (not view or choice.kind == 'dialogue' and choice.value.lattice and view[0] == 'lattice'))

        if not ready():
            return False
        before = actor.zone, actor.position, actor.stance, actor.behaviour.get('hit_serial')
        key = frame.data['k']

        def resume() -> None:
            if self._opening_keys.pop(sid, None) != key or session.input_queue or not ready():
                return
            now = self.clock.now_tick()
            current = self.resolve_interaction(session, frame)
            if (now - tick > TICK_HZ or not current or current.route.name != selected.route.name
                    or current.choice != choice
                    or parcel is not None and parcel != self.contracts.actions.handover(session, current.choice)
                    or before != (actor.zone, actor.position, actor.stance, actor.behaviour.get('hit_serial'))):
                self.commerce.toast(session, 'The moment passed. Try again.')
                return
            current.route.handler(session, frame, now, interaction=current.choice)

        try:
            self.commerce.enqueue_player(resume)
            self._opening_keys[sid] = key
        except ValueError as exc:
            self.commerce.toast(session, str(exc))
        return True

    def _echo(self, event: Event) -> None:
        session = event.data["session"]
        frame = event.data["frame"]
        if frame.type.startswith("admin."):
            admin_endpoint.dispatch(session, frame, self.sessions, self.status_provider,
                                    self.request_stop, self.audited,
                                    self.lattice.who if self.lattice else lambda: [],
                                    self.lattice.debug_reveal if self.lattice else lambda p, s, c: {"ok": False},
                                    self.relays.admin if self.relays else None,
                                    self.market.admin if self.market else None,
                                    self.events.admin if self.events else None)
            return
        if frame.type == "intent" and frame.data["name"] == "resync":
            session.replay_log()
        if frame.type == "intent" and frame.data["name"] == "log_missed":
            # Architecture 3 (S48c3b): the door's one-per-connection report of a
            # spoken line missed; only the opening listens, and silently.
            if self.opening is not None:
                self.opening.log_missed(session)
            return
        if session.id in self._opening_keys:
            if frame.type == 'key' and self._opening_keys[session.id] == frame.data['k']:
                return  # A held key gets only one place.
            self._opening_keys[session.id] = ''
        if self.lattice and (runner := self.lattice.presences.get(session.player_id)):
            # An unrelated key can be consumed before it gets to the
            # Lattice. Drop any waiting direction before dispatch.
            runner.next_arrow = None
        routes = self.routes_for(session)
        action = key_action(self.keymap, session, frame)
        street = self.characters.sim if self.characters else self.simulation
        if street and session.role == 'caller':
            if action == 'walk_pace' and street.change_pace(session):
                return
            stopped = street.stop_walking(session)
            if action == 'walk_stop' or stopped and action == 'walk_route':
                return
        if self.opening is not None and action:
            self.opening.key_used(session, action)
        if self.walls is not None and session.role == "caller":
            # S48d: every frame moves the idle clock, whichever route takes it
            # (review 7014979634). A non-move also resets the bump count; a move
            # that reaches the street reports its own outcome from the simulation.
            self.walls.input(session, "seen" if action.startswith(("move", "sprint")) else "other",
                             event.data["tick"])
        selected = self.resolve_interaction(session, frame, routes) if interact(frame) or action in ('interact', 'jack') else None
        if selected is not None:
            if self.commerce and self.commerce.pending and self._wait_to_open(
                    session, frame, selected, action, event.data['tick']):
                return
            selected.route.handler(session, frame, event.data['tick'], interaction=selected.choice)
            return
        for route in routes:
            consumed = route.handler(session, frame, event.data['tick'])
            if consumed or route.final:
                return
        # Echo only the verb, never args, arbitrary chat, or private data.
        label = "intent" if frame.type == "intent" else frame.type
        session.emit(f"You send {label}.", kind="system", channel="system", role="muted",
                     at=self.clock.now_utc().isoformat())

    def status(self) -> dict[str, Any]:
        return {"uptime": self.clock.now_tick() / TICK_HZ, "players": sum(
            s.role == "caller" and not s.closed for s in self.sessions.active.values()),
            "active_zones": sum(not zone.dormant for zone in self.world.zones.values()) if self.world else 0,
            "tick": self.loop.timing(), "persistence_lag": 0,
            "event_state": [{'id': plan.id, 'event': plan.template, 'state': plan.state,
                             'starts_at': plan.starts_at, 'ends_at': plan.ends_at,
                             'where': list(plan.where)} for plan in self.events.scheduler.plans.values()
                             if plan.live] if self.events else None, "season_depth": 0,
            "market": {"open_listings": sum(v.status == 'open' for v in self.market.market.listings.values()),
                       "active_bounties": sum(v.status == 'active' for v in self.market.bounties.rows.values())} if self.market else {},
            "treasury": {faction: values.get('treasury', 0) for faction, values in self.relays.ledger.state['factions'].items()} if self.relays else {}}

    def request_stop(self) -> None:
        self.stop_requested = True

    def shutdown(self) -> None:
        if self.lattice:
            self.lattice.shutdown()
        for session in tuple(self.sessions.active.values()):
            final = Frame("bye", {"reason": "maintenance", "text": "The city closes for maintenance."})
            if session.role == "operator":
                session.finish(final)
            else:
                session.send(final)
            self.sessions.disconnect(session)
