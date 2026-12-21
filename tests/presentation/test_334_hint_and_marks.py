"""#334: the guidance on screen. Hint row, side panel and map marks.

The presentation lead's spec (#316 7245182632): every shipped stage's hint
line fits at 80x24 with the longest route name; the 132x50 rows never cut
with `...`; the marks draw in both renderers at both sizes, in 16 colours,
256 and truecolor.
"""

from copy import deepcopy
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from karst41.content.cp437 import round_trips
from karst41.content.loader import load_content
from karst41.content.schema import WAY_LABEL_MAX
from karst41.door import marks
from karst41.door.cells import CellBuffer, display_width
from karst41.door.chrome import MARKED, focus_hint, objective_rows
from karst41.door.palette import Palette
from karst41.door.present import zone as drawing
from karst41.door.present.paint import Paint
from karst41.door.views.zone import render_zone
from karst41.layout import compute
from tests.character_helpers import create, place
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
CONTENT = load_content(ROOT/'src/karst41/content')
LONGEST = max((z.meta.name for z in CONTENT.zones.values()), key=display_width)
WAYS = [{'key': 'E', 'label': 'by hand', 'seconds': 5, 'cost': ''}, {'key': 'J', 'label': 'loan terminal', 'seconds': 3, 'cost': ''}]
# The widest ways the validator allows: two labels of WAY_LABEL_MAX cells and a real cost.
WIDEST = [{'key': 'E', 'label': 'h' * WAY_LABEL_MAX, 'seconds': 12, 'cost': '25 shock'},
          {'key': 'J', 'label': 'j' * WAY_LABEL_MAX, 'seconds': 3, 'cost': ''}]


def stages():
    for template in CONTENT.contracts.values():
        for stage in template.stages:
            yield template.id, stage


def row(objective, context=(), width=None):
    width = width or compute(80, 24).hint.width
    raw = '  '.join(prefix + ' ' + label for prefix, label in context)
    hint = (raw + '  ' if raw else '') + 'Next: ' + objective['next_action'] + '  Q jobs'
    return focus_hint(hint, width, list(context), objective, fit_all=True)


@pytest.mark.parametrize('template, stage', list(stages()), ids=lambda v: getattr(v, 'id', v))
def test_334_every_shipped_stage_fits_80x24_with_the_longest_route_name(template, stage):
    label = stage.label or stage.verb
    verb = label.split(' ')[0]
    width = compute(80, 24).hint.width
    progress = '2/3' if stage.quantity > 1 else ''
    for objective in ({'next_action': label, 'progress': progress, 'place': LONGEST, 'route': LONGEST + ' Annex',
                       'marks': [[1, 1]], 'approach': []},
                      {'next_action': label, 'progress': progress, 'place': '', 'route': '', 'marks': [[1, 1]],
                       'approach': WAYS},
                      {'next_action': label, 'progress': progress, 'place': '', 'route': '', 'marks': [[1, 1]],
                       'approach': WIDEST},
                      {'next_action': label, 'progress': progress, 'place': '', 'route': '', 'marks': [[1, 1]],
                       'approach': [], 'window': '180s left'}):
        for context in ((), (('E talk to', 'Dr. Ilse Vantongeren'), ('J jack in at', 'Public terminal (Plaza 1)'))):
            text = row(objective, context)
            assert display_width(text) <= width, text
            assert text.startswith(('Next: ' + verb, '180s left  Next: ' + verb)), text
            assert '...' not in text and '…' not in text, text
            if objective['route']:
                assert 'via ' in text, text
            for way in objective['approach']:  # Key, seconds and cost together (7272457539).
                shown = ' '.join(p for p in (way['key'], way['label'], f"{way['seconds']:g}s", way['cost']) if p)
                assert shown in text, text


def test_334_the_spec_rows_at_80x24():
    base = {'next_action': 'Check the parcel hatch', 'progress': '', 'marks': [[7, 10]], 'approach': []}
    assert row({**base, 'place': 'Block Street', 'route': 'Sodium Row'}).startswith(
        'Next: Check the parcel hatch, Block Street  via Sodium Row')
    assert row({**base, 'place': '', 'route': ''}).startswith('Next: Check the parcel hatch, marked on the map')
    assert row({**base, 'place': '', 'route': '', 'marks': []}).startswith('Next: Check the parcel hatch  ')
    beside = row({**base, 'next_action': 'Release the parcel hatch', 'place': '', 'route': '', 'approach': WAYS},
                 (('E release', 'Stairwell C parcel hatch'),))
    assert beside.startswith('Next: Release the parcel hatch  E by hand 5s  J loan terminal 3s')  # Frame D.
    assert 'E release' not in beside  # The ways stand in for the keys they name.
    back = row({**base, 'next_action': 'Carry the parcel back to Vesper', 'place': 'The Tin Halo',
                'route': 'The Tin Halo'})
    assert back.startswith('Next: Carry the parcel back to Vesper  via The Tin Halo')  # Not repeated.


def test_334_fit_drops_the_zone_then_cuts_the_label_never_the_route():
    long = {'next_action': 'Survey the marked loan cabinet beside the long dark stair', 'progress': '1/3',
            'place': 'Meridian Plaza', 'route': 'Central Tram Hub', 'marks': [[1, 1]], 'approach': []}
    text = row(long, width=60)
    assert 'Meridian Plaza' not in text and text.startswith('Next: Survey the marked')
    assert text.endswith('via Central Tram Hub') or 'via Central Tram Hub  ' in text
    tiny = row(long, width=30)
    assert tiny.startswith('Next: Survey') and 'via Central' in tiny


def test_334_the_132x50_rows_wrap_whole_words_and_never_cut():
    wide = compute(132, 50)
    objective = {'next_action': 'Survey the marked loan cabinet beside the long dark stair in the old works',
                 'progress': '', 'place': 'Block Street', 'route': 'Sodium Row', 'marks': [[1, 1]], 'approach': []}
    rows = objective_rows(objective, wide.side.width - 1)
    labels = [text for text, part in rows if part == 'label']
    # Up to 3 label rows since #368 (7398925861); this label needs 4, so the third is cut at whole words.
    assert len(labels) == 3 and all(display_width(text) <= wide.side.width - 1 for text, _ in rows)
    assert not any('...' in text for text, _ in rows)
    assert [text for text, part in rows if part != 'label'] == ['at Block Street', 'via Sodium Row']
    here = objective_rows({**objective, 'next_action': 'Release the parcel hatch', 'place': '', 'route': '',
                           'approach': WAYS}, 30)
    assert here == [('Release the parcel hatch', 'label'), ('E by hand 5s', 'way'), ('J loan terminal 3s', 'way')]
    marked = objective_rows({**objective, 'place': '', 'route': ''}, 30)
    assert (MARKED, 'where') in marked


@pytest.mark.parametrize('tile, arrow', [((-5, 5), '←'), ((50, 5), '→'), ((5, -9), '↑'), ((5, 40), '↓'),
                                         ((-30, -2), '←'), ((-2, -30), '↑')])
def test_334_an_off_map_mark_gets_one_cp437_edge_arrow(tile, arrow):
    viewport = {'x': 0, 'y': 0, 'w': 20, 'h': 10}
    [(x, y, glyph)] = marks.placements([tile], viewport, (2, 1), (2, 1, 21, 10))
    assert glyph == arrow and round_trips(glyph)
    assert 2 <= x <= 21 and 1 <= y <= 10
    assert marks.placements([(3, 4)], viewport, (2, 1), (2, 1, 21, 10)) == [(5, 5, None)]


def body_at(zone, tile, size):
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
    place(game, caller, zone, tile)
    game.step(2)
    return deepcopy(game.core.characters.sim.views[caller.session.id].previous['body'])


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
@pytest.mark.parametrize('tier', ['16', '256', 'truecolor'])
@pytest.mark.parametrize('renderer', ['present', 'legacy'])
@pytest.mark.parametrize('where', [('sodium-tin-halo', (34, 9)), ('terraces-blocks', (40, 20))])
def test_334_marks_draw_in_both_renderers_sizes_and_tiers(size, tier, renderer, where):
    body = body_at(*where, size)
    layout = compute(*size)
    palette = Palette(asdict(CONTENT.palette), tier)
    bare = deepcopy(body)
    bare['objective']['marks'] = []

    def draw(view):
        buffer = CellBuffer(*size)
        if renderer == 'present':
            from karst41.door.present import street
            from karst41.door.present.pictures import Pictures
            paint = Paint(palette)
            paint.pictures = Pictures(tier, CONTENT.pictures)
            plan = street.frame(CellBuffer(*size), view, layout.viewport, paint)
            drawing.render(buffer, view, layout, paint)
            origin, bounds, pitch = plan.origin, plan.bounds(view['viewport']), plan.pitch
            assert pitch == (2 if view['viewport']['w']*2 <= plan.area.width else 1)
        else:
            render_zone(buffer, view, layout, palette)
            area, vp = layout.viewport, view['viewport']
            origin = (area.x, area.y)
            pitch = 1
            bounds = (area.x, area.y, area.x + min(area.width, vp['w']) - 1, area.y + min(area.height, vp['h']) - 1)
        return buffer, origin, bounds, pitch

    marked, origin, bounds, pitch = draw(body)
    plain, _, _, _ = draw(bare)
    wanted = marks.placements(marks.mark_tiles(body), body['viewport'], origin, bounds, pitch=pitch)
    assert wanted
    mark_bg = palette.style('objective_mark_fg', bg='objective_mark').bg
    arrow_fg = palette.style('objective_mark').fg
    for x, y, glyph in wanted:
        cell = marked.cells[y][x]
        if glyph is None:
            drawn = plain.cells[y][x].glyph
            at = ((x - origin[0]) // pitch + body['viewport']['x'], y - origin[1] + body['viewport']['y'])
            assert at in marks.mark_tiles(body)
            static = marks.mark_glyphs(body).get(at)
            # #374: charted grain obeys the same static-mark rule as blank floor.
            if static and drawn in marks.ground_glyphs(body) and at not in marks.occupied(body):
                assert cell.glyph == static
            else:
                assert cell.glyph == drawn
            assert cell.style.bg == mark_bg
        else:
            assert cell.glyph == glyph and cell.style.fg == arrow_fg


def test_80x24_keep_the_handover_key_when_a_generic_map_reminder_would_hide_it():
    objective = {'next_action': 'Carry the envelope to Nurse Okafor',
                 'place': '', 'route': '', 'marks': [[35, 18]], 'approach': []}
    text = row(objective, (('E hand over', "Vesper's envelope"), ('J jack in', '')))
    assert text.startswith('Next: Carry the envelope to Nurse Okafor  E hand over')
    assert display_width(text) <= compute(80, 24).hint.width
