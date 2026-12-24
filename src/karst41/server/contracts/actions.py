"""Game 9: verified physical objective actions and interruptible channels."""

from karst41.server.interaction import Focus, Interaction, interact, object_interaction
from karst41.server.views import presentation
from copy import deepcopy
from collections import Counter
from dataclasses import dataclass
from typing import Any

from karst41.content.schema import Stage, StageTarget
from karst41.server.contracts.engine import Fact, Instance, Progress, matches, target_key
from karst41.server.inventory import Inventory
from karst41.server.items import ItemInstance, make_item
from karst41.server.players import Player
from karst41.server.lattice.presence import Presence, Procedure
from karst41.server.lattice.programs import ticks
from karst41.server.npcs.templates import SUBDUE_SHOCK
from karst41.server.protocol import Frame
from karst41.server.sessions import Session
from karst41.server.clock import TICK_HZ

PLANT_SECONDS = 3  # Game 9.1: physical and core planting.
PLANT_TRACE = 10  # Game 9.1: core planting, where trace applies.


@dataclass
class Channel:
    instance: str
    stage: str
    attempt: int
    target: StageTarget
    zone: str
    tile: tuple[int, int]
    last_hit: int | float | None
    until: int
    granted: bool = False  # S48e finding 2: started from a talker-reach board.
    reopening: bool = False


class Actions:
    def __init__(self, owner: Any) -> None:
        self.owner, self.game, self.world = owner, owner.game, owner.world
        self.channels: dict[str, Channel] = {}
        self.requests: dict[str, list[str]] = {}

    @staticmethod
    def required(stage: Stage) -> str | None:
        return stage.requires_item or (stage.target.item if stage.verb == 'plant' or stage.completion == 'delivered' else None)

    def carried(self, player: Player, iid: str, template: str | None) -> ItemInstance | None:
        return next((item for item in self.owner.commerce.items.values()
            if item.owner == player.id and item.mission == iid and item.template == template
            and item.id in player.inventory), None)

    def empty_delivery(self, player: Player, instance: Instance, stage: Stage) -> bool:
        """A recipient can still talk to someone without the crew's package."""
        return bool(stage.verb == 'fetch' and stage.completion == 'delivered'
                    and self.owner.content.contracts[instance.template].signing
                    and not self.carried(player, instance.id, self.required(stage)))

    def handover(self, session: Session, choice: Interaction) -> tuple[str, int, str] | None:
        """A fingerprint for a momentarily busy recipient, never a grant.

        Only the holder of a bound story delivery waiting on a personal
        write can use it. All mission, range and custody checks still run
        at the point of delivery.
        """
        if choice.kind not in ('contract_speaker', 'contract_action') or session.id in self.channels:
            return None
        iid, target = choice.value
        owner = self.owner
        pid = session.player_id
        for instance, progress in owner.current_jobs(pid):
            if instance.id != iid or target not in progress.targets:
                continue
            stage = progress.stage
            if (stage.verb != 'fetch' or stage.completion != 'delivered'
                    or not owner.content.contracts[instance.template].signing or owner.duration(pid, stage)):
                return None
            player = self.game.players[pid]
            item = self.carried(player, iid, self.required(stage))
            if item and item.bound and item.stack == 1:
                return stage.id, progress.attempt, item.id
        return None

    def supplies(self, instance: Instance) -> tuple[StageTarget, ...]:
        stage = instance.stages[instance.index].stage
        need = self.required(stage)
        if need is None:
            return ()
        result = []
        for previous in instance.stages[:instance.index]:
            for target in previous.targets:
                if previous.stage.verb == 'fetch' and previous.stage.completion == 'carried' and target.item == need:
                    result.append(target)
                elif previous.stage.input == 'lift':
                    data = self.owner.mission_data(instance, target)
                    if data and data.scope == 'mission' and data.kind == 'item' and data.asset == need:
                        result.append(target)
        return tuple(result)

    def reissue(self, session: Session, iid: str, target: StageTarget) -> None:
        owner, pid = self.owner, session.player_id
        instance = next((job for job, _ in owner.current_jobs(pid) if job.id == iid), None)
        actor = self.game.combat.actor(self.game.players[pid])
        if (not instance or not owner.commerce.ready(session) or owner.commerce.pending
                or target not in self.supplies(instance)):
            raise ValueError("Return to this job's labelled supply point.")
        if not self.near(actor, target):
            release = self.slot(actor, instance, target)
            if not release or not self.world.zones[actor.zone].objects[release.target.object].open:
                raise ValueError("Return to this job's labelled supply point.")
        player = self.game.players[pid]
        need = self.required(instance.stages[instance.index].stage)
        if self.carried(player, iid, need):
            raise ValueError('You already carry this job\'s supplied item.')
        recipient, items = deepcopy(player), deepcopy(owner.commerce.items)
        serial = owner.commerce.serial+1
        supplied = make_item(f'{owner.origin}:item:{serial}', owner.content.items[need], pid,
                             owner.clock.now_utc().isoformat())
        supplied.bound, supplied.secured, supplied.mission = True, False, iid
        progress = instance.stages[instance.index]
        supplied.mission_stage = f'{progress.stage.id}:{progress.attempt}'
        Inventory(items, owner.content.items, owner.progression.modifiers(player).secured_slots).add(recipient, supplied)
        label = ('You take another copy of '+owner.content.items[need].name+'.'
                 if owner.content.contracts[instance.template].signing else 'Bound supply reissued.')
        owner.write(owner.state.fork(), {pid: {'inventory': recipient.inventory}}, items=items, serial=serial,
            callback=lambda success: owner.log(pid, label if success else
                                               'The supply could not be saved. Try again.'))

    def inspections(self, presence: Presence) -> list[Fact]:
        """Only observations which still need recording at this address."""
        owner = self.owner
        if owner.lat.presences.get(presence.player_id) is not presence or presence.descent:
            return []
        target = (StageTarget('core_room', core=presence.core, room=presence.room)
                  if presence.instance else StageTarget('cell', sector=presence.sector, cell=presence.cell))
        facts = []
        for instance, progress in owner.current_jobs(presence.player_id):
            stage = progress.stage
            if stage.verb != 'survey' or stage.input != 'inspect' or not any(matches(t, target) for t in progress.targets):
                continue
            subject = target_key(target)
            if subject in progress.subjects or progress.window_closed(owner.now()):
                continue
            facts.append(Fact(presence.player_id, 'survey', stage.completion, target, subject,
                f'{instance.id}:{stage.id}:{progress.attempt}:inspect:{subject}',
                instance=instance.id, stage=stage.id, attempt=progress.attempt))
        return facts

    def inspect_presence(self, presence: Presence) -> None:
        """Capture the actual place and accepted attempt before queuing a write."""
        owner = self.owner
        facts = self.inspections(presence)
        if not facts:
            return
        def execute() -> None:
            draft = owner.state.fork()
            changed = False
            for fact in facts:
                changed = bool(owner.observe(draft, fact)) or changed
            if changed:
                owner.write(draft)
        owner.commerce.enqueue_system(execute)

    def plant_target(self, presence: Presence, iid: str) -> tuple[Instance, Progress, StageTarget]:
        owner = self.owner
        if owner.lat.presences.get(presence.player_id) is not presence:
            raise ValueError('Return to the active core objective.')
        for instance, progress in owner.current_jobs(presence.player_id):
            if instance.id != iid or progress.stage.verb != 'plant':
                continue
            quotas = Counter(target_key(t) for t in progress.targets)
            for target in progress.targets:
                if (target.kind == 'core_room' and target.core == presence.core and target.room == presence.room
                        and progress.counts.get(target_key(target), 0) < quotas[target_key(target)]):
                    return instance, progress, target
        raise ValueError('This is not your active planting room.')

    def core_rows(self, presence: Presence) -> list[dict[str, Any]]:
        result = []
        for instance, progress in self.owner.current_jobs(presence.player_id):
            if progress.stage.verb != 'plant':
                continue
            try:
                self.plant_target(presence, instance.id)
            except ValueError:
                continue
            result.append({'id': 'plant:'+instance.id, 'cells': [progress.stage.label or 'Plant supplied item',
                f'{PLANT_SECONDS} s / {PLANT_TRACE} trace where applicable']})
        return result

    def start_plant(self, presence: Presence, iid: str) -> None:
        owner, encounters = self.owner, self.owner.lat.encounters
        if not encounters.idle(presence) or owner.commerce.pending:
            raise ValueError('Let the current action settle first.')
        instance, progress, target = self.plant_target(presence, iid)
        player = self.game.players[presence.player_id]
        need = self.required(progress.stage)
        if not need or not self.carried(player, iid, need):
            raise ValueError('Carry the bound supply from this job\'s labelled pickup first. Q shows the source.')
        presence.procedure = Procedure('plant', iid, owner.clock.now_tick()+ticks(PLANT_SECONDS),
            encounters.location(presence)[0], encounters.hit_serial(presence),
            source=f'{progress.stage.id}:{progress.attempt}')
        before = presence.trace
        encounters.trace(presence, PLANT_TRACE)
        encounters.log(presence, f'Planting: {PLANT_SECONDS} s. Trace change: +{presence.trace-before:g}. Esc cancels.')

    def finish_plant(self, presence: Presence, procedure: Procedure) -> None:
        owner = self.owner
        instance, progress, target = self.plant_target(presence, procedure.target)
        if procedure.source != f'{progress.stage.id}:{progress.attempt}':
            raise ValueError('The planting objective changed. Your supply remains.')
        player = self.game.players[presence.player_id]
        supplied = self.carried(player, instance.id, self.required(progress.stage))
        if supplied is None:
            raise ValueError('Your bound supply is no longer here.')
        recipient, items, draft = deepcopy(player), deepcopy(owner.commerce.items), owner.state.fork()
        subject = f'{supplied.id}:unit:{supplied.stack}'
        Inventory(items, owner.content.items, owner.progression.modifiers(player).secured_slots).remove(
            recipient, supplied.id, 1, lambda: '', mission=instance.id)
        fact = Fact(player.id, 'plant', 'planted', target, subject,
            f'{instance.id}:{progress.stage.receipt_key}:{progress.attempt}:{subject}',
            instance=instance.id, stage=progress.stage.id, attempt=progress.attempt)
        if not owner.observe(draft, fact):
            raise ValueError('That planting action was already recorded.')
        owner.write(draft, {player.id: {'inventory': recipient.inventory}}, items=items,
            callback=lambda success: owner.log(player.id, 'Objective planted.' if success else
                                               'The plant could not be saved. Your supply remains.'))

    def near(self, actor: Any, target: StageTarget) -> bool:
        if target.zone != actor.zone:
            return False
        tile = target.tile
        if target.object:
            obj = self.world.zones[actor.zone].objects.get(target.object)
            if not obj or not self.world.object_access(actor, obj.spec):
                return False
            tile = obj.spec.tile
        return tile is not None and max(abs(actor.x-tile[0]), abs(actor.y-tile[1])) <= 1

    def granted(self, session: Session, actor: Any, target: StageTarget) -> bool:
        """S48e finding 2 (technical lead, option A): a board opened through a
        talker-reach grant reaches that grant's counter, while the caller is
        on the tile it was granted from, as if beside it. Residents-only and
        every other check stay as they are."""
        obj = self.world.zones[actor.zone].objects.get(target.object) if target.object else None
        return (obj is not None and target.zone == actor.zone and self.world.object_access(actor, obj.spec)
                and self.owner.commerce.reach.get(session.id) == (actor.zone, target.object, actor.position))

    @staticmethod
    def release(instance: Instance) -> Stage | None:
        """The one mission latch immediately before this pickup (§9.4)."""
        if instance.index and instance.stages[instance.index].stage.through_hatch:
            return instance.stages[instance.index - 1].stage
        return None

    def slot(self, actor: Any, instance: Instance, supply: StageTarget | None = None) -> Stage | None:
        """A sliding shelf can be handled at its open hatch.

        Both objects stay subject to the same entry and access rules.
        Someone standing beside the shelf can always use it directly.
        A replacement must match a previous validated pickup. Never let
        the caller reach the delivery target through the old hatch.
        """
        if supply is None:
            release = self.release(instance)
            target = instance.stages[instance.index].stage.target
        else:
            target = supply
            release = next((instance.stages[i-1].stage for i, step in enumerate(instance.stages[:instance.index])
                            if i and step.stage.through_hatch and target in step.targets), None)
        if release and actor and self.near(actor, release.target):
            zone = self.world.zones[actor.zone]
            shelf = zone.objects[target.object].spec
            if (self.world.object_access(actor, shelf) and zone.entry_policy(actor, shelf.tile)
                    and zone.entry_policy(actor, zone.objects[release.target.object].spec.tile)):
                return release
        return None

    def channel(self, session: Session, actor: Any, instance: Instance, target: StageTarget,
                seconds: float, label: str, *, granted: bool = False, reopening: bool = False) -> None:
        if actor.behaviour.get('channel') or session.id in self.channels:
            raise ValueError('Finish or cancel the current channel first.')
        progress = instance.stages[instance.index]
        self.channels[session.id] = Channel(instance.id, progress.stage.id, progress.attempt, target,
            actor.zone, actor.position, actor.cooldowns.get('last_hit'),
            self.owner.clock.now_tick()+round(seconds*TICK_HZ), granted, reopening)
        actor.behaviour['channel'] = {'owner': 'contract', 'label': label, 'remaining': seconds}
        self.world.zones[actor.zone].revision += 1

    def reopen(self, session: Session, iid: str, finished: bool = False) -> None:
        """Restore the shared release. No second fact, receipt or item."""
        owner, pid = self.owner, session.player_id
        instance = next((job for job, _ in owner.current_jobs(pid) if job.id == iid), None)
        player = self.game.players[pid]
        actor = self.game.combat.actor(player)
        if (not instance or not owner.commerce.ready(session) or owner.commerce.pending
                or instance.expires_at is not None and owner.now() >= instance.expires_at):
            raise ValueError('Return to the latch for this job.')
        release = self.slot(actor, instance)
        if not release and self.empty_delivery(player, instance, instance.stages[instance.index].stage):
            release = next((r for s in self.supplies(instance) if (r := self.slot(actor, instance, s))), None)
        if not release or not release.linked_control:
            raise ValueError('Return to the latch for this job.')
        if self.world.zones[actor.zone].objects[release.target.object].open:
            raise ValueError('The hatch is open. Take the parcel.')
        if not finished:
            self.channel(session, actor, instance, release.target, release.seconds,
                         release.label or release.verb, reopening=True)
            return
        owner.write(owner.state.fork(), linked_control=(pid, release.linked_control),
                    callback=lambda ok: owner.log(pid, 'The shelf slides forward again.' if ok else
                                                   'The latch sticks. Try again.'))

    def perform(self, session: Session, iid: str, target: StageTarget, finished: bool = False,
                granted: bool = False, speaker: bool = False) -> None:
        owner = self.owner
        if not owner.commerce.ready(session) or owner.commerce.pending:
            raise ValueError('Busy. No change from that key. Q shows the job.')
        player = self.game.players[session.player_id]
        instance = owner.state.engine.instances[iid]
        if (instance.state != 'active' or player.id in instance.withdrawn
                or player.id not in {p.player for p in instance.roster}
                or instance.expires_at is not None and owner.now() >= instance.expires_at):
            raise ValueError('That objective is no longer active for you.')
        progress = instance.stages[instance.index]
        if target not in progress.targets:
            raise ValueError('Choose a target on the current objective card.')
        stage = progress.stage
        actor = self.game.combat.actor(player)
        # A granted channel's finish keeps the grant it started with: the
        # channel itself is cancelled if the caller moves, changes zone or is
        # hit, so closing the board meanwhile loses nothing (S48e review).
        release = self.slot(actor, instance)
        if not (self.near(actor, target)
                or release and self.world.zones[actor.zone].objects[release.target.object].open
                or granted and (finished or self.granted(session, actor, target))
                or speaker and self.speaker(actor, stage) is not None):
            raise ValueError('Move next to the labelled objective.')
        seconds = owner.duration(player.id, stage)
        if seconds and not finished:
            self.channel(session, actor, instance, target, seconds, stage.label or stage.verb, granted=granted)
            return
        draft, recipient = owner.state.fork(), deepcopy(player)
        items, serial = deepcopy(owner.commerce.items), owner.commerce.serial
        inventory = Inventory(items, owner.content.items, owner.progression.modifiers(player).secured_slots)
        subject = target_key(target)
        need = self.required(stage)
        if need:
            supplied = next((item for item in items.values() if item.owner == player.id
                and item.mission == iid and item.template == need and item.id in recipient.inventory), None)
            if supplied is None:
                raise ValueError('Carry the bound '+owner.content.items[need].name+' from this job first.')
            if stage.verb == 'plant' or stage.completion == 'delivered':
                subject = f'{supplied.id}:unit:{supplied.stack}'
                inventory.remove(recipient, supplied.id, 1, lambda: '', mission=iid)
        if stage.verb == 'fetch' and stage.completion == 'carried':
            if target.item is None:
                raise ValueError('That pickup is not commissioned.')
            serial += 1
            supplied = make_item(f'{owner.origin}:item:{serial}', owner.content.items[target.item],
                                 player.id, owner.clock.now_utc().isoformat())
            supplied.bound, supplied.secured = True, False
            supplied.mission, supplied.mission_stage = iid, f'{stage.id}:{progress.attempt}'
            inventory.add(recipient, supplied)
            subject = supplied.id
        if stage.verb not in ('survey', 'fetch', 'plant', 'hack'):
            raise ValueError('Use the objective actor or its Lattice control.')
        fact = Fact(player.id, stage.verb, stage.completion, target, subject,
            f'{instance.id}:{stage.receipt_key}:{progress.attempt}:{subject}', instance=iid,
            stage=stage.id, attempt=progress.attempt)
        if not owner.observe(draft, fact):
            raise ValueError('That objective action was already recorded.')
        owner.write(draft, {player.id: {'inventory': recipient.inventory}}, items=items, serial=serial,
                    callback=lambda success: owner.log(player.id, 'Objective recorded.', confirmation=True)
                    if success else owner.log(player.id, 'The action could not be saved. Your supplies remain.'),
                    linked_control=(player.id, stage.linked_control) if stage.linked_control else None)

    def interact_npc(self, session: Session, iid: str, actor: Any = None) -> bool:
        owner, pid = self.owner, session.player_id
        instance = owner.state.engine.instances[iid]
        progress = instance.stages[instance.index]
        source = self.game.combat.actor(self.game.players[pid])
        if actor is None:
            choice = self.npc_interaction(session, iid)
            actor = choice.value if choice else None
        if actor is not None:
            if progress.stage.verb == 'clear' and progress.stage.resolution == 'subdue':
                if source.id in self.game.npcs.restraints:
                    return True
                if not self.game.npcs.subdue(source, actor):
                    raise ValueError(f'Bring the target to {SUBDUE_SHOCK} shock, then press E for restraint.')
                return True
            if progress.stage.verb == 'escort':
                if not actor.behaviour.get('willing'):
                    raise ValueError('That person has not agreed to follow.')
                if owner.commerce.pending:
                    raise ValueError('No new lead. Check Q before you try again.')
                draft = owner.state.fork()
                record = draft.engine.instances[iid].runtime.setdefault('actors', {}).setdefault(actor.id, {})
                previous = record.get('escort')
                record['escort'] = pid
                def committed(success: bool, body: Any = actor) -> None:
                    if success:
                        if self.game.npcs.escort(source, body):
                            saved = owner.state.engine.instances[iid]
                            stage = saved.stages[saved.index] if saved.state == 'active' else None
                            waiting = owner.scenes.waiting(saved, stage) if stage else None
                            if waiting:
                                line = f'The courier falls in behind you. Still to meet: {len(waiting)}.'
                            elif stage and stage.stage.destination:
                                line = 'The courier follows. Wait by '+owner.panels.place(stage.stage.destination)+'.'
                            else:
                                line = 'The willing escort follows you. Lead them to the marked destination.'
                            owner.log(pid, line)
                            if waiting is not None and len(saved.roster) > 1:
                                if previous and previous not in saved.withdrawn:
                                    owner.report(saved, pid, 'A crewmate takes the lead from you.', only=previous)
                                elif waiting:
                                    owner.report(saved, pid, f'A courier falls in. Still to meet: {len(waiting)}.')
                                elif stage and stage.stage.destination:
                                    desk = owner.panels.place(stage.stage.destination)
                                    owner.report(saved, pid, 'Last courier away. Meet at '+desk+'.')
                    else:
                        owner.log(pid, 'No agreement on file. Ask the courier again.')
                owner.write(draft, callback=committed)
                return True
        return False

    def npc_interaction(self, session: Session, iid: str) -> Interaction | None:
        owner, pid = self.owner, session.player_id
        instance = owner.state.engine.instances[iid]
        progress = instance.stages[instance.index]
        source = self.game.combat.actor(self.game.players[pid])
        takeover = None
        for index, target in enumerate(progress.targets):
            actor = self.world.actors.get(owner.scenes.unit(instance, progress, index))
            if not actor or actor.zone != source.zone or max(abs(actor.x-source.x), abs(actor.y-source.y)) > 1:
                continue
            if progress.stage.verb == 'clear' and progress.stage.resolution == 'subdue':
                verb = 'restrain'
            elif progress.stage.verb == 'escort':
                if actor.behaviour.get('willing') and actor.behaviour.get('escort') == pid:
                    continue
                if actor.behaviour.get('escort'):
                    # Meet an unassigned courier before taking one away
                    # from a second worker at the same pickup.
                    if not takeover:
                        takeover = Interaction(Focus(actor.id, presentation.name(actor, source, owner.content),
                                                     'take lead'), actor, actor.position, actor.id)
                    continue
                verb = 'escort'
            else:
                continue
            return Interaction(Focus(actor.id, presentation.name(actor, source, owner.content), verb),
                               actor, actor.position, actor.id)
        if takeover:
            # E at a chosen crossing takes the crossing. A worker can
            # still walk up to the courier by hand and take over.
            stop = owner.sim.arrival(session)
            for ex in self.world.zones[source.zone].template.meta.exits:
                if not ex.hidden and (ex.tile == source.position or
                        stop and not stop.person and ex.tile in stop.goals):
                    return None
        return takeover

    def interaction(self, session: Session, frame: Frame) -> Interaction | None:
        owner = self.owner
        if (not interact(frame) or not owner.commerce.ready(session) or session.id in owner.sim.external_views
                or session.pending_prompts or session.id in owner.panels.menus):
            return None
        cached = owner.effects.cache_interaction(session)
        if cached:
            return Interaction(cached.focus, cached.value, cached.tile, kind='contract_cache')
        wanted = frame.data.get('args', {}).get('instance', '')
        actor = self.game.combat.actor(self.game.players[session.player_id])
        for iid, instance in owner.state.engine.instances.items():
            if (instance.state != 'active' or wanted and wanted != iid
                    or session.player_id not in {p.player for p in instance.roster} - instance.withdrawn):
                continue
            stage = instance.stages[instance.index].stage
            need = self.required(stage)
            if need and not self.carried(self.game.players[session.player_id], iid, need):
                delivery = self.empty_delivery(self.game.players[session.player_id], instance, stage)
                for source in self.supplies(instance):
                    # Only a validated sliding shelf has a second point of reach.
                    close = self.near(actor, source)
                    release = self.slot(actor, instance, source) if delivery and not close else None
                    if not close and not release:
                        continue
                    door = self.world.zones[actor.zone].objects[release.target.object] if release else None
                    if door and not door.open:
                        choice = object_interaction(door, 'reopen')
                        return Interaction(choice.focus, (iid, release.target), choice.tile, kind='contract_reopen')
                    choice = self.target_interaction(actor, source, 'collect')
                    focus = choice.focus
                    if delivery and focus:
                        focus = Focus(focus.id, owner.content.items[need].name, 'take copy of')
                    tile = door.spec.tile if door else choice.tile
                    return Interaction(focus, (iid, source), tile, kind='contract_reissue')
                if delivery:
                    continue  # Keep E for the recipient or board, including right at the counter.
            if stage.verb in ('clear', 'escort'):
                choice = self.npc_interaction(session, iid)
                if choice:
                    return Interaction(choice.focus, (iid, choice.value), choice.tile,
                                       choice.actor_id, 'contract_npc')
                continue
            if stage.target.kind in ('core_room', 'core_control', 'cell', 'silt_data'):
                continue
            for target in instance.stages[instance.index].targets:
                if self.near(actor, target):
                    choice = self.target_interaction(actor, target, stage.verb, stage)
                    return Interaction(choice.focus, (iid, target), choice.tile, kind='contract_action')
            if release := self.slot(actor, instance):
                door = self.world.zones[actor.zone].objects[release.target.object]
                if not door.open:
                    choice = object_interaction(door, 'reopen')
                    return Interaction(choice.focus, (iid, release.target), choice.tile, kind='contract_reopen')
                choice = self.target_interaction(actor, stage.target, stage.verb, stage)
                return Interaction(choice.focus, (iid, stage.target), door.spec.tile, kind='contract_action')
            # #316 stumble (a): the counter first, else its speaker,
            # only while a delivery's item is carried.
            if need and not self.carried(self.game.players[session.player_id], iid, need):
                continue
            if (body := self.speaker(actor, stage)) is not None and (handled := self.handled_item(
                    stage, instance.stages[instance.index].targets[0])):
                verb, name = handled
                return Interaction(Focus(body.id, name, verb), (iid, instance.stages[instance.index].targets[0]),
                                   body.position, body.id, 'contract_speaker')
        return None

    def speaker(self, actor: Any, stage: Stage) -> Any:
        """#316 stumble (a): a `by_speaker` stage's speaker (its living
        `speech_by` body) within one tile of the caller, in the stage target's
        own zone, or None."""
        if (not stage.by_speaker or not stage.speech_by or actor is None or actor.zone is None
                or actor.zone != stage.target.zone):
            return None
        return next((a for a in sorted(self.world.zones[actor.zone].actors.values(), key=lambda a: a.id)
                     if a.behaviour.get('template') == stage.speech_by and a.health > 0
                     and a.stance not in ('down', 'dead') and max(abs(a.x-actor.x), abs(a.y-actor.y)) <= 1), None)

    def handled_item(self, stage: Stage | None, target: Any) -> tuple[str, str] | None:
        """The verb and item name of a fetch that hands an item over or takes
        one, or None: the one helper behind both E focuses."""
        if stage is None or stage.verb != 'fetch':
            return None
        if stage.completion == 'delivered':
            item = self.required(stage)
            verb = 'hand over'
        elif stage.completion == 'carried':
            item = getattr(target, 'item', None)
            verb = 'take'
        else:
            return None
        template = self.owner.content.items.get(item) if item else None
        return (verb, template.name) if template else None

    def target_interaction(self, actor: Any, target: Any, verb: str, stage: Stage | None = None) -> Interaction:
        zone = self.world.zones[target.zone]
        obj = zone.objects.get(target.object)
        verb = 'take' if verb == 'fetch' else verb
        if handled := self.handled_item(stage, target):
            # S48e (presentation lead, items c and walk 3): a stage that gives
            # or takes an item names the item, not the counter or shelf: "E
            # hand over Vesper's parcel", "E take Route marker"; UI 11's
            # short form keeps the last word. Same target, tile and outcome.
            verb, name = handled
            if obj:
                return Interaction(Focus(obj.spec.id, name, verb), target, obj.spec.tile)
            x, y = target.tile
            return Interaction(Focus(f'{target.zone}:{x},{y}', name, verb), target, target.tile)
        if obj:
            choice = object_interaction(obj, 'plant at' if verb == 'plant' else verb)
            return Interaction(choice.focus, target, choice.tile)
        x, y = target.tile
        return Interaction(Focus(f'{target.zone}:{x},{y}', 'here', verb), target, target.tile)

    def input(self, session: Session, frame: Frame, tick: int, *, interaction: Interaction | None = None) -> bool:
        owner = self.owner
        name = frame.data.get('name', '') if frame.type == 'intent' else ''
        key = frame.data.get('k', '') if frame.type == 'key' else ''
        typed = name in ('evidence.inspect', 'contract.perform', 'work_order.perform')
        if (session.player_id in self.game.npcs.restraints
                and (name == 'menu_close' or key.lower() in ('escape', 'b'))):
            self.game.npcs.restraints.pop(session.player_id)
            player = self.game.players.get(session.player_id)
            actor = self.game.combat.actor(player) if player else None
            if actor and actor.behaviour.get('channel', {}).get('owner') == 'restraint':
                actor.behaviour.pop('channel')
            return True
        if session.id in self.channels and (name == 'menu_close' or key.lower() in ('escape', 'b')):
            self.cancel(session)
            return True
        if not typed and name != 'interact' and key.lower() != 'e':
            return False
        if (not owner.commerce.ready(session) or session.id in owner.sim.external_views
                or session.pending_prompts or session.id in owner.panels.menus):
            return False
        try:
            if not typed:
                choice = interaction or self.interaction(session, frame)
                if choice is None or not choice.kind.startswith('contract_'):
                    return False
                if choice.kind == 'contract_cache':
                    owner.effects.cache(session, choice)
                else:
                    iid, target = choice.value
                    if choice.kind == 'contract_reopen':
                        self.reopen(session, iid)
                    elif choice.kind == 'contract_reissue':
                        self.reissue(session, iid, target)
                    elif choice.kind == 'contract_npc':
                        self.interact_npc(session, iid, target)
                    elif choice.kind == 'contract_speaker':
                        self.perform(session, iid, target, speaker=True)
                    else:
                        self.perform(session, iid, target)
                return True
            if typed:
                request = frame.data.get('request_id', '')
                if (not request or request in self.requests.get(session.id, [])
                        or not session.fresh(frame.data.get('expected_revision'))):
                    return True
                self.requests.setdefault(session.id, []).append(request)
                self.requests[session.id] = self.requests[session.id][-128:]
            wanted = frame.data.get('args', {}).get('instance', '')
            actor = self.game.combat.actor(self.game.players[session.player_id])
            for iid, instance in owner.state.engine.instances.items():
                if (instance.state != 'active' or wanted and wanted != iid
                        or session.player_id not in {p.player for p in instance.roster} - instance.withdrawn):
                    continue
                stage = instance.stages[instance.index].stage
                if self.required(stage) and not self.carried(self.game.players[session.player_id], iid, self.required(stage)):
                    for source in self.supplies(instance):
                        if self.near(actor, source):
                            self.reissue(session, iid, source)
                            return True
                if stage.verb in ('clear', 'escort'):
                    if self.interact_npc(session, iid):
                        return True
                    continue
                if stage.target.kind in ('core_room', 'core_control', 'cell', 'silt_data'):
                    continue
                for target in instance.stages[instance.index].targets:
                    if self.near(actor, target):
                        self.perform(session, iid, target)
                        return True
            if typed:
                raise ValueError('Move next to an active objective and inspect its current card.')
        except (ValueError, KeyError, TypeError) as exc:
            owner.commerce.toast(session, str(exc) if isinstance(exc, ValueError) else 'That objective changed.')
            return True
        return False

    def cancel(self, session: Session) -> None:
        self.channels.pop(session.id, None)
        player = self.game.players.get(session.player_id)
        actor = self.game.combat.actor(player) if player else None
        if actor and actor.behaviour.get('channel', {}).get('owner') == 'contract':
            actor.behaviour.pop('channel')
            if actor.zone:
                self.world.zones[actor.zone].revision += 1

    def tick(self, tick: int) -> None:
        for sid, channel in tuple(self.channels.items()):
            session = self.game.sessions.active.get(sid)
            player = self.game.players.get(session.player_id) if session else None
            actor = self.game.combat.actor(player) if player else None
            instance = self.owner.state.engine.instances.get(channel.instance)
            progress = instance.stages[instance.index] if instance and instance.state == 'active' else None
            valid = (session and actor and self.owner.commerce.ready(session)
                and actor.behaviour.get('channel', {}).get('owner') == 'contract'
                and (actor.zone, actor.position, actor.cooldowns.get('last_hit')) ==
                    (channel.zone, channel.tile, channel.last_hit)
                and progress and progress.stage.id == channel.stage and progress.attempt == channel.attempt)
            if not valid:
                if session:
                    self.cancel(session)
                else:
                    self.channels.pop(sid, None)
                continue
            actor.behaviour['channel']['remaining'] = max(0, (channel.until-tick)/TICK_HZ)
            if tick >= channel.until and not self.owner.commerce.pending:
                self.cancel(session)
                try:
                    if channel.reopening:
                        self.reopen(session, channel.instance, finished=True)
                        continue
                    self.perform(session, channel.instance, channel.target, finished=True,
                                 granted=channel.granted)
                except (ValueError, KeyError) as exc:
                    self.owner.commerce.toast(session, str(exc))
        self.requests = {sid: rows for sid, rows in self.requests.items() if sid in self.game.sessions.active}
