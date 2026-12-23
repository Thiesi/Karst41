"""Read the line you missed without moving the live log or sending an action."""

from dataclasses import replace
from typing import Any

import pytest

from karst41.content.loader import ContentTree
from karst41.door.cells import display_width
from karst41.door.model import Display
from karst41.door.present.transcript import Scrollback
from karst41.layout import compute
from karst41.server.protocol import Frame
from tests.character_helpers import create, place
from tests.fake_terminal import FakeTerminal
from tests.server.test_chat import send, social  # noqa: F401
from tests.presentation.test_client_foundations import TIERS, content, display  # noqa: F401


def _read(model: Display, term: FakeTerminal, now: float, key: str = '') -> str:
    if key:
        assert model.key(key, now) == []
    term.write(model.render(now)[0])
    area = model.layout.viewport
    assert term.cell(model.layout.width - 1, model.layout.height - 1) == ' '
    return '\n'.join(term.screen_text().splitlines()[area.y:area.bottom])


def _speech(text: str, speaker: str, role: str) -> dict[str, Any]:
    return dict(kind='speech', channel='zone', speaker=speaker, speaker_role=role, text=text)


@pytest.mark.parametrize('size', [(80, 24), (94, 29), (120, 36), (132, 50)])
@pytest.mark.parametrize('tier', TIERS)
def test_latest_first_and_voices_keeps_the_actual_address(
        content: ContentTree, size: tuple[int, int], tier: str) -> None:
    model, term = display(content, *size, tier), FakeTerminal(*size)
    model.receive(Frame('view', {'rev': 1, 'kind': 'menu', 'body': {'title': 'Under the bass'}}), 0)
    whisper = 'Flax (Loom) -> Rivet界 (Weld): Did you catch that?'
    model.receive(Frame('log', {'lines': [
        *[{'text': f'old {i}.', 'kind': 'system'} for i in range(120)],
        _speech('Rivet界: Was that you?', 'Rivet界', 'caller'),
        _speech('Choir listener: Not me.', 'Choir listener', 'civilian'),
        {'channel': 'zone', 'kind': 'reward', 'text': 'You gain 5 XP.'},
        {'channel': 'zone', 'kind': 'reward', 'text': 'You gain 5 XP.'},
        dict(_speech(whisper, 'Flax', 'caller'), channel='whisper', role='chan_whisper'),
        _speech('Flax nods.', 'Flax', 'caller'),
        {'channel': 'zone', 'kind': 'combat', 'text': 'Flax: A name in a combat report.'},
    ]}), 0)
    page = _read(model, term, 1, 'ctrl-p')
    assert page.count('SCROLLBACK') == 1 and 'Under the bass' in term.screen_text().splitlines()[0]
    assert '> [zone] Rivet界: Was that you?' in page and '" [zone] Choir listener: Not me.' in page
    assert '[whisper] ' + whisper in page and '[zone] Flax nods.' in page
    assert page.count('You gain 5 XP.') == 2 and 'combat report' in page
    latest = model.local_page
    assert latest > 1 and 'old 0.' not in page
    assert 'old 0.' in _read(model, term, 2, 'home')
    _read(model, term, 3, 'pgdn')
    assert model.local_page == 1
    _read(model, term, 4, 'pgup')
    assert model.local_page == 0
    assert _read(model, term, 5, 'end') == page
    voices = _read(model, term, 6, 'v')
    assert 'VOICES' in voices and 'V all entries' in voices and whisper in voices
    assert 'Flax: Flax' not in voices and 'Flax nods.' in voices
    assert 'old ' not in voices and '5 XP' not in voices and 'combat report' not in voices
    assert 'combat report' in term.screen_text()  # The live pane continues.
    assert _read(model, term, 7, 'V') == page
    assert model.key('B', 8) == [] and not model.local and not model.local_lines


def test_a_full_turnover_keeps_the_page_and_filter_across_resize(content: ContentTree) -> None:
    model, term = display(content), FakeTerminal()
    model.receive(Frame('log', {'lines': [
        dict(_speech(f'Flax: message {i}.', 'Flax', 'caller'), id=str(i)) for i in range(500)]}), 0)
    assert 'message 499.' in _read(model, term, 1, 'ctrl-p')
    _read(model, term, 2, 'v')
    _read(model, term, 3, 'pgup')
    page = _read(model, term, 4, 'pgup')
    top = 'Flax: message 455.'
    assert top in page.splitlines()[1] and 'New entries' not in page
    model.receive(Frame('log', {'lines': [
        dict(_speech(f'Flax: later {i}.', 'Flax', 'caller'), id=str(i+500)) for i in range(500)]}), 5)
    held = _read(model, term, 5)
    assert held.splitlines()[1:] == page.splitlines()[1:] and 'New entries' in held
    assert 'later 499.' in term.screen_text() and 'later 499.' not in held
    model.resize(replace(model.info, width=132, height=50))
    term = FakeTerminal(132, 50)
    resized = _read(model, term, 6)
    assert top in resized and 'VOICES' in resized and 'New entries' in resized
    latest = _read(model, term, 7, 'end')
    assert 'later 499.' in latest and 'New entries' not in latest and 'VOICES' in latest
    assert 'later 0.' in _read(model, term, 8, 'home')
    model.receive(Frame('log', {'lines': [dict(model.logs[-1])], 'replay': True}), 9)
    assert 'New entries' not in _read(model, term, 9)
    assert model.key('ctrl-x', 10) == [] and model.confirm_exit
    assert model.key('escape', 11) == [] and not model.confirm_exit and model.local
    assert model.key('escape', 12) == [] and not model.local


def test_a_notice_without_a_log_stamp_and_no_voices(content: ContentTree) -> None:
    model, term = display(content), FakeTerminal()
    assert 'No entries yet.' in _read(model, term, 1, 'ctrl-p')
    assert 'No voices yet.' in _read(model, term, 2, 'v')
    model.receive(Frame('toast', {'text': 'Watch your step.', 'role': 'warning', 'seconds': 8}), 3)
    assert 'New entries' in _read(model, term, 3)
    assert 'No voices yet.' in _read(model, term, 4, 'end')
    assert '[sys] Watch your step.' in _read(model, term, 5, 'V')


def test_fill_from_the_end_keep_a_pair_and_split_only_the_oversize_turn() -> None:
    layout = compute(80, 24)
    count = layout.full_text_area.height
    word = '界e\u0301' * 905
    history = Scrollback((
        _speech(f'Flax: {word}', 'Flax', 'caller'),
        _speech('Rivet: Your shift?', 'Rivet', 'caller'),
        _speech('Clerk: Not tonight.', 'Clerk', 'service'),
        *({'text': 'next'} for _ in range(count - 1)),
    ))
    lines = history.rows(layout)
    rows = [(i // count, line['text']) for i, line in enumerate(lines) if line]
    assert all(display_width(row) <= layout.full_text_area.width - 2 for _, row in rows)
    assert word in ''.join(text.strip() for _, text in rows)
    ask, reply = [n for n, text in rows if 'Your shift?' in text or 'Not tonight.' in text]
    assert ask == reply == rows[-1][0] - 1
    assert sum('next' in text for _, text in rows) == count - 1


def test_the_people_beside_you_hear_the_street_but_not_your_whisper(social: Any) -> None:
    game, a, b = social
    c = game.connect({'user_id': 3, 'handle': 'Third', 'node_name': 'test'})
    create(game, c, name='Gamma')
    place(game, c, 'core-plaza', (13, 5))
    game.core.chat.crew_of = lambda s: 'team' if s.id in {a.session.id, b.session.id} else None
    readers = [(client, display(game.core.world.content), FakeTerminal()) for client in (a, b, c)]
    for client, _, _ in readers:
        game.frames_for(client)

    def read(now: int) -> list[str]:
        result = []
        for client, model, term in readers:
            for frame in game.frames_for(client):
                if frame.type == 'log':
                    model.receive(frame, now)
            term.write(model.render(now)[0])
            result.append(term.screen_text())
        return result

    send(game, a, channel='whisper', target='Beta', text='Just us.')
    address = '[whisper] Alpha (First界) -> Beta (Second界): Just us.'
    left, right, outside = read(1)
    assert address in left and address in right and 'Just us.' not in outside
    assert 'Alpha: Alpha' not in left + right
    send(game, a, channel='crew', text='On shift.')
    send(game, a, channel='say', text='On shift.')
    left, right, outside = read(2)
    for screen in (left, right, outside):
        assert '[say] Alpha: On shift.' in screen and '(x2)' not in screen
    assert '[crew] Alpha: On shift.' in left and '[crew] Alpha: On shift.' in right
    assert '[crew]' not in outside
    game.core.chat.command(a.session, 'say', '/wave Beta', game.clock.now_tick())
    left, right, outside = read(3)
    assert 'You wave at Beta.' in left and 'Alpha: You wave' not in left
    assert 'Alpha waves at you.' in right and 'Alpha: Alpha' not in right
    for client, model, term in readers:
        _read(model, term, 4, 'ctrl-p')
        voices = _read(model, term, 5, 'v')
        assert '[say] Alpha: On shift.' in voices
        if client is c:
            assert '[crew]' not in voices and 'Just us.' not in voices
        else:
            assert address in voices and '[crew] Alpha: On shift.' in voices
