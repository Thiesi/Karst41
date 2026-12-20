"""Experimental place illustrations, assets §4 and terminal UI §§1, 6."""

from dataclasses import replace
import json
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.content.picture import problems_with
from karst41.content.schema import Picture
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
