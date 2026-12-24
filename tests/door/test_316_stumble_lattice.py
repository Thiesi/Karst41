"""#316 stumble batch (b): the Lattice says where the job goes.

The presentation lead's spec 7499961374 with the technical lead's rulings
(7500203438): door only, no new words, no gate moves.

- b1: `Next:` leads the Lattice hint row under the street's rule (UI 11):
  the objective, then the E/B/jack context, then `? help` and the other key
  groups, each whole. While live ICE is in the room the combat row keeps the
  hint row (JOB carries the job); `Next:` comes back when none is left.
- b2: on the district map, one legend row under the caption: the marked
  building's middle row as the map draws it, in the mark style, then
  `<core_label>  marked`, `marked` in the objective colour. Whole or not at
  all; inside a core the 4f rows do this job.
- b3: where the side panel has a free row, JOB's action wraps at whole words
  to two rows before its second row; with none, today's ladder stays.
"""
from __future__ import annotations

from copy import deepcopy

import pytest

from karst41.door.chrome import lattice_hint
from karst41.door.views.lattice import MARKED
from tests.door.test_350_4f_target_mark import (SIZES, draw, enter, fill, jack, screen_of, side_rows, unmarked,
                                                view)

DISTRICT = 'Arrows links  E uplink / enter  J jack out  Tab target  1-7 cast  R rig'
CORE = 'J escape  B retreat  E room  Tab target  1-7 cast  R rig'
LOOK = {'next_action': "Look in the Civic Ledger's records", 'cost': '', 'progress': '', 'target': '', 'retry': False}
ICE = {'id': 'ice-1', 'name': 'Tripwire', 'phase': 'armed', 'integrity': 20, 'maximum': 20}


@pytest.fixture(scope='module')
def ledger():
    """vesper-local-hack held, in the district beside the Civic Ledger."""
    return jack('lat-core', 'lat-core-c13', 'vesper-local-hack')


@pytest.fixture(scope='module')
def cold_chain():
    """cold-chain-work-order held: its district view, then inside the relay."""
    runner = jack('lat-vatside', 'lat-vatside-c07', 'cold-chain-work-order', at='verify')
    runner.district = view(runner)
    enter(runner, 'lat-relay-cold-chain')
    runner.core = view(runner)
    return runner


def hint_row(screen: str) -> str:
    """The hint row: the last row inside the frame."""
    return screen.splitlines()[-2][1:-1].rstrip()


# --- b1: the hint row ------------------------------------------------------------

def test_b1_the_presentation_leads_rows_word_for_word():
    """The spec's three rows (7499961374 b1), from the server's own hints. The
    district row is 70 cells, not 71, so at 80x24 (78) `? help` fits whole
    after it and the street's rule adds it. Narrower, any later group that
    still fits whole follows (`R rig` at 77); with none, the row ends at J."""
    assert lattice_hint(DISTRICT, 77, LOOK, None).endswith('J jack out  R rig')
    assert lattice_hint(DISTRICT, 72, LOOK, None) == (
        "Next: Look in the Civic Ledger's records  E uplink / enter  J jack out")
    assert lattice_hint(DISTRICT, 78, LOOK, None) == (
        "Next: Look in the Civic Ledger's records  E uplink / enter  J jack out  ? help")
    assert lattice_hint(DISTRICT, 130, LOOK, None) == (
        "Next: Look in the Civic Ledger's records  E uplink / enter  J jack out  ? help  Arrows links  "
        "Tab target  1-7 cast  R rig")
    # In a core room the same rule: `? help` follows where it fits whole (77 cells of 78).
    assert lattice_hint(CORE, 78, LOOK, {'ice': []}) == (
        "Next: Look in the Civic Ledger's records  J escape  B retreat  E room  ? help")
    assert lattice_hint(CORE, 70, LOOK, {'ice': []}) == (
        "Next: Look in the Civic Ledger's records  J escape  B retreat  E room")


def test_b1_live_ice_keeps_the_combat_row_and_no_job_keeps_todays():
    assert lattice_hint(CORE, 78, LOOK, {'ice': [ICE]}) is None
    assert lattice_hint(CORE, 78, LOOK, [ICE]) is None  # The flat ICE list form.
    assert lattice_hint(DISTRICT, 78, None, None) is None
    assert lattice_hint(DISTRICT, 78, {}, None) is None


def test_b1_the_vi_jack_key_is_context_too():
    vi = DISTRICT.replace('J jack out', 'Ctrl-O jack out')
    assert lattice_hint(vi, 78, LOOK, None) == (
        "Next: Look in the Civic Ledger's records  E uplink / enter  Ctrl-O jack out")


@pytest.mark.parametrize('size', SIZES, ids=lambda s: f'{s[0]}x{s[1]}')
@pytest.mark.parametrize('presentation', [False, True], ids=['legacy', 'present'])
def test_b1_both_renderers_lead_the_district_row_with_next(info, ledger, size, presentation):
    row = hint_row(screen_of(info, ledger.content, view(ledger), size, presentation))
    # The runner is standing at Tram Signal. Only inspection uses E here.
    head = 'Next: Enter the selected cabinet rooms  E inspect  J jack out  ? help'
    assert row == head+('  R rig' if size == (80, 24) else '  Arrows links  Tab target  1-7 cast  R rig'), row


@pytest.mark.parametrize('presentation', [False, True], ids=['legacy', 'present'])
def test_b1_in_a_core_next_leads_until_live_ice_takes_the_row_back(info, cold_chain, presentation):
    calm = deepcopy(cold_chain.core)
    assert not calm['room']['ice']
    assert hint_row(screen_of(info, cold_chain.content, calm, (132, 50), presentation)).startswith(
        'Next: Lift the labelled work-order verification record  J escape  B retreat  E room')
    fight = deepcopy(calm)
    fight['room']['ice'] = [ICE]
    row = hint_row(screen_of(info, cold_chain.content, fight, (132, 50), presentation))
    assert row == ('? help  ' if presentation else '')+CORE, row
    plain = unmarked(calm)
    del plain['objective']
    row = hint_row(screen_of(info, cold_chain.content, plain, (132, 50), presentation))
    assert row == ('? help  ' if presentation else '')+CORE, row


# --- b2: the legend row ----------------------------------------------------------

def standing(body: dict, cell: str) -> dict:
    moved = deepcopy(body)
    moved['me']['cell'] = cell
    return moved


def map_rows(buffer, layout) -> list[str]:
    area = layout.viewport
    return [''.join(buffer.cells[y][x].glyph for x in range(area.x+1, area.x+area.width-1)).rstrip()
            for y in range(area.y, area.y+area.height)]


@pytest.mark.parametrize('size, glyph', [((80, 24), '▐C▌'), ((132, 50), '║C║')], ids=['80x24', '132x50'])
def test_b2_the_legend_row_draws_the_marked_building_and_its_name(cold_chain, size, glyph):
    buffer, layout, palette = draw(standing(cold_chain.district, 'lat-vatside-c08'), size)  # Signal rack 08.
    area = layout.viewport
    text = glyph+' Cold Chain Relay  '+MARKED
    rows = {y: ''.join(buffer.cells[y][x].glyph for x in range(area.x+1, area.x+area.width-1)).rstrip()
            for y in range(area.y, area.y+area.height)}
    [y] = [y for y, row in rows.items() if row == text]
    assert rows[y-1].strip() and not rows[y-1].startswith(' .')  # Directly under the caption.
    x = area.x+1
    assert all(buffer.cells[y][x+i].style == fill(palette) for i in range(3))
    assert buffer.cells[y][x+4].style == palette.style('text')
    at = x+len(text)-len(MARKED)
    assert all(buffer.cells[y][at+i].style == palette.style('objective_mark') for i in range(len(MARKED)))


def test_b2_no_legend_without_a_mark_inside_a_core_or_on_the_marked_building(cold_chain):
    """Standing on the relay's entrance (the fixture's cell): your own cell is
    never filled (4f), so no teal building is there for the row to name."""
    rack = standing(cold_chain.district, 'lat-vatside-c08')
    for body, size in ((unmarked(rack), (80, 24)), (deepcopy(cold_chain.core), (80, 24)),
                       (deepcopy(cold_chain.core), (132, 50)), (deepcopy(cold_chain.district), (80, 24)),
                       (deepcopy(cold_chain.district), (132, 50))):
        buffer, layout, _ = draw(body, size)
        assert not any(row.startswith(('▐C▌', '║C║')) for row in map_rows(buffer, layout)), size


def test_b2_with_no_free_row_under_the_caption_job_alone_says_marked(ledger, cold_chain):
    """At 80x24 the caption takes all three rows from the Ledger fixture's cell
    and from Signal rack 14: no legend, JOB still says marked."""
    for body, word in ((view(ledger), 'Civic Ledger  marked'),
                       (standing(cold_chain.district, 'lat-vatside-c14'), MARKED)):
        buffer, layout, _ = draw(body, (80, 24))
        assert not any(row.startswith(('▐C▌', '║C║')) for row in map_rows(buffer, layout))
        assert word in side_rows(buffer, layout)


# --- b3: the JOB wrap ------------------------------------------------------------

def job_section(buffer, layout) -> list[str]:
    rows = side_rows(buffer, layout)
    start = next(i for i, row in enumerate(rows) if row.startswith('─ JOB'))
    end = next((i for i in range(start+1, len(rows)) if rows[i].startswith('─ ')), len(rows))
    return [row for row in rows[start+1:end] if row]


def test_b3_with_a_free_row_the_action_wraps_at_whole_words_before_the_marked_row(ledger):
    buffer, layout, _ = draw(view(ledger), (80, 24))
    assert job_section(buffer, layout) == ['Enter the selected', 'cabinet rooms', 'Civic Ledger  marked', '→  1 link']
    body = view(ledger)
    body['objective']['next_action'] = LOOK['next_action']
    buffer, layout, _ = draw(body, (80, 24))
    assert job_section(buffer, layout) == ['Look in the Civic', "Ledger's records", 'Civic Ledger  marked', '→  1 link']


def test_b3_the_wrap_only_takes_a_free_row_and_the_rest_of_the_panel_stays(ledger):
    body = view(ledger)
    wrapped, layout, _ = draw(body, (80, 24))
    short = deepcopy(body)
    short['objective']['next_action'] = 'Enter'
    plain, _, _ = draw(short, (80, 24))
    a, b = side_rows(wrapped, layout), side_rows(plain, layout)
    cut = b.index('Enter')
    assert a[:cut] == b[:cut] and a[cut+2:] == b[cut+1:len(a)-1]


def test_b3_in_a_core_with_room_shown_the_ladder_and_its_cut_stay(cold_chain):
    buffer, layout, _ = draw(deepcopy(cold_chain.core), (80, 24))
    rows = side_rows(buffer, layout)
    assert job_section(buffer, layout) == ['Lift the labelled...', 'Archive  marked']
    assert rows[-2].startswith('─ ROOM') and rows[-1] == 'Entry'
