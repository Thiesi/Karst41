"""#316 batch 3a, item 2a: a mark on unseen ground shows the tile's static glyph.

The presentation lead's spec and the technical lead's ruling (#316
7427834469 and the clarification after it). At 132x50 the first job's hatch
mark on Block Street was a lone glyphless teal cell in the unseen field. Now
the server's mark carries the glyph the view draws for the thing at rest
(`[72, 24, "+"]`, the hatch's closed door), from static content only, and
`marks.draw` puts it only on a cell drawn blank. One tile is disclosed and
nothing around it; on seen ground the drawn glyph stays; live state (the door
open) never changes it; an unseen street exit shows `»`, never `·`.
"""

from copy import deepcopy
from dataclasses import asdict, replace

import pytest

from karst41.door import marks
from karst41.door.cells import CellBuffer
from karst41.door.model import Display
from karst41.door.palette import Palette
from karst41.door.present import zone as drawing
from karst41.door.present.paint import Paint
from karst41.door.views.zone import render_zone
from karst41.layout import compute
from karst41.server.guidance import static_glyph
from karst41.server.protocol import Frame, encode
from tests.character_helpers import create, place
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer
from tests.presentation.test_334_hint_and_marks import CONTENT

HATCH = (72, 24)
ARRIVAL = (45, 3)  # Block Street, from Meridian Plaza.
PLAZA_EXIT = (86, 37)  # Meridian Plaza's street exit to Block Street.


def job_body(zone, tile, size, before=None):
    """The first job's view at `tile` (#334's setup), after `before(game)`."""
    content = deepcopy(CONTENT)
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    game = HeadlessServer(content, character_state={})
    caller = game.connect(width=size[0], height=size[1])
    create(game, caller, archetype=0, card='none')
    owner, pid = game.core.contracts, caller.session.player_id
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, caller, 'sodium-tin-halo', (34, 9))
    proposal = owner.propose(pid, owner.offer('vesper-first-thing', pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    if before:
        before(game)
    place(game, caller, zone, tile)
    game.step(2)
    return deepcopy(game.core.characters.sim.views[caller.session.id].previous['body'])


def draw(body, size, renderer):
    layout = compute(*size)
    palette = Palette(asdict(CONTENT.palette), '256')
    buffer = CellBuffer(*size)
    if renderer == 'present':
        drawing.render(buffer, body, layout, Paint(palette))
        origin = drawing.origin(body, layout)
    else:
        render_zone(buffer, body, layout, palette)
        origin = (layout.viewport.x, layout.viewport.y)
    return buffer, origin, palette


def at(body, origin, tile):
    return origin[0] + tile[0] - body['viewport']['x'], origin[1] + tile[1] - body['viewport']['y']


def bare(body):
    plain = deepcopy(body)
    plain['objective']['marks'] = []
    return plain


@pytest.mark.parametrize('renderer', ['present', 'legacy'])
@pytest.mark.parametrize('size, tile', [((132, 50), ARRIVAL), ((80, 24), (60, 19))], ids=['132x50', '80x24'])
def test_a_mark_on_unseen_ground_draws_its_glyph_in_the_mark_style(renderer, size, tile):
    body = job_body('terraces-blocks', tile, size)
    assert body['objective']['marks'] == [[*HATCH, '+']]
    vp = body['viewport']
    assert body['tiles'][HATCH[1]-vp['y']][HATCH[0]-vp['x']] == -1  # Unseen, and in view.
    marked, origin, palette = draw(body, size, renderer)
    plain, _, _ = draw(bare(body), size, renderer)
    x, y = at(body, origin, HATCH)
    # The chart gives the presentation door only floor at this address.
    # No shape (including the static door) is known without the job.
    assert body['charted'][HATCH[1]-vp['y']][HATCH[0]-vp['x']] == -3
    assert plain.cells[y][x].glyph == ('·' if renderer == 'present' else ' ')
    mark = palette.style('objective_mark_fg', bg='objective_mark')
    assert marked.cells[y][x].glyph == '+' and marked.cells[y][x].style.bg == mark.bg
    assert marked.cells[y][x].style.fg == mark.fg
    # Only that tile: no unseen neighbour is drawn or styled.
    for nx, ny in ((x+dx, y+dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy):
        assert marked.cells[ny][nx] == plain.cells[ny][nx]


@pytest.mark.parametrize('presentation', [False, True], ids=['legacy', 'present'])
def test_a_glyph_only_capture_shows_it(info, presentation):
    size = (132, 50)
    body = job_body('terraces-blocks', ARRIVAL, size)
    display = Display(replace(info, width=size[0], height=size[1], color_depth='256'), presentation=presentation)
    display.receive(Frame('welcome', {'keymap': asdict(CONTENT.keymaps), 'palette': asdict(CONTENT.palette)}), 0)
    frame = Frame('view', {'rev': 1, 'kind': 'zone', 'body': body})
    encode(frame)
    display.receive(frame, 1)
    terminal = FakeTerminal(*size)
    terminal.write(display.render(1)[0])
    layout = compute(*size)
    origin = drawing.origin(body, layout) if presentation else (layout.viewport.x, layout.viewport.y)
    x, y = at(body, origin, HATCH)
    assert terminal.screen_text().split('\n')[y][x] == '+'


@pytest.mark.parametrize('renderer', ['present', 'legacy'])
def test_a_mark_on_seen_ground_keeps_the_drawn_glyph(renderer):
    body = job_body('terraces-blocks', (72, 25), (132, 50))  # Beside the hatch: seen.
    marked, origin, _ = draw(body, (132, 50), renderer)
    plain, _, _ = draw(bare(body), (132, 50), renderer)
    x, y = at(body, origin, HATCH)
    assert plain.cells[y][x].glyph != ' '
    assert marked.cells[y][x].glyph == plain.cells[y][x].glyph  # Legacy keeps its drawn `≡`, not the static `+`.


def test_live_state_never_changes_the_marks_glyph():
    def open_hatch(game):
        game.core.world.zones['terraces-blocks'].objects['stairwell-c-parcel-hatch'].open = True
    closed = job_body('terraces-blocks', ARRIVAL, (132, 50))
    opened = job_body('terraces-blocks', ARRIVAL, (132, 50), before=open_hatch)
    assert closed['objective']['marks'] == opened['objective']['marks'] == [[*HATCH, '+']]


def test_an_unseen_marked_street_exit_draws_its_way_out_not_the_ground():
    body = job_body('core-plaza', (86, 10), (132, 50))
    assert body['objective']['marks'] == [[*PLAZA_EXIT, '»']]
    for renderer in ('present', 'legacy'):
        marked, origin, _ = draw(body, (132, 50), renderer)
        x, y = at(body, origin, PLAZA_EXIT)
        assert marked.cells[y][x].glyph == '»'


def test_plain_floor_carries_no_glyph():
    """The mark never shows a ground character. (Hidden exits are never
    marked at all: #334's rule 5 tests in tests/server/test_334_guidance.py.)"""
    world = HeadlessServer(CONTENT, character_state={}).core.world
    zone = world.zones['terraces-blocks']
    floor = next((x, y) for y, row in enumerate(zone.template.grid) for x, tile in enumerate(row)
                 if tile == 'floor' and not any((x, y) == tuple(o.spec.tile) for o in zone.objects.values()))
    assert static_glyph(world, 'terraces-blocks', floor) is None
    assert marks.mark_glyphs({'objective': {'marks': [[*floor]]}}) == {}


# --- the static index (technical lead, #374): runtime objects never reach a mark ------

def runtime_object(game, zone_id, tile, kind, **params):
    from karst41.content.schema import ObjectSpec
    from karst41.server.world.zone import ObjectState
    key = f'runtime-{kind}'
    game.core.world.zones[zone_id].objects[key] = ObjectState(ObjectSpec(key, tile, kind, params=params))


def test_a_dropped_cache_on_a_marked_unseen_tile_keeps_the_marks_glyph():
    def drop(game):
        runtime_object(game, 'core-plaza', PLAZA_EXIT, 'cache', dropped_item=True, name='Dropped goods')
    body = job_body('core-plaza', (86, 10), (132, 50), before=drop)
    assert body['objective']['marks'] == [[*PLAZA_EXIT, '»']]


def test_a_runtime_object_on_a_marked_tile_never_changes_its_glyph():
    """A runtime terminal (as a drone's) is live state: the index reads only template and housing specs."""
    def terminal(game):
        runtime_object(game, 'core-plaza', PLAZA_EXIT, 'terminal')
    body = job_body('core-plaza', (86, 10), (132, 50), before=terminal)
    assert body['objective']['marks'] == [[*PLAZA_EXIT, '»']]


def test_the_index_is_rebuilt_when_the_template_is_replaced():
    from karst41.content.schema import ObjectSpec
    world = HeadlessServer(CONTENT, character_state={}).core.world
    zone = world.zones['core-plaza']
    assert static_glyph(world, 'core-plaza', PLAZA_EXIT) == '»'
    meta = replace(zone.template.meta, objects=(*zone.template.meta.objects,
                                                ObjectSpec('test-vendor', PLAZA_EXIT, 'vendor', params={'vendor': 'x'})))
    zone.template = replace(zone.template, meta=meta)  # As a housing install or a reload replaces it.
    assert static_glyph(world, 'core-plaza', PLAZA_EXIT) == '$'


# --- ground, not just blank (technical lead #374 7433270461, presentation lead 7431003861) ----
# The presentation renderer draws plain ground as its look's texture (always `·` at 16
# colours), so a marked way out read as a teal `·`. A mark shows the static glyph on any
# cell that shows ground, in both renderers and every tier; a person keeps their shape.

ROUTE_EXITS = {  # The first job's route out, with the caller close enough for 80x24.
    'plaza': ('core-plaza', ((86, 31), (85, 31), (87, 31), (86, 30)), (86, 37)),
    'row': ('sodium-row', ((6, 12), (7, 12), (6, 11), (8, 12)), (1, 12)),
}
_BODIES: dict = {}


def exit_body(name, size):
    if (name, size) not in _BODIES:
        zone, tiles, _ = ROUTE_EXITS[name]
        for tile in tiles:
            try:
                _BODIES[name, size] = job_body(zone, tile, size)
                break
            except ValueError:
                continue
    return deepcopy(_BODIES[name, size])


def draw_tier(body, size, renderer, tier):
    layout = compute(*size)
    palette = Palette(asdict(CONTENT.palette), tier)
    buffer = CellBuffer(*size)
    if renderer == 'present':
        drawing.render(buffer, body, layout, Paint(palette))
        origin = drawing.origin(body, layout)
    else:
        render_zone(buffer, body, layout, palette)
        origin = (layout.viewport.x, layout.viewport.y)
    return buffer, origin


@pytest.mark.parametrize('tier', ['16', '256', 'truecolor'])
@pytest.mark.parametrize('renderer', ['present', 'legacy'])
@pytest.mark.parametrize('size', [(80, 24), (132, 50)], ids=['80x24', '132x50'])
@pytest.mark.parametrize('name', ['plaza', 'row'])
def test_a_marked_way_out_shows_its_glyph_on_ground_in_every_tier(name, size, renderer, tier):
    exit_tile = ROUTE_EXITS[name][2]
    body = exit_body(name, size)
    assert body['objective']['marks'] == [[*exit_tile, '»']]
    buffer, origin = draw_tier(body, size, renderer, tier)
    x, y = at(body, origin, exit_tile)
    assert buffer.cells[y][x].glyph == '»'
    mark = Palette(asdict(CONTENT.palette), tier).style('objective_mark_fg', bg='objective_mark')
    assert buffer.cells[y][x].style.bg == mark.bg  # The mark itself, not an edge arrow.


@pytest.mark.parametrize('renderer', ['present', 'legacy'])
def test_a_person_on_a_marked_way_out_keeps_their_shape(renderer):
    size, exit_tile = (132, 50), ROUTE_EXITS['plaza'][2]
    body = exit_body('plaza', size)
    me = next(a for a in body['actors'] if a.get('role') == 'player_self')  # The job view has no crowd.
    body['actors'].append({**me, 'id': 'test-standing', 'role': 'npc_neutral', 'glyph_id': 'actor-npc',
                           'x': exit_tile[0], 'y': exit_tile[1]})
    marked, origin = draw_tier(body, size, renderer, '256')
    plain, _ = draw_tier(bare(body), size, renderer, '256')
    x, y = at(body, origin, exit_tile)
    assert plain.cells[y][x].glyph not in (' ', '»')
    assert marked.cells[y][x].glyph == plain.cells[y][x].glyph
