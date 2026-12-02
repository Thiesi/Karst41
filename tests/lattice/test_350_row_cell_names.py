"""#350 4b+4b′: the Sodium Row sector's cell names (owner-approved, #316 7311610949 §4).

Names only: ids, positions and links are unchanged. The guard also catches a
re-run of scripts/build_lattice_content.py, which would write "Signal rack NN"
back over these names (line 69).
"""

from pathlib import Path

from karst41.content.loader import load_content
from karst41.content.validate import validate
from dataclasses import replace

ROOT = Path(__file__).parents[2]
ROW = {'c01': 'Stair Foot', 'c02': 'Core uplink', 'c03': 'Tin Halo Back Bar', 'c04': 'House Lights',
       'c05': 'Upstairs Line', 'c06': 'Long Shift Tap', 'c07': 'Quarter Tone Feed', 'c08': 'Clause Slate',
       'c09': 'Card Court', 'c10': 'Stage Feed', 'c11': 'Sign Grid', 'c12': "Solenne's Tabs",
       'c13': 'Spare Parts Jack', 'c14': 'Old Works Edge', 'c15': 'Halo Security', 'c16': 'Lighting Board',
       'c17': "Sable's Count", 'c18': 'Enforcer Net', 'c19': 'Puddle Drain', 'c20': 'Stage Door'}


def test_the_row_cells_carry_the_approved_names():
    sector = load_content(ROOT/'src/karst41/content').sectors['lat-sodium-row']
    assert {cell.id.removeprefix('lat-sodium-row-'): cell.label for cell in sector.cells} == ROW


def test_canons_notable_cells_are_one_cell_each():
    # docs/world/03-lattice.md:77: House Lights, Tin Halo Back Bar and Sign Grid; the Stage Door is the hidden descent.
    sector = load_content(ROOT/'src/karst41/content').sectors['lat-sodium-row']
    for name in ('House Lights', 'Tin Halo Back Bar', 'Sign Grid'):
        assert [cell.label for cell in sector.cells].count(name) == 1, name
    door = next(cell for cell in sector.cells if cell.label == 'Stage Door')
    assert door.kind == 'descent'


def test_two_cells_of_one_sector_never_share_a_name():
    tree = load_content(ROOT/'src/karst41/content')
    assert validate(tree) == []
    sector = tree.sectors['lat-sodium-row']
    cells = tuple(replace(c, label='House Lights') if c.id.endswith('-c01') else c for c in sector.cells)
    tree.sectors['lat-sodium-row'] = replace(sector, cells=cells)
    assert any("cell label 'House Lights' is used by more than one cell" in str(problem) for problem in validate(tree))
