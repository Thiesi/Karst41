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
@pytest.mark.parametrize("mirror", (True, False))
def test_art_4_a_cutout_keeps_the_current_light_and_letters(tier: str, mirror: bool) -> None:
    from karst41.door.cells import Cell
    from karst41.door.present.crowd import silhouette
    from karst41.door.present.pictures import colour, pair

    cut = Picture("figure-coat", INKS, ("aaba", "bbba"), cutout="a", night=SAMPLE.night)
    sources = {cut.id: cut}
    book = Pictures(tier, sources)
    assert not problems_with(cut)
    for night in (True, False, True):
        for back in ("b", "c"):
            road = colour(INKS[back], tier)
            coat = colour(cut.night["b"] if night else INKS["b"], tier)
            bg = Cell(*pair(road, road, tier))
            buf = CellBuffer(80, 24)
            for x in range(4):
                buf.overlay(x, 10, bg)
            # Solid third column, two transparent shoulders, empty last column.
            buf.put(2 if mirror else 1, 10, 'S')
            sign = buf.cells[10][2 if mirror else 1]
            silhouette(buf, book, Rect(0, 0, 4, 11), cut.id, 2, mirror, night)
            expected = [Cell(*pair(road, coat, tier)), sign, Cell(*pair(coat, coat, tier)), bg]
            assert buf.cells[10][:4] == (expected[::-1] if mirror else expected)
    stencil = book.stencil(cut.id, 11, False)
    assert stencil is book.stencil(cut.id, 11, False)
    sources[cut.id] = replace(cut, rows=("abba", "abba"))
    assert stencil != book.stencil(cut.id, 11, False)


def test_art_4_only_eight_small_public_figures_stay_in_the_album() -> None:
    cut = Picture("figure-0", INKS, ("ba", "ab"), cutout="a")
    sources = {f"figure-{i}": replace(cut, id=f"figure-{i}") for i in range(9)}
    book = Pictures("16", sources)
    first = book.stencil(cut.id, 11, False)
    for name in sources:
        assert book.stencil(name, 11, False)
    assert len(book._figures) == 8
    assert first is not book.stencil(cut.id, 11, False)
    large = replace(cut, id="figure-large", rows=("a" * 160, "b" * 160))
    sources[large.id] = large
    assert book.stencil(large.id, 11, False)
    assert all(pic is not large for pic, _ in book._figures.values())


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


def test_only_black_collisions_in_ansi_portraits_get_a_shadow() -> None:
    inks = {'a': (0, 232, '#090915'), 'b': (0, 235, '#202133'), 'c': (0, 52, '#411b28'),
            'd': (0, 59, '#574f57'), 'e': (11, 222, '#fcd773')}
    face = Picture('face-look', inks, ('abcbde', 'abcada'))
    elsewhere = replace(face, id='scene-shade')
    for tier in ('16', '256', 'truecolor'):
        book = Pictures(tier, {p.id: p for p in (face, elsewhere)})
        wall = book.get(elsewhere.id, 1)
        card = book.get(face.id, 1)
        assert wall and card
        if tier != '16':
            assert card.cells == wall.cells
            continue
        row = card.cells[0]
        assert ''.join(c.glyph for c in row) == ' ▒▓░▓▀'
        assert [c.style.fg for c in row[1:5]] == [4, 5, 4, 8]
        assert all(c.style.bg == 0 for c in row)
        assert all(c.glyph == ' ' for c in wall.cells[0][:5])
        assert row[5] == wall.cells[0][5]


@pytest.mark.parametrize("tier", ("16", "256", "truecolor"))
def test_short_portraits_keep_the_eyes_and_the_reserved_corner(tier: str) -> None:
    people = {f"face-{i}": Picture(f"face-{i}", INKS, ("a"*32,)*13 + ("b"*32,) + ("a"*32,)*20)
              for i in range(10)}
    book = Pictures(tier, people)
    for name in people:
        for h in (6, 8, 10):
            canvas = CellBuffer(21, h + 1)
            assert book.portrait(canvas, name, Rect(0, 0, 20, h))
            assert any(cell.glyph in "▀▄" for row in canvas.cells for cell in row)
            assert canvas.screen_text().splitlines()[-1].strip() == ""
            if tier == "16":
                assert all(cell.style.bg < 8 for row in canvas.cells for cell in row)
        assert not book.portrait(canvas, name, Rect(0, 0, 20, 5))
        assert not book.portrait(canvas, name, Rect(0, 0, 15, 10))
        original = book.get(name, 17)
        assert original and original.width == 32 and original.height == 18
        assert len(book._cache) <= 8


@pytest.mark.parametrize("tier", ("16", "256", "truecolor"))
def test_a_held_letter_uses_the_same_sign_in_both_sizes_but_never_the_cache(tier: str) -> None:
    pic = replace(SAMPLE, rows=SAMPLE.rows * 4, small=SAMPLE.rows,
                  lettering=((0, 0, "A C", "a", "b"),), small_lettering=((1, 0, "A C", "a", "b"),))
    book = Pictures(tier, {pic.id: pic})
    for height in (2, 8):
        art = book.get(pic.id, height)
        assert art and "A C" in art.screen_text()
        buf = CellBuffer(10, height+1)
        for fill, words in (((1, "B"), "ABC"), ((0, "X"), "A C"),
                            ((1, "\x1b"), "A C"), (None, "A C")):
            assert book.draw(buf, pic.id, Rect(0, 0, 10, height), fill_blank=fill)
            assert words in buf.screen_text() and "A C" in art.screen_text()
    label = replace(pic, lettering=((0, 0, "{name}  ", "a", "b"),))
    assert label.blank(6, small=False) is None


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
    # A caller's welcome also carries key bindings, palette and session
    # details. Keep at least 8 KiB spare for those and other header changes.
    assert MAX_FRAME - len(raw) >= 8192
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


def test_public_album_packs_inks_and_decodes_previous_rows() -> None:
    from karst41.picture import album

    book = album({"sample": SAMPLE})
    sample = book["sample"]
    assert sample["inks"] == "ae5665efceb4110e2434cbdefcd773"
    assert sample["night"] == "b0e8101011"
    assert sample["lettering"] == SAMPLE.lettering
    assert "scan" in sample and "rows" not in sample and "small" not in sample
    assert from_wire(json.loads(json.dumps(book))) == from_wire({"sample": vars(SAMPLE)}) == {"sample": SAMPLE}


def test_ink_fields_are_bounded_distinct_and_plain_text() -> None:
    from karst41.picture import album

    inks = {chr(i): (15, 255, "#FeaCb0") for i in range(32, 127)}
    book = {"all": Picture("all", inks, (" !", "~#"), night=inks), "sample": SAMPLE}
    packet = album(book)
    assert from_wire(json.loads(json.dumps(packet))) == book
    # Previous packed-scan peers with uncompressed ink tables.
    packed = album({"sample": SAMPLE})
    packed["sample"].update(inks=SAMPLE.inks, night=SAMPLE.night)
    assert from_wire(packed) == {"sample": SAMPLE}
    for bad in ("", "b0e810101", "b0e81010111", "b0e8101011"*2, "b0e8101011"*96,
                "b0e810101Z", "界0e8101011", "\x1b0e8101011", "f0e8101011"):
        packet["sample"]["night"] = bad
        assert from_wire(packet) == {"all": book["all"]}


def test_only_one_complete_bounded_stream_of_ink_keys_per_picture() -> None:
    from base64 import b64encode
    import zlib
    from karst41.picture import DRAWING_BYTES, album

    other = replace(SAMPLE, id="other")
    packed = album({"sample": SAMPLE, "other": other})
    valid = zlib.compress(b"aa\nbb\n\n")
    for broken in (None, "\x80", "@@", *(b64encode(b).decode("ascii") for b in (
            b"no stream", valid[:-1], valid + b"x", valid+valid,
            zlib.compress(b"a" * (DRAWING_BYTES + 1)), zlib.compress(b"aa\nbb"),
            zlib.compress(b"aa\nbb\n\n\n\n"), zlib.compress(b"\x1b\nb\n\n"),
            zlib.compress(b"aa\n\xffb\n\n")))):
        packed["sample"]["scan"] = broken
        assert from_wire(packed) == {"other": other}


def test_album_uses_a_short_window_only_if_it_helps_and_still_round_trips() -> None:
    from base64 import b64decode
    import zlib
    from karst41.picture import LOCAL_WINDOW_BITS, album

    assert 1 << LOCAL_WINDOW_BITS == 512
    content = load_content(Path(__file__).resolve().parents[2] / "src/karst41/content")
    pictures = content.pictures
    packed = album(pictures)
    assert from_wire(packed) == pictures
    for name, picture in pictures.items():
        raw = ("\n".join(picture.rows) + "\n\n" + "\n".join(picture.small)).encode("ascii")
        scan = b64decode(packed[name]["scan"], validate=True)
        assert zlib.decompress(scan) == raw
        assert len(scan) <= len(zlib.compress(raw, 9))


def test_full_size_plates_and_total_scanline_limit() -> None:
    from karst41.picture import ALBUM_BYTES, DRAWING_BYTES, album

    rows = ("a"*160,) * 80
    book = {f"long-{i}": replace(SAMPLE, id=f"long-{i}", rows=rows, small=rows)
            for i in range(ALBUM_BYTES // DRAWING_BYTES)}
    assert from_wire(album(book)) == book
    extra = {"extra": replace(book["long-0"], id="extra")}
    assert album(book | extra) == {}
    assert from_wire(album(book) | album(extra)) == book


def test_shared_inks_preserve_literal_colours_and_reject_broken_references() -> None:
    from karst41.picture import INK_COUNT, SWATCHES, album

    originals = {f'sheet-{n}': replace(SAMPLE, id=f'sheet-{n}') for n in range(10)}
    packet = json.loads(json.dumps(album(originals)))
    assert 'swatches' in packet['$'] and 'indexed' in packet['sheet-0']
    assert from_wire(packet) == originals
    rest = {k: v for k, v in originals.items() if k != 'sheet-0'}
    other = album({'sample': SAMPLE})
    for table in (None, '', 'F', 'g'*9, '0'*9*(SWATCHES+1), ['0'*9]):
        packet_bad = {**packet, '$': {'swatches': table}, **other}
        assert from_wire(packet_bad) == {'sample': SAMPLE}
    assert from_wire({k: v for k, v in packet.items() if k != '$'}) == {}
    sample = packet['sheet-0']
    for value in (None, '', 'a000', ('a000', 0), ('a000',), ('a000', '', ''), ('a000b001c002', 'aZZZ'),
                  ('a000b001c002', 'bFFF'), ('a000b001c002', 'q001'), ('a000b001c002', 'b000b001'),
                  ('a000b001c002', 'b00'), ('a000b001c002', '界000'), ('a000b001c002', 'b000'*(INK_COUNT+1))):
        assert from_wire(packet | {'sheet-0': sample | {'indexed': value}}) == rest
    for extra in ({'inks': {}}, {'night': 'a000000000'}):
        assert from_wire(packet | {'sheet-0': sample | extra}) == rest
    # Malformed literal fields are still tested as literal fields.
    for bad in ("", "b0e810101", "b0e81010111", "b0e8101011"*2, "b0e8101011"*96,
                "b0e810101Z", "界0e8101011", "\x1b0e8101011", "f0e8101011"):
        assert not from_wire({'sample': other['sample'] | {'night': bad}})


def test_palette_pairs_reach_the_last_colour_and_reject_invalid_ink() -> None:
    from karst41.picture import INK_COUNT, SWATCHES, _indexed, _reference

    table = tuple((n % 16, n % 256, f"#{n:06x}") for n in range(SWATCHES))
    strokes = {key: table[n] for key, n in zip("!a:b~ ", (0, 63, 64, 255, 256, 4095))}
    line = _reference(strokes, {ink: n for n, ink in enumerate(table)})
    assert line.startswith('!:!AA') and line.endswith(" __")
    assert _indexed(line, table) == strokes
    assert _indexed("!000a03f:040b0FF~100 fff", table) == strokes
    for bad in ("!:", line[:-1], line + "!", "!:aABaAC", "!:a+1", "!:a@@", "!:界AA",
                "!:aBA", "!:\x1bAB", "!:" + "aAA" * (INK_COUNT+1)):
        with pytest.raises(ValueError):
            _indexed(bad, table[:64])


def test_keyed_album_checks_one_version_and_still_reads_earlier_servers() -> None:
    from karst41.picture import album
    originals = {f'sheet-{n}': replace(SAMPLE, id=f'sheet-{n}') for n in range(10)}
    packet = json.loads(json.dumps(album(originals)))
    header = packet['$']
    sample = packet['sheet-0']
    assert header['keyed'] == SAMPLE.schema and 'schema' not in sample and 'id' not in sample
    assert from_wire(packet) == originals
    old = {k: {'id': k, 'schema': SAMPLE.schema, **v} for k, v in packet.items() if k != '$'}
    old['$'] = {'swatches': header['swatches']}
    assert from_wire(old) == originals
    for bad in (None, True, 0, '1', 42):
        assert not from_wire(packet | {'$': header | {'keyed': bad}})
    literal = album({'sample': SAMPLE})
    assert from_wire(packet | literal) == originals | {'sample': SAMPLE}
    rest = {k: v for k, v in originals.items() if k != 'sheet-0'}
    for extra in ({'id': 'wrong'}, {'schema': True}, {'id': 'sheet-0', 'schema': SAMPLE.schema}):
        assert from_wire(packet | {'sheet-0': sample | extra}) == rest
    assert from_wire(album(originals | {'wrong': SAMPLE})) == originals


@pytest.mark.parametrize("tier", ("256", "truecolor"))
def test_6_a_flat_wash_joins_its_edges_without_changing_either_pixel(tier: str) -> None:
    from itertools import product

    from karst41.door.cells import Cell
    from karst41.door.present.crowd import light
    from karst41.door.present.pictures import colour, compose, pair

    # Every possible pair and both neighbours. Compare actual light,
    # including a transition through the same two inks upside down.
    pixels = {key: colour(value, tier) for key, value in INKS.items()}
    for a, b, c, d, e, f in product(INKS, repeat=6):
        top = a + b + c
        bottom = d + e + f
        card = compose(Picture("sample", INKS, (top, bottom)), tier, False, False)
        assert [light(cell) for cell in card.cells[0]] == [
            (pixels[x], pixels[y]) for x, y in zip(top, bottom)]
    strip = compose(Picture("sample", INKS, ("bbabb", "babbb")), tier, False, False)
    assert "".join(c.glyph for c in strip.cells[0]) == " ▄▀  "
    assert len({c.style for c in strip.cells[0]}) == 1
    assert strip.full().count(b"m") < 4
    rgb = (247, 211, 55)
    assert light(Cell(*pair(7, rgb, "truecolor"))) == (7, rgb)
    assert light(Cell(*pair(rgb, 7, "truecolor"))) == (rgb, 7)
