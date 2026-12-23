"""UI 11: server-owned contract cards, consent and acquired evidence."""

from karst41.server.interaction import Interaction, interact, object_interaction
from dataclasses import dataclass
from math import ceil
from collections import Counter
from types import SimpleNamespace
from typing import Any

from karst41.content.schema import ContractTemplate, Inscription, Keepsake
from karst41.hints import keymap_named, resolve_keys
from karst41.layout import compute as screen_layout, paper_lines
from karst41.server import kit
from karst41.server.contracts import crew_paper, postings
from karst41.server.contracts.engine import Instance, Payment, target_key
from karst41.server.contracts.requirements import describe as describe_requirement
from karst41.server.protocol import Frame
from karst41.server.combat import reprint
from karst41.server.rules.combat import CACHE_SECONDS
from karst41.server.lattice.copies import copies
from karst41.server.commerce import CommerceMenu
from karst41.server.sessions import Session
from karst41.server.wake import menu
from karst41.server.world.city import Bookmark
from karst41.server.world.simulation import MENU_TIMEOUT_SECONDS
from karst41.server.clock import TICK_HZ
from karst41.server.crews import GUARD_SECONDS
from karst41.server.npcs.templates import SUBDUE_SHOCK


@dataclass
class Panel:
    opened: int
    target: str = ''
    handler: str = ''
    tab: str = 'jobs'
    cursor: int = 0
    page: int = 0
    confirmation: tuple[str, str, str] | None = None
    prose: bool = False
    submitted: str = ''
    """A local turn-in, or a copy delivered to this board after commit."""
    reading: str = ''
    brief: str = ''
    writing: str = ''
    return_row: int = 0

    def follow(self, rows: list[dict[str, Any]]) -> None:
        """A proposal or a new record can slip in above the paper in
        our hand. Follow only an exact surviving ID.
        """
        if self.reading and self.tab in ('jobs', 'journal') and not self.confirmation:
            self.cursor = next((i for i, row in enumerate(rows) if row['id'] == self.reading), self.cursor)

    def put_down_pen(self) -> None:
        self.writing, self.cursor, self.page = '', self.return_row, 0


# S48e finding 2: the board action's word, by stage (presentation lead's table;
# the same at 80x24 and 132x50).
GRANTED_LABELS = {('fetch', 'delivered'): 'hand over', ('fetch', 'carried'): 'take',
                  'survey': 'inspect', 'plant': 'plant'}


def granted_label(stage: Any) -> str | None:
    return GRANTED_LABELS.get((stage.verb, stage.completion)) or GRANTED_LABELS.get(stage.verb)


def takes_turnin(handler: str, instance: Instance) -> bool:
    return handler == instance.giver or (handler == 'vesper' and not instance.service)


# S48e (presentation lead, ruling (a)): a faction's name and its number stay on
# one row. The detail wrap keeps this space whole and shows a plain space.
KEEP = chr(0xA0)  # A no-break space.


def payment(payment: Payment, content: Any) -> str:
    """A reward in display names only (ruling (a)): factions by their short
    name, or "+5 with every faction" when every faction moves alike; items and
    programs by name."""
    text = f'{payment.chits} chits; {payment.xp} XP'
    standing = payment.standing
    if standing:
        values = set(standing.values())
        if set(standing) == set(content.factions) and len(values) == 1:
            text += f'; {values.pop():+d}{KEEP}with{KEEP}every{KEEP}faction'
        else:
            text += '; ' + ', '.join(f'{name_of(content.factions, fid, "short")}{KEEP}{value:+d}'
                                     for fid, value in standing.items())
    names = [*(name_of(content.items, i) for i in payment.items),
             *(name_of(content.programs, p) for p in payment.programs)]
    if names:
        text += '; '+', '.join(names)
    return text


def name_of(table: Any, key: str, field: str = 'name') -> str:
    """A content entry's display name. Validated content always has one; an
    unknown key (a broken override) falls back to the key rather than fail."""
    entry = table.get(key)
    return getattr(entry, field, None) or key if entry is not None else key


def consequences(job: Any) -> list[str]:
    lines = [job.consequence] if job.consequence else []
    if job.branch_group and job.branch:
        lines.append(f'Personal choice: {job.branch}. The other {job.branch_group} route closes.')
    if job.permit_scope:
        permit = job.permit_scope
        lines.append(f'Effect: {permit.kind} at {permit.target}; {permit.expiry_seconds} s.')
    return lines


class Panels:
    def __init__(self, owner: Any) -> None:
        self.owner, self.game, self.sim = owner, owner.game, owner.sim
        self.menus: dict[str, Panel] = {}
        self.requests: dict[str, list[str]] = {}

    def station(self, session: Session, target: str) -> str:
        if not self.owner.commerce.ready(session):
            raise ValueError('Return to your body before visiting a contract board.')
        obj = self.owner.commerce.nearby(session, target)
        handler = obj.spec.params.get('contract_handler', '')
        if handler not in (*self.owner.content.factions, 'vesper'):
            raise ValueError('That object is not a commissioned contract board.')
        if reason := self.owner.commerce.service_refusal(session, handler):
            raise ValueError(reason)  # S44: Vesper's board closes to a Mark.
        return handler

    def close(self, session: Session) -> None:
        self.menus.pop(session.id, None)
        self.owner.commerce.reach.pop(session.id, None)  # S48e: a talk page's reach closes with its menu.
        self.sim.external_views.pop(session.id, None)
        self.sim.published.pop(session.id, None)
        session.needs_full_view = True

    def granted(self, session: Session, panel: Panel, instance: Instance) -> tuple[Any, str] | None:
        """S48e finding 2 (technical lead, option A): on a board opened through a
        talker-reach grant, the caller's current stage at that talker's counter
        (its target and the board action's word), else None."""
        owner, pid = self.owner, session.player_id
        if (instance.state != 'active' or pid in instance.withdrawn or not panel.target
                or pid not in {p.player for p in instance.roster}):
            return None
        stage = instance.stages[instance.index].stage
        if owner.actions.empty_delivery(owner.game.players[pid], instance, stage):
            return None
        label = granted_label(stage)
        actor = owner.game.combat.actor(owner.game.players[pid])
        target = next((t for t in instance.stages[instance.index].targets
                       if t.kind == 'zone_object' and t.object == panel.target), None)
        if label is None or target is None or not owner.actions.granted(session, actor, target):
            return None
        return target, label

    def place(self, target: Any, with_item: bool = True, *, short: bool = False) -> str:
        """S48e (presentation lead, item a): where an objective is, in display
        names only, the most specific first and the zone last. A name equal to
        one already shown (a counter named for its room) shows once; a field
        with no display name (a tile, a sector) is dropped, never shown as an id.
        An item leads when shown (`with_item`): a Next line shows it only for a
        stage with no label, and a supply's source never does."""
        content = self.owner.content
        get = lambda key: getattr(target, key, None)
        zone = content.zones.get(get('zone') or '')
        core = content.cores.get(get('core') or '')
        room = next((r for r in core.rooms if r.id == get('room')), None) if core else None
        bands = content.silt.bands if content.silt else ()
        band = next((b for b in bands if b.id == get('band')), None)
        obj = next((o for o in zone.meta.objects if o.id == get('object')), None) if zone else None
        npc = content.npcs.get(get('npc') or '')
        item = content.items.get(get('item') or '') if with_item else None
        data = next((d for d in (*(room.data if room else ()), *(band.data if band else ()))
                     if d.id == get('data')), None)
        cell = next((cell for sector in content.sectors.values() for cell in sector.cells
                     if cell.id == get('cell')), None) if get('cell') else None
        shown: list[str] = []
        address = obj.params.get('name') if obj else None
        person = npc.name if npc and npc.presents is None else None  # Keep a cover's real name out.
        if address and person and get('kind') == 'npc' and not short and address != person:
            # At pickup the count belongs to the unit, never the counter.
            address, person = f'{person} at {address}', None
        for name in (item.name if item else None, address, person,
                     data.label if data else None,
                     cell.label if cell else None, room.label if room else None, core.name if core else None,
                     band.name if band else None, zone.meta.name if zone else None):
            if name and name not in shown:
                shown.append(name)
        return shown[0] if short and shown else ', '.join(shown)

    def next_line(self, stage: Any, target: Any) -> str:
        """The card's Next line. The item shows in the place part only when the
        stage has no label of its own to name it (presentation lead)."""
        where = self.place(target, with_item=not stage.label)
        return 'Next: '+(stage.label or stage.verb)+('; '+where if where else '')

    def board_of(self, giver: str) -> str:
        """S48e (item a): a giver's board by display name: a faction's short
        name, else the talker's (Vesper)."""
        content = self.owner.content
        faction = content.factions.get(giver)
        talker = content.dialogue.get(giver)
        name = faction.short if faction else talker.name if talker else ''
        if not name:
            return 'the board'
        return name+("'" if name.endswith('s') else "'s")+' board'

    def turn_in(self, instance: Instance) -> str:
        """Where a completed job is turned in, in the panel's words. The HUD's
        turn-in objective uses this same text (#364 7386203692)."""
        template = self.owner.content.contracts.get(getattr(instance, 'template', ''))
        if template and template.signing:
            return 'Collect from '+template.signing.where
        if (template and template.post_route and not instance.story and not instance.service
                and instance.giver != 'vesper'):
            first = self.owner.turnin_named(instance)[0]
            if first != 'vesper':
                zone = next(z for z, h, _ in self.owner.contract_boards() if h == first)
                address = self.owner.content.zones[zone].meta.name
                return f'Collect at the {address} desk or the Tin Halo'
            return 'Collect at the Tin Halo work board'
        board = self.board_of(instance.giver)
        return 'return to '+(board if instance.story or instance.service else 'the Tin Halo or '+board)

    def keepsakes(self, pid: str) -> dict[str, Keepsake]:
        """Only this reader's saved replies can put a print in the book."""
        items: dict[str, Keepsake] = {}
        progress = self.game.players[pid].progress
        content = self.owner.content
        for voice, replies in progress.get('told', {}).items():
            speaker = content.dialogue.get(voice)
            if speaker and content.active('dialogue', voice):
                for offer in speaker.offers:
                    if offer.keepsake and offer.ref in replies:
                        items['print:'+voice+':'+offer.ref] = offer.keepsake
        # Saves sort dictionary keys. Keep the order of the visits to the
        # printer separately. It can never put a new print in the book.
        # Older books have no dates. File those first in a stable order.
        order = dict.fromkeys(k for k in progress.get('print_order', ()) if k in items)
        earlier = sorted(items.keys() - order.keys())
        return {key: items[key] for key in (*earlier, *order)}

    def papers(self, pid: str) -> list[dict[str, Any]]:
        """Only papers the caller has actually acquired. Bind presentation
        to both the evidence id and the source on the old slip. Never swap
        in a new observation, claim, next action or acquisition site.
        """
        owner, player = self.owner, self.game.players[pid]
        rows = []
        records = owner.state.journal.get(pid, {})
        for eid, record in sorted(records.items(), key=lambda pair: pair[1].get('observed_at', 0)):
            item = owner.content.evidence.get(eid)
            matches = item and item.asset == record['asset']
            title = item.heading if matches and item.heading else record['observation']
            rows.append({'id': eid, 'cells': ['Record', title], 'cover': item.cover if matches else ''})
        rows.extend({'id': key, 'cells': ['Copy', copy.name], 'cover': copy.cover}
                    for key, copy in copies(player, owner.content).items())
        rows.extend({'id': key, 'cells': ['Print', item.title], 'cover': item.picture}
                    for key, item in self.keepsakes(pid).items())
        if player.progress.get('last_decant'):
            rows.append({'id': 'receipt:decant', 'cells': ['Sablier', 'Last decant']})
        if owner.effects.patrols(pid):
            rows.append({'id': 'intel:patrol', 'cells': ['Report', 'Published patrol telemetry']})
        return rows

    def open_journal(self, pid: str, panel: Panel) -> None:
        """Open on the last dated paper, once. Never reorder or grant one."""
        progress = self.game.players[pid].progress
        latest = progress.get('journal_latest', {})
        records = self.owner.state.journal.get(pid, {})
        panel.tab, panel.reading, panel.cursor = 'journal', '', 0
        panel.prose, panel.page = False, 0
        newest = float('-inf')
        for index, row in enumerate(self.papers(pid)):
            key = row['id']
            if key in records:
                at = records[key].get('observed_at')
            elif key == 'receipt:decant' and 'expires' in progress['last_decant']:
                at = progress['last_decant']['expires'] - CACHE_SECONDS
            elif key.startswith(('print:', 'copy:')) and key == latest.get('id'):
                at = latest.get('at')
            else:
                continue
            if type(at) in (float, int) and at > newest:
                panel.cursor, panel.reading, newest = index, key, at

    def rows(self, session: Session, panel: Panel) -> list[dict[str, Any]]:
        owner, pid = self.owner, session.player_id
        if panel.tab == 'journal':
            return self.papers(pid)
        result = [{'id': p.id, 'cells': ['Proposal', owner.content.contracts[p.offer.template].name or p.offer.template]}
                  for p in owner.proposals.values() if pid in p.roster and panel.tab == 'jobs']
        for iid, job in owner.state.engine.instances.items():
            if pid not in {p.player for p in job.roster}:
                continue
            retired = job.state == 'turned_in' or (pid in job.withdrawn and (job.service or job.state == 'complete' or job.failure == 'expired'))
            if retired != (panel.tab == 'done'):
                continue
            name = owner.content.contracts[job.template].name or job.template
            # The book belongs to one worker. A crew can file a job
            # without a particular participant collecting anything.
            if pid in job.withdrawn:
                stamp = 'withdrawn'
            elif pid in job.paid:
                stamp = 'Paid'
            elif job.state == 'turned_in':
                stamp = 'Unpaid'
            elif job.state == 'complete':
                stamp = 'Ready'
            elif job.state == 'active' and (
                    owner.content.contracts[job.template].signing or owner.content.contracts[job.template].post_route):
                stamp = 'Signed'
                if len(job.stages) > 1:
                    stamp += f' {job.index+1}/{len(job.stages)}'
            else:
                stamp = job.state.capitalize()
            result.append({'id': iid, 'cells': [stamp, name]})
        if panel.handler and panel.tab == 'jobs':
            self.station(session, panel.target)
            actor = owner.game.combat.actor(owner.game.players[pid])
            for sid, node in owner.state.services.nodes.items():
                service = owner.content.services[sid]
                if service.zone == actor.zone and owner.content.contracts[service.contract].giver == panel.handler:
                    result.append({'id': 'service:'+sid, 'cells': [node.state, service.name]})
            for tid, job in owner.state.engine.templates.items():
                if (job.story and (job.giver == panel.handler or panel.handler == 'vesper' and not job.service)
                        and tid not in owner.state.engine.completed.get(pid, set())
                        and not owner.state.engine.helper_for(job, pid)
                        and not (job.signing and any(p.offer.template == tid and pid in p.roster
                                                    and len(p.roster) > 1 for p in owner.proposals.values()))
                        and not owner.requirements(pid, job, broker=panel.handler == 'vesper')
                        and not any(j.template == tid and j.state != 'turned_in' and pid in {p.player for p in j.roster}
                                    for j in owner.state.engine.instances.values())):
                    result.append({'id': tid, 'cells': ['Story', job.name or job.id]})
            for slot, offer in enumerate(owner.offers(panel.handler), 1):
                job = owner.state.engine.templates[offer.template]
                label = f'Slip {slot}' if job.post_route else 'Offer'
                result.append({'id': offer.id, 'cells': [label, job.name or job.id]})
        return result

    def open_board(self, session: Session, tick: int, target: str) -> None:
        """Start past a quiet notice. Never move a row under a reader."""
        panel = Panel(tick, target, self.station(session, target))
        rows = self.rows(session, panel)
        if rows and rows[0]['id'].startswith('service:'):
            for index, row in enumerate(rows):
                _, keys = self.card(session, panel, row['id'])
                if any(k['key'] in ('1', 'a', 'c') for k in keys):
                    panel.cursor = index
                    break
        self.menus[session.id] = panel

    def latest_copy(self, session: Session, panel: Panel) -> int:
        """Open D on the most recent signed job this reader earned."""
        engine = self.owner.state.engine
        return max(((job.accepted_at, i) for i, row in enumerate(self.rows(session, panel))
                    if (job := engine.instances.get(row['id']))
                    and session.player_id in job.paid
                    and self.owner.content.contracts[job.template].afterword), default=(0, 0))[1]

    def deliver(self, pid: str, iid: str) -> None:
        """Slide a second copy down the bar to a reader of that very card.

        A remote caller gets a direction in the payment notice. Never
        interrupt the street, another card, a decision or a conversation.
        Payment, the contents and the pen are still checked on every read.
        """
        session = self.game.combat.session(pid)
        panel = session and self.menus.get(session.id)
        if (panel and panel.handler and panel.tab == 'jobs' and panel.reading == iid
                and not (panel.writing or panel.brief or panel.submitted)
                and panel.confirmation in (None, ('turn-in', iid, ''))):
            panel.confirmation, panel.submitted, panel.page = None, iid, 0

    def filed(self, pid: str, record: dict[str, Any]) -> str:
        """A previous lead belongs to the stage recorded at acquisition.
        Keep the author's words, but don't send the reader back on an old job.
        """
        instance = self.owner.state.engine.instances.get(record.get('instance'))
        if not instance or not any(p.player == pid for p in instance.roster):
            return ''
        if instance.state == 'turned_in':
            return 'Paid' if pid in instance.paid else 'Closed'
        if instance.state == 'failed' or pid in instance.withdrawn:
            return 'Stopped'
        if instance.state == 'complete':
            return 'Work complete'
        stage = record.get('related_stage')
        if stage and any(p.stage.id == stage for p in instance.stages[:max(0, instance.index-1)]):
            return 'Earlier step'
        return ''

    def route_label(self, session: Session, job: ContractTemplate) -> str:
        """One offer, read by callers who may use different keys."""
        return resolve_keys(job.approach_label, keymap_named(self.owner.content.keymaps, session.keymap_id))

    def card(self, session: Session, panel: Panel, selected: str) -> tuple[list[str], list[dict[str, Any]]]:
        owner, pid = self.owner, session.player_id
        actions: list[dict[str, Any]] = [{'key': 'j', 'label': 'journal' if panel.tab != 'journal' else 'jobs'}]
        if panel.tab != 'journal':
            actions.append({'key': 'd', 'label': 'jobs' if panel.tab == 'done' else 'done'})
        if panel.handler and panel.target:
            obj = owner.commerce.nearby(session, panel.target)
            if obj.spec.params.get('trade_counter') and not panel.confirmation:
                actions.append({'key': 'v', 'label': 'trade'})
        if panel.tab == 'journal':
            if selected.startswith('print:') and (item := self.keepsakes(pid).get(selected)):
                return [item.title, item.caption], actions
            if selected.startswith('copy:'):
                page = copies(self.game.players[pid], owner.content).get(selected)
                if page:
                    return [page.name, page.where, '', *page.text.splitlines()], actions
            if selected == 'receipt:decant' and (data := self.game.players[pid].progress.get('last_decant')):
                lines = reprint.account(data, owner.content, owner.now(), journal=True)
                avatar = self.sim.avatars.get(session.user_id)
                if (avatar and avatar.zone and (hint := reprint.direction(owner.content, session))
                        and any(s[2] == reprint.RETURN_TITLE for s in self.sim.ways(avatar.zone, session))):
                    lines.append("On foot   " + hint)
                return lines, actions
            if selected == 'intel:patrol':
                return ['Observed: current published NPC patrol routes.',
                        'Source says: committed local telemetry.',
                        'Next action: use the route; E still handles ordinary defenses.',
                        *owner.effects.patrols(pid)], actions
            row = owner.state.journal.get(pid, {}).get(selected)
            if not row:
                return ['Inspect a labelled objective or copy a page in the Lattice.'], actions
            if panel.prose:
                actions.append({'key': 'p', 'label': 'entry'})
                asset = owner.content.text.get(row['asset'])
                return (asset.body.splitlines() if asset else ['No additional source text.']), actions
            actions += [{'key': 'p', 'label': 'source text'}]
            place = self.place(SimpleNamespace(**{k: row['location'].get(k)
                                                  for k in ('zone', 'object', 'core', 'room', 'data')}))
            # #345 3b (7297060948, ruling 3): a record's `{action}` keys are the
            # caller's, from the same keymap the lessons use; the row keeps the
            # authored text, so a keymap change shows at the next read.
            keymap = keymap_named(owner.content.keymaps, session.keymap_id)
            step = resolve_keys(row['next_action'], keymap) if row['next_action'] else ''
            status = self.filed(pid, row)
            return [*(['Filed   /   '+status] if status else []),
                    f"Observed: {row['observation']}", f"Source says: {row['source']}: {row['claim']}",
                    ("You wondered: " if status else "Open question: ")
                    + (row['question'] or 'No further question recorded.'),
                    *(['At the time: '+step] if status and step else []),
                    *([] if status else [f"Next action: {step or 'Check the current contract objective.'}"]),
                    *(['Where: '+place] if place else []),
                    'Publication: '+(row['publication'] or 'not published')], actions
        if selected.startswith('service:') and selected[8:] in owner.state.services.nodes:
            sid = selected[8:]
            node, service = owner.state.services.nodes[sid], owner.content.services[sid]
            way_out = 'Return: '+service.safe_return
            if node.state == 'normal':
                return [service.name+'   Running', 'No repairs needed just now.',
                        '', 'After a fault, the repair crew gets a choice.',
                        *(a.label for a in service.allocations)], actions
            if node.state in ('allocated', 'repairing'):
                choice = next(a for a in service.allocations if a.id == node.allocation)
                if node.state == 'allocated':
                    return [service.name+'   Repaired', choice.label, choice.detail,
                            f'Expiry: {max(0, ceil(node.allocation_expires-owner.now()))} s', way_out], actions
                crew = (owner.game.players[p].name if p in owner.game.players else 'Departed worker'
                        for p in node.roster if p not in node.withdrawn)
                return [service.name+'   Under repair', service.fault_label,
                        'Workers: '+', '.join(crew), f'Reservation: {max(0, ceil(node.reserved_until-owner.now()))} s',
                        'Reserved: '+choice.label, choice.detail, way_out], actions
            job = owner.content.contracts[service.contract]
            quoted = owner.state.engine.offer(job, 'service-preview', node.fault_expires).reward.scaled(
                1, False, owner.game.players[pid].archetype == 'operator')
            detail = [service.name+'   Fault', service.fault_label,
                      f'NPC restoration in {max(0, ceil(node.fault_expires-owner.now()))} s.',
                      'Your reward: '+payment(quoted, owner.content),
                      '10 min max. Finish before restoration. Choice lasts 20 min.']
            for allocation in service.allocations:
                keys = '1 solo   3 crew' if allocation.id == 'common' else '2 solo   4 crew'
                detail += [keys+'   '+allocation.label, allocation.detail]
            detail.append(way_out)
            actions += [{'key': '1', 'label': 'common', 'yields': True},
                        {'key': '2', 'label': 'reserve', 'yields': True},
                        {'key': '3', 'label': 'common crew', 'yields': True},
                        {'key': '4', 'label': 'reserve crew', 'yields': True}]
            return detail, actions
        if selected in owner.proposals:
            proposal = owner.proposals[selected]
            job = owner.state.engine.templates[proposal.offer.template]
            participant = owner.participant(pid)
            helper = owner.state.engine.helper_for(job, pid)
            quoted = (Payment(0, 0, {}, 'explicit') if helper else
                proposal.offer.reward.scaled(len(proposal.roster), job.crew_scaling and not job.story and not job.service,
                                                  participant.archetype == 'operator'))
            if job.signing and proposal.roster == (pid,) and not helper:
                detail = [job.signing.line, '', (job.stages[0].label or job.stages[0].verb)+'.',
                          'You work alone. No one can join later. No fee or deadline.',
                          *consequences(job), 'Your reward: '+payment(quoted, owner.content)]
                if pid not in proposal.consent:
                    actions.append({'key': 'a', 'label': 'accept terms'})
                elif proposal.creator == pid:
                    actions.append({'key': 's', 'label': 'start'})
                return detail, actions
            if job.post_route or (job.signing and len(proposal.roster) > 1 and proposal.approach == 'default'):
                if job.post_route:
                    if reason := postings.closed(owner, participant, proposal.offer):
                        return [reason], [{'key': 'x', 'label': 'put back'}]
                    route = postings.itinerary(job, proposal.offer, len(proposal.roster), self.place)
                    detail = postings.terms(owner, pid, proposal, job, route, payment(quoted, owner.content),
                                            bool(panel.confirmation))
                else:
                    detail = crew_paper.offer(owner, pid, proposal, job, payment(quoted, owner.content),
                                              helper, consequences(job), bool(panel.confirmation),
                                              self.route_label(session, job))
                if pid not in proposal.consent:
                    actions.insert(0, {'key': 'a', 'label': 'sign'})
                elif proposal.creator == pid and set(proposal.roster) == proposal.consent:
                    actions.insert(0, {'key': 's', 'label': 'start'})
                actions.append({'key': 'x', 'label': 'cancel' if proposal.creator == pid else 'decline'})
                return detail, actions
            detail = ['Terms: '+(job.name or job.id), 'Your reward: '+payment(quoted, self.owner.content),
                'Approach: '+(self.route_label(session, job) if proposal.approach == 'default' else
                              next(a.label for a in job.approaches if a.id == proposal.approach)),
                'Roster: '+', '.join(owner.game.players[p].name for p in proposal.roster),
                f'Consent: {len(proposal.consent)}/{len(proposal.roster)}. No slots or supplies spent yet.']
            detail.append(f'Contribute an objective action or guard nearby for {GUARD_SECONDS} s to earn the reward. Late joins earn nothing.')
            if helper:
                detail.append('Helper: no new payout; your earlier personal choice stays.')
            else:
                detail += consequences(job)
            if proposal.service:
                service = owner.content.services[proposal.service]
                chosen = next(a for a in service.allocations if a.id == proposal.allocation)
                other = next(a for a in service.allocations if a.id != proposal.allocation)
                detail += ['Allocation: '+chosen.label+': '+chosen.detail,
                    'Foregone: '+other.label+': '+other.detail,
                    'Up to 10 min from the committed start. Ends at restoration. No extension.',
                    'Return: '+service.safe_return]
            detail.append('A verified objective contribution is required for a reward.')
            if pid not in proposal.consent:
                actions += [{'key': 'a', 'label': 'accept terms'}]
            if proposal.creator == pid and set(proposal.roster) == proposal.consent:
                actions += [{'key': 's', 'label': 'start'}]
            return detail, actions
        if selected in owner.state.engine.instances:
            instance = owner.state.engine.instances[selected]
            participant = next(p for p in instance.roster if p.player == pid)
            helper = owner.state.engine.helper(instance, participant)
            label = 'Your reward: '
            if pid in instance.paid:
                label = 'Paid: '
            elif instance.state == 'turned_in' or pid in instance.withdrawn:
                label = 'Original terms: '
            detail = [label+payment(owner.state.engine.quote(instance, participant), self.owner.content),
                      'Roster: '+', '.join(owner.game.players[p.player].name
                          if p.player in owner.game.players else 'Departed worker' for p in instance.roster)]
            job = owner.content.contracts[instance.template]
            if ((job.signing or job.post_route) and job.pitch and pid not in instance.withdrawn
                    and instance.state in ('active', 'complete') and pid not in instance.paid):
                if panel.brief == selected:
                    return self.copy(job.pitch), [{'key': 'n', 'label': 'job card'}]
                actions.append({'key': 'n', 'label': 'brief'})
            crew = bool((job.signing or job.post_route) and len(instance.roster) > 1)
            solo = bool((job.signing or job.post_route) and len(instance.roster) == 1 and not helper)
            if solo:
                detail[1] = 'Signed by '+owner.game.players[pid].name+' alone.'
            if panel.tab == 'done' and pid in instance.paid:
                if words := self.copy_text(instance, pid):
                    detail = [*self.copy(words), '', *detail]
                if job.inscriptions:
                    actions.insert(0, {'key': 'p', 'label': 'pen'})
                    if note := self.written(pid, job):
                        detail = ['In your hand: '+note.line, self.annotation(pid, note), '', *detail]
            if panel.tab == 'done':
                if pid not in instance.paid:
                    detail.insert(0, 'No payment on your copy.')
            else:
                if crew and pid not in instance.withdrawn and instance.state in ('active', 'complete'):
                    quote = payment(owner.state.engine.quote(instance, participant), owner.content)
                    detail[:1] = crew_paper.progress(owner, instance, pid, helper, quote)
                if instance.expires_at is not None:
                    detail.append(f'Deadline: {max(0, ceil(instance.expires_at-owner.now()))} s')
                elif not solo and not crew:
                    detail.append('Story: no overall deadline.')
            if instance.state == 'active':
                if granted := self.granted(session, panel, instance):
                    actions.insert(0, {'key': 'e', 'label': granted[1]})
                progress = instance.stages[instance.index]
                # S48e walk: the place this job drew from its stage's pool, not
                # the stage's first candidate; the first one not yet done.
                quota = Counter(target_key(t) for t in progress.targets)
                target = next((t for t in progress.targets
                               if progress.counts.get(target_key(t), 0) < quota[target_key(t)]),
                              progress.targets[0])
                detail.insert(0, self.next_line(progress.stage, target))
                count = len(progress.targets)
                retry = 'Retries allowed.' if progress.stage.retry else 'No second attempt.'
                if count > 1:
                    retry = f'Progress: {sum(progress.counts.values())}/{count}   '+retry
                detail.insert(1, retry)
                restraint = progress.stage.verb == 'clear' and progress.stage.resolution == 'subdue'
                seconds = owner.duration(pid, progress.stage)
                cost = (f'{SUBDUE_SHOCK} shock required; no fee.' if restraint else
                        owner.action_cost(progress.stage, keymap_named(owner.content.keymaps, session.keymap_id)))
                position = 2
                if not seconds and count == 1 and cost == 'No fee.':
                    detail[1] = cost+' '+retry
                else:
                    detail.insert(position, f'Action: {seconds:g} s; {cost}' if seconds else cost)
                    position += 1
                if job.signing and pid not in instance.withdrawn:
                    if note := job.signing.notes.get(progress.stage.id):
                        detail[position:position] = ['', note, '']
                if progress.stage.window_seconds and progress.started_at is not None:
                    left = max(0, ceil(progress.started_at+progress.stage.window_seconds-owner.now()))
                    detail.insert(2, f'Field window: {left} s remaining. Failure returns to the listed launch checkpoint.')
                waiting = owner.scenes.waiting(instance, progress) if progress.stage.verb == 'escort' else None
                if waiting != () and (lead := job.leads.get(progress.stage.id)):
                    detail.insert(1, resolve_keys(lead.text, keymap_named(owner.content.keymaps, session.keymap_id)))
                if progress.stage.destination:
                    dest = progress.stage.destination
                    if where := self.place(dest):
                        if waiting == ():
                            detail[0] = 'Next: Walk to '+where+'.'
                            detail.insert(1, 'Stay by the counter until the last delivery arrives.')
                        else:
                            detail.insert(1, 'Destination: '+where)
                            if waiting and len(waiting) < count:
                                detail.insert(1, f'Still to meet: {len(waiting)}.')
                supplies = owner.actions.supplies(instance)
                if supplies:
                    source = supplies[0]
                    stage = progress.stage
                    where = self.place(source, with_item=False)
                    signed = (job.signing and source.zone and stage.verb == 'fetch'
                              and stage.completion == 'delivered')
                    if signed and (source.zone, source.object) == (job.signing.zone, job.signing.desk):
                        where = job.signing.where
                    # Match the actual handover. Never name another carrier.
                    if signed and not owner.actions.empty_delivery(owner.game.players[pid], instance, stage):
                        item = owner.content.items[owner.actions.required(stage)]
                        rule = 'Only one copy needs to go in.' if crew else 'Bound copies cannot be sold.'
                        detail.insert(1, 'In hand: '+item.name+'. '+rule)
                    elif signed and crew:
                        detail.insert(1, 'Empty-handed. Escort the carrier or take another copy.')
                        detail.insert(2, 'E for a copy at '+where+'. Bound copies cannot be sold.')
                    else:
                        verb = 'E reissues' if source.zone else 'lift a mission copy'
                        detail.insert(3, 'Missing supply? '+verb+(' at '+where if where else '')
                                      +'. Bound copies cannot be sold.')
            elif instance.state == 'complete' and pid not in instance.withdrawn:
                if pid in instance.paid:
                    detail.insert(0, 'Your copy is paid. The crew still has choices to make.')
                else:
                    if job.post_route and takes_turnin(panel.handler, instance):
                        detail.insert(0, 'Next: T to turn it in here.')
                    elif crew and job.signing and pid not in owner.state.engine.earners(instance, owner.game.deleting):
                        detail.insert(0, 'You can turn the work in for the crew. See '+job.signing.where+'.')
                    else:
                        detail.insert(0, 'Next: '+self.turn_in(instance)+'.')
                    if job.signing and not panel.handler:
                        detail.insert(1, 'At her counter use E, then C for work and T to turn in.')
                if takes_turnin(panel.handler, instance) and pid not in instance.withdrawn:
                    if instance.options:
                        if not helper and pid not in instance.paid:
                            for index, (option, terms) in enumerate(instance.options.items(), 1):
                                actions.append({'key': str(index), 'label': terms['label']})
                                detail.append(terms['label']+': '+payment(owner.state.engine.quote(instance, participant, option), self.owner.content))
                        else:
                            detail.append('Eligible participants record their own publication choice.')
                    else:
                        actions.append({'key': 't', 'label': 'turn in'})
            elif instance.state == 'failed':
                detail.insert(0, 'Stopped: '+instance.failure)
                if pid not in instance.withdrawn and instance.index < len(instance.stages) and instance.stages[instance.index].stage.retry:
                    actions.append({'key': 'r', 'label': 'retry stage'})
            if helper and not (crew and instance.state in ('active', 'complete')):
                detail.append('Helper: this story reward was already received. No new payout or changed personal choice.')
            if (pid in instance.withdrawn and not instance.service and instance.state in ('active', 'failed')
                    and instance.failure != 'expired'):
                actions.append({'key':'r', 'label':'resume original job'})
                detail.insert(0, 'Withdrawn. R resumes your original roster and terms; completed stages stay.')
            if instance.state in ('active', 'complete', 'failed') and pid not in instance.withdrawn:
                actions.append({'key': 'w', 'label': 'withdraw'})
            return detail, actions
        if selected and panel.handler:
            offer = owner.offer(selected, pid, panel.handler)
            job, person = owner.state.engine.templates[offer.template], owner.participant(pid)
            quoted = offer.reward.scaled(1, False, person.archetype == 'operator')
            detail = ['Your solo reward: '+payment(quoted, owner.content),
                'Next: '+(job.stages[0].label or job.stages[0].verb),
                'Route: '+self.route_label(session, job),
                'Grade: '+str(job.min_grade)+'. '+('Story; no overall deadline.' if job.story else 'Generated; 60 min after acceptance.'),
                'Cost: no acceptance fee. Actions and hazards appear on the objective card.']
            if job.post_route:
                detail = [detail[0], *postings.itinerary(job, offer, 1, self.place),
                          *([f'Grade {job.min_grade} or higher.'] if job.min_grade else []),
                          postings.period()]
            elif job.signing:
                # The default route and grade zero are not instructions.
                detail = [detail[0], detail[1],
                          *([detail[2]] if job.approach_label != 'Listed route' else []),
                          *([f'Grade {job.min_grade} or higher.'] if job.min_grade else []),
                          'No fee to sign. No deadline.']
            if (extra := quoted.chits - offer.reward.chits) > 0:
                detail.insert(1, f'Operator rate   {offer.reward.chits} base + {extra} negotiated')
            if job.pitch:
                detail = [*self.copy(job.pitch), '', *detail]
            detail += consequences(job)
            if job.post_route and (reason := postings.closed(owner, person, offer)):
                return [reason, '', *detail], actions
            missing = owner.requirements(pid, job, broker=panel.handler == 'vesper')
            if job.story and panel.handler == 'vesper' and job.giver != 'vesper':
                detail += ['Neutral referral: only hostile giver-standing gates are waived. Other prerequisites remain.',
                           'Completed work may return here; faction rewards retain their original owner.']
            if job.story and panel.handler == 'vesper':
                try:
                    owner.check_broker(pid, job, panel.handler)
                except ValueError:
                    # Still useful here for reading offers and collecting.
                    # Never invite A or C only to fail the broker check.
                    return ['For new work, speak to Vesper at the far end of the bar.',
                            'This board pays for finished jobs.', '', *detail], actions
            if missing:
                detail += ['Requires: '+', '.join(describe_requirement(condition, owner.content) for condition in missing)]
            else:
                here = job.post_route and any(
                    pid in p.roster and len(p.roster) > 1 and p.offer.id == offer.id
                    for p in owner.proposals.values())
                actions += [{'key': 'a', 'label': 'solo'}, {'key': 'c', 'label': 'see crew' if here else 'crew'}]
            if job.approaches and not missing:
                actions += [{'key': str(i), 'label': approach.label} for i, approach in enumerate(job.approaches, 1)]
            return detail, actions
        if (panel.tab == 'jobs' and any(pid in job.paid and owner.content.contracts[job.template].afterword
                                         for job in owner.state.engine.instances.values())):
            return ['Nothing on the go.', 'D opens your last paid story. J opens your papers.',
                    'Try the Tin Halo for more work.'], actions
        return ['Visit a hall or the Tin Halo contract board for offers.',
                'Accepted jobs and crew proposals appear here.'], actions

    @staticmethod
    def copy(paragraphs: tuple[str, ...]) -> list[str]:
        return '\n\n'.join(paragraphs).splitlines()

    def copy_text(self, job: Instance, pid: str = '') -> tuple[str, ...]:
        """Keep a timed job's *actual* final receipt for its remaining life.
        A job from a previous installation may not have had such a line.
        """
        template = self.owner.content.contracts[job.template]
        if template.post_route and job.stages and (line := job.stages[-1].stage.receipt_line):
            return (*template.pitch, line)
        if pid in job.paid and template.personal_lines:
            chosen = self.game.players[pid].progress.get('pay_lines', {}).get(job.template)
            for line in template.personal_lines:
                if line.id == chosen:
                    paragraphs = list(template.afterword)
                    paragraphs[line.paragraph-1] = line.text
                    return tuple(paragraphs)
        return template.afterword

    def paid(self, session: Session, panel: Panel) -> Instance | None:
        """Show the copy only when the committed state pays *this* reader.

        The claim may be queued or its write can fail. A helper can hand in
        the whole crew's work without having earned a personal copy. Nothing
        here creates or retries a claim.
        """
        instance = self.owner.state.engine.instances.get(panel.submitted)
        if instance and session.player_id in instance.paid and self.copy_text(instance):
            return instance
        return None

    def written(self, pid: str, job: ContractTemplate) -> Inscription | None:
        current = self.game.players[pid].progress.get('inscriptions', {}).get(job.id)
        return next((note for note in job.inscriptions if note.id == current), None)

    def annotation(self, pid: str, note: Inscription) -> str:
        """Only a successful exchange replaces the invitation on this copy."""
        told = self.game.players[pid].progress.get('told', {})
        return note.memory if note.reader and note.exchange in told.get(note.reader, ()) else note.lead

    def paper(self, pid: str, iid: str) -> ContractTemplate:
        instance = self.owner.state.engine.instances.get(iid)
        if instance and pid in instance.paid:
            job = self.owner.content.contracts[instance.template]
            if job.inscriptions and job.id in self.owner.state.engine.completed.get(pid, ()):
                return job
        raise ValueError('That copy is unavailable.')

    def invitation(self, session: Session, job: ContractTemplate, note: Inscription) -> Bookmark | None:
        """The person can be anywhere. Only offer directions to a familiar sign."""
        if (not note.address or self.written(session.player_id, job) != note
                or not self.owner.commerce.ready(session)):
            return None
        progress = self.game.players[session.player_id].progress
        if note.exchange in progress.get('told', {}).get(note.reader, ()):
            return None
        trip = Bookmark(*note.address, note.reader, note.exchange)
        avatar = self.sim.avatars[session.user_id]
        return trip if self.sim.posted_turn(session, avatar, trip) else None

    def writing(self, session: Session, panel: Panel) -> dict[str, Any]:
        """A reversible, private annotation. Up and down only preview the words."""
        pid = session.player_id
        job = self.paper(pid, panel.writing)
        previous = self.written(pid, job)
        panel.cursor = min(panel.cursor, len(job.inscriptions) - 1)
        choice = job.inscriptions[panel.cursor]
        rows = [{'id': f'ink:{panel.writing}:{i.id}', 'cells': [i.line]} for i in job.inscriptions]
        if previous == choice:
            cue = 'In your hand'
            notes = [self.annotation(pid, choice), 'Change it later under Q, D, then P.']
            detail = [cue + ':', choice.line, '', notes[0], '', notes[1]]
            label = 'put the pen down'
        else:
            cue = 'What do you want to remember?'
            notes = ['The paper curls. You hold it flat with your thumb.',
                     'Only your copy changes. You can show it to someone or write a different line later.']
            detail = [notes[0], '', cue, '', notes[1]]
            if previous:
                notes.append('Now on the back: ' + previous.line)
                detail += ['', notes[-1]]
            label = 'write this line'
        width = screen_layout(session.caps['width'], session.caps['height']).contracts.width
        lines = [s for paragraph in detail for s in paper_lines(paragraph, width)]
        body = menu('THE BACK OF YOUR COPY', rows, panel.cursor, '\n'.join(lines),
                    'Up/down chooses a line. Esc/B puts the pen down.')
        face = 'face-' + choice.reader if previous == choice and choice.reader else ''
        body['ink'] = {'name': self.game.players[pid].name, 'heading': cue, 'notes': notes,
                       'saved': job.inscriptions.index(previous) if previous else None,
                       'portrait': face if face in self.owner.content.pictures else ''}
        body.update(kind='contracts', illustration=job.illustration, page=1, pages=1,
                    columns=['Up/down    '+str(panel.cursor+1)+'/'+str(len(rows))],
                    actions=[{'key': 'enter', 'label': label}])
        if self.invitation(session, job, choice):
            body['actions'] = [{'key': 'enter', 'label': 'fold'}, {'key': 'g', 'label': 'mark route'}]
        return body

    def inscribe(self, session: Session, panel: Panel) -> None:
        pid = session.player_id
        job = self.paper(pid, panel.writing)
        choice = job.inscriptions[panel.cursor]
        previous = self.written(pid, job)
        if previous == choice:
            panel.put_down_pen()
            return
        player = self.game.players[pid]
        notes = {**player.progress.get('inscriptions', {}), job.id: choice.id}
        commerce = self.owner.commerce

        def committed(success: bool) -> None:
            if success and previous and previous.address:
                old = Bookmark(*previous.address, previous.reader, previous.exchange)
                if self.sim.bookmarks.get(session.id) == old:
                    self.sim.bookmarks.pop(session.id)
            self.owner.log(pid, 'You write: '+choice.line if success
                           else 'The line could not be saved. Your old copy stands.',
                           confirmation=success)

        if not commerce.settle(player, {'progress': {**player.progress, 'inscriptions': notes}},
                               commerce.items, commerce.caches, commerce.serial, committed):
            raise ValueError('Give the last transfer a moment.')

    def signature_terms(self, pid: str, action: tuple[str, str, str], job: ContractTemplate,
                        detail: list[str]) -> list[str] | None:
        """All crew names and consequences, only this reader's own rate."""
        verb, target, option = action
        engine = self.owner.state.engine
        if not (job.signing or job.post_route) or option:
            return None
        if verb == 'start':
            proposal = self.owner.proposals.get(target)
            if (proposal and proposal.creator == pid and set(proposal.roster) == proposal.consent
                    and (len(proposal.roster) > 1 or not engine.helper_for(job, pid))):
                return detail
        if verb == 'turn-in':
            current = engine.instances.get(target)
            if not current or current.state != 'complete' or pid in current.withdrawn:
                return None
            due = ([f'Deadline: {max(0, ceil(current.expires_at-self.owner.now()))} s']
                   if current.expires_at is not None else [])
            if len(current.roster) > 1 and not current.options:
                reader = next(p for p in current.roster if p.player == pid)
                quote = payment(engine.quote(current, reader), self.owner.content)
                return due+crew_paper.turn_in(self.owner, target, pid, quote)
            if (len(current.roster) == 1 and pid in current.contributions
                    and pid not in current.paid and not engine.helper(current, current.roster[0])):
                reward = engine.quote(current, current.roster[0])
                return [*due, 'You slide your copy across the counter.',
                        'Your reward: '+payment(reward, self.owner.content)]
        return None

    def body(self, session: Session, panel: Panel) -> dict[str, Any]:
        if panel.writing:
            return self.writing(session, panel)
        settled = self.paid(session, panel)
        current = None
        if settled:
            job = self.owner.content.contracts[settled.template]
            rows = [{'id': 'paid:'+settled.id, 'cells': ['PAID', job.name]}]
            panel.cursor = 0
        else:
            rows = self.rows(session, panel)
            panel.follow(rows)
        if not rows:
            empty = 'No current jobs' if panel.tab == 'jobs' else 'No records yet'
            rows = [{'id': '', 'cells': [empty]}]
        panel.cursor = max(0, min(panel.cursor, len(rows)-1))
        selected = rows[panel.cursor]['id'] if rows else ''
        card_target = panel.confirmation[1] if panel.confirmation else selected
        panel.reading = card_target if not settled and panel.tab in ('jobs', 'journal') else ''
        if panel.brief != panel.reading:
            panel.brief = ''
        if settled:
            reader = next(p for p in settled.roster if p.player == session.player_id)
            reward = self.owner.state.engine.quote(settled, reader)
            detail = [*self.copy(self.copy_text(settled, session.player_id)), '',
                      'Paid: '+payment(reward, self.owner.content)]
            actions = [{'key': 'enter', 'label': 'work board'}]
            if job.inscriptions:
                actions.append({'key': 'p', 'label': 'pen'})
        else:
            detail, actions = self.card(session, panel, card_target)
            current = self.owner.state.engine.instances.get(card_target)
            proposal = self.owner.proposals.get(card_target)
            key = current.template if current else proposal.offer.template if proposal else card_target
            job = self.owner.content.contracts.get(key) if panel.tab != 'journal' else None
            if not job and panel.handler and panel.tab == 'jobs' and card_target:
                # The offer has an epoch-specific ID. It is not a template ID.
                job = next((self.owner.state.engine.templates[o.template]
                            for o in self.owner.offers(panel.handler) if o.id == card_target), None)
        signature = None
        if panel.confirmation and not settled:
            verb, target, option = panel.confirmation
            stale = (job and job.post_route and (
                (proposal and postings.closed(self.owner, self.owner.participant(session.player_id), proposal.offer))
                or (current and current.expires_at is not None and current.expires_at <= self.owner.now())))
            if stale:
                detail = ['This slip has closed. Esc/B to put it back.']
            elif job and (terms := self.signature_terms(session.player_id, panel.confirmation, job, detail)):
                signature = {'worker': self.game.players[session.player_id].name, 'job': job.name,
                             'verb': verb, 'paragraphs': [part for part in terms if part]}
                if (current and len(current.roster) > 1) or (proposal and len(proposal.roster) > 1):
                    signature['crew'] = True
                question = 'Sign for this job?' if verb == 'start' else 'Turn in the work for payment?'
                detail = [question, job.name, *terms]
            else:
                detail = ['Commit '+verb+'? Your chosen terms:'] + detail
            if verb == 'withdraw':
                instance = self.owner.state.engine.instances[target]
                detail.insert(1, 'Withdrawal is final for this reservation; disconnect keeps its deadline.' if instance.service
                    else 'You can resume original terms with R. Withdrawal clears your participation credit.')
            if verb == 'turn-in' and option:
                instance = self.owner.state.engine.instances[target]
                terms = instance.options[option]
                person = next(p for p in instance.roster if p.player == session.player_id)
                detail = [terms['label'], 'Your reward: '+payment(self.owner.state.engine.quote(instance, person, option), self.owner.content),
                          'Publication scope: '+terms['audience']]
                if terms.get('permit'):
                    permit = terms['permit']
                    detail.append(f"Effect: {permit['kind']} at {permit['target']} for {permit['expiry_seconds']} s.")
                detail += ['This choice is personal and cannot be reversed.', 'The other publication option will close.']
            label = ('sign' if verb == 'start' else 'turn in') if signature else 'confirm'
            if signature and signature.get('crew') and verb == 'start':
                label = 'start'
            actions = [] if stale else [{'key': 'y', 'label': label}]
        page = screen_layout(session.caps['width'], session.caps['height']).contracts
        width = page.width
        lines = [line.replace(KEEP, ' ') for paragraph in detail for line in paper_lines(paragraph, width)]
        count = page.rows
        if (settled or signature or (job and (job.signing or job.post_route))) and len(lines) > count:
            # Keep the whole slip together when just the spacing would
            # push it to a second page.
            compact = [line for line in lines if line]
            if settled or signature or (proposal and len(proposal.roster) > 1) or len(compact) <= count:
                lines = compact
        pages = max(1, ceil(len(lines)/count))
        panel.page = min(panel.page, pages-1)
        if pages > 1:
            actions += [{'key': '[', 'label': 'previous'}, {'key': ']', 'label': 'more'}]
        title = 'YOUR COPY' if settled else 'CONTRACTS / '+panel.tab.upper()
        body = menu(title, rows, panel.cursor,
                    '\n'.join(lines[panel.page*count:(panel.page+1)*count]), 'Esc/B returns; the world continues.')
        body.update(kind='contracts', actions=actions, page=panel.page+1, pages=pages,
                    columns=[f'Choice {panel.cursor+1 if rows else 0}/{len(rows)}; detail {panel.page+1}/{pages}'])
        if signature:
            body['hint'] = 'Y signs. Esc/B cancels.' if signature['verb'] == 'start' else 'Y collects. Esc/B cancels.'
            if signature.get('crew'):
                body['hint'] = ('Y starts work.' if signature['verb'] == 'start' else 'Y hands in for everyone.')+' Esc/B cancels.'
            body['signature'] = signature
            body['title'] = 'YOUR SIGNATURE' if signature['verb'] == 'start' else 'COLLECT'
        if job and job.illustration:
            opened = settled or (current and current.state in ('complete', 'turned_in'))
            body['illustration'] = (job.signing.sealed if job.signing and job.signing.sealed
                                    and not opened else job.illustration)
            if job.post_route and not settled and not panel.confirmation and pages == 1:
                body['stub'] = detail
            elif (job.signing and not settled and not panel.confirmation and current
                    and pages == 1 and current.expires_at is None
                    and not any(p.stage.window_seconds for p in current.stages)):
                # One complete sheet only. Preserve its unwrapped paragraphs,
                # including the protected word groups in the pay line.
                body['stub'] = detail
                body['hand'] = next((i for i, line in enumerate(detail)
                                     if line in job.signing.notes.values()), None)
                if (panel.tab == 'jobs' and not panel.handler and not panel.brief
                        and current.state == 'active' and session.player_id not in current.withdrawn):
                    person = self.game.players[session.player_id]
                    delivery = self.owner.actions
                    need = delivery.required(current.stages[current.index].stage)
                    if need and (item := delivery.carried(person, current.id, need)):
                        if study := kit.study(person, item, self.owner.content.items[need]):
                            body['study'] = study
                if (panel.tab == 'jobs' and not panel.handler and not panel.brief and len(rows) == 1
                        and current.state in ('active', 'complete')
                        and session.player_id not in current.withdrawn):
                    # Only the steps behind us. A stamp belongs to the job,
                    # never proof of a particular participant's contribution.
                    done = current.stages[:current.index]
                    body['order'] = {
                        'worker': self.game.players[session.player_id].name,
                        'crew': len(current.roster) > 1,
                        'done': [p.stage.label or p.stage.verb for p in done],
                        'entry': done[-1].stage.receipt_line if done else '',
                        'steps': len(current.stages),
                    }
        if panel.tab == 'journal' and selected and not (panel.confirmation or settled):
            reader = self.game.players[session.player_id].name
            if len(rows) > 1 and any(row['id'].startswith('print:') for row in rows):
                actions.append({'key': 'n', 'label': 'last print'})
            if pages == 1:
                # The door may reflow a complete paper. Longer sources use
                # only the authoritative, paginated detail above.
                body['journal'] = {'reader': reader, 'source': panel.prose, 'lines': detail}
                if (selected == 'receipt:decant'
                        and (bill := self.game.players[session.player_id].progress.get('last_decant'))):
                    body['journal']['bill'] = {
                        'scan': 'record-' + self.game.players[session.player_id].archetype,
                        'dropped': bill['dropped'], 'recovered': bill.get('recovered'),
                    }
            if selected.startswith('print:') and (item := self.keepsakes(session.player_id).get(selected)):
                body['keepsake'] = {'picture': item.picture, 'title': item.title, 'caption': item.caption,
                                    'reader': reader}
        if settled:
            body['receipt'] = {'name': self.game.players[session.player_id].name,
                               'paragraphs': [*self.copy_text(settled, session.player_id), detail[-1]]}
        return body

    def act(self, session: Session, panel: Panel, key: str, selected: str) -> None:
        owner, pid = self.owner, session.player_id
        if key in ('[', ']'):
            panel.page = max(0, panel.page + (1 if key == ']' else -1))
            return
        if panel.writing:
            if key == 'enter':
                self.inscribe(session, panel)
            elif key == 'g':
                job = self.paper(pid, panel.writing)
                if trip := self.invitation(session, job, job.inscriptions[panel.cursor]):
                    self.sim.bookmarks[session.id] = trip
                    self.close(session)
                    self.sim.log(session, 'You fold the copy. ' + trip.sign + ' goes on your map.')
            return
        if key == 'n' and panel.tab == 'jobs':
            panel.brief, panel.page = '' if panel.brief else selected, 0
            return
        if key == 'p' and panel.tab != 'journal':
            target = panel.submitted if self.paid(session, panel) else selected
            job = self.paper(pid, target)
            previous = self.written(pid, job)
            panel.writing, panel.return_row, panel.page = target, panel.cursor, 0
            panel.cursor = job.inscriptions.index(previous) if previous else 0
            return
        panel.submitted = ''
        if key == 'enter':
            panel.cursor, panel.page = 0, 0
            return
        if panel.confirmation:
            verb, target, option = panel.confirmation
            if key != 'y':
                return
            if verb == 'turn-in':
                if not takes_turnin(self.station(session, panel.target), owner.state.engine.instances[target]):
                    raise ValueError('Return to the listed handler first.')
                owner.claim(target, pid, option or None)
                panel.submitted, panel.page = target, 0
            elif verb == 'start':
                owner.consent(target, pid)
                owner.start(target, pid)
            elif verb in ('withdraw', 'retry'):
                if owner.commerce.pending:
                    raise ValueError('The city is busy. Try again.')
                draft = owner.state.fork()
                if verb == 'withdraw':
                    owner.withdraw(draft, target, pid)
                else:
                    owner.retry(draft, target, pid)
                owner.write(draft)
            panel.confirmation = None
            return
        if key == 'v' and panel.handler:
            self.station(session, panel.target)
            obj = owner.commerce.nearby(session, panel.target)
            if not obj.spec.params.get('trade_counter') or not obj.spec.params.get('vendor'):
                raise ValueError('That board has no trade counter.')
            reach = owner.commerce.reach.get(session.id)
            self.close(session)
            owner.commerce.menus[session.id] = CommerceMenu('vendor', obj.spec.id, opened=owner.clock.now_tick())
            if reach is not None:
                owner.commerce.reach[session.id] = reach  # The trade inherits the board's reach (S48e).
        elif key == 'j':
            if panel.tab == 'journal':
                panel.tab, panel.reading, panel.cursor = 'jobs', '', 0
                panel.prose, panel.page = False, 0
            else:
                self.open_journal(pid, panel)
        elif key == 'd' and panel.tab != 'journal':
            panel.tab = 'jobs' if panel.tab == 'done' else 'done'
            panel.cursor = self.latest_copy(session, panel) if panel.tab == 'done' else 0
            panel.page = 0
        elif key == 'n' and panel.tab == 'journal':
            # Patrols and a decant bill can follow the prints.
            panel.cursor, panel.reading = max((i, row['id']) for i, row in enumerate(self.papers(pid))
                                              if row['id'].startswith('print:'))
            panel.prose, panel.page = False, 0
        elif key == 'p' and panel.tab == 'journal':
            panel.prose, panel.page = not panel.prose, 0
        elif selected.startswith('service:') and selected[8:] in owner.state.services.nodes:
            sid = selected[8:]
            crew = owner.game.crews.registry.crew_of(pid)
            if key in ('3', '4') and not crew:
                raise ValueError('Close the board and use G to invite someone. Use 1 or 2 to work alone.')
            roster = (pid,) if key in ('1', '2') else (pid, *(p for p in crew.members if p != pid))
            proposal = owner.propose_service(pid, sid, 'common' if key in ('1', '3') else 'reserve', roster)
            owner.consent(proposal.id, pid)
            if len(roster) == 1:
                panel.confirmation = ('start', proposal.id, '')
            else:
                for member in roster:
                    owner.log(member, 'Work-order proposal ready. Q shows the allocation; A accepts.', through=True)
            panel.reading = proposal.id
            panel.cursor, panel.page = 0, 0
        elif selected in owner.proposals:
            if key == 'a':
                owner.consent(selected, pid)
                proposal = owner.proposals[selected]
                if len(proposal.roster) > 1 and set(proposal.roster) == proposal.consent:
                    owner.log(proposal.creator, 'All signed. Q shows the job. S to start.', through=True)
            elif key == 's':
                panel.confirmation = ('start', selected, '')
            elif key == 'x':
                if owner.commerce.pending:
                    raise ValueError('The board is stamping a copy. Try again.')
                proposal = owner.proposals.pop(selected)
                for member in proposal.roster:
                    owner.log(member, owner.game.players[pid].name+' returns the paper. Proposal closed.', through=True)
                panel.cursor, panel.page = 0, 0
        elif selected in owner.state.engine.instances:
            instance = owner.state.engine.instances[selected]
            if key == 'e' and (granted := self.granted(session, panel, instance)):
                owner.actions.perform(session, selected, granted[0], granted=True)
            elif key == 't':
                panel.confirmation = ('turn-in', selected, '')
            elif key.isdigit() and instance.options:
                panel.confirmation = ('turn-in', selected, list(instance.options)[int(key)-1])
            elif key in ('w', 'r'):
                panel.confirmation = ('withdraw' if key == 'w' else 'retry', selected, '')
        elif selected and panel.handler:
            offer = owner.offer(selected, pid, panel.handler)
            job = owner.state.engine.templates[offer.template]
            crew = owner.game.crews.registry.crew_of(pid)
            if key == 'c' and not crew:
                raise ValueError('Close the board and use G to invite someone. A signs you up alone.')
            roster = (pid,) if key != 'c' else (pid, *(p for p in crew.members if p != pid))
            approach = job.approaches[int(key)-1].id if key.isdigit() else 'default'
            if key == 'c' and (job.signing or job.post_route):
                # Simultaneous offers need one sheet. Reading a second
                # proposal is not consent to the first one.
                for other in owner.proposals.values():
                    if ((other.offer.id == offer.id if job.post_route else other.offer.template == job.id)
                            and set(other.roster) == set(roster)
                            and other.approach == approach):
                        panel.cursor = next(i for i, r in enumerate(self.rows(session, panel)) if r['id'] == other.id)
                        panel.reading = other.id
                        panel.page = 0
                        owner.log(pid, 'That paper is already going round. Check the names.')
                        return
            proposal = owner.propose(pid, offer, roster, approach,
                                     broker='vesper' if panel.handler == 'vesper' and job.story else '')
            owner.consent(proposal.id, pid)
            if len(roster) == 1:
                panel.confirmation = ('start', proposal.id, '')
            else:
                for member in roster:
                    if job.signing or job.post_route:
                        msg = ('Paper sent. Wait for the others to sign. S starts the job.' if member == pid else
                               owner.game.players[pid].name+' offers you work. Q to read it. A signs. X declines.')
                    else:
                        msg = 'Contract proposal ready. Q opens its terms; A accepts.'
                    owner.log(member, msg, through=True)
            panel.reading = proposal.id
            panel.cursor, panel.page = 0, 0

    def interaction(self, session: Session, frame: Frame) -> Interaction | None:
        if session.player_id not in self.game.players:
            return None
        if session.id in self.menus:
            return Interaction()
        if (session.pending_prompts or session.id in self.game.screens or session.id in self.sim.maps
                or session.id in self.sim.external_views and not self.owner.lat.location(session)):
            return None
        if interact(frame) and self.owner.commerce.ready(session):
            actor = self.game.combat.actor(self.game.players[session.player_id])
            objects = sorted((obj for obj in self.world_objects(actor)
                              if obj.spec.params.get('contract_handler')), key=lambda obj: obj.spec.id)
            if objects:
                return object_interaction(objects[0])
        return None

    def input(self, session: Session, frame: Frame, tick: int, *, interaction: Interaction | None = None) -> bool:
        owner = self.owner
        if session.player_id not in self.game.players:
            return False
        name = frame.data.get('name', '') if frame.type == 'intent' else ''
        args = frame.data.get('args', {})
        key = frame.data.get('k', '') if frame.type == 'key' else ''
        panel = self.menus.get(session.id)
        try:
            if panel:
                if name == 'menu_close' or key.lower() in ('escape', 'b'):
                    if panel.writing:
                        panel.put_down_pen()
                    elif panel.confirmation:
                        verb, target, _ = panel.confirmation
                        proposal = owner.proposals.get(target)
                        if verb == 'start' and proposal and proposal.roster == (session.player_id,):
                            owner.proposals.pop(target)
                        panel.confirmation = None
                    elif panel.brief:
                        panel.brief, panel.page = '', 0
                    elif panel.prose:
                        panel.prose, panel.page = False, 0
                    else:
                        self.close(session)
                    return True
                if name == 'menu_cursor' and type(args.get('delta')) is int and not panel.confirmation:
                    if panel.brief:
                        return True
                    if panel.writing:
                        panel.cursor = max(0, panel.cursor + args['delta'])
                        return True
                    if self.paid(session, panel):
                        return True
                    if panel.reading:
                        # The key can beat the next paint of the board.
                        panel.follow(self.rows(session, panel))
                    panel.reading = panel.submitted = ''
                    panel.cursor, panel.page, panel.prose = max(0, panel.cursor+args['delta']), 0, False
                    return True
                if name == 'menu_select' or key:
                    body = self.body(session, panel)
                    row = body['rows'][panel.cursor]['id'] if body['rows'] else ''
                    action = str(args.get('key', '')).lower() if name == 'menu_select' else key.lower()
                    if name == 'menu_select':
                        request = frame.data.get('request_id', '')
                        if (not request or request in self.requests.get(session.id, [])
                                or not session.fresh(frame.data.get('expected_revision')) or args.get('row') != row):
                            return True
                        self.requests.setdefault(session.id, []).append(request)
                        self.requests[session.id] = self.requests[session.id][-128:]
                    if action in {a['key'] for a in body['actions']}:
                        self.act(session, panel, action, row)
                return True
            if session.pending_prompts or session.id in self.game.screens or session.id in self.sim.maps:
                return False
            if session.id in self.sim.external_views and not owner.lat.location(session):
                return False
            if name in ('journal.open', 'contracts.open') or key.lower() == 'q':
                target = args.get('target', '')
                if target and name == 'contracts.open':
                    self.open_board(session, tick, target)
                else:
                    handler = self.station(session, target) if target else ''
                    panel = Panel(tick, target, handler)
                    if name == 'journal.open':
                        self.open_journal(session.player_id, panel)
                    self.menus[session.id] = panel
                return True
            if (name == 'interact' or key.lower() == 'e') and owner.commerce.ready(session):
                choice = interaction or self.interaction(session, frame)
                if choice:
                    self.open_board(session, tick, choice.value.spec.id)
                    return True
        except (ValueError, KeyError, TypeError) as exc:
            owner.commerce.toast(session, str(exc) if isinstance(exc, ValueError) else 'That contract changed. Read its current card.')
            return True
        return False

    def world_objects(self, actor: Any) -> list[Any]:
        return self.owner.world.zones[actor.zone].adjacent_objects(actor.position)

    def tick(self, tick: int) -> None:
        for sid, panel in tuple(self.menus.items()):
            session = self.game.sessions.active.get(sid)
            if not session or session.player_id not in self.game.players:
                self.menus.pop(sid, None)
                self.sim.external_views.pop(sid, None)
                self.owner.commerce.reach.pop(sid, None)  # S48e: the grant goes with its menu.
                continue
            actor = self.game.combat.actor(self.game.players[session.player_id])
            if actor and tick-panel.opened >= MENU_TIMEOUT_SECONDS*TICK_HZ and self.owner.world.zones[actor.zone].allows_hostile(actor.position):
                self.close(session)
                continue
            try:
                self.sim.external_views[sid] = 'menu', self.body(session, panel)
            except (ValueError, KeyError):
                self.close(session)
        self.requests = {sid: rows for sid, rows in self.requests.items() if sid in self.game.sessions.active}
