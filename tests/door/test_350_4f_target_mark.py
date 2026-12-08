"""#350 4f: the job's target marked in the Lattice.

The technical lead's rulings (#350 7369041608) on the engineer's proposal
(7369031013): the view carries `objective.target_mark = {core, room, item}`
for the first target the stage still needs, drawn in one path in
`render_lattice`, with no new panel rows; `cell` and `silt_data` targets are
out; the Halo plan is tested with a test contract. Binding (7313538804):
every map mark is a background fill, a black glyph on `objective_mark`, and
the tests assert that form at 16 colours.

The presentation lead's look calls (7369085052): (1) the target room's plan
border is filled, corners included, its name keeps today's style; (2) a node
view gets one `<glyph> <label>  marked` row after the ICE, inside the
whole-or-counted rule; (3) JOB's second row reads `<label>  marked` in place
of the cost, a field window first (guard a), and in the target room the cost
stays unless the marked item's row was counted away (guard b).
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from karst41.content.loader import load_content
from karst41.content.schema import StageTarget
from karst41.door.cells import CellBuffer
from karst41.door.model import Display
from karst41.door.palette import Palette
from karst41.door.views.lattice import MARKED, job_marked, render_lattice
from karst41.layout import compute
from karst41.server.contracts.engine import Progress
from karst41.server.protocol import Frame, encode
from tests.character_helpers import act, create, place
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
SIZES = [(80, 24), (132, 50)]
TIERS = [('16', 'default'), ('256', 'default'), ('truecolor', 'default'), ('16', 'deutan'), ('256', 'deutan')]
LEDGER = {'core': 'lat-civic-ledger', 'core_label': 'Civic Ledger', 'room': None, 'item': None}
RECORD = 'cold-chain-work-order-record'


def jack(sector: str, cell: str, contract: str | None = None, edit=None, at: str | None = None) -> SimpleNamespace:
    """Noor, jacked in from the Tin Halo's board and moved to `cell`, holding
    `contract`, at its stage `at` (the earlier stages taken as done)."""
    content = load_content(ROOT/'src/karst41/content')
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    if edit:
        edit(content)
    game = HeadlessServer(content, character_state={})
    caller = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'S350'})
    create(game, caller, archetype=0, card='none', name='Noor')
    pid = caller.session.player_id
    owner = game.core.contracts
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, caller, 'sodium-tin-halo', (10, 14))
    game.step(3)
    act(game, caller, Frame('key', {'k': 'j', 't': 0}))
    game.step(20)
    game.commit_commerce()
    lat = game.core.lattice
    presence = lat.presences[pid]
    presence.sector, presence.cell = sector, cell
    if contract:
        engine = owner.state.engine
        proposal = owner.propose(pid, engine.offer(engine.templates[contract], 'o-4f', owner.now()+3600), (pid,))
        owner.consent(proposal.id, pid)
        owner.start(proposal.id, pid)
        game.commit_commerce()
        if at:
            [(instance, _)] = list(owner.current_jobs(pid))
            instance.index = next(i for i, progress in enumerate(instance.stages) if progress.stage.id == at)
    game.frames_for(caller)
    return SimpleNamespace(content=content, game=game, caller=caller, lat=lat, presence=presence, owner=owner, pid=pid)


def enter(runner: SimpleNamespace, core: str) -> None:
    runner.lat.encounters.enter(runner.caller.session, core, risk=True)
    runner.game.step(3)
    runner.game.commit_commerce()


def view(runner: SimpleNamespace, room: str | None = None) -> dict[str, Any]:
    if room:
        runner.presence.room = room
    lat, presence = runner.lat, runner.presence
    return deepcopy(lat.encounters.view(runner.caller.session, presence, lat.view(runner.caller.session, presence))[1])


def stand(runner: SimpleNamespace, room: str) -> None:
    """Arrive in `room` the way a room move does: the engine's entered hook, then commit."""
    runner.presence.room = room
    runner.owner.entered(runner.presence)
    runner.game.step(1)
    runner.game.commit_commerce()


def unmarked(body: dict[str, Any]) -> dict[str, Any]:
    plain = deepcopy(body)
    plain['objective'].pop('target_mark', None)
    return plain


def draw(body: dict[str, Any], size: tuple[int, int], tier: str = '256', variant: str = 'default'):
    content = load_content(ROOT/'src/karst41/content') if not hasattr(draw, 'palette') else None
    if content is not None:
        draw.palette = asdict(content.palette)
    palette = Palette(draw.palette, tier, variant)
    layout = compute(*size)
    buffer = CellBuffer(*size)
    render_lattice(buffer, body, layout, palette)
    return buffer, layout, palette


def fill(palette: Palette):
    return palette.style('objective_mark_fg', bg='objective_mark')


def viewport_changes(a: CellBuffer, b: CellBuffer, layout) -> list[tuple[int, int]]:
    area = layout.viewport
    return [(x, y) for y in range(area.y, area.y+area.height) for x in range(area.x, area.x+area.width)
            if a.cells[y][x] != b.cells[y][x]]


def side_rows(buffer: CellBuffer, layout) -> list[str]:
    side = layout.side
    return [''.join(buffer.cells[y][x].glyph for x in range(side.x, side.x+side.width)).rstrip()
            for y in range(side.y, side.y+side.height)]


def word_cells(buffer: CellBuffer, y: int, x0: int, x1: int) -> list[tuple[int, int]]:
    """Where `marked` is written on row y between x0 and x1."""
    text = ''.join(buffer.cells[y][x].glyph for x in range(x0, x1))
    at = text.rfind(MARKED)
    assert at >= 0, text
    return [(x0+at+i, y) for i in range(len(MARKED))]


@pytest.fixture(scope='module')
def ledger():
    """vesper-local-hack held, in the district beside the Civic Ledger."""
    return jack('lat-core', 'lat-core-c13', 'vesper-local-hack')


@pytest.fixture(scope='module')
def cold_chain():
    """cold-chain-work-order held, inside the Cold Chain Relay at its entry."""
    runner = jack('lat-vatside', 'lat-vatside-c07', 'cold-chain-work-order', at='verify')
    district = view(runner)
    enter(runner, 'lat-relay-cold-chain')
    runner.district = district
    return runner


def halo_contract(content) -> None:
    """A test contract: vesper-local-hack retargeted at the Halo's contract
    archive, since no shipped job targets the Tin Halo (TL ruling 2)."""
    template = content.contracts['vesper-local-hack']
    stage = replace(template.stages[0], target=StageTarget('core_room', core='lat-tin-halo', room='room-2',
                                                           data='halo-contract-archive'),
                    target_pool=(), completion='lifted', input='lift', verb='hack')
    content.contracts['vesper-local-hack'] = replace(template, stages=(stage,))


@pytest.fixture(scope='module')
def halo():
    runner = jack('lat-sodium-row', 'lat-sodium-row-c03', 'vesper-local-hack', halo_contract)
    enter(runner, 'lat-tin-halo')
    return runner


# --- the payload ---------------------------------------------------------------

def test_the_district_view_names_the_target_core_and_no_room(ledger):
    assert view(ledger)['objective']['target_mark'] == LEDGER


def test_inside_the_core_the_mark_is_the_first_room_still_needed_and_moves_after_each_audit():
    def three_rooms(content):
        template = content.contracts['vesper-local-hack']
        content.contracts['vesper-local-hack'] = replace(template, stages=(replace(template.stages[0], quantity=3),))
    runner = jack('lat-core', 'lat-core-c14', 'vesper-local-hack', three_rooms)
    [(instance, progress)] = list(runner.owner.current_jobs(runner.pid))
    order = [t.room for t in progress.targets]
    assert sorted(order) == ['r-entry', 'r-foyer', 'r-records']
    enter(runner, 'lat-civic-ledger')  # Arrives in r-entry, which is audited on arrival.
    seen = ['r-entry']
    for room in [r for r in order if r != 'r-entry']:
        wanted = next(r for r in order if r not in seen)
        assert view(runner)['objective']['target_mark'] == {**LEDGER, 'room': wanted, 'item': None}
        stand(runner, room)
        seen.append(room)
    # The stage is done: nothing left to mark. Since #364 (7386203692) the job keeps a
    # turn-in row until it is turned in, and the Lattice draws no mark for it.
    objective = view(runner)['objective']
    assert objective['next_action'] == "return to the Tin Halo or Vesper's board" and 'target_mark' not in objective


def test_a_data_target_names_its_room_and_record_but_only_inside_its_core(cold_chain):
    mark = {'core': 'lat-relay-cold-chain', 'core_label': 'Cold Chain Relay'}
    assert cold_chain.district['objective']['target_mark'] == {**mark, 'room': None, 'item': None}
    assert view(cold_chain, 'entry')['objective']['target_mark'] == {**mark, 'room': 'room-2', 'item': RECORD}


def test_a_control_target_names_the_room_that_holds_it(ledger):
    owner = ledger.owner
    stage = replace(ledger.content.contracts['vesper-local-hack'].stages[0], target=StageTarget(
        'core_control', core='lat-depot-control', control='warehouse-doors-a-c'))
    progress = Progress(stage, (stage.target,))
    room = next(r for r in ledger.content.cores['lat-depot-control'].rooms
                if any(c.id == 'warehouse-doors-a-c' for c in r.controls))
    inside = SimpleNamespace(core='lat-depot-control', descent=False)
    assert owner.target_mark(progress, inside) == {'core': 'lat-depot-control', 'core_label': 'Depot Control',
                                                   'room': room.id, 'item': 'warehouse-doors-a-c'}
    elsewhere = SimpleNamespace(core='lat-civic-ledger', descent=False)
    assert owner.target_mark(progress, elsewhere)['room'] is None
    silt = SimpleNamespace(core='lat-depot-control', descent=True)  # The Silt never carries a room.
    assert owner.target_mark(progress, silt)['room'] is None


@pytest.mark.parametrize('target', [StageTarget('cell', sector='lat-core', cell='lat-core-c14'),
                                    StageTarget('silt_data', sector='lat-core', band='b1', data='x'),
                                    StageTarget('zone_object', zone='sodium-tin-halo', object='board')],
                         ids=['cell', 'silt_data', 'zone'])
def test_cell_silt_and_zone_targets_get_no_mark(ledger, target):
    stage = replace(ledger.content.contracts['vesper-local-hack'].stages[0], target=target)
    assert ledger.owner.target_mark(Progress(stage, (target,)), SimpleNamespace(core=None, descent=False)) is None


def test_no_job_or_a_zone_job_sends_no_mark():
    runner = jack('lat-core', 'lat-core-c13')
    assert 'objective' not in view(runner)
    zone_job = jack('lat-core', 'lat-core-c13', 'vesper-first-thing')
    objective = view(zone_job)['objective']
    assert objective['next_action'] and 'target_mark' not in objective


# --- the district building -----------------------------------------------------

@pytest.mark.parametrize('size', SIZES, ids=lambda s: f'{s[0]}x{s[1]}')
@pytest.mark.parametrize('tier,variant', TIERS)
def test_the_district_building_is_filled_black_on_the_objective_colour(ledger, size, tier, variant):
    body = view(ledger)
    marked, layout, palette = draw(body, size, tier, variant)
    plain, _, _ = draw(unmarked(body), size, tier, variant)
    changed = viewport_changes(marked, plain, layout)
    # #316 stumble (b2): the legend row under the caption, where it fits,
    # is the only other change (tests/door/test_316_stumble_lattice.py).
    legend = {y for x, y in changed if marked.cells[y][layout.viewport.x+1].glyph in '▐║'
              and ''.join(marked.cells[y][x].glyph for x in range(layout.viewport.x+1, layout.viewport.x+4))
              in ('▐C▌', '║C║') and 'Civic Ledger  marked' in ''.join(c.glyph for c in marked.cells[y])}
    changed = [(x, y) for x, y in changed if y not in legend]
    assert len(legend) == (size == (132, 50))  # At 80x24 the caption takes every free row.
    assert len(changed) in (3, 9), changed  # ▐C▌, or ╔═╗ ║C║ ╚═╝.
    for x, y in changed:
        assert marked.cells[y][x].glyph == plain.cells[y][x].glyph
        assert marked.cells[y][x].style == fill(palette)
        if tier == '16':
            assert (marked.cells[y][x].style.fg, marked.cells[y][x].style.bg) == (0, 6)
    assert 'C' in {marked.cells[y][x].glyph for x, y in changed}
    rows = side_rows(marked, layout)
    y = layout.side.y+rows.index('Civic Ledger  marked')
    for x, row in word_cells(marked, y, layout.side.x, layout.side.x+layout.side.width):
        assert marked.cells[row][x].style.fg == palette.style('objective_mark').fg
    assert 'No fee.' in side_rows(plain, layout)  # Unmarked, JOB keeps the cost.


def test_your_own_cell_is_never_restyled(ledger):
    body = view(ledger)
    body['me']['cell'] = next(c['id'] for c in body['cells'] if c.get('core') == 'lat-civic-ledger')
    marked, layout, _ = draw(body, (132, 50))
    plain, _, _ = draw(unmarked(body), (132, 50))
    assert viewport_changes(marked, plain, layout) == []


def test_a_building_not_in_the_view_is_never_marked_and_the_job_row_stays(ledger):
    """An unfound hidden cell, or a core in another district, isn't in the
    view's cells: nothing is filled and JOB keeps its cost."""
    body = view(ledger)
    body['cells'] = [c for c in body['cells'] if c.get('core') != 'lat-civic-ledger']
    marked, layout, _ = draw(body, (80, 24))
    plain, _, _ = draw(unmarked(body), (80, 24))
    assert marked.screen_text() == plain.screen_text()
    assert viewport_changes(marked, plain, layout) == []
    assert 'No fee.' in side_rows(marked, layout)


# --- the node view -------------------------------------------------------------

@pytest.mark.parametrize('size', SIZES, ids=lambda s: f'{s[0]}x{s[1]}')
@pytest.mark.parametrize('tier,variant', TIERS)
def test_the_node_view_room_cell_is_filled_and_job_names_the_room(cold_chain, size, tier, variant):
    body = view(cold_chain, 'entry')
    marked, layout, palette = draw(body, size, tier, variant)
    plain, _, _ = draw(unmarked(body), size, tier, variant)
    [(x, y)] = viewport_changes(marked, plain, layout)
    assert marked.cells[y][x].glyph == plain.cells[y][x].glyph == '■'
    assert marked.cells[y][x].style == fill(palette)
    if tier == '16':
        assert (marked.cells[y][x].style.fg, marked.cells[y][x].style.bg) == (0, 6)
    assert 'Archive  marked' in side_rows(marked, layout)


@pytest.mark.parametrize('size', SIZES, ids=lambda s: f'{s[0]}x{s[1]}')
def test_in_the_target_room_the_marked_row_follows_the_ice_and_job_keeps_its_cost(cold_chain, size):
    body = view(cold_chain, 'room-2')
    marked, layout, palette = draw(body, size, '16')
    text = marked.screen_text().splitlines()
    area = layout.viewport
    row = next(y for y, line in enumerate(text) if '■ Work-order verification  marked' in line)
    ice = [y for y, line in enumerate(text) if '‼' in line[area.x:area.x+area.width]]
    assert ice and max(ice) < row  # Danger stays first (#357).
    x0 = text[row].index('■ Work-order')
    assert marked.cells[row][x0].style.fg == palette.style('log_reward').fg
    assert marked.cells[row][x0+2].style.fg == palette.style('text').fg
    for x, y in word_cells(marked, row, area.x, area.x+area.width):
        assert marked.cells[y][x].style.fg == palette.style('objective_mark').fg
    rows = side_rows(marked, layout)
    assert body['objective']['cost'] in rows and not any(r.endswith(MARKED) for r in rows)
    plain, _, _ = draw(unmarked(body), size, '16')
    # Your own room cell is never restyled: only the new row differs.
    assert all(y == row for _, y in viewport_changes(marked, plain, layout))


def crowded(body: dict[str, Any]) -> dict[str, Any]:
    """The 80x24 crowd: the Archive's ICE plus two more, and a room move (LINK)."""
    body = deepcopy(body)
    extra = deepcopy(body['room']['ice'][0])
    body['room']['ice'] += [{**extra, 'id': f'extra-{i}', 'name': f'Sentry {i}'} for i in range(2)]
    body['me'].update(move_ticks=7, move_to='entry', move_total=9)
    return body


@pytest.mark.parametrize('renderer', [False, True], ids=['legacy', 'present'])
def test_guard_b_a_counted_away_marked_row_moves_the_word_to_job(info, cold_chain, renderer):
    body = crowded(view(cold_chain, 'room-2'))
    marked, layout, _ = draw(body, (80, 24))
    screen = marked.screen_text()
    assert 'Work-order verification  marked' not in screen and ' more' in screen
    rows = side_rows(marked, layout)
    assert 'In here  marked' in rows and 'LINK 0.7s' in rows  # The label doesn't fit whole (7380126303).
    assert any(r.startswith('BODY ') for r in rows) and any(r.startswith('TRACE') for r in rows)
    short = deepcopy(body)
    next(d for d in short['room']['data'] if d['id'] == RECORD)['label'] = 'Work order'
    shown, _, _ = draw(short, (80, 24))
    assert 'Work order  marked' in side_rows(shown, layout)
    # The same through the door, in both renderers.
    assert 'Work order  marked' in screen_of(info, cold_chain.content, short, (80, 24), renderer)


# --- the Halo plan (a test contract) ---------------------------------------------

def border(buffer: CellBuffer, layout, palette: Palette) -> set[tuple[int, int]]:
    area = layout.viewport
    return {(x, y) for y in range(area.y, area.y+area.height) for x in range(area.x, area.x+area.width)
            if buffer.cells[y][x].style == fill(palette)}


@pytest.mark.parametrize('size', SIZES, ids=lambda s: f'{s[0]}x{s[1]}')
@pytest.mark.parametrize('tier,variant', TIERS)
@pytest.mark.parametrize('room', ['entry', 'room-2'], ids=['elsewhere', 'standing-in-it'])
def test_the_plan_rooms_border_is_filled_corners_included_and_its_name_keeps_its_style(halo, size, tier, variant, room):
    body = view(halo, room)
    assert body['floor_plan'] and body['objective']['target_mark']['room'] == 'room-2'
    marked, layout, palette = draw(body, size, tier, variant)
    cells = border(marked, layout, palette)
    xs, ys = {x for x, _ in cells}, {y for _, y in cells}
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    corners = '╔╗╚╝' if room == 'room-2' else '┌┐└┘'
    assert ''.join(marked.cells[y][x].glyph for x, y in ((left, top), (right, top), (left, bottom), (right, bottom))) == corners
    title = ''.join(marked.cells[top][x].glyph for x in range(left, right+1))
    assert 'BACK BAR' in title
    named = {(x, top) for x in range(left+2, left+2+len(title.strip('─═┌┐╔╗')))}
    perimeter = {(x, y) for x in range(left, right+1) for y in (top, bottom)} | {
        (x, y) for y in range(top, bottom+1) for x in (left, right)}
    assert cells == perimeter-named  # Every border glyph but the name and its spaces.
    name_x = left+title.index('BACK BAR')
    assert (7 in marked.cells[top][name_x].style.attrs) == (room == 'room-2')  # Reverse stacks when you're in it.
    if tier == '16':
        assert {(marked.cells[y][x].style.fg, marked.cells[y][x].style.bg) for x, y in cells} == {(0, 6)}
    if room == 'room-2':
        assert 'In here  ■ Contract archive  marked' in marked.screen_text()
        assert body['objective']['cost'] in side_rows(marked, layout)  # In the room, JOB keeps its cost.
    else:
        assert 'Back bar  marked' in side_rows(marked, layout)


def test_guard_b_in_the_plan_a_counted_away_in_here_item_moves_the_word_to_job(halo):
    body = view(halo, 'room-2')
    body['room']['controls'] = [{'id': f'c{i}', 'label': f'Panel {i}', 'action': 'open'} for i in range(5)]
    marked, layout, _ = draw(body, (80, 24))
    in_here = next(line for line in marked.screen_text().splitlines() if 'In here' in line)
    assert 'Contract archive' not in in_here and '+' in in_here
    assert 'In here  marked' in side_rows(marked, layout)  # "Contract archive  marked" is 24 cells.
    next(d for d in body['room']['data'] if d['id'] == 'halo-contract-archive')['label'] = 'Archive'
    shown, _, _ = draw(body, (80, 24))
    assert 'Archive  marked' in side_rows(shown, layout)


# --- guard (a) and the door ------------------------------------------------------

def test_guard_a_the_window_stays_first_and_a_label_that_does_not_fit_drops_whole():
    objective = {'window': '180s left'}
    assert job_marked(objective, 'Back bar', 40) == '180s left  Back bar  marked'
    assert job_marked(objective, 'Civic Ledger', 22) == '180s left  marked'
    assert job_marked({}, 'Civic Ledger', 22) == 'Civic Ledger  marked'
    assert job_marked({}, "Ninety-Nine's Drop", 22) == 'marked'
    # Guard (b)'s fallback (presentation lead 7380126303): In here, window first.
    assert job_marked({}, 'Work-order verification', 22, 'In here') == 'In here  marked'
    assert job_marked(objective, 'Work-order verification', 30, 'In here') == '180s left  In here  marked'
    assert job_marked(objective, 'Work-order verification', 22, 'In here') == '180s left  marked'


def test_guard_a_on_screen_a_field_window_keeps_its_seconds(ledger):
    body = view(ledger)
    body['objective'].update(window='180s left', cost='180s left | No fee.')
    marked, layout, _ = draw(body, (80, 24))
    assert '180s left  marked' in side_rows(marked, layout)
    plain, _, _ = draw(unmarked(body), (80, 24))
    assert '180s left | No fee.' in side_rows(plain, layout)


def screen_of(info, content, body, size, presentation) -> str:
    display = Display(replace(info, width=size[0], height=size[1], color_depth='256'), presentation=presentation)
    display.receive(Frame('welcome', {'keymap': asdict(content.keymaps), 'palette': asdict(content.palette)}), 0)
    frame = Frame('view', {'rev': 1, 'kind': 'lattice', 'body': body})
    encode(frame)
    display.receive(frame, 1)
    terminal = FakeTerminal(*size)
    terminal.write(display.render(1)[0])
    return terminal.screen_text()


@pytest.mark.parametrize('size', SIZES, ids=lambda s: f'{s[0]}x{s[1]}')
@pytest.mark.parametrize('presentation', [False, True], ids=['legacy', 'present'])
def test_both_renderers_draw_the_district_job_row(info, ledger, size, presentation):
    assert 'Civic Ledger  marked' in screen_of(info, ledger.content, view(ledger), size, presentation)


# --- the fill follows the word (technical lead 7380144223) ------------------------

def fight(body: dict[str, Any], runners: int = 2) -> dict[str, Any]:
    """The presentation lead's crowded panel (7380126303): a target, a cast and
    a shield, and `runners` other runners in the core."""
    body = deepcopy(body)
    body['runner_target'] = {'id': 'p2', 'name': 'Tam', 'integrity_percent': 80, 'burn_allowed': True}
    body['me'].update(cast={'name': 'Umbrella', 'ticks': 12},
                      shield={'name': 'Umbrella', 'budget': 20, 'pin_once': False, 'black_meat_once': False})
    body['presences'] = [{'id': f'r{i}', 'cell': 'room-1', 'name': f'Runner {i}', 'role': 'faction_freelance',
                          'relation': 'neutral', 'marker_role': 'player_neutral'} for i in range(runners)]
    return body


def filled(buffer: CellBuffer, layout, palette: Palette) -> list[tuple[int, int]]:
    area = layout.viewport
    return [(x, y) for y in range(area.y, area.y+area.height) for x in range(area.x, area.x+area.width)
            if buffer.cells[y][x].style == fill(palette)]


@pytest.mark.parametrize('tier', ['16', '256'])
def test_in_a_crowded_fight_the_mark_gives_way_with_its_word(cold_chain, tier):
    body = fight(view(cold_chain, 'entry'))
    marked, layout, palette = draw(body, (80, 24), tier)
    assert filled(marked, layout, palette) == [] and MARKED not in marked.screen_text()
    plain, _, _ = draw(unmarked(body), (80, 24), tier)
    assert marked.screen_text() == plain.screen_text()  # Drawn as with no job.
    roomy, _, _ = draw(view(cold_chain, 'entry'), (80, 24), tier)  # The same room, uncrowded.
    assert filled(roomy, layout, palette) and 'Archive  marked' in side_rows(roomy, layout)
    edge, _, _ = draw(fight(view(cold_chain, 'entry'), runners=0), (80, 24), tier)  # One runner fewer than the edge.
    assert filled(edge, layout, palette) and 'Archive  marked' in side_rows(edge, layout)
    for runners in (1, 2):  # The edge, and the presentation lead's two.
        crowd, _, _ = draw(fight(view(cold_chain, 'entry'), runners=runners), (80, 24), tier)
        assert filled(crowd, layout, palette) == [] and MARKED not in crowd.screen_text()


LOADS = [
    lambda b: b,
    lambda b: {**b, 'runner_target': {'id': 'p2', 'name': 'Tam', 'integrity_percent': 80, 'burn_allowed': True}},
    lambda b: {**b, 'me': {**b['me'], 'cast': {'name': 'Umbrella', 'ticks': 12}}},
    lambda b: {**b, 'me': {**b['me'], 'shield': {'name': 'Umbrella', 'budget': 20, 'pin_once': False,
                                                  'black_meat_once': False}}},
    lambda b: {**b, 'me': {**b['me'], 'move_ticks': 7, 'move_to': 'entry', 'move_total': 9}},
    lambda b: {**b, 'me': {**b['me'], 'decoy': 3}},
    lambda b: {**b, 'presences': [{'id': f'r{i}', 'cell': b['me']['cell'], 'name': f'Runner {i}', 'role': 'faction_freelance',
                                   'relation': 'neutral', 'marker_role': 'player_neutral'} for i in range(4)]},
    lambda b: {**b, 'event': {'plans': [{'summary': 'Sweep due', 'warning': True}, {'summary': 'Relay hold'}]}},
    lambda b: {**b, 'black_risk': True},
]


@pytest.mark.parametrize('where', ['district', 'entry', 'room-2', 'halo-entry', 'halo-room-2'])
@pytest.mark.parametrize('size', SIZES, ids=lambda s: f'{s[0]}x{s[1]}')
def test_across_the_fit_levels_a_fill_never_shows_without_its_word(ledger, cold_chain, halo, where, size):
    body = {'district': lambda: view(ledger), 'entry': lambda: view(cold_chain, 'entry'),
            'room-2': lambda: view(cold_chain, 'room-2'), 'halo-entry': lambda: view(halo, 'entry'),
            'halo-room-2': lambda: view(halo, 'room-2')}[where]()
    seen_fill = seen_bare = False
    for count in range(len(LOADS)+1):
        loaded = deepcopy(body)
        for load in LOADS[:count]:
            loaded = load(loaded)
        buffer, layout, palette = draw(loaded, size, '16')
        cells = filled(buffer, layout, palette)
        if cells:
            seen_fill = True
            assert MARKED in buffer.screen_text(), (where, count)
        else:
            seen_bare = True
    # Every place shows its mark while the panel has room, except a node-view
    # target room you stand in: your own cell is never filled.
    assert seen_fill == (where != 'room-2')
    if size == (80, 24) and where in ('district', 'entry', 'halo-entry'):
        assert seen_bare  # Where only JOB carries the word, the crowd takes the mark away at 80x24.
    if where == 'halo-room-2':
        assert not seen_bare  # The plan's In here carries it: the panel's crowd never takes it.
