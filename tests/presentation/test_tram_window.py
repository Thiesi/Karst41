"""An ordinary platform view stays live. All changes to it use the real journey."""

from dataclasses import replace
from math import ceil
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.door.cells import CellBuffer
from karst41.door.palette import Palette
from karst41.door.present.paint import Paint
from karst41.door.present.pictures import Pictures
from karst41.door.present.screen import render
from karst41.layout import compute
from karst41.server.clock import TICK_HZ
from karst41.server.views.tram import board, carriage
from karst41.server.world.exits import DepartureHolds, schedule
from tests.fake_terminal import FakeTerminal
from tests.presentation.budget import Caller


HUB = 'core-tram-hub'


@pytest.fixture(scope='module')
def content_tree() -> ContentTree:
    return load_content(Path(__file__).resolve().parents[2] / 'src/karst41/content')


def hold(game: Any, bell: float) -> None:
    # The committed interlock is authoritative. Each tick reconstructs
    # the physical schedule from it, even mid-journey.
    interlock = game.core.lattice.interlock
    platform = HUB, 'to-clinics'
    signal = interlock.sim.departures
    assert signal.hold(platform, interlock.now(), bell)
    interlock.state['holds'][':'.join(platform)] = list(signal.deadlines[platform])


def test_only_listed_public_services_are_on_the_board(content_tree: ContentTree) -> None:
    holds = DepartureHolds()
    assert board(content_tree, 'sodium-row', holds, 87.5, None) == []
    assert [s['stop'] for s in board(content_tree, HUB, holds, 87.5, None)] == [
        'Clinic Row', 'Block Street']
    assert holds.hold((HUB, 'to-clinics'), 88, 90)
    clinic, blocks = board(content_tree, HUB, holds, 88, None)
    assert (clinic['seconds'], clinic['held']) == (32, True)
    assert (blocks['seconds'], blocks['held']) == (2, False)
    zone = content_tree.zones[HUB]
    hidden = replace(zone.meta, exits=tuple(replace(e, hidden=True) for e in zone.meta.exits))
    private = replace(content_tree, zones={**content_tree.zones, HUB: replace(zone, meta=hidden)})
    assert board(private, HUB, holds, 88, None) == []


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_a_hold_follows_the_passenger_and_does_not_obscure_the_station(content_tree: ContentTree, size: tuple[int, int]) -> None:
    caller = Caller(content_tree, *size, '256', HUB, presentation=True, start=(24, 14))
    display, game = caller.display, caller.game
    assert len(display.body['timetable']) == 2
    caller.key('e', 0.1)
    caller.tick(0.1)
    trip = caller.avatar.travel
    assert trip is not None
    clock = game.clock
    old = trip.departure
    hold(game, old)
    caller.tick(0.2)
    assert display.kind == 'zone' and display.body['boarding'] == 'Clinic Row'
    assert display.body['timetable'][0]['held']
    assert display.body['timetable'][0]['seconds'] == ceil(old + 30 - clock.now_utc().timestamp())
    assert display.body['focus'] is None
    assert 'Esc/B cancels' in display.body['hint']
    assert 'tiles' in display.body and display.body['actors']
    clock.advance(round((old + 1 - clock.now_utc().timestamp()) * TICK_HZ))
    caller.tick(1.0)
    assert display.body['timetable'][0]['seconds'] == 29
    caller.key('b', 1.1)
    caller.tick(1.1)
    assert not caller.avatar.travel
    assert 'boarding' not in display.body
    assert len(display.body['timetable']) == 2


@pytest.mark.parametrize('tier', ['16', '256', 'truecolor'])
@pytest.mark.parametrize('size', [(80, 24), (120, 36), (132, 50)])
def test_each_window_is_a_leg_of_one_ride(content_tree: ContentTree, tier: str, size: tuple[int, int]) -> None:
    ex = next(e for e in content_tree.zones[HUB].meta.exits if e.id == 'to-terraces-blocks')
    trip = schedule(ex, 87.5)
    trip.departed = True
    layout = compute(*size)
    terminal = FakeTerminal(*size)
    paint = Paint(Palette({}, tier))
    paint.pictures = Pictures(tier, content_tree.pictures)
    previous = None
    lines = []
    for index, now in enumerate([90, 94, 98]):
        body = carriage(content_tree, HUB, trip, now, True)
        assert body['ride']['seconds'] == 100 - now
        assert body['ride']['window'] == index
        buf = CellBuffer(*size)
        render(buf, layout, paint, 'text', body, [], body['hint'], now)
        terminal.write(buf.diff(previous))
        text = buf.screen_text()
        assert terminal.screen_text() == text
        assert 'The tram hums.' in text.splitlines()[1]
        assert 'Block Street' in text and 'Central Tram Hub' in text
        assert body['ride']['line'] in text
        lines.append(body['ride']['line'])
        previous = buf
    assert all(lines) and len(set(lines)) == 3


def test_crew_follow_their_own_signal_even_when_both_gates_are_busy(content_tree: ContentTree) -> None:
    caller = Caller(content_tree, 80, 24, '16', HUB, presentation=True, start=(19, 28))
    game, clock = caller.game, caller.game.clock
    sim = game.core.characters.sim
    station = sim.world.zones[HUB]
    staff = {other.behaviour.get("template"): other for other in station.actors.values()}
    porter, collector = (staff['npc-hub-' + suffix] for suffix in ('porter', 'collector'))
    gate = HUB, 'to-clinics'
    now = clock.now_utc().timestamp()
    bell = 90 * (int(now) // 90 + 1)
    hold(game, bell)
    assert sim.departures.duty_second(gate, bell + 6) == 89
    assert sim.departures.duty_second((HUB, 'to-terraces-blocks'), bell + 6) == 6
    occupied = {ex.tile for ex in station.template.meta.exits}
    occupied.update(obj.tile for obj in station.template.meta.objects)

    def approach(moment: float) -> None:
        clock.advance(round((moment - 10 - clock.now_utc().timestamp()) * TICK_HZ))
        for _ in range(10 * TICK_HZ):
            game.step()
            assert porter.position not in occupied and collector.position not in occupied

    approach(bell - 1)
    assert (porter.position, collector.position) == ((22, 15), (41, 15))
    approach(bell + 10)
    assert (porter.position, collector.position) == ((22, 15), (40, 18))
    approach(bell + 41)
    assert porter.position == (12, 6)
