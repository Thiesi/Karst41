"""Job guidance at a busy doorway. Test the actual cells, including the junction."""
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.door.cells import display_width
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2] / "src/karst41/content")


def street(city: ContentTree, size: tuple[int, int]) -> Reader:
    r = Reader(city, 'sodium-tin-halo', (8, 10), size=size, residents=True)
    r.player.progress.update(opening={'hints': [], 'done': True},
                             hints_seen=['shift-runs', 'read-back'])
    for _ in range(8):
        r.advance()
    r.display.toast = None
    return r


@pytest.mark.parametrize('size', [(80, 24), (94, 29), (100, 24), (120, 36), (132, 50)])
def test_standing_by_the_exit_with_a_job_then_focusing_it(city: ContentTree, size: tuple[int, int]) -> None:
    r = street(city, size)
    sim = r.manager.sim

    def objective(session: Any, body: dict[str, Any]) -> None:
        body['objective'] = {'next_action': 'Check the parcel hatch', 'place': 'Block Street',
                             'route': 'Sodium Row', 'marks': [[7, 10, '»']], 'compact_hint': True}

    sim.crew_view = objective
    r.session.needs_full_view = True
    r.advance()
    r.advance()
    text = r.screen()
    row = text.splitlines()[-2]
    assert 'E go to Sodium Row' in row and '. focus mark' in row
    assert 'via Sodium Row' in text and 'Block Street' in text
    layout = r.display.layout
    side = ' '.join(line[layout.side.x:layout.side.right].strip() for line in text.splitlines())
    seam = text.splitlines()[layout.separator.y]
    assert 'Check the parcel hatch' in (side if size[1] >= 32 else seam)
    r.go('.')
    for _ in range(4):
        r.advance()
    assert not r.avatar.walking
    assert r.display.body['on_foot']['reached']
    assert r.actor.position == (8, 10) and r.actor.zone == 'sodium-tin-halo'
    row = r.screen().splitlines()[-2]
    assert 'E go to Sodium Row' in row and '. focus' not in row and '. walk' not in row


def test_a_song_moves_to_the_caption_with_a_job_and_does_not_replace_the_ways(city: ContentTree) -> None:
    r = street(city, (80, 24))
    d = r.display
    b = d.body
    b['objective'] = {'next_action': 'Release the parcel hatch', 'marks': [[34, 10, '$']],
                      'progress': '2/3', 'window': '180s left', 'compact_hint': True,
                      'approach': [{'key': 'E', 'label': 'by hand', 'seconds': 5, 'cost': '2 shock'},
                                   {'key': 'J', 'label': 'loan terminal', 'seconds': 3}]}
    b['event'] = {'song': {'line': 'One note sounds in six glasses.', 'beat': 1}}
    d.dirty = True
    screen = r.screen()
    assert 'Choir / One note sounds in six glasses.' in screen
    row = screen.splitlines()[d.layout.separator.y]
    assert 'Next: Release the parcel hatch  2/3  180s left' in row and 'Mark →26' in row
    assert row[0] == '╟' and row[-1] == '╢' and row[d.layout.divider.x] == '┴'
    keys = screen.splitlines()[-2]
    assert 'E by hand 5s 2 shock  J loan terminal 3s' in keys and 'E go' not in keys
    assert display_width(keys) == 80


@pytest.mark.parametrize("size", [(80, 24), (94, 29), (132, 50)])
@pytest.mark.parametrize("local,caption", [
    ("glance", "The clerk points to a line marked FREIGHT."),
    ("line", "A flower with silver petals. Inside a zero."),
])
def test_a_song_leaves_the_caption_with_the_right_picture(
        city: ContentTree, size: tuple[int, int], local: str, caption: str) -> None:
    r = street(city, size)
    d = r.display
    b = d.body = deepcopy(d.body)
    b['objective'] = {'next_action': 'Open the hatch', 'compact_hint': True,
                      'marks': [[34, 10, '$']]}
    b['street'].pop('glance', None)
    b['street'].update({local: caption, 'personal': local == 'line'})
    b['event'] = {'song': {'line': 'One note sounds in six glasses.', 'beat': 1},
                  'plans': [{'summary': 'Choir Surge 7m'}]}
    d.dirty = True
    screen = r.screen()
    assert caption in screen and 'Open the hatch' in screen
    assert 'Choir Surge 7m' in screen or 'CHOIR SURGE' in screen
    assert screen.splitlines()[d.layout.separator.y][d.layout.divider.x] == '┴'


def test_the_name_at_the_halo_wall_is_the_visible_persons_own(city: ContentTree) -> None:
    r = street(city, (80, 24))
    d = r.display
    b = d.body = deepcopy(d.body)
    vesper = next(n for n in b['nearby'] if n['name'] == 'Vesper')
    actor = next(a for a in b['actors'] if a['id'] == vesper['id'])
    # An observed step beside the painted arrow, one below the counter.
    actor.update(x=33, y=11)
    d.dirty = True
    floor = d.layout.viewport
    lines = r.screen().splitlines()[floor.y:floor.bottom]
    assert any('─ Vesper' in row[:floor.right] and '→' in row[:floor.right] for row in lines)
    # Retain the figure but withdraw the public name. Never infer it.
    vesper['name'] = 'Guest'
    d.dirty = True
    assert d.render(r.now() + .4)[0]
    lines = d.previous.screen_text().splitlines()[floor.y:floor.bottom]
    assert any('─ Guest' in row[:floor.right] for row in lines)
    assert not any('Vesper' in row[:floor.right] for row in lines)
