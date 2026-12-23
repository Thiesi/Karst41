"""Socket-free sessions, bounded queues and reconnect ownership."""

from collections import deque
from hashlib import blake2b
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, get_args

from karst41.server.auth import Role, identity
from karst41.server.clock import Clock, TICK_HZ
from karst41.server.protocol import Frame, LogKind

# Main design §14; architecture §5.3; S03's bounded input queue.
INPUTS_PER_SECOND = 20
CHAT_PER_WINDOW = 4
CHAT_WINDOW_SECONDS = 5
MARKET_PER_SECOND = 1
QUEUE_LIMIT = 64
MAX_REVISION_LAG = 3
RECONNECT_SECONDS = 60  # Architecture §8.2.
LOG_RING_LINES = 500  # Game design §11.
LOG_REPLAY_LINES = 50
CHOICE_HISTORY = 16  # S48e: published revisions whose menu choices are remembered.
# #301 (presentation lead 7226785737, technical lead 7226798416): what a refused
# stale menu choice tells the caller. Toast only, never the log.
# Which menu each revision showed is kept longer than its choice (at most one
# view a tick, so 6.4 s): a link slower than CHOICE_HISTORY's 1.6 s still
# learns why its Enter was refused. It never lets a choice through.
MENU_HISTORY = 64
STALE_CHOICE_TOAST = 'The menu changed. Choose again.'

# S48e (technical lead): what a choice means is everything its menu shows as
# its terms - every row's cells, the labels, the detail text with its prices,
# totals and percentages, the footer and confirmation, the title, the cursor
# and the action keys. Only these are left out, each named:
CHOICE_EXCLUDED_KEYS = frozenset({
    'me',  # The caller's status block: cooldowns, bars, HP, the clock.
})
CHOICE_COUNTDOWNS = tuple(re.compile(pattern, re.MULTILINE) for pattern in (
    r'Deadline: \d+ s',                    # Contract card; expiry is re-checked when the server acts.
    r'Field window: \d+ s remaining',      # Contract stage window, the same.
    # A Tripwire clock beside a room choice. Keep which shot of how
    # many, the damage, the runner it will hit and any phase change.
    r'^alarm in \d+\.\d s, (?P<keep>then \d+(?:\.\d+)? to you)$',
    r'^(?P<keep>firing: hit \d+ of \d+) in \d+\.\d s$',
    r'NPC restoration in \d+ s',           # Service node in fault.
    r'Reservation: \d+ s',                 # Service node under repair.
    r'Expiry: \d+ s',                      # Service node, cache and market. Rights rechecked on action.
    r'^HP [\d.]+/[\d.]+  INT \S+  TRACE \S+(  SHIELD \S+)?(  DECOY \S+)?$',  # Lattice menus' caller status.
    # #246: a flipped control's reset, "42s remaining". Only the seconds: the
    # state stays a term. A flip re-reads the control's revision, layout and
    # current state when it completes (Interlock.complete_flip). Since #316
    # batch 2b the reset is its own row cell (padded to the control's widest
    # form, so its padding goes with the seconds) and the selected control's
    # detail line repeats it between two-cell gaps. The server wraps that
    # line (encounters, `wrapped`), which can put "remaining" on the next
    # row ("waiting for safe closure  1200s" / "remaining" at 80x24).
    r'(?:^|(?<=  ))\d+s[ \n]remaining(?= |$) *',
    # #246: a crew data offer's turn, "Crew turn: Noor (12s).". The holder is
    # kept (`keep`), only the seconds go: whose turn it is is re-checked by
    # LootOffer.permits when the lift starts and when it completes
    # (Encounters.start_lift and Encounters.lift, via Crews.check_data).
    r'^Crew turn: (?P<keep>.+) \(\d+s\)\.$',
))


def _menu(frame: Frame) -> tuple[Any, dict[str, Any]] | None:
    """A published view's kind and the menu it offers, or None for a view
    that offers no choice (no menu rows)."""
    data = frame.data if frame.type == 'view' else {}
    body = data.get('body') if isinstance(data.get('body'), dict) else {}
    if data.get('kind') == 'wake' and isinstance(body.get('body'), dict):
        body = body['body']  # The Wake's record wraps its menu.
    if not isinstance(body.get('rows'), list):
        return None
    return data.get('kind'), body


def choice_state(frame: Frame) -> str | None:
    """S48e: a digest of what a caller chooses from in a published view, or
    None for a view that offers no choice (no menu rows). Two revisions with
    the same digest offer the same choice on the same terms."""
    menu = _menu(frame)
    if menu is None:
        return None
    kind, body = menu
    shown = {key: value for key, value in body.items() if key not in CHOICE_EXCLUDED_KEYS}
    text = json.dumps([kind, _without_countdowns(shown)], sort_keys=True, ensure_ascii=False,
                      default=str)
    return blake2b(text.encode('utf-8'), digest_size=16).hexdigest()


def menu_identity(frame: Frame) -> tuple[Any, Any] | None:
    """#301: which menu a published view shows, its kind and title, or None
    for a view that offers no choice. A menu that changed in place keeps it."""
    menu = _menu(frame)
    return None if menu is None else (menu[0], menu[1].get('title'))


def _blank(countdown: re.Pattern[str]) -> Callable[[re.Match[str]], str]:
    if 'keep' not in countdown.groupindex:
        return lambda match: countdown.pattern
    return lambda match: f"{countdown.pattern}[{match.group('keep')}]"


def _without_countdowns(value: Any) -> Any:
    """Every string in a menu document with its named countdowns blanked.
    A countdown's `keep` group, when it has one, stays a term (#246)."""
    if isinstance(value, str):
        for countdown in CHOICE_COUNTDOWNS:
            value = countdown.sub(_blank(countdown), value)
        return value
    if isinstance(value, dict):
        return {key: _without_countdowns(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_without_countdowns(item) for item in value]
    return value


@dataclass
class Session:
    id: str
    role: Role
    door_info: dict[str, Any]
    caps: dict[str, Any]
    player_id: str | None = None
    player_name: str | None = None
    subscribed: str | None = None
    keymap_id: str = "arrows"
    input_queue: deque[Frame] = field(default_factory=deque)
    send_queue: deque[Frame] = field(default_factory=deque)
    rate_counters: dict[str, deque[int]] = field(default_factory=dict)
    pending_prompts: dict[str, Any] = field(default_factory=dict)
    last_input_tick: int = 0
    last_action_tick: int = 0
    connected_tick: int = 0
    view_revision: int = 0
    ack_revision: int = 0
    needs_full_view: bool = False
    last_view_tick: int = -1
    closed: bool = False
    disconnected_tick: int | None = None
    chat_managed: bool = False
    market_managed: bool = False
    log_ring: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=LOG_RING_LINES))
    log_token: str = ""
    log_serial: int = 0
    danger_at: str | None = None
    danger_count: int = 0
    """#316 G7: danger and combat lines sent to this session, so a table scene
    can tell that one arrived (counted, as two may share a second)."""
    """Server-clock stamp of the newest danger or combat line (P8's 10 s hold)."""
    danger_source: str | None = None
    """What sent that line, when it can stop acting on the caller: `training:<pid>`
    for the caller's training drone (runner contract amendment 3). None is any
    other source, which holds the full ten seconds."""
    danger_other_at: str | None = None
    """Server-clock stamp of the newest danger or combat line from any untagged
    source, which can never be shown to have stopped acting (#253)."""
    danger_release: str | None = None
    """The newest `me.danger_release` sent to this caller (terminal UI 2.5,
    #253): it only moves forward, and survives a reconnect."""
    voice_tick: int | None = None
    """Tick of the newest bark or ambient line admitted (P8's budget)."""
    walls_heard: int = 0
    """S48d: wall lines heard this evening (one login), carried across a reconnect."""
    choices: dict[int, str | None] = field(default_factory=dict)
    """S48e: each recent published revision's choice_state, newest CHOICE_HISTORY."""
    menus: dict[int, tuple[Any, Any] | None] = field(default_factory=dict)
    """#301: each recent published revision's menu_identity, newest MENU_HISTORY."""
    handling: Frame | None = field(default=None, repr=False)
    """#301: the input frame the tick loop is dispatching for this session."""
    toasted: Frame | None = field(default=None, repr=False)
    """#301: the newest refused menu_select told about, so one Enter toasts once."""
    chosen_from: int = -1
    """#301: the newest revision a menu_select was let through from."""
    notify: Callable[[], None] = field(default=lambda: None, repr=False)
    pace: Any = field(default=None, repr=False)
    """#316 G1: a paced story beat holding this caller's other lines (`karst41.server.paced`)."""
    passing: bool = field(default=False, repr=False)
    """#316 G1: set inside `paced.through`: frames sent now pass a running pace."""
    controls: dict[str, str] | None = None
    """Only this body's public keymap and colour choices. Replace on change."""

    @property
    def user_id(self) -> str:
        return identity(self.door_info)

    def send(self, frame: Frame) -> bool:
        """Backpressure requests a snapshot after any dropped delta.

        A full queue of reliable messages disconnects a slow consumer with
        a final bye. This keeps memory bounded without silently losing it.
        """
        if self.closed:
            return False
        if self.pace is not None:
            from karst41.server import paced
            if paced.intercept(self, frame):
                return True
        if frame.type == "log" and not frame.data.get("replay"):
            lines = []
            for original in frame.data["lines"]:
                self.log_serial += 1
                transient = original.get("_transient", False)
                line = {key: value for key, value in original.items() if key not in ("_transient", "_source")}
                line["id"] = f"{self.log_token or self.id}:{self.log_serial}"
                if line.get("kind") in ("danger", "combat"):
                    self.danger_count += 1
                    self.danger_at = line.get("at") or self.danger_at
                    self.danger_source = original.get("_source")
                    if not self.danger_source:
                        self.danger_other_at = line.get("at") or self.danger_other_at
                if not transient:  # P8: barks and ambience are never replayed.
                    self.log_ring.append(line)
                lines.append(line)
            frame = Frame("log", {"lines": lines})
        if frame.type == "bye":
            self.send_queue.clear()
            self.send_queue.append(frame)
            self.closed = True
            self.notify()
            return True
        if len(self.send_queue) >= QUEUE_LIMIT:
            if frame.type == "delta":
                self.needs_full_view = True
                return False
            for pending in tuple(self.send_queue):
                if pending.type == "delta":
                    self.send_queue.remove(pending)
                    self.needs_full_view = True
                    break
            else:
                self.send(Frame("bye", {"reason": "slow_consumer", "text": "Your link cannot keep up."}))
                return False
        self.send_queue.append(frame)
        self.notify()
        return True

    def emit(self, text: str, *, kind: LogKind, channel: str, role: str,
             at: str, speaker: str | None = None,
             speaker_role: str | None = None, price: bool = False, replay: bool = True,
             script: str | None = None, source: str | None = None, receipt: bool = False) -> bool:
        """Architecture 5.5.3: the sole entry for newly authored log lines.

        Service notices reach the existing toast surface, outside world
        history. Replay and reliable delivery stay transport operations.
        `replay=False` (P8's barks and ambience) keeps a line out of the
        ring, so reconnect never replays it. `script` names the authored
        script line that emitted it; such a line never merges (terminal UI 2.5).
        `source` tags a danger or combat line whose sender can stop acting on
        the caller (see `danger_source`); it never reaches the client.
        `receipt` marks a job's receipt, a place line the presentation log
        protects for its reading time (terminal UI 2.5, #316 G1).
        """
        if kind not in get_args(LogKind):
            raise ValueError(f"unknown log kind: {kind}")
        line = {"text": text, "kind": kind, "channel": channel,
                "role": role, "at": at}
        if kind == "speech":
            if not speaker or speaker_role not in (
                    "caller", "civilian", "warden", "security", "service", "hostile", "drone"):
                raise ValueError("speech requires a speaker and presented class")
            line.update(speaker=speaker, speaker_role=speaker_role)
        if script:
            line["script"] = script
        if receipt:
            if kind != "place":
                raise ValueError("a receipt is a place line")
            line["receipt"] = True
        if not replay:
            line["_transient"] = True
        if source:
            line["_source"] = source
        if kind == "notice":
            # S44: a rule's price is flagged so the door holds it until seen.
            return self.send(Frame("toast", {"text": text, "role": role,
                                            "seconds": 4, "kind": kind, **({"price": True} if price else {})}))
        return self.send(Frame("log", {"lines": [line]}))

    def allow(self, bucket: str, tick: int, count: int, seconds: int) -> bool:
        history = self.rate_counters.setdefault(bucket, deque())
        while history and history[0] <= tick - seconds * TICK_HZ:
            history.popleft()
        if len(history) >= count:
            return False
        history.append(tick)
        return True

    def finish(self, frame: Frame) -> None:
        """Drain an operator receipt before the final shutdown frame."""
        if not self.closed:
            self.send_queue.append(frame)
            self.closed = True
            self.notify()

    def enqueue(self, frame: Frame, tick: int) -> bool:
        if self.closed or len(self.input_queue) >= QUEUE_LIMIT:
            return False
        if not self.allow("input", tick, INPUTS_PER_SECOND, 1):
            return False
        name = frame.data.get("name", "")
        if not self.chat_managed and (frame.type == "line" or name in {"chat", "emote"}):
            if not self.allow("chat", tick, CHAT_PER_WINDOW, CHAT_WINDOW_SECONDS):
                self.send(Frame("toast", {"text": "You can send four lines every five seconds.", "role": "warning", "seconds": 3}))
                return False
        if not self.market_managed and name.startswith("market") and not self.allow("market", tick, MARKET_PER_SECOND, 1):
            return False
        self.last_input_tick = tick
        if frame.type in ('key', 'intent'):
            self.last_action_tick = tick
        self.input_queue.append(frame)
        return True

    def fresh(self, expected: Any) -> bool:
        """S48e: a menu choice made on `expected` still means what it meant: it
        is the current revision, or a recent one offering the very same choice
        on the very same terms (choice_state). A view that moved only in the
        caller's status or a named countdown no longer drops the caller's key;
        a menu whose rows, prices, totals or text changed still refuses it."""
        state = self.choices.get(expected) if type(expected) is int else None
        if expected == self.view_revision or (state is not None and state == self.choices.get(self.view_revision)):
            if self.choosing() and type(expected) is int:
                self.chosen_from = max(self.chosen_from, expected)
            return True
        # Architecture (02-architecture.md): a stale selection returns the current detail view
        # without spending or selecting a different row. The guard refuses it;
        # the whole current view goes out again on the next tick.
        self.needs_full_view = True
        self.tell_refused(expected)
        return False

    def tell_refused(self, expected: Any) -> None:
        """#301: a refused Enter says so, once, as a toast that goes out with
        the re-sent view. Only a `menu_select`, and only while the menu it was
        chosen from is still the menu on screen (the same kind and title,
        changed in place). A refusal against a menu that an accepted choice
        has since replaced, such as a double-pressed Enter, stays silent: it
        would say "nothing was chosen" right after something was. So does a
        refusal made from a view some accepted choice was already made from
        (a doubled Enter on a menu that stays open, such as a purchase that
        changes its totals), and one whose revision is too old to compare."""
        frame = self.handling
        if not self.choosing() or frame is self.toasted or type(expected) is not int or expected <= self.chosen_from:
            return
        shown = self.menus.get(expected)
        if shown is None or shown != self.menus.get(self.view_revision):
            return
        self.toasted = frame
        # A burst of stale Enters (a stalled link delivering held keys at once)
        # is told once: never queue a second copy before the first has gone,
        # so the toasts can't fill the send queue and drop the caller (review
        # 7229989222).
        if not any(queued.type == 'toast' and queued.data.get('text') == STALE_CHOICE_TOAST
                   for queued in self.send_queue):
            self.send(Frame('toast', {'text': STALE_CHOICE_TOAST, 'role': 'ui_text', 'seconds': 4}))

    def choosing(self) -> bool:
        """#301: the frame being dispatched is a menu choice (an Enter)."""
        frame = self.handling
        return frame is not None and frame.type == 'intent' and frame.data.get('name') == 'menu_select'

    def acknowledge(self, revision: int) -> None:
        if self.ack_revision <= revision <= self.view_revision:
            self.ack_revision = revision

    def replay_log(self) -> None:
        if self.log_ring:
            self.send(Frame("log", {"lines": list(self.log_ring)[-LOG_REPLAY_LINES:], "replay": True}))

    def publish_view(self, full: Frame, delta: Frame | None, tick: int) -> bool:
        if self.closed or self.last_view_tick == tick:
            return False
        lag = self.view_revision - self.ack_revision
        use_full = delta is None or self.needs_full_view or lag > MAX_REVISION_LAG
        if use_full:
            self.send_queue = deque(f for f in self.send_queue if f.type not in {"view", "delta"})
        chosen = full if use_full else delta
        if self.send(chosen):
            self.last_view_tick = tick
            self.view_revision = chosen.data["rev"]
            self.choices[self.view_revision] = choice_state(full)
            self.menus[self.view_revision] = menu_identity(full)
            while len(self.choices) > CHOICE_HISTORY:
                self.choices.pop(min(self.choices))
            while len(self.menus) > MENU_HISTORY:
                self.menus.pop(min(self.menus))
            self.needs_full_view = False
            return True
        return False


class Sessions:
    def __init__(self, clock: Clock, origin: str) -> None:
        self.clock = clock
        self.origin = origin
        self.active: dict[str, Session] = {}
        self.retired: dict[str, Session] = {}
        self.serial = 0
        self.on_disconnect: Callable[[Session], None] = lambda session: None

    def connect(self, role: Role, info: dict[str, Any], caps: dict[str, Any]) -> Session:
        self.expire()
        user_id = identity(info)
        old = next((s for s in self.active.values() if s.role == "caller" and s.user_id == user_id), None) if role == "caller" else None
        if old is not None:
            old.send(Frame("bye", {"reason": "replaced", "text": "You connect from another session."}))
            self.disconnect(old)
        previous = self.retired.pop(user_id, None) if role == "caller" else None
        self.serial += 1
        session = Session(f"{self.origin}:session:{self.serial}", role, dict(info), dict(caps))
        session.connected_tick = self.clock.now_tick()
        session.log_token = f"{session.id}:{self.clock.now_utc().isoformat()}"
        if previous is not None:
            session.player_id = previous.player_id
            # Reconnect cannot reset abuse limits.
            session.rate_counters = previous.rate_counters
            session.log_ring, previous.log_ring = previous.log_ring, deque(maxlen=LOG_RING_LINES)
            session.log_token, session.log_serial = previous.log_token, previous.log_serial
            # P8: the danger hold and the voice budget survive a reconnect.
            session.danger_at, session.voice_tick = previous.danger_at, previous.voice_tick
            session.walls_heard = previous.walls_heard  # S48d: one evening is one login.
            session.danger_source, session.danger_release = previous.danger_source, previous.danger_release
            session.danger_other_at = previous.danger_other_at
        self.active[session.id] = session
        return session

    def disconnect(self, session: Session) -> None:
        # A replaced transport must not retire or remove its successor.
        if self.active.pop(session.id, None) is None:
            return
        if session.pace is not None:  # #316 G1: a paced beat goes to the replay ring first.
            from karst41.server import paced
            paced.flush(session)
        session.closed = True
        session.input_queue.clear()
        session.disconnected_tick = self.clock.now_tick()
        if session.role == "caller":
            self.retired[session.user_id] = session
        self.on_disconnect(session)

    def expire(self) -> None:
        tick = self.clock.now_tick()
        self.retired = {key: s for key, s in self.retired.items()
                        if s.disconnected_tick is not None and tick - s.disconnected_tick <= RECONNECT_SECONDS * TICK_HZ}
