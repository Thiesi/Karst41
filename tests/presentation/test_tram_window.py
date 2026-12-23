"""An ordinary platform view stays live. All changes to it use the real journey."""

from dataclasses import replace
from math import ceil
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.place_validation import validate_places
from karst41.door.cells import CellBuffer
from karst41.door.palette import Palette
from karst41.door.present.paint import Paint
from karst41.door.present.pictures import Pictures
from karst41.door.present.screen import render
from karst41.door.present.tram import windows
from karst41.layout import Rect, compute
from karst41.server.clock import TICK_HZ
from karst41.server.protocol import Frame
from karst41.server.views.tram import board, carriage, companions
from karst41.server.world.actors import Actor
from karst41.server.world.exits import DepartureHolds, schedule
from tests.character_helpers import act, create, place
from tests.fake_terminal import FakeTerminal
from tests.harness import FakeClient, HeadlessServer
from tests.presentation.budget import Caller
from tests.world.test_on_foot import Reader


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


def test_the_grille_addresses_the_room_even_when_the_other_service_is_first(
        content_tree: ContentTree) -> None:
    ex = next(e for e in content_tree.zones[HUB].meta.exits if e.id == 'to-terraces-blocks')
    trip = schedule(ex, 77)
    holds = DepartureHolds()
    for now in range(79, 90):
        street = board(content_tree, HUB, holds, now, None)
        aboard = board(content_tree, HUB, holds, now, trip)
        assert street == aboard[::-1] and aboard[0]['gate'] == '3'
        calls = [s['gate'] for s in street if 'call' in s]
        assert calls == ([] if now < 80 else ['2'] if now < 85 else ['3'])
    assert holds.hold((HUB, 'to-terraces-blocks'), 86, 90)
    assert holds.hold((HUB, 'to-clinics'), 86, 90)
    assert all(s['held'] and 'call' not in s for s in board(content_tree, HUB, holds, 87, None))
    assert all(not s['held'] and 'call' not in s for s in board(content_tree, HUB, holds, 91, None))


@pytest.mark.parametrize("size,tier", [((80, 24), "16"), ((120, 36), "256"), ((132, 50), "truecolor")])
def test_one_light_for_each_second_in_last_call(
        content_tree: ContentTree, size: tuple[int, int], tier: str) -> None:
    caller = Caller(content_tree, *size, tier, HUB, presentation=True, start=(18, 27))
    clock = caller.game.clock
    bell = 90 * (int(clock.now_utc().timestamp()) // 90 + 2)
    for n in (11, 10, 7, 5, 3, 1, 0):
        if n == 3:
            hold(caller.game, bell)
        clock.advance(round((bell - n - clock.now_utc().timestamp()) * TICK_HZ) - 1)
        now = (12 - n) / 2
        caller.tick(now)
        caller.draw(now)
        screen = caller.display.previous.screen_text()
        lines = screen.splitlines()
        lamps = next(line for line in lines if '╞═══╡' in line)
        left, right = lamps.split('╞═══╡')
        assert left.count('▄') == (n if 3 < n <= 10 else 0)
        assert right.count('▄') == (n if n <= 10 else 0)
        assert ('·─·─·─·─·─' in left) == (0 < n <= 3)
        if 0 < n <= 3:
            row = caller.display.previous.cells[lines.index(lamps)]
            flag = caller.display.paint('word_open', 'ground_black', bold=True)
            assert all(row[left.index('·─·─·─·─·─') + i].style == flag for i in range(1, 10, 2))
            assert flag.fg not in {caller.display.paint(role).fg for role in ('guide_blue', 'guide')}
        assert ('Dispatcher / Two. First door for stretchers.' in screen) == (5 < n <= 10)
        assert ('Dispatcher / Three. Little hands well inside.' in screen) == (0 < n <= 5)
        assert 'Dispatcher' not in '\n'.join(lines[-4:])


def test_a_last_call_does_not_cover_a_person_or_draw_on_unknown_floor(
        content_tree: ContentTree) -> None:
    caller = Caller(content_tree, 80, 24, '16', HUB, presentation=True, start=(23, 22))
    clock = caller.game.clock
    bell = 90 * (int(clock.now_utc().timestamp()) // 90 + 2)
    clock.advance(round((bell - 10 - clock.now_utc().timestamp()) * TICK_HZ) - 1)
    caller.tick(1)
    caller.draw(1)
    display = caller.display
    body = display.body

    def rail() -> str:
        return next(line for line in display.previous.screen_text().splitlines() if '╞═══╡' in line)

    assert '▄▄▄@' in rail()
    # Seven visible lights with somebody in the middle. Restore
    # the full ten-second view before withholding part of the floor.
    services = body['timetable']
    body['timetable'] = [{**s, 'seconds': 7} for s in services]
    display.dirty = True
    caller.draw(1.2)
    assert '▄▄▄@▄▄▄▄' in rail() and '▄▄▄@▄▄▄▄▄' not in rail()
    body['timetable'] = services
    # Withhold one of the apron squares in all sources. Simulate an
    # interrupted tread without editing the received map in place.
    vp = body['viewport']
    for name in ('tiles', 'charted'):
        body[name] = [row.copy() for row in body[name]]
        body[name][22-vp['y']][21-vp['x']] = -1
    body['street'] = {**body['street'], 'personal': True, 'line': 'I remember you.'}
    display.dirty = True
    caller.draw(1.5)
    assert 'I remember you.' in display.previous.screen_text()
    assert 'Dispatcher' not in display.previous.screen_text()
    assert '▄▄▄@' not in rail() and '▄@' in rail()
    body['me'] = {**body['me'], 'hunted': True}
    display.dirty = True
    caller.draw(2)
    assert '▄' not in rail()


def test_lamps_need_their_own_gate_and_a_short_call(content_tree: ContentTree) -> None:
    look = content_tree.looks[HUB]
    marks = tuple(replace(m, lamps='other') if m.lamps else m for m in look.marks)
    services = dict(look.services)
    services['to-clinics'] = replace(services['to-clinics'], last_call='界' * 27)
    broken = replace(look, services=services, marks=marks)
    tree = replace(content_tree, looks={**content_tree.looks, HUB: broken})
    errors: list[str] = []
    validate_places(tree, lambda _, __, message: errors.append(message))
    assert any('floor lamps' in x for x in errors)
    assert any('a last call' in x for x in errors)


def test_platform_three_keeps_its_row_across_the_last_ten_seconds(content_tree: ContentTree) -> None:
    r = Reader(content_tree, 'terraces-blocks', (103, 11))
    remaining = r.display.body["timetable"][0]["seconds"]
    rows = []
    for seconds in (10, 9, 1):
        r.game.clock.advance((remaining - seconds) * TICK_HZ - 1)
        r.advance()
        service = r.display.body["timetable"][0]
        assert service["stop"] == "Central Tram Hub" and service["gate"] == "3"
        assert service["seconds"] == seconds
        text = r.screen().splitlines()
        at = next(i for i, row in enumerate(text) if "3 Tram Hub" in row)
        assert f"{seconds}s" in text[at]
        rows.append(at)
        remaining = seconds
    assert len(set(rows)) == 1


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
        assert body['ride']['address'] in text and 'The Dispatcher' in text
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

    def approach(moment: float, span: int = 10) -> None:
        clock.advance(round((moment - span - clock.now_utc().timestamp()) * TICK_HZ))
        for _ in range(span * TICK_HZ):
            game.step()
            assert porter.position not in occupied and collector.position not in occupied

    approach(bell - 1)
    assert (porter.position, collector.position) == ((22, 15), (41, 15))
    # Seats, walk to the Plaza steps, arrive. Two is still held.
    approach(bell + 6, 7)
    assert (porter.position, collector.position) == ((22, 15), (40, 18))
    approach(bell + 10, 4)
    assert porter.position == (22, 15) and 21 < collector.x < 40
    approach(bell + 16, 6)
    assert (porter.position, collector.position) == ((22, 15), (21, 25))
    approach(bell + 41)
    assert porter.position == (12, 6)


@pytest.mark.parametrize('size', [(80, 24), (120, 36), (132, 50)])
@pytest.mark.parametrize('tier', ['16', '256', 'truecolor'])
def test_public_indicator_and_board_show_the_same_car(
        content_tree: ContentTree, size: tuple[int, int], tier: str) -> None:
    caller = Caller(content_tree, *size, tier, HUB, presentation=True, start=(24, 14))
    display = caller.display
    for row in display.body['timetable']:
        assert row['gatehouse']
        remaining = str(row['seconds']) + 's'
        text = f" {row['gate']} {remaining:>4} "
        assert text in display.previous.screen_text()
    caller.key('e', 0.1)
    caller.tick(0.1)
    hold(caller.game, caller.avatar.travel.departure)
    caller.tick(0.2)
    assert caller.draw(0.2) is not None
    assert ' 2 HOLD ' in display.previous.screen_text()
    assert ' 3 HOLD ' not in display.previous.screen_text()
    # The indicator cannot establish an unknown building.
    display.body['looks'] = {**display.body['looks'], 'facades': []}
    display.dirty = True
    assert caller.draw(0.45) is not None
    assert ' 2 HOLD ' not in display.previous.screen_text()
    assert display.body['timetable'][0]['held']


def test_gatehouses_are_stone_and_every_stop_connects_by_the_aprons(content_tree: ContentTree) -> None:
    zone = content_tree.zones[HUB]
    look = content_tree.looks[HUB]
    entry = (18, 28)
    reachable = {entry}
    queue = [entry]
    for x, y in queue:
        for at in [(x-1, y), (x+1, y), (x, y-1), (x, y+1)]:
            if at not in reachable and zone.tile_at(at) == 'floor':
                reachable.add(at)
                queue.append(at)
    for x, y, image in look.facades:
        picture = content_tree.pictures[image]
        assert all(zone.tile_at((x+i, y+j)) == 'wall'
                   for j in range(len(picture.rows)//2) for i in range(len(picture.rows[0])))
    for profile in look.people.values():
        assert all((x, y) in reachable for x, y, _ in profile.stops)
    for x, y, *_ in look.ways:
        assert any(p in reachable for p in [(x-1, y), (x+1, y), (x, y-1), (x, y+1)])


def test_an_indicator_cannot_steal_a_sign_or_share_a_gate(content_tree: ContentTree) -> None:
    look = content_tree.looks[HUB]
    services = dict(look.services)
    services['to-clinics'] = replace(services['to-clinics'], gatehouse='shed-brass')
    sign = replace(look.signs[0], at=(18, 9), text='OPEN')
    broken = replace(look, services=services, signs=(sign,))
    tree = replace(content_tree, looks={**content_tree.looks, HUB: broken})
    errors: list[str] = []
    validate_places(tree, lambda _, __, message: errors.append(message))
    assert any('without overlap' in s for s in errors)
    assert any('its own numbered gatehouse' in s for s in errors)


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_ticket_office_walks_to_the_selected_car_without_boarding(content_tree: ContentTree,
                                                                  size: tuple[int, int]) -> None:
    r = Reader(content_tree, HUB, (8, 5), size=size, residents=True)
    r.go("e")
    display = r.display
    assert display.kind == "menu" and "DEPARTURES" in r.screen()
    assert "Clinic Row" in r.screen() and "Block Street" in r.screen()
    assert "No fare" in r.screen() and "CLINIC ROW" in r.screen()
    sim = r.manager.sim
    tick = r.game.clock.now_utc().timestamp()
    bell = 90 * (int(tick) // 90 + 1)
    hold(r.game, bell)
    r.advance()
    assert display.body["rows"][0]["cells"][1].startswith("Held ")
    assert not display.body["rows"][1]["cells"][1].startswith("Held ")
    r.go("escape")
    assert not r.avatar.walking and r.actor.position == (8, 5)
    r.go("e")
    r.go("down")
    assert "BLOCK STREET" in r.screen()
    r.go("enter")
    assert r.avatar.walking
    for _ in range(220):
        if not r.avatar.walking:
            break
        r.advance()
    assert not r.avatar.travel and not r.avatar.walking
    assert display.body['focus']['id'] == 'to-terraces-blocks'
    r.go("e")
    ticket = r.avatar.travel
    assert ticket and ticket.exit.id == "to-terraces-blocks"
    assert [s["gate"] for s in display.body["timetable"]] == ["3", "2"]
    assert display.body["timetable"][1]["held"]
    for index, (tag, text) in enumerate(content_tree.looks[HUB].services[ticket.exit.id].notices):
        r.go(",")
        r.advance()  # Beyond the door's 100 ms redraw interval.
        panel = r.screen()
        assert tag in panel
        paper = " ".join(line.split("░")[1] for line in panel.splitlines() if line.count("░") >= 2)
        assert " ".join(text.split()) in " ".join(paper.split())
        assert "Esc/B cancels" in panel and "BOARDING" in panel and "@" in panel
        assert r.avatar.travel is ticket and display.platform_page == index + 1
        assert sim.departures.deadlines[HUB, 'to-clinics'][0] == bell + 30
    r.go(",")
    assert not display.platform_page
    r.go(",")
    r.go("b")
    assert not r.avatar.travel and not display.platform_page
    assert "notices" not in display.body


@pytest.mark.parametrize("size", [(80, 24), (120, 36), (132, 50)])
def test_help_on_the_platform_and_in_the_car(content_tree: ContentTree, size: tuple[int, int]) -> None:
    r = Reader(content_tree, HUB, (24, 14), size=size)
    r.go("e")
    trip = r.avatar.travel
    assert trip is not None
    r.go("?")
    cover = r.screen()
    assert "next notice" in cover and "work and journal" in cover and "your abilities" in cover
    for later in ("your record", "city map", "kit and supplies", "Esc/B cancels"):
        assert later not in cover
    assert "Esc/B back to queue" in cover and "Clinic Row in " in cover
    r.go("pgdn")
    hold(r.game, trip.departure)
    r.advance()
    page = r.screen()
    assert "AT THE NEXT STOP" in page and "Close this page" in page
    assert "Clinic Row held " in page and "Esc/B back to queue" in page
    r.go("escape")
    r.advance()
    assert r.avatar.travel is trip and r.display.local is None
    assert "Esc/B cancels boarding" in r.screen()
    r.go("?")
    r.go("pgdn")
    assert r.display.local_page == 1
    clock = r.game.clock
    clock.advance(ceil((trip.departure - clock.now_utc().timestamp()) * TICK_HZ))
    r.advance()
    assert trip.departed and "ride" in r.display.body
    assert r.display.local is None and "IN TRANSIT" in r.screen()
    r.go("ctrl-p")
    r.advance()
    assert "Clinic Row in " in r.screen() and "Esc/B back" in r.screen()
    r.go("escape")
    r.advance()
    assert r.avatar.travel is trip and r.display.local is None
    assert "IN TRANSIT" in r.screen()


@pytest.mark.parametrize("cancel", [True, False])
def test_the_notice_yields_to_the_bell_or_a_step(content_tree: ContentTree, cancel: bool) -> None:
    r = Reader(content_tree, HUB, (24, 14))
    r.go("e")
    r.go(",")
    assert r.display.platform_page and "notice with the corners folded" in r.screen()
    if cancel:
        r.go("down")
        assert not r.avatar.travel and r.display.kind == "zone"
    else:
        now = r.game.clock.now_utc().timestamp()
        r.game.clock.advance(ceil((r.avatar.travel.departure - now) * TICK_HZ))
        r.advance()
        assert r.avatar.travel.departed and "ride" in r.display.body
    assert r.display.platform_page == 0 and "notices" not in r.display.body


@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
def test_two_dials_use_their_own_departures(content_tree: ContentTree, size: tuple[int, int]) -> None:
    r = Reader(content_tree, HUB, (38, 6), size=size)
    now = r.game.clock.now_utc().timestamp()
    bell = 90 * (int(now) // 90 + 1)
    hold(r.game, bell)
    r.advance()
    current = r.game.clock.now_utc().timestamp()
    first = f"HOLD {ceil(bell + 30 - current)}s"
    second = f"{ceil(bell - current)}s"
    assert r.display.body["street"]["scene"] == "scene-dispatcher"
    rows = r.screen().splitlines()
    width = size[0] - 25  # Keep the second appearance, in the sidebar, out of this check.
    assert any(first in row[:width//2] and second in row[width//2:width] for row in rows[:13])


def test_5_6_in_the_car_changes_at_the_bell_and_on_a_drop(content_tree: ContentTree) -> None:
    game = HeadlessServer(content_tree, character_state={})
    sim = game.core.characters.sim
    accounts = [{"user_id": i, "handle": f"Handle{i}", "node_name": "test"} for i in range(1, 4)]
    callers = []
    for account, name in zip(accounts, ('Loam', 'Pane', 'Pearl')):
        c = game.connect(account)
        create(game, c, name=name)
        callers.append(c)
    a, b, separate = callers
    for rider, tile in zip(callers, [(24, 14), (24, 15), (39, 14)]):
        place(game, rider, HUB, tile)
        act(game, rider, Frame('key', {'k': 'e', 't': 0}))
    av, bv, cv = [sim.avatars[c.session.user_id] for c in callers]
    assert av.travel and bv.travel and cv.travel
    bell = av.travel.departure
    assert bell == bv.travel.departure == cv.travel.departure
    assert av.travel.exit.id == bv.travel.exit.id != cv.travel.exit.id
    assert not sim.tram_cars(game.clock.now_utc().timestamp())
    now = game.clock.now_utc().timestamp()
    game.clock.advance(round((bell - now) * TICK_HZ))
    game.step()

    def company(rider: FakeClient) -> list[dict[str, Any]]:
        return sim.overlays[rider.session.id][1]['ride'].get('companions', [])

    assert company(a) == [{'name': 'Pane', 'marked': False}]
    assert company(b) == [{'name': 'Loam', 'marked': False}]
    assert not company(separate)
    assert av.actor.zone is None and bv.actor.zone is None
    game.core.sessions.disconnect(b.session)
    game.step(2)
    assert not company(a)
    again = game.connect(accounts[1])
    game.step(2)
    assert company(again) == [{'name': 'Loam', 'marked': False}]
    assert company(a) == [{'name': 'Pane', 'marked': False}]
    game.clock.advance(round((av.travel.arrival - game.clock.now_utc().timestamp()) * TICK_HZ))
    game.step()
    assert av.actor.zone == sim.avatars[again.session.user_id].actor.zone == 'vatside-clinics'
    assert cv.actor.zone == 'terraces-blocks'
    assert not sim.tram_cars(game.clock.now_utc().timestamp())


def test_carriage_shares_no_private_rider_or_hunt(content_tree: ContentTree) -> None:
    a = Actor("a", "Loam", "Handle")
    b = Actor("b", "Pane", "Other handle", marked=True, target="a")
    car = [a, b]
    assert companions(content_tree, a, car) == [{'name': 'Pane', 'marked': True}]
    assert not companions(content_tree, Actor("c", "Away"), car)
    for reason in [{'private_owner': 'private'}, {'mission_roster': ['x']}]:
        b.behaviour = reason
        assert not companions(content_tree, a, car)
        assert not companions(content_tree, b, car)


@pytest.mark.parametrize('size', [(80, 24), (120, 36), (132, 50)])
def test_other_riders_take_a_seat_and_leave_the_clock_clear(content_tree: ContentTree,
                                                            size: tuple[int, int]) -> None:
    ex = next(e for e in content_tree.zones[HUB].meta.exits if e.id == 'to-clinics')
    trip = schedule(ex, 87.5)
    trip.departed = True
    layout = compute(*size)
    terminal = FakeTerminal(*size)
    paint = Paint(Palette({}, '16'))
    paint.pictures = Pictures('16', content_tree.pictures)
    body = carriage(content_tree, HUB, trip, 95, False)
    previous = None
    single = None
    for count in (0, 1, 8, 0):
        riders = [{'name': '\x1b[2J銀の靴', 'marked': True}]
        riders += [{'name': '旅'*8, 'marked': False} for _ in range(7)]
        body['ride']['companions'] = riders[:count]
        buf = CellBuffer(*size)
        render(buf, layout, paint, 'text', body, [], body['hint'], 95)
        terminal.write(buf.diff(previous))
        text = buf.screen_text()
        assert terminal.screen_text() == text
        assert '5 s' in text and body['ride']['line'] in text and body['ride']['address'] in text
        if count:
            assert 'IN THE CAR' in text and '! 銀の靴' in text and '[2J' not in text
            assert ('more' in text) == (count == 8)
            # Check the bench as well as the heading.
            assert buf.cells[2:] != single.cells[2:]
        elif single:
            assert 'IN THE CAR' not in text and buf.cells == single.cells
        else:
            single = buf
        previous = buf


@pytest.mark.parametrize("size", [(72, 6), (90, 10), (94, 11), (110, 12)])
def test_only_the_glass_moves_even_with_a_cropped_car(
        content_tree: ContentTree, size: tuple[int, int]) -> None:
    w, h = size
    paint = Paint(Palette({}, "256"))
    paint.pictures = Pictures("256", content_tree.pictures)
    rim = content_tree.pictures['tram-car']
    mask = rim.small if h == 6 else rim.rows
    holes = [i for i in range(len(mask) // 2) if '@' in mask[i*2]]
    assert len(holes) == (3 if h == 6 else 7)
    for i in holes:
        assert [x == '@' for x in mask[i*2]] == [x == '@' for x in mask[i*2+1]]
    area = Rect(2, 1, w, h)
    shell = CellBuffer(w + 4, h + 2)
    paint.pictures.draw(shell, 'tram-car', area)
    old = shell
    for pan in [0, 60, 100]:
        buf = CellBuffer(w + 4, h + 2)
        buf.blit(shell, 0, 0, 0, 0, shell.width, shell.height)
        windows(buf, paint, 'tram-car', area, False, 'passing-bowls', pan)
        changed = 0
        for y, row in enumerate(buf.cells):
            for x, cell in enumerate(row):
                if cell == old.cells[y][x]:
                    continue
                assert area.x <= x < area.right and area.y <= y < area.bottom
                sx = x - area.x + (len(mask[0]) - w) // 2
                sy = y - area.y + (len(mask) // 2 - h) // 2
                assert mask[2*sy][sx] == '@'
                changed += 1
        assert changed > 15
        old = buf


def test_the_views_return_in_reverse_order_and_wait_for_the_real_bell(content_tree: ContentTree) -> None:
    for dest, views in [('vatside-clinics', ['shed', 'tunnel', 'linen']),
                        ('terraces-blocks', ['shed', 'bowls', 'blocks'])]:
        for start, end, order in [(HUB, dest, views), (dest, HUB, views[::-1])]:
            ex = next(e for e in content_tree.zones[start].meta.exits if e.target_zone == end)
            trip = schedule(ex, 89)
            held = DepartureHolds()
            assert held.hold((start, ex.id), 89, 90)
            held.apply((start, ex.id), trip)
            trip.departed = True
            assert trip.departure == 120
            shots = [carriage(content_tree, start, trip, t, False)['ride'] for t in range(120, 131)]
            assert [shots[i]['scenery'] for i in (0, 4, 7)] == ['passing-' + scene for scene in order]
            assert [s['pan'] for s in shots] == [0, 30, 60, 90, 20, 50, 80, 10, 40, 70, 100]


def test_an_outside_view_cannot_print_a_sign_or_be_missing(content_tree: ContentTree) -> None:
    look = content_tree.looks[HUB]
    services = dict(look.services)
    services['to-clinics'] = replace(services['to-clinics'], scenery=(
        'passing-absent', 'passing-shed', 'passing-sign'))
    bad = replace(content_tree.pictures['passing-shed'], id='passing-sign',
                  lettering=((0, 0, 'PLACE', '.', '.'),))
    tree = replace(content_tree, looks={**content_tree.looks, HUB: replace(look, services=services)},
                   pictures={**content_tree.pictures, bad.id: bad})
    errors: list[str] = []
    validate_places(tree, lambda _, __, message: errors.append(message))
    assert sum('unlettered strips' in message for message in errors) == 2


@pytest.mark.parametrize("size", [(80, 24), (80, 50), (94, 29), (120, 36), (132, 50)])
def test_concourse_flaps_call_a_held_car_separately(content_tree: ContentTree, size: tuple[int, int]) -> None:
    r = Reader(content_tree, HUB, (18, 27), size=size, residents=True)
    clock = r.game.clock
    now = clock.now_utc().timestamp()
    bell = 90 * (int(now) // 90 + 2)
    clock.advance(round((bell - 20 - now) * TICK_HZ))
    r.advance()
    roof = '\n'.join(row[:size[0]-25] for row in r.screen().splitlines()[:9])
    assert '2 CLINIC ROW' in roof and '3 BLOCK STREET' in roof
    hold(r.game, bell)
    clock.advance(10 * TICK_HZ)
    r.advance()
    roof = '\n'.join(row[:size[0]-25] for row in r.screen().splitlines()[:9])
    assert '2 HELD' in roof and '3 LAST CALL' in roof
    assert '2 LAST CALL' not in roof and '3 HELD' not in roof


def test_a_second_can_tick_under_enter_but_a_new_hold_changes_the_terms(content_tree: ContentTree) -> None:
    from karst41.server.protocol import Frame
    from karst41.server.sessions import choice_state

    r = Reader(content_tree, HUB, (8, 5))
    r.go("e")

    def selection() -> str:
        assert r.display.body.get("tickets")
        state = choice_state(Frame("view", {"kind": "menu", "body": r.display.body}))
        assert state
        return state

    old, rev = selection(), r.display.revision
    for _ in range(TICK_HZ + 1):
        r.advance()
    assert r.display.revision > rev and old == selection()
    now = r.game.clock.now_utc().timestamp()
    hold(r.game, 90 * (int(now) // 90 + 1))
    r.advance()
    assert old != selection()
