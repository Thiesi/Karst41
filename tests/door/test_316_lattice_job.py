"""#316 batch items 5 and 8: the Lattice side panel's JOB rows.

Item 5 (technical lead 7416902997, from 7398929966 (2)): a turn-in has no
cost, and the JOB label was cut to "return to the Tin..." over an empty cost
row at both sizes. With no cost to show, the label wraps into that row; JOB
stays two rows.

Item 8 (#364 item 2, ruling (a)): the fit ladder gave up ROOM and JOB's
first row in one step. At the Cold Chain Relay entry at 80x24, one ICE target
row pushed the panel to that level with a row left blank. Now ROOM goes
first and JOB keeps both rows; JOB is cut to one row only at the next level.
"""

from __future__ import annotations

import pytest

from tests.door.test_350_4f_target_mark import draw, enter, jack, side_rows, view
from tests.server.test_364_completion_guidance import DRAWS, TURN_IN, complete_hack, lattice_view, runner

TARGET = {'name': 'Tripwire', 'integrity_percent': 100, 'burn_allowed': True}


def section(rows: list[str], name: str) -> list[str] | None:
    """The rows under `name`'s heading, up to the next heading or the end."""
    start = next((i for i, row in enumerate(rows) if row.startswith(f'─ {name} ')), None)
    if start is None:
        return None
    end = next((i for i in range(start+1, len(rows)) if rows[i].startswith('─')), len(rows))
    return rows[start+1:end]


@pytest.fixture(scope='module')
def entry():
    """cold-chain-work-order held, standing in the Cold Chain Relay's entry."""
    run = jack('lat-vatside', 'lat-vatside-c07', 'cold-chain-work-order', at='verify')
    enter(run, 'lat-relay-cold-chain')
    return view(run, 'entry')


def test_8_with_one_target_row_room_goes_first_and_job_keeps_both_rows(entry):
    buffer, layout, _ = draw({**entry, 'runner_target': TARGET}, (80, 24))
    rows = side_rows(buffer, layout)
    assert section(rows, 'TARGET') == ['> Tripwire 100%'], rows
    assert section(rows, 'ROOM') is None, rows
    assert section(rows, 'JOB') == ['Lift the labelled...', 'Archive  marked'], rows
    assert all(row.strip() for row in rows) and len(rows) == 17, rows  # Every row used.


def test_8_without_the_target_level_0_is_unchanged(entry):
    buffer, layout, _ = draw(entry, (80, 24))
    rows = side_rows(buffer, layout)
    assert section(rows, 'TARGET') is None
    assert section(rows, 'JOB') == ['Lift the labelled...', 'Archive  marked'], rows
    assert section(rows, 'ROOM') == ['Entry'], rows


@pytest.fixture(scope='module')
def turnin():
    run = runner(DRAWS['r-entry'])
    complete_hack(run, 'r-entry')
    body = lattice_view(run)
    assert body['objective']['next_action'] == TURN_IN and not body['objective']['cost'], body['objective']
    return body


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_5_a_turn_in_label_wraps_into_the_empty_cost_row(turnin, size):
    buffer, layout, _ = draw(turnin, size)
    job = section(side_rows(buffer, layout), 'JOB')
    assert job is not None and len(job) == 2, job  # The cost row, not a third.
    assert ' '.join(job) == TURN_IN, job


def test_5_the_wrap_adds_no_row_to_the_ladder(turnin):
    """The same load fits the same rows with the label wrapped as it did cut:
    only JOB's text changes, every other section is as before."""
    cut = {**turnin, 'objective': {**turnin['objective'], 'cost': ' '}}  # A blank cost: no wrap.
    buffer, layout, _ = draw(turnin, (80, 24))
    wrapped_rows = side_rows(buffer, layout)
    buffer, layout, _ = draw(cut, (80, 24))
    cut_rows = side_rows(buffer, layout)
    job_at = next(i for i, row in enumerate(cut_rows) if row.startswith('─ JOB '))
    assert wrapped_rows[:job_at+1] == cut_rows[:job_at+1]
    assert wrapped_rows[job_at+3:] == cut_rows[job_at+3:]


def test_5_at_a_one_row_job_level_the_label_is_cut_as_before(turnin):
    """Every load that cuts JOB to one row shows today's cut label there,
    never the first half of the wrap."""
    seen = 0
    for sweeps in range(4):
        for runners in range(5):
            load = {**turnin, 'runner_target': TARGET, 'sweep_warnings': [{'cell': 'x', 'ticks': 30}]*sweeps,
                    'presences': [{'name': f'Runner {n}', 'cell': 'a'} for n in range(runners)]}
            buffer, layout, _ = draw(load, (80, 24))
            job = section(side_rows(buffer, layout), 'JOB')
            if job is not None and len(job) == 1:
                assert job == ['return to the Tin...'], (sweeps, runners, job)
                seen += 1
    assert seen, 'no load cut JOB to one row'
