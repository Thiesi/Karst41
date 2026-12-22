"""Game §§5.5, 8 and 13.4. A canopy, a counter and a form in duplicate."""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.places import public_tiles
from karst41.content.validate import validate
from karst41.server.views.looks import masked
from tests.character_helpers import place
from tests.world.test_on_foot import Reader


ROW = 'vatside-clinics'


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2]/'src/karst41/content')


def test_arch_5_5_5_print_only_the_public_outline_of_the_shop(city: ContentTree) -> None:
    zone = city.zones[ROW]
    chart = public_tiles(zone)
    # Room peers, contents, hazards and locks cannot affect the street
    # illustration. Only the viewer learning what's inside lifts it.
    def roofs(known: set[tuple[int, int]]) -> set[str]:
        look = masked(city, zone, known, set(), viewport=(0, 0, zone.width, zone.height))
        assert look
        return {key for _, _, key in look.get('canopies', [])}

    all_three = {'clinic-surgery', 'clinic-bottles', 'clinic-members'}
    assert roofs(chart) == all_three
    for at, key in [((39, 6), 'clinic-bottles'), ((9, 10), 'clinic-surgery'), ((69, 8), 'clinic-members')]:
        assert at not in chart
        assert roofs(chart | {at}) == all_three - {key}
    # A sign never licences an illustration adrift on the street.
    original = city.looks[ROW]
    for xy in [(4, 6), (5, 9), (57, 14)]:
        bad = replace(original, canopies=((*xy, 'clinic-surgery'),))
        assert any('public outline' in p.message
                   for p in validate(replace(city, looks={**city.looks, ROW: bad})))


def test_only_the_shared_public_door_can_carry_a_block_front(city: ContentTree) -> None:
    name = 'terraces-blocks'
    zone = city.zones[name]
    look = city.looks[name]
    public = public_tiles(zone)
    outside = masked(city, zone, public, set(), viewport=(0, 0, zone.width, zone.height))
    assert outside and outside['canopies'] == [list(v) for v in look.canopies]
    assert len(look.canopies) == 5
    for x, y, image in look.canopies:
        assert (x, y) not in public
        first = masked(city, zone, public | {(x, y)}, set(), viewport=(0, 0, zone.width, zone.height))
        assert first and first['canopies'] == [list(v) for v in look.canopies if v[2] != image]
    # The drawing is no licence to expose an apartment, an interior
    # threshold or another route with a secret destination.
    def refused(tree: ContentTree) -> bool:
        return any('public outline' in p.message for p in validate(tree))

    assert refused(replace(city, looks={**city.looks, name: replace(look, entrances={})}))
    first_door, *others = zone.meta.exits
    for door in (replace(first_door, hidden=True), replace(first_door, tile=(10, 22))):
        meta = replace(zone.meta, exits=(door, *others))
        assert refused(replace(city, zones={**city.zones, name: replace(zone, meta=meta)}))


def arrive(city: ContentTree, at: tuple[int, int], size: tuple[int, int]) -> Reader:
    r = Reader(city, ROW, at, size, residents=True)
    r.player.progress.update(opening={'hints': [], 'done': True},
                             hints_seen=['shift-runs', 'read-back'])
    for _ in range(8):
        r.advance()
    return r


def press(r: Reader, key: str) -> str:
    r.go(key)
    for _ in range(7):
        r.advance()
    return r.screen()


def step_to(r: Reader, at: tuple[int, int]) -> None:
    place(r.game, r.client, ROW, at)
    for _ in range(4):
        r.advance()


def test_no_hidden_actor_or_door_state_is_painted_over_the_front(city: ContentTree) -> None:
    r = arrive(city, (3, 2), (120, 36))
    field = r.display.body
    zone = r.game.core.world.zones[ROW]
    assert len(field['looks']['canopies']) == 3
    assert not any(a.get('name') == 'Kasimir Vane' for a in field['nearby'])
    assert not any(o.get('id') == 'clinic-pharmacy' for o in field['objects'])
    # The two essential service doors refuse closure, so use the
    # member wing for an actual change on the far side of the street.
    assert not zone.set_door('clinic-door-47', False)
    assert zone.set_door('clinic-door-70', False)
    r.session.needs_full_view = True
    r.advance()
    assert field['looks']['canopies'] == r.display.body['looks']['canopies']
    assert zone.set_door('clinic-door-70', True)
    step_to(r, (50, 10))
    assert len(r.display.body['looks']['canopies']) == 2
    assert 'Pharmacy' in r.screen()
    step_to(r, (3, 2))
    assert [39, 6, 'clinic-bottles'] not in r.display.body['looks']['canopies']


@pytest.mark.parametrize('size', [(80, 24), (120, 36), (132, 50)])
def test_complaint_belongs_to_the_person_at_the_desk(city: ContentTree, size: tuple[int, int]) -> None:
    r = arrive(city, (17, 3), size)
    r.actor.health -= 30
    screen = press(r, 'e')
    assert all(t in screen for t in ['CONTESTED', 'Complaints clerk', 'use that patch', 'File a missing part'])
    copy = press(r, 'm')
    assert all(t in copy for t in ('carbon', 'MISSING', r.player.name, 'Q then J'))
    assert r.display.body['keepsake']['picture'] == 'scene-carbon'
    assert r.player.progress['told']['complaints'] == ['missing']
    assert 'second cup' in press(r, 't')
    press(r, 'escape')
    step_to(r, (44, 8))
    assert 'How long for a memory?' in press(r, 'e')
    assert 'I designed it.' in press(r, 'w')
    press(r, 'escape')
    r.actor.health = r.actor.health_max
    step_to(r, (17, 3))
    assert 'Still open' in press(r, 'e')
    press(r, 'escape')
    r.player.progress['last_decant'] = {'area': 'Block Street'}
    assert 'Another wristband' in press(r, 'e')
    assert 'same elbow' in press(r, 'l')
    another = arrive(city, (44, 8), size)
    assert 'How long for a memory?' not in press(another, 'e')


@pytest.mark.parametrize("size", [(80, 24), (96, 27), (132, 50)])
def test_two_cups_at_one_counter_keep_the_missing_memory_open(
        city: ContentTree, size: tuple[int, int]) -> None:
    r = arrive(city, (17, 3), size)
    before = r.player.chits_hand
    press(r, 'e')
    press(r, 'm')
    assert 'second cup' in press(r, 't')
    assert 'Stay for a second cup' not in r.screen()
    press(r, 'escape')
    place(r.game, r.client, "core-plaza", (30, 5))
    for _ in range(10):
        r.advance()
    for key in ('j', 'down', 'down', 'right'):
        press(r, key)
        for _ in range(12):
            r.advance()
    assert r.display.body['me']['cell'] == 'lat-core-c18'
    call = ' '.join(press(r, 'e').replace('║', ' ').split())
    assert 'Ask about the second cup' in call
    assert 'Wanted a name to go with a cup.' in call and 'Have you asked' not in call
    assert r.display.body['still']['picture'] == 'scene-sleeves'
    assert 'saucer' in press(r, 't')
    assert 'Ask about the second cup' not in r.screen()
    press(r, 'escape')
    press(r, 'j')
    for _ in range(16):
        r.advance()
    step_to(r, (17, 3))
    assert 'Stay for a second cup' in press(r, 'e')
    answer = press(r, 'c')
    assert 'saucer' in answer and 'Stay for a second cup' not in answer
    press(r, 'escape')
    assert 'Two saucers.' in press(r, 'e')
    assert set(r.player.progress['told']['complaints']) == {'missing', 'terrible', 'tea'}
    assert r.player.chits_hand == before
    other = arrive(city, (17, 3), size)
    fresh = press(other, 'e')
    assert not any(word in fresh for word in ('second cup', 'saucer', 'Stay for'))


def test_a_pharmacy_purchase_is_not_a_visit_to_surgery(city: ContentTree) -> None:
    r = arrive(city, (50, 10), (80, 24))
    assert r.display.body['street']['scene'] == 'scene-shelves'
    cash = r.player.chits_hand
    inventory = len(r.player.inventory)
    r.actor.health -= 30
    screen = press(r, 'e')
    assert all(t in screen for t in ['POCKET', 'Sablier Pharmacy', '1 for 40 chits', 'health +25'])
    assert 'surgery' not in screen.lower()
    press(r, 'enter')
    assert r.player.chits_hand == cash - 40
    assert len(r.player.inventory) == inventory + 1
    assert r.actor.health < r.actor.health_max
    press(r, 'escape')
    step_to(r, (44, 9))
    assert 'Kasimir Vane' in press(r, 'e')
