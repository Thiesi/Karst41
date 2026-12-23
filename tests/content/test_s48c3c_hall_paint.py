"""S48c3c: the Wake Hall's place record (first-ten-minutes §3) and street marks (§4.10)."""

from pathlib import Path

import pytest

from karst41.content.loader import load_content


@pytest.fixture
def tree(repo_root: Path):
    return load_content(repo_root/'src/karst41/content')


def painted(look) -> dict[tuple[int, int], str]:
    cells: dict[tuple[int, int], str] = {}
    for mark in look.marks:
        if mark.line:
            (x1, y1), (x2, y2) = mark.line
            for x in range(min(x1, x2), max(x1, x2) + 1):
                for y in range(min(y1, y2), max(y1, y2) + 1):
                    cells[(x, y)] = mark.glyph
        else:
            for i, ch in enumerate(mark.text):
                cells[(mark.at[0] + i, mark.at[1])] = ch
    return cells


def test_the_line_runs_from_the_gurney_to_the_street_door_without_a_gap(tree):
    cells, hall = painted(tree.looks['vatside-wake-hall']), tree.zones['vatside-wake-hall']
    expected = {**{(7, y): g for y, g in enumerate('↓║║║↓╟║║║', 5)},
                **{(17, y): g for y, g in enumerate('↓││↓│││↓', 6)},
                **{(x, 14): g for x, g in enumerate('╚═══→════→╧═→', 7)},
                **{(x, 14): g for x, g in enumerate('══→═════→═══→═══╗', 21)},
                (37, 15): '║', (37, 16): '→'}
    assert {at: cells.get(at) for at in expected} == expected
    # It touches the corridor door from both sides, with no gap (presentation lead).
    assert hall.grid[14][20] == 'door' and cells[(19, 14)] == '→' and cells[(21, 14)] == '═'
    assert (20, 14) not in cells  # The door itself is drawn, never painted over.
    # It ends beside the street door, and every painted cell is floor.
    assert next(e for e in hall.meta.exits if e.id == 'to-clinics').tile == (38, 16)
    assert all(hall.grid[y][x] == 'floor' for x, y in expected)


def test_signs_and_paint_words_sit_where_the_proposal_draws_them(tree):
    look = tree.looks['vatside-wake-hall']
    assert look.theme == 'vat-interior'
    assert [r.theme for r in look.regions] == [
        'vat-boulevard', 'vat-street', 'vat-yard', 'vat-boulevard',
        'vat-boulevard', 'vat-street', 'vat-yard']
    assert {(s.at, s.text) for s in look.signs} == {
        ((2, 0), ' DECANT '), ((22, 11), ' RANGE '), ((31, 11), ' ISSUE '), ((13, 0), ' WAKES ')}
    words = {(m.at, m.text) for m in look.marks if not m.line and any(ch.isalpha() for ch in m.text)}
    # The wall still says ISSUE. Keep the standing space beneath clear for the live label.
    assert words == {((9, 11), 'CARDS'), ((24, 17), 'CLINIC ROW →'),
                     ((11, 13), 'RANGE ↓'), ((14, 17), 'III')}
    assert any((m.at, m.text) == ((32, 13), '╘═╧═╛') for m in look.marks)


@pytest.mark.parametrize(('zone', 'at', 'text'), [('vatside-clinics', (6, 3), '→'),
                                                  ('vatside-clinics', (12, 3), '→'),
                                                  ('vatside-clinics', (18, 3), '→'),
                                                  ('core-plaza', (70, 3), '← NEON STAIR'),
                                                  ('core-plaza', (56, 8), 'NEON STAIR ↓')])
def test_the_street_marks_point_the_way(tree, zone, at, text):
    assert any(m.at == at and m.text == text for m in tree.looks[zone].marks)
    assert all(tree.zones[zone].grid[at[1]][at[0] + i] == 'floor' for i in range(len(text)))


def test_the_clinic_queue_cannot_break_the_name_of_the_square(tree):
    from karst41.server.views.looks import far_signs

    zone = tree.zones['vatside-clinics']
    look = tree.looks[zone.id]
    public = {look.signs[i].text.strip() for i in far_signs(tree, zone, look)}
    assert {'COMPLAINTS', 'EAST TO MERIDIAN PLAZA', 'CLONE INSURANCE: RENEW TODAY'} <= public


def test_no_street_mark_covers_an_arrival_tile(tree):
    # Presentation lead: `← NEON STAIR` sits under `CLINIC ROW →` as a two-line
    # fingerpost, beside the Clinic Row arrival (87,3), never on it.
    plaza = tree.looks['core-plaza']
    post = next(m for m in plaza.marks if m.text == '← NEON STAIR')
    assert post.at == (70, 3) and next(m for m in plaza.marks if m.text == 'CLINIC ROW →').at == (70, 2)
    arrivals = {(e.target_zone, e.target_tile) for zone in tree.zones.values() for e in zone.meta.exits}
    for zid in ('core-plaza', 'vatside-clinics', 'vatside-wake-hall'):
        tiles = {tile for target, tile in arrivals if target == zid}
        for mark in tree.looks[zid].marks:
            if not mark.line:
                assert not {(mark.at[0] + i, mark.at[1]) for i in range(len(mark.text))} & tiles, (zid, mark.text)
