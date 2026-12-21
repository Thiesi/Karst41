"""P8: the one ambient emitter (architecture 5.5.3, game design 13.4).

Two sources share it: talker barks and a zone's authored `looks.ambient`
lines. Each zone instance has its own random stream, derived from the
zone id and a fixed salt, so the simulation's `zone.rng` draws never move
because a place speaks. Everything runs on ticks.

Who pays for a drop: a source's schedule (a talker's interval, a zone's
ambience cadence) and its weighted pick are consumed when it fires,
whether or not any recipient receives the line. The per-caller budget and
suppression are then applied per recipient by `admit`, so a busy spot
thins out instead of bursting when the budget reopens.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from random import Random
from typing import Any, Callable, Iterable

from karst41.server.clock import TICK_HZ
from karst41.server.danger import DANGER_HOLD_SECONDS, holds  # noqa: F401 (DANGER_HOLD_SECONDS: P8 tests)
from karst41.server.dialogue import BARK_RADIUS, BarkScheduler
from karst41.server.sessions import Session
from karst41.server.world.actors import Actor

STREAM_SALT = b"karst41/P8/ambience/1"
LINE_BUDGET_SECONDS = 20  # N: at most one bark or ambient line per caller per 20 s.
AMBIENT_SECONDS = 60      # A zone's ambience fires at most once a minute...
AMBIENT_JITTER_SECONDS = 30  # ...plus up to 30 s, from the zone's own stream.
STRIDE = TICK_HZ  # The emitter runs once a second; every number above is whole seconds.


def stream(zone_id: str) -> Random:
    """The zone instance's own stream; never `zone.rng`."""
    return Random(int.from_bytes(sha256(STREAM_SALT + zone_id.encode("utf-8")).digest()[:8], "big"))


@dataclass
class ZoneVoice:
    rng: Random
    ambient_due: int
    barks: BarkScheduler = field(default_factory=BarkScheduler)
    mute: set[str] = field(default_factory=set)
    """NPC instances with no active barking talker; a template never changes."""
    last_ambient: str = ""


class Ambience:
    def __init__(self, world: Any, content: Any, sim: Any, clock: Any, *,
                 threatened: Callable[[Session, Actor], bool],
                 talking: Callable[[str], bool],
                 drone_can_act: Callable[[str], bool] = lambda pid: True) -> None:
        self.world, self.content, self.sim, self.clock = world, content, sim, clock
        self.threatened, self.talking = threatened, talking
        self.drone_can_act = drone_can_act  # Runner contract amendment 3 (danger.holds).
        # #258: the opening runner holds a due speech line for this caller.
        self.script_holds: Callable[[Session, int], bool] = lambda session, tick: False
        # #316 G7 (technical lead on #382): while a table scene plays for a caller,
        # this emitter skips that caller: no bark, ambience or wall line is chosen
        # for them or spent on them, and every other caller is unaffected.
        self.paused: Callable[[Session], bool] = lambda session: False
        self.walls: Any = None  # S48d: polled on this emitter's one-second stride.
        self.zones: dict[str, ZoneVoice] = {}

    # --- the shared per-caller gate (S48's runner may call it) -------------

    def admit(self, session: Session, tick: int) -> bool:
        """Budget and suppression for one recipient, at emit time.

        True spends the caller's budget. Suppressed: travelling, threatened
        (the declared danger inputs), or within ten seconds of a danger or
        combat line sent to this caller, so no renderer has an ambient
        line pushing one out of view. Also refused while the caller's
        opening runner holds a due speech line (#258). The hold and the budget live on the
        session (carried across a reconnect), so a menu or a reconnect
        never resets them.
        """
        avatar = self.sim.avatars.get(session.user_id)
        if avatar is None or avatar.travel is not None:
            return False
        if self.paused(session):
            return False  # #316 G7: a table scene runs; nothing is spent, a wall line stays unfired.
        if self.script_holds(session, tick):
            return False  # #258: a waiting script line keeps the next free slot.
        if holds(session, self.clock.now_utc(), self.drone_can_act):
            return False
        if session.voice_tick is not None and tick - session.voice_tick < LINE_BUDGET_SECONDS * TICK_HZ:
            return False
        if self.threatened(session, avatar.actor):
            return False
        session.voice_tick = tick
        return True

    # --- the tick ------------------------------------------------------------

    def tick(self, tick: int, sessions: Iterable[Session], playing: Callable[[Session], bool]) -> None:
        if tick % STRIDE:
            return  # Cost: once a second, not every tick (PR notes give the figures).
        present: dict[str, list[tuple[Session, Actor]]] = {}
        for session in sessions:
            if session.closed or session.role != "caller" or not playing(session) or self.paused(session):
                continue
            avatar = self.sim.avatars.get(session.user_id)
            if avatar is None or not avatar.actor.zone:
                continue
            present.setdefault(avatar.actor.zone, []).append((session, avatar.actor))
        for zone_id, callers in present.items():
            zone = self.world.zones.get(zone_id)
            if zone is None:
                continue
            voice = self.zones.get(zone_id)
            if voice is None:
                rng = stream(zone_id)
                voice = self.zones[zone_id] = ZoneVoice(rng, tick + self._ambient_gap(rng))
            self._barks(zone, voice, callers, tick)
            self._ambient(zone, voice, callers, tick)
        if self.walls is not None:
            self.walls.stride(tick, (session for callers in present.values() for session, _ in callers))

    def _ambient_gap(self, rng: Random) -> int:
        return (AMBIENT_SECONDS + rng.randint(0, AMBIENT_JITTER_SECONDS)) * TICK_HZ

    def _ambient(self, zone: Any, voice: ZoneVoice, callers: list[tuple[Session, Actor]], tick: int) -> None:
        look = self.content.looks.get(zone.id)
        if look is None or not look.ambient or tick < voice.ambient_due:
            return
        fresh = tuple(line for line in look.ambient if line != voice.last_ambient)
        text = voice.rng.choice(fresh or look.ambient)
        voice.ambient_due = tick + self._ambient_gap(voice.rng)
        at = self.clock.now_utc().isoformat()
        for session, _ in callers:
            if self.admit(session, tick):
                session.emit(text, kind="ambient", channel="zone", role="log_ambient", at=at, replay=False)
                voice.last_ambient = text

    def _barks(self, zone: Any, voice: ZoneVoice, callers: list[tuple[Session, Actor]], tick: int) -> None:
        if len(voice.mute) + len(voice.barks.next_due) > 4 * len(zone.actors) + 64:
            # Bounded memory: forget instances that left the zone.
            voice.mute &= zone.actors.keys()
            voice.barks.next_due = {k: v for k, v in voice.barks.next_due.items() if k in zone.actors}
        for actor in tuple(zone.actors.values()):
            if actor.id in voice.mute or tick < voice.barks.next_due.get(actor.id, 0):
                continue
            if actor.kind != "npc":
                voice.mute.add(actor.id)
                continue
            if actor.health <= 0 or actor.stance in ("down", "dead"):
                continue
            template = self.content.npcs.get(actor.behaviour.get("template"))
            talker = self.content.dialogue.get(template.dialogue) if template and template.dialogue else None
            if (talker is None or not talker.barks or talker.machine_mind
                    or not self.content.active("dialogue", talker.id)):
                voice.mute.add(actor.id)
                continue
            audience = [(session, viewer) for session, viewer in callers
                        if max(abs(viewer.x - actor.x), abs(viewer.y - actor.y)) <= BARK_RADIUS]
            bark = voice.barks.choose(talker, tick, voice.rng, nearby=bool(audience),
                                      interacting=self.talking(actor.id), key=actor.id)
            if bark is None:
                continue
            heard = False
            for session, _ in audience:
                if self.admit(session, tick):
                    self.sim.speak(session, actor, bark.text, replay=False)
                    heard = True
            if heard:
                voice.barks.heard(talker, bark)
