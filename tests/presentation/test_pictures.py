"""Experimental place illustrations, assets §4 and terminal UI §§1, 6."""

from dataclasses import replace
import json
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.picture import Picture, from_wire, problems_with
from karst41.door.cells import CellBuffer, display_width
from karst41.door.present.pictures import Pictures
from karst41.layout import Rect
from tests.fake_terminal import FakeTerminal

INKS = {"a": (14, 86, "#65efce"), "b": (4, 17, "#0e2434"), "c": (11, 222, "#fcd773")}
SAMPLE = Picture("sample", INKS, ("aaac", "bbaa", "baab", "aaaa"), ("cccc", "ccaa"),
                 night={"b": (0, 232, "#101011")}, lettering=((1, 0, "OK", "a", "b"),))


@pytest.mark.parametrize("tier", ("16", "256", "truecolor"))
def test_art_4_at_two_distances_including_ansi_bright_foregrounds(tier: str) -> None:
    book = Pictures(tier, {"sample": SAMPLE})
    assert not problems_with(SAMPLE)
    full = book.get("sample", 12)
    assert full is not None
    assert full.screen_text().splitlines()[0][1:3] == "OK"
    assert book.get("sample", 12) is full
    assert book.get("sample", 12, night=True) is not full
    assert not book.draw(full, "../unknown", Rect(1, 0, 1, 1))
    # A shorter drawing uses the independently drawn compact strip.
    tall = replace(SAMPLE, rows=SAMPLE.rows * 4)
    short = Pictures(tier, {"sample": tall}).get("sample", 3)
    assert short and short.height == 2  # Plus the unpainted guard row.
    for drawing in (full, short):
        if tier == "16":
            assert all(cell.style.bg < 8 for row in drawing.cells for cell in row)
        assert all(cell.glyph in " ▀▄█OK" for row in drawing.cells for cell in row)


def test_art_4_rejects_bad_scanlines_inks_and_text() -> None:
    for picture in (
        replace(SAMPLE, rows=()), replace(SAMPLE, rows=("aa",)),
        replace(SAMPLE, rows=("aa", "a")), replace(SAMPLE, rows=("ab", "az")),
        replace(SAMPLE, small=("a"*161,) * 2),
        replace(SAMPLE, inks={"a": (16, 86, "#ff0099")}),
        replace(SAMPLE, inks={"a": (1, 256, "#ff0099")}),
        replace(SAMPLE, night={"z": (2, 43, "#22aa97")}),
        replace(SAMPLE, night={"a": (2, 43, "#22aa9x")}),
        replace(SAMPLE, lettering=((0, 0, "\x1b[A", "a", "b"),)),
        replace(SAMPLE, lettering=((3, 0, "OK", "a", "b"),)),
    ):
        assert problems_with(picture)


def test_art_4_bad_illustration_is_a_content_diagnostic(tmp_path: Path) -> None:
    folder = tmp_path / "pictures"
    folder.mkdir()
    (folder / "test.json").write_text(json.dumps({
        "id": "test", "inks": {}, "rows": ["??", "??"]
    }), encoding="utf-8")
    tree = load_content(tmp_path)
    assert "test" not in tree.pictures
    assert any("unknown ink" in str(problem) for problem in tree.load_problems)


@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
def test_ui_6_cut_through_wide_glyphs_and_reserved_corner(size: tuple[int, int]) -> None:
    w, h = size
    source = CellBuffer(12, 4)
    source.put(0, 0, "界CD界")
    source.put(0, 1, "X界Y")
    buf = CellBuffer(w, h)
    buf.put(1, 2, "界EF界")
    buf.blit(source, 1, 0, 2, 2, 4, 1)
    assert buf.screen_text().splitlines()[2][1:7] == "  CD  "
    buf.blit(source, 0, 1, w-3, h-1, 7, 2)
    assert buf.cells[-1][-1].glyph == " "
    assert buf.cells[-1][-2].glyph == " "
    term = FakeTerminal(w, h)
    term.write(buf.full())
    assert all(display_width(line) == w for line in buf.screen_text().splitlines())
    assert term.screen_text().splitlines()[2][1:7] == "  CD  "


def test_public_album_survives_the_real_frame_and_falls_back_when_oversized() -> None:
    from karst41.door.doorinfo import DoorInfo
    from karst41.door.model import Display
    from karst41.server.protocol import MAX_FRAME, decode, encode
    from tests.harness import HeadlessServer

    content = load_content(Path(__file__).resolve().parents[2] / "src/karst41/content")
    game = HeadlessServer(content)
    caller = game.connect()
    welcome = game.frames_for(caller)[0]
    assert welcome.type == "welcome"
    raw = encode(welcome)
    assert len(raw) < MAX_FRAME
    decoded = decode(raw[4:], "server")
    door = Display(DoorInfo(Path("."), Path("."), caller.session.door_info, 80, 24, "256", 600))
    door.receive(decoded, 0)
    assert door.paint.pictures.sources == content.pictures
    assert door.paint.pictures.get("sodium-tin-halo", 10)
    assert not any(key in decoded.data for key in ("zones", "npcs", "objects"))

    game.core.pictures = {str(n): vars(SAMPLE) for n in range(1200)}
    small = game.frames_for(game.connect())[0]
    assert small.type == "welcome" and "pictures" not in small.data
    door.receive(decode(encode(small)[4:], "server"), 1)
    assert not door.paint.pictures.sources


@pytest.mark.parametrize("changes", [
    {"id": "../sample"}, {"schema": True}, {"foreground": [False]}, {"inks": None},
    {"inks": {"a": [1.1, 2, "red"]}}, {"cutout": []}, {"rows": [1, False]},
    {"lettering": [[0, 0, "\x1b[A", "a", "b"]]}, {"lettering": [[1, "b"]]},
    {"small": "aabb"}, {"night": "blue"}, {"rows": ["aa", "b"]},
])
def test_one_bad_drawing_never_takes_out_the_rest(changes: dict[str, object]) -> None:
    other = replace(SAMPLE, id="other")
    assert from_wire({"sample": vars(SAMPLE) | changes, "other": vars(other)}) == {"other": other}
