"""The active job belongs to the crew. The wage belongs to the reader."""

from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.door.cells import CellBuffer, display_width
from karst41.door.palette import Palette
from karst41.door.present.paint import Paint
from karst41.door.present.slips import sheet
from karst41.layout import compute
from tests.presentation.test_crew_paper import JOBS, Table


@pytest.fixture(scope='module')
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2] / 'src/karst41/content')


def check_readable(body: dict[str, Any], palette: Palette, paint: Paint, w: int, h: int) -> str:
    buf = CellBuffer(w, h, palette.style())
    layout = compute(w, h)
    area = replace(layout.full_text_area, y=layout.viewport.y, height=layout.viewport.height)
    assert sheet(buf, body, area, paint)
    screen = buf.screen_text()
    assert all(display_width(line) == w for line in screen.splitlines())
    for y, row in enumerate(buf.cells):
        for x, cell in enumerate(row):
            if not (area.x <= x < area.right and area.y <= y < area.bottom):
                assert cell.glyph == ' '
            if cell.glyph.isalpha():
                assert cell.style.fg != cell.style.bg, (x, y, cell)
    for action in body['actions']:
        assert action['key']+' '+action['label'] in screen
    assert 'Esc/B back' in screen
    for part in body['stub']:
        assert all(word in screen for word in part.split())
    return screen


@pytest.mark.parametrize('n', range(4))
def test_9_1_the_sheet_never_punches_a_future_step_or_a_personal_wage(
        city: ContentTree, n: int) -> None:
    t = Table(city, n)
    iid = t.start()
    current = t.owner.state.engine.instances[iid]
    assert 'order' not in t.board(t.one)  # Board browsing.
    t.key(t.two, 'b', 'q')
    t.key(t.two, 'n')
    assert 'order' not in t.board(t.two)  # The original pitch is a different page.
    t.key(t.two, 'n')
    for w, h, tier in [(80, 24, '16'), (100, 24, '16'), (120, 36, '256'), (132, 50, 'truecolor')]:
        t.two.caps.update(width=w, height=h)
        palette = Palette(asdict(city.palette), tier)
        paint = Paint(palette)
        paint.pictures.sources = city.pictures
        for index in range(len(current.stages)+1):
            current.index = index
            done = current.stages[:index]
            current.state = 'active' if index < len(current.stages) else 'complete'
            body = t.board(t.two)
            order = body['order']
            assert order['worker'] == 'Corin'
            assert order['done'] == [p.stage.label for p in done]
            assert order['entry'] == (done[-1].stage.receipt_line if done else '')
            screen = check_readable(body, palette, paint, w, h)
            holes = ' '.join('√' if j < index else '·' for j in range(len(current.stages)))
            assert 'Crew steps  ' + holes in screen
            if current.state == 'complete':
                assert 'You get no pay.' in screen and 'ask for the job again.' in screen
                assert city.contracts[JOBS[n]].name in screen
                assert 'Your reward:' not in screen
                if w == 132 and order['entry']:
                    assert 'Crew report' in screen
            elif n == 2:
                assert 'DISPUTED' in screen
    t.complete(iid, t.pa, t.pb)
    assert 'Your reward:' in t.picture(t.two)
    assert 'You get no pay.' not in t.picture(t.two)
    t.key(t.two, 'w')
    assert 'order' not in t.board(t.two)


def test_a_long_label_or_a_second_job_restores_the_original_list(city: ContentTree) -> None:
    t = Table(city)
    t.start()
    t.key(t.two, 'b', 'q')
    body = t.board(t.two)
    layout = compute(80, 24)
    buffer = CellBuffer(80, 24)
    before = buffer.screen_text()
    for change in ({'stub': ['word ' * 400]}, {'rows': body['rows'] * 2}, {'pages': 2},
                   {'order': {**body['order'], 'worker': '界'*21}}, {'illustration': 'missing'}):
        assert not sheet(buffer, {**body, **change}, layout.full_text_area, t.paint)
        assert before == buffer.screen_text()
