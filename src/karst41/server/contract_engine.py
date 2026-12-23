"""Game 9 adapter: consenting rosters and atomic contract transactions."""

from karst41.server.interaction import Interaction
from collections.abc import Callable, Iterator
from contextlib import nullcontext
from copy import deepcopy
from dataclasses import dataclass, field, replace
from math import ceil
from typing import Any, TYPE_CHECKING

from karst41.content.schema import ContractTemplate, DataSpec, Stage, StageTarget
from karst41.hints import keymap_named, resolve_keys
from karst41.server.clock import TICK_HZ
from karst41.server.contracts.engine import Fact, Instance, Offer, Participant, Payout, Progress, matches, target_record
from karst41.server.contracts.ledger import Ledger
from karst41.server.contracts.requirements import describe as describe_requirement
from karst41.server.contracts.transactions import join_state
from karst41.server.crews import PARTICIPATION_SECONDS
from karst41.server.inventory import Inventory
from karst41.server.items import ItemInstance, make_item
from karst41.server.lattice.programs import learn as learn_program
from karst41.server.loop import TickContext
from karst41.server.progression import Grant, award
from karst41.server import paced
from karst41.server.factions import apply_vector, relation
from karst41.server.protocol import Frame
from karst41.server.rules import character
from karst41.server.rules.combat import distance
from karst41.server.sessions import Session
from karst41.server.world.on_foot import desk_in_view

if TYPE_CHECKING:
    from karst41.server.dialogue_runtime import Dialogue

# #364 item 1: the presentation lead's chrome (7386705481), accepted in
# 7386837000. It sits between "Contract accepted. ..." and "Contract settled: ...".
COMPLETED = 'Contract complete. Turn it in to get paid.'


@dataclass
class Proposal:
    id: str
    creator: str
    offer: Offer
    roster: tuple[str, ...]
    approach: str = 'default'
    service: str = ''
    allocation: str = ''
    service_revision: int = 0
    consent: set[str] = field(default_factory=set)
    broker: str = ''


class Contracts:
    def __init__(self, progression: Any, state: dict[str, Any]) -> None:
        self.progression, self.game = progression, progression.game
        self.commerce, self.content, self.clock = progression.commerce, progression.content, progression.clock
        self.sim, self.world, self.lat = progression.sim, self.game.world, progression.lattice
        self.origin = self.game.sessions.origin
        self.state = Ledger(self.origin, self.content, state)
        self.state.expire(self.now())  # UTC reconciliation before caller attachment.
        self.last_tick = self.clock.now_tick()
        self.paced: dict[str, Session] = {}  # #316 G1: callers with a paced story beat running, by session id.
        self.acted_by: dict[str, str] = {}  # #316 G1: the player whose fact last changed each job.
        self.proposals: dict[str, Proposal] = {}
        self.proposal_serial = 0
        self.event_active: Callable[[str], bool] = lambda event: False  # S24 binds committed events.
        self.additional_offers: Callable[[str], tuple[Offer, ...]] = lambda handler: ()
        self.validate_offer: Callable[[Offer], None] = lambda offer: None
        self.prepare_accept: Callable[[Offer, Instance], None] = lambda offer, instance: None
        self.game.contracts = self
        self.game.combat.clearing_street = self.clearing_street
        from karst41.server.contracts.panels import Panels
        self.panels = Panels(self)
        from karst41.server.contracts.scenes import Scenes
        self.scenes = Scenes(self)
        from karst41.server.contracts.actions import Actions
        self.actions = Actions(self)
        # Core installs S27 after the owning action systems are constructed.
        self.dialogue: 'Dialogue | None' = None
        self.lat.encounters.contract_rows = self.actions.core_rows
        self.lat.encounters.start_contract_plant = self.actions.start_plant
        self.lat.encounters.finish_contract_plant = self.actions.finish_plant
        self.lat.encounters.needs_record = lambda presence: bool(self.actions.inspections(presence))
        self.lat.encounters.inspect_contract = self.actions.inspect_presence
        from karst41.server.contracts.effects import ServiceEffects
        self.effects = ServiceEffects(self)
        clinic_fee = self.progression.clinics.service_multiplier
        self.progression.clinics.service_multiplier = lambda player, vendor: min(
            clinic_fee(player, vendor), self.effects.fee(player, vendor))
        budget_factor = self.commerce.budget_multiplier
        self.commerce.budget_multiplier = lambda vendor, counter: budget_factor(vendor, counter)*self.effects.budget(vendor, counter)
        vendor_open = self.commerce.vendor_available
        self.commerce.vendor_available = lambda vendor, counter: vendor_open(vendor, counter) and self.effects.vendor_open(
            counter.partition(':')[0], vendor.id, counter.partition(':')[2])
        decorate = self.sim.crew_view
        def decorated(session: Session, body: dict[str, Any]) -> None:
            decorate(session, body)
            self.decorate(session, body)
        self.sim.crew_view = decorated
        lattice_view = self.lat.encounters.view
        def network_view(session: Session, presence: Any, body: dict[str, Any]) -> tuple[str, dict[str, Any]]:
            kind, document = lattice_view(session, presence, body)
            if kind == 'lattice':
                self.decorate(session, document)
                if self.dialogue:
                    self.dialogue.lines_on_map(session, presence, document)
                if ('objective' in document and not presence.instance and not presence.destination
                        and self.lat.encounters.needs_record(presence)):
                    document['survey_key'] = self.lat.encounters.keys(presence, "{interact}")
                    document['hint'] = self.lat.encounters.keys(presence,
                        "{interact} record  {jack} jack out  Arrows links  {target_next} target  1-7 cast  R rig")
            elif ((document.get('circuit') or {}).get('page') == 'room'
                  and isinstance(body.get('room'), dict) and not body.get('observation_label')):
                # Retain this reader's copy beside the files. A public
                # counterfoil costs no lift and opens no private source.
                if lines := self.exhibit(session.player_id, presence, body['room'].get('id')):
                    document['circuit']['exhibit'] = lines
            return kind, document
        self.lat.encounters.view = network_view
        self.board_tiles: list[tuple[str, str, tuple[int, int]]] | None = None  # #364: contract boards, for the turn-in route.
        self.lat.encounters.mission_of = self.mission_of
        permission = self.lat.interlock.permit
        self.lat.interlock.permit = lambda player, core, action: (
            permission(player, core, action) or self.control_permit(player, core, action))

    def interaction(self, session: Session, frame: Frame) -> Interaction | None:
        return (self.actions.interaction(session, frame)
                or self.dialogue and self.dialogue.interaction(session, frame)
                or self.panels.interaction(session, frame))

    def input(self, session: Session, frame: Frame, tick: int, *, interaction: Interaction | None = None) -> bool:
        return (self.actions.input(session, frame, tick, interaction=interaction)
                or self.dialogue is not None and self.dialogue.input(session, frame, tick, interaction=interaction)
                or self.panels.input(session, frame, tick, interaction=interaction))

    def now(self) -> float:
        return self.clock.now_utc().timestamp()

    def record(self) -> dict[str, Any]:
        if not self.commerce.pending:
            self.scenes.checkpoint()
        return self.state.record()

    def install(self, state: dict[str, Any]) -> None:
        participants = {p.player for instance in self.state.engine.instances.values() for p in instance.roster}
        self.state = Ledger(self.origin, self.content, state)
        participants |= {p.player for instance in self.state.engine.instances.values() for p in instance.roster}
        for pid in participants:
            self.game.touch(pid)  # #316 batch 3b: jobs, stages, completions and evidence are dialogue facts.
        for zone in {actor.zone for pid in participants if (actor := self.world.actors.get(pid)) and actor.zone}:
            self.world.zones[zone].revision += 1

    def exhibit(self, pid: str, presence: Any, room_id: str) -> list[str]:
        """Display a short counterfoil only to its reader and in its room.
        The archived text remains available from the reader's journal.
        """
        if not presence or presence.descent or not presence.core or presence.room != room_id:
            return []
        core = self.content.cores.get(presence.core)
        room = next((r for r in core.rooms if r.id == room_id), None) if core else None
        if not room or not room.exhibit:
            return []
        record = self.state.journal.get(pid, {}).get(room.exhibit)
        evidence = self.content.evidence.get(room.exhibit)
        if not record or not evidence or evidence.asset != record['asset']:
            return []
        place = record['location']
        if (place.get('core'), place.get('room')) != (core.id, room_id):
            return []
        asset = self.content.text.get(evidence.asset)
        return asset.body.split('\n\n', 1)[0].splitlines() if asset else []

    def decorate(self, session: Session, body: dict[str, Any]) -> None:
        if isinstance(body.get('room'), dict) and 'cells' in body and not body.get('observation_label'):
            pid = session.player_id
            if lines := self.exhibit(pid, self.lat.presences.get(pid), body['room'].get('id')):
                body['exhibit'] = lines
        if self.effects.patrols(session.player_id):
            body['published_patrol'] = True
        jobs = list(self.current_jobs(session.player_id))
        actor = self.world.actors.get(session.player_id)
        if jobs:
            presence = self.lat.presences.get(session.player_id)
            relevant = next(((job, progress) for job, progress in jobs if presence
                and any(presence.core and target.core == presence.core
                    or presence.descent and target.kind == 'silt_data' and target.sector == presence.sector
                    for target in progress.targets)), None)
            instance, progress = relevant or (next(((job, stage) for job, stage in jobs
                if any(target.zone == actor.zone for target in stage.targets)), jobs[0]) if actor else jobs[0])
            stage = progress.stage
            from karst41.server.npcs.templates import SUBDUE_SECONDS, SUBDUE_SHOCK
            restraint = stage.verb == 'clear' and stage.resolution == 'subdue'
            seconds = self.duration(session.player_id, stage)
            keymap = keymap_named(self.content.keymaps, session.keymap_id)
            cost = f'{SUBDUE_SHOCK} shock' if restraint else self.action_cost(stage, keymap)
            # #334: progress only for more than one target, seconds only when
            # non-zero (job guidance spec, #316 7245182632).
            count = len(progress.targets)
            body['objective'] = {'next_action': stage.label or stage.verb,
                'cost': (f'{seconds:g}s ' if seconds else '')+cost,
                'progress': f'{sum(progress.counts.values())}/{count}' if count > 1 else '',
                'target': stage.target.object or stage.target.npc or stage.target.data or stage.target.core or stage.target.zone,
                'retry': stage.retry}
            window = ''
            if stage.window_seconds and progress.started_at is not None:
                window = f'{max(0, ceil(progress.started_at+stage.window_seconds-self.now()))}s left'
                body['objective']['cost'] = window+' | '+body['objective']['cost']
                body['objective']['window'] = window
            if 'viewport' not in body and 'cells' in body and presence:
                link = stage.linked_control
                if link and not presence.descent and link.core == presence.core:
                    ctl = self.lat.interlock.controls.get((link.core, link.control))
                    if ctl:
                        cost = self.lat.interlock.control_cells(link.core, ctl)[-1]
                        body['objective']['cost'] = resolve_keys('{interact}', keymap)+'   '+cost
                mark = self.target_mark(progress, presence)
                if mark and not presence.core and not presence.descent:
                    # At a district jack the manual release is upstairs.
                    # Never send the control or room until inside. Only a
                    # disclosed entrance on this circuit can earn a mark
                    # for the alternative to a physical action.
                    entries = [c for c in body['cells'] if c.get('core') == mark['core']
                               and c.get('kind') == 'core_entrance' and c.get('known')]
                    if link:
                        if not entries:
                            mark = None
                        body['objective']['cost'] = '  '.join(filter(None, (window, mark and mark['core_label'])))
                    here = next((c for c in entries if c['id'] == presence.cell), None)
                    if here and not body.get('me', {}).get('move_ticks'):
                        key = resolve_keys('{interact}', keymap)
                        body['objective']['entrance'] = 'Offline' if here.get('offline') else key+' inspect'
                    if mark and (line := self.lat.public_line(presence, body, mark['core'])):
                        if len(line) > 1:
                            body['objective']['line'] = {'path': line}
                        elif not self.lat.encounters.interaction(session, presence):
                            body['objective']['line'] = {'path': line, 'key': resolve_keys('{interact}', keymap)}
                if mark:
                    body['objective']['target_mark'] = mark
            if 'viewport' in body:
                where = self.guide(instance, progress, actor, body)
                if stage.verb == 'escort' and (waiting := self.scenes.waiting(instance, progress)) is not None:
                    if not waiting:
                        dest = stage.destination
                        body['objective']['target'] = dest.object or dest.zone
                        name = self.panels.place(dest, short=True)
                        body['objective']['next_action'] = ('Wait by ' if where.beside else 'Walk to ')+name
                    elif len(waiting) < count:
                        body['objective']['next_action'] = f'Meet the rest ({len(waiting)} left)'
                if (stage.verb == 'fetch' and stage.completion == 'delivered'
                        and stage.target.zone and self.content.contracts[instance.template].signing):
                    if self.actions.empty_delivery(self.game.players[session.player_id], instance, stage):
                        if len(instance.roster) > 1:
                            place = self.content.zones[stage.target.zone].meta.name
                            body['objective']['next_action'] = f'Meet at {place} / Q shows pickup'
                    elif (need := self.actions.required(stage)) and (study := self.content.items[need].study):
                        body['objective']['inspect'] = study.turns[0][0]
                # The holder knows the slot. Its state is live information
                # only while the door is actually visible.
                if (where.beside and (release := self.actions.slot(actor, instance))
                        and not self.actions.near(actor, stage.target)):
                    door = self.world.zones[actor.zone].objects[release.target.object]
                    if door.spec.tile in actor.visible and not door.open:
                        stage = release
                        body['objective']['next_action'] = stage.label or stage.verb
                        body['objective']['cost'] = self.action_cost(stage, keymap)
                body['objective'].update(where.payload())
                body['objective']['approach'] = self.approach(session.player_id, stage, keymap) if where.beside else []
                body['objective']['compact_hint'] = True
                if not body.get('me', {}).get('channel'):
                    # The door builds the row from the objective; this is the
                    # plain fallback, and its Next group becomes Q jobs there.
                    action = body['objective']['next_action']
                    body['hint'] = (window+'  ' if window else '')+f"Next: {action}  Q jobs"
        elif done := list(self.turnin_jobs(session.player_id)):
            # Ruling #368 7396912409: a job with a text-named board here first, else the first.
            here = next((job for job in done if actor and self.turnin_boards(job, actor.zone)), done[0])
            self.turnin_objective(session, body, here, actor)
        if actor:
            for sid, node in self.state.services.nodes.items():
                template = self.content.services[sid]
                if template.zone == actor.zone:
                    deadline = node.allocation_expires if node.state == 'allocated' else node.fault_expires
                    left = max(0, ceil(deadline-self.now()))
                    status = node.allocation if node.state == 'allocated' else node.state
                    body['service'] = {'id': sid, 'name': template.name, 'state': node.state,
                        'allocation': node.allocation, 'expiry': left,
                        'summary': f'{template.name} {status}'+(f' {left}s' if node.state != 'normal' else ''),
                        'escape': template.safe_return}
                    break

    @staticmethod
    def first_needed(progress: Progress) -> int:
        """The first target this stage still needs: the Q card's choice, the
        zone mark's (#334) and the Lattice mark's (#350 4f). Each target's key
        is built once: `target_key` serializes the target."""
        from collections import Counter
        from karst41.server.contracts.engine import target_key
        keys = [target_key(t) for t in progress.targets]
        quota = Counter(keys)
        return next((i for i, key in enumerate(keys) if progress.counts.get(key, 0) < quota[key]), 0)

    def target_mark(self, progress: Progress, presence: Any) -> dict[str, Any] | None:
        """#350 4f (technical lead 7369041608): which core, room and data or
        control the Lattice marks, for the first target the stage still needs.
        Core rooms and controls only; `cell` and `silt_data` targets keep
        today's objective. The room and item are sent only while the caller
        is inside that core (not in its Silt), so a district view never
        carries a room id. `core_label` is the core's name, for the JOB row in
        the district (presentation lead 7369085052)."""
        if not progress.targets:
            return None
        target = progress.targets[self.first_needed(progress)]
        link = progress.stage.linked_control
        if link and not presence.descent and (not presence.core or presence.core == link.core):
            # The physical method is an alternative, not a second target.
            target = link
        core = self.content.cores.get(target.core or '')
        if target.kind not in ('core_room', 'core_control') or core is None:
            return None
        inside = presence.core == core.id and not presence.descent
        room = target.room if target.kind == 'core_room' else next(
            (r.id for r in core.rooms if any(c.id == target.control for c in r.controls)), None)
        item = target.data if target.kind == 'core_room' else target.control
        return {'core': core.id, 'core_label': core.name,
                'room': room if inside else None, 'item': item if inside and room else None}

    def guide(self, instance: Instance, progress: Progress, actor: Any, body: dict[str, Any]) -> Any:
        """#334: where the current target is and which way to go, for the
        first target this stage still needs (the Q card's choice)."""
        from karst41.server.guidance import Guide, guide
        index = self.first_needed(progress)
        target = progress.targets[index] if progress.targets else None
        if target is None or actor is None:
            return Guide()
        if target.kind == 'npc':
            waiting = self.scenes.waiting(instance, progress) if progress.stage.verb == 'escort' else None
            if waiting == ():
                target = progress.stage.destination
            else:
                # Quotas can repeat a drone at the same stop. Its first
                # unit may have left or arrived already. Only look at
                # actual bodies on this caller's screen.
                visible = {entry.get('id') for entry in body.get('actors', ())}
                candidates = waiting if waiting is not None else range(len(progress.targets))
                for i in candidates:
                    if progress.targets[i] != target:
                        continue
                    uid = self.scenes.unit(instance, progress, i)
                    if uid in visible and (person := self.world.actors.get(uid)) and person.zone:
                        return guide(self.world, actor, person.zone, person.position, person=True)
        # Rule 5 still applies when a street has a directory. Only a
        # *fixed* posted sign can be offered for an unseen person or
        # a way into the Lattice. It says nothing about who is there.
        job = self.content.contracts.get(instance.template)
        lead = (job.leads.get(progress.stage.id)
                if job and job.leads and target is not progress.stage.destination else None)
        # A named shortcut is already public on this job and in the
        # directory (content validation). Mark that counter even from
        # across the room. Never infer a live jack or an occupant.
        if lead and target.kind == 'core_room' and (alternate := lead.shortcuts.get(actor.zone)):
            desk = self.world.zones[actor.zone].objects[alternate].spec
            at = guide(self.world, actor, actor.zone, desk.tile)
            return replace(at, place=str(desk.params['name']))
        if lead and (look := self.content.looks.get(lead.zone)):
            sign = next(((x, y) for x, y, label, _ in look.ways if label == lead.sign), None)
            if sign:
                # A glimpse through the jamb from outside can disappear
                # on the very next step. Keep the public door until the
                # caller can see the posted desk from the threshold.
                counter = look.counters.get(lead.sign)
                if counter and counter == target.object and actor.zone == lead.zone:
                    desk = self.world.zones[actor.zone].objects.get(counter)
                    if desk and desk_in_view(actor, sign, desk.spec.tile):
                        sign = desk.spec.tile
                where = guide(self.world, actor, lead.zone, sign)
                return replace(where, place=lead.sign) if where.here else where
        if target.kind == 'npc':
            return guide(self.world, actor, target.zone, None)
        if (release := self.actions.release(instance)) and not self.actions.near(actor, target):
            target = release.target
        tile = target.tile
        if target.object and target.zone in self.world.zones:
            obj = self.world.zones[target.zone].objects.get(target.object)
            tile = obj.spec.tile if obj else None
        mark = tuple(tile) if tile else None
        if actor.zone == target.zone and mark:
            mark = self.threshold(actor, mark)
        return guide(self.world, actor, target.zone, mark)

    def threshold(self, actor: Any, tile: tuple[int, int]) -> tuple[int, int]:
        """A shop or work board may be inside the public entrance."""
        look = self.content.looks.get(actor.zone)
        if look and look.counters:
            objects = self.world.zones[actor.zone].objects
            for x, y, label, _ in look.ways:
                obj = objects.get(look.counters.get(label))
                if obj and obj.spec.tile == tile and not desk_in_view(actor, (x, y), tile):
                    return x, y
        return tile

    def approach(self, player: str, stage: Stage, keymap: Any = None) -> list[dict[str, Any]]:
        """#334: a stage's ways, shown beside its target (technical lead's
        ruling on #334; terminal UI 11). Keys and seconds come from the
        engine: E on a physical target, by hand, its seconds unjacked; J only
        with a linked control and a jack available where the caller stands
        (the Lattice's own terminal test: a fixed terminal in reach or a
        carried one, #336 7276013830), the flip's seconds. Labels come from
        `Stage.ways`, else "by hand" and "jack in". A way's cost is a real
        one only (shock); E with no seconds, no cost and no J to choose
        against isn't shown, so the row's own E key stays. The keys are
        the caller's (#348): `interact` and `jack` from their keymap, so
        under vi the J way reads Ctrl-O, as the row's jack group does."""
        from karst41.content.schema import PHYSICAL_TARGETS
        from karst41.server.interlock import FLIP_SECONDS
        from karst41.server.npcs.templates import SUBDUE_SHOCK
        ways: list[dict[str, Any]] = []
        keymap = keymap or keymap_named(self.content.keymaps, None)
        interact, jack_key = resolve_keys('{interact}', keymap), resolve_keys('{jack}', keymap)
        actor = self.world.actors.get(player)
        jack = bool(stage.linked_control and actor and actor.zone and self.lat.terminal(actor) is not None)
        if stage.target.kind in PHYSICAL_TARGETS:
            hand = self.duration(player, replace(stage, linked_control=None))
            shock = f'{SUBDUE_SHOCK} shock' if stage.verb == 'clear' and stage.resolution == 'subdue' else ''
            if hand or shock or jack:
                ways.append({'key': interact, 'label': stage.ways.get('E', 'by hand'), 'seconds': hand, 'cost': shock})
        if jack:
            ways.append({'key': jack_key, 'label': stage.ways.get('J', 'jack in'), 'seconds': FLIP_SECONDS, 'cost': ''})
        return ways

    def duration(self, player: str, stage: Stage) -> float:
        presence = self.lat.presences.get(player)
        if stage.verb == 'plant':
            from karst41.server.contracts.actions import PLANT_SECONDS
            return PLANT_SECONDS
        if stage.linked_control and presence and presence.core == stage.linked_control.core:
            from karst41.server.interlock import FLIP_SECONDS
            return FLIP_SECONDS
        if stage.verb == 'clear' and stage.resolution == 'subdue':
            from karst41.server.npcs.templates import SUBDUE_SECONDS
            return SUBDUE_SECONDS
        if stage.input == 'flip' and stage.target.kind == 'core_control':
            from karst41.server.interlock import FLIP_SECONDS
            return FLIP_SECONDS
        if stage.input == 'lift' and stage.target.kind in ('core_room', 'silt_data'):
            from karst41.server.lattice.encounters import LIFT_SECONDS
            ledger = self.content.programs['prg_ledger']
            multiplier = float(ledger.effect.params['lift_multiplier']) if presence and 'prg_ledger' in presence.rig else 1
            return LIFT_SECONDS*multiplier
        return stage.seconds

    def action_cost(self, stage: Stage, keymap: Any = None) -> str:
        """A stage's cost text; its `{action}` keys are the caller's (#348)."""
        cost = resolve_keys(stage.cost, keymap or keymap_named(self.content.keymaps, None))
        if stage.verb == 'plant' and stage.target.kind == 'core_room':
            from karst41.server.contracts.actions import PLANT_TRACE
            return f'{PLANT_TRACE} trace where applicable; '+cost
        return cost

    def log(self, pid: str, text: str, *, confirmation: bool = False, through: bool = False) -> None:
        """`through`: another player's proposal, which passes a running
        paced beat (#316 G1, `paced.through`)."""
        session = self.game.combat.session(pid)
        if session:
            with paced.through(session) if through else nullcontext():
                self.sim.log(session, text)
                self.commerce.toast(session, text, confirmation=confirmation)

    def participant(self, pid: str) -> Participant:
        player = self.game.players[pid]
        if pid in self.game.deleting:
            raise ValueError('That character is leaving the city.')
        return Participant(pid, player.bbs_user_id, player.grade, player.archetype)

    @staticmethod
    def obsolete(item: ItemInstance, draft: Ledger) -> bool:
        if item.mission is None:
            return False
        return Contracts.obsolete_mission(draft, item.owner, item.mission, item.mission_stage)

    @staticmethod
    def obsolete_mission(draft: Ledger, owner: str, mission: str, stage: str | None) -> bool:
        instance = draft.engine.instances.get(mission)
        if instance is None:
            return True
        return (instance.failure in ('expired', 'abandoned') or instance.state == 'turned_in'
            or owner in instance.withdrawn or bool(stage and stage not in {
                f'{p.stage.id}:{p.attempt}' for p in instance.stages[:instance.index+1]}))

    def clean_mission_data(self, draft: Ledger, patches: dict[str, Any],
                           identities: dict[str, Any]) -> set[str]:
        """Remove expired payloads and their source metadata in the same write."""
        removed: set[str] = set()
        for player in self.game.players.values():
            progress = deepcopy(player.progress)
            progress.update(deepcopy(patches.get(player.id, {}).get('progress', {})))
            records = progress.get('mission_sources', {})
            dead = {key: row for key, row in records.items()
                    if self.obsolete_mission(draft, player.id, row['mission'], row['mission_stage'])}
            if not dead:
                continue
            identity = deepcopy(identities.get(player.bbs_user_id, self.game.identity(player.bbs_user_id)))
            for key, row in dead.items():
                unit = row['unit']
                records.pop(key)
                progress.get('lattice_units', {}).pop(unit, None)
                if progress.get('lattice_receipts', {}).get(key) == unit:
                    progress['lattice_receipts'].pop(key)
                if identity.get('lattice_receipts', {}).get(key) == unit:
                    identity['lattice_receipts'].pop(key)
                for asset, recorded in tuple(progress.get('lattice_records', {}).items()):
                    if recorded == unit:
                        progress['lattice_records'].pop(asset)
                removed.add(key)
            patch = patches.setdefault(player.id, {}).setdefault('progress', {})
            for key in ('mission_sources', 'lattice_units', 'lattice_receipts', 'lattice_records'):
                if key in progress:
                    patch[key] = progress[key]
            identities[player.bbs_user_id] = identity
        return removed

    def write(self, draft: Ledger, patches: dict[str, dict[str, Any]] | None = None,
              identities: dict[str, dict[str, Any]] | None = None,
              items: dict[str, ItemInstance] | None = None, serial: int | None = None,
              callback: Callable[[bool], None] | None = None,
              linked_control: tuple[str, StageTarget] | None = None) -> None:
        staged = {'player_id': None, 'patch': {}, 'player_patches': deepcopy(patches or {}),
                  'identities': deepcopy(identities or {}), 'callback': callback or (lambda success: None)}
        self.finish_services(staged, draft)
        if linked_control:
            self.lat.interlock.join_manual_release(staged, *linked_control)
        patches, identities, callback = staged['player_patches'], staged['identities'], staged['callback']
        items = deepcopy(self.commerce.items if items is None else items)
        for key, item in tuple(items.items()):
            if item.mission is None:
                continue
            if not self.obsolete(item, draft):
                continue
            items.pop(key)
            if item.owner in self.game.players:
                patch = patches.setdefault(item.owner, {})
                carried = patch.get('inventory', self.game.players[item.owner].inventory)
                patch['inventory'] = [iid for iid in carried if iid != key]
        removed = self.clean_mission_data(draft, patches, identities)
        if removed:
            previous = callback
            def cleaned(success: bool) -> None:
                if success:
                    for key in removed:
                        self.lat.sources.sources.pop(key, None)
                    self.lat.sources.revision += 1
                if previous:
                    previous(success)
            callback = cleaned
        if not self.commerce.settle(None, {}, self.commerce.items if items is None else items,
                self.commerce.caches, self.commerce.serial if serial is None else serial,
                callback or (lambda success: None)):
            raise ValueError('The city is busy. Try again.')
        effect = self.commerce.outbox[-1]
        effect['player_patches'] = deepcopy(patches or {})
        effect['identities'] = deepcopy(identities or {})
        if 'interlock_state' in staged:
            effect['interlock_state'] = staged['interlock_state']
        if removed:
            def source_record() -> dict[str, Any]:
                lattice = self.lat.sources.record(self.clock.now_tick())
                for key in removed:
                    lattice['sources'].pop(key, None)
                return lattice
            effect['lattice_state'] = source_record
        self.announce_completions(effect)
        join_state(effect, draft.record(), self.install)

    def source_fact(self, effect: dict[str, Any], fact: Fact) -> tuple[str, ...]:
        """Source owners call this before their own write, never on commit."""
        draft = Ledger(self.origin, self.content, effect.get('contracts_state') or self.record())
        changed = self.observe(draft, fact)
        if changed:
            self.finish_services(effect, draft)
            self.announce_completions(effect)
            join_state(effect, draft.record(), self.install)
        return changed

    def observe(self, draft: Ledger, fact: Fact) -> tuple[str, ...]:
        """Count actual nearby guards; the ledger filters the frozen roster."""
        now, crews = self.clock.now_tick(), self.game.crews
        guarded = {pid for (source, pid), tick in crews.guarded_at.items()
                   if source == fact.actor and now-tick <= PARTICIPATION_SECONDS*TICK_HZ
                   and crews.nearby(source, pid)}
        verified = replace(fact, contributors=tuple(sorted({*fact.contributors, *guarded})))
        changed = draft.observe(verified, self.now())
        for iid in changed:  # #316 G1: who completed it, for the hand-over's speech and pace.
            self.acted_by[iid] = fact.actor
        return changed

    def finish_services(self, effect: dict[str, Any], draft: Ledger) -> None:
        """Join allocation, fixed worker rewards and source patches once.

        A final data lift may already award run XP. Apply the work-order
        award to that source's player/identity drafts, preserving both.
        """
        notifications = []
        for instance in draft.engine.instances.values():
            sid = instance.runtime.get('service')
            if not instance.service or instance.state != 'complete' or sid not in draft.services.nodes:
                continue
            node = draft.services.nodes[sid]
            if node.state != 'repairing':
                continue
            draft.services.complete(sid, instance, self.now())
            caller = next(p.player for p in instance.roster if p.player in instance.contributions
                          and p.player not in instance.withdrawn)
            payouts = draft.claim(instance.id, caller, self.now(), excluded=tuple(self.game.deleting))
            for payout in payouts:
                player = self.game.players[payout.player]
                primary = effect.get('player_id') == player.id
                patch = deepcopy(effect['patch'] if primary else effect.get('player_patches', {}).get(player.id, {}))
                recipient = deepcopy(player)
                actor = self.game.combat.actor(player)
                if actor:
                    recipient.health, recipient.stamina, recipient.shock = actor.health, actor.stamina, actor.shock
                for key, value in patch.items():
                    setattr(recipient, key, {**recipient.progress, **deepcopy(value)} if key == 'progress' else deepcopy(value))
                identity = deepcopy(effect.get('identity') if primary and effect.get('identity') is not None else
                    effect.get('identities', {}).get(player.bbs_user_id, self.game.identities[player.bbs_user_id]))
                result = award(recipient, identity, Grant('contract', payout.receipt, True,
                    scope='contract:'+instance.template, amount=payout.payment.xp), self.clock.now_utc(),
                    self.progression.modifiers(recipient))
                recipient.chits_hand += payout.payment.chits
                apply_vector(recipient, self.content.factions, payout.payment.standing, payout.payment.standing_mode)
                for key in ('xp', 'grade', 'attributes', 'health', 'legal_at', 'chits_hand', 'standing'):
                    if getattr(recipient, key) != getattr(player, key):
                        patch[key] = deepcopy(getattr(recipient, key))
                patch['progress'] = {key: value for key, value in recipient.progress.items()
                                     if key not in player.progress or player.progress[key] != value}
                if primary:
                    # settled_patch compares this primary progress against
                    # its original base; retain unchanged source keys too.
                    patch['progress'] = deepcopy(recipient.progress)
                    effect['patch'], effect['identity'] = patch, identity
                else:
                    effect.setdefault('player_patches', {})[player.id] = patch
                    effect.setdefault('identities', {})[player.bbs_user_id] = identity
                notifications.append((player, payout, result))
        if notifications:
            previous = effect.get('callback')
            def committed(success: bool) -> None:
                if previous:
                    previous(success)
                if success:
                    for player, payout, result in notifications:
                        self.game.factions.refresh(player)
                        self.progression.notify_reward(player, result)
                        self.log(player.id, f'Work order settled: {payout.payment.chits} chits, {payout.payment.xp} XP.')
            effect['callback'] = committed

    def current_jobs(self, player: str) -> Iterator[tuple[Instance, Progress]]:
        for instance in self.state.engine.instances.values():
            if (instance.state == 'active' and player in {p.player for p in instance.roster} - instance.withdrawn
                    and (instance.expires_at is None or self.now() < instance.expires_at)):
                yield instance, instance.stages[instance.index]

    def clearing_street(self, player: str, zone: str | None) -> bool:
        """Game 5.3. Check the signed address, never the positions of unseen units."""
        return any(
            not instance.runtime.get('event_plan') and progress.stage.verb == 'clear'
            and progress.stage.resolution == 'lethal'
            and any(t.kind == 'npc' and t.zone == zone for t in progress.targets)
            for instance, progress in self.current_jobs(player)
        )

    def turnin_jobs(self, player: str) -> Iterator[Instance]:
        """#364 item 1: completed jobs whose turn-in would pay `player`: the
        claim's own eligible set (`contracts/engine.py` `claim`: not a helper,
        a contributor, not withdrawn, not yet paid), before the deadline
        (review 7396851204, ruling #368 7396912409)."""
        engine = self.state.engine
        for instance in engine.instances.values():
            if instance.state != 'complete' or instance.expires_at is not None and self.now() >= instance.expires_at:
                continue
            participant = next((p for p in instance.roster if p.player == player), None)
            if (participant is not None and player in instance.contributions
                    and player not in instance.withdrawn | instance.paid and not engine.helper(instance, participant)):
                yield instance

    def turnin_objective(self, session: Session, body: dict[str, Any], instance: Instance, actor: Any) -> None:
        """#364 7386203692: a completed job keeps guiding until it is turned
        in. The row is the panel's own turn-in text. A zone view adds #334's
        route and marks to the turn-in board; the Lattice draws no mark."""
        text = self.panels.turn_in(instance)
        body['objective'] = {'next_action': text, 'cost': '', 'progress': '', 'target': '', 'retry': False}
        if 'viewport' in body:
            body['objective'].update(self.turnin_guide(instance, actor).payload())
            body['objective']['approach'] = []
            body['objective']['compact_hint'] = True
            if not body.get('me', {}).get('channel'):
                body['hint'] = f'Next: {text}  Q jobs'

    def turnin_guide(self, instance: Instance, actor: Any) -> Any:
        """#364 (the engineer's proposal, accepted on #364; rule 1 follows the
        text, 7395432426): only boards in places the turn-in text names, the
        Tin Halo's or the giver's own for an ordinary job, the giver's own only
        for a story or service job (`takes_turnin` still decides the counter).
        For ordinary work, the route chooses in order.
        (1) The nearest such board in the holder's zone; (2) else the zone of
        the first place the text names, with no tile; (3) else no route, the
        text row only."""
        from karst41.server.guidance import Guide, guide
        if actor is None or not actor.zone:
            return Guide()
        # A signed commission takes you to the giver, where the next
        # paper can be issued. The public board can still settle it.
        job = self.content.contracts.get(instance.template)
        if job and (signing := job.signing):
            zone = self.world.zones.get(signing.zone)
            desk = zone.objects.get(signing.desk) if zone else None
            if desk and desk.spec.params.get('contract_handler') == instance.giver:
                return guide(self.world, actor, signing.zone, desk.spec.tile)
        here = self.turnin_boards(instance, actor.zone)
        if here:
            x, y = actor.position
            tile = min(here, key=lambda tile: max(abs(tile[0]-x), abs(tile[1]-y)))
            return guide(self.world, actor, actor.zone, self.threshold(actor, tile))
        first = self.turnin_named(instance)[0]
        zone = next((zid for zid, handler, _ in self.contract_boards() if handler == first), None)
        return guide(self.world, actor, zone, None) if zone else Guide()

    def turnin_named(self, instance: Instance) -> tuple[str, ...]:
        """The handlers whose boards the turn-in text names, in its order."""
        if instance.story or instance.service:
            return (instance.giver,)
        job = self.content.contracts.get(getattr(instance, 'template', ''))
        if job and job.post_route and instance.giver != 'vesper':
            if any(handler == instance.giver for _, handler, _ in self.contract_boards()):
                return instance.giver, 'vesper'
            return ('vesper',)
        return 'vesper', instance.giver

    def contract_boards(self) -> list[tuple[str, str, tuple[int, int]]]:
        """(zone, handler, tile) of every contract board: authored objects, listed once."""
        if self.board_tiles is None:
            self.board_tiles = [(zid, obj.spec.params['contract_handler'], tuple(obj.spec.tile))
                                for zid, zone in self.world.zones.items() for obj in zone.objects.values()
                                if obj.spec.params.get('contract_handler')]
        return self.board_tiles

    def turnin_boards(self, instance: Instance, zone: str | None) -> list[tuple[int, int]]:
        """Tiles of the text-named boards in `zone` that take this job at the counter."""
        from karst41.server.contracts.panels import takes_turnin
        named = self.turnin_named(instance)
        return [tile for zid, handler, tile in self.contract_boards()
                if zid == zone and handler in named and takes_turnin(handler, instance)]

    def uncredited(self, instance: Instance) -> Iterator[str]:
        """Quietly tell a first-time worker why that line is blank.
        A paid helper, a withdrawn worker or someone else's client must
        never be invited to retake a job on this worker's account.
        """
        if len(instance.roster) < 2:
            return
        template = self.content.contracts[instance.template]
        if not (template.signing or template.post_route):
            return
        if instance.expires_at is not None and self.now() >= instance.expires_at:
            return
        blocked = instance.contributions | instance.withdrawn | instance.paid
        for worker in instance.roster:
            if (worker.player not in blocked and worker.player not in self.game.deleting
                    and not self.state.engine.helper(instance, worker)):
                yield worker.player

    def announce_completions(self, effect: dict[str, Any]) -> None:
        """#364 item 1: "Contract complete. Turn it in to get paid." once per job,
        at the commit that completes it, after the commit's own lines (so after
        "Objective recorded."), to each participant who can still turn it in.
        Wrapped once per effect, before `join_state` so that stays the writer
        (#338's snapshot): the job states are taken now, while nothing else can
        commit, and compared after the install, so every path that completes
        a job is covered once."""
        if effect.get('_completions_joined'):
            return
        effect['_completions_joined'] = True
        before = {iid: (job.state, job.index, sum(job.stages[job.index].counts.values())
                        if job.state == 'active' and 0 <= job.index < len(job.stages) else 0)
                  for iid, job in self.state.engine.instances.items()}
        previous = effect.get('callback')

        def committed(success: bool) -> None:
            pacing: dict[str, Session] = {}  # Bound first: `finally` ends a partial capture (#381).
            try:
                if success:
                    self.completion_lines(before, pacing)  # #316 G1: before every notice.
                if previous:
                    previous(success)
                if not success:
                    return
                for instance in self.state.engine.instances.values():
                    if instance.state == 'complete' and before.get(instance.id, (None, 0, 0))[0] not in (None, 'complete'):
                        for pid in sorted({p.player for p in instance.roster}):
                            if any(job is instance for job in self.turnin_jobs(pid)):
                                self.log(pid, COMPLETED, confirmation=True)
                        for pid in self.uncredited(instance):
                            self.log(pid, 'Crew finished. No step credited to you. Q shows the job.')
            finally:
                for session in pacing.values():  # The commit's own lines become the paced beats.
                    paced.end_capture(session, self.clock.now_tick())
                self.paced.update(pacing)
        effect['callback'] = committed

    def report(self, job: Instance, actor: str, words: str, *, only: str = '') -> None:
        """A committed change to the signed work, never a worker's position,
        inventory or words overheard. Leave the other caller's keys alone.
        """
        for worker in job.roster:
            pid = worker.player
            if pid == actor or pid in job.withdrawn or pid in self.game.deleting or (only and only != pid):
                continue
            if session := self.game.combat.session(pid):
                session.emit('Crew report: '+words, kind='place', channel='zone', role='chan_zone',
                             at=self.clock.now_utc().isoformat(), receipt=True)

    def completion_lines(self, before: dict[str, tuple[str, int, int]], pacing: dict[str, Session]) -> None:
        """#316 G1: each stage this commit completed logs its `receipt_line` to
        every participant. Its `speech` (as its NPC) goes only to the player
        who completed it, before the receipt, and paces what follows for that
        player alone; a crewmate elsewhere gets the receipt at once, unpaced
        (technical lead, #379).
        Called before the commit's own notices ("Objective recorded.",
        "Contract complete..."), so those always follow the receipt
        (creative lead, via the technical lead). For the player who
        completed it, what follows the stage's first line (its speech, else
        its receipt) is paced (`karst41.server.paced`, route (b)
        7448590369, all three night jobs since 7449410716): fills `pacing`
        with the callers whose pace is capturing, by session id, as each
        begins, so a raise part-way still ends their capture (#381).
        A pace still releasing an earlier beat for the player who completed
        the stage is flushed first, as for a reply to their own key
        (`paced.intercept`): this commit is the reply to their key, one
        commit late (#381, technical lead's ruling B). Crewmates keep theirs."""
        for instance in self.state.engine.instances.values():
            state, index, already = before.get(instance.id, (None, 0, 0))
            if state != 'active' or instance.state not in ('active', 'complete'):
                continue
            done = instance.stages[index:] if instance.state == 'complete' else instance.stages[index:instance.index]
            actor = self.acted_by.pop(instance.id, None)
            if not done and instance.index == index and 0 <= index < len(instance.stages) and actor:
                # A partial receipt is for the caller who did it. Never
                # pace a fight. A refused write, reset or duplicate fact
                # cannot advance this count. The final line still uses
                # the ordinary completion receipt.
                template = self.content.contracts.get(instance.template)
                progress = instance.stages[index]
                lines = template.tallies.get(progress.stage.id, ()) if template else ()
                count = sum(progress.counts.values())
                if (already < count <= len(lines) and len(lines) + 1 == len(progress.targets)
                        and actor not in instance.withdrawn and (session := self.game.combat.session(actor))):
                    session.emit(lines[count - 1], kind='place', channel='zone', role='chan_zone',
                                 at=self.clock.now_utc().isoformat(), receipt=True)
            for progress in done:
                stage = progress.stage
                if (actor and len(instance.roster) > 1 and not stage.receipt_line
                        and stage.completion == 'carried' and stage.target.item
                        and self.content.contracts[instance.template].signing):
                    item = self.content.items[stage.target.item]
                    self.report(instance, actor, item.name+' is out. Guard the carrier or take another copy.')
                if not stage.speech and not stage.receipt_line:
                    continue
                for pid in sorted({p.player for p in instance.roster} - instance.withdrawn):
                    session = self.game.combat.session(pid)
                    if session is None:
                        continue
                    if pid == actor and session.pace is not None and not session.pace.capturing:
                        paced.flush(session)  # #381: the earlier beats at once, in order; then this one paces.
                    if stage.speech and stage.speech_by and pid == actor:
                        self.speak_for(session, pid, stage.speech_by, stage.speech)
                        if self.dialogue is not None and pid in self.game.players:
                            self.dialogue.hear(self.game.players[pid], stage.speech_by, stage.speech)
                        paced.begin(session, stage.speech)
                        pacing[session.id] = session
                    if stage.receipt_line:  # Terminal UI 2.5: a place line, marked as a receipt.
                        line = stage.receipt_line
                        if actor and pid != actor:
                            # Credit the crew without naming a caller or
                            # suggesting a sound or sight in this room.
                            line = 'Crew report: ' + line
                        session.emit(line, kind='place', channel='zone', role='chan_zone',
                                     at=self.clock.now_utc().isoformat(), receipt=True)
                        if pid == actor and session.pace is None:
                            # No speech: the receipt is the lead, and the commit's
                            # notices follow it by its reading time (technical lead,
                            # #379, after the presentation lead's 7449410716).
                            paced.begin(session, stage.receipt_line)
                            pacing[session.id] = session

    def speak_for(self, session: Session, pid: str, template: str, text: str) -> None:
        """`text` as the speech of the nearest `template` body beside the
        caller (named as this caller may know it), else under the template's
        name."""
        player = self.game.players.get(pid)
        me = self.game.combat.actor(player) if player else None
        zone = self.world.zones.get(me.zone) if me is not None and me.zone else None
        bodies = sorted((a for a in zone.actors.values() if a.behaviour.get('template') == template),
                        key=lambda a: (distance(me.position, a.position), a.id)) if zone else []
        if bodies:
            self.sim.speak(session, bodies[0], text)
            return
        name = self.content.npcs[template].name
        session.emit(f'{name}: {text}', kind='speech', channel='zone', role='chan_zone',
                     at=self.clock.now_utc().isoformat(), speaker=name, speaker_role='service')

    def mission_data(self, instance: Instance, target: StageTarget) -> DataSpec | None:
        if target.kind == 'core_room':
            core = self.content.cores.get(target.core)
            return next((data for room in core.rooms if room.id == target.room
                         for data in room.data if data.id == target.data), None) if core else None
        if target.kind == 'silt_data':
            return next((data for data in self.content.contracts[instance.template].mission_data
                         if data.id == target.data), None)
        return None

    def mission_of(self, player: str, data: str) -> str | None:
        presence = self.lat.presences.get(player)
        if not presence:
            return None
        for instance, current in self.current_jobs(player):
            candidates = [current]
            need = self.actions.required(current.stage)
            if need:
                candidates += [old for old in instance.stages[:instance.index]
                    if old.stage.input == 'lift' and any(
                        (record := self.mission_data(instance, target)) and record.scope == 'mission'
                        and record.kind == 'item' and record.asset == need for target in old.targets)]
            for progress in candidates:
                if any(target.data == data and (
                        target.kind == 'core_room' and not presence.descent
                        and target.core == presence.core and target.room == presence.room
                        or target.kind == 'silt_data' and presence.descent
                        and target.sector == presence.sector
                        and target.band == self.content.silt.bands[presence.depth].id)
                        for target in progress.targets):
                    return f'{instance.id}:{progress.stage.id}:{progress.attempt}'
        return None

    def control_permit(self, player: str, core: str, control: str) -> bool:
        if self.effects.permits(player, core, control):
            return True
        if self.state.permits_target(player, 'maintenance_credential',
                StageTarget('core_control', core=core, control=control), self.now()):
            return True
        for instance, progress in self.current_jobs(player):
            targets = [*progress.targets]
            if progress.stage.linked_control:
                targets.append(progress.stage.linked_control)
            # If a hatch shuts while the shelf is still commissioned,
            # either route may repeat just that benign release.
            if ((release := self.actions.release(instance)) and release.linked_control
                    and not self.world.zones[release.target.zone].objects[release.target.object].open):
                targets.append(release.linked_control)
            need = self.actions.required(progress.stage)
            if need and not self.actions.carried(self.game.players[player], instance.id, need):
                # Earlier benign manual-release controls may reopen the
                # supply route. Other completed controls grant no lease.
                targets += [old.stage.linked_control for old in instance.stages[:instance.index]
                            if old.stage.linked_control]
            if any(t.kind == 'core_control' and (t.core, t.control) == (core, control) for t in targets):
                return True
        return False

    def network_fact(self, effect: dict[str, Any], player: str, target: StageTarget,
                     completion: str, receipt: str) -> tuple[str, ...]:
        for instance, progress in self.current_jobs(player):
            linked = progress.stage.linked_control
            actual = progress.stage.target if linked and matches(linked, target) else target
            if progress.stage.completion == completion and any(matches(t, actual) for t in progress.targets):
                return self.source_fact(effect, Fact(player, progress.stage.verb, completion, actual,
                    receipt, receipt, instance=instance.id, stage=progress.stage.id, attempt=progress.attempt))
        return ()

    def lifted(self, effect: dict[str, Any], presence: Any, data: Any, unit: str) -> None:
        target = (StageTarget('silt_data', sector=presence.sector,
            band=self.content.silt.bands[presence.depth].id, data=data.id) if presence.descent else
            StageTarget('core_room', core=presence.core, room=presence.room, data=data.id))
        self.network_fact(effect, presence.player_id, target, 'lifted', unit)
        if data.kind == 'evidence' and data.asset in self.content.evidence:
            draft = Ledger(self.origin, self.content, effect.get('contracts_state') or self.record())
            if draft.acquire(presence.player_id, self.content.evidence[data.asset], target, self.now(), season=self.lat.season):
                join_state(effect, draft.record(), self.install)

    def entered(self, presence: Any) -> None:
        if not presence.core or not presence.room:
            return
        target = StageTarget('core_room', core=presence.core, room=presence.room)
        facts = [Fact(presence.player_id, progress.stage.verb, 'entered', target,
            f'{target.core}:{target.room}', f'{instance.id}:{progress.stage.id}:{progress.attempt}:entered:{target.room}',
            instance=instance.id, stage=progress.stage.id, attempt=progress.attempt)
            for instance, progress in self.current_jobs(presence.player_id)
            if progress.stage.completion == 'entered' and any(matches(t, target) for t in progress.targets)]
        if not facts:
            return
        def propose() -> None:
            # No write for ordinary exploration without a matching objective.
            draft = self.state.fork()
            changed = False
            for fact in facts:
                changed = bool(self.observe(draft, fact)) or changed
            if changed:
                self.write(draft)
        self.commerce.enqueue_system(propose)

    def npc_fact(self, effect: dict[str, Any], source: Any, actor: Any, resolution: str) -> tuple[str, ...]:
        iid = actor.behaviour.get('mission')
        if iid not in self.state.engine.instances or not actor.behaviour.get('contract_target'):
            return ()
        player = self.progression.controller(source)
        target = target_record(actor.behaviour['contract_target'])
        escort = bool(actor.behaviour.get('willing'))
        fact = Fact(player.id if player else source.id, 'escort' if escort else 'clear',
            'arrived' if escort else 'subdued' if resolution == 'subdue' else 'defeated',
            target, actor.id, actor.id+':'+resolution, instance=iid,
            stage=str(actor.behaviour.get('contract_stage', '')),
            attempt=int(actor.behaviour.get('contract_attempt', 0)), resolution=resolution,
            failure='The willing escort was lost.' if escort else '')
        return self.source_fact(effect, fact)

    def subdued(self, source: Any, actor: Any) -> None:
        def propose() -> None:
            if actor.zone is None or source.zone != actor.zone or not self.game.combat.legal(source, actor):
                return
            def committed(success: bool) -> None:
                if success:
                    actor.behaviour['resolution'] = 'subdued'
                    actor.stance = 'restrained'
                    self.world.leave(actor)
            self.commerce.settle(None, {}, self.commerce.items, self.commerce.caches,
                                 self.commerce.serial, committed)
            self.npc_fact(self.commerce.outbox[-1], source, actor, 'subdue')
        self.commerce.enqueue_system(propose)

    def offer(self, oid: str, player: str, handler: str) -> Offer:
        for offered in self.offers(handler):
            if offered.id == oid:
                return offered
        if oid in self.state.engine.templates and self.state.engine.templates[oid].story:
            job = self.state.engine.templates[oid]
            if job.giver == handler or handler == 'vesper' and not job.service:
                return self.state.engine.story_offer(oid, player)
        raise ValueError('That offer changed. Read the current board.')

    def offers(self, handler: str) -> tuple[Offer, ...]:
        return (*self.state.engine.board(handler, self.now()), *self.additional_offers(handler))

    def requirements(self, pid: str, template: ContractTemplate, *, broker: bool = False) -> tuple[str, ...]:
        """Read current authoritative facts before a proposal and its start."""
        player = self.game.players[pid]
        if self.state.engine.helper_for(template, pid):
            return ()  # A previously paid helper need not grind entry standing again.
        # Game 9.1 / 7.2: Vesper bypasses a hostile handler, not earned standing.
        hostile_referral = (broker and template.story and not template.service
                            and relation(self.content.factions, player.faction, template.giver) == 'H')
        missing = []
        if player.grade < template.min_grade:
            missing.append('grade_at_least '+str(template.min_grade))
        if template.season is not None and self.lat.season < template.season:
            missing.append('season_available '+str(template.season))
        carried = {self.commerce.items[iid].template for iid in player.inventory
                   if iid in self.commerce.items and self.commerce.items[iid].owner == pid}
        assigned = {job.template for job in self.state.engine.instances.values()
                    if job.state in ('active', 'complete', 'failed') and job.failure != 'expired'
                    and pid in {p.player for p in job.roster}-job.withdrawn}
        for condition in template.unlock_conditions:
            name, *args = condition.split()
            if name == 'grade_at_least': ready = player.grade >= int(args[0])
            elif name == 'grade_below': ready = player.grade < int(args[0])
            elif name == 'standing_at_least':
                ready = (hostile_referral and args[0] == template.giver
                         or player.standing.get(args[0], 0) >= int(args[1]))
            elif name == 'standing_below': ready = player.standing.get(args[0], 0) < int(args[1])
            elif name == 'member_of': ready = player.faction == args[0]
            elif name == 'not_member_of': ready = player.faction != args[0]
            elif name == 'archetype': ready = player.archetype == args[0]
            elif name == 'has_item': ready = args[0] in carried
            elif name == 'has_evidence': ready = args[0] in self.state.journal.get(pid, {})
            elif name == 'completed_contract': ready = args[0] in self.state.engine.completed.get(pid, set())
            elif name == 'receipt':
                ready = any((done := self.content.contracts.get(tid)) and done.branch_group == args[0]
                            for tid in self.state.engine.completed.get(pid, set()))
            elif name == 'has_contract': ready = args[0] in assigned
            elif name == 'service_state':
                node = self.state.services.nodes.get(args[0])
                ready = bool(node and node.state == args[1])
            elif name == 'event_active': ready = self.event_active(args[0])
            elif name == 'legal': ready = player.legal_at is not None
            elif name == 'not_legal': ready = player.legal_at is None
            elif name in ('signatory', 'not_signatory'):
                ready = character.signatory(player.grade, player.legal_at) == (name == 'signatory')
            else: ready = False  # Dialogue/season facts arrive with their owning slices.
            if not ready:
                missing.append(condition)
        return tuple(missing)

    def check_requirements(self, roster: tuple[str, ...], template: ContractTemplate, *, broker: bool = False) -> None:
        for pid in roster:
            missing = self.requirements(pid, template, broker=broker)
            if missing:
                raise ValueError(self.game.players[pid].name+' requires: '+
                    ', '.join(describe_requirement(condition, self.content) for condition in missing)+'.')

    def check_broker(self, player: str, template: ContractTemplate, broker: str) -> None:
        if not broker:
            return
        session = self.game.combat.session(player)
        if (broker != 'vesper' or not template.story or template.service or not session
                or self.panels.station(session, 'vesper') != 'vesper'):
            raise ValueError('A neutral story referral requires the Tin Halo broker.')

    def propose(self, player: str, offer: Offer, roster: tuple[str, ...],
                approach: str = 'default', *, broker: str = '') -> Proposal:
        if not roster or roster[0] != player:
            raise ValueError('The proposer must join the listed roster.')
        crew = self.game.crews.registry.crew_of(player)
        if len(roster) > 1 and (not crew or not set(roster) <= set(crew.members)):
            raise ValueError('Choose participants from your current crew.')
        for pid in roster:
            if not self.game.combat.session(pid):
                raise ValueError('Every proposed participant must be online.')
        # Validate terms without consuming slots, branches, supplies or receipts.
        template = self.state.engine.templates[offer.template]
        self.check_broker(player, template, broker)
        self.check_requirements(roster, template, broker=bool(broker))
        self.validate_offer(offer)
        self.state.engine.fork().accept(offer, tuple(self.participant(pid) for pid in roster), self.now(), approach)
        self.proposal_serial += 1
        proposal = Proposal(f'{self.origin}:proposal:{self.proposal_serial}', player, offer, roster, approach,
                            broker=broker)
        self.proposals[proposal.id] = proposal
        return proposal

    def propose_service(self, player: str, sid: str, allocation: str,
                        roster: tuple[str, ...]) -> Proposal:
        node = self.state.services.nodes[sid]
        if node.state != 'fault' or self.now() >= node.fault_expires:
            raise ValueError('That service has no open fault. Read its current state.')
        template = self.content.services[sid]
        if allocation not in {a.id for a in template.allocations}:
            raise ValueError('Choose a listed service allocation.')
        offer = self.state.engine.offer(self.content.contracts[template.contract],
            f'{self.origin}:service-preview:{sid}:{node.generation}:{node.revision}', node.fault_expires)
        proposal = self.propose(player, offer, roster)
        proposal.service, proposal.allocation, proposal.service_revision = sid, allocation, node.revision
        return proposal

    def queue_user(self, player: str, action: Callable[[], None]) -> None:
        def execute() -> None:
            if player not in self.game.players or player in self.game.deleting:
                return
            try:
                action()
            except (ValueError, KeyError) as exc:
                self.log(player, str(exc) if isinstance(exc, ValueError) else 'That contract changed. Read its current card.')
        self.commerce.enqueue_player(execute)

    def withdraw(self, draft: Ledger, iid: str, player: str) -> None:
        instance = draft.engine.instances[iid]
        draft.engine.withdraw(iid, player)
        if instance.service:
            draft.services.withdraw(instance.runtime['service'], instance.offer, player)

    def retry(self, draft: Ledger, iid: str, player: str) -> None:
        instance = draft.engine.instances[iid]
        if instance.service:
            if player in instance.withdrawn:
                raise ValueError('Work-order withdrawal is final for this reservation. Read the current board.')
            node = draft.services.nodes[instance.runtime['service']]
            if node.state != 'repairing' or node.order != instance.offer:
                raise ValueError('That reservation ended. Read the current work order.')
        draft.engine.retry(iid, player, self.now())

    def consent(self, proposal: str, player: str) -> None:
        offered = self.proposals[proposal]
        if player not in offered.roster or not self.game.combat.session(player):
            raise ValueError('That proposal is not yours.')
        if offered.offer.until is not None and self.now() >= offered.offer.until:
            raise ValueError('That proposal expired. Read the current board.')
        offered.consent.add(player)

    def start(self, proposal: str, player: str) -> None:
        if self.commerce.pending:
            self.queue_user(player, lambda: self.start(proposal, player)
                if proposal in self.proposals else None)
            return
        offered = self.proposals[proposal]
        if offered.creator != player or set(offered.roster) != offered.consent:
            raise ValueError('Every listed participant must accept these terms.')
        if any(not self.game.combat.session(pid) for pid in offered.roster):
            raise ValueError('A participant left before the roster froze.')
        crew = self.game.crews.registry.crew_of(player)
        if len(offered.roster) > 1 and (not crew or not set(offered.roster) <= set(crew.members)):
            raise ValueError('The proposed crew changed. Offer the job again.')
        draft = self.state.fork()
        offer = offered.offer
        template = self.state.engine.templates[offer.template]
        self.check_broker(player, template, offered.broker)
        self.check_requirements(offered.roster, template, broker=bool(offered.broker))
        self.validate_offer(offer)
        if offered.service:
            node = draft.services.reserve(offered.service, offered.allocation, offered.roster,
                                          self.now(), offered.service_revision)
            offer = draft.engine.offer(self.content.contracts[offer.template], node.order, node.reserved_until)
        instance = draft.engine.accept(offer, tuple(self.participant(pid) for pid in offered.roster),
                                       self.now(), offered.approach)
        self.prepare_accept(offer, instance)
        if offered.broker:
            instance.runtime['broker'] = offered.broker
        if instance.season is None:
            instance.season = self.lat.season
        if offered.service:
            instance.runtime['service'] = offered.service
        def committed(success: bool) -> None:
            if success:
                self.proposals.pop(proposal, None)
                for pid in offered.roster:
                    self.log(pid, 'Contract accepted. Nobody can join it now.', confirmation=True)
        self.write(draft, callback=committed)

    def reward(self, draft: Ledger, iid: str, payouts: tuple[Payout, ...]) -> tuple[dict[str, Any], dict[str, Any], dict[str, ItemInstance], int]:
        patches, identities = {}, {}
        items, serial = deepcopy(self.commerce.items), self.commerce.serial
        instance = draft.engine.instances[iid]
        for payout in payouts:
            player = self.game.players[payout.player]
            patch, identity, _ = self.progression.reward_patch(player,
                Grant('contract', payout.receipt, True, scope='contract:'+instance.template,
                      amount=payout.payment.xp))
            patch['chits_hand'] = player.chits_hand + payout.payment.chits
            patch.update(self.game.factions.standing_patch(player, payout.payment.standing,
                                                          payout.payment.standing_mode))
            recipient = deepcopy(player)
            for key, value in patch.items():
                setattr(recipient, key, deepcopy(value))
            for pid in payout.payment.programs:
                learn_program(self.content.programs[pid], recipient.progress, recipient.archetype,
                              recipient.standing, self.lat.season, allow_known=True)
            inventory = Inventory(items, self.content.items, self.progression.modifiers(recipient).secured_slots)
            for tid in payout.payment.items:
                serial += 1
                inventory.add(recipient, make_item(f'{self.origin}:item:{serial}', self.content.items[tid],
                                                  player.id, self.clock.now_utc().isoformat()))
            # A story pays this worker once. Remember only the line the
            # giver wrote then. A later conversation cannot rewrite a slip.
            for line in self.content.contracts[instance.template].personal_lines:
                replies = player.progress.get('told', {}).get(line.speaker, ())
                if any(ref in replies for ref in line.replies):
                    recipient.progress.setdefault('pay_lines', {})[instance.template] = line.id
                    break
            patch['inventory'] = list(recipient.inventory)
            patch['progress'] = {key: value for key, value in recipient.progress.items()
                                 if key not in player.progress or player.progress[key] != value}
            patches[player.id], identities[player.bbs_user_id] = patch, identity
        return patches, identities, items, serial

    def closed_without_pay(self, iid: str) -> None:
        job = self.state.engine.instances[iid]
        if job.state == 'turned_in' and job.story and self.content.contracts[job.template].signing:
            for pid in self.uncredited(job):
                self.log(pid, 'Crew turned it in. No pay on your copy. You can take the job again.')

    def claim(self, iid: str, player: str, option: str | None = None) -> None:
        if self.commerce.pending:
            self.queue_user(player, lambda: self.claim(iid, player, option))
            return
        draft = self.state.fork()
        payouts = draft.claim(iid, player, self.now(), option, tuple(self.game.deleting))
        if not payouts:
            if draft.engine.revision != self.state.engine.revision:
                def closed(success: bool) -> None:
                    self.log(player, 'This copy closes without another payout.' if success
                             else 'The close could not be saved. Try again.')
                    if success:
                        self.closed_without_pay(iid)
                self.write(draft, callback=closed)
            return
        patches, identities, items, serial = self.reward(draft, iid, payouts)
        def committed(success: bool) -> None:
            for payout in payouts:
                if success:
                    recipient = self.game.players[payout.player]
                    self.game.factions.refresh(recipient)
                    self.progression.sync_actor(recipient)
                    job = self.state.engine.instances[iid]
                    shared = len(job.roster) > 1 and self.panels.copy_text(job)
                    message = f'Contract settled: {payout.payment.chits} chits, {payout.payment.xp} XP.'
                    if shared and player != payout.player:
                        self.panels.deliver(payout.player, iid)
                        if self.content.contracts[job.template].afterword:
                            message += ' Q then D for your copy.'
                    self.log(payout.player, message)
                else:
                    self.log(payout.player, 'The reward could not be saved. Your turn-in remains available.')
            if success:
                self.closed_without_pay(iid)
        self.write(draft, patches, identities, items, serial, committed)

    def disconnect(self, session: Session) -> None:
        self.actions.cancel(session)
        self.panels.close(session)
        self.proposals = {key: p for key, p in self.proposals.items() if session.player_id not in p.roster}

    def tick(self, ctx: TickContext) -> None:
        for sid, session in tuple(self.paced.items()):  # #316 G1: due beats, then the held lines.
            paced.release(session, ctx.tick)
            if session.pace is None:
                del self.paced[sid]
        if self.acted_by:  # #316 G1: forget a job's actor once it leaves `active` (technical lead, #379).
            instances = self.state.engine.instances
            for iid in [iid for iid in self.acted_by if getattr(instances.get(iid), 'state', None) != 'active']:
                del self.acted_by[iid]
        self.panels.tick(ctx.tick)
        self.actions.tick(ctx.tick)
        # Checkpointed uptime is independent of live social crew membership.
        # Receipt-bearing changes wait for the current source write to finish.
        if self.commerce.pending:
            return
        elapsed = (ctx.tick - self.last_tick) / TICK_HZ
        self.last_tick = ctx.tick
        self.state.expire(self.now(), elapsed)
        self.effects.compose(ctx.tick)
        self.scenes.reconcile()
        self.scenes.escorts(ctx.tick)
        expired_data = any(self.obsolete_mission(self.state, player.id, row['mission'], row['mission_stage'])
            for player in self.game.players.values() for row in player.progress.get('mission_sources', {}).values())
        if not self.commerce.pending and (expired_data or any(self.obsolete(item, self.state) for item in self.commerce.items.values())):
            self.write(self.state.fork())
