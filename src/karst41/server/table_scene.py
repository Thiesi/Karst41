"""#316 G7: a scene at a table, played for one caller (technical lead's build
notes 7465742567, rulings 7466074449).

E on an object whose params carry a `scene` picks one scene, once, and
plays it to that caller only: the opening (narration, a place line), four
lines alternating between the nearest two bodies of `scene.by` (zone
speech, named as the caller knows them), then the closing. Each line waits
one reading time of the line before it (`karst41.pace.pace_seconds`, the
speaker's name not counted). Not paced speech: nothing else is held, and
the tick reads a scene only while one runs.

The pick, in order: a Marked caller gets the refusal from the nearest body
and no scene; then the first `picks` entry whose `when` holds (an entry
with `once` only until that caller has heard it through); then the next
`rotation` entry for that character. With fewer than two bodies present
there is no scene, and E logs the object's name as before.

The caller moving more than one tile from the table, leaving the zone, a
danger or combat line, or a scene body going down ends it at once: the
rest, the closing included, is dropped. E during a scene does nothing, and
the table offers that caller no E hint while it runs. While a scene runs,
P8 (barks, ambience, wall lines) skips that caller, and nothing skipped is
spent (technical lead's rulings on #382, after the creative lead's 7467751651).

`progress['table_scenes']` keeps, per table (`zone:object`), the next
rotation index (advanced once the first card line is said, #383) and the
`once` picks heard. It only holds tables that carry
a scene, so it stays bounded.
"""

from __future__ import annotations

import zlib
from copy import deepcopy
from dataclasses import dataclass
from math import ceil
from typing import TYPE_CHECKING, Any

from karst41.pace import pace_seconds
from karst41.server.clock import TICK_HZ
from karst41.server.dialogue import matches
from karst41.server.loop import TickContext

if TYPE_CHECKING:
    from karst41.server.sessions import Session

KEY = 'table_scenes'


@dataclass
class Running:
    zone: str
    table: str
    tile: tuple[int, int]
    lines: list[tuple[str, str | None]]
    """(text, speaking actor id or None for narration), opening first."""
    bodies: tuple[str, str]
    due: int
    at: int = 0
    danger: int = 0
    actor: str = ""
    """The caller's body, whose E hint the table hides while the scene runs."""
    once: str | None = None
    """The `once` pick this scene plays, marked heard after its fourth line."""
    advance: int | None = None
    """The rotation's next index, kept once the first card line is said (#383)."""


def ticks(text: str) -> int:
    return ceil(pace_seconds(text) * TICK_HZ)


class TableScenes:
    def __init__(self, core: Any) -> None:
        self.core = core
        self.running: dict[str, Running] = {}

    @property
    def sim(self) -> Any:
        return self.core.characters.sim

    # --- E ------------------------------------------------------------------

    def use(self, session: Session, avatar: Any, obj: Any) -> bool:
        """True when E on `obj` is this module's: a scene, a refusal, or a
        press during a scene. False lets E log the object's name."""
        scene = obj.spec.params.get('scene')
        if not scene:
            return False
        if session.id in self.running:
            return True
        zone = self.core.world.zones[avatar.zone]
        bodies = self.bodies(zone, avatar.actor, scene['by'])
        if len(bodies) < 2:
            return False
        dialogue, player = self.core.dialogue, self.core.characters.players.get(session.player_id)
        if dialogue is None or player is None:
            return False
        facts = dialogue.facts(session, None)
        if matches(('marked',), None, facts):
            self.sim.speak(session, bodies[0], scene['refusal'])
            return True
        key = f'{zone.id}:{obj.spec.id}'
        record = dict(player.progress.get(KEY, {}).get(key, {}))
        heard = set(record.get('heard', ()))
        pick = next((entry for entry in scene.get('picks', ())
                     if matches(tuple(entry.get('when', ())), None, facts)
                     and not (entry.get('once') and entry['id'] in heard)), None)
        advance = None
        if pick is None:
            rotation = scene['rotation']
            index = record.get('next')
            if not isinstance(index, int) or not 0 <= index < len(rotation):
                index = zlib.crc32(player.id.encode('utf-8')) % len(rotation)  # Per character, fixed.
            pick = rotation[index]
            # #383: kept once the first card line is said, so a scene broken
            # before that plays again on the next E instead of being skipped.
            advance = (index + 1) % len(rotation)
        lines = [(scene['opening'], None)]
        lines += [(text, bodies[i % 2].id) for i, text in enumerate(pick['lines'])]
        lines.append((scene['closing'], None))
        now = self.core.clock.now_tick()
        running = Running(zone.id, obj.spec.id, tuple(obj.spec.tile), lines, (bodies[0].id, bodies[1].id),
                          now, danger=session.danger_count, actor=avatar.actor.id,
                          once=pick['id'] if pick.get('once') else None, advance=advance)
        self.running[session.id] = running
        self.say(session, running, now)
        return True

    @staticmethod
    def bodies(zone: Any, me: Any, template: str) -> list[Any]:
        return sorted((a for a in zone.actors.values() if a.behaviour.get('template') == template
                       and a.health > 0 and a.stance not in ('down', 'dead')),
                      key=lambda a: (max(abs(a.x-me.x), abs(a.y-me.y)), a.id))[:2]

    def keep(self, player: Any, key: str, record: dict[str, Any]) -> None:
        """Set live at once and settle like a heard line (best effort)."""
        player.progress[KEY] = {**player.progress.get(KEY, {}), key: record}
        game = self.core.characters
        if game.unread(player.id):
            return
        commerce = self.core.commerce
        try:
            commerce.settle(player, {'progress': deepcopy(player.progress)}, commerce.items,
                            commerce.caches, commerce.serial, lambda success: None)
        except ValueError:
            pass

    def update(self, session: Session, running: Running, change: Any) -> None:
        """Apply `change` to this table's record for the caller, then keep it."""
        player = self.core.characters.players.get(session.player_id)
        if player is not None:
            key = f'{running.zone}:{running.table}'
            record = dict(player.progress.get(KEY, {}).get(key, {}))
            change(record)
            self.keep(player, key, record)

    # --- the tick -------------------------------------------------------------

    def paused(self, session: Session) -> bool:
        """P8 skips a caller while a scene plays for them (one dict lookup)."""
        return session.id in self.running

    def hides_focus(self, avatar: Any, obj: Any) -> bool:
        """The table offers no E hint to the caller its scene plays for. E still
        reaches it, and does nothing while the scene runs."""
        return bool(self.running) and any(running.table == obj.spec.id and running.actor == avatar.actor.id
                                          for running in self.running.values())

    def forget(self, session: Session) -> None:
        self.running.pop(session.id, None)

    def tick(self, ctx: TickContext) -> None:
        if not self.running:
            return
        for sid, running in tuple(self.running.items()):
            session = self.core.sessions.active.get(sid)
            if session is None or session.closed or self.broken(session, running):
                self.running.pop(sid, None)
                continue
            if ctx.tick >= running.due:
                self.say(session, running, ctx.tick)

    def broken(self, session: Session, running: Running) -> bool:
        avatar = self.sim.avatars.get(session.user_id)
        if avatar is None or avatar.actor.zone != running.zone or avatar.travel is not None:
            return True
        me = avatar.actor
        if max(abs(me.x-running.tile[0]), abs(me.y-running.tile[1])) > 1:
            return True
        if session.danger_count != running.danger or me.stance in ('down', 'dead'):
            return True
        zone = self.core.world.zones[running.zone]
        return any((body := zone.actors.get(aid)) is None or body.health <= 0 or body.stance in ('down', 'dead')
                   for aid in running.bodies)

    def say(self, session: Session, running: Running, tick: int) -> None:
        text, speaker = running.lines[running.at]
        if speaker is None:
            self.sim.log(session, text, kind='place')
        else:
            self.sim.speak(session, self.core.world.zones[running.zone].actors[speaker], text)
        running.at += 1
        if running.advance is not None and running.at == 2:  # The first card line is said.
            self.update(session, running, lambda record: record.update(next=running.advance))
        if running.once and running.at == len(running.lines) - 1:  # The fourth line is said.
            self.update(session, running, lambda record: record.update(
                heard=sorted({*record.get('heard', ()), running.once})))
        if running.at >= len(running.lines):
            self.running.pop(session.id, None)
        else:
            running.due = tick + ticks(text)
