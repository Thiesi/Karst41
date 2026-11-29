"""#317: the opening's pace grows with each line, and a speaker's label is
its NPC's display name (#316 items 6 and 7, owner 2026-11-28)."""

from dataclasses import replace
from pathlib import Path

from karst41.content import schema as s
from karst41.content.loader import load_content
from karst41.content.validate import validate
from karst41.server.clock import TICK_HZ
from karst41.server.script import GAP_SECONDS, PACE_CHARS_PER_SECOND, PACE_EXTRA_SECONDS, pace_ticks
from tests.harness import HeadlessServer

FIRST = "Open your eyes slowly. The light's cheap and it stays on."


def test_317_pace_is_max_four_seconds_or_chars_over_fifteen_plus_one() -> None:
    """#316 7245343043: max(4 s, chars/15 + 1 s), no advance key."""
    assert (GAP_SECONDS, PACE_CHARS_PER_SECOND, PACE_EXTRA_SECONDS) == (4, 15, 1)
    assert pace_ticks("") == 4 * TICK_HZ
    assert pace_ticks("x" * 45) == 4 * TICK_HZ                    # 45/15 + 1 = 4: the floor holds.
    assert pace_ticks("x" * 60) == 5 * TICK_HZ
    assert pace_ticks("x" * 113) == round((113 / 15 + 1) * TICK_HZ)  # About 8.5 s, as #316 estimates.


def test_317_the_second_line_waits_the_first_lines_own_pace(game: HeadlessServer) -> None:
    client = game.connect()
    game.step(1)
    first = [line for frame in game.frames_for(client) if frame.type == "log"
             for line in frame.data["lines"] if line["kind"] == "speech"]
    assert first and first[0]["text"].endswith(FIRST)
    gap = pace_ticks(FIRST)
    assert gap > GAP_SECONDS * TICK_HZ                               # 57 characters: 4.8 s, not 4.
    game.step(gap - 2)
    assert not [line for frame in game.frames_for(client) if frame.type == "log"
                for line in frame.data["lines"] if line["kind"] == "speech"]
    game.step(3)
    assert [line for frame in game.frames_for(client) if frame.type == "log"
            for line in frame.data["lines"] if line["kind"] == "speech"]


def test_317_behind_another_sources_line_the_gap_stays_four_seconds(game: HeadlessServer) -> None:
    """A bark that set voice_tick after a scripted line: the floor, not the
    scripted line's longer pace."""
    client = game.connect()
    game.step(1)                                                      # 1.1 spoken: its pace is 4.8 s.
    game.step(2)
    session, opening = client.session, game.core.opening
    tick = game.core.clock.now_tick()
    session.voice_tick = tick                                         # Another source spoke just now.
    assert opening.paced[session.id][0] != tick
    speech = next(ln for _, ln in opening.lines.values() if ln.kind == "speech")
    assert opening.quiet(session, speech, tick + GAP_SECONDS * TICK_HZ - 1)
    assert not opening.quiet(session, speech, tick + GAP_SECONDS * TICK_HZ)


def test_317_the_speaker_label_is_the_npcs_display_name(game: HeadlessServer) -> None:
    client = game.connect()
    game.step(1)
    speech = [line for frame in game.frames_for(client) if frame.type == "log"
              for line in frame.data["lines"] if line["kind"] == "speech"]
    assert speech[0]["speaker"] == "Dr. Ilse Vantongeren"
    assert speech[0]["text"] == "Dr. Ilse Vantongeren: " + FIRST
    npcs = game.core.characters.content.npcs
    assert s.script_speaker(npcs, "vantongeren") == "Dr. Ilse Vantongeren"
    assert s.script_speaker(npcs, "okafor") == "Nurse Bea Okafor"
    assert npcs["npc-nurse-okafor-mission"].name == "Nurse Bea Okafor"


def test_317_script_speaker_needs_one_display_name(game: HeadlessServer) -> None:
    npcs = dict(game.core.characters.content.npcs)
    assert s.script_speaker(npcs, "nobody-speaks-this") is None
    npcs["npc-cast-okafor-twin"] = replace(npcs["npc-cast-okafor"], id="npc-cast-okafor-twin", name="Okafor")
    assert s.script_speaker(npcs, "okafor") is None                  # Two names disagree.


def test_317_validator_rejects_a_speaker_no_npc_resolves(repo_root: Path) -> None:
    content = load_content(repo_root/'src/karst41/content')  # A fresh tree: this test edits it.
    script = content.scripts["wake-opening"]
    beat = script.beats[0]
    line = next(ln for ln in beat.lines if ln.kind == "speech")
    orphan = replace(line, id=line.id + "-orphan", speaker="orphan-talker")
    content.scripts["wake-opening"] = replace(script, beats=(replace(beat, lines=(*beat.lines, orphan)), *script.beats[1:]))
    content.dialogue["orphan-talker"] = replace(next(iter(content.dialogue.values())), id="orphan-talker")
    errors = [e for e in validate(content) if "orphan-talker" in str(e)]
    assert any("resolves to no single NPC display name" in str(e) for e in errors), errors


# --- #321: the presentation lead's must-fixes and the technical lead's ruling ---

OLD_44 = ("Work registers your signature sooner: a flat in your own name, and a side, "
          "if one will have you. It isn't personhood. It's a pen.")


def test_321_rows_count_both_renderers_and_the_old_44_fits_only_one() -> None:
    """Old 4.4 with the full name: 2 rows in the presentation renderer, 3 in
    legacy (its "[zone] " tag and two-cell indent)."""
    from karst41.door.log import rows as legacy_rows, wrap
    from karst41.pace import SMALL, rows_80x24
    shown = "Dr. Ilse Vantongeren: " + OLD_44
    assert len(wrap(shown, SMALL.log.width - 2, continuation=0)) == 2
    assert len(legacy_rows([{"channel": "zone", "text": shown}], SMALL.log.width)) == 3
    assert rows_80x24(shown) == 3


def test_321_validator_rejects_a_line_that_fits_presentation_but_not_legacy(repo_root: Path) -> None:
    content = load_content(repo_root/'src/karst41/content')
    script = content.scripts["wake-opening"]
    beats = list(script.beats)
    at, ln = next((i, ln) for i, beat in enumerate(beats) for ln in beat.lines if ln.id == "4.4")
    beats[at] = replace(beats[at], lines=tuple(replace(x, text=OLD_44) if x.id == "4.4" else x for x in beats[at].lines))
    content.scripts["wake-opening"] = replace(script, beats=tuple(beats))
    assert any("line 4.4: 3 log rows at 80x24" in str(e) for e in validate(content))


def test_321_validator_rejects_a_beat_timer_shorter_than_its_paces(repo_root: Path) -> None:
    content = load_content(repo_root/'src/karst41/content')
    script = content.scripts["wake-opening"]
    first = script.beats[0]
    short = tuple(replace(tr, count=12) if tr.name == "seconds" else tr for tr in first.next)
    content.scripts["wake-opening"] = replace(script, beats=(replace(first, next=short), *script.beats[1:]))
    assert any("beat eyes-open: its 12 s timer is shorter than its lines' paces" in str(e) for e in validate(content))


def test_321_a_caller_who_stands_and_reads_hears_1_3(game: HeadlessServer) -> None:
    client = game.connect()
    actor = game.core.characters.sim.avatars[client.session.user_id].actor
    tile = None
    for _ in range(220):                                              # 22 s, never moving.
        game.step()
        tile = tile or actor.position
    assert actor.position == tile
    spoken = game.core.opening.states[client.session.id]["spoken"]
    assert ["1.1", "1.2", "1.3"] == [lid for lid in spoken if lid.startswith("1.")]


def test_321_a_chained_line_keeps_its_delay_only_when_both_fit_the_log(game: HeadlessServer) -> None:
    """The ruling is a rule of the pace, not a case for 9.9: 9.8 (2 rows) and
    9.9 (1 row) fit the 3-row log together; 10.1 and 10.2 (2 rows each) don't."""
    from karst41.pace import LOG_ROWS, chain_keeps_delay, gap_seconds, pace_seconds
    opening = game.core.opening
    shown = {lid: f"{opening.label(opening.lines[lid][1])}: {opening.text(opening.lines[lid][1])}"
             for lid in ("9.8", "9.9", "10.1", "10.2")}
    assert LOG_ROWS == 3
    assert chain_keeps_delay(shown["9.8"], shown["9.9"]) and opening.chained_fit(opening.lines["9.9"][1])
    assert not chain_keeps_delay(shown["10.1"], shown["10.2"]) and not opening.chained_fit(opening.lines["10.2"][1])
    assert gap_seconds("x" * 120, chained_fit=True) == GAP_SECONDS
    assert gap_seconds("x" * 120) == pace_seconds("x" * 120) > GAP_SECONDS
    assert not opening.chained_fit(opening.lines["1.2"][1])           # Not chained: the pace rule.
