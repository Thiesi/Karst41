"""#194: the cheaper ViewStore diff sends byte-identical frames (tests/view_equivalence.py)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import load_content
from karst41.server.protocol import Frame, ProtocolError
from karst41.server.views.delta import Measure, ViewStore, _payload, _size, changes
from tests.character_helpers import create, place
from tests.harness import HeadlessServer
from tests.view_equivalence import checking, reference_changes


SAMPLES: list[Any] = [
    None, True, False, 0, -7, 2**63, 1.5, -0.0, 1e-12, 3.0, "", "plain", "ünïcödé ✓ 界", "quote \" back \\ tab \t nl \n",
    "\u0001\u001f control", [], {}, [1, [2, [3, []]]], (1, "two", 3.0), {"a": {"b": {"c": [1, 2, {"d": None}]}}},
    {1: "int key", 2.5: "float key", True: "bool key", None: "none key"}, {"~/odd": [{"x": -1}] * 3},
    [{"op": "add", "path": "/姓名", "value": [-113, 0, False, None]}, {"背": [True, -3.2]}, "a"],
    [10, {"label": "話"}, None, [3, 5, ""]],
]


@pytest.mark.parametrize("value", SAMPLES, ids=[repr(v)[:30] for v in SAMPLES])
def test_measure_is_the_exact_compact_json_length(value: Any) -> None:
    measure = Measure()
    assert measure(value) == _size(value)
    assert measure(value) == _size(value), "a memo hit returns the same size"
    assert measure.replacement("/a~0b/1", value) == _size([{"op": "replace", "path": "/a~0b/1", "value": value}])
    assert not measure.nonfinite


def test_measure_flags_a_nan_as_encode_would_refuse_it() -> None:
    measure = Measure()
    assert measure([1, {"x": math.nan}]) == _size([1, {"x": math.nan}])
    assert measure.nonfinite
    measure = Measure()
    with_nan = [{"x": 1}, {"z": [float("inf")]}]
    assert measure(with_nan) == _size(with_nan)
    assert measure.nonfinite
    store = ViewStore()

    class Session:
        view_revision, needs_full_view = 1, False
    store.previous = {"kind": "zone", "body": {"x": 1}}
    with pytest.raises(ProtocolError, match="invalid JSON payload"):
        store.frames(Session(), {"x": math.inf})


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_previously_measured_delta_still_rejects_bad_numbers(bad: float) -> None:
    ops = [{"op": "replace", "path": "/body/amount", "value": {"price": bad}}]
    m = Measure()
    assert m(ops) == _size(ops) and m.nonfinite
    with pytest.raises(ProtocolError, match="invalid JSON payload"):
        _payload(Frame("delta", {"rev": 2, "base": 1, "ops": ops}), m)


def test_one_child_and_nested_replacements_keep_the_exact_wire_choice() -> None:
    # Include escaped paths, a deep replacement that is only one operation,
    # and [value] where the two encodings cost exactly the same.
    for key in ("", "value", "¥界", 'quote"\\\t', "~~/", "x/y", "~~~~~"):
        for n in (1, 2, 10, 11, 120):
            for left, right in ((1, 2), (None, -100), ("", []), ([0], [1]), (None, {key: -1})):
                old = [0] * (n - 1) + [left]
                new = [0] * (n - 1) + [right]
                for a, b in ((old, new), ({key: left}, {key: right}), ({key: old}, {key: new})):
                    path = "/body/tiles/0"
                    assert changes(a, b, path) == reference_changes(a, b, path)


def test_sparse_tile_edits_keep_the_same_choice_at_each_cost_boundary() -> None:
    for path in ("/body/tiles/0", '/body/兼"\\\t/123', "/body/~0~1", "/" + "x" * 123):
        for width in (2, 9, 10, 11, 24, 25, 26, 27, 28, 29, 55, 107, 132):
            for count in range(2, min(width, 5) + 1):
                old = [0] * width
                for cell in (1, -2, 10**50, True, {"a": 0}):
                    new = old.copy()
                    new[-count:] = [cell] + [-1] * (count - 1)
                    assert changes(old, new, path) == reference_changes(old, new, path)


def test_changes_matches_the_reference_on_nested_edits() -> None:
    old = {"kind": "zone", "body": {"tiles": [[1, 2, 3], [4, 5, 6]], "actors": [{"id": "a", "x": 1}], "me": {"hp": 9}}}
    for new in (
        {"kind": "zone", "body": {"tiles": [[1, 2, 3], [4, 9, 6]], "actors": [{"id": "a", "x": 2}], "me": {"hp": 9}}},
        {"kind": "zone", "body": {"tiles": [[7, 7, 7], [7, 7, 7]], "actors": [], "me": {"hp": 8, "new": True}}},
        {"kind": "zone", "body": {"tiles": [[1, 2, 3]], "actors": [{"id": "b", "x": 1}], "extra": "x"}},
    ):
        assert json.dumps(changes(old, new)) == json.dumps(reference_changes(old, new))


@pytest.fixture(scope="module")
def content() -> Any:
    return load_content(Path(__file__).parents[2] / "src/karst41/content")


@pytest.mark.parametrize("size", [(80, 24), (132, 50)], ids=["80x24", "132x50"])
def test_a_long_walk_sends_byte_identical_frames(content: Any, size: tuple[int, int]) -> None:
    """S11-style: a caller stands among NPCs in the plaza, then walks the hubs, at both sizes."""
    width, height = size
    with checking() as counts:
        before, deltas = counts["calls"], counts["deltas"]
        game = HeadlessServer(content, character_state={})
        client = game.connect({"user_id": 1, "handle": "Walker", "node_name": "test"}, width=width, height=height)
        create(game, client, name="Walker")
        place(game, client, "core-plaza", (20, 6))
        game.frames_for(client)
        game.step(80)  # Standing: NPCs move, the view changes, the caller doesn't.
        keys = ["l", "l", "j", "j", "h", "k", "l", "j"]
        for tick in range(400):
            if tick % 2 == 0:
                game.core.receive(client.session, Frame("key", {"k": keys[(tick // 2) % len(keys)], "t": tick}))
            if tick == 200:
                place(game, client, "sodium-row", (20, 20))
            game.step()
            game.frames_for(client)
        assert counts["calls"] - before >= 120 and counts["deltas"] - deltas >= 60


def test_grid_sizes_survive_separate_edits_without_crossing_a_door() -> None:
    class Session:
        view_revision, needs_full_view = 0, False

        def publish_view(self, full: Frame, delta_frame: Any, tick: int) -> bool:
            self.view_revision += 1
            return True

    store, session = ViewStore(), Session()
    first = [[-1] * 38 for _ in range(24)]
    row, secret = first[0], first[-1]
    memory = [line.copy() for line in first]
    grid = first
    with checking():
        for tick in range(8):
            grid = grid.copy()
            grid[7] = grid[7].copy()
            grid[7][tick] = 10 ** tick
            if tick == 6:
                grid[-1] = [-2] * 38
            assert store.publish(session, {"tiles": grid, "remembered": memory}, tick)
        assert id(row) in store.carry
        assert id(secret) not in store.carry
        # A new scope forces a snapshot. No row costs survive the crossing.
        assert store.publish(session, {"tiles": [[1]], "scope": "next"}, 9)
        assert not store.carry
    with pytest.raises(ProtocolError, match="invalid JSON payload"):
        store.frames(session, {"tiles": [[math.nan]], "scope": "next"})


@pytest.mark.parametrize("old,new", [
    ([-1, -2, 0, 1000], [1, -2, 10**80, 9]),
    ([1, 0, 3], [True, -100, 4]),
    ([0, 1, 2], [-0.0, 1, 100]),
    ([1, False, 2], [1, 300, 2]),
    ([1, ["a", True], 2], [1, ["a", 1], 3]),
    ([-2, 18, 30], [8, 14.0, 3]),
])
def test_row_cost_tracks_digits_and_falls_back_on_equal_values(old: list, new: list) -> None:
    m = Measure()
    assert m(old) == _size(old)
    path = "/body/tiles/9"
    assert changes(old, new, path, m) == reference_changes(old, new, path)
    assert m(new) == _size(new)
    assert m({"tiles": [new]}) == _size({"tiles": [new]})


def test_batches_and_escaped_keys_share_the_same_exact_limit() -> None:
    known = ["hot", "冷", 1, 10**33, None]
    fresh = ["file", 2, {"price": 7.5}]
    for item in ({}, {"x": known}, {2.5: known, None: known}, {"\\/界\n": fresh},
                 {"\t": known, "/a": fresh, "looks": {"street": "味"}, "tiles": []}):
        m = Measure()
        assert m(known) == _size(known)
        assert m(item) == _size(item)
        assert not m.nonfinite
    for bad in ({"x": known, "y": [math.inf]}, {math.nan: known}, {"tiles": [[1, -math.inf]]}):
        m = Measure()
        m(known)
        assert m(bad) == _size(bad) and m.nonfinite


def test_a_grid_edited_in_place_after_publishing_fails_loudly() -> None:
    """The carried sizes rely on build() replacing grids; an in-place edit must not pass silently."""
    from karst41.server.views import delta

    class Session:
        view_revision, needs_full_view = 0, False

        def publish_view(self, full: Frame, delta_frame: Any, tick: int) -> bool:
            self.view_revision += 1
            return True
    assert delta.CHECK_REUSE, "the test suite turns the check on"
    store, session = ViewStore(), Session()
    tiles = [[1, 2, 3], [4, 5, 6]]
    store.publish(session, {"tiles": tiles, "me": {"hp": 9}}, 1)
    store.publish(session, {"tiles": tiles, "me": {"hp": 8}}, 2)  # Reused unchanged: fine.
    tiles[0][1] = 7  # A future in-place edit.
    with pytest.raises(AssertionError, match="'tiles' was edited in place"):
        store.publish(session, {"tiles": tiles, "me": {"hp": 7}}, 3)
