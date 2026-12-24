"""#316 batch 3a (newcomer run 7425671450, sections 2a and 4): CITY MAP reads at both sizes.

From Block Street, KNOWN EXITS listed `Residence Lobby (door)` five times, and
the 80x24 detail showed `DISTRICT: The Terraces`, two blank rows and `...`.
Now the selected zone and its exits lead, single-spaced; identical exits are
one line with a count; the Enter page keeps one row per line.
"""

from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.door.fit import fit_text
from karst41.layout import compute
from karst41.server.world.city import overview, page_lines, stops

ROOT = Path(__file__).parents[2]
CONTENT = load_content(ROOT/'src/karst41/content')
EXITS = ['Residence Lobby (5 doors)', 'Meridian Plaza (street)', 'Vat Row (street)', 'Central Tram Hub (tram)']


def detail(width: int = 80) -> str:
    # The names in this reading belong to visited stops (architecture §5.5.4).
    here = 'terraces-blocks'
    visited = {here, *(e.target_zone for e in CONTENT.zones[here].meta.exits)}
    cursor = stops(CONTENT, here, visited).index(here)
    return overview(CONTENT, here, visited, cursor, width)['detail']


def test_identical_exits_are_one_line_with_a_count():
    lines = detail().split('\n')
    assert lines[:2 + len(EXITS)] == ['Block Street: contested', 'KNOWN EXITS', *EXITS]
    assert [line for line in lines if line.startswith('Residence Lobby (')] == ['Residence Lobby (5 doors)']


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_the_menu_detail_leads_with_the_zone_and_its_exits(size):
    area = compute(*size).menu.detail
    rows = fit_text(detail(size[0]), area.width, area.height)
    assert rows[:3] == ['Block Street: contested', 'KNOWN EXITS', EXITS[0]]
    assert '' not in rows[:min(area.height, 2 + len(EXITS))]  # No blank row before the exits are listed.


def test_the_enter_page_is_one_row_per_line():
    rows = page_lines(detail(), 52)
    assert rows[:2 + len(EXITS)] == ['Block Street: contested', 'KNOWN EXITS', *EXITS]
    assert 'DISTRICT: The Terraces' in rows and all(len(row) <= 52 for row in rows)
