"""Street observations. Everything about a stranger comes through sight."""

from collections.abc import Mapping, Sequence
from dataclasses import asdict
from typing import Any
from zlib import crc32

from karst41.content.loader import ContentTree
from karst41.server.clock import TICK_HZ
from karst41.server.world.actors import Actor
from karst41.server.world.zone import ZoneInstance


# A sign or a glance gets twelve seconds of its own. No RNG draw and
# no new movement tick. Everyone in the zone sees the same shift of work.
GLANCE = 12 * TICK_HZ


def period(tick: int, zone: str) -> int:
    return (tick + crc32(zone.encode()) % GLANCE) // GLANCE


def recognise(body: dict[str, Any], name: str) -> bool:
    """Let a sign point to a face, never reveal someone beyond direct sight."""
    street = body.get('street')
    if not street or not (faces := street.get('people')):
        return False
    for person in body.get('nearby', ()):
        if person['name'] == name and person['id'] in faces:
            street['recognise'] = person['id']
            return True
    return False


def watch(content: ContentTree, zone: ZoneInstance, actor: Actor, tick: int,
          nearby: list[dict[str, Any]], street: dict[str, Any], direct: set[str],
          told: Mapping[str, Sequence[str]] | None = None) -> None:
    """No cards for callers, an unseen worker or a scouting feed. A covered
    civilian gets the *same* observations as their public counterpart. Never
    select by their real job, affiliation, route, home or alert state.
    """
    profiles = content.looks[zone.id].people
    if not profiles:
        return
    turn = period(tick, zone.id)
    people: dict[str, dict[str, Any]] = {}
    close = []
    for entry in nearby:
        aid = entry['id']
        if aid not in direct:
            continue
        other = zone.actors[aid]
        if other.kind != 'npc' or other.health <= 0 or other.stance in ('dead', 'down', 'jacked'):
            continue
        profile = profiles.get(entry['name'])
        if not profile:
            continue
        # Instance offsets separate adjacent workers. An actor standing
        # at a particular platform does the work of that platform.
        beat = turn // 2 + crc32(aid.encode())
        pose = beat % len(profile.moments)
        moment = profile.moments[pose]
        for i, (x, y, line) in enumerate(profile.stops):
            if (x, y) == other.position:
                pose, moment = len(profile.moments) + i, line
                break
        else:
            if street.get('night') and profile.night and beat % 3 == 2:
                pose, moment = len(profile.moments) + len(profile.stops), profile.night
        template = content.npcs.get(other.behaviour.get("template"))
        tid = template.dialogue if template else None
        speech = bool(tid and tid in content.dialogue and not content.dialogue[tid].machine_mind
                      and content.active('dialogue', tid))
        beside = max(abs(other.x - actor.x), abs(other.y - actor.y)) <= 1
        people[aid] = {'detail': profile.detail, 'line': moment,
                       'face': profile.face, 'talk': speech, 'beside': beside}
        if profile.figures:
            people[aid]['figure'] = profile.figures[pose if len(profile.figures) > 1 else 0]
        if beside:
            close.append(moment)
    if people:
        street['people'] = people
        # A remembered exchange belongs with its drawing. The
        # onlooker still has a face and a line in the people view.
        if close and turn % 2 and not street.get('personal') and not street.get('fill_blank'):
            street['glance'] = close[turn // 2 % len(close)]
        # Use the same public names and exact stops as individual poses.
        # A rota, appointment or relay feed is never evidence of a meeting.
        meeting = content.looks[zone.id].meeting
        if not meeting or street.get('personal') or street.get('scene'):
            return
        seen = {(e['name'], *zone.actors[e['id']].position): e['id'] for e in nearby if e['id'] in people}
        first, second = seen.get(meeting.first), seen.get(meeting.second)
        if first and second:
            frame = tick % GLANCE * len(meeting.frames) // GLANCE
            line, picture = meeting.frames[frame]
            if meeting.answer and told:
                tid, topic, offset, answer = meeting.answer
                if frame == offset and topic in told.get(tid, ()):
                    line = answer
            street['pair'] = {'members': [first, second], 'pose': asdict(picture)}
            people[first]['line'] = people[second]['line'] = street['glance'] = line
