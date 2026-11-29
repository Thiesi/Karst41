"""#317: the opening's speech pace, shared by its runner and the validator.

- A scripted line is followed by a gap of max(4 s, characters/15 + 1 s) of
  its spoken text, the speaker's name not counted (owner, #316 7245343043).
- A chained line (its `after` is the line just spoken) keeps its authored
  delay when the two fit the 80x24 log together: the earlier line stays on
  screen and readable, so only the four-second floor applies and the chain's
  own delay (its due time) governs. Otherwise the earlier line's pace applies
  (technical lead's ruling on #321, 2026-11-29).
- "Fit the log together" counts rows in both renderers at 80x24 and takes
  the larger: the presentation log's guttered width, and the legacy log's
  full width with its "[channel] " tag and two-cell continuation indent.
"""

from __future__ import annotations

from karst41.layout import compute

GAP_SECONDS = 4  # The floor, and the gap after any other source's line.
PACE_CHARS_PER_SECOND = 15  # #317 (owner, #316 7245343043): reading time per line.
PACE_EXTRA_SECONDS = 1
SMALL = compute(80, 24)
LOG_ROWS = SMALL.log.height  # Three at 80x24.


def pace_seconds(text: str) -> float:
    """The gap after a scripted line: max(4 s, characters/15 + 1 s)."""
    return max(GAP_SECONDS, len(text) / PACE_CHARS_PER_SECOND + PACE_EXTRA_SECONDS)


def rows_80x24(text: str, channel: str = "zone") -> int:
    """Log rows a shown line takes at 80x24: the larger of the two renderers.
    `text` is the whole shown text, with the speaker's name if it has one."""
    from karst41.door.log import rows as legacy_rows, wrap
    presentation = len(wrap(text, SMALL.log.width - 2, continuation=0))
    legacy = len(legacy_rows([{"channel": channel, "text": text}], SMALL.log.width))
    return max(presentation, legacy)


def chain_keeps_delay(lead: str, follower: str) -> bool:
    """A chained line keeps its authored delay when both shown lines fit the
    80x24 log together (texts with their speaker names)."""
    return rows_80x24(lead) + rows_80x24(follower) <= LOG_ROWS


def gap_seconds(lead_text: str, *, chained_fit: bool = False) -> float:
    """The gap after a scripted line before the next speech line."""
    return GAP_SECONDS if chained_fit else pace_seconds(lead_text)
