"""Pure display/input state. Game state and menu decisions stay on the server."""

from collections import deque
from copy import deepcopy
import re
from typing import Any

from karst41.hints import focus_context, street_keys
from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door import chrome
from karst41.door.directions import Directions
from karst41.door.doorinfo import DoorInfo
from karst41.door.layout import compute
from karst41.door.palette import Palette, resolve_tier
from karst41.door.screens import (
    SessionWarnings, bound_key, first_run, help_pages, lease_line, movement_keys, this_screen, title,
)
from karst41.door.views import LinePrompt, Renderer, render_menu, render_text
from karst41.door.views.zone import render_zone
from karst41.door.views.lattice import render_lattice
from karst41.door.log import rows as log_rows
from karst41.door.present.context import Context
from karst41.door.present.paint import Paint
from karst41.door.present.pictures import Pictures
from karst41.picture import from_wire
from karst41.door.present import screen as presentation_screen
from karst41.door.present import chrome as present_chrome
from karst41.door.present import zone as present_zone
from karst41.door.present import handbook, street, switchboard, tram, transcript
from karst41.door.present.chrome import NOTICE_SECONDS, PROTECT_SECONDS
from karst41.server.protocol import Frame, VIEW_KINDS

NOTICE_QUEUE = 4  # S44: notices waiting behind the shown one.
from karst41 import truce_text


class Display:
    def __init__(self, info: DoorInfo, request_prefix: str = "client", *, presentation: bool = False) -> None:
        self.info = info
        self.layout = compute(info.width, info.height)
        self.palette = Palette({}, resolve_tier(info.color_depth))
        self.presentation = presentation
        self.plan_only = False
        self.platform_page = 0
        self.observing: str | None = None
        self.hand_turn: int | None = None
        self.directions: Directions | None = None
        self.street_id = ''
        self.paint = Paint(self.palette)
        self.context = Context()
        self.body_safety: str | None = None
        self.header_facts: dict[str, Any] = {}
        """Threat facts and the name on the last body's band (UI 2)."""
        self.kind = "text"
        self.body = title()
        self.revision = 0
        self.keymap: dict[str, Any] = {}
        self.local: dict[str, Any] | None = None
        self.local_lines: list[str | dict[str, str]] = []
        self.local_page = 0
        self.logs: deque[dict[str, Any]] = deque(maxlen=500)  # Game design §11.
        self.log_ids: set[str] = set()
        self.prompt: LinePrompt | None = None
        self.key_prompt: dict[str, Any] | None = None
        self.toast: tuple[str, str, float] | None = None
        self.notice_started = 0.0
        self.notice_pressed = self.notice_header = False
        self.release_seen: float | None = None  # The newest `me.danger_release` seen (#253).
        # S48c3b, the Ctrl-P read-back (architecture 3, #260): a spoken line
        # that arrived on this connection and was cut or left the log before
        # it was ever drawn whole sends `log_missed`, once per connection.
        # Lines are known by a sequence stamp, never id(): a freed line's
        # address is reused at once, which would mistake one line for another.
        # The counter never resets, so old lines can't collide with new ones.
        self.log_seq = 0
        self.live_lines: set[int] = set()
        self.log_whole: set[int] = set()
        self.missed_sent = False
        self.outbox: list[Frame] = []
        # S44: a rule's price, stated before it is paid (terminal UI 2.1).
        self.notice_price = False  # The shown notice is a price notice.
        self.notice_hold = True  # The shown notice waits for a key (a confirmation doesn't).
        self.price_noticed = False  # The first-target notice, once per session.
        self.truce_keeper: str | None = None  # The truce of the zone view last drawn (S48e).
        # Notices waiting their turn (text, role, seconds, price). A price
        # notice waits behind an unread notice. An ordinary notice shows at
        # once, and an interrupted price notice comes back after it. Price
        # notices are never dropped (at most two a session).
        self.notice_queue: deque[tuple[str, str, float, bool]] = deque()
        self.confirm_exit = False
        self.leaving = False
        self.connected = False
        self.dirty = self.force_full = True
        self.last_render = -1.0
        self.previous: CellBuffer | None = None
        self.resync_pending = False
        self.unsupported_view = False
        self.hit_flash = False
        self.counter = 0
        self.request_prefix = request_prefix
        self.selected_keymap = "arrows"
        self.warnings = SessionWarnings(info.session_limit)
        self.renderers: dict[str, Renderer] = {"text": render_text, "dead": render_text, "menu": render_menu, "zone": render_zone, "lattice": render_lattice}

    def resize(self, info: DoorInfo) -> None:
        self.info = info
        self.directions = None
        self.layout = compute(info.width, info.height)
        self.previous = None
        self.force_full = self.dirty = True
        if self.local and (self.local.get("_guide") or self.local.get("_wire")):
            self.open_help()
        if self.local and self.local.get("title") == "SCROLLBACK":
            self._scrollback(self.local.get('_history'), resize=True)

    def receive(self, frame: Frame, now: float) -> list[Frame]:
        self.danger_release()  # Keep the outgoing zone view's stamp (#253).
        old_body = self.body.get("body", {}) if self.kind == "wake" else self.body
        old_hit = old_body.get("me", {}).get("hit_serial")
        old_zone = self.body.get("me", {}).get("zone")
        boarding = self.body.get("boarding")
        old_study = self._study() if self.hand_turn is not None else None
        data = frame.data
        result: list[Frame] = []
        if frame.type in ('welcome', 'bye', 'prompt', 'toast'):
            self.directions = None
        if frame.type == "welcome":
            self.street_id = ''
            self.header_facts.pop("name", None)
            self.observing = None
            self.connected = True
            self.release_seen = None  # #253: a new connection starts with no stamp; the server re-sends.
            self.live_lines, self.log_whole, self.missed_sent = set(), set(), False
            self.keymap = data.get("keymap", {})
            settings = data.get("player", {}).get("settings", {}) if isinstance(data.get("player"), dict) else {}
            self.selected_keymap = settings.get("keymap", "arrows")
            self.palette = Palette(data.get("palette", {}), resolve_tier(self.info.color_depth, settings.get("tier")),
                                   settings.get("palette", "default"), classic=not self.presentation)
            self.paint = Paint(self.palette)
            self.paint.pictures = Pictures(self.palette.tier, from_wire(data.get("pictures")))
            self.body, self.kind = title(data.get("motd", "")), "text"
            self.revision = 0
            if self.local is not None and self.local.get("title") == "HELP":
                self.local.pop("_guide", None)
                self.local.pop("_wire", None)
                self.local_page = 0
                self.local_lines = help_pages(self.keymap, self.selected_keymap)
            self.resync_pending = False
            self.unsupported_view = False
            self.prompt = None
            self.key_prompt = None
            self.force_full = True
        elif frame.type == "view":
            if data["kind"] not in VIEW_KINDS:
                self.directions = None
                self.unsupported_view = True
                return []
            # A complete *protocol* snapshot still describes the same
            # terminal (architecture 7). Preserve a requested repaint and
            # force one on recovery, not on every camera scroll.
            if self.resync_pending or self.unsupported_view:
                self.force_full = True
            self.revision, self.kind, self.body = data["rev"], data["kind"], deepcopy(data["body"])
            self.resync_pending = False
            self.unsupported_view = False
            shown = self.body.get("body", {}) if self.kind == "wake" else self.body
            if shown.get("clear_prompt"):
                self.prompt = self.key_prompt = None
        elif frame.type == "delta":
            if self.unsupported_view:
                return []
            try:
                if self.resync_pending or data["base"] != self.revision or data["rev"] <= self.revision:
                    raise ValueError("delta base mismatch")
                document = {"kind": self.kind, "body": self.body}
                self._patch(document, data["ops"])
                if not isinstance(document.get("body"), dict) or not isinstance(document.get("kind"), str) or not document["kind"]:
                    raise ValueError("invalid patched view")
                if document["kind"] not in VIEW_KINDS:
                    self.directions = None
                    self.unsupported_view = True
                    return []
                self.kind, self.body, self.revision = document["kind"], document["body"], data["rev"]
            except (ValueError, KeyError, IndexError, TypeError):
                if not self.resync_pending:
                    result.append(Frame("intent", {"name": "resync", "args": {}}))
                self.resync_pending = True
        elif frame.type == "log":
            for line in data["lines"]:
                token = line.get("id")
                if token and token in self.log_ids:
                    continue
                if len(self.logs) == self.logs.maxlen:
                    self.log_ids.discard(self.logs[0].get("id"))
                self.log_seq += 1
                stored = {**line, '_arrived': now} if self.presentation else dict(line)
                stored['_seq'] = self.log_seq
                self.logs.append(stored)
                if token:
                    self.log_ids.add(token)
                if not data.get("replay") and line.get("kind") == "speech":
                    self.live_lines.add(self.log_seq)  # Replayed history never counts.
        elif frame.type == "prompt":
            self.prompt = LinePrompt(data["id"], data["label"], min(200, data["max_len"])) if data["kind"] == "line" else None
            self.key_prompt = data if data["kind"] == "key" else None
        elif frame.type == "toast":
            price = bool(data.get('price'))
            if price and self.toast is not None:
                self._queue((data['text'], data['role'], data['seconds'], True))
            else:
                if self.toast is not None and self.notice_price:
                    # Feedback is never held back; the price returns after it.
                    self.notice_queue.appendleft((self.toast[0], self.toast[1], NOTICE_SECONDS, True))
                self._show(data['text'], data['role'], data['seconds'], price, now,
                           confirmation=data.get('kind') == 'confirmation', logged=data.get('logged') is True)
        elif frame.type == "bye":
            self.connected = False
        elif frame.type == "pong":
            return []
        if frame.type in ("view", "delta"):
            # A later full view can replace an unpainted menu in the
            # output queue. The street carries the same private choice.
            source = self.body.get("me", {}) if self.kind == "zone" else self.body
            if (self.kind in ("zone", "menu") and not self.resync_pending
                    and isinstance(choice := source.get("controls"), dict)):
                self._controls(choice)
            self._truce_left(now)
            self._target_price(now)
        current = self.body.get("body", {}) if self.kind == "wake" else self.body
        new_hit = current.get("me", {}).get("hit_serial")
        hit = old_hit is not None and new_hit is not None and new_hit != old_hit
        if hit:
            self.hit_flash = True
            self.directions = None
        if self.local and self.local.get("_wire") and (
                frame.type in ('bye', 'prompt') or not self._on_wire() or hit):
            # Leave the live diagram in front after an attack or a jack-out.
            self.local = None
            self.local_lines = []
        if (boarding and self.body.get("ride") and self.local and self.local.get("_guide")):
            # At the bell, show the car. A passenger can keep reading
            # their log, but the platform controls have stopped working.
            self.local = None
        if self.platform_page and (self.kind != 'zone' or frame.type in ('bye', 'prompt')
                                   or not self.body.get('boarding') or not self.body.get('notices')
                                   or old_zone != self.body.get('me', {}).get('zone')
                                   or street.tactical(self.body)):
            self.platform_page = 0
        if self.observing and (self.kind != 'zone' or frame.type in ('bye', 'prompt')
                               or old_zone != self.body.get('me', {}).get('zone')
                               or self.observing not in street.choices(self.body)):
            self.observing = None
        if self.hand_turn is not None and (frame.type in ('welcome', 'bye', 'prompt')
                                            or not old_study or old_study != self._study()):
            self.hand_turn = None
        # The last body's safety and threat facts; both renderers' page
        # headers read them (#316 batch 2b). A Wake that reports a safety is
        # the record opening over the body standing in the hall
        # (server/characters.py publish), so the facts from that body's own
        # zone views stay true and stay shown. A Wake with no body clears
        # both (#386, review 7498531495: not a defect).
        shown = current
        reported = shown.get('body_safety', shown.get('me', {}).get('safety'))
        if reported in ('safe', 'pocket', 'contested', 'open'):
            self.body_safety = reported
        elif self.kind == 'wake':
            self.body_safety = None  # A new Wake has no previous physical body.
            self.header_facts = {}
        if self.kind == 'zone':
            me = self.body.get('me', {})
            self.street_id = me.get('zone', '')
            self.header_facts = {key: me.get(key) for key in presentation_screen.FACTS}
        self.dirty = True
        if self.directions and frame.type in ('view', 'delta'):
            result.extend(self._resume_directions(now))
        return result

    def _controls(self, choice: dict[str, Any]) -> None:
        keymap = choice.get("keymap")
        if keymap in ("arrows", "vi"):
            self.selected_keymap = keymap
        variant = choice.get("palette")
        if variant in ("default", "deutan", "protan") and variant != self.palette.variant:
            # The roles already include the caller's choice of renderer.
            # _present rebuilds the paint and keeps the welcome pictures.
            self.palette = Palette({"roles": self.palette.roles}, self.palette.tier, variant)
            self.force_full = True

    @staticmethod
    def _patch(document: dict[str, Any], ops: list[dict[str, Any]]) -> None:
        if len(ops) > 256:
            raise ValueError("too many delta operations")
        # Copy just the changed paths. The original revision stays
        # intact if even the last operation fails. Hold the copies for
        # the duration so successive list edits cannot recycle an id.
        owned: dict[int, Any] = {}
        for op in ops:
            path = op.get("path", "")
            if not isinstance(path, str) or not path.startswith("/") or len(path) > 1024:
                raise ValueError("invalid delta path")
            parts = [part.replace("~1", "/").replace("~0", "~") for part in path[1:].split("/")]
            if len(parts) > 16:
                raise ValueError("delta nesting limit")
            target: Any = document
            for part in parts[:-1]:
                if isinstance(target, list) and (not part.isdigit() or int(part) >= len(target)):
                    raise ValueError("invalid delta index")
                index: Any = int(part) if isinstance(target, list) else part
                child = target[index]
                if not isinstance(child, (dict, list)):
                    raise ValueError("invalid delta parent")
                if id(child) not in owned:
                    child = target[index] = child.copy()
                    owned[id(child)] = child
                target = child
            if isinstance(target, list) and parts[-1] != "-" and not parts[-1].isdigit():
                raise ValueError("invalid delta index")
            key: Any = int(parts[-1]) if isinstance(target, list) and parts[-1] != "-" else parts[-1]
            action = op.get("op")
            if action == "remove":
                del target[key]
            elif action in ("add", "replace"):
                value = deepcopy(op["value"])
                if isinstance(target, list) and action == "add":
                    if key == "-":
                        target.append(value)
                    elif isinstance(key, int) and 0 <= key <= len(target):
                        target.insert(key, value)
                    else:
                        raise ValueError("invalid delta index")
                else:
                    if action == "replace" and ((isinstance(target, dict) and key not in target) or (isinstance(target, list) and not 0 <= key < len(target))):
                        raise ValueError("missing replace target")
                    target[key] = value
            else:
                raise ValueError("unsupported delta operation")

    def _on_wire(self) -> bool:
        kind = self.body.get("kind") if self.kind == "wake" else self.kind
        return self.presentation and kind == "lattice"

    def open_help(self, lines: list[str | dict[str, str]] | None = None, heading: str = "HELP") -> None:
        guide = None
        wire = lines is None and self._on_wire()
        if lines is None:
            if wire:
                pages = [''] * max(1, self.layout.text_area.height)
            else:
                guide, pages = self._this_screen()
            lines = [*pages, *help_pages(self.keymap, self.selected_keymap)]
        self.local_lines = lines
        self.local_page = 0
        self.local = {"title": heading}
        if guide:
            self.local['_guide'] = guide
        if wire:
            self.local['_wire'] = True
        self.dirty = True

    def _scrollback(self, history: transcript.Scrollback | None = None, *, resize: bool = False) -> None:
        if not self.presentation:
            self.open_help(log_rows(list(self.logs), self.layout.text_area.width), "SCROLLBACK")
            return
        history = history or transcript.Scrollback(tuple(self.logs))
        lines = history.rows(self.layout)
        count = self.layout.text_area.height
        page = max(0, (len(lines) - 1) // count)
        if resize and self.local and self.local.get('_history') and self.local_lines:
            old_count = self.local['_height']
            if (self.local_page + 1) * old_count < len(self.local_lines):
                first = self.local_lines[self.local_page * old_count]
                if isinstance(first, dict):
                    page = next(i // count for i, row in enumerate(lines)
                                if isinstance(row, dict) and row['entry'] == first['entry'])
        self.local_lines = lines
        self.local_page = page
        self.local = {'title': 'SCROLLBACK', '_history': history, '_height': count}
        self.dirty = True

    def _this_screen(self) -> tuple[handbook.Guide | None, list[str]]:
        """Terminal UI 10: in a zone, help's first page is This screen."""
        shown = self.body.get('body', {}) if self.kind == 'wake' else self.body
        kind = self.body.get('kind') if self.kind == 'wake' else self.kind
        if kind != 'zone' or 'viewport' not in shown:
            return None, []
        rows = max(1, self.layout.text_area.height)
        width = (self.layout.full_text_area if self.presentation else self.layout.text_area).width
        me = shown.get('me', {})
        lease = lease_line(present_zone.lease_row(me)) if me.get('lease_days') is not None or me.get('legal_at') else ''
        legend = present_zone.screen_legend(shown)
        if self.presentation and shown.get('street'):
            return handbook.pages(shown, legend, self.keymap, self.selected_keymap, self.layout, lease,
                                  look=self.kind == 'zone' and self._observe_key(), plan=self._plan_key())
        page, rest = this_screen(legend, self.keymap, self.selected_keymap, width, rows, lease)
        if rest:
            rest += [''] * (-len(rest) % rows)  # The full legend, then the existing pages on a fresh page.
        return None, page + rest

    @staticmethod
    def _services(body: dict[str, Any]) -> str:
        # Keep the server's own F9 help group near the socket, including
        # while working. A silent/undisclosed jack adds no special cue.
        if (body.get('jack_focus') or {}).get('label'):
            for group in body.get('hint', '').split('  '):
                if group in ('F9 services', 'F9 notices'):
                    return group
        return ''

    def _lesson_hint(self, body: dict[str, Any], context: list[tuple[str, str]]) -> str:
        lesson, foot = body['lesson'], body.get('on_foot')
        if self.presentation and lesson.get('visit') and self._observe_key() and (faces := street.choices(body)):
            first = body['street'].get('recognise')
            if first not in faces or first != (body.get('focus') or {}).get('id'):
                name = next((p['name'] for p in body['nearby'] if p['id'] == first == faces[0]), 'people')
                call = '[,] ' + name
                lesson = {**lesson, 'text': lesson['short'] + '  ' + call + '  Esc clears', 'short': call}
        walk = ''
        if (foot and foot.get('mark') and not foot.get('reached') and not foot.get('close')
                and lesson.get('short') and lesson.get('marks') and not street.tactical(body)):
            walk = '[' + foot['key'] + '] walk'
        services = self._services(body)
        shared = bool(services and len(context) == 2 and body['focus']['id'] == body['jack_focus']['id']
                      and context[0][1] == context[1][1] and body['jack_focus']['verb'] == 'jack in at')
        return chrome.lesson_hint(lesson, self.layout.hint.width, context,
                                  walk=walk, services=services, shared=shared)

    def _exploration(self, body: dict[str, Any], hint: str) -> str:
        """Replace only the generic weapon list on a quiet, illustrated street.

        A live timer, objective or extra instruction stays in place. Local
        keys use the same collision checks as the actual control.
        """
        if not body.get('street') or street.tactical(body):
            return hint
        weapons, inventory = street_keys(self.keymap, self.selected_keymap)
        if weapons not in hint and self.selected_keymap != 'arrows':
            # A view built before the selected keymap arrived.
            weapons, inventory = street_keys({}, 'arrows')
        if weapons not in hint:
            foot = body.get('on_foot')
            if self.layout.wide or not body.get('objective') or not foot:
                return hint
            hint += '  ' + foot['key'] + (' walk' if foot['mark'] else ' places')
            if foot.get('map') and foot['mark']:
                hint += '  ' + foot['map'] + ' W places'
            return hint
        moving = movement_keys(self.keymap, self.selected_keymap)
        groups = [moving + ' walk'] if moving else []
        if services := self._services(body):
            hint = hint.replace('  ' + services, '')
            groups.insert(0, services)
        if foot := body.get('on_foot'):
            groups.append(foot['key'] + (' to mark' if foot['mark'] else ' places'))
            if not self.layout.wide and foot['mark'] and foot.get('map'):
                groups.append(foot['map'] + ' W places')
        if self._observe_key() and street.choices(body):
            groups.append(', people')
        if body.get('me', {}).get('grade') is None:
            actions = (('character', 'band'), ('map', 'map'), ('leave', 'leave'))
        else:
            actions = (('contracts', 'jobs'), ('inventory', 'kit'), ('map', 'map'),
                       ('character', 'record'), ('leave', 'leave'))
        for action, word in actions:
            if key := bound_key(self.keymap, self.selected_keymap, action):
                groups.append(key + ' ' + word)
        quiet = '  '.join(groups)
        return hint.replace(weapons, '').replace(inventory, quiet)

    def _job_controls(self, body: dict[str, Any], context: list[tuple[str, str]]) -> str:
        """The job has its own line. Keep what E and J will do in sight."""
        width = self.layout.hint.width
        objective = body['objective']
        # At a fork keep both prices on the key row. The verb on
        # shared hardware can describe one method as if it were the other.
        choices = len(objective.get('approach') or ()) > 1
        ways = (chrome.objective_parts(objective)['ways']
                if choices or street.job_line(body, self.layout) else [])
        locked = {way.split(' ', 1)[0].upper() for way in ways}
        context = [(p, name) for p, name in context
                   if not set(p.split(' ', 1)[0].upper().split('/')) & locked]
        first = '  '.join(ways)
        if context:
            raw = '  '.join((p + ' ' + name).rstrip() for p, name in context)
            room = width - display_width(first) - (2 if first else 0)
            here = chrome.focus_hint(raw, room, context, fit_all=True, add_help=False)
            first = '  '.join(filter(None, (first, here)))
        groups = [first] if first else []
        if services := self._services(body):
            groups.append(services)
        foot = body.get('on_foot') or {}
        if foot and not ways and not foot.get('reached') and not street.tactical(body):
            label = ' focus mark' if foot.get('close') else ' walk to mark' if foot['mark'] else ' places'
            groups.append(foot['key'] + label)
        if key := bound_key(self.keymap, self.selected_keymap, 'contracts'):
            jobs = key + ' jobs'
            if (study := objective.get('inspect')) and not ways and not street.tactical(body):
                long = jobs + ' → H ' + study
                if display_width('  '.join([*groups, long])) <= width:
                    jobs = long
            groups.append(jobs)
        if self._observe_key() and street.choices(body):
            groups.append(', people')
        groups.append('? help')
        if foot.get('map') and foot['mark']:
            groups.append(foot['map'] + ' W places')
        if key := bound_key(self.keymap, self.selected_keymap, 'inventory'):
            groups.append(key + ' kit')
        shown = ''
        for group in groups:
            row = (shown + '  ' + group).strip()
            if display_width(row) <= width:
                shown = row
        return shown

    def _observe_key(self) -> bool:
        return not any(',' in keys for mapping in self.keymap.get('keymaps', ())
                       if mapping['id'] == self.selected_keymap
                       for keys in mapping.get('bindings', {}).values())

    def _observe(self, key: str) -> list[Frame] | None:
        """A look is local. Approach and dialogue still go through the server."""
        if self.kind != "zone" or not self.presentation:
            return None
        if key == ',' and self._observe_key():
            if self.body.get('boarding') and self.body.get('notices') and not street.tactical(self.body):
                self.platform_page = (self.platform_page + 1) % (1 + len(self.body['notices']))
                return []
            people = street.choices(self.body)
            if people:
                index = people.index(self.observing) + 1 if self.observing in people else 0
                self.observing = people[index % len(people)]
                return []
        if not self.observing:
            return None
        if key in ('escape', 'b', 'B'):
            self.observing = None
            return []
        if key in ('left', 'right'):
            people = street.choices(self.body)
            if self.observing in people:
                index = people.index(self.observing)
                self.observing = people[(index + (1 if key == 'right' else -1)) % len(people)]
            return []
        person = self.body.get('street', {}).get('people', {}).get(self.observing)
        if person:
            if key in ('e', 'E', 'enter'):
                if not person['talk'] or not person['beside']:
                    return []
                target, self.observing = self.observing, None
                return [Frame('intent', {'name': 'talk', 'args': {'target': target}})]
            if (self.body.get('on_foot') and any(
                    key in m.get('bindings', {}).get('walk_route', ())
                    for m in self.keymap.get('keymaps', ()) if m['id'] == self.selected_keymap)):
                if person['beside']:
                    return []
                return [Frame('intent', {'name': 'walk_near', 'args': {'target': self.observing}})]
        self.observing = None  # Ordinary movement and other commands take over.
        return None

    def _observe_hint(self, body: dict[str, Any]) -> str:
        person = body['street']['people'][self.observing]
        action = ''
        if person['beside']:
            action = 'E talk  ' if person['talk'] else 'Within reach  '
        elif foot := body.get('on_foot'):
            action = foot['key'] + ' walk over  '
        return action + ', next  Left/Right choose  Esc/B street'

    def _plan_key(self) -> bool:
        """Leave remapped server keys, including operator additions, alone."""
        return not any('=' in keys for mapping in self.keymap.get('keymaps', ())
                       if mapping['id'] == self.selected_keymap
                       for keys in mapping.get('bindings', {}).values())

    def _study(self) -> dict[str, Any] | None:
        if self.kind != 'menu' or not self.presentation or not self.connected:
            return None
        study = self.body.get('study')
        if (study and (self.body.get('jack_key') or '').lower() != 'h'
                and not any(a['key'].lower() == 'h' for a in self.body.get('actions', ()))):
            return study
        return None

    def refused(self, reason: str) -> None:
        self.connected = False
        self.local = self.prompt = self.key_prompt = None
        self.hand_turn = None
        self.kind, self.body = "text", {"title": "DISCONNECTED", "lines": [
            "You are barred from the city." if reason == "banned" else "You cannot enter the city.",
            "Press any key to leave."], "page": 1, "pages": 1}
        self.dirty = self.force_full = True

    def _resume_directions(self, now: float) -> list[Frame]:
        waiting = self.directions
        self.directions = None
        if (not waiting or now >= waiting.deadline or not self.connected or self.resync_pending
                or self.unsupported_view or self.prompt or self.key_prompt or self.confirm_exit
                or self.local is not None or self.leaving):
            return []
        ready = waiting.ready(self.kind, self.body)
        if ready is None:
            self.directions = waiting
            return []
        if not ready:
            return []
        result = []
        while waiting.keys:
            key = waiting.keys.pop(0)
            sent = self.key(key, now)
            if not sent or sent[0].data.get('name') == 'walk_stop':
                break
            result.extend(sent)
            if self.directions:
                self.directions.keys = waiting.keys
                self.directions.deadline = waiting.deadline
                break
            # A number on the already selected row needs no new view.
            if not (key.isdigit() and sent[0].data.get('name') == 'menu_select'):
                break
        return result

    def key(self, key: str, now: float) -> list[Frame]:
        # Help, scrollback and the plan stay local. Tell the service to
        # stop even if their key follows the walk key in the same read.
        local = self.local is None and not self.confirm_exit and not self.prompt and not self.key_prompt
        if self.directions:
            if self.connected and local and self.directions.hold(key, now):
                return []
            self.directions = None
        frames = self._key(key, now)
        if (self.presentation and self.connected and local and len(frames) == 1
                and not self.resync_pending and not self.unsupported_view):
            self.directions = Directions.after(self.kind, self.body, self.street_id, key, frames[0], now)
        if (not frames and local and self.connected
                and (self.body.get("on_foot") or self.body.get("walking")
                     or self.body.get("directory"))):
            return [Frame("intent", {"name": "walk_stop", "args": {}})]
        return frames

    def _key(self, key: str, now: float) -> list[Frame]:
        self.dirty = True
        if self.presentation and self.toast is not None and now >= self.notice_started:
            self.notice_pressed = True
            self._expire_notice(now)
        if key == "ctrl-l":
            self.force_full = True
            return []
        if self.confirm_exit:
            self.confirm_exit = False
            if key.lower() == "y":
                self.leaving = True
                return [Frame("bye", {"reason": "logout"})] if self.connected else []
            return []
        if key == "ctrl-x":
            self.confirm_exit = True
            return []
        if self.prompt is not None:
            done, text = self.prompt.key(key)
            if done:
                prompt_id = self.prompt.id
                self.prompt = None
                if text is not None and self.connected:
                    return [Frame("line", {"id": prompt_id, "text": text})]
                if text is None and self.connected:
                    return [Frame("intent", {"name": "prompt_cancel", "args": {"id": prompt_id}})]
            return []
        if self.key_prompt is not None:
            self.key_prompt = None
            return [Frame("key", {"k": key, "t": max(0, int(now * 1000))})] if self.connected else []
        if self.local is not None:
            history = self.local.get('_history')
            if key in ("escape", "b", "B"):
                self.local = None
                if history:
                    self.local_lines = []
            elif history and key == "home":
                self.local_page = 0
            elif history and key == "end":
                self._scrollback(transcript.Scrollback(tuple(self.logs), history.voices))
            elif history and key in ("v", "V"):
                self._scrollback(transcript.Scrollback(history.entries, not history.voices))
            elif key in ("pagedown", "pageup", "pgdn", "pgup"):
                count = max(1, self.layout.text_area.height)
                pages = max(1, (len(self.local_lines) + count - 1) // count)
                self.local_page = max(0, min(pages - 1, self.local_page + (1 if key in ("pagedown", "pgdn") else -1)))
            return []
        if self.connected and (self.observing or key == ","):
            watched = self._observe(key)
            if watched is not None:
                return watched
        if key == "?":
            self.open_help()
            return []  # S03 has no help subsystem; use the specified local fallback.
        if key == "ctrl-p" or (key == "L" and self.kind == "zone" and self.selected_keymap != "vi"):
            self._scrollback()
            return []
        if self.kind == "text" and self.body.get("screen") == "title" and key in ("i", "I"):
            self.open_help(first_run()["lines"], "WHAT THIS IS")
            return []
        if not self.connected:
            return []
        if self.kind == "text" and self.body.get("title") == "The tram hums." and key == "escape":
            self._scrollback()
            return []
        effective_kind = self.body.get("kind") if self.kind == "wake" else self.kind
        effective_body = self.body.get("body", {}) if self.kind == "wake" else self.body
        if (key == '=' and self.presentation and effective_kind == 'zone'
                and effective_body.get('street') and self._plan_key()):
            self.plan_only = not self.plan_only
            self.platform_page = 0
            return []
        if (key == "escape" and effective_kind == "zone" and effective_body.get("aim")
                and effective_body.get("target") and not effective_body.get("boarding")
                and not effective_body.get("me", {}).get("channel")):
            return [Frame("intent", {"name": "target_clear", "args": {}})]
        if effective_kind == "menu":
            if study := self._study():
                if self.hand_turn is not None:
                    if (key.lower() in ('h', 'escape', 'b')
                            or key == 'enter' and self.hand_turn == len(study['turns']) - 1):
                        self.hand_turn = None
                    elif key in ('left', 'up', 'right', 'down', 'enter'):
                        step = -1 if key in ('left', 'up') else 1
                        self.hand_turn = (self.hand_turn + step) % len(study['turns'])
                    return []  # Never operate the menu hidden under a close-up.
                if key.lower() == 'h':
                    self.hand_turn = 0
                    return []
            if key == effective_body.get("jack_key"):
                return [Frame("intent", {"name": "lat.jack_out", "args": {}})]
            if key in ("escape", "b", "B"):
                return [Frame("intent", {"name": "menu_close", "args": {}})]
            if effective_body.get('kind') == 'talker' and effective_body.get('walk_away'):
                actions = {action.get('key', '').lower() for action in effective_body.get('actions', [])}
                table = next((table for table in self.keymap.get('keymaps', [])
                              if table['id'] == self.selected_keymap), {})
                walking = {bound for action, keys in table.get('bindings', {}).items()
                           if action in ('move', 'sprint') or action.startswith(('move_', 'sprint_'))
                           for bound in keys}
                if key in walking and key.lower() not in actions:
                    return [Frame('key', {'k': key, 't': max(0, int(now * 1000))})]
                # Talkers have no row cursor. Unbound keys never page them.
                if key.lower() not in actions and key != 'enter':
                    return []
            if key in ("up", "down", "pageup", "pagedown", "pgup", "pgdn"):
                # This street fits on one illustrated page, including a
                # temporary last sign for the place you fell.
                page = (len(effective_body.get("rows", ())) if self.presentation and effective_body.get("plan")
                        else self.layout.menu.cursor_page)
                distance = 1 if key in ("up", "down") else page
                return [Frame("intent", {"name": "menu_cursor", "args": {"delta": -distance if key in ("up", "pageup", "pgup") else distance}})]
            actions = {action.get("key") for action in effective_body.get("actions", [])}
            if key == "enter" or key in actions or key.lower() in actions:
                rows = effective_body.get("rows", [])
                cursor = effective_body.get("cursor", 0)
                selected = rows[cursor] if type(cursor) is int and 0 <= cursor < len(rows) else next((r for r in rows if r.get("id") == cursor), None)
                if (selected is not None or effective_body.get('kind') == 'talker'
                        and (key in actions or key.lower() in actions)):
                    self.counter += 1
                    return [Frame("intent", {"name": "menu_select", "args": {"row": selected["id"] if selected else '', "key": key.lower()},
                        "request_id": f"{self.request_prefix}-{self.counter}", "expected_revision": self.revision})]
            return []
        return [Frame("key", {"k": key, "t": max(0, int(now * 1000))})]

    def _target_price(self, now: float) -> None:
        """UI 2.1 (S44): the first truce warning on TARGET in a session states
        only the price that applies to that target. It reads the existing
        warning; no new field, key or fire confirmation."""
        if self.price_noticed or self.kind != 'zone':
            return
        keeper = self.body.get('me', {}).get('truce')
        warning = str((self.body.get('target') or {}).get('warning') or '')
        if not keeper:
            return
        if warning == 'Firing marks you':
            text = truce_text.at_player()
        elif re.fullmatch(r'(Truce: )?.+ answers', warning):
            text = truce_text.at_npc(keeper)
        else:
            return
        self.price_noticed = True
        if self.toast is not None:
            self._queue((text, 'warning', NOTICE_SECONDS, True))
        else:
            self._show(text, 'warning', NOTICE_SECONDS, True, now)

    def _truce_left(self, now: float) -> None:
        """S48e (presentation lead): a truce zone's price notices end with the
        zone. Leaving it, by an exit or a decant, drops them, shown or queued,
        so a rule never stays on the hint row where it doesn't apply. The
        once-per-session first-target notice is not shown again."""
        if self.kind != 'zone':
            return
        keeper = self.body.get('me', {}).get('truce') or None
        left, self.truce_keeper = self.truce_keeper, keeper
        if not left or left == keeper:
            return
        prices = {truce_text.arrival(left), truce_text.at_player(), truce_text.at_npc(left)}
        self.notice_queue = deque(entry for entry in self.notice_queue if entry[0] not in prices)
        if self.toast is not None and self.toast[0] in prices:
            self.toast = None
            self.notice_price = False
            self.dirty = True
            if self.notice_queue:
                self._show(*self.notice_queue.popleft(), now)

    def _queue(self, entry: tuple[str, str, float, bool]) -> None:
        self.notice_queue.append(entry)
        while len(self.notice_queue) > NOTICE_QUEUE:
            # Drop the oldest ordinary notice; a price notice always stays.
            ordinary = next((item for item in self.notice_queue if not item[3]), None)
            if ordinary is None:
                break
            self.notice_queue.remove(ordinary)

    def _show(self, text: str, role: str, seconds: float, price: bool, now: float, *,
              confirmation: bool = False, logged: bool = False) -> None:
        if self.presentation:
            self._notice(text, role, seconds, now, price=price, hold=not confirmation, logged=logged)
        else:
            # The default renderer's toast; a price notice stays its 8 s.
            self.toast = (text, role, now + (max(NOTICE_SECONDS, seconds) if price else seconds))
            self.notice_price = price

    def _notice(self, text: str, role: str, seconds: float, now: float, *, price: bool = False,
                hold: bool = True, logged: bool = False) -> None:
        """UI 2.5: one history entry per reply.

        A notice holds 8 s and until a key. A confirmation of the player's own
        action (`hold` False, #316 7276106667) shows for the server's seconds
        and needs no key; it keeps its history line."""
        self.toast = (text, role, now + (max(NOTICE_SECONDS, seconds) if hold else seconds))
        self.notice_started, self.notice_pressed = now, False
        self.notice_price = price
        self.notice_hold = hold
        self.dirty = True
        if logged and not price and self.logs:
            # Paired server feedback only. Never merge by wording alone,
            # even for two consecutive pickups of the same item.
            line = self.logs[-1]
            if (line.get('id') and line.get('kind') in ('system', 'reward')
                    and line.get('text') == text):
                return
        if len(self.logs) == self.logs.maxlen:
            self.log_ids.discard(self.logs[0].get('id'))
        self.logs.append({'kind': 'notice', 'channel': 'system', 'text': text,
                          'role': role, '_arrived': now})

    def _expire_notice(self, now: float) -> None:
        if (self.presentation and self.toast is not None and self.notice_price
                and self._notice_to_header(now)):
            # UI 2.1 (S44): a price notice held in the header while you are
            # threatened counts its 8 s and its key press from the return.
            self.toast = (self.toast[0], self.toast[1], now + NOTICE_SECONDS)
            self.notice_started, self.notice_pressed = now, False
            return
        if (self.toast is not None and now >= self.toast[2]
                and (not self.presentation or self.notice_pressed or not self.notice_hold)):
            self.toast = None
            self.dirty = True
            self.notice_price = False
            if self.notice_queue:
                self._show(*self.notice_queue.popleft(), now)

    def danger_release(self) -> float | None:
        """The newest `me.danger_release` seen in a zone view (terminal UI 2.5,
        #253). It only moves forward, so it still applies under a Wake screen
        or a menu, whose bodies carry no `me`."""
        shown = self.body.get('body', {}) if self.kind == 'wake' else self.body
        stamp = (shown.get('me') or {}).get('danger_release') if isinstance(shown, dict) else None
        value = present_chrome.seconds({'at': stamp}) if stamp else None
        if value is not None and (self.release_seen is None or value > self.release_seen):
            self.release_seen = value
        return self.release_seen

    def _notice_to_header(self, now: float) -> bool:
        """Only declared fields protect prompts and current danger; no inference."""
        shown = self.body.get('body', {}) if self.kind == 'wake' else self.body
        route = shown.get('objective') or (shown.get('lesson') or {}).get('trip')
        return bool(self.confirm_exit or self.prompt or self.key_prompt
                    or shown.get('me', {}).get('channel') or shown.get('hazards')
                    or not self.notice_hold and (shown.get('exchange_board') or shown.get('study')
                                                 or shown.get('signature') or shown.get('receipt')
                                                 or route and shown.get('street'))
                    or (shown.get('target') or {}).get('relation') in ('hostile', '!')
                    or any(line.get('kind') in ('danger', 'combat')
                           and not present_chrome.released(present_chrome.seconds(line), self.danger_release())
                           and 0 <= now - line.get('_arrived', float('-inf')) < PROTECT_SECONDS
                           for line in reversed(self.logs)))

    def update(self, elapsed: float, now: float) -> None:
        self._expire_notice(now)
        if self.presentation and self.toast and self.notice_header != self._notice_to_header(now):
            self.dirty = True  # A protected line can age out without a new view.
        for text in self.warnings.update(elapsed):
            if self.presentation:
                self._notice(text, 'warning', NOTICE_SECONDS, now)
            else:
                self.toast = (text, "warning", now + 8)
            self.dirty = True
        if elapsed >= self.info.session_limit:
            self.leaving = True

    def render(self, now: float) -> tuple[bytes, Frame | None]:
        if not self.dirty or now - self.last_render < 0.1:
            return b"", None
        buffer = CellBuffer(self.layout.width, self.layout.height, self.palette.style(),
                            group_ink=self.presentation and self.palette.tier != "16")
        hint = "? help  I what is this  Ctrl-X leave"
        if self.confirm_exit:
            hint = "Leave Karst? Y confirms; any other key returns."
        elif self.prompt:
            hint = f"{self.prompt.label}: {self.prompt.text}"
        elif self.key_prompt:
            hint = str(self.key_prompt["label"])
        elif "hint" in self.body:
            hint = str(self.body["hint"])
            if (not self.presentation and self.kind == 'zone' and not self.body.get('boarding')
                    and not self.body.get('me', {}).get('channel')):
                context = focus_context(self.body.get('focus'), self.body.get('jack_focus'),
                                        'Ctrl-O' if self.selected_keymap == 'vi' else 'J')
                # #316 batch 3a (newcomer run 7425671450): as the presentation
                # renderer does, the lesson leads; and a row too wide drops
                # whole help groups instead of being cut (`I invento...` at
                # 80x24). A row that fits keeps legacy's own order.
                if self.local is None and self.body.get('lesson'):
                    hint = self._lesson_hint(self.body, context)
                else:
                    hint = chrome.focus_hint(hint, self.layout.hint.width, context, self.body.get('objective'),
                                             fit_all=display_width(hint) > self.layout.hint.width)
            elif not self.presentation and self.kind == 'lattice' and self.local is None:
                # #316 stumble (b1): the job's Next: leads the Lattice row too.
                hint = chrome.lattice_hint(hint, self.layout.hint.width, self.body.get('objective'),
                                           self.body.get('room')) or hint
        if self.presentation:
            shown = self.body.get('body', {}) if self.kind == 'wake' else self.body
            primary = bool(self.confirm_exit or self.prompt or self.key_prompt
                           or (self.local is None and shown.get('boarding'))
                           or shown.get('me', {}).get('channel'))
            shown_kind = self.body.get('kind') if self.kind == 'wake' else self.kind
            zone_hint = shown_kind == 'zone' and self.local is None and not primary
            context = focus_context(shown.get('focus'), shown.get('jack_focus'),
                                    'Ctrl-O' if self.selected_keymap == 'vi' else 'J') if zone_hint else []
            objective = shown.get('objective') if zone_hint else None
            self.notice_header = bool(self.toast and self._notice_to_header(now))
            if self.toast and not self.notice_header:
                escape = str((shown.get('escape') or {}).get('action', 'Ctrl-X leave'))
                back = next((group for group in hint.split('  ') if group.startswith('Esc')), '')
                if not back and (self.local is not None or shown_kind == 'menu'):
                    back = 'Esc/B back'
                if back:
                    # At 80 columns, the board's long reminder left the
                    # price and the XP outside the terminal. Keep both exits.
                    if (back == 'Esc/B returns; the world continues.' and
                            display_width('  '.join((self.toast[0], back, escape))) > self.layout.hint.width):
                        back = 'Esc/B back'
                    escape = back + '  ' + escape
                hint = chrome.focus_hint(self.toast[0], self.layout.hint.width, [],
                                         fit_all=True, primary=True, escape=escape)
            elif self.local is not None and not primary:
                hint = tram.reading(shown, self.layout.hint.width)
            elif not primary and self.local is None and (study := self._study()):
                if self.hand_turn is not None:
                    hint = '←→ turn   Esc/B put back   Ctrl-X leave'
                else:
                    hint = f"H  {study['turns'][0][0]}   Esc/B back   ? help   Ctrl-X leave"
            elif (shown_kind == 'menu' and not primary and self.local is None
                  and (shown.get('kit') or {}).get('mode') == 'unit'):
                hint = '? help  ↑↓ choose drone  T sends it to your current target'
            elif zone_hint and shown.get("walking"):
                walk = shown["walking"]
                moving, controls = "Walking", "Esc stops"
                if pace := walk.get("pace"):
                    if walk.get("running"):
                        moving = "Running"
                        controls = f"{shown['me']['sta']:g} stamina   {pace} walk   Esc stops"
                    else:
                        controls = f"{pace} run (uses stamina)   Esc stops"
                if walk.get("waiting"):
                    moving = "Waiting for room"
                elif count := walk.get("steps"):
                    length = "1 step" if count == 1 else f"{count} steps"
                    controls = f"{length}   {controls}"
                room = self.layout.hint.width - display_width(moving + controls) - 6
                title = truncate(str(walk["title"]), max(0, room))
                hint = f"{moving} / {title}   {controls}"
            elif zone_hint and self.observing:
                hint = self._observe_hint(shown)
            elif zone_hint and shown.get('lesson'):
                hint = self._lesson_hint(shown, context)
            elif shown_kind == 'lattice' and self.local is None and not primary and shown.get('lesson'):
                hint = chrome.lesson_hint(shown['lesson'], self.layout.hint.width, [])
            elif zone_hint and shown.get("aim"):
                hint = chrome.focus_hint(shown["aim"]["keys"], self.layout.hint.width, [],
                                         fit_all=True, add_help=False)
            elif zone_hint and objective and objective.get('compact_hint') and shown.get('street'):
                hint = self._job_controls(shown, context)
            elif (shown_kind == 'lattice' and self.local is None and not primary and 'hint' in shown
                  and (row := chrome.lattice_hint(hint, self.layout.hint.width, shown.get('objective'),
                                                  shown.get('room')))):
                # #316 stumble (b1): in the Lattice, Next: stays on the hint
                # row at 132x50 too; the side panel has no objective section.
                hint = row
            else:
                if zone_hint:
                    hint = self._exploration(shown, hint)
                hint = chrome.focus_hint(hint, self.layout.hint.width, context, objective,
                                         fit_all=True, primary=primary, objective_in_panel=self.layout.wide)
        header = "" if self.kind == "zone" and self.local is None else self._legacy_page_header()
        if not self.presentation:
            chrome.render_frame(buffer, self.layout, self.palette, header, list(self.logs), hint)
        if self.local is not None:
            count = max(1, self.layout.text_area.height)
            body = {**self.local, "lines": self.local_lines[self.local_page * count:(self.local_page + 1) * count],
                    "page": self.local_page + 1, "pages": max(1, (len(self.local_lines) + count - 1) // count)}
            if self.presentation:
                if self.local.get('_wire') and shown_kind == 'lattice':
                    body['_switchboard'] = switchboard.Guide(shown, self.keymap, self.selected_keymap)
                if history := body.get('_history'):
                    body['title'] = ('IN TRANSIT' if 'ride' in shown else
                                     shown.get('me', {}).get('zone_name') or shown.get('title') or 'Karst')
                    body['_new'] = bool(self.logs and (not history.entries or self.logs[-1] is not history.entries[-1]))
                self._present(buffer, 'text', body, hint, now)
            else:
                render_text(buffer, body, self.layout, self.palette)
        else:
            kind = self.body.get("kind") if self.kind == "wake" else self.kind
            body = self.body.get("body", {}) if self.kind == "wake" else self.body
            if self.presentation:
                if (self.kind == 'wake' and self.body.get('stage') == 'name'
                        and self.prompt and self.prompt.id.startswith('wake:')):
                    body = {**body, '_draft': self.prompt.text}
                if kind == 'menu' and body.get('kind') == 'controls':
                    body = {**body, '_bindings': self.keymap}
                if study := self._study():
                    if self.hand_turn is not None:
                        body = {**body, '_turn': self.hand_turn, 'title': study['name']}
                    else:
                        body = {**body, '_in_hand': 'H ' + study['turns'][0][0]}
                if kind == 'zone':
                    if body.get('street'):
                        body = {**body, '_plan_only': self.plan_only and not self.observing and not self.platform_page,
                                '_notice': self.platform_page,
                                '_plan_key': self._plan_key(),
                                '_observe_key': self.kind == 'zone' and self._observe_key(),
                                '_observe': self.observing}
                    self.context.choose(body, now)
                self._present(buffer, kind, body, hint, now)
            elif kind in self.renderers:
                chrome.render_view_shell(buffer, self.layout, self.palette, kind, body)
                self.renderers[kind](buffer, body, self.layout, self.palette)
        flashed = self.hit_flash
        if not self.presentation:
            chrome.render_effects(buffer, self.layout, self.palette, self.toast, flashed)
        if flashed:
            self.hit_flash = False
        self._check_missed()
        output = buffer.diff(None if self.force_full else self.previous)
        output += chrome.cursor(self.layout, hint, bool(self.prompt and not self.confirm_exit))
        self.previous = buffer
        self.last_render = now
        self.force_full = False
        self.dirty = flashed
        return output, Frame("ack", {"rev": self.revision}) if self.connected else None

    def _check_missed(self) -> None:
        """After a render: did a live spoken line miss being drawn whole?

        Presentation records the exact lines while painting, including a
        conversation above the log. Legacy still needs a second selection.
        """
        if self.missed_sent or not self.connected or not self.live_lines:
            return
        current = {line.get('_seq') for line in self.logs}
        self.live_lines &= current
        self.log_whole &= current
        if not self.live_lines - self.log_whole:
            return
        if not self.presentation:
            area = self.layout.log
            chrome.default_log_rows(list(self.logs), area.width, area.height, whole=self.log_whole)
        if self.live_lines - self.log_whole:
            self.missed_sent = True
            self.outbox.append(Frame("intent", {"name": "log_missed", "args": {}}))

    def _legacy_page_header(self) -> str:
        """#316 batch 2b (technical lead 7492083493): `Karst · <handle>`, then
        the zone header's safety and threat words, as plain text (P12). The
        handle is cut first; the words never are. The legacy Lattice view
        draws its own title here, and a new Wake has no body, so neither
        shows words."""
        shown = self.body.get('body', {}) if self.kind == 'wake' else self.body
        kind = self.body.get('kind') if self.kind == 'wake' else self.kind
        words = ''
        safety = shown.get('body_safety', shown.get('me', {}).get('safety', self.body_safety))
        if (self.local is not None or kind != 'lattice') and safety in ('safe', 'pocket', 'contested', 'open'):
            own = shown.get('me', {})
            me = {**self.header_facts, **{key: own[key] for key in presentation_screen.FACTS if key in own},
                  'safety': safety}
            words = '  '.join(text for text, _ in present_zone.header_words(me))
        room = self.layout.header.width - display_width('Karst · ') - (display_width(words) + 2 if words else 0)
        handle = truncate(self.info.handle, max(0, min(self.layout.header_slots.handle_width, room)))
        return 'Karst · ' + handle + ('  ' + words if words else '')

    def take_outbox(self) -> list[Frame]:
        frames, self.outbox = self.outbox, []
        return frames

    def _present(self, buffer: CellBuffer, kind: str, body: dict[str, Any], hint: str, now: float) -> None:
        if self.paint.palette is not self.palette:
            sources = self.paint.pictures.sources
            self.paint = Paint(self.palette)
            self.paint.pictures = Pictures(self.palette.tier, sources)
        presentation_screen.render(buffer, self.layout, self.paint, kind, body, list(self.logs), hint, now,
                                   flash=self.hit_flash, toast=self.toast, handle=self.info.handle,
                                   body_safety=self.body_safety, notice_in_header=self.notice_header,
                                   danger_release=self.danger_release(), facts=self.header_facts,
                                   whole=self.log_whole if self.live_lines and not self.missed_sent else None)
