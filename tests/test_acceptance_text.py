"""A picture or earlier log entry must not conceal a cropped reply."""

from scripts.acceptance_text import paragraph


def test_read_consecutive_rows_in_one_column() -> None:
    words = 'Nobody draws. Somebody does, we follow their hands.'
    first, last = 'Nobody draws. Somebody does,', 'we follow their hands.'
    rows = ['│ ▄▀▀▄ │ ' + first + ' │', '│ ▀▄▄▀ │ ' + last + '       │']
    assert paragraph(rows, words) == [first, last]
    assert paragraph(['     ' + words], words) == [words]
    assert not paragraph([rows[0], ' ', rows[1]], words)
    assert not paragraph([rows[0], ' ' + rows[1]], words)
    assert not paragraph([rows[0], rows[1].replace('hands.', 'ha...')], words)
    assert not paragraph([rows[0], rows[0], rows[1].replace('their ', '')], words)
