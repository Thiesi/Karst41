"""#316 G1 (technical lead's route (b), #379 7448590369): a paced story beat.

A story stage's first line for the player who completed it goes at once:
its `speech` (the hand-over), else its receipt (the Ledger, the drones).
The rest of that commit's lines for the caller (the receipt after a
speech, "Objective recorded.", the contract-complete notice and its toast)
become beats. Each comes after the
one before has had its reading time, `karst41.pace.pace_seconds` of its
text, the speaker's name not counted, so each is whole on screen in turn
at 80x24 in both renderers.

Nothing else lands in the caller's log between the beats (creative lead;
technical lead's rulings on #379):
- while the beats run, the caller's other log lines and toasts (barks,
  ambience, arrivals) wait, in order, and are sent after the last beat's
  reading time;
- a danger or combat line, or a reply to the caller's own key (sent while
  the loop handles that caller's input frame), is never held: it sends
  every remaining beat at once, in order, then the waiting lines, then
  itself;
- other players' chat (speech from a caller: say, shout, whisper, crew,
  faction, emotes) and their crew invitations and job proposals (sent
  inside `through`) pass straight through: they release nothing, and the
  beats keep their timing (technical lead, #379, after review notes
  7449428623 and 7449610544; a reply that arrives late reads as lag);
- a caller who disconnects gets everything at once, so the replay ring
  keeps the order.
"""

from __future__ import annotations

from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Iterator

from karst41.pace import pace_seconds
from karst41.server.clock import TICK_HZ
from karst41.server.protocol import Frame

if TYPE_CHECKING:
    from karst41.server.sessions import Session

DANGER_KINDS = ("danger", "combat")


@dataclass
class Pace:
    """One caller's paced sequence. `beats` are (due tick, frames) in order."""
    capturing: bool = True
    beats: deque[tuple[int, list[Frame]]] = field(default_factory=deque)
    held: list[Frame] = field(default_factory=list)
    captured: list[Frame] = field(default_factory=list)
    lead: str = ""
    """The beat already on screen when capture ends (the speech's words)."""
    ends: int = 0
    """Tick after which the waiting lines go out: the last beat's reading time."""


def reading_ticks(text: str) -> int:
    return round(pace_seconds(text) * TICK_HZ)


def spoken(frame: Frame) -> str:
    """A log frame's words for pacing: a speech line without its speaker."""
    line = frame.data["lines"][-1]
    text = str(line.get("text", ""))
    speaker = line.get("speaker")
    if line.get("kind") == "speech" and speaker and text.startswith(f"{speaker}: "):
        return text[len(speaker) + 2:]
    return text


@contextmanager
def through(session: Session) -> Iterator[None]:
    """Frames sent to `session` inside pass a running pace untouched: another
    player's crew invitation or job proposal. The flag lives on the session
    (AGENTS.md: no global mutable state)."""
    before, session.passing = session.passing, True
    try:
        yield
    finally:
        session.passing = before


def from_another_player(session: Session, lines: list[dict]) -> bool:
    return session.passing or any(
        line.get("kind") == "speech" and line.get("speaker_role") == "caller" for line in lines)


def begin(session: Session, lead: str) -> None:
    """Start capturing this commit's lines after the lead (already sent)."""
    if session.pace is None:
        session.pace = Pace(lead=lead)


def end_capture(session: Session, tick: int) -> None:
    """Turn the captured frames into beats: a log frame starts a beat; a toast
    rides with the log line before it. The first beat is due one reading
    time after the lead."""
    pace = session.pace
    if pace is None or not pace.capturing:
        return
    pace.capturing = False
    due, words = tick, pace.lead
    for frame in pace.captured:
        if frame.type == "log" or not pace.beats:
            due += reading_ticks(words)
            words = spoken(frame) if frame.type == "log" else str(frame.data.get("text", ""))
            pace.beats.append((due, [frame]))
        else:
            pace.beats[-1][1].append(frame)
    pace.captured.clear()
    pace.ends = due + reading_ticks(words)


def intercept(session: Session, frame: Frame) -> bool:
    """True when the pace took the frame (captured, held or dropped)."""
    pace = session.pace
    if pace is not None and frame.type == "bye":
        flush(session)  # Into the replay ring before the session closes.
        return False
    if pace is None or frame.type not in ("log", "toast") or frame.data.get("replay"):
        return False
    lines = frame.data.get("lines", []) if frame.type == "log" else []
    if any(line.get("kind") in DANGER_KINDS for line in lines):
        flush(session)  # Danger is never held; the beats go first, in order.
        return False
    if pace.capturing:
        pace.captured.append(frame)
        return True
    if session.handling is not None:
        flush(session)  # A reply to the caller's own key never waits: beats first, in order.
        return False
    if from_another_player(session, lines):
        return False  # Passes through; the beats keep their timing.
    pace.held.append(frame)  # Barks, ambience, arrivals: after the last beat.
    return True


def release(session: Session, tick: int) -> None:
    """Send the beats that are due; after the last one's reading time, the
    waiting lines. A disconnected caller gets everything now."""
    pace = session.pace
    if pace is None or pace.capturing:
        return
    if session.closed or session.disconnected_tick is not None:
        flush(session)
        return
    while pace.beats and pace.beats[0][0] <= tick:
        _, frames = pace.beats.popleft()
        _send(session, frames)
    if not pace.beats and tick >= pace.ends:
        flush(session)


def flush(session: Session) -> None:
    pace = session.pace
    if pace is None:
        return
    session.pace = None
    frames = pace.captured + [f for _, beat in pace.beats for f in beat] + pace.held
    _send(session, frames)


def _send(session: Session, frames: list[Frame]) -> None:
    pace, session.pace = session.pace, None  # Released frames are not taken again.
    try:
        for frame in frames:
            session.send(frame)
    finally:
        if session.pace is None:
            session.pace = pace
