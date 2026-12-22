"""Authoritative forecast menus and public event summaries, game 12."""

from karst41.server.interaction import Interaction
from dataclasses import dataclass
from copy import deepcopy
from math import ceil
from typing import Any

from karst41.server.clock import TICK_HZ
from karst41.server.events import Plan
from karst41.server.rules.events import SURGE_MAGNITUDE
from karst41.server.views.by_street import period
from karst41.server.event_forecast import QUIET, QUIET_NAME, soon
from karst41.server.event_forecasts import remember
from karst41.server.factions import perk
from karst41.server.items import ItemInstance
from karst41.server.loop import TickContext
from karst41.server.manifest import INBOUND, Manifest, freight_wait
from karst41.content.schema import Exit
from karst41.server.protocol import Frame
from karst41.server.sessions import Session
from karst41.server.wake import menu

CUSTOMS = 'WARDENS  /  CURFEW'
PAGE_ROWS = 12  # Same bounded menu pages as S23 / architecture 5.4.


@dataclass
class Panel:
    opened: int
    chart: bool = False
    cursor: int = 0
    selected: str = ''
    held: bool = False
    freight: Manifest | None = None
    before_form: int = -1


class Views:
    def __init__(self, owner: Any) -> None:
        self.owner = owner
        self.menus: dict[str, Panel] = {}

    def verb(self, session: Session, exit: Exit) -> str:
        """A door which will refuse passage does not say 'go to'."""
        plan, form = self.owner.inbound(session, exit)
        if not plan:
            return ''
        if not form:
            return 'check gate to'
        return 'show papers for' if form.filed(self.owner.game.players[session.player_id]) else 'request entry to'

    def grille(self, session: Session, body: dict[str, Any]) -> None:
        """Only for the same public exit already in the caller's E focus."""
        owner = self.owner
        focus = body.get('focus')
        street = body.get('street')
        if not focus or not street or focus['id'] not in body.get('escape', {}).get('routes', ()):
            return
        avatar = owner.sim.avatars.get(session.user_id)
        if not avatar or avatar.travel:
            return
        exit = next((e for e in owner.content.zones[avatar.zone].meta.exits
                     if not e.hidden and e.id == focus['id']), None)
        if not exit:
            return
        plan, form = owner.inbound(session, exit)
        if not plan:
            return
        if form:
            line = ('Your name is on the slip. One entry.' if form.filed(owner.game.players[session.player_id])
                    else 'The clerk points to a line marked FREIGHT.')
        elif exit.kind == 'tram':
            line = 'No passengers. Try the Plaza gate on foot.'
        else:
            line = (freight_wait(owner, session, exit, plan.id, plan.ends_at)
                    or 'Gate opens '+self.remaining(plan.ends_at)+'.')
        street.update(scene='scene-checkpoint', glance=line)

    def checkpoint(self, session: Session, exit: Exit, reason: str) -> None:
        """Only attempting the actual crossing can offer a form."""
        owner = self.owner
        if reason == INBOUND:
            plan, form = owner.inbound(session, exit)
            if form:
                self.menus[session.id] = Panel(owner.clock.now_tick(), freight=form,
                                               before_form=session.view_revision)
                return
            if plan and (wait := freight_wait(owner, session, exit, plan.id, plan.ends_at)):
                reason = "Curfew. " + wait
        owner.sim.log(session, reason)

    def verify(self, session: Session, form: Manifest) -> bool:
        owner = self.owner
        avatar = owner.sim.avatars.get(session.user_id)
        return bool(avatar and not avatar.travel and avatar.zone == form.source
                    and form.exit in owner.world.zones[form.source].template.meta.exits
                    and max(abs(a - b) for a, b in zip(avatar.actor.position, form.exit.tile)) <= 1
                    and (form.source, form.exit.id) not in owner.sim.locked_exits
                    and owner.sim.travel_refusal(session, form.exit) == INBOUND
                    and owner.inbound(session, form.exit)[1] == form)

    def remaining(self, ends: float) -> str:
        # The street clock is local. Show a duration beside the UTC stamp.
        minutes = ceil(max(0, ends - self.owner.now()) / 60)
        return f'in {minutes} min ({self.owner.time(ends)})'

    def paper(self, session: Session, form: Manifest) -> dict[str, Any]:
        text = ('"No passengers. I can put you down as Sablier property."\n'
                'One entry here for this leg. No fee. It stays on your record.\n'
                f'Curfew lifts {self.remaining(form.ends)}. You can wait.')
        body = menu(CUSTOMS, [], 0, text, 'F signs  Esc/B leaves the form blank')
        body.update(kind='talker', actions=[{'key': 'f', 'label': 'Sign as freight'}],
                    still={'picture': 'scene-manifest', 'title': 'Cargo   /   '+form.task,
                           'reader': self.owner.game.players[session.player_id].name})
        return body

    def sign(self, session: Session, panel: Panel, form: Manifest) -> None:
        owner = self.owner
        player = owner.game.players[session.player_id]
        if not self.verify(session, form):
            self.close(session)
            return
        progress = deepcopy(player.progress)
        progress.setdefault('freight', {})[form.leg] = form.route()

        def committed(success: bool) -> None:
            if success:
                if self.menus.get(session.id) is panel:
                    self.close(session)
                if session.player_id == player.id and not session.closed:
                    owner.sim.log(session, 'Filed as freight. The pen is still warm. Use the same gate to enter.')
            elif not session.closed:
                owner.commerce.toast(session, 'No stamp. The form did not save.')

        if not owner.commerce.settle(player, {'progress': progress}, owner.commerce.items,
                                     owner.commerce.caches, owner.commerce.serial, committed):
            raise ValueError('The stamp is busy. The form can wait.')

    def chart(self, pid: str) -> bool:
        player = self.owner.game.players[pid]
        return any(iid in self.owner.commerce.items
            and self.owner.commerce.items[iid].owner == pid
            and self.owner.commerce.items[iid].template == 'key_ringfall_chart'
            for iid in player.inventory)

    def access(self, session: Session, panel: Panel) -> None:
        if form := panel.freight:
            if not self.verify(session, form):
                raise ValueError('The checkpoint has changed. Check the gate again.')
        elif panel.chart:
            if not self.owner.commerce.ready(session) or not self.chart(session.player_id):
                raise ValueError('Keep the chart with your body to read it.')
        else:
            self.owner.core.market.terminal(session)

    def open(self, session: Session, *, chart: bool = False) -> None:
        panel = Panel(self.owner.clock.now_tick(), chart)
        self.access(session, panel)
        self.menus[session.id] = panel
        if chart:
            plans = [plan for plan in self.owner.scheduler.reserved() if plan.template == 'ring-fall']
            if plans:
                self.read(session, panel, min(plans, key=lambda plan: plan.starts_at))
            else:
                self.owner.commerce.toast(session, 'No committed Ring-fall is announced. Your chart remains.')

    def close(self, session: Session) -> None:
        self.menus.pop(session.id, None)
        self.owner.sim.external_views.pop(session.id, None)
        if avatar := self.owner.sim.avatars.get(session.user_id):
            self.owner.sim.reset_view(session, avatar)

    def plans(self, session: Session, panel: Panel) -> list[Plan]:
        saved = self.owner.game.players[session.player_id].progress.get('event_forecasts', {})
        if panel.held:
            plans = [self.owner.scheduler.plans[pid] for pid in saved if pid in self.owner.scheduler.plans]
        else:
            plans = list(self.owner.scheduler.reserved())
            present = {plan.id for plan in plans}
            plans += [self.owner.scheduler.plans[pid] for pid in saved
                      if pid not in present and pid in self.owner.scheduler.plans]
        return sorted(plans, key=lambda plan: (plan.starts_at, plan.id))

    def ring_known(self, session: Session, plan: Plan) -> bool:
        """Whether this caller may read a Ring-fall's ring: a carried chart, the
        Ferrymen perk, or the impact warning. A forecast bought or lifted from
        Vesper never names it (#316, 7386824397)."""
        owner = self.owner
        player = owner.game.players[session.player_id]
        return self.chart(player.id) or perk(player, 'ferrymen') or owner.now() >= plan.starts_at-5

    def held_detail(self, session: Session, plan: Plan) -> bool:
        """#316: a held read from Vesper keeps her detail for this plan."""
        known = self.owner.game.players[session.player_id].progress.get('event_forecasts', {})
        return bool(known.get(plan.id, {}).get('detailed'))

    def shown(self, session: Session, plan: Plan) -> str:
        """The plan's line for this caller, with the relative time (7387052125)."""
        ring = self.ring_known(session, plan) if plan.template == 'ring-fall' else None
        return self.owner.text(plan, detailed=self.detailed(session, plan), ring=ring, relative=True)

    def starts(self, plan: Plan) -> str:
        """The Starts UTC cell, with the relative time."""
        return self.owner.cell(plan.starts_at)+self.owner.relative(plan)

    def detailed(self, session: Session, plan: Plan) -> bool:
        owner = self.owner
        player = owner.game.players[session.player_id]
        if self.held_detail(session, plan):
            return True
        if plan.template == 'ring-fall':
            return self.ring_known(session, plan)
        if plan.template == 'choir-surge':
            return perk(player, 'choir') or any(
                owner.commerce.items.get(iid) and owner.commerce.items[iid].template == 'imp_res_tenant_ear'
                for iid in player.implants.values()) or plan.state != 'planned'
        return True

    def read(self, session: Session, panel: Panel, plan: Plan) -> None:
        self.access(session, panel)
        owner = self.owner
        ring = self.ring_known(session, plan) if plan.template == 'ring-fall' else None
        text = owner.text(plan, detailed=self.detailed(session, plan), ring=ring)
        record = {'revision': plan.revision, 'text': text}
        if self.held_detail(session, plan):
            record['detailed'] = True  # #316: rereading at a terminal keeps her detail.
        if not plan.live:
            record['final'] = owner.forecast_outcome(plan)
        self.save(session, panel, plan.id, record)

    def save(self, session: Session, panel: Panel, pid: str, record: dict[str, Any]) -> None:
        owner, player = self.owner, self.owner.game.players[session.player_id]
        progress = deepcopy(player.progress)
        known = progress.setdefault('event_forecasts', {})
        previous = {key: value for key, value in known.get(pid, {}).items() if key != 'read_at'}
        if previous == record:
            panel.selected = pid
            return
        remember(progress, pid, record, owner.now())
        def committed(success: bool) -> None:
            if success and self.menus.get(session.id) is panel:
                panel.selected = pid
            elif not success:
                owner.commerce.toast(session, 'The forecast could not be saved. Read it again.')
        if not owner.commerce.settle(player, {'progress': progress}, owner.commerce.items,
                owner.commerce.caches, owner.commerce.serial, committed):
            raise ValueError('The city is busy. Read the forecast again.')

    def use(self, session: Session, item: ItemInstance) -> bool:
        if item.template != 'key_ringfall_chart':
            return False
        self.owner.commerce.close(session)
        self.open(session, chart=True)
        return True

    def body(self, session: Session, panel: Panel) -> dict[str, Any]:
        if panel.freight:
            return self.paper(session, panel.freight)
        if panel.held:
            return self.held_body(session, panel)
        owner = self.owner
        plans = self.plans(session, panel)
        panel.cursor = min(panel.cursor, max(0, len(plans)-1))
        start = panel.cursor//PAGE_ROWS*PAGE_ROWS
        selected = owner.scheduler.plans.get(panel.selected) if panel.selected else (
            plans[panel.cursor] if plans else None)
        detail = (self.shown(session, selected) if selected else
            'No committed event is announced. Ordinary work remains open.')
        if not selected and (quiet := self.quiet_line(session)):
            detail += '\n'+quiet
        notice = owner.game.players[session.player_id].progress.get('convoy_notice')
        if notice:
            detail += '\nYour reservation: '+notice
        if selected:
            saved = owner.game.players[session.player_id].progress.get('event_forecasts', {}).get(selected.id)
            if saved and saved['revision'] != selected.revision:
                detail = 'Your forecast changes.\n'+detail
            if selected.template == 'ring-fall' and not self.ring_known(session, selected):
                detail += '\nKin reads the ring free. A carried chart also names it. Impact warnings remain public.'
            if selected.allocations.get('route') and selected.state == 'active':
                route = owner.content.routes.get(selected.allocations['route'])
                if route:
                    detail += '\nRoute: '+' -> '.join(owner.place(point.zone) for point in route.waypoints)
        rows = [{'id': plan.id, 'cells': [owner.content.events[plan.template].name
                    if plan.template in owner.content.events else plan.template,
                    plan.state, self.starts(plan)]} for plan in plans[start:start+PAGE_ROWS]]
        if panel.selected and selected:
            rows = [{'id': selected.id, 'cells': [owner.content.events[selected.template].name
                if selected.template in owner.content.events else selected.template, selected.state]}]
        body = menu('YOUR FORECASTS' if panel.held else 'CITY FORECASTS',
            rows or [{'id': '', 'cells': ['No announced plans.']}],
            0 if panel.selected else panel.cursor-start, detail,
            'R read  H held forecasts  Esc/B returns')
        body['actions'] = [{'key': 'r', 'label': 'read'}, {'key': 'h', 'label': 'held forecasts'}]
        body['columns'] = ['Event', 'State', 'Starts UTC']
        body['page'], body['pages'] = start//PAGE_ROWS+1, max(1, (len(plans)+PAGE_ROWS-1)//PAGE_ROWS)
        return body

    def quiet_line(self, session: Session) -> str:
        """#316 (7387052125): under "No committed event is announced.", the
        caller's quiet read while it still holds."""
        held = self.owner.game.players[session.player_id].progress.get('event_forecasts', {}).get(QUIET)
        if held and self.owner.forecasts.quiet_state(held) == QUIET:
            return self.owner.forecasts.quiet_text(held['until'], relative=True)
        return ''

    def held_ids(self, session: Session) -> list[str]:
        known = self.owner.game.players[session.player_id].progress.get('event_forecasts', {})
        return sorted(known, key=lambda pid: (known[pid].get('read_at', 0), pid), reverse=True)

    def ids(self, session: Session, panel: Panel) -> list[str]:
        return self.held_ids(session) if panel.held else [plan.id for plan in self.plans(session, panel)]

    def held_body(self, session: Session, panel: Panel) -> dict[str, Any]:
        owner = self.owner
        known = owner.game.players[session.player_id].progress.get('event_forecasts', {})
        ids = self.held_ids(session)
        panel.cursor = min(panel.cursor, max(0, len(ids)-1))
        start = panel.cursor//PAGE_ROWS*PAGE_ROWS
        pid = panel.selected if panel.selected in known else (ids[panel.cursor] if ids else '')
        forecasts = owner.forecasts
        def fields(pid: str) -> tuple[str, str, float | None]:
            if pid == QUIET:
                return QUIET_NAME, forecasts.quiet_state(known[pid]), known[pid].get('until')
            current = owner.scheduler.plans.get(pid)
            final = known[pid].get('final', {})
            name = owner.content.events[current.template].name if current and current.template in owner.content.events else (
                final.get('name') or known[pid]['text'].partition(':')[0])
            return name, current.state if current else final.get('state', 'closed'), (
                current.starts_at if current else final.get('starts_at'))
        detail = 'No forecast is saved. Read an announced plan first.'
        if pid == QUIET:
            saved = known[pid]
            state = forecasts.quiet_state(saved)
            detail = (('Your forecast changes.\n' if state == 'changed' else '')
                      + forecasts.quiet_text(saved['until'], relative=state == QUIET)
                      + '\nRead '+owner.time(saved.get('read_at', 0))+'.')
        elif pid:
            saved = known[pid]
            current = owner.scheduler.plans.get(pid)
            final = saved.get('final', {})
            detail = self.shown(session, current) if current else (
                final.get('text') or saved['text']+'\nThis older outcome is no longer in city history.')
            revision = current.revision if current else final.get('revision', saved['revision'])
            if revision != saved['revision']:
                detail = 'Your forecast changes.\n'+detail
        shown = [pid] if panel.selected and pid else ids[start:start+PAGE_ROWS]
        rows = []
        for entry in shown:
            name, state, starts = fields(entry)
            current = owner.scheduler.plans.get(entry)
            later = (owner.relative(current) if current else
                     f' (in {soon(starts-owner.now())})' if entry == QUIET and state == QUIET else '')
            rows.append({'id': entry, 'cells': [name, state, owner.cell(starts)+later if starts is not None else '']})
        body = menu('YOUR RECENT FORECASTS', rows or [{'id': '', 'cells': ['No saved plans.']}],
            0 if panel.selected else panel.cursor-start, detail, 'R read  H city forecasts  Esc/B returns')
        body['actions'] = [{'key': 'r', 'label': 'read'}, {'key': 'h', 'label': 'city forecasts'}]
        body['columns'] = ['Event', 'State', 'Starts UTC']
        body['page'], body['pages'] = start//PAGE_ROWS+1, max(1, (len(ids)+PAGE_ROWS-1)//PAGE_ROWS)
        return body

    def interaction(self, session: Session, frame: Frame) -> Interaction | None:
        return Interaction() if session.id in self.menus else None

    def input(self, session: Session, frame: Frame, tick: int, *, interaction: Interaction | None = None) -> bool:
        name = frame.data.get('name') if frame.type == 'intent' else ''
        key = str(frame.data.get('k', '')).lower() if frame.type == 'key' else ''
        if name == 'event.open':
            try:
                self.open(session)
            except ValueError as exc:
                self.owner.commerce.toast(session, str(exc))
            return True
        panel = self.menus.get(session.id)
        if panel is None:
            return False
        try:
            if name == 'menu_close' or key in ('escape', 'b'):
                if panel.selected:
                    panel.selected = ''
                else:
                    self.close(session)
                return True
            self.access(session, panel)
            args = frame.data.get('args', {})
            if form := panel.freight:
                # A repeating combat key is never a signature. Only the
                # displayed F on this actual form can file a waybill.
                rev = frame.data.get('expected_revision')
                if (name == 'menu_select' and args.get('key') == 'f' and args.get('row') == ''
                        and type(rev) is int and rev > panel.before_form and session.fresh(rev)
                        and session.menus.get(rev) == ('menu', CUSTOMS)):
                    self.sign(session, panel, form)
                return True
            if name == 'menu_cursor' and not panel.selected:
                delta = args.get('delta', 0)
                if type(delta) is int:
                    panel.cursor = max(0, min(panel.cursor+delta, len(self.ids(session, panel))-1))
            elif name == 'menu_select' or key:
                if name == 'menu_select' and not session.fresh(frame.data.get('expected_revision')):
                    return True
                action = str(args.get('key', 'enter')).lower() if name == 'menu_select' else key
                if action == 'h':
                    panel.held, panel.cursor, panel.selected = not panel.held, 0, ''
                elif action in ('r', 'enter'):
                    ids = self.ids(session, panel)
                    pid = panel.selected or (ids[min(panel.cursor, len(ids)-1)] if ids else '')
                    if pid and (name != 'menu_select' or args.get('row') == pid):
                        if plan := self.owner.scheduler.plans.get(pid):
                            self.read(session, panel, plan)
                        elif pid == QUIET:
                            pass  # #316: a quiet read is kept as read; rereading would hide a change.
                        elif panel.held:
                            saved = self.owner.game.players[session.player_id].progress['event_forecasts'][pid]
                            record = {key: value for key, value in saved.items() if key != 'read_at'}
                            if final := record.get('final'):
                                record.update(revision=final['revision'], text=final['text'])
                            self.save(session, panel, pid, record)
        except (ValueError, KeyError) as exc:
            self.owner.commerce.toast(session, str(exc))
        return True

    def song(self, session: Session, body: dict[str, Any]) -> dict[str, Any]:
        """One shared note in the Lattice. What it shakes depends on the street.
        Use the street's existing observation clock, never a new heartbeat.
        """
        owner = self.owner
        zone = body.get('me', {}).get('zone', '') if 'viewport' in body else ''
        look = owner.content.looks.get(zone)
        beat = period(owner.clock.now_tick(), zone) % 3
        player = owner.game.players.get(session.player_id)
        told = player.progress.get('told', {}) if player else {}
        if look and look.song and beat != 2:
            line = look.song[beat]
        elif not zone and beat != 2:
            line = ("One note. Every cell. All at once." if not beat else
                    f"Cantor hymns give {SURGE_MAGNITUDE-1:.0%} more aid.")
        elif 'hum' not in told.get('sound-check', ()):
            line = "Catch it at the stage on Sodium Row."
        elif 'glass' not in told.get('row-choir-listener', ()):
            line = "Hum it to a listener at the Quarter Tone."
        else:
            line = "Now you can pick out the other note."
        return {'beat': beat, 'line': line}

    def decorate(self, session: Session, body: dict[str, Any]) -> None:
        owner = self.owner
        plans = [plan for plan in owner.scheduler.reserved()
                 if plan.ends_at > owner.now() and (plan.state == 'active' or 'warning' in plan.milestones)]
        summaries = []
        for plan in plans:
            warning = max(0, owner.warning_until.get(plan.id, 0)-owner.clock.now_tick())/TICK_HZ
            remaining = max(0, plan.ends_at-owner.now())
            name = owner.content.events[plan.template].name
            summary = f'{name} !{ceil(warning)}s' if warning else f'{name} {ceil(remaining/60)}m'
            summaries.append({'id': plan.id, 'revision': plan.revision, 'state': plan.state,
                'warning': warning, 'remaining': remaining, 'summary': summary,
                'scope': [owner.place(place) for place in plan.where]})
        body['event'] = {'plans': summaries} if summaries else None
        if summaries and any(p.template == 'choir-surge' for p, _ in owner.each('ability_magnitude')):
            body['event']['song'] = self.song(session, body)
        if summaries and 'viewport' in body:
            self.grille(session, body)

    def tick(self, ctx: TickContext) -> None:
        for sid, panel in tuple(self.menus.items()):
            session = self.owner.core.sessions.active.get(sid)
            if session is None or session.closed:
                self.menus.pop(sid, None)
                self.owner.sim.external_views.pop(sid, None)
                continue
            try:
                self.access(session, panel)
            except ValueError:
                self.close(session)
                continue
            self.owner.sim.external_views[sid] = 'menu', self.body(session, panel)
