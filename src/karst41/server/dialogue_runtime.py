"""Authoritative talker menus; actions retain their subsystem's checks."""

from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any
import zlib

from karst41.content.schema import DialogueLine, DialogueNode, Exit, Keepsake, Offer, addressed
from karst41.content.validate import TALK_OFFERS_MAX
from karst41.hints import keymap_named, resolve_keys
from karst41.server.ambience import Ambience
from karst41.server.clock import TICK_HZ
from karst41.server.commerce import CommerceMenu
from karst41.server.contracts.engine import Instance
from karst41.server.contracts.panels import Panel as ContractPanel
from karst41.server.dialogue import Facts, eligible_offers, evaluate, matches, news, page_line, runs_used, visit_cap
from karst41.server.event_forecast import got_forecast
from karst41.server.factions import relation
from karst41.server.interaction import Focus, Interaction, interact, key_action
from karst41.server.views import looks, presentation
from karst41.server.lattice.copies import copies
from karst41.server.loop import TickContext
from karst41.server.protocol import Frame
from karst41.server.sessions import Session
from karst41.server.wake import menu
from karst41.server.world.simulation import MENU_TIMEOUT_SECONDS


@dataclass(frozen=True, kw_only=True)
class PaySheet(Offer):
    """A second way to open one board action. Never sent to a client."""
    order: str


@dataclass(frozen=True)
class SeasonFacts:
    stage: str = 'open'
    balance: int = 0
    choices: Mapping[int, str] | None = None


@dataclass(frozen=True)
class Contact:
    talker: str
    target: str
    zone: str
    tile: tuple[int, int]
    lattice: bool = False
    office: bool = False


@dataclass
class TalkerMenu:
    contact: Contact
    line: str
    opened: int
    caller_zone: str
    caller_tile: tuple[int, int]
    hit_serial: int
    printout: Keepsake | None = None
    said: str = ''
    asked: str = ''
    topic: str = ''
    job: tuple[str, int] | None = None  # Only an unanswered, definite stage greeting.
    order: str = ''  # This particular copy, not a previous one on the same board.
    checked: int = -1


StreetKey = tuple[str, int, int, bool, bool, str]


NO_MARKS: frozenset[str] = frozenset()
"""#316 batch 3b: no NEARBY talker carries the speech mark."""


class Dialogue:
    def __init__(self, core: Any) -> None:
        self.core, self.game, self.clock = core, core.characters, core.clock
        self.content, self.world, self.commerce = self.game.content, core.world, core.commerce
        self.sim = self.game.sim
        self.menus: dict[str, TalkerMenu] = {}
        self.waiting_tells: set[str] = set()
        self.reading: dict[str, tuple[str, int, int]] = {}  # S48c2: a `read` offer's pages.
        if core.npcs:
            core.npcs.talking = lambda sid, aid: (sid in self.menus
                and not self.menus[sid].contact.lattice
                and self.menus[sid].contact.target == aid)
        # S26 binds only its committed settlement. No placement or pending
        # finale proposal supplies a historical outcome.
        self.season_facts: Callable[[Any], SeasonFacts] = lambda player: SeasonFacts()
        # #316 batch 3b: NEARBY's speech mark, per session: the heard talkers
        # last seen in NEARBY, and (key, marked talkers) for the last compute.
        self.speech_present: dict[str, frozenset[str]] = {}
        self.speech: dict[str, tuple[tuple[Any, ...], frozenset[str]]] = {}
        self.street_facts: dict[str, tuple[StreetKey, Facts]] = {}
        # P8: the one ambient emitter (architecture 5.5.3).
        self.ambience = Ambience(self.world, self.content, self.sim, self.clock,
                                 threatened=self.threatened, talking=self.talking,
                                 drone_can_act=self.game.training_drone_can_act)

    def talking(self, actor_id: str) -> bool:
        """Game 13.4: a talker is silent while anyone is interacting with it."""
        return any(screen.contact.target == actor_id and not screen.contact.lattice
                   for screen in self.menus.values())

    def playing(self, session: Session) -> bool:
        return (session.player_id in self.game.players and not self.game.menu_open(session)
                and session.id not in self.game.screens)

    def threatened(self, session: Session, actor: Any) -> bool:
        """The declared danger inputs, read from server state (P5/P12 fields).

        A channel, a hostile target, a hazard warning in sight, or a
        down/dead stage. HUNTED or MARKED alone is not threatened (S44).
        """
        if actor.behaviour.get('channel'):
            return True
        player = self.game.players.get(session.player_id)
        if player and player.progress.get('combat', {}).get('stage') in ('down', 'dead'):
            return True
        zone = self.world.zones.get(actor.zone)
        target = zone.actors.get(actor.target) if zone and actor.target else None
        if target is not None and self.core.combat and self.core.combat.presented_relation(actor, target) == 'hostile':
            return True
        return bool(zone and any(tile in actor.visible for layer in zone.layers.values()
                                 for tile in layer.layout.warning_tiles))

    def offers(self, session: Session, talker: DialogueNode) -> list[Offer]:
        facts = self.facts(session, talker)
        screen = self.menus.get(session.id)
        unread = self.game.unread(session.player_id)
        offers = list(eligible_offers(talker, facts))
        if screen and screen.topic and screen.contact.talker == talker.id:
            # One more exchange, only while the direct question still
            # qualifies. Don't let a late key select another page's row.
            if any(o.ref == screen.topic for o in offers):
                follow = [o for o in eligible_offers(talker, facts, screen.topic)
                          if not unread or o.kind == 'ask']
                if follow:
                    return follow
        if unread:
            # Questions share the read-only path. No 'tell', recruitment,
            # exchange, paid forecast or other write before registration.
            return [offer for offer in offers if offer.kind in ('read', 'ask')]
        if screen and not screen.contact.lattice:
            # At a crowded bar, E can find a regular before the bar itself.
            # The order key returns to a visible counter in the caller's own
            # reach. The regular has no goods and grants no extra distance.
            if not any(o.hotkey.lower() == 'o' or o.kind == 'vendor' for o in offers):
                actor = self.sim.avatars[session.user_id].actor
                for obj in self.world.zones[actor.zone].objects.values():
                    label = obj.spec.params.get('order')
                    if not label or obj.spec.tile not in actor.visible:
                        continue
                    if max(abs(obj.spec.tile[0]-actor.x), abs(obj.spec.tile[1]-actor.y)) > 1:
                        continue
                    try:
                        vendor, _ = self.commerce.vendor(session, obj.spec.id)
                    except ValueError:
                        continue
                    offers.append(Offer('vendor', str(label), 'o', vendor.id))
                    break
            if (facts.awaiting_pay and screen.contact.talker == talker.id
                    and len(offers) < TALK_OFFERS_MAX and not any(o.hotkey.lower() == 't' for o in offers)):
                self.offer_sheet(session, talker, facts, offers)
        return offers

    def offer_sheet(self, session: Session, talker: DialogueNode, facts: Facts, offers: list[Offer]) -> None:
        """A single signed order from this giver, with a personal share.

        The normal board remains available, including for a helper handing
        in the work for the group. Never displace a question or a service.
        """
        pid = session.player_id
        board = next((i for i, o in enumerate(offers) if o.kind == 'contract'
                      and self.content.contracts[o.ref].giver == talker.id), None)
        if board is None or pid in self.game.deleting or self.commerce.service_refusal(session, talker.id):
            return
        engine = self.core.contracts.state.engine
        ready = [job for job in engine.instances.values()
                 if job.state == 'complete' and job.giver == talker.id and not job.options
                 and job.template in facts.awaiting_pay and self.content.contracts[job.template].signing
                 and pid not in job.withdrawn and pid not in job.paid
                 and any(member.player == pid for member in job.roster)]
        if len(ready) == 1 and pid in engine.earners(ready[0], self.game.deleting):
            job = ready[0]
            offers.insert(board + 1, PaySheet('contract', 'See my pay sheet', 't', job.template, order=job.id))

    def hurt(self, session: Session) -> bool:
        avatar = self.sim.avatars.get(session.user_id)
        return bool(avatar and avatar.actor.health < avatar.actor.health_max)

    def visible_plate(self, session: Session) -> str:
        avatar = self.sim.avatars.get(session.user_id)
        if avatar and not avatar.travel:
            actor = avatar.actor
            look = self.content.looks.get(actor.zone)
            if look and look.marquee:
                return looks.lit_signs(look, self.world.zones[actor.zone], actor.visible)[0]
        return ''

    def spoken_orders(self, pid: str, follow: str) -> dict[str, Instance]:
        """Game §9.1. A solo signature and a crew signature can coexist.

        Keep an open greeting with its original copy. On first meeting,
        prefer further progress, a payable share, then the earliest copy.
        Only compare claims if this worker actually has parallel papers.
        """
        engine = self.core.contracts.state.engine

        def rank(job: Instance) -> tuple[bool, bool, int, bool, float, str]:
            unpaid = job.state == 'complete' and pid not in engine.earners(job, self.game.deleting)
            return (job.id != follow, job.state == 'failed', -job.index, unpaid, job.accepted_at, job.id)

        selected: dict[str, Instance] = {}
        for job in engine.instances.values():
            if (job.state not in ('active', 'complete', 'failed') or job.failure == 'expired'
                    or pid in job.withdrawn or not any(p.player == pid for p in job.roster)):
                continue
            other = selected.get(job.template)
            if other is None or rank(job) < rank(other):
                selected[job.template] = job
        return selected

    def facts(self, session: Session, talker: DialogueNode | None, *, follow: str = '') -> Facts:
        """The viewer's facts; with no talker (a terminal note), nobody is an enemy."""
        player = self.game.players[session.player_id]
        contracts = self.core.contracts
        assigned: dict[str, int] = {}
        orders: dict[str, str] = {}
        awaiting_pay: set[str] = set()
        no_share: set[str] = set()
        completed = frozenset(contracts.state.engine.completed.get(player.id, ()))
        for tid, job in self.spoken_orders(player.id, follow).items():
            assigned[tid] = job.index
            if talker and job.giver == talker.id and job.state in ('active', 'complete'):
                signing = self.content.contracts[tid].signing
                if signing and signing.paid:
                    orders[tid] = job.id
            if job.state == 'complete':
                awaiting_pay.add(tid)
                if ((len(job.roster) > 1 or tid in completed) and player.id not in job.paid
                        and player.id not in contracts.state.engine.earners(job, self.game.deleting)):
                    no_share.add(tid)
        receipts = frozenset(job.branch_group for tid in completed
                             if (job := self.content.contracts.get(tid)) and job.branch_group)
        season = self.season_facts(player)
        marked = bool(player.marked_until and
                      datetime.fromisoformat(player.marked_until) > self.clock.now_utc())
        return Facts(grade=player.grade, archetype=player.archetype, faction=player.faction,
            standing=dict(player.standing), legal=player.legal_at is not None, marked=marked,
            enemy=talker is not None and relation(self.content.factions, player.faction, talker.faction) == 'H',
            balance=season.balance, met=frozenset(player.progress.get('met_talkers', ())),
            items=frozenset(self.commerce.items[iid].template for iid in player.inventory
                            if iid in self.commerce.items and self.commerce.items[iid].owner == player.id),
            contracts=assigned, completed=completed, awaiting_pay=frozenset(awaiting_pay),
            no_share=frozenset(no_share), orders=orders,
            copies=frozenset(copies(player, self.content)),
            shipped=any(not note for note in player.progress.get('freight', {}).values()),
            card=player.progress.get('introduction', ''),
            plate=self.visible_plate(session),
            hurt=self.hurt(session), reprinted=bool(player.progress.get('last_decant')),
            inscriptions=dict(player.progress.get('inscriptions', {})),
            told=dict(player.progress.get('told', {})),
            evidence=frozenset(contracts.state.journal.get(player.id, ())), receipts=receipts,
            services={sid: node.state for sid, node in contracts.state.services.nodes.items()},
            season_stage=season.stage, chronicle=dict(season.choices or {}),
            events=frozenset(eid for eid in self.content.events if contracts.event_active(eid)),
            visits=dict(player.progress.get('talk_visits', {})),
            # #350 4e: an old save without the keys reads as no run.
            core_runs=dict(player.progress.get('core_runs', {})),
            got_forecast=got_forecast(player.progress),
            recent_runs=lattice.encounters.recent_runs() if (lattice := getattr(self.core, 'lattice', None)) else {},
            heard_runs=dict(player.progress.get('core_heard', {})))

    def terminal_note(self, session: Session, zone: str, terminal: Any) -> str | None:
        """#316 step 5: a copy someone left on a terminal, not a talker.

        Marks the note read and returns its text, once per character, when
        the terminal's `note_when` holds (the dialogue conditions, validated
        as such). The jack-in logs it as its last line (#367 7392164854), so
        the whole-entry log at 80x24 still shows it. `terminal_notes` lists
        the notes read; the jack-in's own save carries it, and a save
        without it reads as none read.
        """
        spec = getattr(terminal, 'spec', None)
        note = spec.params.get('note') if spec else None
        player = self.game.players.get(session.player_id)
        if not note or player is None:
            return None
        key, read = f'{zone}:{spec.id}', player.progress.get('terminal_notes', ())
        if key in read or not matches(tuple(spec.params.get('note_when', ())), None, self.facts(session, None)):
            return None
        player.progress['terminal_notes'] = sorted({*read, key})
        return str(note)

    def cell_note(self, session: Session, sector: str, cell: Any) -> str | None:
        """#316 G3: a copy someone left in a Lattice cell, the terminal note's twin.

        Returns the note once per character, when the cell's `note_when`
        holds. `cell_notes` lists the notes shown; it is set live at once
        and kept like a heard line (best effort: a busy commerce queue
        leaves it to the next save of the character).
        """
        note = getattr(cell, 'note', '')
        player = self.game.players.get(session.player_id)
        if not note or player is None:
            return None
        key, shown = f'{sector}:{cell.id}', player.progress.get('cell_notes', ())
        if key in shown or not matches(tuple(cell.note_when), None, self.facts(session, None)):
            return None
        player.progress['cell_notes'] = sorted({*shown, key})
        if not self.game.unread(player.id):
            try:
                self.commerce.settle(player, {'progress': deepcopy(player.progress)}, self.commerce.items,
                                     self.commerce.caches, self.commerce.serial, lambda success: None, personal=True)
            except ValueError:
                pass
        return str(note)

    @staticmethod
    def use_runs(progress: dict[str, Any], used: tuple[tuple[str, str], ...], facts: Facts) -> None:
        """#350 4e: mark a known line said for that run, or the anyone line heard."""
        for kind, core in used:
            if kind == 'said':
                progress['core_runs'] = {**progress.get('core_runs', {}),
                                         core: {**progress['core_runs'][core], 'said': True}}
            else:
                progress['core_heard'] = {**progress.get('core_heard', {}), core: facts.recent_runs[core]}

    def contacts(self, zone: Any, around: tuple[int, int] | None = None) -> list[Contact]:
        """The zone's talkers; with `around`, only those within one tile of it.

        #355: the distance is checked before the template and bundle checks,
        so a crowded zone costs only its nearby entries (same result).
        """
        found = []
        objects = zone.objects.values() if around is None else zone.adjacent_objects(around)
        for obj in objects:
            did = obj.spec.params.get('dialogue')
            if (did in self.content.dialogue and not self.content.dialogue[did].machine_mind
                    and self.content.active('dialogue', did)):
                found.append(Contact(did, obj.spec.id, zone.id, obj.spec.tile,
                                     office=bool(obj.spec.params.get('timetable'))))
        actors = zone.actors.values() if around is None else zone.adjacent_actors(around)
        for actor in actors:
            template = self.content.npcs.get(actor.behaviour.get('template'))
            if template and template.dialogue in self.content.dialogue and actor.health > 0:
                did = template.dialogue
                if (not self.content.dialogue[did].machine_mind and self.content.active('dialogue', did)
                        and actor.stance not in ('down', 'dead')):
                    found.append(Contact(did, actor.id, zone.id, actor.position))
        return found

    def receiver(self, cell: Any) -> DialogueNode | None:
        """A street call box, never a new address for a private core."""
        if cell.core_id or cell.uplink or not cell.dialogue:
            return None
        voice = self.content.dialogue.get(cell.dialogue)
        return (voice if voice and voice.terminal and not voice.machine_mind
                and self.content.active('dialogue', voice.id) else None)

    def call_available(self, session: Session, presence: Any) -> bool:
        """Open menus, lessons and surveys already have the interact key."""
        return (not presence.destination and not presence.escape
                and not self.core.lattice.encounters.interaction(session, presence))

    def lines_on_map(self, session: Session, presence: Any, body: dict[str, Any]) -> None:
        """Label known public connections. Only the occupied one gives a voice."""
        lat = self.core.lattice
        if (presence.instance or presence.core or presence.descent
                or lat.presences.get(session.player_id) is not presence):
            return
        cells = lat.sectors.cells[presence.sector]
        key = lat.encounters.keys(presence, "{interact}")
        for item in body.get('cells', ()):
            if (cell := cells.get(item['id'])) and (voice := self.receiver(cell)):
                if cell.id == presence.cell and not self.call_available(session, presence):
                    continue
                item['dial'] = key
                if cell.id == presence.cell:
                    body['handset'] = {'key': key, 'name': voice.name, 'title': voice.title}
                    body['hint'] = lat.encounters.keys(presence,
                        "{interact} call  {jack} jack out  {directions} links  {target_next} target  1-7 cast  R rig")

    def contact(self, session: Session, target: str = '') -> Contact | None:
        if not isinstance(target, str):
            raise ValueError('Choose a nearby talker.')
        presence = self.core.lattice.presences.get(session.player_id)
        if presence is not None:
            if presence.core or presence.instance or presence.descent or presence.destination or presence.escape:
                return None
            cell = self.core.lattice.sectors.cells[presence.sector][presence.cell]
            cid = 'cell:'+presence.sector+':'+cell.id
            if ((not target or target == cid) and (voice := self.receiver(cell))
                    and self.call_available(session, presence)):
                actor = self.sim.avatars[session.user_id].actor
                return Contact(voice.id, cid, actor.zone, actor.position, True)
            return None
        if not self.commerce.present(session):  # An unread body may talk (S48c2); its writes are held.
            return None
        actor = self.sim.avatars[session.user_id].actor
        zone = self.world.zones[actor.zone]
        found = [contact for contact in self.contacts(zone, (actor.x, actor.y))
                 if (not target or contact.target == target)
                 and (not contact.office or target and contact.tile in actor.visible)
                 and max(abs(contact.tile[0]-actor.x), abs(contact.tile[1]-actor.y)) <= 1
                  and zone.entry_policy(actor, contact.tile)
                  and (self.core.combat.visible(actor, zone.actors[contact.target])
                       if contact.target in zone.actors
                       else self.world.object_access(actor, zone.objects[contact.target].spec))]
        # Follow the choice made at the directory or in the crowd,
        # *only* among contacts still visible and within ordinary reach.
        stop = None if target else self.sim.arrival(session)
        found.sort(key=lambda c: (bool(stop and (c.tile not in stop.goals
                                                 or stop.person and c.target != stop.person)),
                                  c.tile != actor.position, c.target))
        return found[0] if found else None

    def office(self, session: Session, open_now: bool) -> str:
        """A second reading at the ticket counter. The sign stays on E.

        Called by the departure board at paint and on a current selection.
        Neither the client nor a passing talk action names a receiver.
        """
        sid = session.id
        if (not self.commerce.ready(session) or session.pending_prompts or sid in self.menus
                or sid in self.sim.external_views or sid in self.commerce.menus or sid not in self.sim.maps):
            return ''
        avatar = self.sim.avatars[session.user_id]
        for obj in self.world.zones[avatar.zone].objects.values():
            if not (obj.spec.params.get('timetable') and obj.spec.params.get('dialogue')):
                continue
            contact = self.contact(session, obj.spec.id)
            if not contact or not contact.office:
                continue
            if open_now:
                try:
                    self.open(session, contact, self.clock.now_tick())
                except ValueError as exc:
                    self.commerce.toast(session, str(exc))
                    return ''
                self.sim.maps.pop(sid, None)
                self.sim.map_opened.pop(sid, None)
                self.sim.reset_view(session, avatar)
            return self.content.dialogue[contact.talker].name
        return ''

    def forget(self, session: Session) -> None:
        """#316 batch 3b: a gone session's speech marks."""
        self.speech.pop(session.id, None)
        self.speech_present.pop(session.id, None)
        self.street_facts.pop(session.id, None)

    def close(self, session: Session) -> None:
        self.reading.pop(session.id, None)
        self.menus.pop(session.id, None)
        self.sim.external_views.pop(session.id, None)
        avatar = self.sim.avatars.get(session.user_id)
        if avatar:
            self.sim.reset_view(session, avatar)

    def show(self, session: Session, contact: Contact, text: str, tick: int,
             greeting: DialogueLine | None = None, order: str = '') -> bool:
        if session.closed or self.contact(session, contact.target) is None:
            return False
        caller = self.sim.avatars[session.user_id].actor
        self.menus[session.id] = TalkerMenu(contact, text, tick, caller.zone,
                                          caller.position, int(caller.behaviour.get('hit_serial', 0)))
        self.reply(session, text, greeting=greeting, order=order)
        # A refused or failed introduction, or walking away during
        # the write, is not a meeting. Only a page can end the errand.
        self.game.lesson(self.game.players[session.player_id], "talk_opened", contact.talker)
        return True

    def undo_meeting(self, player: Any, talker: str, *, forget: bool = True, visits: int | None = None,
                     runs: Mapping[str, Any] | None = None) -> None:
        """Compensate a committed introduction or visit that never reached the caller.

        `forget` takes the talker out of `met_talkers` (a first meeting);
        `visits` restores the visit count read before the open (S48c3c-2);
        `runs` restores the #350 4e run keys read before it.
        """
        def restore() -> None:
            progress = deepcopy(player.progress)
            if forget:
                progress['met_talkers'] = sorted(set(progress.get('met_talkers', ())) - {talker})
            if visits is not None:
                progress['talk_visits'] = {**progress.get('talk_visits', {}), talker: visits}
            for key, value in (runs or {}).items():
                if value is None:
                    progress.pop(key, None)
                else:
                    progress[key] = deepcopy(value)
            self.commerce.settle(player, {'progress': progress}, self.commerce.items,
                                 self.commerce.caches, self.commerce.serial, lambda success: None, personal=True)
        try:
            self.commerce.enqueue_system(restore)
        except ValueError:
            # A full commerce queue may leave the encounter met and lose
            # its first line. Never bypass durability to repair live state.
            pass

    def words(self, session: Session, line: DialogueLine) -> str:
        return addressed(line.text, self.game.signed_name(session)) if line.call_name else line.text

    def open(self, session: Session, contact: Contact, tick: int) -> None:
        # S48b: a talker who is also a counter (Vesper) refuses on E exactly
        # as the counter would, so no page opens and no meeting is recorded.
        # Each offer re-checks at dispatch, for a state that changes later.
        actor = None if contact.lattice else self.world.zones[contact.zone].actors.get(contact.target)
        template = self.content.npcs.get(actor.behaviour.get('template')) if actor else None
        if template and template.vendor:
            truce = getattr(self.core, 'truce', None)
            reason = (truce.talk(session, template.vendor) if truce
                      else self.commerce.service_refusal(session, template.vendor))
            if reason:
                raise ValueError(reason)
        talker = self.content.dialogue[contact.talker]
        player = self.game.players.get(session.player_id)
        facts = self.facts(session, talker)
        chosen = evaluate(talker, facts, self.world.zones[contact.zone].rng)
        job = self.job_line(chosen)
        order = facts.orders.get(job[0], '') if job else ''
        line = self.words(session, chosen)
        # #350 4e: an after-run line is said once per run, so its open writes.
        used = runs_used(chosen)
        # S48c3c-2: a counting talker (its lines use `visits_below`) advances
        # the caller's count on each open, up to its cap, and only when the
        # line reaches the caller. Past the cap an open writes nothing.
        seen = facts.visits.get(talker.id, 0)
        counting = seen < visit_cap(talker)
        met = talker.id in facts.met
        # #316 batch 3b: the page line heard now, kept per character so NEARBY
        # can mark a talker whose page would say something not yet heard.
        heard = self.heard_after(player, talker, facts) if player is not None else None
        if met and not counting and not used:
            # A talk that writes nothing else never waits on a settle: the page
            # shows first, and the heard line is kept only if one can start.
            if self.show(session, contact, line, tick, chosen, order) and heard is not None:
                self.keep_heard(player, heard)
            return
        player = self.game.players[session.player_id]
        wake = self.game.wakes.get(session.id)
        if self.game.unread(player.id) and wake is not None:
            # S48c1 plan: an unread body's meetings are held in the wake record.
            if talker.id not in wake.met:
                wake.met.append(talker.id)
            player.progress['met_talkers'] = sorted(set(wake.met))
            shown = self.show(session, contact, line, tick, chosen, order)
            if shown and used:
                self.use_runs(player.progress, used, facts)  # Held live, like its meetings.
            if shown and heard is not None:
                player.progress['heard_lines'] = heard  # Held live, like its meetings.
                self.game.touch(player.id)
            if shown and counting:
                wake.visits[talker.id] = seen+1
                player.progress['talk_visits'] = dict(wake.visits)
                self.game.identities[session.user_id]['wake'] = wake.saved()
                self.game.queue('identity', session.user_id)
            return
        progress = deepcopy(player.progress)
        progress['met_talkers'] = sorted((facts.met & self.content.dialogue.keys()) | {talker.id})
        if counting:
            progress['talk_visits'] = {**progress.get('talk_visits', {}), talker.id: seen+1}
        kept = (('core_runs', 'core_heard') if used else ()) + (('heard_lines',) if heard is not None else ())
        before = {key: deepcopy(player.progress.get(key)) for key in kept} or None
        self.use_runs(progress, used, facts)
        if heard is not None:
            progress['heard_lines'] = heard
        def committed(success: bool) -> None:
            if success:
                # A read-only inventory may have opened during the write.
                external = self.sim.external_views.get(session.id)
                if ((external is None or contact.lattice and external[0] == 'lattice')
                        and session.id not in self.commerce.menus):
                    if self.show(session, contact, line, tick, chosen, order):
                        return
                self.undo_meeting(player, talker.id, forget=not met, visits=seen if counting else None,
                                  runs=before)
            else:
                self.commerce.toast(session, 'The introduction could not be saved. Try again.')
        if not self.commerce.settle(player, {'progress': progress}, self.commerce.items,
                                     self.commerce.caches, self.commerce.serial, committed, personal=True):
            raise ValueError('Let the current transfer settle before talking.')

    def street_key(self, session: Session) -> StreetKey:
        # Different sessions' minutes roll over on different ticks.
        minute = int((self.clock.now_utc().timestamp() + zlib.crc32(session.id.encode()) % 60) // 60)
        marked = self.game.players[session.player_id].marked_until
        under_mark = bool(marked and datetime.fromisoformat(marked) > self.clock.now_utc())
        return (session.player_id, self.game.facts_revision.get(session.player_id, 0), minute,
                self.hurt(session), under_mark, self.visible_plate(session))

    def street_read(self, session: Session, key: StreetKey) -> Facts:
        """One snapshot for the speech marks and the highlighted question.
        Never used to decide an action. Opening and dispatch read afresh.
        """
        cached = self.street_facts.get(session.id)
        if not cached or cached[0] != key:
            self.street_facts[session.id] = key, self.facts(session, None)
        return self.street_facts[session.id][1]

    def speech_marks(self, session: Session, present: frozenset[str] | None = None) -> frozenset[str]:
        """#316 batch 3b (terminal UI 2.4 item 5): the heard talkers in NEARBY whose page
        would now show a line the caller hasn't heard from them yet.

        `present` is the heard talkers in NEARBY; None reuses the last set.
        Recomputed only when the caller's facts revision, the minute (marks,
        events and recent runs expire with time), injury flag, visible lettering or
        `present` changes. No dialogue evaluation per publish.
        """
        player = self.game.players.get(session.player_id)
        if player is None:
            return frozenset()
        heard = player.progress.get('heard_lines')
        if not heard:
            return NO_MARKS  # Nobody heard yet (and every S11 caller): no key, no clock.
        if present is None:
            present = self.speech_present.get(session.id, NO_MARKS)
        self.speech_present[session.id] = present
        present = frozenset(tid for tid in present if tid in heard)  # An undo may have dropped one.
        snapshot = self.street_key(session)
        key = (snapshot, present)
        cached = self.speech.get(session.id)
        if cached is not None and cached[0] == key:
            return cached[1]
        marks: set[str] = set()
        if present:
            facts = self.street_read(session, snapshot)
            variants = {False: facts}  # `enemy` is the only per-talker fact; one copy at most.
            for tid in present:
                talker = self.content.dialogue[tid]
                enemy = relation(self.content.factions, player.faction, talker.faction) == 'H'
                if enemy not in variants:
                    variants[enemy] = replace(facts, enemy=enemy)
                if news(talker, variants[enemy], heard[tid]):
                    marks.add(tid)
        self.speech[session.id] = key, frozenset(marks)
        return self.speech[session.id][1]

    def remembers(self, session: Session, when: tuple[str, ...]) -> bool:
        """Once per viewer revision. The allowed conditions cannot depend
        on the time or the whereabouts of a stranger, so no wall clock read per tile.
        """
        pid = session.player_id
        if pid not in self.game.players:
            return False
        old = self.street_facts.get(session.id)
        if old and old[0][:2] == (pid, self.game.facts_revision.get(pid, 0)):
            facts = old[1]
        else:
            facts = self.street_read(session, self.street_key(session))
        return matches(when, None, facts)

    def told(self, session: Session) -> Mapping[str, Sequence[str]] | None:
        """Only committed replies by this caller, including a late save."""
        player = self.game.players.get(session.player_id)
        return player.progress.get('told') if player else None

    def invite(self, session: Session, body: dict[str, Any]) -> None:
        """Point out a personal question when E can actually reach the speaker.

        No new speech or action. The street's people require direct sight.
        Check the public identity too, so no incidental detail can identify a
        disguised person. Only committed conditions may select a close-up.
        """
        focus, street = body.get('focus'), body.get('street')
        if not street or not focus or focus.get('verb') != 'talk to':
            return
        profile = street.get('people', {}).get(focus['id'])
        if not profile or not (profile['talk'] and profile['beside']):
            return
        actor = self.world.actors.get(focus['id'])
        template = self.content.npcs.get(actor.behaviour.get('template')) if actor else None
        speaker = self.content.dialogue.get(template.dialogue) if template else None
        if not speaker or speaker.name != focus['label'] or not any(o.invite for o in speaker.offers):
            return
        if template.vendor:
            truce = getattr(self.core, 'truce', None)
            if (truce.talk(session, template.vendor) if truce
                    else self.commerce.service_refusal(session, template.vendor)):
                return
        progress = self.game.players[session.player_id].progress
        # A first visit to a counter needs no story lookup for an unread
        # page or a pen the caller has never used.
        candidates = [o for o in speaker.offers if o.invite
                      and (o.kind == 'ask' or not self.game.unread(session.player_id))
                      and not any((c.startswith('wrote ') and not progress.get('inscriptions'))
                                  or (c.startswith('copied ') and not progress.get('lattice_records'))
                                  or (c.startswith('card ') and not progress.get('introduction'))
                                  for c in o.when)]
        if not candidates:
            return
        facts = self.street_read(session, self.street_key(session))
        offers = [o for o in candidates if matches(o.when, speaker, facts)
                  and not (o.kind == 'tell' and o.ref in facts.told.get(speaker.id, ()))]
        # An invitation the reader wrote takes precedence over a question.
        choice = next((o for o in offers if o.kind == 'tell'), offers[0] if offers else None)
        if choice:
            use = resolve_keys('{interact}', keymap_named(self.content.keymaps, session.keymap_id))
            street['glance'] = f'{choice.invite}  {use} then {choice.hotkey.upper()}'
            if choice.picture:
                street['scene'] = choice.picture

    def decorate(self, session: Session, body: dict[str, Any]) -> None:
        """#316 batch 3b: mark NEARBY talkers with news; they sort first after hostiles.

        Only `nearby` changes: its order feeds no Tab, focus or focus label
        (Tab sorts its own candidates; focus is the interaction resolver).
        """
        player = self.game.players.get(session.player_id)
        if player:
            self.invite(session, body)
        nearby = body.get('nearby')
        heard = player.progress.get('heard_lines') if player is not None else None
        if not heard or not nearby:
            self.speech_present[session.id] = NO_MARKS
            return
        talkers: dict[str, str] = {}
        for entry in nearby:
            actor = self.world.actors.get(entry['id'])
            template = self.content.npcs.get(actor.behaviour.get('template')) if actor is not None else None
            tid = template.dialogue if template is not None else None
            if (tid in heard and tid in self.content.dialogue and not self.content.dialogue[tid].machine_mind
                    and self.content.active('dialogue', tid)):
                talkers[entry['id']] = tid
        marks = self.speech_marks(session, frozenset(talkers.values()))
        if not marks:
            return
        for entry in nearby:
            if talkers.get(entry['id']) in marks:
                entry['speech'] = True
        # Owner ruling (#376 7433270017): hostiles stay first, then marked talkers;
        # stable, so the rest keep their order.
        nearby.sort(key=lambda entry: (entry.get('relation') != '!', not entry.get('speech')))

    def keep_heard(self, player: Any, heard: dict[str, list[str]]) -> None:
        """#316 batch 3b: keep the heard line after a page that wrote nothing else.

        Best effort: an unread body holds it live; a busy commerce queue
        skips it, and the mark simply stays until the next talk.
        """
        if self.game.unread(player.id):
            player.progress['heard_lines'] = heard
            self.game.touch(player.id)
            return
        progress = deepcopy(player.progress)
        progress['heard_lines'] = heard
        try:
            self.commerce.settle(player, {'progress': progress}, self.commerce.items,
                                 self.commerce.caches, self.commerce.serial, lambda success: None, personal=True)
        except ValueError:
            pass

    def heard_after(self, player: Any, talker: DialogueNode, facts: Facts) -> dict[str, list[str]] | None:
        """#316 batch 3b: `heard_lines` after this open, or None when it would not change.

        Per talker, the words of the page lines heard (template text, before
        substitution; owner, #376 7443972124), so twins with the same words are
        heard together. Pruned on write to the talkers and texts the content
        still has, so it is bounded by each talker's line count (technical
        lead's constraint iii).
        """
        page = page_line(talker, facts)
        return None if page is None else self.heard_with(player, talker.id, page.text)

    def heard_with(self, player: Any, tid: str, text: str) -> dict[str, list[str]] | None:
        """`heard_lines` with `text` heard from talker `tid`, pruned as above; None
        when it is heard already or is none of that talker's lines."""
        heard = player.progress.get('heard_lines') or {}
        dialogue = self.content.dialogue
        if (tid not in dialogue or text in heard.get(tid, ())
                or text not in {line.text for line in dialogue[tid].lines}):
            return None
        merged = {**heard, tid: [*heard.get(tid, ()), text]}
        return {tid: sorted(set(texts) & {line.text for line in dialogue[tid].lines})
                for tid, texts in sorted(merged.items()) if tid in dialogue}

    def hear(self, player: Any, template: str, text: str) -> None:
        """#316 G1 ruling C (7463711795): a stage's speech that is also one of its
        speaker's page lines counts as heard, so #376's mark doesn't flag the
        speaker for a line the player just heard. Kept like a free talk's."""
        npc = self.content.npcs.get(template)
        heard = self.heard_with(player, npc.dialogue, text) if npc is not None and npc.dialogue else None
        if heard is not None:
            self.keep_heard(player, heard)

    def publish(self, session: Session) -> None:
        if session.id in self.reading:
            self.read_page(session)  # A `read` offer's page stays up until it is put down.
            return
        screen = self.menus[session.id]
        talker = self.content.dialogue[screen.contact.talker]
        offers = self.offers(session, talker)
        if screen.contact.lattice:
            offers = [offer for offer in offers if offer.kind in ('read', 'ask', 'tell')]
        actor = self.world.zones[screen.contact.zone].actors.get(screen.contact.target)
        label = talker.name
        portrait = ''
        if actor is not None:
            template = self.content.npcs.get(actor.behaviour.get('template'))
            if template and template.presents:
                viewer = self.sim.avatars[session.user_id].actor
                label = presentation.name(actor, viewer, self.content)
            elif (template and template.dialogue == talker.id
                  and 'face-' + talker.id in self.content.pictures):
                # The public speaker picks the image. Never send the face of
                # an actor using a cover, even to someone who knows the name.
                portrait = 'face-' + talker.id
        subtitle = talker.title
        if talker.terminal and actor is None:
            # A public, wired voice at a fixture. No actor, whereabouts
            # or recruitment privilege is implied by the receiver.
            if 'face-' + talker.id in self.content.pictures:
                portrait = 'face-' + talker.id
            if not screen.contact.lattice and talker.faction and (player := self.game.players.get(session.player_id)):
                subtitle += f'   Standing {player.standing.get(talker.faction, 0):+d}'
        title = label+(' - '+subtitle if subtitle else '')
        hint = ('Choose an action; move' if offers else 'Move') + ' or Esc/B leaves'
        body = menu(title, [], 0, screen.line,
                    'Choose an action  Esc/B leaves' if screen.contact.lattice else hint)
        body['kind'] = 'talker'
        if screen.said:
            body['said'] = screen.said
            if screen.asked:
                body['asked'] = screen.asked
        if portrait:
            body['portrait'] = portrait
        if screen.printout and (reader := self.game.players.get(session.player_id)):
            body['keepsake'] = {'picture': screen.printout.picture, 'title': screen.printout.title,
                               'reader': reader.name}
        elif screen.contact.lattice and talker.terminal and talker.receiver:
            # The public sign can have a foreground on the street. No
            # people, field substitutions or live view of that place here.
            body['still'] = {'picture': talker.receiver, 'title': title, 'reader': ''}
        elif (actor is None and talker.terminal and not screen.contact.lattice
              and (look := self.content.looks.get(screen.contact.zone))
              and (reader := self.game.players.get(session.player_id))
              and (avatar := self.sim.avatars.get(session.user_id))):
            if picture := looks.close_up(look, screen.contact.target, avatar.actor.position,
                                         reader.progress.get('told', {})):
                body['still'] = {'picture': picture, 'title': title, 'reader': reader.name}
        body['walk_away'] = not screen.contact.lattice
        body['actions'] = [{'key': offer.hotkey.lower(), 'label': self.offer_label(session, offer)}
                           for offer in offers]
        # P12: no 'b Back' action; b and Esc close the page in the client.
        self.sim.external_views[session.id] = 'menu', body

    def offer_label(self, session: Session, offer: Offer) -> str:
        """#316: a Forecast row carries the caller's price (7386460637 §3)."""
        if offer.kind == 'forecast':
            return f'{offer.label} ({self.core.events.forecasts.price(session, offer)} chits)'
        return offer.label

    def counter(self, session: Session, bound: Callable[[Any], bool]) -> str:
        """The counter a talk-page action uses (technical lead, S48e finding 1):
        one beside the caller, as before, or, when the caller stands within one
        tile of the talker they opened the page at in person, the bound counter
        in the same zone nearest that talker and within two tiles of where the
        talker stands now (their own counter). Records the reach for the menu it
        opens; every other check (Marked, residents, contention) is unchanged."""
        self.commerce.reach.pop(session.id, None)
        actor = self.sim.avatars[session.user_id].actor
        contact = self.menus[session.id].contact
        talker = (self.world.zones[actor.zone].actors.get(contact.target)
                  if contact.zone == actor.zone and not contact.lattice else None)

        def apart(tile: tuple[int, int]) -> int:
            return max(abs(tile[0]-actor.x), abs(tile[1]-actor.y))
        reach = talker is not None and apart(talker.position) <= 1

        def own(tile: tuple[int, int]) -> bool:
            # The talker's own counter: within 2 of where they stand now, not
            # any object in the zone that shares their handler (TL, S48e).
            return reach and max(abs(tile[0]-talker.x), abs(tile[1]-talker.y)) <= 2
        counters = [obj for obj in self.world.zones[actor.zone].objects.values()
                    if bound(obj) and (apart(obj.spec.tile) <= 1 or own(obj.spec.tile))]
        # Beside the caller first, in the old order; then nearest the talker.
        counters.sort(key=lambda obj: (0, 0) if apart(obj.spec.tile) <= 1 else
                      (1, max(abs(obj.spec.tile[0]-talker.x), abs(obj.spec.tile[1]-talker.y))))
        if not counters:
            return ''
        target = counters[0].spec.id
        self.commerce.reach[session.id] = actor.zone, target, actor.position
        return target

    def board(self, session: Session, giver: str, wanted: str = '', *, sheet: bool = False) -> None:
        target = self.counter(session, lambda obj: obj.spec.params.get('contract_handler') == giver)
        reach = self.commerce.reach.get(session.id)
        panels = self.core.contracts.panels
        try:
            handler = panels.station(session, target)
        except ValueError:
            self.commerce.reach.pop(session.id, None)
            raise
        panel = ContractPanel(self.clock.now_tick(), target, handler)
        self.close(session)
        panels.menus[session.id] = panel
        if reach is not None:
            self.commerce.reach[session.id] = reach
        rows = panels.rows(session, panel)
        if sheet:
            # Open precisely the same confirmation as T on this board.
            # Never pass a request to a replacement row. The next key,
            # including Y, still belongs to the board and all its checks.
            index = next((i for i, row in enumerate(rows) if row['id'] == wanted), None)
            if index is not None:
                panel.cursor = index
                _, actions = panels.card(session, panel, wanted)
                if any(a['key'] == 't' for a in actions):
                    panels.act(session, panel, 't', wanted)
            return
        instances = self.core.contracts.state.engine.instances
        # S48e finding 2: a stage pending at this counter takes the cursor, so
        # its board action is the first thing on the card.
        pending = next((index for index, row in enumerate(rows) if reach is not None
                        and row['id'] in instances and panels.granted(session, panel, instances[row['id']])), None)
        panel.cursor = pending if pending is not None else next(
            (index for index, row in enumerate(rows) if row['id'] == wanted), 0)

    def read_page(self, session: Session) -> None:
        from karst41.server.wake import briefing
        ref, screen, page = self.reading[session.id]
        book = briefing(self.content, screen, session.caps["width"], session.caps["height"], ref)
        page = min(page, len(book) - 1)
        total = sum(1 for n in range(1, 10) if f"{ref}-{n}" in self.content.text)
        talker = self.content.dialogue[self.menus[session.id].contact.talker]
        self.sim.external_views[session.id] = 'text', {
            "title": f"{talker.name.upper()} - {screen}/{total} ({page + 1}/{len(book)})",
            "lines": book[page], "flow": True, "page": 1, "pages": 1,
            "hint": "Any key continues  Esc/B returns", "clear_prompt": True}

    def turn_page(self, session: Session, key: str) -> None:
        ref, screen, page = self.reading[session.id]
        if key in ('escape', 'b'):
            self.reading.pop(session.id)
            self.publish(session)
            return
        from karst41.server.wake import briefing
        page += 1
        if page >= len(briefing(self.content, screen, session.caps["width"], session.caps["height"], ref)):
            screen, page = screen + 1, 0
        if f"{ref}-{screen}" not in self.content.text:
            self.reading.pop(session.id)
            self.publish(session)
            return
        self.reading[session.id] = ref, screen, page
        self.read_page(session)

    def dispatch(self, session: Session, offer: Offer) -> None:
        if offer.kind == 'read':
            self.reading[session.id] = offer.ref, 1, 0
            self.read_page(session)
            return
        if self.menus[session.id].contact.lattice and offer.kind not in ('ask', 'tell'):
            raise ValueError('Return to the physical counter to use this service.')
        if isinstance(offer, PaySheet):
            screen = self.menus[session.id]
            contact = self.contact(session, screen.contact.target)
            if not contact or contact.talker != screen.contact.talker:
                raise ValueError('Catch up to them first.')
            self.board(session, contact.talker, offer.order, sheet=True)
            return
        if offer.kind == 'contract':
            template = self.content.contracts[offer.ref]
            owner = self.core.contracts
            offer_id = next((job.id for job in owner.state.engine.instances.values()
                             if job.template == template.id
                             and session.player_id in {member.player for member in job.roster}), '')
            if not offer_id:
                offer_id = (template.id if template.story else next(
                    (job.id for job in owner.state.engine.board(template.giver, owner.now())
                     if job.template == template.id), ''))
            self.board(session, template.giver, offer_id)
        elif offer.kind == 'service' and offer.ref in self.content.services:
            service = self.content.services[offer.ref]
            self.board(session, self.content.contracts[service.contract].giver, 'service:'+service.id)
        elif offer.kind in ('vendor', 'service'):
            actor = self.sim.avatars[session.user_id].actor
            contact = self.menus[session.id].contact
            self.commerce.reach.pop(session.id, None)
            beside = sorted((obj for obj in self.world.zones[actor.zone].objects.values()
                             if obj.spec.params.get('vendor') == offer.ref
                             and max(abs(obj.spec.tile[0]-actor.x), abs(obj.spec.tile[1]-actor.y)) <= 1),
                            key=lambda obj: (obj.spec.id != contact.target,
                                             obj.spec.tile != actor.position, obj.spec.id))
            target = (beside[0].spec.id if beside else
                      self.counter(session, lambda obj: obj.spec.params.get('vendor') == offer.ref))
            if not target:
                raise ValueError('Stand beside that counter before choosing its terms.')
            reach = self.commerce.reach.get(session.id)
            try:
                self.commerce.vendor(session, target)
                if offer.kind == 'service':
                    self.core.progression.clinics.counter(session, target)
                self.close(session)
                if offer.kind == 'service':
                    self.core.progression.clinics.open(session, target)
                else:
                    self.commerce.menus[session.id] = CommerceMenu('vendor', target,
                                                                  opened=self.clock.now_tick())
            except ValueError:
                self.commerce.reach.pop(session.id, None)
                raise
            if reach is not None:
                self.commerce.reach[session.id] = reach  # Clinics.open closes commerce first.
        elif offer.kind == 'recruit':
            target = self.menus[session.id].contact.target
            factions = self.core.factions.station(session, target)
            if offer.ref not in factions:
                raise ValueError('That contact cannot recruit for this faction.')
            self.close(session)
            self.core.factions.input(session, Frame('intent', {
                'name': 'faction.open', 'args': {'target': target}}), self.clock.now_tick())
            self.core.factions.menus[session.id].cursor = factions.index(offer.ref)
        elif offer.kind == 'tell':
            self.tell(session, offer)
        elif offer.kind == 'ask':
            # Entities 1.11 (S44): the question as the caller's speech, the
            # answer as the talker's, which replaces the page line. Grants nothing.
            screen = self.menus[session.id]
            talker = self.content.dialogue[screen.contact.talker]
            answer = self.words(session, next(line for line in talker.lines if line.id == offer.ref))
            player = self.game.players[session.player_id]
            asked = self.ask(session, screen, offer, player.name)
            self.reply(session, answer, asked=asked, topic=offer.ref, narrated=offer.narrated)
        elif offer.kind == 'forecast':
            # #316 (7386824397): her priced read; the page stays open with her line.
            talker = self.content.dialogue[self.menus[session.id].contact.talker]
            self.core.events.forecasts.sell(session, offer, talker, lambda text: self.reply(session, text))
        elif offer.kind == 'travel':
            avatar = self.sim.avatars[session.user_id]
            choice = self.sim.interaction_target(avatar)
            if (not isinstance(choice.value, Exit) or choice.value.hidden
                    or choice.value.target_zone != offer.ref):
                raise ValueError('Stand beside that route before choosing travel.')
            self.close(session)
            self.sim.interact(session, avatar, self.clock.now_tick(), choice=choice)

    def wait_to_tell(self, session: Session, screen: TalkerMenu, offer: Offer) -> None:
        """Hold one personal reply in the normal bounded player queue.

        Save no proposed progress here. On our turn read today's record,
        including anything the earlier transfer changed. Walking away
        or turning the page cancels a reply still waiting to start.
        """
        sid, pid = session.id, session.player_id
        if sid in self.waiting_tells:
            return  # A repeated key gets no second place.
        page, revision = replace(screen), session.view_revision

        def resume() -> None:
            self.waiting_tells.discard(sid)
            avatar = self.sim.avatars.get(session.user_id)
            if (session.closed or self.core.sessions.active.get(sid) is not session
                    or session.player_id != pid or pid not in self.game.players
                    or pid in self.game.deleting or self.game.unread(pid) or not avatar
                    or avatar.actor.id != pid or session.pending_prompts
                    or self.menus.get(sid) is not screen or screen != page
                    or sid in self.reading or sid in self.sim.maps
                    or (avatar.actor.zone, avatar.actor.position) != (page.caller_zone, page.caller_tile)
                    or int(avatar.actor.behaviour.get('hit_serial', 0)) != page.hit_serial):
                return
            view = self.sim.external_views.get(sid)
            if not view or view[0] != 'menu' or view[1].get('kind') != 'talker' or not session.fresh(revision):
                return
            try:
                talker = self.content.dialogue[page.contact.talker]
                if offer not in self.offers(session, talker):
                    return
                self.tell(session, offer)  # Check reach and settle as usual.
            except (ValueError, KeyError) as exc:
                self.commerce.toast(session, str(exc) if isinstance(exc, ValueError) else 'That contact is unavailable.')

        self.commerce.enqueue_player(resume)
        self.waiting_tells.add(sid)  # Only called with a commit pending.

    def tell(self, session: Session, offer: Offer) -> None:
        """Exchange a personal detail. Never give an item or grant a job.

        Both the option and reach belong to the session. A save completes
        the exchange even if someone walks away in the meantime. It can
        never replace another conversation on screen.
        """
        screen = self.menus[session.id]
        contact = self.contact(session, screen.contact.target)
        if not contact or contact.talker != screen.contact.talker:
            raise ValueError('Catch up to them first.')
        talker = self.content.dialogue[contact.talker]
        answer = self.words(session, next(line for line in talker.lines if line.id == offer.ref))
        player = self.game.players[session.player_id]

        def spoken(success: bool, *, already: bool = False) -> None:
            if success and not already and talker.stitches:
                self.sim.quilts.stitch(talker.id, offer.ref)
            if session.closed or session.player_id != player.id:
                return
            if not success:
                self.commerce.toast(session, 'The words fail you. Try again.')
                return
            if self.menus.get(session.id) is screen:
                asked = self.ask(session, screen, offer, player.name)
                self.reply(session, answer, offer.keepsake, asked=asked, topic=offer.ref, narrated=offer.narrated)

        if offer.ref in player.progress.get('told', {}).get(talker.id, ()):
            spoken(True, already=True)
            return
        if self.commerce.pending and not talker.stitches:
            self.wait_to_tell(session, screen, offer)
            return
        progress = deepcopy(player.progress)
        told = progress.get('told', {})
        # The installed replies bound the size of the personal record.
        replies = set(told.get(talker.id, ())) | {offer.ref}
        told[talker.id] = sorted(replies)
        progress['told'] = {
            tid: sorted(set(refs) & {o.ref for o in node.offers if o.kind == 'tell'})
            for tid, refs in told.items() if (node := self.content.dialogue.get(tid))
        }
        if offer.keepsake:
            # One bounded list in the same commit, in the order received.
            earlier = self.core.contracts.panels.keepsakes(player.id)
            page = f'print:{talker.id}:{offer.ref}'
            progress['print_order'] = [*earlier, page]
            progress['journal_latest'] = {'id': page, 'at': self.clock.now_utc().timestamp()}
        if not self.commerce.settle(player, {'progress': progress}, self.commerce.items,
                                     self.commerce.caches, self.commerce.serial, spoken, personal=not talker.stitches):
            raise ValueError('A save is in progress. Try that reply again.')

    @staticmethod
    def spoken_id(session: Session, before: int) -> str:
        # Only a delivered line can appear above the log in the conversation.
        # Paced speech may still be in the queue, without a line id.
        if session.log_serial > before and session.log_ring:
            return session.log_ring[-1]['id']
        return ''

    def ask(self, session: Session, screen: TalkerMenu, offer: Offer, name: str) -> str:
        before = session.log_serial
        channel = 'lat' if screen.contact.lattice else 'zone'
        session.emit(f'{name}: {offer.asks}', kind='speech', channel=channel, role='chan_'+channel,
                     at=self.clock.now_utc().isoformat(), speaker=name, speaker_role='caller')
        return self.spoken_id(session, before)

    def inspection(self, contact: Contact, talker: DialogueNode) -> bool:
        """A voice at an intercom can speak. A handprint or cloth cannot."""
        if contact.lattice:
            return False
        obj = self.world.zones[contact.zone].objects.get(contact.target)
        return bool(contact.office or talker.stitches or obj and obj.spec.kind == 'fixture')

    @staticmethod
    def job_line(greeting: DialogueLine | None) -> tuple[str, int] | None:
        """Follow a definite job greeting, never a chance or one-use line."""
        if greeting and greeting.required and not runs_used(greeting):
            for condition in greeting.when:
                if condition.startswith('contract_stage '):
                    _, job, index = condition.split()
                    return job, int(index)
        return None

    def at_settlement(self, session: Session, screen: TalkerMenu) -> bool:
        """Nobody else's wage, and no new meeting, menu or counter action."""
        order = self.core.contracts.state.engine.instances.get(screen.order)
        pid = session.player_id
        if not order or order.state != 'turned_in' or pid in order.withdrawn or pid in self.game.deleting:
            return False
        signing = self.content.contracts[order.template].signing
        if not signing:
            return False
        self.reply(session, signing.paid if pid in order.paid else signing.unpaid)
        return True

    def change_of_job(self, session: Session, screen: TalkerMenu) -> bool:
        """Game 13.4. Someone else may bring in the parcel while you talk.

        Follow the later step or the committed close of the same job.
        Don't interrupt an answer or a reading. Never draw a random line
        or consume a visit on the caller's behalf.
        """
        if (not screen.job or session.id in self.reading or session.pending_prompts
                or session.pace or self.commerce.pending):
            return False
        revision = self.game.facts_revision.get(session.player_id, 0)
        if screen.checked == revision:
            return False
        screen.checked = revision
        talker = self.content.dialogue[screen.contact.talker]
        facts = self.facts(session, talker, follow=screen.order)
        job, index = screen.job
        step = facts.contracts.get(job, -1)
        if screen.order and facts.orders.get(job) != screen.order:
            return self.at_settlement(session, screen)
        # A different copy can pay this worker while our own copy is
        # still on the counter. Its wage then changes without a new step.
        if step < index or (step == index and not (screen.order and job in facts.no_share)):
            return False
        next_line = page_line(talker, facts)
        if not next_line or self.job_line(next_line) != (job, step):
            return False
        words = self.words(session, next_line)
        if words == screen.line:
            screen.job = job, step
            return False
        self.reply(session, words, greeting=next_line, order=screen.order)
        player = self.game.players[session.player_id]
        if heard := self.heard_after(player, talker, facts):
            self.keep_heard(player, heard)
        return True

    def reply(self, session: Session, text: str, printout: Keepsake | None = None, *,
              asked: str = '', topic: str = '', greeting: DialogueLine | None = None,
              narrated: bool = False, order: str = '') -> None:
        """The talker's answer to an offer: it replaces the page line and enters the log."""
        screen = self.menus.get(session.id)
        if screen is None:
            return
        talker = self.content.dialogue[screen.contact.talker]
        screen.line, screen.printout = text, printout
        screen.topic = topic if topic and any(o.follow == topic for o in talker.offers) else ''
        screen.job = self.job_line(greeting)
        screen.order = order if screen.job else ''
        before = session.log_serial
        actor = self.world.zones[screen.contact.zone].actors.get(screen.contact.target)
        if actor is not None and not screen.contact.lattice and not narrated:
            self.sim.speak(session, actor, text)
        elif narrated or self.inspection(screen.contact, talker):
            self.sim.log(session, text)
        else:
            channel = 'lat' if screen.contact.lattice else 'zone'
            session.emit(talker.name+': '+text, kind='speech', channel=channel, role='chan_'+channel,
                         at=self.clock.now_utc().isoformat(), speaker=talker.name, speaker_role='service')
        screen.asked, screen.said = asked, self.spoken_id(session, before)
        self.publish(session)

    def interaction(self, session: Session, frame: Frame) -> Interaction | None:
        if session.player_id not in self.game.players:
            return None
        if session.id in self.menus:
            return Interaction()
        name = frame.data.get('name', '') if frame.type == 'intent' else ''
        external = self.sim.external_views.get(session.id)
        network = bool(session.player_id in self.core.lattice.presences and external and external[0] == 'lattice')
        if (not (interact(frame) or name == 'talk') or session.pending_prompts
                or external and not network or session.id in self.game.screens
                or session.id in self.sim.maps or session.id in self.commerce.menus):
            return None
        target = frame.data.get('args', {}).get('target', '') if name == 'talk' else ''
        if not isinstance(target, str):
            return Interaction()
        contact = self.contact(session, target)
        if contact is None or contact.office:
            return None
        talker = self.content.dialogue[contact.talker]
        actor = self.world.zones[contact.zone].actors.get(contact.target)
        viewer = self.sim.avatars[session.user_id].actor
        label = presentation.name(actor, viewer, self.content) if actor else talker.name
        verb = 'inspect' if self.inspection(contact, talker) else 'talk to'
        return Interaction(Focus(contact.target, label, verb), contact,
                           None if contact.lattice else contact.tile,
                           actor.id if actor else None, kind='dialogue')

    def input(self, session: Session, frame: Frame, tick: int, *, interaction: Interaction | None = None) -> bool:
        name = frame.data.get('name', '') if frame.type == 'intent' else ''
        key = frame.data.get('k', '').lower() if frame.type == 'key' else ''
        screen = self.menus.get(session.id)
        try:
            if screen and session.id in self.reading:
                if key or name == 'menu_close':
                    self.turn_page(session, 'escape' if name == 'menu_close' else key)
                return True
            if screen:
                if name == 'menu_close' or key in ('escape', 'b'):
                    self.close(session)
                else:
                    value = frame.data.get('args', {}).get('key', '') if name == 'menu_select' else key
                    action = value.lower() if isinstance(value, str) else ''
                    if name == 'menu_select' and not session.fresh(frame.data.get('expected_revision')):
                        return True
                    talker = self.content.dialogue[screen.contact.talker]
                    offer = next((offer for offer in self.offers(session, talker)
                                  if offer.hotkey.lower() == action), None)
                    if offer:
                        self.dispatch(session, offer)
                    elif not screen.contact.lattice:
                        movement = key_action(self.core.keymap, session, frame)
                        if movement in ('move', 'sprint') or movement.startswith(('move_', 'sprint_')):
                            self.close(session)
                            return False
                return True
            if interaction is not None and interaction.kind != 'dialogue':
                return False  # The composite route selected a mission or board.
            choice = interaction or self.interaction(session, frame)
            if choice is not None:
                if choice.value is not None:
                    self.open(session, choice.value, tick)
                return True
        except (ValueError, KeyError) as exc:
            self.commerce.toast(session, str(exc) if isinstance(exc, ValueError) else 'That contact is unavailable.')
            return True
        return False

    def tick(self, ctx: TickContext) -> None:
        self.ambience.tick(ctx.tick, ctx.sessions, self.playing)
        if not self.content.dialogue:
            return
        for sid, screen in tuple(self.menus.items()):
            session = self.core.sessions.active.get(sid)
            if not session:
                self.menus.pop(sid, None)
                self.sim.external_views.pop(sid, None)
                continue
            caller = self.sim.avatars[session.user_id].actor
            if int(caller.behaviour.get('hit_serial', 0)) != screen.hit_serial:
                self.close(session)
                continue
            contact = self.contact(session, screen.contact.target)
            if (contact is None or ctx.tick-screen.opened >= MENU_TIMEOUT_SECONDS*TICK_HZ
                    and self.world.zones[contact.zone].allows_hostile(contact.tile)):
                target = self.world.actors.get(screen.contact.target)
                if (contact is None and not screen.contact.lattice and target is not None
                        and target.health > 0 and target.stance not in ('down', 'dead')
                        and (caller.zone, caller.position) == (screen.caller_zone, screen.caller_tile)
                        and (target.zone != caller.zone or max(abs(target.x-caller.x), abs(target.y-caller.y)) > 1)):
                    session.emit(presentation.name(target, caller, self.content)+' walks off.',
                                 kind='system', channel='system', role='muted',
                                 at=self.clock.now_utc().isoformat())
                self.close(session)
            elif contact.talker != screen.contact.talker:
                self.close(session)
            elif not self.change_of_job(session, screen):
                self.publish(session)
