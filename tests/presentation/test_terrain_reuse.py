"""A8 preserves UI 2 disclosure, neighbour edges and terminal bytes."""

from copy import deepcopy
from dataclasses import asdict
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.door.cells import CellBuffer
from karst41.door.palette import Palette
from karst41.door.present import zone
from karst41.door.present.paint import Paint
from karst41.layout import compute
from tests.presentation.test_places import view


@pytest.fixture(scope='module')
def content():
    root = Path(__file__).resolve().parents[2]
    return load_content(root/'src/karst41/content', root/'tests/fixtures/p6')


@pytest.mark.parametrize('tier', ['16', '256', 'truecolor'])
@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_ui_2_reused_rows_follow_in_place_disclosure_and_neighbour_changes(content, tier, size):
    body, *_ = view(content, *size)
    body['viewport'] = dict(x=0, y=0, w=5, h=5)
    body['legend'] = [dict(id='floor', glyph='·', role='floor', plain=True, wall=False),
                      dict(id='wall', glyph='█', role='wall', wall=True)]
    body['tiles'] = [[1]*5 for _ in range(5)]
    body['remembered'] = [[1]*5 for _ in range(5)]
    body['charted'] = [[-1]*5 for _ in range(5)]
    body['hazards'] = []
    palette = asdict(content.palette)
    cached = Paint(Palette(palette, tier))
    layout = compute(*size)
    previous = None
    for step in range(14):
        if step == 1:  # A floor in the next row exposes a formerly solid roof edge.
            body['tiles'][3][2] = 0
        elif step == 2:
            body['tiles'][3][2] = -2
            body['remembered'][3][2] = 0
        elif step == 3:
            body['tiles'][3][2] = -1
            body['remembered'][3][2] = -1
            body['charted'][3][2] = 0
        elif step == 4:
            body['charted'][3][2] = -1
        elif step == 5:
            body['tiles'][3][2] = 0
            body['hazards'] = [dict(tiles=[[2, 3]])]
        elif step == 6:
            body['hazards'].clear()
        elif step == 7:  # Index stays the same, but its rule shape changes.
            body['legend'][1] = dict(id='cover-1', glyph='=', role='thing_cover', wall=False)
        elif step == 8:
            body['looks'] = deepcopy(body['looks'])
            body['looks']['marks'] = [dict(at=[2, 3], text='X', role='thing_exit')]
        elif step == 9:  # Both memory and the fallback chart can be sparse.
            body['tiles'][3] = [-2] * 5
            body['remembered'][3] = [1, -1]
            body['charted'][3] = [0, 1, 0, 1]
        elif step == 10:
            body['remembered'][3][1] = 0
            body['charted'][3][2:] = [1, 99]
        elif step == 11:
            body['remembered'][3].extend([0, 0, 0])
            body['charted'][3].clear()
        elif step == 12:
            body['remembered'][3][4] = -1
        # Step 13 deliberately reuses unchanged terrain.
        buffers = []
        for paint in (cached, Paint(Palette(palette, tier))):
            buffer = CellBuffer(*size)
            zone.terrain(buffer, body, layout, paint)
            buffers.append(buffer)
        assert buffers[0].full() == buffers[1].full(), step
        assert buffers[0].diff(previous) == buffers[1].diff(previous), step
        previous = buffers[0]
    # Neither row snapshots nor subsequent painting mutate protocol data.
    saved = deepcopy(body)
    zone.terrain(CellBuffer(*size), body, layout, cached)
    assert body == saved


@pytest.mark.parametrize('tier', ['16', '256', 'truecolor'])
@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
@pytest.mark.parametrize('in_place', [False, True])
def test_ui_2_camera_scroll_keeps_world_styles_and_hazards(content, tier, size, in_place):
    body, *_ = view(content, *size)
    body['viewport'] = dict(x=0, y=0, w=5, h=5)
    body['legend'] = [dict(id='floor', glyph='·', role='floor', plain=True, wall=False)]
    body['tiles'] = [[0]*5 for _ in range(5)]
    body['remembered'] = [[0]*5 for _ in range(5)]
    body['charted'] = [[-1]*5 for _ in range(5)]
    body['hazards'] = [dict(tiles=[[2, 2]])]
    body['looks'] = deepcopy(body['looks'])
    body['looks']['marks'] = [dict(at=[3, 3], text='X', role='thing_exit')]
    palette = asdict(content.palette)
    cached = Paint(Palette(palette, tier))
    layout = compute(*size)
    previous = None
    outputs = []
    # Identical local terrain and hazard lists must not hide a world scroll.
    # Exercise both axes, then return to the original camera position.
    for x, y in ((0, 0), (1, 0), (1, 1), (0, 0)):
        if in_place:
            body['viewport'].update(x=x, y=y)
        else:
            body['viewport'] = dict(body['viewport'], x=x, y=y)
        buffers = []
        for paint in (cached, Paint(Palette(palette, tier))):
            buffer = CellBuffer(*size)
            zone.terrain(buffer, body, layout, paint)
            buffers.append(buffer)
        assert buffers[0].full() == buffers[1].full(), (x, y)
        assert buffers[0].diff(previous) == buffers[1].diff(previous), (x, y)
        outputs.append(buffers[0].full())
        previous = buffers[0]
    assert outputs[0] != outputs[1] != outputs[2]
    assert outputs[0] == outputs[3]
