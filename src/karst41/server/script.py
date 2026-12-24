"""S48c2: the opening's beats runner (#220 section 4; technical lead's contract).

One runner state per caller, for the opening only. It starts when a caller
is put in the Wake Hall with an unread body, and ends when Vesper's talk
page first opens, or when the caller detaches after the record has been
read and the hall left (only the errand, a per-character flag, goes on).

- Speech (Vantongeren, Okafor) is queued and paced. After one of this
  script's lines, the next waits `pace_ticks(line)`: max(4 s, characters/15
  + 1 s) of the spoken text, with no advance key (#317; owner, #316). A
  line chained to it keeps its authored delay when the two fit the 80x24 log
  together (#321 ruling; `karst41.pace`). After
  a line from any other source the gap stays four seconds
  (`session.voice_tick` is shared with P8). Every other kind is said at once; one chained with a
  `delay` waits until due and is then said at once, never gated like
  speech and without setting `voice_tick` (fix 1 as amended 2026-11-14,
  owner-approved). A line with both `when` and `after` is armed by its
  trigger and follows its `after` line only once armed; armed after that
  line was already spoken, it is queued at once (second amendment).
- When a beat begins, its own lines go first; waiting non-anchor lines of
  earlier beats are dropped. An older anchor is spoken only when no line
  of the current beat is waiting, oldest first; a chained line goes ahead
  of older anchors, as its lead did. Once the record opens, every anchor
  from before the record that is still owed (6.2, 3.1, 3.3) plays first
  instead and may speak under the record, so it is heard before the hall
  door opens (fourth amendment, 2026-11-15, owner-approved for 6.2; extended
  to every owed anchor by the owner 2026-11-29, #321, which replaces the
  fifth amendment's "other owed anchors follow 9.9"). Under the record the
  template answer (9.3-9.6) and then 9.7 go ahead of them, and they follow
  in beat order (owner, 2026-11-29, #322; `order`). A non-anchor line of a
  beat before the record is stale once the record opens and never said
  (technical lead; 7.1 too, #322). 6.5 is said only straight after 6.2
  (`adjacent`). The kit still waits for any owed anchor: 9.10 comes its
  delay after the last of them (fifth amendment, 2026-11-15, owner-approved).
- Quiet for speech: a target set, an ICE warned, a menu or text page open,
  jacked in, or within P8's ten-second danger hold. The drone lesson's
  lines hold only while the drone can still act: down, skipped or inert
  ends the hold (third amendment, 2026-11-15, owner-approved;
  `karst41.server.danger`). `fight` lines may speak during the drone
  fight; `record` lines while the record or the name prompt is open.
- Leaving the hall drops every waiting line except the survivors: the
  record's lines already due, its tail 10.1, and the owed anchors (the
  opening follow-up; #322 option (b), technical lead and creative lead
  2026-11-29). They finish outside in queue order, after each new zone's
  arrival paragraph (`arrived`), labelled "<name> (hall)"; while they wait
  `holds_speech` keeps the street quiet. Nothing new triggers outside.
- P8's `admit()` is bypassed; each script line sets `session.voice_tick`,
  so barks and ambience stay quiet behind it, and while a speech line is
  due `admit()` refuses them outright (#258, `holds_speech`). S48d's wall
  lines are silent for the whole opening by an explicit rule (no wall line
  while the caller's runner is live, technical lead), not by the budget:
  the opening has gaps longer than P8's 20 s.
- Everything goes to the caller's session alone, and into the replay ring.
- Polling (position, steps, seconds, target) runs only while the current
  beat waits on a polled trigger; otherwise the runner is purely pushed.
"""

from __future__ import annotations

from datetime import datetime
import re
from typing import Any

from karst41.content import schema as s
from karst41.hints import resolve_keys
from karst41.pace import GAP_SECONDS, PACE_CHARS_PER_SECOND, PACE_EXTRA_SECONDS, chain_keeps_delay, pace_seconds  # noqa: F401
from karst41.server.clock import TICK_HZ
from karst41.server.danger import TRAINING, holds, released
from karst41.server.loop import TickContext
from karst41.server.sessions import Session
from karst41.server.views import by_street

NAMED = re.compile(r"\{(item|hymn):([a-z_0-9]+)\}")
SCRIPT_ID = "wake-opening"
SURVIVOR_SECONDS = 120  # #322: hall lines still owed outside are dropped this long after the exit.


def pace_ticks(text: str) -> int:
    """The gap after a scripted line: max(4 s, characters/15 + 1 s) of its
    spoken text, without the speaker's name (#317; `karst41.pace`)."""
    return round(pace_seconds(text) * TICK_HZ)


def fresh() -> dict[str, Any]:
    """A runner state, as stored in the wake record and later in `progress`."""
    return {"beat": 0, "spoken": [], "fired": [], "armed": [], "deferred": [], "queue": [], "facts": [], "hints": [],
            "beat_tick": None, "steps": 0, "pos": None, "read": False, "done": False, "seen": []}


def reconcile_meeting(progress: dict[str, Any]) -> None:
    """A saved introduction outlives a stale copy of the runner (#220 beat 10).

    Older records can hold an unfinished opening even after Vesper's
    page. A settlement copied the record while the runner kept speaking.
    """
    if "vesper" in progress.get("met_talkers", ()):
        progress.pop("errand", None)
        if state := progress.get("opening"):
            state["done"], state["queue"] = True, []


# The opening follow-up (#316, technical lead's ruling 4): a prompt is stale,
# and skipped rather than spoken, once its action is done. A line armed by the
# key's trigger is stale once the value's trigger has fired: "Read me the
# template line" (9.1, 9.2) once the template is read, "And a name" (9.7)
# once the name is entered.
DONE_AFTER = {"record_opened": "template_read", "name_prompt": "name_entered"}


READ_BACK = "read-back"  # The one-time Ctrl-P row (S48c3b).
READ_BACK_SECONDS = 8


class Opening:
    def __init__(self, core: Any) -> None:
        self.core, self.game = core, core.characters
        self.script: s.Script | None = self.game.content.scripts.get(SCRIPT_ID)
        self.states: dict[str, dict[str, Any]] = {}
        self.showing: dict[str, tuple[str, int]] = {}
        self.walked: dict[str, list[Any]] = {}
        self.missed_heard: set[str] = set()  # Connections that sent `log_missed` (S48c3b).
        self.paced: dict[str, tuple[int, int, str]] = {}  # #317: the last scripted line's (voice tick, gap, id).
        self.where: dict[str, str] = {}  # The zone each session was last ticked in (arrival pacing).
        self.exited: dict[str, int] = {}  # The tick each session was first seen outside the hall (#322 bound).
        self.attached: set[str] = set()   # Attached since their last tick: resume drops survivors outside.
        self.chain_fits: dict[str, bool] = {}  # #317 ruling: a chained line keeps its delay when both fit.
        self.lines: dict[str, tuple[int, s.ScriptLine]] = {}
        self.after: dict[str, list[str]] = {}
        self.record_beat = len(self.script.beats) if self.script else 0
        if self.script:
            for index, beat in enumerate(self.script.beats):
                for ln in beat.lines:
                    self.lines[ln.id] = index, ln
                    if ln.after:
                        self.after.setdefault(ln.after, []).append(ln.id)
            self.record_beat = next((i for i, beat in enumerate(self.script.beats) if beat.id == "the-record"),
                                    self.record_beat)
        hook = self.game.lesson_hook
        self.game.lesson_hook = lambda player, key, value: (hook(player, key, value), self.push_player(player, key, value))

    # --- lifetime -------------------------------------------------------

    def start(self, session: Session, state: dict[str, Any]) -> None:
        """Attach a caller's stored state (fresh or resumed)."""
        if not self.script or state.get("done"):
            return
        state.setdefault("armed", [])  # States saved before the fix 1 amendment.
        state["deferred"] = []  # Resume drops what waited on owed anchors, like waiting lines.
        # A saved state may name a beat or line the content no longer has: clamp
        # the beat and drop unknown lines, so an old record never blocks login.
        state["beat"] = max(0, min(int(state.get("beat", 0) or 0), len(self.script.beats) - 1))
        if state.get("queue"):  # Resume: waiting non-anchors are dropped (technical lead, ruling b).
            # Saved ticks belong to the process that wrote them (RealClock counts
            # from start-up), so a kept anchor is due now, not at an old tick.
            state["queue"] = [[q[0], q[1], 0] for q in state["queue"]
                              if q[0] in self.lines and self.lines[q[0]][1].anchor]
        if state.get("beat_tick") is None:
            state["beat_tick"] = self.core.clock.now_tick()
            self.begin(session, state, state["beat"])
        else:
            # The same for the beat's own clock: a `seconds` trigger counts from
            # this attach, never from a tick of an earlier process.
            state["beat_tick"] = self.core.clock.now_tick()
        state["pos"] = None
        self.states[session.id] = state
        self.attached.add(session.id)
        pending = state.pop("kit_pending", None)
        if pending is not None:  # A commit that found no session (review 6889245226).
            self.push(session, "kit_issued", pending)

    def stop(self, session: Session) -> dict[str, Any] | None:
        # The one-time row on screen and the steps walked toward one are this
        # connection's only (review 6889691584); the flags live on the character.
        self.showing.pop(session.id, None)
        self.walked.pop(session.id, None)
        self.missed_heard.discard(session.id)
        self.paced.pop(session.id, None)
        self.where.pop(session.id, None)
        self.exited.pop(session.id, None)
        self.attached.discard(session.id)
        return self.states.pop(session.id, None)

    def log_missed(self, session: Session) -> None:
        """The door saw a spoken line cut or pushed out of view before it was
        drawn whole (architecture 3, S48c3b): the in-hall Ctrl-P read-back.

        Only while the opening is live, in the hall, and once per character:
        the flag rides in the runner state, which goes on with the character,
        so Clinic Row's fallback never shows it again. Anything else is
        ignored silently.
        """
        if session.id in self.missed_heard:
            return  # The first per connection is honoured; the rest are dropped.
        self.missed_heard.add(session.id)
        state = self.states.get(session.id)
        if not self.script or state is None or state.get("done") or READ_BACK in state["hints"]:
            return
        player = self.game.players.get(session.player_id)
        avatar = self.game.sim.avatars.get(session.user_id)
        if (player is None or READ_BACK in player.progress.get("hints_seen", [])
                or avatar is None or avatar.actor.zone != self.script.zone
                or not any(h.id == READ_BACK for h in self.script.hints)):
            return
        state["hints"].append(READ_BACK)
        self.showing[session.id] = READ_BACK, self.core.clock.now_tick() + READ_BACK_SECONDS * TICK_HZ

    def live(self, pid: str) -> bool:
        """A live script owns the opening's events for this player (technical lead, fix 1)."""
        return any(x.player_id == pid and not self.states[x.id].get("done")
                   for x in self.core.sessions.active.values() if x.id in self.states)

    def holds_speech(self, session: Session, tick: int) -> bool:
        """#258: the caller's runner holds a due speech line, so P8's `admit()`
        refuses barks and ambience for this caller and the line keeps the next
        free slot. A due line held quiet (a menu, a target) counts too
        (technical lead, S48d ruling (a))."""
        state = self.states.get(session.id)
        if state is None or state.get("done") or not self.script:
            return False
        if not self.in_hall(session):
            # The follow-up's ruling 3: the street waits for the last survivor,
            # but only while it could speak (#322 review bound, technical lead
            # 2026-11-29): a survivor held by a gate (a menu, a target, jacked
            # in, a danger hold) leaves the street free and waits its turn.
            # One waiting only on its own pace or the arrival paragraph still
            # holds, so no bark comes between two hall lines.
            if state["queue"]:
                ln = self.lines[state["queue"][0][0]][1]
                return ln.kind != "speech" or not self.quiet(session, ln, tick, pace=False)
            return bool(state.get("deferred"))
        return any(lid in self.lines and self.lines[lid][1].kind == "speech" and due <= tick
                   for lid, _, due in state["queue"])

    def finish(self, state: dict[str, Any]) -> None:
        state["done"] = True
        state["queue"] = []

    # --- triggers -------------------------------------------------------

    def push_player(self, player: Any, key: str, value: Any) -> None:
        session = next((x for x in self.core.sessions.active.values()
                        if x.player_id == player.id and not x.closed and x.id in self.states), None)
        if session is not None:
            self.push(session, key, value)
        # Leave the hall and sign off and the runner ends. The card
        # still has to clear when her page opens on the next visit.
        if key == "talk_opened" and value == "vesper" and player.progress.pop("errand", None):
            self.game.queue("save", player.bbs_user_id, player, immediate=True)

    def push(self, session: Session, name: str, value: Any = True) -> None:
        state = self.states.get(session.id)
        if state is None or state.get("done") or not self.script:
            return
        name = {"drone": "drone_down" if value == "done" else "drone_skipped"}.get(name, name)
        if name in s.LESSON_FACTS and name not in state["facts"]:
            state["facts"].append(name)
        if name == "template_read" or name == "kit_issued":
            state["read"] = True
        self.fire(session, state, name, value)
        if name == "talk_opened" and value == "vesper":
            self.finish(state)
            player = self.game.players.get(session.player_id)
            if player is not None:
                # Commerce can have replaced progress since start().
                # tick() retires this state before disconnect can save it.
                player.progress["opening"] = state
        if name == "kit_issued":
            player = self.game.players.get(session.player_id)
            if player is not None:
                player.progress["errand"] = True  # A per-character flag, not runner state.

    def matches(self, trigger: s.ScriptTrigger, name: str, value: Any) -> bool:
        if trigger.name != name:
            return False
        return not trigger.value or str(value) == trigger.value

    def fire(self, session: Session, state: dict[str, Any], name: str, value: Any,
             only: s.ScriptTrigger | None = None) -> None:
        """A pushed fact matches by name and value. A polled trigger (`only`)
        fires just the line or beat it belongs to: its own region, count or
        target, never every trigger of that name."""
        beats = self.script.beats

        def hit(trigger: s.ScriptTrigger) -> bool:
            return trigger is only if only is not None else self.matches(trigger, name, value)
        seen = state.setdefault("seen", [])
        if only is None and name not in seen:
            seen.append(name)  # For stale prompts (DONE_AFTER).
        matched = [lid for lid, (_, ln) in self.lines.items()
                   if lid not in state["fired"] and any(hit(t) for t in ln.when)]
        # Arm chained lines first, so a line said in this same call finds
        # its followers armed (fix 1 as amended).
        armed = state.setdefault("armed", [])
        armed.extend(lid for lid in matched if self.lines[lid][1].after and lid not in armed)
        # Armed after its `after` line was already spoken: queued at once
        # (fix 1, second amendment, owner-approved 2026-11-14).
        for lid in matched:
            ln = self.lines[lid][1]
            if ln.after and ln.after in state["spoken"] and lid not in state["fired"]:
                state["fired"].append(lid)
                if self.eligible(state, ln) and not self.stale(state, lid):
                    self.queue_line(session, state, lid, front=True)
        # A triggered line, in any beat (the record can open from beat 3).
        # Outside the hall nothing new is triggered: only lines already due
        # finish there (the opening follow-up, creative lead's condition 1).
        outside = not self.in_hall(session)
        for lid in matched:
            index, ln = self.lines[lid]
            if ln.after:
                continue
            if not self.eligible(state, ln) or outside:
                state["fired"].append(lid)
                continue
            state["fired"].append(lid)
            if index > state["beat"]:
                self.begin(session, state, index)
            self.queue_line(session, state, lid, front=True)
        # A beat ends. A pushed fact may end a later beat too: a caller who
        # walks straight to the terminal skips beats 2-7 (every lesson can be
        # skipped, game design 4). Polled triggers only ever end the current beat.
        start = state["beat"]
        if name in s.SCRIPT_POLLED:
            ends = [start] if any(hit(t) for t in beats[start].next) else []
        else:
            ends = [i for i in range(start, len(beats)) if any(hit(t) for t in beats[i].next)]
        if ends and ends[0] + 1 < len(beats) and state["beat"] == start:
            self.begin(session, state, ends[0] + 1)

    def eligible(self, state: dict[str, Any], ln: s.ScriptLine) -> bool:
        facts = set(state["facts"])
        return all(f in facts for f in ln.requires) and not any(f in facts for f in ln.unless)

    def in_hall(self, session: Session) -> bool:
        avatar = self.game.sim.avatars.get(session.user_id)
        return avatar is not None and avatar.actor.zone == self.script.zone

    def survives(self, state: dict[str, Any], lid: str) -> bool:
        """The opening follow-up (#316): a line of the record's beat (9.1 to
        9.11, the template lines, the kit narration) that is already queued
        or chained survives the later beats' drop and the hall drop, and
        finishes in order and pace, outside the hall if need be. So does an
        owed anchor (2.1, 3.1, 3.3, 6.2, 6.5): #322's option (b), technical
        lead and creative lead 2026-11-29, so nothing main speaks is lost to
        a quick exit. Other lines from before the record (7.1) keep today's
        hall drop. A line chained
        to one of the record's (10.1 after 9.11, Vantongeren's send-off) is
        the record's tail and survives too (technical lead, 2026-11-29); the
        next link (10.2, "Past the step it's Clinic Row") does not, so it is
        stale once the player is out on Clinic Row."""
        index, ln = self.lines[lid]
        return (index == self.record_beat or bool(ln.after) and self.lines[ln.after][0] == self.record_beat
                or self.owed(state, lid))

    def running(self, state: dict[str, Any], lid: str) -> bool:
        """A speech line chained to one already spoken: a chain in progress,
        which finishes before a later beat's lines and survives its begin()
        (the opening follow-up, technical lead's ruling on beat 6 and 7)."""
        ln = self.lines[lid][1]
        return ln.kind == "speech" and bool(ln.after) and ln.after in state["spoken"]

    def done_prompt(self, state: dict[str, Any], ln: s.ScriptLine) -> bool:
        """A prompt whose action is done is skipped, inside or outside the hall
        (technical lead's ruling 4); a skipped stale prompt counts as not lost."""
        seen = state.get("seen", ())
        # A lesson fact the line is `unless`, known since it was queued (7.2 once
        # jacked in), or its trigger's action done (DONE_AFTER: 9.1, 9.2, 9.7).
        facts = set(state["facts"])
        return (any(f in facts for f in ln.unless)
                or any(t.name in DONE_AFTER and DONE_AFTER[t.name] in seen for t in ln.when))

    def past_record(self, state: dict[str, Any], lid: str) -> bool:
        """`lid` is from a beat before the record, and the record has opened."""
        return self.lines[lid][0] < self.record_beat <= state["beat"]

    def stale(self, state: dict[str, Any], lid: str) -> bool:
        """A non-anchor line of an earlier beat, once the record has opened:
        a follower only makes sense straight after its lead in the lesson
        (technical lead, 2026-11-15; 6.3, 6.4), and 7.1, kept behind the
        doctor, is a prompt whose walk is moot once the record is open, as
        it is at a jack-in or the hall exit (#322, technical lead and
        creative lead 2026-11-29; a skip counts as not lost)."""
        return self.past_record(state, lid) and not self.lines[lid][1].anchor

    def apart(self, state: dict[str, Any], ln: s.ScriptLine) -> bool:
        """An `adjacent` line whose lead is no longer the last speech said:
        6.5 after anyone but 6.2 would point at the wrong voice (#322)."""
        if not ln.adjacent:
            return False
        last = next((lid for lid in reversed(state["spoken"]) if self.lines[lid][1].kind == "speech"), None)
        return last != ln.after

    def owed(self, state: dict[str, Any], lid: str) -> bool:
        """An anchor from before the record still owed once the record has
        opened: it plays first, ahead of the record lines, and may speak under
        the record, so it is heard before the hall door opens (amendment 4,
        owner-approved 2026-11-15 for the drone beat's 6.2; extended to every
        owed anchor by the owner 2026-11-29, #321: 3.3 was otherwise lost at
        the hall exit on a newcomer's path)."""
        return self.lines[lid][1].anchor and self.past_record(state, lid)

    def first(self, lid: str) -> bool:
        """Okafor's answer to the template (9.3-9.6) and then the name prompt
        (9.7) go ahead of owed anchors, so question and answer stay together
        under the record (owner 2026-11-29, #322; then the anchors, then 9.8)."""
        return self.lines[lid][0] == self.record_beat and any(
            t.name in ("template_read", "name_prompt") for t in self.lines[lid][1].when)

    def order(self, state: dict[str, Any], entry: list[Any]) -> tuple[int, int]:
        """The queue's head order after the record: the template answer and
        name prompt (owner 2026-11-29: ahead of every owed line), then an owed
        chain in progress (6.5 straight after 6.2, technical lead), then owed
        lines in beat order (3.1 before 6.2 when both are owed; #322 blocker
        2), then the rest as they were."""
        owed = self.owed(state, entry[0])
        if self.first(entry[0]):
            return 0, 0
        if owed and self.running(state, entry[0]):
            return 1, 0
        if owed:
            return 2, self.lines[entry[0]][0]
        return 3, 0

    def owed_anchors(self, state: dict[str, Any], lid: str) -> bool:
        """Amendment 5 (owner-approved 2026-11-15): after the record, a timed
        event line chained to a line of the record or later (9.10 after 9.9)
        waits while anchors from before the record are still owed (3.1, 3.3)."""
        return self.lines[lid][0] >= self.record_beat <= state["beat"] and any(
            self.lines[q[0]][1].anchor and self.lines[q[0]][0] < self.record_beat for q in state["queue"])

    def release(self, session: Session, state: dict[str, Any]) -> None:
        """Queue deferred lines once no owed anchor waits: each `delay` after
        the last of them was spoken; later links keep their own spacing."""
        deferred = state.get("deferred")
        if not deferred or any(self.lines[q[0]][1].anchor and self.lines[q[0]][0] < self.record_beat
                               for q in state["queue"]):
            return
        state["deferred"] = []
        now = self.core.clock.now_tick()
        for lid in deferred:
            self.queue_line(session, state, lid, front=True, due=now + round(self.lines[lid][1].delay * TICK_HZ))

    def begin(self, session: Session, state: dict[str, Any], index: int) -> None:
        ending = state["beat"]
        state["beat"], state["beat_tick"], state["steps"] = index, self.core.clock.now_tick(), 0
        # The opening follow-up (technical lead): a line of the ending beat still
        # waiting behind a chain in progress is kept until it is heard (7.1
        # behind the doctor when the player jacks in); a stale one is skipped
        # when its turn comes (7.2 once jacked in).
        kept, behind = set(state.get("kept", ())), False
        for q in state["queue"]:
            if self.running(state, q[0]):
                behind = True
            elif behind and q[1] == ending and self.lines[q[0]][1].kind == "speech":
                kept.add(q[0])
        # Waiting speech of earlier beats is dropped unless it is an anchor. A
        # delayed event line is not waiting speech: it plays when due, and
        # only the hall drop removes it (fix 1 as amended; 9.11 after kit_issued).
        state["queue"] = [q for q in state["queue"] if q[1] >= index or self.lines[q[0]][1].anchor
                          or self.lines[q[0]][1].kind != "speech" or self.survives(state, q[0])
                          or self.running(state, q[0]) or q[0] in kept]
        state["kept"] = [q[0] for q in state["queue"] if q[0] in kept]
        # Amendment 4: an owed anchor from before the record goes first, in
        # beat order (#322), behind the template answer (owner 2026-11-29).
        state["queue"].sort(key=lambda q: self.order(state, q))
        for ln in self.script.beats[index].lines:
            if not ln.when and not ln.after and ln.id not in state["fired"]:
                state["fired"].append(ln.id)
                if self.eligible(state, ln):
                    self.queue_line(session, state, ln.id)

    def queue_line(self, session: Session, state: dict[str, Any], lid: str, front: bool = False,
                   due: int = 0) -> None:
        index, ln = self.lines[lid]
        if ln.kind != "speech" and due <= self.core.clock.now_tick():
            self.say(session, state, ln)  # Event lines come at once (creative lead, fix 1).
            return
        entry = [lid, index, due]
        if front:  # Ahead of older anchors, behind the current beat's waiting lines.
            queue = state["queue"]
            rank = self.order(state, entry)
            if rank[0] < 3:
                # The template answer, the name prompt, or an owed line: in its
                # place at the head (owner 2026-11-29; beat order, #322).
                at = next((i for i, q in enumerate(queue) if self.order(state, q) > rank), len(queue))
                queue.insert(at, entry)
                return
            lead = 0  # Behind an owed anchor from before the record (amendment 4).
            while lead < len(queue) and self.order(state, queue[lead])[0] < 3:
                lead += 1
            if self.running(state, lid):
                # The opening follow-up (technical lead): a chain in progress
                # finishes first, so its next line goes to the front (siblings
                # queued together keep today's order, 6.5 before 6.3).
                queue.insert(lead, entry)
                return
            while lead < len(queue) and self.running(state, queue[lead][0]):
                lead += 1  # A new line waits behind the chain in progress (7.1/7.2 behind the doctor).
            at = next((i for i in range(lead, len(queue)) if queue[i][1] < state["beat"]), len(queue))
            queue.insert(at, entry)
        else:
            state["queue"].append(entry)

    # --- speaking -------------------------------------------------------

    def label(self, ln: s.ScriptLine) -> str:
        """The speaker's label: an explicit name, else its NPC's display name (#317)."""
        return ln.name or s.script_speaker(self.game.content.npcs, ln.speaker) or ln.speaker

    def chained_fit(self, ln: s.ScriptLine, called: str = "") -> bool:
        """#317. A personal salutation can change the fit for just one caller."""
        if ln.id in self.chain_fits:
            return self.chain_fits[ln.id]
        lead = self.lines.get(ln.after, (0, None))[1] if ln.after else None
        if lead is None or lead.kind != "speech" or ln.kind != "speech":
            return False
        fits = chain_keeps_delay(f"{self.label(lead)}: {self.text(lead, called)}",
                                 f"{self.label(ln)}: {self.text(ln, called)}")
        if not (lead.call_name or ln.call_name):
            self.chain_fits[ln.id] = fits
        return fits

    def text(self, ln: s.ScriptLine, called: str = "") -> str:
        """`{item:<id>}` and `{hymn:<id>}` take the content's own name (creative lead)."""
        content = self.game.content
        def name(match: re.Match[str]) -> str:
            kind, ref = match.group(1), match.group(2)
            table = content.items if kind == "item" else content.hymns
            return table[ref].name
        result = NAMED.sub(name, ln.text)
        return s.addressed(result, called) if ln.call_name else result

    def say(self, session: Session, state: dict[str, Any], ln: s.ScriptLine) -> None:
        at = self.core.clock.now_utc().isoformat()
        if ln.kind == "speech":
            # #317: the speaker's label is its NPC's display name (validated).
            # Heard outside the hall (#322 option (b)), it is the hall's channel
            # reaching the clinic step: "Dr. Ilse Vantongeren (hall)" (technical
            # lead, presentation lead 2026-11-29). Inside the hall, unchanged.
            name = self.label(ln) if self.in_hall(session) else f"{self.label(ln)} (hall)"
            text = self.text(ln, self.game.signed_name(session) if ln.call_name else '')
            session.emit(f"{name}: {text}", kind="speech", channel="zone", role="chan_zone", at=at,
                         speaker=name, speaker_role="service", script=ln.id)
            session.voice_tick = self.core.clock.now_tick()  # P8 stays quiet behind it.
            self.paced[session.id] = session.voice_tick, pace_ticks(text), ln.id
        else:
            role = {"danger": "warning", "reward": "chan_sys", "combat": "chan_sys"}.get(ln.kind, "chan_sys")
            channel = "combat" if ln.kind in ("danger", "combat") else "system"
            # The opening's danger and combat lines are the drone lesson's
            # (6.1, 6.6), so their hold ends with the drone (amendment 3).
            source = TRAINING + session.player_id if ln.kind in ("danger", "combat") and session.player_id else None
            session.emit(self.text(ln), kind=ln.kind, channel=channel, role=role, at=at, script=ln.id,
                         source=source)
        state["spoken"].append(ln.id)
        for follower in self.after.get(ln.id, ()):
            _, nxt = self.lines[follower]
            if nxt.when and follower not in state.get("armed", ()):
                continue  # Its own trigger never fired (another archetype's line).
            if follower not in state["fired"]:
                state["fired"].append(follower)
                if not self.eligible(state, nxt) or self.stale(state, follower):
                    continue
                if nxt.kind != "speech" and self.owed_anchors(state, follower):
                    # Amendment 5: the kit waits for owed lease anchors.
                    state.setdefault("deferred", []).append(follower)
                    continue
                # Ahead of older anchors, as its lead was: 9.9 follows 9.8
                # before an owed 3.1/3.3 (first-ten-minutes, Pacing).
                self.queue_line(session, state, follower, front=True,
                                due=self.core.clock.now_tick() + round(nxt.delay * TICK_HZ))
        self.release(session, state)

    def quiet(self, session: Session, ln: s.ScriptLine, tick: int, pace: bool = True) -> bool:
        """Speech only (creative lead, fix 1). `pace=False` asks only about the
        gates (a menu, a target, jacked in, a danger hold), not the gap."""
        if pace and session.voice_tick is not None:
            spoken, gap, lead = self.paced.get(session.id, (None, 0, ""))
            # #317: behind this script's own line, its paced gap, except that a
            # line chained to it keeps its authored delay when the two fit the
            # 80x24 log together; behind any other source's line (a bark), the
            # four-second floor.
            if spoken != session.voice_tick or (ln.after == lead and
                    self.chained_fit(ln, self.game.signed_name(session))):
                gap = GAP_SECONDS * TICK_HZ
            if tick - session.voice_tick < gap:
                return True
        avatar = self.game.sim.avatars.get(session.user_id)
        actor = avatar.actor if avatar else None
        # A fight line speaks in the fight only while the drone can still act on
        # the player (the owner's danger-hold amendment; follow-up ruling 1):
        # skipped, down, inert or holding fire under the record, it is ordinary.
        fight = ln.fight and self.game.training_drone_can_act(session.player_id)
        if not fight and holds(session, self.core.clock.now_utc(), self.game.training_drone_can_act):
            return True
        if actor is not None and actor.target and not fight:
            return True
        if actor is not None and actor.stance == "jacked":
            return True
        wake = self.game.wakes.get(session.id)
        record_open = wake is not None and wake.stage in ("record", "name")
        menu = (self.game.menu_open(session) or session.id in self.game.screens
                or session.id in self.game.sim.external_views or session.id in self.game.sim.maps
                or (self.core.dialogue is not None and session.id in self.core.dialogue.menus)
                or session.id in self.core.commerce.menus)
        state = self.states.get(session.id)
        record = ln.record or (state is not None and self.owed(state, ln.id))  # Amendment 4.
        if menu and not (record and record_open):
            return True
        if not record and record_open:
            return True
        return False

    # --- the tick -------------------------------------------------------

    def tick(self, ctx: TickContext) -> None:
        if not self.states or not self.script:
            return
        tick = ctx.tick
        for sid, state in tuple(self.states.items()):
            session = self.core.sessions.active.get(sid)
            if session is None or session.closed or state.get("done"):
                self.states.pop(sid, None)
                self.paced.pop(sid, None)
                self.where.pop(sid, None)
                self.exited.pop(sid, None)
                self.attached.discard(sid)
                continue
            avatar = self.game.sim.avatars.get(session.user_id)
            if avatar is None:
                continue
            actor = avatar.actor
            in_hall = actor.zone == self.script.zone
            resumed = sid in self.attached
            self.attached.discard(sid)
            if in_hall:
                self.exited.pop(sid, None)
            elif state["queue"] or state.get("deferred"):
                exited = self.exited.setdefault(sid, tick)
                # #322 review bound (technical lead, 2026-11-29): survivors are
                # dropped on a resume outside the hall (the moment has passed)
                # and 120 s after the hall exit. A line lost so is player-gated,
                # not a loss of a line main speaks: main dropped all at the exit.
                if resumed or tick - exited >= SURVIVOR_SECONDS * TICK_HZ:
                    state["queue"], state["deferred"] = [], []
            if not in_hall:
                # Nothing from the hall plays outside it (creative lead, fix 3),
                # except the record's lines already due and the owed anchors
                # (the opening follow-up; #322 option (b)).
                queue = [q for q in state["queue"] if self.survives(state, q[0])]
                deferred = [lid for lid in state.get("deferred", []) if self.survives(state, lid)]
                if len(queue) != len(state["queue"]) or len(deferred) != len(state.get("deferred", [])):
                    state["queue"], state["deferred"] = queue, deferred
                    self.release(session, state)  # The anchors it waited for are gone.
            if self.where.get(sid, actor.zone) != actor.zone and state["queue"]:
                self.arrived(session, state, tick)
            self.where[sid] = actor.zone
            self.poll(session, state, actor, in_hall, tick)
            if state["queue"]:
                self.speak_next(session, state, tick)

    def arrived(self, session: Session, state: dict[str, Any], tick: int) -> None:
        """A new zone's arrival paragraph is read before a survivor speaks over
        it (#322, S25b): the waiting lines move back together, so the first is
        due at least the paragraph's own pace (#317) after the arrival and the
        rest keep their spacing. A zone seen before has no paragraph and no wait."""
        place = []
        for line in reversed(session.log_ring):
            if line.get("kind") != "place":
                break
            place.append(line["text"])
        if not place:
            return
        ready = tick + pace_ticks(" ".join(reversed(place)))
        # A due tick already past (6.5, queued when 6.2 was said) counts from
        # now, like an undated entry, so the queue keeps its order.
        first = min(max(q[2], tick) for q in state["queue"])
        shift = ready - first
        if shift > 0:
            for q in state["queue"]:
                q[2] = max(q[2], tick) + shift

    def polled(self, state: dict[str, Any]) -> set[str]:
        beat = self.script.beats[state["beat"]]
        names = {t.name for t in beat.next if t.name in s.SCRIPT_POLLED}
        names |= {t.name for ln in beat.lines if ln.id not in state["fired"]
                  for t in ln.when if t.name in s.SCRIPT_POLLED}
        return names

    def poll(self, session: Session, state: dict[str, Any], actor: Any, in_hall: bool, tick: int) -> None:
        names = self.polled(state)
        if not names:
            return  # Purely pushed: no per-tick cost (technical lead, fix 2).
        pos = (actor.zone, actor.position)
        if "steps" in names and state["pos"] is not None and pos != tuple(state["pos"]):
            state["steps"] += 1
        state["pos"] = list(pos)
        beat = self.script.beats[state["beat"]]
        candidates = [*beat.next, *(t for ln in beat.lines if ln.id not in state["fired"] for t in ln.when)]
        for trigger in candidates:
            if trigger.name not in names:
                continue
            if self.holds(trigger, state, actor, in_hall, tick):
                self.fire(session, state, trigger.name, trigger.value or True, only=trigger)
                if state["beat"] != self.script.beats.index(beat):
                    return

    def holds(self, trigger: s.ScriptTrigger, state: dict[str, Any], actor: Any, in_hall: bool, tick: int) -> bool:
        if trigger.name == "region":
            if not in_hall or trigger.region is None:
                return False
            x, y, w, h = trigger.region
            return x <= actor.x < x + w and y <= actor.y < y + h
        if trigger.name == "steps":
            return state["steps"] >= trigger.count
        if trigger.name == "seconds":
            began = state["beat_tick"] if state["beat_tick"] is not None else tick  # Tick 0 is a tick.
            return tick - began >= trigger.count * TICK_HZ
        if trigger.name == "target_set":
            return bool(actor.target)
        if trigger.name == "zone_entered":
            return actor.zone == trigger.value if trigger.value else not in_hall
        return False

    def speak_next(self, session: Session, state: dict[str, Any], tick: int) -> None:
        # Skipped, never spoken: a prompt whose action is done, and a non-anchor
        # line of a beat before the record once it has opened (a chain in
        # progress included: 6.3, 6.5, 6.4 never play after the record).
        state["queue"] = [q for q in state["queue"]
                          if not self.done_prompt(state, self.lines[q[0]][1]) and not self.stale(state, q[0])
                          and not self.apart(state, self.lines[q[0]][1])]
        # A delayed event line plays once due, never gated like speech (fix 1 as amended).
        for entry in [q for q in state["queue"] if self.lines[q[0]][1].kind != "speech" and tick >= q[2]]:
            if entry in state["queue"]:
                state["queue"].remove(entry)
                self.say(session, state, self.lines[entry[0]][1])
        # A held line holds the queue behind it, except a `fight` line, which
        # may pass a held ordinary line: 6.5 speaks at the first hit while 6.3
        # waits out the fight (approved design, Pacing and beat 6).
        held = False
        for at, (lid, _, due) in enumerate(state["queue"]):
            if due and tick < due:
                continue
            _, ln = self.lines[lid]
            if ln.kind != "speech" or (held and not ln.fight):
                continue
            if self.quiet(session, ln, tick):
                if ln.fight:
                    return
                held = True
                continue
            state["queue"].pop(at)
            self.say(session, state, ln)
            return

    # --- the hint row (terminal UI 11; presentation lead's build) -----------

    def sign(self, session: Session, body: dict[str, Any], player: Any, keymap: s.Keymap | None) -> None:
        """A sign on this part of the floor, independent of the speed of the speech.

        Use the actual chosen jack, not a second range test or a guess
        about a template. Only the current wording crosses the wire.
        """
        state = self.states.get(session.id)
        street = body.get("street")
        if (not state or state.get("done") or not street or not self.script or not self.in_hall(session)):
            return
        avatar = self.game.sim.avatars[session.user_id]
        focus = body.get("jack_focus") or {}
        here = self.core.world.zones[avatar.actor.zone]
        held = self.game.wakes.get(session.id)
        flags = {"unnamed" if self.game.unread(player.id) else "issued"}
        if not self.game.card_taken(session.user_id) and not (held and held.card):
            flags.add("cards")
        if focus.get("id") == player.id:
            flags.add("personal")
        elif (obj := here.objects.get(focus.get("id"))) and obj.spec.params.get("training_core"):
            flags.add("practice")
        facts = state.get("facts", ())
        flags.add("copied" if "lifted" in facts else "unread_sheet")
        if player.progress.get("wake_combat") == "done":
            flags.add("down")
        elif player.progress.get("wake_combat") == "skipped":
            flags.add("passed")
        elif "drone_woke" in facts and self.game.training_drone_can_act(player.id):
            flags.add("armed")
            if held and (strip := held.punches()):
                street["grip"] = strip
                flags.add("punched")
        choice = body.get("focus") or {}
        face = choice.get("label") if choice.get("id") in street.get("people", {}) else None
        for sign in self.script.signs:
            if sign.focus and sign.focus not in (choice.get("id"), face):
                continue
            if sign.after_meeting and sign.after_meeting not in player.progress.get("met_talkers", ()):
                continue
            if sign.after_tell:
                speaker, reply = sign.after_tell
                if reply not in player.progress.get("told", {}).get(speaker, ()):
                    continue
            if sign.region.contains(avatar.actor.position) and flags.issuperset(sign.when):
                street["direction"] = [resolve_keys(line, keymap) for line in (sign.heading, *sign.lines)]
                if sign.ask and not street.get("recognise"):
                    by_street.recognise(body, sign.ask)
                if (("down" in sign.when or "passed" in sign.when)
                        and held and (strip := held.punches())):
                    street["range_copy"] = strip
                break
        if held and held.card in self.game.content.wake_cards:
            street["held"] = self.game.content.wake_cards[held.card].name

    def decorate(self, session: Session, body: dict[str, Any]) -> None:
        """The objective slot: a lesson hint, else the errand, else a one-time hint."""
        if not self.script:
            return
        stamp = released(session, self.core.clock.now_utc(), self.game.training_drone_can_act)
        if stamp and (session.danger_release is None
                      or datetime.fromisoformat(stamp) > datetime.fromisoformat(session.danger_release)):
            session.danger_release = stamp  # Only ever forward (terminal UI 2.5, #253).
        if session.danger_release and "viewport" in body:  # Amendment 3 in the client's log.
            body.setdefault("me", {})["danger_release"] = session.danger_release
        if "viewport" not in body:  # The Lattice view: lesson hints only (beat 8).
            if body.get("me", {}).get("cast"):
                return  # Keep the live cancel key. Resume the lesson when the action ends.
            text = self.hint(session, self.game.players.get(session.player_id))
            if text:
                body["lesson"] = {"text": text}
            return
        player = self.game.players.get(session.player_id)
        keymap = next((k for k in self.game.content.keymaps.keymaps if k.id == session.keymap_id), None) \
            if self.game.content.keymaps else None
        if player is not None and not body.get("objective"):
            self.sign(session, body, player, keymap)
        showing = self.showing.get(session.id)
        if showing and showing[0] == READ_BACK and self.core.clock.now_tick() < showing[1] and self.in_hall(session):
            # The in-hall read-back (S48c3b), over a lesson hint for its 8 s.
            body["lesson"] = {"text": resolve_keys(next(h.text for h in self.script.hints if h.id == READ_BACK), keymap)}
            return
        text = self.hint(session, player)
        if text:
            body["lesson"] = {"text": text}
            return
        if player is None:
            return
        avatar = self.game.sim.avatars.get(session.user_id)
        zone = avatar.actor.zone if avatar else None
        once = self.once_hint(session, player, zone, avatar) if player.progress.get("opening") is not None else None
        if once:
            body["lesson"] = {"text": resolve_keys(once.text, keymap)}
            if once.short:
                body["lesson"]["short"] = resolve_keys(once.short, keymap)
        # A paid detour can come before the first appointment. Keep
        # the card in the pocket until the job gives up the address.
        if player.progress.get("errand") and not body.get("objective"):
            errand = next((e for e in self.script.errands if e.zone == zone), None)
            if errand is not None:
                # A temporary key tip can borrow the line but must not
                # erase the way to the next street in the middle of a walk.
                if not once:
                    body["lesson"] = {"text": resolve_keys(errand.text, keymap), "short": errand.short}
                if errand.target and avatar:
                    # #334: the errand's way, by the job guidance's route
                    # search and rule 5; the text stays as written.
                    from karst41.server.guidance import guide
                    counter = next((o.tile for o in self.game.content.zones[errand.zone].meta.objects
                                    if o.id == errand.counter), None) if errand.counter else None
                    where = guide(self.core.world, avatar.actor, errand.target, counter)
                    if where.marks:
                        body["lesson"]["marks"] = where.mark_list()
                        body["lesson"]["route"] = where.route or errand.short

    def once_hint(self, session: Session, player: Any, zone: str | None, avatar: Any) -> s.OnceHint | None:
        """One-time rows, kept as per-character flags (creative lead): never runner state."""
        seen = player.progress.setdefault("hints_seen", [])
        if READ_BACK in (player.progress.get("opening") or {}).get("hints", []) and READ_BACK not in seen:
            seen.append(READ_BACK)  # Shown in the hall already (S48c3b): never again.
        tick = self.core.clock.now_tick()
        showing = self.showing.get(session.id)
        if showing:
            hint_id, until = showing
            if tick < until:
                return next(h for h in self.script.hints if h.id == hint_id)
            self.showing.pop(session.id, None)
        for hint in self.script.hints:
            if hint.id in seen:
                continue
            if hint.zone and hint.zone != zone:
                return None
            if hint.steps:
                walked = self.walked.setdefault(session.id, [None, 0])
                pos = (zone, avatar.actor.position) if avatar else None
                if walked[0] is not None and pos != walked[0]:
                    walked[1] += 1
                walked[0] = pos
                if walked[1] < hint.steps:
                    return None
            if hint.zone or any(h.id in seen for h in self.script.hints if h is not hint):
                seen.append(hint.id)
                self.showing[session.id] = hint.id, tick + max(1, hint.seconds or 8) * TICK_HZ
                return hint
            return None
        return None

    # --- hints ----------------------------------------------------------

    def hint(self, session: Session, player: Any | None) -> str:
        """The current lesson hint for the objective slot, or ""."""
        state = self.states.get(session.id)
        if state is None or state.get("done") or not self.script:
            return ""
        beat = self.script.beats[state["beat"]]
        facts = set(state["facts"])
        keymap = next((k for k in self.game.content.keymaps.keymaps if k.id == session.keymap_id), None) \
            if self.game.content.keymaps else None
        for index, hint in enumerate(beat.hints):
            key = f"{beat.id}:{index}"
            if key in state["hints"] or (hint.after and hint.after not in facts):
                continue
            if hint.until and hint.until in facts:
                state["hints"].append(key)
                continue
            return resolve_keys(hint.text, keymap)
        return ""

    def key_used(self, session: Session, action: str) -> None:
        """A lesson hint goes once its key has been used (never again for that character)."""
        state = self.states.get(session.id)
        if state is None or not self.script or not action:
            return
        beat = self.script.beats[state["beat"]]
        facts = set(state["facts"])
        for index, hint in enumerate(beat.hints):
            key = f"{beat.id}:{index}"
            if key in state["hints"] or (hint.after and hint.after not in facts):
                continue
            if hint.key and (hint.key == action or hint.key == "move" and action.startswith(("move_", "sprint_"))):
                state["hints"].append(key)
            break
