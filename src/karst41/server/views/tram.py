"""What a passenger reads, first on the public board and then in the car."""

from math import ceil
from typing import Any

from karst41.content.loader import ContentTree
from karst41.server.views import presentation
from karst41.server.world.actors import Actor
from karst41.server.world.exits import DepartureHolds, Travel, schedule, TRAM_RIDE_SECONDS
from karst41.server.world.on_foot import Sign, wayfinding
from karst41.server.world.sight import private_visible


def board(tree: ContentTree, zone: str, holds: DepartureHolds, now: float,
          waiting: Travel | None) -> list[dict[str, Any]]:
    """Next bookable services, with a passenger's own, possibly held, car first.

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
        riding = bool(waiting and ex.id == waiting.exit.id)
        if riding and waiting:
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
        if (service and service.platform and look and (short := look.labels.get(ex.id))
                and len(short) < len(result[-1]['stop'])):
            result[-1]['short'] = short
        if service and service.gatehouse:
            result[-1]['gatehouse'] = service.gatehouse
        if riding:
            result.insert(0, result.pop())
    return result


def gates(tree: ContentTree, zone: str) -> tuple[Sign, ...]:
    """The same public services in the same fixed order as the desk."""
    if not any(o.params.get("timetable") for o in tree.zones[zone].meta.objects):
        return ()
    look = tree.looks[zone]
    by_tile = {(x, y): (x, y, label, note) for x, y, label, note in look.ways}
    return tuple(by_tile[ex.tile] for ex in tree.zones[zone].meta.exits
                 if ex.kind == 'tram' and not ex.hidden and not ex.requirement and not ex.relay
                 and ex.id in look.services and ex.tile in by_tile)


def office(tree: ContentTree, zone: str, holds: DepartureHolds, now: float, night: bool,
           position: tuple[int, int], cursor: int) -> dict[str, Any]:
    """Time to departure is live. Selecting a row only starts a street walk."""
    signposts = gates(tree, zone)
    cursor = max(0, min(len(signposts)-1, cursor))
    listed = board(tree, zone, holds, now, None)
    printed = wayfinding(tree.zones[zone].meta.name, signposts, position, cursor)
    for index, row in enumerate(printed['rows']):
        row['id'] = 'gate-' + str(index)
        train = listed[index]
        # S48e's existing named countdown form. A ticking second
        # preserves Enter in flight. A change to Held is a new choice.
        row['cells'][1] = ('Held  ' if train['held'] else '') + str(train['seconds']) + 's remaining'
    ex = next(e for e in tree.zones[zone].meta.exits
              if e.kind == 'tram' and e.id in tree.looks[zone].services and e.tile == signposts[cursor][:2])
    image = tree.looks[zone].services[ex.id].apron
    printed.update(title='DEPARTURES / ' + tree.zones[zone].meta.name,
                   columns=['Platform', 'Next car'],
                   detail='No fare. ' + signposts[cursor][3],
                   hint='Up/Down reads  Enter walks to platform  Esc/B returns',
                   tickets={'image': image, 'night': night, 'seconds': TRAM_RIDE_SECONDS})
    return printed


def companions(tree: ContentTree, viewer: Actor, car: list[Actor]) -> list[dict[str, Any]]:
    """One enclosed car has no detection range. Keep isolation both ways.

    Include no identity for selection, target, private relation or handle.
    The Mark, unlike a hunt or Warden heat, is public. T2/T6 of tram-ride.
    """
    if not any(actor is viewer for actor in car):
        return []
    visible = [a for a in car if a is not viewer and private_visible(viewer, a) and private_visible(a, viewer)]
    visible.sort(key=lambda a: (not a.marked, a.id))
    return [{'name': presentation.name(a, viewer, tree), 'marked': a.marked} for a in visible]


def carriage(tree: ContentTree, origin: str, ride: Travel, now: float, night: bool) -> dict[str, Any]:
    """A snapshot of the ride. The window depends on this car's actual progress."""
    start = tree.zones[origin].meta.name
    stop = tree.zones[ride.exit.target_zone].meta.name
    look = tree.looks.get(origin)
    service = look.services.get(ride.exit.id) if look else None
    duration = max(1, ceil(ride.arrival - ride.departure))
    left = max(0, ceil(ride.arrival - now))
    index = min(2, max(0, (duration - left) * 3 // duration))
    sight = service.windows[index] if service else ''
    # A third of the actual journey per view, even on a delayed service.
    panes = {}
    if service and service.scenery:
        progress = max(0, (duration - left) * 3 - index * duration)
        panes = {'scenery': service.scenery[index], 'pan': min(100, 100 * progress // duration)}
    return {'title': 'The tram hums.',
            'lines': [start + ' to ' + stop, sight, f'Arrival in {left} s.' if left else 'At the platform.'],
            'ride': {'start': start, 'stop': stop, 'seconds': left, 'duration': duration,
                     'window': index, 'night': night, 'line': sight,
                     'address': service.address if service else '', **panes},
            'hint': 'Esc shows the log. The journey continues. Ctrl-X leaves.'}
