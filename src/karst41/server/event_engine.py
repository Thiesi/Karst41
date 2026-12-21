"""Game 12 adapter: commit plans before forecasts or live effects exist."""

from karst41.server.interaction import Interaction
from collections.abc import Callable, Iterator
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import json
from datetime import datetime, timezone
from random import Random
from typing import Any, Literal

from karst41.content.schema import Effect, EventTemplate, Exit, HymnTemplate
from karst41.server.clock import TICK_HZ
from karst41.server.contracts.engine import Fact
from karst41.server.event_effects import beneficial
from karst41.server.events import Plan, Scheduler, Transition
from karst41.server.factions import EventOffer, perk
from karst41.server.loop import TickContext
from karst41.server.manifest import INBOUND, Manifest, waybill
from karst41.server.world.exits import close_waybills
from karst41.server.players import Player
from karst41.server.items import ItemInstance
from karst41.server.protocol import Frame
from karst41.server.rules.events import (
    ADVANCE_SECONDS, CURFEW_HEAT, MAX_RESERVED, ROLL_SECONDS, SURGE_MAGNITUDE, WARNING_SECONDS,
)
from karst41.server.sessions import Session

TuningKind = Literal['weight', 'spawn_rate', 'wave_cap_bonus', 'surge_variants']


class Events:
    def __init__(self, core: Any, saved: dict[str, Any]) -> None:
        self.core, self.game, self.commerce = core, core.characters, core.commerce
        self.content, self.clock = self.commerce.content, core.clock
        self.world, self.sim, self.lat = self.game.world, self.game.sim, core.lattice
        self.scheduler = Scheduler(core.sessions.origin, self.content.events, self.content.routes, saved)
        self.last_tick = -TICK_HZ
        self.warning_until: dict[str, int] = {}
        self.diagnostics: list[dict[str, str]] = []
        # S26 supplies typed, bounded values from its committed season state.
        self.tuning: Callable[[str, TuningKind], float | bool | None] = lambda event, kind: None
        from karst41.server.event_world import WorldEffects
        self.effects = WorldEffects(self)
        from karst41.server.event_contracts import EventContracts
        self.jobs = EventContracts(self)
        from karst41.server.event_convoy import Convoys
        self.convoys = Convoys(self)
        from karst41.server.event_views import Views
        self.views = Views(self)
        from karst41.server.event_forecast import Forecasts
        self.forecasts = Forecasts(self)
        self.game.events = self
        self.bind()
        # Reconcile before the listener opens. Server._character_writes commits
        # this source during startup; expired effects are never installed.
        self.process(reconcile=True)
        if not self.commerce.pending:
            self.refresh()

    def now(self) -> float:
        return self.clock.now_utc().timestamp()

    def definition(self, plan: Plan) -> str:
        """A deploy cannot silently redirect an already sold forecast."""
        template = self.content.events.get(plan.template)
        route = self.content.routes.get(template.route or '') if template else None
        effects = self.scheduler.effects(plan) if template else ()
        ice = {str(effect.params[key]): asdict(self.content.ice[str(effect.params[key])])
            for effect in effects if effect.type == 'ice_variant' for key in ('from', 'to')
            if str(effect.params.get(key)) in self.content.ice}
        jobs = {str(effect.params['contract']): asdict(self.content.contracts[str(effect.params['contract'])])
            for effect in effects if effect.type == 'event_contract'
            and str(effect.params.get('contract')) in self.content.contracts}
        value = {'template': asdict(template) if template else None,
                 'route': asdict(route) if route else None, 'ice': ice, 'jobs': jobs}
        return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

    def number(self, event: str, kind: TuningKind, default: float,
               minimum: float, maximum: float) -> float:
        value = self.tuning(event, kind)
        return max(minimum, min(maximum, float(value))) if type(value) in (int, float) else default

    def eligible(self, template: EventTemplate, where: tuple[str, ...]) -> bool:
        if not self.content.active('events', template.id) or template.basis != 'wall':
            return False
        if not all(place in self.world.zones or place in self.content.sectors for place in where):
            return False
        route = self.content.routes.get(template.route or '')
        return not template.route or bool(route and self.content.active('routes', route.id)
            and all(point.zone in self.world.zones for point in route.waypoints))

    def active(self) -> tuple[Plan, ...]:
        # Most combat/spawn policy queries run between live events. A
        # forecast cannot apply effects before its committed start, so
        # avoid repeated clock/window work when no plan has started.
        if not any(plan.state == 'active' for plan in self.scheduler.reserved()):
            return ()
        return tuple(plan for plan in self.scheduler.active(self.now())
                     if plan.template in self.content.events
                     and self.eligible(self.content.events[plan.template], plan.where)
                     and self.clock.now_tick() >= self.warning_until.get(plan.id, 0))

    def each(self, kind: str) -> Iterator[tuple[Plan, Effect]]:
        for plan in self.active():
            for effect in self.scheduler.effects(plan):
                if effect.type == kind:
                    until = plan.starts_at+float(effect.params.get('seconds', plan.ends_at-plan.starts_at))
                    if self.now() < min(plan.ends_at, until):
                        yield plan, effect

    def curfew(self, zone: str) -> bool:
        # The entry boundary is Core-only; relay pause and new Warden heat
        # are city-wide consequences of the same committed event.
        return any(self.each('relay_pause'))

    def bind(self) -> None:
        before = self.core.factions.curfew
        self.core.factions.curfew = lambda zone: before(zone) or self.curfew(zone)
        self.core.factions.preview = self.preview
        self.core.progression.surge_preview = self.surge_preview
        old_active = self.core.contracts.event_active
        self.core.contracts.event_active = lambda eid: old_active(eid) or any(
            plan.template == eid or plan.id == eid for plan in self.active())
        previous = self.sim.travel_refusal
        self.sim.travel_refusal = lambda session, exit: previous(session, exit) or self.travel_refusal(session, exit)
        self.sim.refusal_notice = self.views.checkpoint
        self.sim.gate_verb = self.views.verb
        self.sim.on_board = self.dispatch
        arrival = self.sim.arrival_hook
        def arrived(session: Session, avatar: Any) -> None:
            player = self.game.players.get(session.player_id)
            if player and close_waybills(player.progress, avatar.zone):
                self.game.touch(player.id)
                self.game.snapshot(player, avatar)
                self.game.queue('save', session.user_id, player, immediate=True)
            arrival(session, avatar)
        self.sim.arrival_hook = arrived
        ability = self.core.combat.ability_effect
        def effect(player: Player, hymn: HymnTemplate) -> dict[str, Any]:
            base = ability(player, hymn)
            if player.archetype == 'cantor' and hymn.kind == 'hymn' and any(self.each('ability_magnitude')):
                return beneficial(base, SURGE_MAGNITUDE)
            return base
        self.core.combat.ability_effect = effect
        self.effects.bind()
        self.jobs.bind()
        self.convoys.bind()
        from karst41.server.event_relays import Readers
        Readers(self).bind()
        use = self.commerce.special_use
        self.commerce.special_use = lambda session, item: use(session, item) or self.views.use(session, item) or self.convoys.use(session, item)
        decorate = self.sim.crew_view
        def world_view(session: Session, body: dict[str, Any]) -> None:
            decorate(session, body)
            self.views.decorate(session, body)
        self.sim.crew_view = world_view
        previous_view = self.lat.encounters.view
        def network_view(session: Session, presence: Any, body: dict[str, Any]) -> tuple[str, dict[str, Any]]:
            kind, document = previous_view(session, presence, body)
            if kind == 'lattice':
                self.views.decorate(session, document)
            return kind, document
        self.lat.encounters.view = network_view

    def dispatch(self, session: Session, exit: Exit) -> None:
        """A street was accepted. Spend only a slip actually used on it.

        Waiting for the gate to open or using a paid pass instead must
        not be remembered as a freight crossing. The mark travels with
        the usual travel record if a full arrival cell delays entry.
        """
        player = self.game.players.get(session.player_id)
        if player and player.progress.get('freight') and exit.kind == 'street':
            barrier, form = self.inbound(session, exit)
            if barrier and form and form.filed(player):
                player.progress['freight'][form.leg]['departed'] = True

    def inbound(self, session: Session, exit: Exit) -> tuple[Plan | None, Manifest | None]:
        """The actual pass has priority. No contract can admit a Marked body."""
        avatar = self.sim.avatars.get(session.user_id)
        player = self.game.players.get(session.player_id)
        if not avatar or not player:
            return None, None
        for plan, effect in self.each('entry_restriction'):
            if exit.target_zone not in plan.where or avatar.zone in plan.where:
                continue
            actor = avatar.actor
            now = self.now()
            marked = actor.marked or bool(player.marked_until and
                datetime.fromisoformat(player.marked_until).timestamp() > now)
            passes = [self.commerce.items[iid] for iid in player.inventory
                      if iid in self.commerce.items and self.commerce.items[iid].template == 'key_curfew_pass'
                      and self.commerce.items[iid].owner == player.id]
            if not marked and any(self.effects.pass_valid(item, now) for item in passes):
                continue
            return plan, None if marked else waybill(self, session, exit, plan.id, self.cell(plan.ends_at))
        return None, None

    def travel_refusal(self, session: Session, exit: Exit) -> str | None:
        avatar = self.sim.avatars.get(session.user_id)
        player = self.game.players.get(session.player_id)
        if not avatar or not player:
            return None
        barrier, form = self.inbound(session, exit)
        if barrier and not (form and form.filed(player)):
            return INBOUND
        for plan, effect in self.each('route_hold'):
            if f'{avatar.zone}/{exit.id}' in effect.exits_closed:
                return 'The event holds this optional route. Follow the other public exit.'
        return None

    def text(self, plan: Plan, *, detailed: bool = False, ring: bool | None = None,
             relative: bool = False) -> str:
        """A plan's forecast line. `detailed` shows hidden detail (defenders,
        a detour); `ring` whether a Ring-fall's ring may be named, by default
        the same as `detailed` (#316: Vesper's read is detailed but never
        names the ring, 7386824397). `relative` adds the time from now after
        the window, for display only: saved records keep the UTC form
        (7387052125)."""
        template = self.content.events.get(plan.template)
        name = template.name if template else plan.template
        when = self.window(plan)+(self.relative(plan) if relative else '')
        scope = self.scope(plan.where)
        named = detailed if ring is None else ring
        if plan.template == 'ring-fall' and not named and self.now() < plan.starts_at-WARNING_SECONDS:
            scope = 'ring named by chart; impact warnings remain public'
        variants = ''
        if detailed and plan.variant_ids and template:
            variants = ' Defenders: '+'; '.join(
                self.content.ice[str(effect.params['to'])].name+': '+
                self.content.ice[str(effect.params['to'])].counter_label
                for effect in self.scheduler.effects(plan) if effect.type == 'ice_variant')+'.'
        correction = ' '+plan.cancel_reason if plan.cancel_reason else ''
        if detailed and (detour := plan.allocations.get('detour')):
            correction += f" Detour: {self.place(detour['zone'])} {tuple(detour['tile'])}."
        if plan.allocations.get('convoy_lost'):
            correction += ' The convoy is lost. Its public offers close.'
        elif 'convoy-arrived' in plan.reward_receipts:
            correction += ' The convoy arrives. Completed work keeps its turn-in time.'
        return f'{name}: {plan.state}, {when}, {scope}.{variants}{correction}'

    def time(self, utc: float) -> str:
        return datetime.fromtimestamp(utc, timezone.utc).strftime('%d %b %H:%M UTC')

    def cell(self, utc: float) -> str:
        """A Starts UTC cell: the time without ` UTC`, which the column header says
        (#369 7408065403, the quiet row at 132x50)."""
        return datetime.fromtimestamp(utc, timezone.utc).strftime('%d %b %H:%M')

    def window(self, plan: Plan) -> str:
        """#316: start-end, `03 Dec 21:40-22:00 UTC`. An ASCII hyphen, since
        CP437 has no en dash (ruling on #316, 2026-12-04)."""
        start = datetime.fromtimestamp(plan.starts_at, timezone.utc)
        end = datetime.fromtimestamp(plan.ends_at, timezone.utc)
        return start.strftime('%d %b %H:%M')+'-'+end.strftime('%H:%M UTC')

    def relative(self, plan: Plan) -> str:
        """The presentation lead's relative time (7387052125), with its leading space:
        ` (in 40 min)` while planned, ` (ends in 12 min)` while active, else nothing."""
        from karst41.server.event_forecast import soon
        if plan.state == 'planned' and plan.starts_at > self.now():
            return f' (in {soon(plan.starts_at-self.now())})'
        if plan.state == 'active' and plan.ends_at > self.now():
            return f' (ends in {soon(plan.ends_at-self.now())})'
        return ''

    def forecast_outcome(self, plan: Plan) -> dict[str, Any]:
        template = self.content.events.get(plan.template)
        return {'name': template.name if template else plan.template, 'state': plan.state,
                'revision': plan.revision, 'starts_at': plan.starts_at, 'text': self.text(plan, detailed=True)}

    def scope(self, where: tuple[str, ...]) -> str:
        """#369 (7408065403): a scope that covers every Lattice sector reads `every
        sector`, so a Choir Surge's read fits the 3-row log at 80x24."""
        sectors = set(self.content.sectors)
        if len(sectors) > 1 and set(where) == sectors:
            return 'every sector'
        return ', '.join(self.place(place) for place in where)

    def place(self, place: str) -> str:
        if place in self.content.zones:
            return self.content.zones[place].meta.name
        if place in self.content.sectors:
            return self.content.sectors[place].district.replace('-', ' ').title()+' sector'
        return place

    def interaction(self, session: Session, frame: Frame) -> Interaction | None:
        return self.views.interaction(session, frame) if session.player_id in self.game.players else None

    def input(self, session: Session, frame: Frame, tick: int, *, interaction: Interaction | None = None) -> bool:
        return session.player_id in self.game.players and self.views.input(session, frame, tick, interaction=interaction)

    def preview(self, player: Player, faction: str) -> EventOffer | None:
        if faction not in ('kestrel', 'choir', 'ferrymen') or not perk(player, faction):
            return None
        kind = {'kestrel': 'convoy', 'choir': 'choir-surge', 'ferrymen': 'ring-fall'}[faction]
        plans = sorted((plan for plan in self.scheduler.plans.values()
                        if plan.template == kind and plan.live and plan.ends_at > self.now()),
                       key=lambda plan: (plan.starts_at, plan.id))
        if not plans:
            return None
        plan = plans[0]
        return EventOffer(plan.id, self.text(plan, detailed=True), plan.revision)

    def surge_preview(self, player: Player) -> str | None:
        plans = sorted((plan for plan in self.scheduler.plans.values()
                        if plan.template == 'choir-surge' and plan.live and plan.ends_at > self.now()),
                       key=lambda plan: plan.starts_at)
        return self.text(plans[0], detailed=True) if plans else None

    def notify(self, text: str, *, warning: bool = False) -> None:
        for session in self.core.sessions.active.values():
            if session.closed or session.role != 'caller':
                continue
            session.emit(text, kind="danger" if warning else "system", channel="system", role="chan_sys",
                         at=self.clock.now_utc().isoformat())
            if warning:
                session.send(Frame('toast', {'text': text, 'role': 'warning', 'seconds': 5}))

    def announce(self, transition: Transition) -> None:
        plan = self.scheduler.plans[transition.plan]
        template = self.content.events.get(plan.template)
        name = template.name if template else plan.template
        if transition.kind == 'warning':
            seconds = max([WARNING_SECONDS, *(effect.warning_seconds for effect in self.scheduler.effects(plan))])
            self.notify(f'{name}: changes in {seconds}s. Check your local warnings and forecasts.', warning=True)
            return
        if transition.kind == 'cancel' or template is None:
            self.notify(f'{name}: cancelled. {plan.cancel_reason}', warning=True)
            return
        asset = self.content.text.get(getattr(template.announce, transition.kind, '') or '')
        if asset:
            self.notify(asset.body.format(name=template.name, where=', '.join(self.place(place) for place in plan.where),
                plan=plan.id, remaining=max(0, int(plan.ends_at-self.now())),
                route=(template.route or '').replace('-', ' '), time=self.time(plan.starts_at)))

    def write(self, draft: Scheduler, transitions: list[Transition],
              after: Callable[[bool], None] = lambda success: None, *,
              facts: tuple[Fact, ...] = (), consume: ItemInstance | None = None) -> bool:
        proposal = self.effects.stage(draft, transitions)
        if consume:
            if consume.stack > 1:
                proposal.items[consume.id].stack -= 1
            else:
                proposal.items.pop(consume.id)
        def finished(success: bool) -> None:
            if success:
                self.scheduler = draft
                for transition in transitions:
                    if transition.kind == 'warning':
                        plan = draft.plans[transition.plan]
                        seconds = max([WARNING_SECONDS, *(effect.warning_seconds
                            for effect in draft.effects(plan))])
                        self.warning_until[plan.id] = self.clock.now_tick()+seconds*TICK_HZ
                self.effects.install(proposal)
                for transition in transitions:
                    self.announce(transition)
                # Local defender warnings must follow the city notice so its
                # scope summary cannot overwrite their five-second toast.
                self.refresh()
            after(success)
        accepted = self.commerce.settle(None, {}, proposal.items, proposal.caches, proposal.serial, finished)
        if accepted:
            effect = self.commerce.outbox[-1]
            if proposal.retired_slots or any(t.kind in ('end', 'cancel') for t in transitions):
                effect['npc_state'] = lambda: self.effects.npc_record(proposal, draft)
            draft.prune(tuple(transition.plan for transition in transitions))
            effect['events_state'] = draft.record()
            if proposal.salvage is not None:
                effect['salvage_state'] = proposal.salvage
            self.jobs.stage(effect, draft, transitions, facts)
            if consume and consume.id not in proposal.items:
                player = self.game.players[consume.owner]
                effect.setdefault('player_patches', {}).setdefault(player.id, {})['inventory'] = [
                    iid for iid in player.inventory if iid != consume.id]
            changed = {transition.plan: transition for transition in transitions
                       if transition.kind in ('start', 'end', 'cancel')}
            closing = {transition.plan for transition in transitions if transition.kind in ('end', 'cancel')}
            for player in self.game.players.values():
                known = player.progress.get('event_forecasts', {})
                if closing.intersection(known):
                    forecasts = deepcopy(known)
                    for pid in closing.intersection(known):
                        forecasts[pid]['final'] = self.forecast_outcome(draft.plans[pid])
                    effect.setdefault('player_patches', {}).setdefault(player.id, {}).setdefault('progress', {})[
                        'event_forecasts'] = forecasts
                reservation = player.progress.get('convoy_reservation')
                if reservation in changed:
                    plan = draft.plans[reservation]
                    effect.setdefault('player_patches', {}).setdefault(player.id, {}).setdefault('progress', {}).update({
                        'convoy_reservation': None,
                        'convoy_notice': self.text(plan, detailed=True)})
        return accepted

    def process(self, *, reconcile: bool = False) -> None:
        if self.commerce.pending:
            return
        now = self.now()
        cleanup = bool(self.effects.retired_slots(self.scheduler))
        live = self.scheduler.reserved()
        deadlines = [value for plan in live for value in (
            plan.starts_at-max([WARNING_SECONDS, *(effect.warning_seconds for effect in
                self.scheduler.effects(plan))]) if 'warning' not in plan.milestones
                and plan.template in self.content.events else plan.ends_at,
            plan.starts_at if plan.state == 'planned' else plan.ends_at,
            (plan.starts_at+plan.ends_at)/2 if 'mid' not in plan.milestones else plan.ends_at,
            plan.ends_at)]
        if (not reconcile and not cleanup and self.scheduler.last_roll == int(now//ROLL_SECONDS)
                and (not deadlines or min(deadlines) > now)):
            return
        from karst41.server.event_world import SourceUnavailable
        failed: dict[str, str] = {}
        # At most two published starts can fail. Rebuild from the committed
        # source each time so a failed proposal cannot keep a reward claim.
        for _ in range(MAX_RESERVED+1):
            draft = self.scheduler.fork()
            transitions = [draft.cancel(pid, now, reason) for pid, reason in failed.items()]
            if reconcile:
                for current in tuple(draft.reserved()):
                    signature = current.allocations.get('definition')
                    if current.template in self.content.events and signature and signature != self.definition(current):
                        transitions.append(draft.cancel(current.id, now,
                            'The authored event changes. Your earlier forecast is cancelled.'))
            transitions.extend(draft.advance(now, self.eligible))
            weights = {template.id: int(self.number(template.id, 'weight', template.weight, 1, 10))
                       for template in self.content.events.values()}
            plan = draft.roll(now, self.eligible, weights)
            if plan:
                try:
                    self.effects.allocate(draft, plan)
                    self.jobs.allocate(draft, plan)
                except ValueError as exc:
                    draft.discard_unpublished(plan.id)
                    self.diagnostics.append({'phase': 'reserve', 'event_id': plan.template,
                        'plan_id': plan.id, 'error': str(exc)})
            try:
                if cleanup or draft.record() != self.scheduler.record():
                    self.write(draft, transitions)
            except SourceUnavailable as exc:
                failed[exc.plan] = 'The event site becomes unavailable. Your forecast is cancelled.'
                self.diagnostics.append({'phase': 'start', 'event_id': draft.plans[exc.plan].template,
                    'plan_id': exc.plan, 'error': str(exc)})
                continue
            return

    def refresh(self) -> None:
        active = {plan.template for plan in self.active()}
        if active != self.lat.events:
            # Even a quiet, stationary street should get the news. Leave
            # the delta base, ongoing walks and menu revisions intact.
            self.sim.published.clear()
        self.lat.events = active
        self.core.npcs.spawners.enabled_events = active
        self.effects.refresh()

    def admin(self, command: str, args: dict[str, Any], reply: Callable[[Any], None]) -> None:
        if command == 'event.list':
            page = args.get('page', 1)
            if type(page) is not int or page < 1:
                reply({'ok': False, 'error': 'Choose a positive page.'})
                return
            plans = sorted(self.scheduler.plans.values(), key=lambda plan: plan.starts_at, reverse=True)
            pages = max(1, (len(plans)+99)//100)
            reply({'ok': True, 'plans': [asdict(plan) for plan in plans[(page-1)*100:page*100]],
                   'page': page, 'pages': pages, 'total': len(plans)})
            return
        def execute() -> None:
            try:
                draft = self.scheduler.fork()
                now = self.now()
                transitions = draft.advance(now, self.eligible)
                if command == 'event.force':
                    template = self.content.events.get(args.get('event'))
                    if template is None:
                        raise ValueError('Choose an authored event.')
                    seed = Random(f'{self.core.sessions.origin}:force:{now}:{draft.serial}').randrange(2**63)
                    plan = draft.reserve(template, now, seed, self.eligible, forced=True,
                        where=(args['where'],) if args.get('where') else None)
                    self.effects.allocate(draft, plan)
                    self.jobs.allocate(draft, plan)
                    transitions.extend(draft.advance(now, self.eligible))
                elif command == 'event.cancel':
                    pid = args.get('plan')
                    if pid not in draft.plans:
                        raise ValueError('Choose a committed plan.')
                    transitions.append(draft.cancel(pid, now, 'Operator cancellation.'))
                    plan = draft.plans[pid]
                else:
                    raise ValueError('Unknown event command.')
                if not self.write(draft, transitions, lambda success: reply(
                        {'ok': success, 'plan': asdict(plan)} if success else
                        {'ok': False, 'error': 'The event could not be saved. Nothing changes.'})):
                    raise ValueError('The city is busy. Try again.')
            except ValueError as exc:
                reply({'ok': False, 'error': str(exc)})
        self.commerce.enqueue_player(execute)

    def tick(self, ctx: TickContext) -> None:
        if ctx.tick-self.last_tick >= TICK_HZ:
            self.last_tick = ctx.tick
            self.process()
            self.refresh()
        self.views.tick(ctx)
