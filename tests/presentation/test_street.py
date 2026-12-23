"""Street plans, disclosure, conversation and a caller at the edge."""

from typing import Any

import pytest

from karst41.content.schema import Look, Observation, Picture
from karst41.door.cells import CellBuffer, display_width
from karst41.door.palette import Palette
from karst41.door.present import screen, street, zone
from karst41.door.present.paint import Paint
from karst41.door.present.pictures import Pictures
from karst41.layout import compute
from karst41.server.views.looks import street as view
from tests.fake_terminal import FakeTerminal


def brush() -> Paint:
    ink = {'a': (14, 86, '#65efce'), 'b': (4, 17, '#0e2434')}
    drawing = Picture('sky', ink, ('a'*55, 'b'*55) * 12, ('b'*55, 'a'*55) * 6)
    face = Picture('face-doc', ink, ('a'*32, 'b'*32) * 17)
    paint = Paint(Palette({}))
    paint.pictures = Pictures('256', {p.id: p for p in (drawing, face)})
    return paint


def scene() -> dict[str, Any]:
    return {
        'me': {'zone': 'sky', 'zone_name': 'City', 'district': 'District',
               'safety': 'safe', 'clock': '22:10', 'hp': 12, 'hp_max': 20, 'sta': 35, 'sta_max': 40},
        'viewport': {'w': 36, 'h': 17, 'x': 10, 'y': 5},
        'street': {'night': False, 'line': 'Still wet.', 'labels': [[23, 16, 'Gate']]},
        'tiles': [[0] * 36 for _ in range(17)], 'legend': [{'id': 'floor', 'plain': True}],
        'actors': [{'id': 'me', 'role': 'player_self', 'x': 18, 'y': 17}],
        'objects': [{'id': 'gate', 'kind': 'gate', 'x': 23, 'y': 16}],
        'lesson': {'marks': [[24, 17, '+'], [50, 16], [17, 4]]},
    }


@pytest.mark.parametrize('size', ((80, 24), (100, 30), (120, 36), (132, 50)))
def test_same_world_position_through_the_plan_and_objective_projection(size: tuple[int, int]) -> None:
    body = scene()
    paint = brush()
    buf = CellBuffer(*size)
    layout = compute(*size)
    plan = street.frame(buf, body, layout.viewport, paint)
    zone.render(buf, body, layout, paint)
    x, y = plan.origin
    step = plan.pitch
    assert step == (1 if size == (80, 24) else 2)
    assert buf.cells[y+12][x+8*step].glyph == '@'
    assert buf.cells[y+11][x+13*step].glyph == '+'
    assert buf.cells[y+12][x+14*step].glyph == '+'
    assert buf.cells[plan.bounds(body['viewport'])[1]][x+7*step].glyph == '↑'
    assert buf.cells[y+11][x+35*step].glyph == '→'
    assert 'Still wet.' in buf.screen_text()
    term = FakeTerminal(*size)
    term.write(buf.full())
    assert term.screen_text() == buf.screen_text()
    assert buf.cells[-1][-1].glyph == ' '


@pytest.mark.parametrize(('row', 'start'), [(7, 4), (10, 5), (15, 8), (5, 3), (0, 0), (21, 12)])
def test_the_bar_trades_blank_space_for_booths_but_keeps_room_to_move(row: int, start: int) -> None:
    body = scene()
    body['viewport'].update(h=22, y=0)
    body['tiles'] = [[0 if y == row else -1] * 36 for y in range(22)]
    body['charted'] = [[-3 if 4 <= y <= 17 else -1] * 36 for y in range(22)]
    body['actors'][0]['y'] = row
    buf = CellBuffer(80, 24)
    paint = brush()
    plan = street.frame(buf, body, compute(80, 24).viewport, paint)
    assert plan.area.height == 10 and plan.area.y - plan.origin[1] == start
    if row == 7:
        # A step shouldn't send the tables skating across the plan.
        body['actors'][0]['y'] = 10
        assert street.frame(buf, body, compute(80, 24).viewport, paint) == plan
        # A known room outside the public chart still counts on a fresh cut.
        for value in (0, -2):
            body['tiles'][1][2] = value
            body['actors'][0]['y'] = 7
            cut = street.frame(buf, body, compute(80, 24).viewport, brush())
            assert cut.area.y - cut.origin[1] == 2


@pytest.mark.parametrize('facts', [{'target': {'id': 'other'}}, {'hazards': [{}]},
                                   {'nearby': [{'id': 'other', 'relation': '!'}]},
                                   {'_plan_only': True}])
def test_danger_or_explicit_choice_reclaims_all_the_rows(facts: dict[str, Any]) -> None:
    vp = compute(80, 24).viewport
    buf = CellBuffer(80, 24)
    assert street.frame(buf, scene() | facts, vp, brush()).area == vp
    assert 'Still wet.' not in buf.screen_text()


def test_a_label_cannot_print_across_unknown_ground_or_a_person() -> None:
    body = scene()
    buf = CellBuffer(80, 24)
    zone.render(buf, body, compute(80, 24), brush())
    assert 'Gate' in buf.screen_text()
    body['tiles'][11] = [-1] * 36
    buf = CellBuffer(80, 24)
    zone.render(buf, body, compute(80, 24), brush())
    assert 'Gate' not in buf.screen_text()


def test_observation_discloses_only_here_and_visible_destinations() -> None:
    from types import SimpleNamespace
    look = Look('sky', 'sky', observations=(Observation('Heat', 'Smoke', (2, 1, 4, 2)), Observation('Cold')),
                labels={'gate': 'Gate', 'tower': 'Tower', 'lamp': 'Lamp', 'jack': 'Jack'})
    zone_stub = SimpleNamespace(meta=SimpleNamespace(exits=[
        SimpleNamespace(id='tower', hidden=True, tile=(2, 2)),
        SimpleNamespace(id='gate', hidden=False, tile=(3, 5))]))
    assert view(look, zone_stub, (2, 2), True, [{'x': 1, 'y': 3, 'id': 'jack'}], ['gate', 'tower']) == {
        'line': 'Smoke', 'night': True, 'labels': [[3, 5, 'Gate'], [1, 3, 'Jack']]}
    assert view(look, zone_stub, (6, 2), False, [], []) == {'line': 'Cold', 'night': False, 'labels': []}
    closer = Look('sky', 'sky', observations=(Observation('Heat', 'Smoke', (2, 1, 4, 2), 'scene-fire'),
                                              Observation('Cold')))
    assert view(closer, zone_stub, (2, 2), True, [], []) == {
        'line': 'Smoke', 'night': True, 'labels': [], 'scene': 'scene-fire'}
    assert view(closer, zone_stub, (6, 2), True, [], []) == {'line': 'Cold', 'night': True, 'labels': []}


def test_the_slot_is_lit_only_when_the_view_has_the_open_door() -> None:
    from types import SimpleNamespace
    zone = SimpleNamespace(meta=SimpleNamespace(exits=[]))
    look = Look('sky', 'sky', observations=(
        Observation('Light', rect=(2, 1, 4, 2), picture='scene-lit', open_door='slot'),
        Observation('Metal', picture='scene-wall')))
    opened = {'id': 'slot', 'state': {'open': True}}
    assert view(look, zone, (2, 2), False, [opened], []) == {
        'line': 'Light', 'night': False, 'labels': [], 'scene': 'scene-lit'}
    for objects in ([], [dict(opened, id='other')], [dict(opened, state={'open': False, 'enabled': True})]):
        assert view(look, zone, (2, 2), False, objects, [])['scene'] == 'scene-wall'
    assert view(look, zone, (1, 2), False, [opened], [])['scene'] == 'scene-wall'


@pytest.mark.parametrize('size', ((80, 24), (132, 50)))
def test_a_portrait_yields_to_long_speech_or_a_full_action_list(size: tuple[int, int]) -> None:
    buf = CellBuffer(*size)
    paint, area = brush(), compute(*size).full_text_area
    body = {'portrait': 'face-doc', 'title': 'Doctor - Intake', 'detail': 'Who gave you this?',
            'actions': [{'key': 's', 'label': 'Show the envelope'}]}
    assert screen.conversation(buf, body, area, paint)
    text = buf.screen_text()
    assert all(word in text for word in ('Doctor', 'Intake', 'Who gave you this?', 'Show the envelope', 'Esc/B'))
    assert all(display_width(row) == size[0] for row in text.splitlines())
    assert not screen.conversation(buf, body | {'detail': 'Long ' * 500}, area, paint)
    assert not screen.conversation(buf, body | {'portrait': 'sky'}, area, paint)
    assert not screen.conversation(buf, body | {'actions': body['actions'] * 80}, area, paint)

@pytest.mark.parametrize('size', ((80, 24), (80, 50), (100, 24), (120, 36), (132, 50)))
def test_a_long_reply_keeps_both_halves_of_the_exchange_and_all_eight_keys(size: tuple[int, int]) -> None:
    from dataclasses import replace

    buf = CellBuffer(*size)
    paint, layout = brush(), compute(*size)
    area = replace(layout.full_text_area, y=layout.viewport.y, height=layout.viewport.height)
    body = {
        'portrait': 'face-doc', 'title': 'Doctor - Intake', 'detail': 'First.\nSecond.\nThird.\nLast.',
        'actions': [{'key': k, 'label': f'Question {k}'} for k in 'abcdefgh'],
    }
    question = {'_seq': 3, 'text': 'Blue界: The one with my chin.\nDid they have tea too?'}
    quoted: set[int] = set()
    assert screen.conversation(buf, body, area, paint, question, quoted)
    text = buf.screen_text()
    assert quoted == {3}
    assert '▀' * 32 in text and 'Doctor' in text and 'Intake' in text
    assert 'Blue界:' in text and 'tea too?' in text and 'Last.' in text
    assert all(f'Question {k}' in text for k in 'abcdefgh') and 'Esc/B' in text
    rows = text.splitlines()
    assert all(display_width(row) == size[0] for row in rows)
    assert not rows[0].strip() and not ''.join(rows[layout.separator.y:]).strip()


def test_a_tighter_shot_before_letting_a_question_drop_back_into_the_log() -> None:
    buf = CellBuffer(80, 24)
    paint, area = brush(), compute(80, 24).full_text_area
    body = {
        'portrait': 'face-doc', 'title': 'Doctor - Intake', 'detail': 'A\nB\nC\nD',
        'actions': [{'key': k, 'label': k} for k in 'abcdefg'],
    }
    # One row free for the caller plus the gap. This fits only at 48.
    question = {'_seq': 2, 'text': 'Hold this ' * 4 + 'please.'}
    quoted: set[int] = set()
    assert screen.conversation(buf, body, area, paint, question, quoted)
    assert quoted == {2} and question['text'] in buf.screen_text()
    assert '▀' * 26 in buf.screen_text() and '▀' * 27 not in buf.screen_text()
    buf = CellBuffer(80, 24)
    quoted.clear()
    question['text'] += ' And this, and this.'
    assert screen.conversation(buf, body, area, paint, question, quoted)
    assert not quoted and 'Hold this' not in buf.screen_text() and '▀' * 32 in buf.screen_text()


def test_a_passing_figure_uses_the_disclosed_class_and_leaves_no_memory() -> None:
    from dataclasses import replace
    from karst41.door.present.crowd import foreground

    paint = brush()
    book = paint.pictures
    sky = replace(book.sources['sky'], foreground=(10, 90))
    coat = Picture('figure-hood', sky.inks, ('abaa', 'baba'), cutout='b')
    figures = Pictures('256', {p.id: p for p in (sky, coat)})
    area = compute(80, 24).viewport

    def draw(actors: list[dict[str, Any]]) -> list[list[Any]]:
        buf = CellBuffer(80, 24)
        foreground(buf, figures, 'sky', scene() | {'actors': actors}, area, False)
        return buf.cells

    empty = draw([])
    civilian = {'id': 'a', 'role': 'npc_neutral', 'class': 'civilian', 'x': 11, 'y': 12}
    clothed = draw([civilian])
    assert clothed != empty
    # Name, true allegiance and actor id cannot distinguish two covers.
    assert clothed == draw([civilian | {'name': 'Different', 'id': 'b', 'role': 'npc_warden'}])
    for change in ({'role': 'player_self'}, {'stance': 'jacked'}, {'relay': True},
                   {'x': 9}, {'y': 22}):
        assert draw([civilian | change]) == empty
    assert draw([]) == empty


def test_faces_follow_the_speaker_then_distance_and_fit_clear_of_signs() -> None:
    from dataclasses import replace
    from karst41.door.present.crowd import foreground

    sky = replace(brush().pictures.sources['sky'], foreground=(50,),
                  small_lettering=((25, 5, "TILL", "b", "a"),))
    hood = Picture('figure-hood', sky.inks, ('aaaa', 'babb'), cutout='b')
    cap = Picture('figure-cap', sky.inks, ('baab', 'baab'), cutout='b')
    book = Pictures('256', {p.id: p for p in (sky, hood, cap)})
    far = {'id': 'a', 'class': 'civilian', 'x': 12, 'y': 17}
    near = {'id': 'z', 'class': 'civilian', 'x': 18, 'y': 16}

    def draw(*actors: dict[str, Any], focus: str = '') -> list[list[Any]]:
        from karst41.layout import Rect

        body = scene()
        body['actors'].extend(actors)
        body['focus'] = {'id': focus}
        body['street']['people'] = {'z': {'figure': 'figure-cap'}}
        buf = CellBuffer(80, 24)
        area = Rect(2, 1, 55, 6)
        book.draw(buf, 'sky', area)
        foreground(buf, book, 'sky', body, area, False)
        assert "TILL" in buf.screen_text()
        return buf.cells

    assert draw(far, near) == draw(near, far) == draw(near)
    assert draw(far, near, focus='a') == draw(far)
    assert draw(far) != draw(near) != draw()
    assert draw(far, far | {'id': 'second'}) == draw(far)


def test_a_public_elevation_can_only_dress_a_disclosed_wall() -> None:
    from karst41.door.present.places import for_frame

    paint = brush()
    body = scene() | {'looks': {'theme': {}, 'facades': [[12, 6, 'sky']]}}
    places = for_frame(paint, body)
    assert places
    wall = {'id': 'wall', 'wall': True}
    floor = {'id': 'floor', 'plain': True}
    kwargs = {'roof': True, 'beside_wall': True, 'live': True}
    assert places.cell(paint, wall, (12, 6), **kwargs)[0] == '▀'
    assert places.cell(paint, floor, (12, 6), **kwargs)[0] == '·'
    body['tiles'][1][2] = -1
    buf = CellBuffer(80, 24)
    layout = compute(80, 24)
    zone.terrain(buf, body, layout, paint)
    x, y = zone.origin(body, layout)
    assert buf.cells[y+1][x+2].glyph == ' '


@pytest.mark.parametrize('tier', ('16', '256', 'truecolor'))
def test_public_words_survive_the_edge_of_sight_without_illuminating_the_wall(tier: str) -> None:
    def ink(ansi: int, cube: int, rgb: str) -> dict[str, dict[str, int | str]]:
        return {key: {'default': value} for key, value in
                [('16', ansi), ('256', cube), ('truecolor', rgb)]}

    paint = Paint(Palette({'roles': {
        'thing_sign_green': ink(10, 120, '#7be18b'),
        'letter': ink(7, 253, '#cddce2'), 'floor': ink(8, 237, '#374151'),
        'ground_black': ink(0, 16, '#000000'), 'guide': ink(11, 221, '#ffd559'),
    }}, tier))
    body = scene()
    body.update(
        looks={'theme': {}, 'marks': [{'at': [11, 6], 'text': 'STAIR', 'role': 'letter'}],
               'signs': [{'at': [11, 5], 'text': 'PLAZA', 'role': 'guide'}]},
        legend=[{'id': 'floor', 'plain': True}, {'id': 'wall', 'wall': True}],
        charted=[[-1, -1, 1, 1, 1, 1, -1] + [1]*29] + [[0]*36 for _ in range(16)],
    )
    body['looks']['marks'].extend([
        {'at': [16, 6], 'text': '↑', 'role': 'thing_sign_green'},
        {'at': [41, 8], 'text': 'PRINT SHOP', 'role': 'letter'},
        {'at': [5, 9], 'text': 'STAIR B', 'role': 'letter'},
        {'at': [42, 10], 'text': '──────', 'role': 'letter'},
    ])
    body['tiles'][0][:7] = [-1, -1, -1, 1, 1, 1, -1]
    body['tiles'][1][1:4] = [-1, -1, -1]
    body['tiles'][1][6] = -1
    buf = CellBuffer(80, 24)
    zone.terrain(buf, body, compute(80, 24), paint, (1, 1))
    for y, text, role in [(1, 'PLAZA', 'guide'), (2, 'STAIR', 'letter')]:
        line = buf.cells[y][2:7]
        assert ''.join(c.glyph for c in line) == text
        assert {c.style.fg for c in line} == {paint(role).fg}
    assert buf.cells[2][7].glyph == '↑' and buf.cells[2][7].style.fg == paint('thing_sign_green').fg
    assert buf.cells[1][1].glyph == buf.cells[1][7].glyph == ' '
    assert 'PRINT' not in buf.screen_text() and buf.cells[5][2].glyph != 'B'
    assert buf.cells[6][36].glyph == '─'  # The edge cuts geometry normally.
    # A withheld cell still cannot carry lettering.
    body['charted'][1][2] = zone.CHARTED_GROUND
    body['charted'][1][6] = zone.CHARTED_GROUND
    zone.terrain(buf, body, compute(80, 24), paint, (1, 1))
    assert buf.cells[2][3].glyph != 'T' and buf.cells[2][7].glyph != '↑'
    del body['street']
    zone.terrain(buf, body, compute(80, 24), paint, (1, 1))
    assert buf.cells[1][2].style == paint.known(paint('guide', 'ground_black'))


def crowd_on_the_corner() -> dict[str, Any]:
    body = scene()
    body['_observe_key'] = True
    body['nearby'] = [{'id': i, 'name': 'Regular', 'relation': '~', 'role': 'npc_neutral',
                       'class': 'civilian'} for i in 'abcd']
    body['actors'].extend({'id': i, 'x': x, 'y': 15, 'role': 'npc_neutral', 'glyph_id': 'actor-npc'}
                          for i, x in zip('abcd', (19, 20, 21, 22)))
    # The fourth figure is another caller with the same name.
    body['street']['people'] = {i: {'line': line, 'face': 'face-doc'} for i, line in
                                zip('abc', ('A spoon taps.', 'A knot slips.', 'A coat drips.'))}
    return body


def test_the_count_saves_space_without_losing_a_person_or_a_warning() -> None:
    body = crowd_on_the_corner()

    def rows(**changes: Any) -> list[tuple[str, int]]:
        return [(n['id'], count) for n, count in street.passers(body | changes)]

    whole = [(i, 1) for i in 'abcd']
    single = [('a', 2), ('b', 1), ('d', 1)]
    assert rows() == [('a', 3), ('d', 1)]
    assert street.choices(body) == list('abc')
    assert rows(focus={'id': 'b'}) == single
    for changes in ({'_observe': 'b'}, {'hazards': [{}]}, {'target': {'id': 'a'}}):
        assert rows(**changes) == whole
    for flags in ({'speech': True}, {'class': 'service'}, {'relation': '+'}, {'jacked': True},
                  {'role': 'npc_kestrel'}):
        changed = list(body['nearby'])
        changed[1] = changed[1] | flags
        assert rows(nearby=changed) == single
    body['nearby'][2]['relation'] = '!'
    assert rows() == whole


def test_which_orderly_has_news() -> None:
    body = crowd_on_the_corner()
    # The doctor you are talking to, two staff with public names
    # alike, and another caller who chose the same name as the doctor.
    staff = body['nearby']
    for n in staff[0:3]:
        n.update(name='Sablier orderly', **{'class': 'service'})
    staff[0].update(name='Doctor', speech=True, relation='+')
    staff[2]['speech'] = True
    staff[3].update(name='Doctor', **{'class': 'caller'})
    body['focus'] = {'id': 'a', 'label': 'Doctor'}
    body['actors'][1].update(x=19, y=17)
    paint = brush()
    layout = compute(80, 24)
    x = layout.side.x

    def rows() -> str:
        buf = CellBuffer(80, 24)
        zone.panel(buf, body, layout, paint)
        return '\n'.join(line[x:layout.side.right] for line in buf.screen_text().splitlines())

    panel = rows()
    hand, nearby = panel.split('NEARBY')
    assert '"☻ Doctor +' in hand and 'Doctor +' not in nearby
    assert '☻ Doctor ~' in nearby
    assert ' ☻ orderly  →2 ↑2 ~' in nearby and '"☻ orderly  →3 ↑2 ~' in nearby
    # Keep both the action and the actor if the two names differ.
    body['focus']['label'] = 'Take a number'
    assert 'Take a number' in rows() and '"☻ Doctor +' in rows().split('NEARBY')[1]
    # With a threat, return to the ordinary combat list.
    body['focus']['label'] = 'Doctor'
    staff[0]['relation'] = '!'
    hand, nearby = rows().split('NEARBY')
    assert 'Doctor' in hand and '"☻ Doctor !' in nearby
    assert nearby.count('Sablier orderly ~') == 2


def test_a_pair_of_card_players_and_a_caller_with_the_same_name() -> None:
    body = crowd_on_the_corner()
    here = body['actors'][0]
    for i, dx in enumerate((5, 11)):
        body['nearby'][i].update(name='Card player', **{'class': 'service'})
        body['actors'][1+i].update(x=here['x'] + dx, y=here['y'] + 5)
    body['nearby'][3].update(name='Card player', **{'class': 'caller'})
    body['nearby'][0]['speech'] = True
    paint = brush()
    for w, h in ((80, 24), (132, 50)):
        layout = compute(w, h)
        buf = CellBuffer(w, h)
        zone.panel(buf, body, layout, paint)
        rows = [line[layout.side.x:layout.side.right].rstrip() for line in buf.screen_text().splitlines()]
        assert '"☻ Card player →5 ↓5 ~' in rows
        assert ' ☻ Card player →11↓5 ~' in rows
        assert ' ☻ Card player ~' in rows
        assert all(line[layout.side.right:] == ' ' * (w - layout.side.right)
                   for line in buf.screen_text().splitlines())


def test_a_long_title_no_longer_shows_the_next_person_instead() -> None:
    body = crowd_on_the_corner()
    body['nearby'][1]['name'] = 'Dr. Ilse Vantongeren'
    body['focus'] = {'id': 'b', 'label': 'Dr. Ilse Vantongeren'}
    layout = compute(120, 36)
    buf = CellBuffer(120, 36)
    street.glimpse(buf, body, layout, brush(), 1, 10)
    screen = buf.screen_text()
    assert 'Vantongeren →2 ↑2' in screen and 'A knot slips.' in screen
    assert 'A spoon taps.' not in screen and '▀' in screen


def test_a_passing_portrait_points_to_the_specific_visible_person_in_a_group() -> None:
    body = crowd_on_the_corner()
    paint = brush()
    layout = compute(120, 36)

    def column(limit: int = 20, **changes: Any) -> str:
        buf = CellBuffer(120, 36)
        street.below(buf, body | changes, layout, paint, 1, limit)
        return '\n'.join(row[layout.side.x:layout.side.right] for row in buf.screen_text().splitlines())

    reading = column()
    assert 'Regular →1 ↑2' in reading and 'A spoon taps.' in reading and '▀' in reading
    assert '[=] plan' in reading and '[,] look' in reading and 'Gate' in reading
    preferred = column(focus={'id': 'b'})
    assert 'A knot slips.' in preferred and 'Regular →2 ↑2' in preferred
    assert 'A spoon taps.' not in preferred
    assert 'A spoon taps.' not in column(street=body['street'] | {'glance': 'A spoon taps.'})
    assert 'A spoon taps.' not in column(actors=body['actors'][:1])
    for changed in ({'_observe': 'b'}, {'_plan_only': True}, {'walking': True}, {'boarding': True},
                    {'hazards': [{}]}, {'_observe_key': False}):
        assert 'A spoon taps.' not in column(**changed)
    tight = column(7)
    assert 'A spoon taps.' not in tight and '[,] look' in tight and '[=] plan' in tight


@pytest.mark.parametrize('size', ((80, 24), (132, 50)))
def test_the_callers_feet_give_way_to_people_fog_paint_and_objectives(size: tuple[int, int]) -> None:
    body = scene()

    def step() -> str:
        buf = CellBuffer(*size)
        layout = compute(*size)
        paint = brush()
        plan = street.frame(buf, body, layout.viewport, paint)
        zone.render(buf, body, layout, paint)
        row = buf.screen_text().splitlines()[plan.origin[1] + 12]
        x = plan.origin[0] + 8 * plan.pitch
        return row[x-1:x+2]

    assert step() == '╘@╛'
    body['actors'].append({'id': 'other', 'x': 17, 'y': 17, 'glyph_id': 'actor-npc'})
    assert '╛' not in step()
    body['actors'].pop()
    body['tiles'][12][7] = -1
    assert '╛' not in step()
    body['tiles'][12][7] = 0
    body['lesson']['marks'].append([17, 17, '+'])
    assert '╛' not in step()
    body['lesson']['marks'].pop()
    body['looks'] = {'theme': {}, 'marks': [{'at': [17, 17], 'text': '↓', 'role': 'guide'}]}
    assert '╛' not in step()
