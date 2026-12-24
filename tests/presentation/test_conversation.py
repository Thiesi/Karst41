"""UI §§2.5 and 3. Hold a conversation without hearing it twice."""

from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.door.present import chrome
from karst41.server.protocol import Frame
from tests.presentation.test_plaza import press
from tests.presentation.test_two_shifts import foot


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2]/'src/karst41/content')


@pytest.mark.parametrize('size', [(80, 24), (94, 29), (120, 36), (132, 50)])
def test_a_turn_is_printed_once_and_never_cut_from_replay(
        city: ContentTree, size: tuple[int, int]) -> None:
    r = foot(city, (39, 10), size)
    assert 'Keep your voice' in press(r, 'e')
    screen = press(r, 'A')
    page, d = r.display.body, r.display
    ask = 'What are you listening for?'
    reply = 'Under the bass.'
    assert screen.count(ask) == screen.count(reply) == 1
    assert screen.index(ask) < screen.index(reply)
    assert '[A]' in screen and 'Esc/B' in screen
    latest = {line['id']: line for line in d.logs}
    assert ask in latest[page['asked']]['text']
    assert reply in latest[page['said']]['text']
    assert {latest[page[k]]['_seq'] for k in ('asked', 'said')} <= d.log_whole
    assert not d.missed_sent
    # A caller or a second actor saying the same thing is a separate line.
    echo = dict(latest[page['said']], id='another', speaker_role='caller', text='Under the bass.')
    d.receive(Frame('log', {'lines': [echo]}), r.now())
    r.advance()
    r.advance()
    assert r.screen().count(reply) == 2
    press(r, 'ctrl-p')
    assert d.local and d.local['title'] == 'SCROLLBACK'
    transcript = ' '.join(line['text'] for line in d.local_lines if isinstance(line, dict))
    assert transcript.index(ask) < transcript.index(reply)
    assert transcript.count(reply) == 2
    press(r, 'escape')
    press(r, 'escape')
    assert r.display.kind == 'zone'
    assert any(reply in line['text'] and line['id'] == page['said'] for line in d.logs)


def test_opening_read_back_counts_only_words_in_full_view(city: ContentTree) -> None:
    r = foot(city, (39, 10))
    press(r, 'e')
    press(r, 'a')
    d = r.display
    # Older server or missing picture. Do not remove the speech from the
    # log, even if a stale menu carries the same identifier.
    d.paint.pictures.sources = {}
    d.body.pop('portrait')
    d.dirty = True
    r.advance()
    r.advance()
    assert r.screen().count('Under the bass.') == 2
    # Poor fit. A whole other line between this speaker and the newest
    # broadcast has never been drawn and still needs the read-back hint.
    d.receive(Frame('log', {'lines': [
        {'kind': 'speech', 'speaker': 'Announcer', 'speaker_role': 'service',
         'channel': 'zone', 'text': 'A long forecast. ' * 14, 'id': 'voice'},
        {'kind': 'danger', 'channel': 'system', 'text': 'Leave the tracks.'}]}), r.now())
    r.advance()
    r.advance()
    rendered = r.screen()
    assert 'Leave the tracks.' in rendered and 'A long forecast.' not in rendered
    assert d.missed_sent


def line(text: str, second: int, kind: str = 'system', **extra: Any) -> dict[str, Any]:
    return {'kind': kind, 'text': text, 'at': f'2026-10-30T12:00:{second:02}+00:00',
            '_arrived': second, **extra}


def test_392_job_records_stay_on_the_right_side_of_their_receipts() -> None:
    msg = 'Objective recorded.'
    messages = [line(msg, 1), line('Okafor: Wait.', 2, 'speech', speaker='Okafor'),
                line('She opens the drawer.', 2, 'place', receipt=True), line(msg, 2)]
    rows = chrome.visible_rows(messages, 78, 3, 2.)
    assert [s for _, s, _ in rows] == ['Okafor: Wait.', 'She opens the drawer.', msg]
    assert [entry.shown for entry in chrome.digest(messages + [line(msg, 12)])] == [
        msg, 'Okafor: Wait.', 'She opens the drawer.', msg + ' (x2)']
    assert len(chrome.digest(messages + [line(msg, 13)])) == 5
    assert len(chrome.digest([line(msg, 1), line(msg, 1, script='1.1'), line(msg, 2, script='1.2')])) == 3
    assert len(chrome.digest([line(msg, 1, 'place'), line(msg, 2, 'place', receipt=True)])) == 2
