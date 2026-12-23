"""#316 batch 2b item 3 (presentation lead 7466715743, technical lead's build
notes 7490882349): every page header carries the zone header's safety and
threat words, in the same order and with the same drop rules (UI 2: the
safety and threat words "are never dropped"; 2.1: HUNTED "wherever you
are"). The page title takes the zone name's place."""

from __future__ import annotations

from itertools import count
from pathlib import Path
from typing import Any

import pytest

from karst41.door.cells import display_width
from karst41.door.chrome import zone_minimum
from karst41.door.model import Display
from karst41.server.protocol import Frame
from tests.fake_terminal import FakeTerminal
from tests.door.test_lattice_render import sector_views  # noqa: F401
from karst41.door.doorinfo import DoorInfo
from tests.harness import WIDE_HANDLE
from tests.presentation.test_client_foundations import content, display, zone_body, SIZES  # noqa: F401

TITLE = 'A quiet room'
KINDS = ('menu', 'text', 'dead', 'wake', 'talker', 'lattice')
STATES = {
    'truce': ({'safety': 'contested', 'truce': 'sable'}, ['CONTESTED─TRUCE─PvP G5+']),
    'pvp': ({'safety': 'contested'}, ['CONTESTED', 'PvP G5+']),
    'heat': ({'safety': 'safe', 'heat_until': '2099-01-01T00:00:00+00:00'}, ['SAFE', 'HEAT']),
    'marked': ({'safety': 'contested', 'marked_until': '2099-01-01T00:00:00+00:00'}, ['CONTESTED', 'PvP G5+', 'MARKED']),
    'hunted': ({'safety': 'open', 'hunted': True}, ['OPEN', 'HUNTED']),
    'all': ({'safety': 'contested', 'truce': 'sable', 'heat_until': '2099-01-01T00:00:00+00:00',
             'marked_until': '2099-01-01T00:00:00+00:00', 'hunted': True},
            ['CONTESTED─TRUCE─PvP G5+', 'HEAT', 'MARKED', 'HUNTED']),
}


def page(kind: str, sector_views: Any, safety: str) -> tuple[str, dict[str, Any]]:
    body: dict[str, Any] = {'title': TITLE, 'lines': ['You hear the fan.'], 'hint': 'Esc/B back'}
    if kind in ('talker', 'wake', 'menu'):
        body = {'title': TITLE, 'kind': 'talker' if kind == 'talker' else 'inventory',
                'columns': ['Item'], 'rows': [] if kind == 'talker' else [{'id': 'one', 'cells': ['A steel key']}],
                'cursor': 0, 'detail': 'You stand beside the counter.',
                'actions': [{'key': 'a', 'label': 'Ask'}], 'hint': 'A ask  Esc/B back'}
        if kind == 'wake':
            return 'wake', {'kind': 'menu', 'body': {**body, 'body_safety': safety}, 'stage': 'archetype',
                            'hint': 'Choose an archetype'}
        return 'menu', body
    if kind == 'lattice':
        return 'lattice', {**sector_views[1]['lat-core'], 'body_safety': safety}
    return kind, body


CLOCK = count(2)


def header_row(model: Any) -> str:
    terminal = FakeTerminal(model.layout.width, model.layout.height)
    model.force_full = model.dirty = True  # Each read is a fresh terminal, a moment later.
    terminal.write(model.render(next(CLOCK))[0])
    return terminal.screen_text().splitlines()[model.layout.header.y]


def zone_with(content: Any, size: tuple[int, int], facts: dict[str, Any]) -> dict[str, Any]:
    body = zone_body(content, *size)
    for key in ('truce', 'heat_until', 'marked_until', 'hunted'):
        body['me'].pop(key, None)
    body['me'].update(facts)
    return body


@pytest.mark.parametrize('size', SIZES)
@pytest.mark.parametrize('state', STATES)
@pytest.mark.parametrize('kind', KINDS)
def test_2b_every_page_header_carries_the_safety_and_threat_words(content, sector_views, size, state, kind):
    facts, words = STATES[state]
    model = display(content, *size)
    model.receive(Frame('view', {'rev': 1, 'kind': 'zone', 'body': zone_with(content, size, facts)}), 1)
    shown_kind, body = page(kind, sector_views, facts['safety'])
    model.receive(Frame('view', {'rev': 2, 'kind': shown_kind, 'body': body}), 1)
    top = header_row(model)
    assert display_width(top) == size[0]
    at = 0
    for word in words:  # Every word, whole and in the zone header's order.
        found = top.find(word, at)
        assert found >= 0, (word, top)
        at = found + len(word)
    for absent in {'TRUCE', 'PvP G5+', 'HEAT', 'MARKED', 'HUNTED'} - {w for word in words for w in (word, *word.split('─'))}:
        assert absent not in top, (absent, top)
    if kind != 'lattice':  # The title leads, whole or cut at a whole word, as a zone name is.
        assert TITLE in top or zone_minimum(TITLE).rstrip('.') in top, top


@pytest.mark.parametrize('size', SIZES)
def test_2b_a_page_header_matches_the_zone_headers_words(content, sector_views, size):
    """The zone header and the page header show the same words, read the same way."""
    facts, words = STATES['all']
    model = display(content, *size)
    model.receive(Frame('view', {'rev': 1, 'kind': 'zone', 'body': zone_with(content, size, facts)}), 1)
    zone_top = header_row(model)
    model.receive(Frame('view', {'rev': 2, 'kind': 'text', 'body': page('text', sector_views, 'contested')[1]}), 1)
    page_top = header_row(model)
    tail = lambda top: top[top.index(words[0]):top.index('HUNTED') + len('HUNTED')]  # noqa: E731
    assert tail(zone_top) == tail(page_top)


def test_2b_the_facts_follow_the_last_zone_view_and_a_new_wake_clears_them(content, sector_views):
    size = SIZES[0]
    model = display(content, *size)
    model.receive(Frame('view', {'rev': 1, 'kind': 'zone', 'body': zone_with(content, size, STATES['all'][0])}), 1)
    model.receive(Frame('view', {'rev': 2, 'kind': 'text', 'body': page('text', sector_views, 'contested')[1]}), 1)
    top = header_row(model)
    assert all(word in top for word in ('TRUCE', 'HEAT', 'MARKED', 'HUNTED')), top
    # Back on the street with the heat over and the keeper satisfied: the next page says so.
    model.receive(Frame('view', {'rev': 3, 'kind': 'zone', 'body': zone_with(
        content, size, {'safety': 'contested', 'truce': 'sable', 'marked_until': '2099-01-01T00:00:00+00:00'})}), 1)
    model.receive(Frame('view', {'rev': 4, 'kind': 'text', 'body': page('text', sector_views, 'contested')[1]}), 1)
    top = header_row(model)
    assert 'MARKED' in top and 'TRUCE' in top and 'HEAT' not in top and 'HUNTED' not in top
    # A new Wake has no previous body, so nothing carries over.
    model.receive(Frame('view', {'rev': 5, 'kind': 'wake', 'body': {
        'kind': 'menu', 'body': page('menu', sector_views, 'safe')[1] | {'title': TITLE}, 'stage': 'archetype',
        'hint': 'Choose an archetype'}}), 1)
    model.body['body'].pop('body_safety', None)
    top = header_row(model)
    assert not any(word in top for word in ('TRUCE', 'HEAT', 'MARKED', 'HUNTED', 'PvP G5+'))


def test_386_a_wake_without_a_body_clears_all_four_facts(content, sector_views):
    """#386 item 2 (review 7498531495, ruled not a defect): a Wake with no
    body_safety has no body, so every remembered fact goes. A Wake that
    carries one keeps that standing body's facts (the 2b cases above)."""
    size = SIZES[0]
    model = display(content, *size)
    model.receive(Frame('view', {'rev': 1, 'kind': 'zone', 'body': zone_with(content, size, STATES['all'][0])}), 1)
    assert all(model.header_facts.get(key) for key in ('truce', 'heat_until', 'marked_until', 'hunted'))
    kind, body = page('wake', sector_views, 'contested')
    body['body'].pop('body_safety')
    model.receive(Frame('view', {'rev': 2, 'kind': kind, 'body': body}), 1)
    assert model.header_facts == {} and model.body_safety is None
    top = header_row(model)
    assert not any(word in top for word in ('TRUCE', 'HEAT', 'MARKED', 'HUNTED', 'PvP G5+')), top


def test_2b_a_pages_own_me_overrides_the_remembered_facts(content, sector_views):
    """The sheet carries the player's live Marked and heat; those win."""
    size = SIZES[0]
    model = display(content, *size)
    model.receive(Frame('view', {'rev': 1, 'kind': 'zone', 'body': zone_with(content, size, STATES['all'][0])}), 1)
    body = page('menu', sector_views, 'contested')[1]
    body['me'] = {'marked_until': None, 'heat_until': None}
    model.receive(Frame('view', {'rev': 2, 'kind': 'menu', 'body': body}), 1)
    top = header_row(model)
    assert 'MARKED' not in top and 'HEAT' not in top and 'HUNTED' in top and 'TRUCE' in top


def test_2b_a_long_title_is_cut_at_a_whole_word_and_no_threat_word_drops(content, sector_views):
    size = SIZES[0]
    model = display(content, *size)
    model.receive(Frame('view', {'rev': 1, 'kind': 'zone', 'body': zone_with(content, size, STATES['all'][0])}), 1)
    long_title = 'The Vantongeren Briefing Room Above The Long Shift Kitchen Counter'
    model.receive(Frame('view', {'rev': 2, 'kind': 'text', 'body': {'title': long_title, 'lines': ['x']}}), 1)
    top = header_row(model)
    assert all(word in top for word in STATES['all'][1]), top
    shown = top[2:top.index('CONTESTED')].strip('─ ')
    assert shown.endswith('...') and long_title.split()[1].startswith(shown.split()[0].rstrip('.')), shown
    assert all(part in long_title.split() for part in shown[:-3].split()), shown  # Whole words only.
    assert WIDE_HANDLE.text in top or 'HUNTED' in top


@pytest.mark.parametrize("size", SIZES)
def test_the_name_on_the_band_follows_the_body(content, sector_views, size):
    model = display(content, *size)
    facts = {"safety": "pocket", "name": "No. 0247"}
    street = zone_with(content, size, facts)
    model.receive(Frame("view", {"rev": 1, "kind": "zone", "body": street}), 1)
    kind, body = page("wake", sector_views, "pocket")
    body["body"]["_draft"] = "Practice"
    model.receive(Frame("view", {"rev": 2, "kind": kind, "body": body}), 1)
    top = header_row(model)
    assert "No. 0247" in top and "Practice" not in top and WIDE_HANDLE.text not in top
    street["me"]["name"] = "Lamp界"
    model.receive(Frame("view", {"rev": 3, "kind": "zone", "body": street}), 1)
    for rev, view in enumerate(("talker", "lattice", "dead", "text"), 4):
        kind, body = page(view, sector_views, "pocket")
        model.receive(Frame("view", {"rev": rev, "kind": kind, "body": body}), 1)
        top = header_row(model)
        assert "Lamp界" in top and "No. 0247" not in top and WIDE_HANDLE.text not in top
        assert display_width(top) == size[0]
    kind, body = page("wake", sector_views, "pocket")
    body["body"].pop("body_safety")
    model.receive(Frame("view", {"rev": 8, "kind": kind, "body": body}), 1)
    top = header_row(model)
    assert "Lamp界" not in top and WIDE_HANDLE.text in top


def test_a_long_wristband_gives_way_to_all_the_threats(content):
    name = "界" * 12
    for size in SIZES:
        model = display(content, *size)
        facts, words = STATES["all"]
        street = zone_with(content, size, {**facts, "name": name})
        model.receive(Frame("view", {"rev": 1, "kind": "zone", "body": street}), 1)
        body = {"title": "Registration at the kitchen", "lines": ["x"]}
        model.receive(Frame("view", {"rev": 2, "kind": "text", "body": body}), 1)
        top = header_row(model)
        assert all(word in top for word in (*words, "Registration")), top
        assert top.count("界") == (0 if size[0] == 80 else 12), top
        assert display_width(top) == size[0]


LEGACY = {
    'truce': ['CONTESTED─TRUCE─PvP G5+'],
    'pvp': ['CONTESTED', 'PvP G5+'],
    'heat': ['SAFE', 'HEAT'],
    'marked': ['CONTESTED', 'PvP G5+', 'MARKED'],
    'hunted': ['OPEN', 'HUNTED'],
    'all': ['CONTESTED─TRUCE─PvP G5+', 'HEAT', 'MARKED', 'HUNTED'],
}


@pytest.mark.parametrize('size', SIZES)
@pytest.mark.parametrize('state', STATES)
@pytest.mark.parametrize('kind', [kind for kind in KINDS if kind != 'lattice'])
def test_2b_legacy_page_header_is_karst_handle_then_the_words(content, sector_views, size, state, kind):
    """Technical lead 7492083493, within P12: `Karst · <handle>  <words>`,
    plain text; the handle is cut first and the words never are. The legacy
    Lattice view draws its own title in that row, so it is left alone."""
    facts, _ = STATES[state]
    model = display(content, *size, enabled=False)
    model.receive(Frame('view', {'rev': 1, 'kind': 'zone', 'body': zone_with(content, size, facts)}), 1)
    shown_kind, body = page(kind, sector_views, facts['safety'])
    model.receive(Frame('view', {'rev': 2, 'kind': shown_kind, 'body': body}), 1)
    top = header_row(model)
    assert top.startswith('┌─ Karst · '), top
    expected = '  '.join(LEGACY[state])
    assert expected in top, (expected, top)
    for absent in {'TRUCE', 'PvP G5+', 'HEAT', 'MARKED', 'HUNTED'} - {w for word in LEGACY[state] for w in (word, *word.split('─'))}:
        assert absent not in top, (absent, top)


def test_2b_legacy_page_header_cuts_the_handle_before_any_word():
    size = SIZES[0]
    info = DoorInfo(Path('unused'), Path(__file__).resolve().parents[2], {'handle': 'H' * 40, 'user_id': 1}, *size, '256', 3600)
    model = Display(info, presentation=False)
    model.receive(Frame('view', {'rev': 1, 'kind': 'text', 'body': {
        'title': TITLE, 'lines': ['x'], 'body_safety': 'contested', 'me': {'truce': 'sable', 'heat_until': 'x',
                                                                          'marked_until': 'x', 'hunted': True}}}), 1)
    top = header_row(model)
    assert '  '.join(LEGACY['all']) in top and 'H' * 40 not in top and 'Karst · H' in top, top


@pytest.mark.parametrize('size', SIZES)
def test_2b_legacy_zone_header_shows_marked_beside_hunted(content, size):
    model = display(content, *size, enabled=False)
    model.receive(Frame('view', {'rev': 1, 'kind': 'zone', 'body': zone_with(
        content, size, {'safety': 'contested', 'marked_until': '2099-01-01T00:00:00+00:00', 'hunted': True})}), 1)
    top = header_row(model)
    assert 'MARKED' in top and 'HUNTED' in top and top.index('MARKED') < top.index('HUNTED'), top
