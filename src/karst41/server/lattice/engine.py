"""Socket-free Lattice lifecycle. Game design 6.1; entity model 3.3.

The body remains in its physical zone. Only its owner's subscription and
view change; the street continues to simulate and can still hurt it.
"""

from karst41.hints import keymap_named, resolve_keys
from karst41.server.starts import start_for
from karst41.server.interaction import Focus, Interaction, interact, key_action, object_interaction
from karst41.server.views import presentation
from collections import deque
from collections.abc import Callable
from math import ceil
from typing import Any

from karst41.content.schema import LATTICE_CELL_GLYPHS, Tile
from karst41.server.combat.engine import Combat
from karst41.server.clock import TICK_HZ
from karst41.server.lattice.presence import (
    ESCAPE_SECONDS, INTEGRITY_MAX, INTEGRITY_PER_SECOND, NEXT_ARROW_TICKS,
    EscapeChannel, NextArrow, Presence, directional_neighbour,
)
from karst41.server.lattice.sectors import Credentials, Sectors, access, permitted, requirement_label
from karst41.server.loop import TickContext
from karst41.server.players import Player
from karst41.server.protocol import Frame, LogKind
from karst41.server.sessions import Session
from karst41.server.world.actors import Actor
from karst41.server.world.movement import direction
from karst41.server.world.simulation import Avatar
from karst41.server.lattice.cores import Sources
from karst41.server.lattice.encounters import Encounters
from karst41.server.lattice.lines import PINNED

PUBLIC_LOAN_SLOTS = 3  # Game design 6.1: public terminal loan rig.
TRANSITION_FRAMES = 3  # Terminal UI 3: bounded jack transition.


class Lattice:
    def __init__(self, combat: Combat, state: dict[str, Any] | None = None) -> None:
        self.combat, self.game, self.sim = combat, combat.game, combat.sim
        self.content, self.clock = combat.content, combat.clock
        self.sectors = Sectors(self.content.sectors.values())
        state = state or {}
        self.season = state.get("season", 0)
        self.combat.commerce.program_season = lambda: self.season
        self.sources = Sources(self.game.sessions.origin, state.get("lattice", {}), self.clock.now_tick())
        self.presences: dict[str, Presence] = {}
        self.transitions: dict[str, tuple[str, int]] = {}
        self.sim.return_frame = self.return_frame
        self.events: set[str] = set()  # S24 installs active event credentials.
        self.crew_of: Callable[[str], str | None] = lambda pid: None  # S22.
        self.social_overlay: Callable[[Session], bool] = lambda session: False
        # #316 step 5: a terminal's note, marked read before the jack-in's save and logged as
        # its last line (the dialogue runtime sets it).
        self.terminal_note: Callable[[Session, str, Any], str | None] = lambda session, zone, terminal: None
        self.cell_note: Callable[[Session, str, Any], str | None] = lambda session, sector, cell: None
        self.mobile_terminal: Callable[[Actor, str | None], Any] = lambda actor, target: None
        self.mobile_link_status: Callable[[Presence], str] = lambda presence: "ready"
        self.orphans: dict[str, tuple[Session, Avatar]] = {}
        self.game.retained_avatar = self.retained_avatar
        self.game.attached = self.attached
        self.encounters = Encounters(self)
        from karst41.server.interlock import Interlock
        self.interlock = Interlock(self, state.get("interlock", {}))

    def retained_avatar(self, player: Player) -> Avatar | None:
        held = self.orphans.pop(player.id, None)
        if held is None:
            return None
        old, avatar = held
        if avatar.actor.zone:
            self.game.world.zones[avatar.actor.zone].deactivate(old.id, self.clock.now_tick())
        self.sim.views.pop(old.id, None)
        self.sim.published.pop(old.id, None)
        self.sim.external_views.pop(old.id, None)
        self.transitions.pop(old.id, None)
        return avatar

    def attached(self, session: Session, player: Player) -> None:
        presence = self.presences.get(player.id)
        if presence:
            session.subscribed = presence.sector
        self.interlock.private.on_login(session)

    def avatar(self, session: Session) -> Avatar | None:
        held = self.orphans.get(session.player_id)
        avatar = held[1] if held else self.sim.avatars.get(session.user_id)
        return avatar if avatar and avatar.actor.id == session.player_id else None

    def public(self, presence: Presence) -> bool:
        return presence.instance is None and access(self.sectors.cells[presence.sector][presence.cell]) == "public"

    def session(self, pid: str) -> Session | None:
        return self.combat.session(pid)

    def location(self, session: Session) -> tuple[str, str] | None:
        presence = self.presences.get(session.player_id)
        if presence and presence.instance:
            return presence.descent or presence.sector, presence.instance+":"+presence.room
        return (presence.sector, presence.cell) if presence else None

    def log(self, session: Session, text: str, warning: bool = False, *, kind: LogKind = "system") -> None:
        session.emit(text, kind="danger" if warning else kind, channel="lat",
                     role="warning" if warning else "chan_lat", at=self.clock.now_utc().isoformat())

    def jack_key(self, session: Session) -> str:
        return resolve_keys("{jack}", keymap_named(self.content.keymaps, session.keymap_id))

    def saved(self, player: Player) -> dict[str, Any]:
        return player.progress.setdefault("lattice", {})

    def integrity(self, player: Player) -> float:
        state = self.saved(player)
        elapsed = max(0, self.clock.now_utc().timestamp()-state.get("out_at", self.clock.now_utc().timestamp()))
        maximum = self.integrity_limit(player)
        return min(maximum, max(0, state.get("integrity", maximum))+elapsed*INTEGRITY_PER_SECOND)

    def integrity_limit(self, player: Player) -> float:
        return max(1, INTEGRITY_MAX+self.game.progression.modifiers(player).bonus("integrity"))

    def found(self, player: Player, sector: str) -> set[str]:
        return set(self.saved(player).get("found_cells", {}).get(sector, []))

    def reveal(self, player: Player, sector: str, cell: str, *, learn: bool = False) -> bool:
        """Debug reveals do not pay skill; real survey/program actions do."""
        if sector not in self.sectors.cells or cell not in self.sectors.cells[sector]:
            return False
        found = self.found(player, sector)
        if learn:
            if cell in found:
                return False
            self.game.progression.record_discovery(player.id, "hidden", sector+"/"+cell)
            return True
        found.add(cell)
        self.saved(player).setdefault("found_cells", {})[sector] = sorted(found)
        self.game.queue("save", player.bbs_user_id, player, immediate=True)
        return True

    def credentials(self, player: Player, presence: Presence) -> Credentials:
        programs = frozenset(pid for pid in presence.rig if pid and self.content.programs[pid].class_ != "key") | presence.key_programs
        tiers: dict[str, int] = {"key": presence.key_tier}
        for pid in programs:
            program = self.content.programs.get(pid)
            if program:
                tiers[program.class_] = (presence.key_tier if program.class_ == "key" else
                                        max(tiers.get(program.class_, 0), program.tier))
        return Credentials(frozenset(self.game.item_templates.get(iid, iid) for iid in player.inventory),
            programs, tuple(tiers.items()), player.faction, tuple(player.standing.items()), frozenset(self.events))

    def label(self, requirement: str | None) -> str:
        parts = (requirement or "").split(":")
        key = parts[-1]
        for records in (self.content.items, self.content.programs, self.content.factions):
            record = records.get(key)
            if record:
                return record.name
        if len(parts) == 3 and parts[0] == "standing":
            faction = self.content.factions.get(parts[1])
            return f"{faction.name if faction else parts[1]} standing {parts[2]}"
        return requirement_label(requirement)

    def accepts(self, player: Player, presence: Presence, cell: Any, requirement: str | None) -> bool:
        if (requirement and requirement.startswith("program:key:") and cell.gate_owner == "halvard"
                and "prg_signet" in presence.key_programs):
            return True
        return permitted(requirement, self.credentials(player, presence))

    def terminal(self, actor: Actor, target: str | None = None) -> Any:
        world = self.game.world
        # The lowest eligible id wins. Check actual range before access
        # and keep the chosen fixture local to this query. The next one
        # can see a different caller, private room or mobile jack.
        fixed = None
        for obj in world.zones[actor.zone].objects.values():
            spec = obj.spec
            if (spec.kind == "terminal" and (target is None or spec.id == target)
                    and (fixed is None or spec.id < fixed.spec.id)
                    and abs(actor.x-spec.tile[0]) <= 1 and abs(actor.y-spec.tile[1]) <= 1
                    and world.object_access(actor, spec)):
                fixed = obj
        return fixed or self.mobile_terminal(actor, target)

    def carried_slots(self, player: Player) -> int:
        result = int(self.game.progression.modifiers(player).bonus("rig_slots"))
        for iid in player.inventory:
            item = self.game.items.get(iid)
            template = self.content.items.get(item.template) if item else None
            if template and template.implant and template.implant.rig_slots:
                if template.implant.portable and item.owner == player.id:
                    result = max(result, template.implant.rig_slots)
        return result

    def fit_rig(self, configured: list[str | None] | tuple[str | None, ...], slots: int) -> tuple[str | None, ...]:
        occupied: set[int] = set()
        clean: list[str | None] = [None]*slots
        for index, pid in enumerate(configured[:slots]):
            program = self.content.programs.get(pid)
            if program and index+program.slots <= slots and not occupied.intersection(range(index, index+program.slots)) and pid not in clean:
                clean[index] = pid
                occupied.update(range(index, index+program.slots))
        return tuple(clean)

    def sync_player_modifiers(self, player: Player) -> None:
        presence = self.presences.get(player.id)
        if presence is None:
            return
        presence.integrity_max = self.integrity_limit(player)
        presence.integrity = min(presence.integrity, presence.integrity_max)
        slots = max(start_for(self.content, player.archetype).rig_slots or 0, self.carried_slots(player))
        if not slots:
            if not presence.loaned_rig:
                self.encounters.force_out(presence)
                return
            slots = PUBLIC_LOAN_SLOTS
        if slots != len(presence.rig):
            presence.rig = self.fit_rig(presence.rig, slots)
            if presence.cast and presence.cast.program not in presence.rig:
                presence.cast = None
        self.sense_hidden(presence)

    def sense_hidden(self, presence: Presence) -> None:
        """Second Ear reveals the catalog's graph radius, never visited XP."""
        player = self.game.players[presence.player_id]
        radius = int(self.game.progression.modifiers(player).bonus("hidden_cell_radius"))
        if not radius or presence.instance and not presence.descent:
            return
        if presence.descent:
            instance = self.encounters.core(presence)
            if instance is None:
                return
            cells = {cell.id: cell for cell in instance.graph.band.cells}
            root = presence.room
            known = presence.found_silt.setdefault(presence.instance,set())
        else:
            cells = self.sectors.cells[presence.sector]
            root = presence.cell
            known = self.found(player,presence.sector)
        seen,frontier = {root},{root}
        for _ in range(radius):
            frontier = {other for cid in frontier for other in cells[cid].neighbours}-seen
            seen.update(frontier)
            for cid in sorted(frontier):
                hidden = cells[cid].hidden if presence.descent else cells[cid].access_kind == "hidden"
                if not hidden or cid in known:
                    continue
                if presence.descent:
                    known.add(cid)
                else:
                    self.reveal(player,presence.sector,cid,learn=True)

    def jack_in(self, session: Session, target: str | None = None, *, choice: Interaction | None = None) -> None:
        player = self.game.players.get(session.player_id)
        avatar = self.sim.avatars.get(session.user_id)
        if not player or not avatar or avatar.actor.id != player.id or player.id in self.presences:
            return
        actor = avatar.actor
        if (actor.zone is None or avatar.travel or actor.stance in ("down", "dead", "sleeper")
                or session.id in self.game.screens or session.id in self.sim.maps
                or session.id in self.combat.menus or session.id in self.combat.commerce.menus
                or session.id in self.combat.commerce.prompts):
            self.log(session, "Return to the street before you jack in.", True)
            return
        if self.combat.commerce.pending or self.combat.commerce.waiting or player.id in self.combat.casts:
            self.log(session, "Let your current action settle first.", True)
            return
        terminal = choice.value if choice and choice.focus else self.terminal(actor, target)
        if target is not None and terminal is None:
            self.log(session, "Move next to that terminal.", True)
            return
        slots = max(start_for(self.content, player.archetype).rig_slots or 0,
                    self.carried_slots(player))
        if not terminal and not slots:
            self.log(session, "Move next to a public terminal, or carry a rig.", True)
            return
        zone = self.game.world.zones[actor.zone]
        sector = terminal.spec.params.get("sector") if terminal else None
        sector = sector or zone.template.meta.sector
        if sector not in self.sectors.records:
            self.log(session, "This terminal has no live district link.", True)
            return
        loaned = bool(terminal and not slots)
        if loaned:
            slots = PUBLIC_LOAN_SLOTS
        configured = player.rig.get("slots", [])
        if not configured:
            configured = list(start_for(self.content, player.archetype).programs)
        rig = self.fit_rig(configured, slots)
        cell = str(terminal.spec.params.get("cell", self.sectors.entrance(sector))) if terminal else self.sectors.entrance(sector)
        entry = self.sectors.cells[sector].get(cell)
        if entry is None or entry.access_kind != "public":
            self.log(session, "This terminal has no public district entry.", True)
            return
        note = self.terminal_note(session, actor.zone, terminal) if terminal is not None else None
        presence = Presence(player.id+":presence", player.id, sector, cell, rig,
                            integrity=self.integrity(player), integrity_max=self.integrity_limit(player), loaned_rig=loaned)
        if terminal and (loaned or target is not None):
            presence.jack_source = str(terminal.spec.params.get("player_drone",""))
        self.presences[player.id] = presence
        actor.stance = "jacked"
        actor.target = None
        actor.cooldowns.pop("move", None)
        zone.revision += 1
        session.subscribed = sector
        self.transitions[session.id] = "in", self.clock.now_tick()
        state = self.saved(player)
        training = bool(terminal and terminal.spec.params.get("training_core"))
        if training:
            # S48c2 (#220 beat 8): 8.1, 8.2 and the B line only. The ritual's link line and
            # the district line belong to the first real jack-in.
            ritual = self.content.text.get("lattice-training-jackin")
            for line in (ritual.body.splitlines() if ritual else ()):
                if line:
                    self.log(session, line)
        else:
            if not state.get("initiated"):
                ritual = self.content.text.get("lattice-jackin")
                if ritual:
                    # #316 batch (7392172947 (2)): the jack key as the caller's keymap names it.
                    keymap = keymap_named(self.content.keymaps, session.keymap_id)
                    for line in ritual.body.splitlines():
                        if line:
                            self.log(session, resolve_keys(line, keymap))
                state["initiated"] = True
            self.log(session, "You enter "+self.sectors.records[sector].district+". "+self.sectors.cells[sector][presence.cell].label+" resolves.")
        if presence.jack_source:
            self.log(session,"Your Relay holds still. Its destruction forces you out with shock.",True)
        self.notify(presence, player.name+" arrives.", exclude=player.id)
        self.game.snapshot(player, avatar)
        self.game.queue("save", session.user_id, player, immediate=True)
        self.game.lesson(player, "jacked_in", True)
        self.game.voice_event(player.id, "jack_in")
        if not (terminal and terminal.spec.params.get("training_core")):
            self.game.progression.record_discovery(player.id, "cell", sector+"/"+presence.cell)
            self.sense_hidden(presence)
        else:
            # S48c1b (#220 item 6): no district grid before the first real jack-in.
            try:
                self.encounters.enter(session, str(terminal.spec.params["training_core"]))
            except ValueError as exc:
                self.log(session, str(exc), True)
        if note:
            # #367 7392164854: the jack-in's last line, so the 3-row whole-entry log at 80x24
            # still holds it. A street line, so the zone channel (the presentation lead).
            self.sim.log(session, note)

    def notify(self, presence: Presence, text: str, exclude: str | None = None) -> None:
        for other in self.presences.values():
            if other.player_id != exclude and self.encounters.location(other) == self.encounters.location(presence):
                session = self.session(other.player_id)
                if session:
                    self.log(session, text)

    def leave(self, session: Session, transition: bool = True) -> None:
        presence = self.presences.pop(session.player_id, None)
        if presence is None:
            return
        player = self.game.players[presence.player_id]
        self.encounters.leave(presence)
        if hasattr(self.game, "factions"):
            self.game.factions.clear_loan(player)
        self.notify(presence, player.name+" leaves.")
        state = self.saved(player)
        state.update(integrity=presence.integrity, out_at=self.clock.now_utc().timestamp())
        avatar = self.avatar(session)
        if avatar:
            if avatar.actor.stance == "jacked":
                avatar.actor.stance = "normal"
            if avatar.actor.zone:
                self.game.world.zones[avatar.actor.zone].revision += 1
            session.subscribed = avatar.zone
            self.sim.reset_view(session, avatar)
        if transition:
            self.game.jacked_out(session)  # S48c1b, after the view is back on the street.
        overlay = self.sim.external_views.get(session.id)
        if overlay and overlay[0] in ("lattice", "menu"):
            self.sim.external_views.pop(session.id, None)
        self.transitions.pop(session.id, None)
        if transition and avatar and avatar.actor.stance == "normal":
            self.transitions[session.id] = "out", self.clock.now_tick()
        self.log(session, "You jack out. Your body is here.")
        self.game.queue("save", session.user_id, player, immediate=True)
        held = self.orphans.pop(player.id, None)
        if held:
            self.game.disconnect(held[0], held[1])

    def jack_out(self, session: Session) -> None:
        presence = self.presences.get(session.player_id)
        if not presence:
            return
        if self.public(presence):
            self.leave(session)
        elif presence.escape is None:
            actor = self.avatar(session).actor
            presence.destination = None
            presence.room_destination = None
            presence.cast = presence.procedure = None
            presence.escape = EscapeChannel(self.clock.now_tick()+ceil(ESCAPE_SECONDS*TICK_HZ),
                                            self.encounters.hit_serial(presence))
            self.log(session, "You start a two-second escape. Hits can interrupt it three times.")

    def check_mobile_link(self, session: Session, presence: Presence) -> bool:
        if not presence.jack_source:
            return True
        status = self.mobile_link_status(presence)
        if status == "destroyed":
            self.encounters.force_out(presence)
            return False
        if status != "ready" and not presence.link_failed:
            presence.link_failed = True
            self.log(session,"The Relay loses its link. You start escape.",True)
            self.jack_out(session)
        return not presence.link_failed

    def neighbour(self, presence: Presence, start: str, vector: Tile) -> str | None:
        source = self.sectors.cells[presence.sector][start]
        seen = self.found(self.game.players[presence.player_id], presence.sector)
        known = self.sectors.known(presence.sector, seen)
        return directional_neighbour(source.pos, {c.id: c.pos for c in known if c.id in source.neighbours}, vector)

    def public_link(self, presence: Presence) -> bool:
        to = presence.destination
        return bool(to and to[0] == presence.sector and self.public(presence)
                    and access(self.sectors.cells[to[0]][to[1]]) == "public"
                    and not presence.redline_move and not presence.link_failed)

    def keep_arrow(self, presence: Presence, tick: int, vector: Tile) -> bool:
        """A single late direction, never a second active move (game 6.1)."""
        to = presence.destination
        if (not to or not self.public_link(presence) or tick <= presence.move_started
                or not 0 <= presence.move_until - tick <= NEXT_ARROW_TICKS):
            return False
        goal = self.neighbour(presence, to[1], vector)
        if not goal or access(self.sectors.cells[to[0]][goal]) != "public":
            return False
        presence.next_arrow = NextArrow(to, vector, goal, presence.move_until,
                                        self.encounters.hit_serial(presence))
        return True

    def continue_link(self, session: Session, presence: Presence, tick: int) -> None:
        """Only after the actual arrival, including discovery, damage and trace."""
        arrow, presence.next_arrow = presence.next_arrow, None
        if (not arrow or tick != arrow.due or arrow.landing != (presence.sector, presence.cell)
                or session.closed or session.pending_prompts or session.id in self.encounters.menus
                or self.social_overlay(session) or not self.public(presence) or presence.link_failed
                or self.encounters.hit_serial(presence) != arrow.hit_serial
                or self.encounters.pending_hit(presence.player_id)
                or presence.effects.has("prg_redline", tick)
                or access(self.sectors.cells[presence.sector][arrow.cell]) != "public"
                or self.neighbour(presence, presence.cell, arrow.vector) != arrow.cell):
            return
        try:
            self.move(session, presence.sector, arrow.cell)
        except ValueError as exc:
            self.log(session, str(exc), True)

    def move(self, session: Session, sector: str, cell: str) -> None:
        presence = self.presences[session.player_id]
        if not self.encounters.idle(presence):
            raise ValueError("Finish or cancel the current action first.")
        if presence.instance:
            raise ValueError("Use a linked room or retreat through the core entrance.")
        if self.clock.now_tick() < presence.pinned_until:
            raise ValueError(resolve_keys(PINNED, keymap_named(self.content.keymaps, session.keymap_id)))
        player = self.game.players[presence.player_id]
        if not self.sectors.adjacent(presence.sector, presence.cell, sector, cell):
            raise ValueError("Choose a linked cell.")
        target = self.sectors.cells[sector][cell]
        if access(target) != "public" and self.sources.locked(player.bbs_user_id, sector, self.clock.now_utc().timestamp()):
            raise ValueError("This identity's five-minute district lockout is still active.")
        if access(target) == "hidden" and cell not in self.found(player, sector):
            raise ValueError("No known link leads there.")
        source = self.sectors.cells[presence.sector][presence.cell]
        for owner, requirement in ((target, target.requirement), (source, source.uplink.requirement if sector != presence.sector and source.uplink else None)):
            if not self.accepts(player, presence, owner, requirement):
                raise ValueError("This link requires "+self.label(requirement)+".")
        if presence.begin_move(sector, cell, self.clock.now_tick(), self.game.progression.modifiers(player).attribute(player, "cortex"),
                               self.encounters.move_multiplier(player)):
            presence.redline_move = presence.effects.has("prg_redline", self.clock.now_tick())
            if presence.redline_move:
                presence.move_until = min(presence.move_until, self.clock.now_tick()+
                    ceil(float(self.content.programs["prg_redline"].effect.amount)*TICK_HZ))

    def jack_interaction(self, session: Session, target: str | None = None) -> Interaction:
        """Physical jack selection, without loans, discovery, saves or setdefault."""
        if self.combat.commerce.pending or self.combat.commerce.waiting:
            return Interaction()
        return self.jack_target(session, target)

    def jack_target(self, session: Session, target: str | None = None) -> Interaction:
        """What this key would reach if the writer were free. Never grants entry."""
        player = self.game.players.get(session.player_id)
        avatar = self.sim.avatars.get(session.user_id)
        if not player or not avatar or avatar.actor.id != player.id or player.id in self.presences:
            return Interaction()
        actor = avatar.actor
        if (actor.zone is None or avatar.travel or actor.stance in ('down', 'dead', 'sleeper')
                or session.id in self.game.screens or session.id in self.sim.maps
                or session.id in self.combat.menus or session.id in self.combat.commerce.menus
                or session.id in self.combat.commerce.prompts or player.id in self.combat.casts):
            return Interaction()
        terminal = self.terminal(actor, target)
        if target is not None and terminal is None:
            return Interaction()
        if (not terminal and not start_for(self.content, player.archetype).rig_slots
                and self.carried_slots(player) <= 0):
            return Interaction()
        zone = self.game.world.zones[actor.zone]
        sector = terminal.spec.params.get('sector') if terminal else None
        sector = sector or zone.template.meta.sector
        if sector not in self.sectors.records:
            return Interaction()
        cell = str(terminal.spec.params.get('cell', self.sectors.entrance(sector))) if terminal else self.sectors.entrance(sector)
        entry = self.sectors.cells[sector].get(cell)
        if entry is None or entry.access_kind != 'public':
            return Interaction()
        if terminal:
            choice = object_interaction(terminal, 'jack in at')
            mobile = self.game.world.actors.get(terminal.spec.id)
            if mobile:
                return Interaction(Focus(mobile.id, presentation.name(mobile, actor, self.content), 'jack in at'),
                                   terminal, mobile.position, mobile.id)
            return choice
        return Interaction(Focus(actor.id, '', 'jack in'), None, actor.position)

    def interaction(self, session: Session, frame: Frame) -> Interaction | None:
        action = key_action(self.sim.keymap, session, frame)
        player = self.game.players.get(session.player_id)
        presence = self.presences.get(session.player_id)
        # input's modifier sync forces out a non-loaned presence after rig loss.
        if presence and player and not presence.loaned_rig and not max(
                start_for(self.content, player.archetype).rig_slots or 0, self.carried_slots(player)):
            presence = None
        if presence and presence.jack_source and (presence.link_failed or self.mobile_link_status(presence) != 'ready'):
            return Interaction()
        if session.pending_prompts.get('chat'):
            return None
        if presence:
            actor = self.sim.avatars[session.user_id].actor
            if actor.stance in ('down', 'dead'):
                return None  # input leaves the Lattice before falling through.
            if self.social_overlay(session):
                return Interaction()
            if action == 'jack':
                return Interaction(Focus(actor.id, '', 'jack out'), actor, actor.position)
            if presence.destination or presence.room_destination:
                return Interaction()  # E cannot inspect the place we are leaving.
            choice = self.encounters.interaction(session, presence)
            if choice:
                return choice
            cell = self.sectors.cells[presence.sector][presence.cell]
            if cell.uplink:
                return Interaction(Focus(presence.sector+':'+cell.id, cell.label, 'use link at'), cell, kind='uplink')
            return Interaction()
        if action == 'jack':
            return self.jack_interaction(session, frame.data.get('args', {}).get('target'))
        return None

    def terminal_interaction(self, session: Session, frame: Frame) -> Interaction | None:
        if not (interact(frame) or key_action(self.sim.keymap, session, frame) == 'interact'):
            return None
        avatar = self.sim.avatars.get(session.user_id)
        if avatar and avatar.actor.zone:
            actor = avatar.actor
            here = actor.position
            if any(obj.spec.tile == here and obj.spec.kind not in ('terminal', 'light', 'camera', 'salvage_field')
                   for obj in self.game.world.zones[actor.zone].objects.values()):
                return None
            if self.terminal(actor):
                return self.jack_interaction(session)
        return None

    def input(self, session: Session, frame: Frame, tick: int, *, interaction: Interaction | None = None) -> bool:
        player = self.game.players.get(session.player_id)
        if player:
            self.sync_player_modifiers(player)
        name = frame.data.get("name", "") if frame.type == "intent" else ""
        key = frame.data.get("k", "") if frame.type == "key" else ""
        args = frame.data.get("args", {})
        table = next((m for m in self.sim.keymap.get("keymaps", []) if m["id"] == session.keymap_id), {})
        action = next((a for a, keys in table.get("bindings", {}).items() if key in keys), name)
        presence = self.presences.get(session.player_id)
        if presence and not self.check_mobile_link(session,presence):
            return not (frame.type == "line" or name.startswith("chat") or action.startswith("chat_")
                        or name in ("resync","ignore","report","settings"))
        if session.pending_prompts.get("chat"):
            return False
        if presence:
            actor = self.sim.avatars[session.user_id].actor
            if actor.stance in ("down", "dead"):
                self.leave(session, transition=False)
                return False
            if self.social_overlay(session):
                return not (name in ("menu_close", "menu_cursor", "menu_select", "resync", "settings", "ignore", "report", "chat") or frame.type == "line")
            if action.startswith("chat_") and session.id in self.encounters.menus:
                # A quick E, Enter can arrive in one tick. Enter is still
                # a street key until the caller has seen the choices. A
                # chat prompt here gets cleared by the room on the door
                # and would leave the server waiting for an invisible line.
                return True
            if action == "sitrep":
                return False
            if name == "resync" or frame.type == "line" or name.startswith("chat") or action.startswith("chat_") or name in ("ignore", "report", "settings"):
                return False
            try:
                if action == "jack" or name == "lat.jack_out":
                    self.encounters.menus.pop(session.id, None)
                    self.jack_out(session)
                elif (key and (presence.destination or presence.room_destination)
                      and session.id not in self.encounters.menus
                      and (action.startswith("move_") or action == "interact" or key in ("e", "E"))):
                    vector = direction(action[5:]) if action.startswith("move_") else None
                    if vector and self.keep_arrow(presence, tick, vector):
                        return True
                    if session.allow("link_in_progress", tick, 1, 1):
                        self.log(session, "Still on the link. Wait for @ to land or press Esc to cancel.")
                elif self.encounters.input(session, presence, name, action, key, args,
                                           frame.data.get("expected_revision"), interaction=interaction):
                    pass
                elif name == "lat.move":
                    sector, cell = args.get("sector", presence.sector), args.get("cell")
                    if not isinstance(sector, str) or not isinstance(cell, str):
                        raise ValueError("Choose a linked cell.")
                    self.move(session, sector, cell)
                elif action.startswith("move_") or name == "move":
                    vector = direction(action[5:] if action.startswith("move_") else args.get("dir", ""))
                    target = self.neighbour(presence, presence.cell, vector) if vector else None
                    if target:
                        self.move(session, presence.sector, target)
                elif action == "interact" or key in ("e", "E"):
                    cell = (interaction.value if interaction and interaction.kind == 'uplink'
                            else self.sectors.cells[presence.sector][presence.cell])
                    if cell.uplink:
                        self.move(session, cell.uplink.sector, cell.uplink.cell)
                    elif cell.kind == "core_entrance":
                        self.log(session, "The core link is not open yet.")
                    elif cell.kind == "descent":
                        self.log(session, "The descent has no stable route yet.")
                elif key in tuple("1234567") or action.startswith("program_") or name.startswith("program"):
                    self.log(session, "Programs are not online yet.")
                elif (action in ("inventory", "map", "character", "abilities", "fire", "weapon_cycle", "stealth")
                      or name.startswith(("inv.", "bank.", "vendor.", "ability", "pickup", "recovery", "stance", "sprint"))):
                    if session.allow("lattice_body_hint", tick, 1, 1):
                        self.log(session, "Your body cannot act here. "+self.jack_key(session)+" returns to the street.")
            except (ValueError, KeyError, TypeError) as exc:
                self.log(session, str(exc) if isinstance(exc, ValueError) else "Choose a known linked cell.", True)
            return True  # The helpless body never receives physical controls.
        if action == "jack" or name == "lat.jack_in":
            target = args.get("target")
            if target is None or isinstance(target, str):
                self.jack_in(session, target, choice=interaction)
            return True
        if name.startswith("lat."):
            return True
        return False

    def terminal_input(self, session: Session, frame: Frame, tick: int, *, interaction: Interaction | None = None) -> bool:
        """Fallback E interaction after counters, recovery and NPC services.

        J remains an explicit jack action. Sharing a tile or adjacency
        with a terminal must not make an existing counter unusable.
        """
        name = frame.data.get("name", "") if frame.type == "intent" else ""
        key = frame.data.get("k", "") if frame.type == "key" else ""
        table = next((m for m in self.sim.keymap.get("keymaps", []) if m["id"] == session.keymap_id), {})
        action = next((a for a, keys in table.get("bindings", {}).items() if key in keys), name)
        if action == "interact" or key in ("e", "E"):
            choice = interaction or self.terminal_interaction(session, frame)
            if choice:
                self.jack_in(session, choice=choice)
                return True
        return False

    def view(self, session: Session, presence: Presence) -> dict[str, Any]:
        player = self.game.players[presence.player_id]
        sector = self.sectors.records[presence.sector]
        known = self.sectors.known(sector.id, self.found(player, sector.id))
        ids = {cell.id for cell in known}
        cells = [{"id": c.id, "x": c.pos[0], "y": c.pos[1], "kind": c.kind,
                  "access": access(c), "label": c.label, "known": True,
                  **({"badge": c.badge, "stamp": c.stamp or c.badge} if c.badge else {}),
                  "core": c.core_id, "placeholder": c.core_placeholder,
                  "offline": bool(c.core_id and self.interlock.offline(c.core_id)),
                  "uplink": bool(c.uplink)} for c in known]
        for entry in cells:
            core = self.content.cores.get(entry["core"])
            if core:
                entry.update(owner="private" if core.owner_kind == "private" else core.owner, tier=core.tier)
                if core.owner_kind == "relay":
                    state = self.interlock.state.get("cores", {}).get(core.id, {})
                    entry["owner"] = state.get("owner_faction") or "neutral"
        labels = {c.id: c.label for c in known}
        edges = [{"a": c.id, "b": other, "kind": "hidden" if "hidden" in (access(c), access(self.sectors.cells[sector.id][other]))
                  else "gated" if "gated" in (access(c), access(self.sectors.cells[sector.id][other])) else "public"}
                 for c in known for other in c.neighbours if other in ids and c.id < other]
        for edge in edges:
            edge["label"] = labels[edge["a"]]+" / "+labels[edge["b"]]
        actor = self.sim.avatars[session.user_id].actor
        peers = []
        for other in self.presences.values():
            if (other.player_id == player.id or other.sector != presence.sector
                    or other.instance != presence.instance):
                continue
            crew = self.crew_of(player.id)
            if self.encounters.location(other) != self.encounters.location(presence) and not (crew and self.crew_of(other.player_id) == crew):
                continue
            peer = self.game.players[other.player_id]
            other_actor = self.combat.actor(peer)
            relation = self.combat.relation(actor, other_actor) if other_actor else "neutral"
            peers.append({"id": other.id, "cell": other.cell, "name": peer.name,
                          "role": "faction_"+(peer.faction or "freelance"), "relation": relation,
                          "marker_role": {"hostile": "player_hostile", "allied": "player_crew"}.get(relation, "player_neutral")})
        cell = self.sectors.cells[sector.id][presence.cell]
        zone = self.game.world.zones[actor.zone]
        # A runner sees one public inscription. Keep the whole sector's
        # print out of the protocol, including during a private core run.
        cable: dict[str, Any] = {}
        if (cell.cable and not presence.instance and cell.id in ids and access(cell) == "public"
                and not (cell.core_id and self.interlock.offline(cell.core_id))):
            cabinet = self.content.cores.get(cell.core_id)
            if not cabinet or cabinet.owner_kind != "private":
                picture = cell.cable_picture or (cabinet.seal if cabinet else "")
                cable = {"cable": cell.cable, "cable_picture": picture}
        if sector.gallery and not (presence.instance or presence.core or presence.descent):
            cable["gallery"] = sector.print_pair
        return {**cable, "title": sector.district.upper()+" / LATTICE", "sector": sector.id,
            "theme": sector.theme or sector.district,
            "layout_size": list(sector.layout_size), "cells": cells, "edges": edges,
            # UI 1: glyphs are registry data; V2 owns modern-tier selection.
            "edge_glyphs": {kind: [self.content.glyphs.glyphs[f"lattice-edge-{kind}-{axis}"]
                                   for axis in ("h", "v")] for kind in ("open", "gated", "hidden")},
            # Terminal UI 3 (#350 4a): cells by kind, core buildings and the dot field.
            "cell_glyphs": {gid: self.content.glyphs.glyphs[gid] for gid in LATTICE_CELL_GLYPHS},
            "presences": peers, "me": {"cell": presence.cell, "integrity": presence.integrity, "integrity_max": presence.integrity_max,
                "trace": presence.trace, "rig": [{"slot": i+1, "program": pid,
                    "name": self.content.programs[pid].name if pid in self.content.programs else "Empty", "cd": 0} for i, pid in enumerate(presence.rig)],
                **self.move_view(presence),
                "escape_ticks": max(0, presence.escape.until_tick-self.clock.now_tick()) if presence.escape else None,
                "interruptions": presence.escape.interruptions if presence.escape else 0,
                "body_hp": actor.health, "body_hp_max": actor.health_max,
                "hit_serial": actor.behaviour.get("hit_serial", 0), **self.sim.place_context(actor)},
            "room": None, "label": cell.label,
            "body_safety": zone.safety_at(actor.position), "body_zone": zone.template.meta.name,
            "hint": self.link_hint(session, presence)}

    def public_line(self, presence: Presence, body: dict[str, Any], core: str) -> list[str]:
        """Trace the posted local wire to a building or its district uplink.

        The far end is a printed destination. Never ask whether the remote
        building is online, occupied, discovered or accessible to this caller.
        Here, only follow visible, open, arrow-selectable contacts.
        """
        cabinet = self.content.cores.get(core)
        district = self.sectors.public_district.get(core)
        if (not district or not cabinet or cabinet.owner_kind == "private"
                or presence.instance or presence.descent or presence.destination
                or presence.escape or presence.link_failed):
            return []
        index = self.sectors.cells[presence.sector]
        visible = {c['id'] for c in body['cells'] if c.get('known') and c['id'] in index}
        live = {c['id'] for c in body['cells'] if c['id'] in visible and c.get('access') == 'public'
                and not (c.get('offline') or c.get('placeholder') or c.get('owner') == 'private'
                         or index[c['id']].requirement)}
        if presence.cell not in live:
            return []
        links = {(e['a'], e['b']) for e in body['edges'] if e['kind'] == 'public'}
        todo = deque([[presence.cell]])
        seen = {presence.cell}
        while todo:
            path = todo.popleft()
            cell = index[path[-1]]
            if cell.core_id == core:
                return path if len(path) > 1 else []  # At the door, JOB already says how to inspect.
            link = cell.uplink
            if (link and link.sector == district and not link.requirement and not cell.dialogue
                    and not cell.core_id and cell.kind != 'descent'):
                arrival = self.sectors.cells[district][link.cell]
                if access(arrival) == "public" and not arrival.requirement:
                    return path
            choices = {cid: index[cid].pos for cid in cell.neighbours if cid in visible}
            for cid, (x, y) in choices.items():
                if cid in seen or cid not in live:
                    continue
                if (cell.id, cid) not in links and (cid, cell.id) not in links:
                    continue
                dx, dy = x-cell.pos[0], y-cell.pos[1]
                if (dx and dy) or directional_neighbour(cell.pos, choices, (dx, dy)) != cid:
                    continue
                seen.add(cid)
                todo.append([*path, cid])
        return []
    def link_hint(self, session: Session, presence: Presence) -> str:
        jack = self.jack_key(session) + " jack out"
        if not presence.destination:
            keys = keymap_named(self.content.keymaps, session.keymap_id)
            use = ""
            if not presence.instance:
                choice = self.encounters.interaction(session, presence)
                if choice and choice.kind == "encounter":
                    use = resolve_keys("{interact} inspect  ", keys)
                elif not choice and (cell := self.sectors.cells[presence.sector][presence.cell]).uplink:
                    # Only the local plate. Some relays have no posted destination.
                    place = cell.label.removesuffix(" uplink")
                    action = " to "+place if place and place != cell.label else " uplink"
                    use = resolve_keys("{interact}", keys)+action+"  "
            return use+resolve_keys("{jack} jack out  {directions} links  {target_next} target  1-7 cast  R rig", keys)
        if self.public_link(presence):
            if arrow := presence.next_arrow:
                label = self.sectors.cells[presence.sector][arrow.cell].label
                return "Then " + label + "  Esc drops both  " + jack
            left = presence.move_until - self.clock.now_tick()
            when = "now" if left <= NEXT_ARROW_TICKS else f"in the last {NEXT_ARROW_TICKS / TICK_HZ:g} s"
            return "Tap a direction " + when + " for a public link  " + jack
        return "Esc cancels  " + jack

    def move_view(self, presence: Presence) -> dict[str, Any]:
        """#360 (owner-approved look 7361766491): a link or room move's
        countdown, where it goes and its whole length, for the caption, the
        travelling arrow and LINK. Display only. `move_to` is an id in the
        view's cells (a room in a core, a cell in this district), or None for
        a link into another district, which this view doesn't draw."""
        moving = presence.room_destination or presence.destination
        if not moving:
            return {"move_ticks": 0, "move_to": None, "move_total": 0}
        left = max(0, presence.move_until-self.clock.now_tick())
        if presence.room_destination:
            to = presence.room_destination
        else:
            to = presence.destination[1] if presence.destination[0] == presence.sector else None
        return {"move_ticks": left, "move_to": to, "move_total": max(left, presence.move_until-presence.move_started)}

    def tick(self, ctx: TickContext) -> None:
        for pid,presence in tuple(self.presences.items()):
            held = self.orphans.get(pid)
            session = held[0] if held else self.session(pid)
            if session:
                self.check_mobile_link(session,presence)
        for pid in tuple(self.presences):
            self.sync_player_modifiers(self.game.players[pid])
        self.encounters.advance(ctx.tick)
        for pid, presence in tuple(self.presences.items()):
            held = self.orphans.get(pid)
            session = held[0] if held else self.session(pid)
            if not session:
                continue
            actor = self.avatar(session).actor
            if actor.stance != "jacked" or not actor.zone:
                self.leave(session, transition=False)
                continue
            waiting_hit = self.combat.commerce.pending and self.encounters.pending_hit(pid)
            if presence.escape and not waiting_hit and presence.escape.advance(ctx.tick, self.encounters.hit_serial(presence)):
                self.leave(session)
                continue
            if held:
                continue  # Hazards/escape continue; no output to a dead transport.
            if presence.destination and ctx.tick >= presence.move_until:
                # Membership/event credentials may change during a traversal.
                target_sector, target_cell = presence.destination
                cell = self.sectors.cells[target_sector][target_cell]
                source = self.sectors.cells[presence.sector][presence.cell]
                requirements = [cell.requirement]
                if target_sector != presence.sector and source.uplink:
                    requirements.append(source.uplink.requirement)
                locked = access(cell) != "public" and self.sources.locked(self.game.players[pid].bbs_user_id, target_sector, self.clock.now_utc().timestamp())
                if locked or not (self.accepts(self.game.players[pid], presence, cell, requirements[0]) and
                        all(self.accepts(self.game.players[pid], presence, source, r) for r in requirements[1:])):
                    presence.next_arrow = None
                    presence.destination = None
                    self.log(session, "The link no longer accepts your credentials.", True)
                else:
                    self.notify(presence, self.game.players[pid].name+" leaves.", exclude=pid)
                    presence.arrive(ctx.tick)
                    self.encounters.trace(presence, 0, entered=True)
                    if pid not in self.presences:
                        continue
                    if presence.redline_move:
                        presence.integrity = max(0, presence.integrity-float(self.content.programs["prg_redline"].effect.params["integrity_per_move"]))
                        if presence.integrity <= 0:
                            self.encounters.force_out(presence)
                            continue
                    self.encounters.follow(presence)
                    session.subscribed = presence.sector
                    self.log(session, "You enter "+cell.label+".")
                    if note := self.cell_note(session, presence.sector, cell):
                        self.log(session, note)  # #316 G3: a copy left in the cell, once.
                    self.game.progression.record_discovery(pid, "cell", presence.sector+"/"+presence.cell)
                    self.sense_hidden(presence)
                    self.notify(presence, self.game.players[pid].name+" arrives.", exclude=pid)
                    if presence.next_arrow:
                        self.continue_link(session, presence, ctx.tick)
            body = self.view(session, presence)
            transition = self.transitions.get(session.id)
            if transition:
                age = ctx.tick-transition[1]
                if age < TRANSITION_FRAMES:
                    body["transition"] = {"direction": transition[0], "frame": age+1}
                else:
                    self.transitions.pop(session.id)
            if not self.social_overlay(session):
                self.sim.external_views[session.id] = self.encounters.view(session, presence, body)
        for sid, (kind, start) in tuple(self.transitions.items()):
            if kind != "out":
                continue
            if ctx.tick-start >= TRANSITION_FRAMES or sid not in self.game.sessions.active:
                self.transitions.pop(sid, None)

    def return_frame(self, session: Session, tick: int) -> int:
        """Only paint on a real street. No overlay with invented body
        readings between release and the caller's first usable view.
        """
        state = self.transitions.get(session.id)
        return tick-state[1]+1 if state and state[0] == "out" and 0 <= tick-state[1] < TRANSITION_FRAMES else 0

    def disconnect(self, session: Session) -> bool:
        presence = self.presences.get(session.player_id)
        avatar = self.avatar(session)
        if (presence and avatar and avatar.actor.stance == "jacked"
                and not self.public(presence) and not self.game.unread(presence.player_id)):
            self.orphans[presence.player_id] = session, avatar
            self.jack_out(session)
            return True
        self.leave(session, transition=False)
        self.transitions.pop(session.id, None)
        return False

    def shutdown(self) -> None:
        for pid in tuple(self.presences):
            held = self.orphans.get(pid)
            session = held[0] if held else self.session(pid)
            if session:
                self.leave(session, transition=False)

    def who(self) -> list[dict[str, str]]:
        return [{"player": self.game.players[p.player_id].name, "id": p.player_id,
                 "sector": p.sector, "cell": p.cell} for p in sorted(self.presences.values(), key=lambda p: (p.sector, p.cell, p.player_id))]

    def debug_reveal(self, player_id: str, sector: str, cell: str) -> dict[str, bool]:
        player = self.game.players.get(player_id)
        return {"ok": bool(player and self.reveal(player, sector, cell))}
