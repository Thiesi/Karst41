"""#318: the far-sign disclosure rule (technical lead, #316 7245032125).

A sign's text may be sent before its wall is seen only in a charted public
zone, only when every letter sits on a wall face that borders public ground,
and only as text: the wall behind it stays unknown. Each clause has its own
test, on a fixture street, then the shipped Row's arrival.
"""

from copy import deepcopy
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from karst41.content import schema as s
from karst41.content.loader import load_content
from karst41.content.place_validation import validate_places
from karst41.door.cells import CellBuffer
from karst41.door.palette import Palette
from karst41.door.present import zone as drawing
from karst41.door.present.paint import Paint
from karst41.layout import compute
from karst41.server.views.looks import far_signs
from karst41.server.views.zone_view import build, Perception
from karst41.server.world.actors import Actor
from karst41.server.world.zone import ZoneInstance

ROOT = Path(__file__).resolve().parents[2]
W, H = 120, 30
SIGNS = {
    'FAR SIGN': (10, 4),   # North face of the street, public ground below.
    'EDGE': (53, 4),       # Its last two letters border ground that isn't public.
    'PRIVATE': (28, 2),    # A wall inside the unreachable, uncharted back rooms.
    'WIDE': (100, 4),      # Public, but only inside a 132x50 viewport.
}


def grid() -> tuple[tuple[str, ...], ...]:
    def tile(x: int, y: int) -> str:
        if x in (0, W - 1) or y in (0, H - 1) or y == 4 or (y == 2 and 28 <= x <= 35):
            return 'wall'
        return 'floor'
    return tuple(tuple(tile(x, y) for x in range(W)) for y in range(H))


@pytest.fixture(scope='module')
def street():
    content = deepcopy(load_content(ROOT / 'src/karst41/content', ROOT / 'tests/fixtures/p6'))
    zone = content.zones['p6-fixture']
    content.zones[zone.id] = replace(zone, grid=grid(), meta=replace(
        zone.meta, sight_radius=3, exits=(), objects=(), pockets=(),
        public=(s.Region(1, 5, 55, H - 6), s.Region(90, 5, W - 91, H - 6))))
    content.looks[zone.id] = replace(content.looks[zone.id], regions=(), marks=(), glints=(),
        signs=tuple(s.LookSign(at, text, 'thing_exit') for text, at in SIGNS.items()))
    errors: list[str] = []
    validate_places(content, lambda kind, rid, message: errors.append(message))
    assert not errors
    return content


def view(content, width=80, height=24, position=(5, 8)):
    instance = ZoneInstance(content.zones['p6-fixture'], content.tiles, 7)
    caller = Actor('test:caller', 'Caller', handle='Caller', x=position[0], y=position[1])
    caller.zone = instance.id
    instance.actors[caller.id] = caller
    return build(caller, instance, Perception(), content, width, height, '12:00', False, 0)


def sent(body) -> set[str]:
    return {sign['text'] for sign in body['looks']['signs']}


def unknown(body, at) -> bool:
    vp = body['viewport']
    x, y = at[0] - vp['x'], at[1] - vp['y']
    chart = body.get('charted') or []
    return body['tiles'][y][x] < 0 and body['remembered'][y][x] < 0 and (not chart or chart[y][x] == -1)


def test_318_a_sign_on_a_public_wall_face_is_sent_before_its_wall_is_seen(street):
    body = view(street)
    assert 'FAR SIGN' in sent(body)
    # Text only: none of its wall cells is visible, remembered or charted.
    assert all(unknown(body, (10 + i, 4)) for i in range(len('FAR SIGN')))
    assert [{**sign, 'at': list(sign['at'])} for sign in body['looks']['signs'] if sign['text'] == 'FAR SIGN'] == [
        {'at': [10, 4], 'text': 'FAR SIGN', 'role': 'thing_exit'}]   # The sign record alone, nothing more.


def test_318_every_letter_must_border_public_ground(street):
    zone = street.zones['p6-fixture']
    eligible = {street.looks['p6-fixture'].signs[i].text for i in far_signs(street, zone, street.looks['p6-fixture'])}
    assert eligible == {'FAR SIGN', 'WIDE'}
    body = view(street)
    assert 'EDGE' not in sent(body)       # Two letters over ground outside the public region.
    assert 'PRIVATE' not in sent(body)    # A wall face that borders only private floor.


def test_318_only_in_a_charted_zone(street):
    content = deepcopy(street)
    zone = content.zones['p6-fixture']
    content.zones[zone.id] = replace(zone, meta=replace(zone.meta, charted=False, public=()))
    assert not far_signs(content, content.zones[zone.id], content.looks['p6-fixture'])
    assert not sent(view(content))


def test_318_a_hidden_exit_is_never_public_ground(street):
    content = deepcopy(street)
    zone = content.zones['p6-fixture']
    # Only the ground under the sign's last letter is public, and it is a
    # hidden exit: the rule must not count it (job guidance rule 5).
    content.zones[zone.id] = replace(zone, meta=replace(zone.meta, public=(s.Region(10, 5, 1, 1),),
        exits=(s.Exit('hidden', (10, 5), 'p6-fixture', (5, 8), 'door', hidden=True),)))
    look = replace(content.looks['p6-fixture'], signs=(s.LookSign((10, 4), 'X', 'thing_exit'),))
    assert not far_signs(content, content.zones[zone.id], look)
    content.zones[zone.id] = replace(zone, meta=replace(zone.meta, public=(s.Region(10, 5, 1, 1),)))
    assert far_signs(content, content.zones[zone.id], look) == {0}


def test_318_a_far_sign_is_sent_only_while_inside_the_viewport(street):
    narrow, wide = view(street, 80, 24), view(street, 132, 50)
    vx, vw = narrow['viewport']['x'], narrow['viewport']['w']
    assert vx + vw <= 100, narrow['viewport']                 # WIDE is off the 80x24 map,
    assert wide['viewport']['x'] + wide['viewport']['w'] >= 104, wide['viewport']  # and on the 132x50 one.
    assert 'WIDE' not in sent(narrow)
    assert 'WIDE' in sent(wide)


@pytest.mark.parametrize('tier', ['16', '256', 'truecolor'])
def test_318_the_door_draws_the_lettering_and_no_wall(street, tier):
    body = view(street)
    layout = compute(80, 24)
    buffer = CellBuffer(80, 24)
    paint = Paint(Palette(asdict(street.palette), tier))
    drawing.terrain(buffer, body, layout, paint, drawing.origin(body, layout))
    ox, oy = drawing.origin(body, layout)
    vp = body['viewport']
    row = ''.join(buffer.cells[oy + 4 - vp['y']][ox + x - vp['x']].glyph for x in range(8, 20))
    assert row == '  FAR SIGN  '   # The unknown wall either side stays blank, in every tier.


def test_318_shipped_row_arrival_shows_the_halo_sign_and_a_pointer():
    """The presentation lead's arrival frame (#316 7244902998): the Halo
    sign closes the view at 132x50, and a TIN HALO pointer is on screen at
    80x24. The street's walls are charted, so this holds with or without
    the far-sign rule."""
    content = load_content(ROOT / 'src/karst41/content')
    zone = content.zones['sodium-row']
    for (width, height), wanted in (((132, 50), 'TIN HALO'), ((80, 24), 'TIN HALO →')):
        instance = ZoneInstance(zone, content.tiles, 7)
        caller = Actor('test:caller', 'Caller', handle='Caller', x=zone.meta.spawn[0], y=zone.meta.spawn[1])
        caller.zone = instance.id
        instance.actors[caller.id] = caller
        body = build(caller, instance, Perception(), content, width, height, '12:00', False, 0)
        vp = body['viewport']
        shown = [entry for entry in body['looks']['signs'] + body['looks']['marks'] if entry['text'] == wanted
                 and vp['x'] <= entry['at'][0] and entry['at'][0] + len(wanted) <= vp['x'] + vp['w']
                 and vp['y'] <= entry['at'][1] < vp['y'] + vp['h']]
        assert shown, (width, height, vp)
