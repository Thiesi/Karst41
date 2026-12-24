"""Read a complete paragraph in one column of a captured terminal."""

from collections.abc import Sequence


def paragraph(rows: Sequence[str], expected: str) -> list[str]:
    """Keep the text beside the illustration, even when the column moves.

    Look for the first word and require consecutive, aligned rows through
    the last word. An ellipsis, a missing row or text elsewhere on the
    screen cannot supply a missing part. Caller selects the page or pane.
    """
    words = expected.split()
    if not words:
        return []
    for i, row in enumerate(rows):
        x = row.find(words[0])
        while x >= 0:
            parts: list[str] = []
            used = 0
            for line in rows[i:]:
                part = line[x:].rstrip(' │║')
                tokens = part.split()
                if not tokens or part.startswith(' ') or tokens != words[used:used + len(tokens)]:
                    break
                parts.append(part)
                used += len(tokens)
                if used == len(words):
                    return parts
            x = row.find(words[0], x + 1)
    return []
