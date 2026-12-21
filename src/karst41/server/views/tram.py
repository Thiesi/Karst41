"""What a passenger reads, first on the public board and then in the car."""

from math import ceil
from typing import Any

from karst41.content.loader import ContentTree
from karst41.server.world.exits import DepartureHolds, Travel, schedule


def board(tree: ContentTree, zone: str, holds: DepartureHolds, now: float,
          waiting: Travel | None) -> list[dict[str, Any]]:
    """Next bookable services, or the passenger's own, possibly held, car.

    After the nominal departure new riders book the following service.
    A rider already aboard still sees their original train on the board.
    No unlisted or credentialled entrance is a public timetable.
    """
    look = tree.looks.get(zone)
    if not waiting and not (look and look.services):
        return []
    result = []
    for ex in tree.zones[zone].meta.exits:
        if ex.kind != 'tram' or ex.hidden or ex.requirement or ex.relay:
            continue
        service = look.services.get(ex.id) if look else None
        if waiting:
            if ex.id != waiting.exit.id:
                continue
            trip = waiting
        elif service:
            trip = schedule(ex, now)
            holds.apply((zone, ex.id), trip)  # Only the disposable estimate.
        else:
            continue
        result.append({'stop': tree.zones[ex.target_zone].meta.name,
                       'gate': service.platform if service else '',
                       'seconds': max(0, ceil(trip.departure - now)),
                       'held': trip.departure == holds.deadlines.get((zone, ex.id), (None,))[0]})
        if service and service.gatehouse:
            result[-1]['gatehouse'] = service.gatehouse
    return result


def carriage(tree: ContentTree, origin: str, ride: Travel, now: float, night: bool) -> dict[str, Any]:
    """A fixed snapshot of the ride. Only the present view out of the window travels."""
    start = tree.zones[origin].meta.name
    stop = tree.zones[ride.exit.target_zone].meta.name
    look = tree.looks.get(origin)
    service = look.services.get(ride.exit.id) if look else None
    duration = max(1, ceil(ride.arrival - ride.departure))
    left = max(0, ceil(ride.arrival - now))
    index = min(2, max(0, (duration - left) * 3 // duration))
    sight = service.windows[index] if service else ''
    return {'title': 'The tram hums.',
            'lines': [start + ' to ' + stop, sight, f'Arrival in {left} s.' if left else 'At the platform.'],
            'ride': {'start': start, 'stop': stop, 'seconds': left, 'duration': duration,
                     'window': index, 'night': night, 'line': sight},
            'hint': 'Esc shows the log. The journey continues. Ctrl-X leaves.'}
