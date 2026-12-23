"""On foot. Design §5.2 still owns every step. Architecture §5.4 owns the route."""

from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.places import public_tiles, ground_only_tiles
from karst41.door.doorinfo import DoorInfo
from karst41.door.model import Display
from karst41.server.protocol import Frame
from karst41.server.views.zone_view import Perception
from karst41.server.world import on_foot
from karst41.server.world.registry import World
from tests.character_helpers import create, place
from tests.presentation.mechanics import character_game


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).resolve().parents[2] / "src/karst41/content")


def test_every_posted_sign_has_a_route_from_the_street_without_omniscience(city: ContentTree) -> None:
    world = World(city, {z: i for i, z in enumerate(sorted(city.zones))})
    blocked = []
    signs = 0
    for name, look in city.looks.items():
        if not look.ways:
            continue
        zone = world.zones[name]
        public = public_tiles(zone.template)
        perception = Perception(public=public, ground_only=ground_only_tiles(zone.template, city.tiles, public))
        # The first entrance, a disclosed street, not the invisible city behind it.
        entry = next((ex.tile for ex in zone.template.meta.exits if ex.tile in public and not ex.hidden),
                     zone.template.meta.spawn)
        assert entry in public
        for x, y, label, _ in look.ways:
            places = ((x, y),) if label in look.counters else look.landings.get(label, ())
            walk = on_foot.Walk(name, entry, 100, label, ((x, y),), False, landings=places)
            signs += 1
            if on_foot.at_goal(walk):
                continue
            steps = on_foot.path(zone, perception, walk, set())
            if not steps:
                blocked.append((name, label))
                continue
            if walk.landings:
                assert steps[-1][0] in walk.landings
            else:
                assert on_foot.distance(steps[-1][0], (x, y)) == 1
            assert all(p in public for p, _ in steps)
            assert all(p not in {e.tile for e in zone.template.meta.exits} for p, _ in steps)
    assert signs >= 63 and not blocked, blocked


class Reader:
    def __init__(self, city: ContentTree, zone: str = 'core-plaza', start: tuple[int, int] = (47, 21),
                 size: tuple[int, int] = (80, 24), errand: bool = False, residents: bool = False) -> None:
        self.game, self.client = character_game(city, *size, isolate_npcs=not residents)
        self.session = self.client.session
        self.manager = self.game.core.characters
        self.avatar = self.manager.sim.avatars[self.session.user_id]
        self.actor = self.avatar.actor
        self.player = self.manager.players[self.session.player_id]
        if errand:
            self.player.progress['errand'] = True
        self.display = Display(DoorInfo(Path('.'), Path('.'), self.session.door_info,
                                       *size, "256", 600), 'walk', presentation=True)
        place(self.game, self.client, zone, start)
        self.pump()
        self.display.prompt = self.display.key_prompt = None

    def now(self) -> float:
        return self.game.clock.now_tick() / 10

    def pump(self) -> None:
        for frame in self.game.frames_for(self.client):
            for response in self.display.receive(frame, self.now()):
                self.client.send(response)
        self.client.send(Frame("ack", {"rev": self.display.revision}))

    def advance(self, keys: tuple[str, ...] = ()) -> None:
        for key in keys:
            for frame in self.display.key(key, self.now()):
                self.client.send(frame)
        self.game.step()
        self.game.commit_characters()
        self.game.commit_commerce()
        self.pump()

    def screen(self) -> str:
        self.display.render(self.now() + .2)
        return self.display.previous.screen_text()

    def go(self, key: str) -> None:
        self.advance((key,))


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_menu_through_the_real_door_then_walk_then_take_the_stairs(city: ContentTree,
                                                                  size: tuple[int, int]) -> None:
    reader = Reader(city, size=size)
    reader.go('m')
    assert reader.display.kind == 'menu'
    reader.go('w')
    assert 'ON FOOT' in reader.screen()
    assert reader.display.body['rows'][0]['cells'][0] == 'Sodium Row'
    reader.go('enter')
    assert reader.avatar.walking
    reader.advance()
    assert 'Esc stops' in reader.screen() and '> run' in reader.screen()
    assert reader.display.body['walking']['trail']
    previous = reader.actor.position
    deadline = reader.actor.cooldowns["move"]
    for _ in range(80):
        reader.advance()
        if reader.actor.position != previous:
            assert reader.game.clock.now_tick() >= deadline
            assert on_foot.distance(reader.actor.position, previous) == 1
            previous = reader.actor.position
            deadline = reader.actor.cooldowns["move"]
        if not reader.avatar.walking:
            break
    assert reader.actor.zone == 'core-plaza'
    assert on_foot.distance(reader.actor.position, (62, 37)) == 1
    assert reader.display.body['focus']['label'] == 'Sodium Row'
    assert not reader.avatar.travel and not reader.avatar.walking
    reader.go('e')
    assert reader.actor.zone == 'sodium-row' or reader.avatar.travel


def test_job_mark_goes_round_the_block_and_stops_before_the_hatch(city: ContentTree) -> None:
    reader = Reader(city, 'terraces-blocks', (45, 3))
    street = reader.manager.sim
    # Public mark as on the issued job. No fixture path is supplied.
    def objective(session: Any, body: dict[str, Any]) -> None:
        body['objective'] = {'next_action': 'Check the parcel hatch', 'marks': [[72, 24]]}
    street.crew_view = objective
    reader.session.needs_full_view = True
    reader.advance()
    reader.go('.')
    assert reader.avatar.walking and reader.avatar.walking.following
    for _ in range(200):
        reader.advance()
        if not reader.avatar.walking:
            break
    assert reader.actor.zone == 'terraces-blocks'
    assert on_foot.distance(reader.actor.position, (72, 24)) == 1
    assert reader.actor.position[1] == 25
    assert not reader.avatar.travel


@pytest.mark.parametrize("map_id", ["arrows", "vi"])
@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
def test_3_1_5_2_change_pace_only_on_the_current_walk(
    city: ContentTree, map_id: str, size: tuple[int, int],
) -> None:
    r = Reader(city, start=(50, 21), size=size, errand=True)
    r.session.keymap_id = r.display.selected_keymap = map_id
    here, full = r.actor.position, r.actor.stamina
    r.go(">")
    assert r.actor.position == here and not r.avatar.walking
    r.go(".")
    assert r.avatar.walking and not r.avatar.walking.running
    assert "> run (uses stamina)" in r.screen()
    r.go(">")
    assert r.actor.last_sprint_tick == r.game.clock.now_tick()
    assert r.actor.cooldowns["move"] == r.actor.last_sprint_tick + 1
    assert r.actor.stamina == full - 2
    r.advance()
    assert r.actor.stamina == full - 4
    page = r.screen()  # Allow the door's 10 Hz paint interval.
    assert "Running / " in page and "> walk   Esc stops" in page
    r.go(">")
    assert r.actor.stamina == full - 3
    assert r.actor.cooldowns["move"] == r.game.clock.now_tick() + 2
    assert not r.avatar.walking.running
    r.go("escape")
    assert not r.avatar.walking
    r.go(".")
    assert r.avatar.walking and not r.avatar.walking.running


def test_3_1_5_2_tiring_drops_to_a_walk_and_never_uses_the_door(city: ContentTree) -> None:
    r = Reader(city, errand=True)
    r.advance((".", ">"))
    assert r.avatar.walking and r.avatar.walking.running
    r.actor.stamina = 2
    r.advance()
    assert r.actor.stamina == 0
    now = r.game.clock.now_tick()
    # The first diagonal is through the Plaza fountain. Even a sprint
    # here costs two ticks. The second step is back on dry stone.
    assert r.actor.position == (48, 22)
    assert r.actor.cooldowns["move"] == now + 2
    r.advance()
    assert r.actor.position == (48, 22) and r.actor.stamina == 1
    r.advance()
    assert not r.avatar.walking.running and r.actor.stamina == 2
    assert r.actor.position == (49, 23)
    assert r.actor.cooldowns["move"] == now + 4
    for _ in range(90):
        r.advance()
        if not r.avatar.walking:
            break
    assert r.actor.last_sprint_tick == now
    assert not r.avatar.walking and r.actor.zone == 'core-plaza'
    assert r.display.body['focus']['label'] == 'Sodium Row'
    assert not r.avatar.travel


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_5_2_one_more_step_before_the_stair(city: ContentTree, size: tuple[int, int]) -> None:
    r = Reader(city, errand=True, size=size)
    r.go('.')
    for _ in range(70):
        walk = r.avatar.walking
        assert walk and 'walking' in r.display.body
        if walk.steps:
            count = len(walk.steps)
            assert r.display.body['walking']['steps'] == count
            if count == 1:
                break
        r.advance()
    else:
        pytest.fail('walk skipped the last approach')
    # Wait out the paint interval, with the last step still on cooldown.
    assert '1 step ' in r.screen()
    here = r.actor.position
    r.go('e')
    assert not r.avatar.walking and r.actor.position == here
    assert 'You stop. Nothing within reach yet.' in r.screen()
    assert r.actor.zone == 'core-plaza'
    r.go('.')
    for _ in range(4):
        r.advance()
    assert r.actor.zone == 'core-plaza'
    assert 'walking' not in r.display.body
    assert 'E go to Sodium Row' in r.screen()
    r.go('e')
    assert r.actor.zone == 'sodium-row'


@pytest.mark.parametrize('running', [False, True])
@pytest.mark.parametrize("interrupt", ["escape", ".", "?", "ctrl-p", "ctrl-x", "=", "i", "hit", "disconnect"])
def test_walking_yields_before_another_step(city: ContentTree, interrupt: str, running: bool) -> None:
    r = Reader(city, errand=True)
    r.go('.')
    assert r.avatar.walking
    r.advance(('>',) if running else ())
    assert r.actor.position != (47, 21)
    assert r.avatar.walking.running == running
    here = r.actor.position
    if interrupt == "hit":
        r.actor.health -= 1
    elif interrupt == "disconnect":
        r.game.core.sessions.disconnect(r.session)
    else:
        r.go(interrupt)
    r.game.step(6)
    assert r.actor.position == here
    assert r.avatar.walking is None


def test_disclosure_and_corner_checks_are_independent_of_live_geometry(city: ContentTree) -> None:
    zone = World(city, {z: i for i, z in enumerate(sorted(city.zones))}).zones['core-plaza']
    a, b = (47, 21), (50, 24)
    walk = on_foot.Walk(zone.id, a, 95, 'test', (b,), True)
    p = Perception(public={a, (48, 22), (49, 23), b})
    assert not on_foot.path(zone, p, walk, set())
    p.public.update(((48, 21), (47, 22), (49, 22), (48, 23)))
    assert on_foot.path(zone, p, walk, set()) == (((48, 22), 'down_right'), ((49, 23), 'down_right'))
    assert not on_foot.path(zone, p, walk, {(48, 21), (47, 22)})
    # A withheld tile may have any geometry. Planning does not probe it.
    zone.geometry[(48, 22)] = 'wall'
    assert on_foot.path(zone, p, walk, set())
    p.remembered[zone.id] = {(48, 22): 'wall'}
    assert not on_foot.path(zone, p, walk, set())


def test_the_card_names_both_rows_at_the_clinic_stairs(city: ContentTree) -> None:
    start = next(e.target_tile for e in city.zones['vatside-clinics'].meta.exits
                 if e.target_zone == 'core-plaza' and e.kind == 'street')
    r = Reader(city, start=start, errand=True, residents=True)
    r.player.progress.update(opening={'hints': [], 'done': True},
                             hints_seen=['shift-runs', 'read-back'])
    for _ in range(10):
        r.advance()
    hint = r.screen().splitlines()[r.display.layout.hint.y]
    assert all(part in hint for part in ('Sodium Row', 'NEON STAIR', 'E go to Clinic Row', '? help'))


def test_walk_from_the_ward_to_vesper_with_the_live_crowd_and_both_first_visit_tips(city: ContentTree) -> None:
    start = city.zones['vatside-wake-hall'].meta.exits[0].target_tile
    r = Reader(city, 'vatside-clinics', start, errand=True, residents=True)
    r.player.progress['opening'] = {'hints': [], 'done': True}
    for stop in ('Meridian Plaza', 'Sodium Row', 'The Tin Halo', 'Vesper'):
        before = r.actor.zone
        r.go('.')
        assert r.avatar.walking
        for _ in range(310):
            r.advance()
            if not r.avatar.walking:
                break
        assert r.actor.zone == before and not r.avatar.travel
        assert not r.avatar.walking and r.display.body['focus']['label'] == stop
        r.go('e')
        for _ in range(100):
            if not r.avatar.travel:
                break
            r.advance()
    assert set(r.player.progress['hints_seen']) >= {'shift-runs', 'read-back'}
    assert any(line.get('speaker') == 'Vesper' for line in r.display.logs)


@pytest.mark.parametrize("mark", [True, False])
@pytest.mark.parametrize("start", [(24, 7), (31, 14)])
def test_5_4_approach_the_owner_from_either_end_of_the_bar(
        city: ContentTree, mark: bool, start: tuple[int, int]) -> None:
    r = Reader(city, 'sodium-tin-halo', start, errand=mark, residents=True)
    for _ in range(10):
        r.advance()
    for key in (('.',) if mark else ('m', 'w', 'enter')):
        r.go(key)
    assert r.avatar.walking
    for _ in range(110):
        if not r.avatar.walking:
            break
        r.advance()
    assert r.actor.position in ((33, 10), (34, 10))
    assert r.display.body['focus']['label'] == 'Vesper'
    assert 'vesper' not in r.player.progress.get('met_talkers', ())
    r.go('e')
    for _ in range(5):
        r.advance()
    assert 'vesper' in r.player.progress['met_talkers']
    assert 'errand' not in r.player.progress


@pytest.mark.parametrize("keys", [(".",), ("m", "w", "enter")])
def test_5_4_share_the_counter_with_a_second_caller(city: ContentTree, keys: tuple[str, ...]) -> None:
    r = Reader(city, 'sodium-tin-halo', (8, 10), errand=True, residents=True)
    first = r.game.connect({'user_id': 2, 'handle': 'Queue', 'node_name': 'P2'})
    create(r.game, first, name='Queue', card='none')
    place(r.game, first, 'sodium-tin-halo', (34, 10))
    for _ in range(10):
        r.advance()
    worker = next(a for a in r.display.body["actors"] if (a["x"], a["y"]) == (33, 10))
    assert worker['class'] == 'service'
    for key in keys:
        r.go(key)
    assert r.avatar.walking
    for _ in range(110):
        if not r.avatar.walking:
            break
        r.advance()
    assert not r.avatar.walking
    assert r.actor.position in ((33, 9), (34, 9), (33, 11), (34, 11))
    assert r.manager.sim.avatars[first.session.user_id].actor.position == (34, 10)
    assert r.display.body['focus']['label'] == 'Vesper'
    assert 'vesper' not in r.player.progress.get('met_talkers', ())
    r.go("e")
    for _ in range(5):
        r.advance()
    assert 'vesper' in r.player.progress['met_talkers']


def test_5_4_no_overflow_from_hidden_or_unstaffed_positions(city: ContentTree) -> None:
    r = Reader(city, 'sodium-tin-halo', (8, 10))
    places = ((33, 10), (34, 10))
    walk = on_foot.Walk('sodium-tin-halo', (8, 10), 100, 'Desk', ((34, 10),), True, landings=places)
    desk = {"id": "person", "x": 33, "y": 10, "class": "service"}
    queue = {"id": "caller", "x": 34, "y": 10, "class": "caller"}
    body = {"actors": [desk, queue]}
    r.actor.visible = {(33, 10), (34, 11)}
    assert not on_foot.make_room(walk, r.actor, body, r.avatar.perception)
    r.actor.visible.add((34, 10))
    desk["class"] = "caller"
    assert not on_foot.make_room(walk, r.actor, body, r.avatar.perception)
    assert walk.landings == places
    desk["class"] = "service"
    assert on_foot.make_room(walk, r.actor, body, r.avatar.perception)
    assert walk.landings == ((34, 11),)


def test_same_input_batch_help_no_lost_stop_and_no_client_coordinates(city: ContentTree) -> None:
    r = Reader(city, errand=True)
    here = r.actor.position
    r.advance(('.', '?'))
    assert not r.avatar.walking and r.actor.position == here
    r.go("escape")
    r.client.send(Frame("intent", {"name": "walk_route", "args": {"x": 2, "y": 17, "zone": "core-precinct"}}))
    r.advance()
    assert r.avatar.walking.goals == ((62, 37),)
    # A hostile or a warning on the caller's own next view breaks the walk.
    assert on_foot.interrupted(dict(r.display.body, nearby=[{'relation': '!'}]))
    assert on_foot.interrupted(dict(r.display.body, hazards=[{}]))
    assert not on_foot.interrupted(dict(r.display.body, nearby=[{'relation': '~'}]))


def test_public_directory_arrives_at_the_service_with_a_live_crowd(city: ContentTree) -> None:
    """Every printed sign has a usable E (or J) at the end of a real walk.

    Exercise the last step, as well as geometry, with moving residents.
    """
    services = {
        "core-plaza": ("Sodium Row", "Block Street", "Public terminal (Plaza 4)", "Central Tram Hub",
                       "Kestrel bank", "Warden Precinct", "Ostrom Showroom", "Clinic Row", "Street photographer"),
        "core-precinct": ("Warden contract handler", "Warden Quartermaster", "Bounty desk",
                          "Sablier Clinic", "Meridian Plaza"),
        "core-tram-hub": ("Kestrel ticket office", "Clinic Row", "Block Street", "Sunny Achterberg",
                          "Noodle cook", "Public terminal (Hub west)", "Meridian Plaza"),
        "sodium-row": ("The Tin Halo", "Stage intercom", "Row card table", "Public terminal (Row 2)",
                       "Mira Solenne", "Old Works shutter", "Meridian Plaza", "Choir listener"),
        "sodium-tin-halo": ("Vesper", "Halo contract board", "Dolf", "Tin Halo hardware",
                            "Halo market board", "Ferrymen radio", "Sodium Row", "the notches"),
        "terraces-blocks": ("Stairwell C loan terminal", "Superintendent Rasa Ivey", "Corner grocer",
                            "Residence Lobby", "Meridian Plaza", "Central Tram Hub", "Vat Row",
                            ("Laundry hand", "Laundry press"), "Warden Constable Teo Marsh"),
        "terraces-lobby": ("Lobby concierge", "Mailbox quilt", "Public terminal (Lobby)", "Lobby lift",
                            "Block Street", "Woman with the pan"),
        "vatside-wake-hall": ("Gurney rail", "Dr. Ilse Vantongeren", "Recruiter cards"),
        "vatside-clinics": ("Meridian Plaza", "Sablier Clinic", "Sablier Pharmacy", "Central Tram Hub", "Vat Row",
                            "Wake Hall", "Complaints clerk", "Cold Chain Relay", "Public terminal (Clinic west)"),
        "vatside-vat-row": ("Block Street", "Vat technician", "Clinic intercom", "Test glass", "Clinic Row"),
    }
    r = Reader(city, residents=True)
    r.player.progress.update(opening={"hints": [], "done": True}, hints_seen=["shift-runs", "read-back"])
    assert services.keys() == {name for name, look in city.looks.items() if look.ways}
    for name in sorted(services):
        zone = city.zones[name]
        entry = next((ex.tile for ex in zone.meta.exits if ex.tile in public_tiles(zone) and not ex.hidden),
                     zone.meta.spawn)
        assert entry is not None
        for i, (sign, want) in enumerate(zip(city.looks[name].ways, services[name], strict=True)):
            x, y, label, _ = sign
            place(r.game, r.client, name, entry)
            r.advance()
            r.go("m")
            r.go("w")
            for _ in range(i):
                r.go("down")
            r.go("enter")
            for _ in range(400):
                if not r.avatar.walking:
                    break
                r.advance()
            assert r.actor.zone == name and not r.avatar.travel and not r.avatar.walking
            vendor = city.looks[name].counters.get(label)
            service = next(o.tile for o in zone.meta.objects if o.id == vendor) if vendor else (x, y)
            assert on_foot.distance(r.actor.position, service) <= 1, (name, label, r.actor.position)
            body = r.display.body
            found = {(body.get(key) or {}).get("label") for key in ("focus", "jack_focus")}
            assert found.intersection(want if isinstance(want, tuple) else (want,)), (name, label, found)


@pytest.mark.parametrize('outcome', ['room', 'wait', 'escape', 'hurt'])
def test_5_2_only_a_visible_neighbour_can_hold_a_walk_for_one_second(city: ContentTree, outcome: str) -> None:
    zone = 'vatside-clinics'
    r = Reader(city, zone, (12, 13))
    peer = r.game.connect({'user_id': 2, 'handle': 'Queue', 'node_name': 'P2'})
    create(r.game, peer, name='Queue', card='none')
    place(r.game, peer, zone, (12, 12))
    for _ in range(3):
        r.advance()
    for key in ('m', 'w', '9', 'enter'):
        r.go(key)
    r.advance()
    assert r.avatar.walking and r.avatar.walking.wait_until == r.game.clock.now_tick() + 10
    assert 'Waiting for room' in r.screen() and 'Esc stops' in r.screen()
    for _ in range(3):
        r.advance()
    assert r.actor.position == (12, 13) and r.display.body['walking']['waiting']
    if outcome == 'wait':
        for _ in range(7):
            r.advance()
        assert 'Still crowded' in r.screen()
    elif outcome == 'hurt':
        r.actor.health -= 1
        r.advance()
    elif outcome == 'escape':
        r.go('escape')
    place(r.game, peer, zone, (10, 13))
    for _ in range(40):
        r.advance()
    assert not r.avatar.walking
    if outcome == 'room':
        assert r.display.body['focus']['id'] == 'clinic-public-west'
    else:
        assert r.actor.position == (12, 13)


@pytest.mark.parametrize('x', [12, 47])
def test_the_clinic_door_itself_can_still_be_read(city: ContentTree, x: int) -> None:
    name = "vatside-clinics"
    r = Reader(city, name, (x, 13))
    focus = r.display.body["focus"]
    assert focus["verb"] == "read" and focus["label"] == "Clinic door"
    r.go("e")
    assert any("OPEN ALL HOURS" in entry.get('text', '') for entry in r.display.logs)
    assert r.game.core.world.zones[name].objects[focus['id']].open


def test_an_open_door_needs_sight_and_a_legal_path(city: ContentTree) -> None:
    r = Reader(city, "terraces-blocks", (71, 25))
    zone = r.game.core.world.zones["terraces-blocks"]
    shelf, door = (72, 23), (72, 24)
    walk = on_foot.Walk(zone.id, r.actor.position, r.actor.health, "Shelf", (shelf,), True)
    # From the jack, cutting the corner through a solid wall isn't allowed.
    # The only legal last step crosses visible hardware, then the open hatch.
    perception = r.avatar.perception
    assert not on_foot.path(zone, perception, walk, set())
    assert zone.set_door("stairwell-c-parcel-hatch", True)
    assert not on_foot.path(zone, perception, walk, set())  # Not yet on the caller's screen.
    def objective(session: Any, body: dict[str, Any]) -> None:
        body["objective"] = {"next_action": "Take the parcel", "marks": [list(shelf)]}
    r.manager.sim.crew_view = objective
    r.session.needs_full_view = True
    r.advance()
    assert r.display.body["street"]["scene"] == "scene-bolt"
    r.go(".")
    first = r.actor.position
    steps = []
    for _ in range(10):
        r.advance()
        if first != r.actor.position:
            first = r.actor.position
            steps.append(first)
        if not r.avatar.walking:
            break
    assert steps == [(72, 25), door]
    assert not r.avatar.walking and zone.objects["stairwell-c-parcel-hatch"].open


def test_a_shopper_can_leave_the_clinic_on_foot(city: ContentTree) -> None:
    r = Reader(city, "vatside-clinics", (11, 8), errand=True)
    r.go(".")
    assert r.avatar.walking
    for _ in range(250):
        if not r.avatar.walking:
            break
        r.advance()
    assert not r.avatar.travel and r.actor.zone == "vatside-clinics"
    assert r.display.body["focus"]["label"] == "Meridian Plaza"
