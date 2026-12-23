"""Game 6.1 and terminal 3. A working contact and a real choice."""

from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.door.doorinfo import DoorInfo
from karst41.door.model import Display
from karst41.server.protocol import Frame, encode
from karst41.server.sessions import choice_state
from tests.character_helpers import act, create, place
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer
from tests.lattice.test_engine import intent, jack
from tests.lattice.test_encounters import cast


@pytest.fixture(scope="module")
def ward() -> ContentTree:
    return load_content(Path("src/karst41/content"))


def draw(info: DoorInfo, content: ContentTree, frame: Frame, art: bool = True) -> str:
    display = Display(info, presentation=True)
    display.receive(Frame("welcome", {"keymap": asdict(content.keymaps), "palette": asdict(content.palette)}), 0)
    if art:
        display.paint.pictures.sources = content.pictures
    encode(frame)
    display.receive(frame, 1)
    screen = FakeTerminal(info.width, info.height)
    screen.write(display.render(1)[0])
    return screen.screen_text()


def menu(lattice: Any, caller: Any, here: Any) -> Frame:
    kind, body = lattice.encounters.view(caller.session, here, lattice.view(caller.session, here))
    assert kind == "menu"
    return Frame("view", {"rev": 1, "kind": kind, "body": body})


@pytest.mark.parametrize("size,tier", [((80, 24), "16"), ((80, 36), "256"),
                                      ((100, 26), "256"), ((132, 50), "truecolor")])
def test_the_contact_stays_live_during_selection(info: DoorInfo, ward: ContentTree,
                                                 size: tuple[int, int], tier: str) -> None:
    w, h = size
    info = replace(info, width=w, height=h, color_depth=tier)
    g = HeadlessServer(ward, character_state={})
    c = g.connect({"user_id": 41, "handle": "Moth界", "node_name": "Test"})
    c.session.caps.update(width=w, height=h)
    g.step(2)
    place(g, c, "vatside-wake-hall", (34, 15))
    p = jack(g, c)
    lat = g.core.lattice
    intent(g, c, "interact")
    early = menu(lat, c, p)
    g.step(3)
    later = menu(lat, c, p)
    first, second = early.data["body"]["circuit"], later.data["body"]["circuit"]
    assert first["seal"] == "wire-hand" and first["alarms"] != second["alarms"]
    assert choice_state(early) and choice_state(early) == choice_state(later)
    assert "alarm in" in draw(info, ward, later)
    intent(g, c, "menu_close")
    wire, = lat.encounters.defenders(p)
    cast(g, c, "prg_pick", wire.id)
    assert wire.alive
    assert any("cast is interrupted" in line["text"] for line in c.session.log_ring)
    g.step(40)
    field = lat.sim.external_views[c.session.id][1]
    assert field["wire_lesson"]["spent"] and p.integrity < p.integrity_max

    def during_action() -> None:
        kind, body = lat.sim.external_views[c.session.id]
        assert kind == "lattice" and body["me"]["cast"] and "lesson" not in body
        screen = draw(info, ward, Frame("view", {"rev": 1, "kind": kind, "body": body}))
        hint = screen.splitlines()[-2]
        assert "B cancels action" in hint and "J escape" in hint
        assert "B leaves" not in hint and "B retreat" not in hint

    for key in ("tab", "1"):
        act(g, c, Frame("key", {"k": key, "t": 0}))
    during_action()
    g.step(9)
    assert not wire.alive
    intent(g, c, "interact")
    file = menu(lat, c, p)
    assert choice_state(file) != choice_state(later)
    assert file.data["body"]["rows"][0]["id"].startswith("lift:decant-record:")
    assert "Enter copies" in file.data["body"]["detail"]
    for loaded in (True, False):
        seen = draw(info, ward, file, loaded)
        assert "HALL TERMINAL" in seen and "POCKET" in seen.splitlines()[0]
        assert "Your decant record" in seen and "Enter copies" in seen, seen
        assert "Esc/B" in seen and "INTEG" in seen
        assert "WOULD NOT LET GO" not in seen
    intent(g, c, "menu_select", row=file.data["body"]["rows"][0]["id"])
    during_action()
    act(g, c, Frame("key", {"k": "B", "t": 0}))
    assert p.instance and not p.procedure and lat.presences[p.player_id] is p
    resumed = lat.sim.external_views[c.session.id][1]
    assert not resumed["me"]["cast"] and "B cancels action" not in resumed["hint"]
    assert not resumed["room"]["data"][0]["recorded"]
    intent(g, c, "interact")
    file = menu(lat, c, p)
    intent(g, c, "menu_select", row=file.data["body"]["rows"][0]["id"])
    during_action()
    g.step(34)
    intent(g, c, "interact")
    intent(g, c, "menu_select", row="read:lattice-training-record")
    assert "WOULD NOT LET GO" in draw(info, ward, menu(lat, c, p))


def test_a_clock_tick_is_not_a_new_shot_or_a_new_target() -> None:
    def decision(tell: str, target: str = "Wire", line: str = "7 chits") -> str | None:
        return choice_state(Frame("view", {"kind": "menu", "body": {
            "rows": [{"id": "test", "cells": [line]}], "circuit": {"alarms": [[target, tell]]},
        }}))

    first = "firing: hit 1 of 3 in 0.7 s"
    assert decision(first) == decision("firing: hit 1 of 3 in 0.6 s")
    assert decision(first) != decision("firing: hit 2 of 3 in 0.7 s")
    assert decision(first) != decision("firing: hit 1 of 2 in 0.7 s")
    assert decision(first) != decision(first, "Training Tripwire")
    assert decision(first) != decision(first, line="6 chits")
    assert decision("alarm in 2.0 s, then 5 to you") != decision("alarm in 2.0 s, then 8 to you")


def test_the_high_risk_choice_still_needs_a_key(info: DoorInfo, ward: ContentTree) -> None:
    g = HeadlessServer(ward, character_state={})
    c = g.connect()
    create(g, c, archetype=0, card="none", name="Moth")
    c.session.caps.update(width=80, height=24)
    place(g, c, "core-plaza", (30, 5))
    p = jack(g, c)
    lat = g.core.lattice
    p.cell = "lat-core-c14"
    intent(g, c, "interact")
    default = menu(lat, c, p)
    assert default.data["body"]["circuit"]["seal"] == "wire-slip"
    assert default.data["body"]["rows"][0]["id"] == "enter:lat-civic-ledger"
    intent(g, c, "menu_cursor", delta=1)
    risk = menu(lat, c, p)
    assert choice_state(default) != choice_state(risk)
    seen = draw(replace(info, width=80, height=24, color_depth="16"), ward, risk)
    assert "> Enter with NPC risk" in seen and "BLACK ICE can injure" in seen
    assert "no new rights." in seen and "Esc/B" in seen
    act(g, c, Frame("key", {"k": "escape", "t": 0}))
    assert not p.instance and not p.risk_consent
