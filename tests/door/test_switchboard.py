"""Terminal UI §§3, 10. Ask for help on the wire, under real view changes."""

from copy import deepcopy
from dataclasses import replace
from typing import Any

import pytest

from karst41.door.cells import display_width
from karst41.door.views.lattice import place_name
from karst41.server.protocol import Frame
from tests.door.test_360_room_move_progress import frames_of_a_move, make_runner
from tests.fake_terminal import FakeTerminal
from tests.presentation.test_client_foundations import display


@pytest.fixture(scope="module")
def circuit() -> tuple[Any, list[dict[str, Any]]]:
    runner = make_runner()
    return runner[0], frames_of_a_move(runner, 'entry', 'room-1')


def show(model: Any, terminal: FakeTerminal, now: float) -> str:
    out, _ = model.render(now)
    terminal.write(out)
    assert terminal.screen_text() == model.previous.screen_text()
    assert terminal.grid[-1][-1] == " "
    return terminal.screen_text()


@pytest.mark.parametrize("w,h,tier", [(80, 24, "16"), (120, 36, "256"), (132, 50, "truecolor")])
@pytest.mark.parametrize("mapping", ["arrows", "vi"])
def test_keys_and_the_link_change_under_help_without_moving(circuit: Any, w: int, h: int, tier: str,
                                                           mapping: str) -> None:
    content, bodies = circuit
    start, end = bodies[0], bodies[-1]
    model = display(content, w, h, tier=tier)
    model.paint.pictures.sources = content.pictures
    model.selected_keymap = mapping
    terminal = FakeTerminal(w, h)
    model.receive(Frame("view", {"rev": 1, "kind": "lattice", "body": start}), 1)
    original = show(model, terminal, 1)
    assert not model.key("?", 2)
    first = show(model, terminal, 2)
    assert "FROM HERE" in first and "Esc   stop on this side" in first
    assert start["label"] in first and end["label"] in first
    assert "Hits can interrupt." in first and "The Tin Halo" in first
    assert "INTEG " in first and "TRACE " in first
    assert ("Ctrl-O   Back" if mapping == "vi" else "J   Back") in first
    assert model.local == {"title": "HELP", "_wire": True}
    assert model.body == start and not model.key("B", 3)
    assert show(model, terminal, 3) == original
    assert not model.key("?", 4)
    model.receive(Frame("view", {"rev": 2, "kind": "lattice", "body": end}), 4)
    arrived = show(model, terminal, 4)
    assert "@  " + end["label"] in arrived and "stop on this side" not in arrived
    assert "inspect this room" in arrived
    assert ("Use capital B" in arrived) == (mapping == 'vi')
    assert not model.key("pagedown", 5)
    keys = show(model, terminal, 5)
    table = next(t for t in model.keymap["keymaps"] if t["id"] == mapping)
    first_key = next(iter(table["bindings"].values()))[0]
    assert table["label"] in keys and first_key + "  " in keys and "FROM HERE" not in keys
    model.resize(replace(model.info, width=80, height=24))
    assert "FROM HERE" in show(model, FakeTerminal(80, 24), 6)
    assert not model.key("escape", 7)
    assert not model.local and model.body == end and not model.take_outbox()


def test_no_extra_names_for_a_false_plate_or_a_hidden_link(circuit: Any) -> None:
    content, bodies = circuit
    doc = deepcopy(bodies[-1])
    cid = doc["me"]["cell"]
    doc["observation_label"] = doc["room"]["label"] = "The concealed place"
    doc["label"] = "SUSPECT: Wrong plate"
    for cell in doc["cells"]:
        if cell["id"] == cid:
            cell["label"] = doc["observation_label"]
    doc["edges"].append({"a": cid, "b": "outside", "label": "Secret passage"})
    doc["sweep_warnings"] = [{"cell": cid, "ticks": 19}]
    doc["room"]["ice"] = []
    doc["body_zone"] = "Clinic Row"
    doc["body_safety"] = "contested"
    doc["me"]["hit_serial"] = 1
    model = display(content, 80, 24)
    model.receive(Frame("view", {"rev": 1, "kind": "lattice", "body": doc}), 1)
    assert not model.key("?", 1)
    term = FakeTerminal(80, 24)
    first = show(model, term, 1)
    assert "Clinic Row" in first and "CONTESTED" in first and "SWEEP   1.9s   here" in first
    assert doc["label"] in first and doc["observation_label"] not in first
    assert "Secret passage" not in first
    for rev, value, path in [(2, 13, "/body/sweep_warnings/0/ticks"), (3, 2, "/body/me/hit_serial")]:
        assert not model.receive(Frame("delta", {"base": rev-1, "rev": rev, "ops": [
            {"op": "replace", "path": path, "value": value}]}), rev)
        frame = show(model, term, rev)
        if rev == 2:
            assert "SWEEP   1.3s" in frame and doc["observation_label"] not in frame
    assert model.local is None and "FROM HERE" not in frame
    assert "BODY Clinic CONTESTED" in frame


def test_on_jack_out_or_reconnect_the_local_page_loses_its_place(circuit: Any) -> None:
    content, bodies = circuit
    model = display(content)
    for rev, kind in enumerate(("wake", "lattice"), 1):
        body = bodies[-1] if kind == "lattice" else {"kind": "lattice", "body": bodies[-1]}
        model.receive(Frame("view", {"rev": 2*rev-1, "kind": kind, "body": body}), 1)
        assert not model.key("?", 1) and model.local.get("_wire")
        if kind == "wake":
            model.receive(Frame("view", {"rev": 2, "kind": "text", "body": {}}), 2)
            assert not model.local and not model.local_lines
        else:
            model.receive(Frame("welcome", {}), 2)
            assert not model.local.get("_wire") and "Ctrl-X" in model.local_lines[0]


def test_a_hit_releases_help_inside_the_wake_too(circuit: Any) -> None:
    content, bodies = circuit
    model = display(content)
    body = {"kind": "lattice", "body": bodies[-1]}
    model.receive(Frame("view", {"rev": 1, "kind": "wake", "body": body}), 1)
    assert not model.key("?", 1) and model.local.get("_wire")
    serial = bodies[-1]["me"]["hit_serial"]
    model.receive(Frame("delta", {"base": 1, "rev": 2, "ops": [
        {"op": "replace", "path": "/body/body/me/hit_serial", "value": serial+1}]}), 2)
    assert not model.local and model.hit_flash


def test_room_for_the_street_without_losing_the_risk() -> None:
    assert place_name("Block Street", 8) == "Block St"
    assert place_name("Block Street", 7) == "Block"
    assert place_name("Clinic Row", 7) == "Clinic"
    assert place_name("Sodium Row", 7) == "Sodium"
    assert place_name("Clinic Row", 10) == "Clinic Row"
    assert display_width(place_name("東西南北", 7)) <= 7
