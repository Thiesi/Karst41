"""Cross the wayfinding paint with a second caller, then leave it clear."""

from copy import deepcopy
from pathlib import Path

from karst41.server.protocol import Frame
from tests.character_helpers import place
from tests.combat.test_engine import build_duel
from tests.combat.test_ghost_street import snapshot
from tests.door.test_s48c3c_captures import tiles
from tests.fake_terminal import FakeTerminal
from tests.presentation.test_client_foundations import display


def test_a_painted_direction_keeps_both_feet_and_both_destinations(repo_root: Path) -> None:
    game, a, b = build_duel(repo_root)
    tree = game.core.loop.content
    game.step(4)
    for w, h, tier in [(80, 24, "16"), (120, 36, "256"), (132, 50, "truecolor")]:
        a.session.caps.update(width=w, height=h)
        model = display(tree, w, h, tier)
        model.paint.pictures.sources = tree.pictures
        term = FakeTerminal(w, h)
        clock = game.clock.now_tick()

        def paint(view: Frame) -> str:
            nonlocal clock
            clock += 1
            model.receive(view, clock)
            term.write(model.render(clock)[0])
            assert model.previous.screen_text() == term.screen_text() and term.grid[-1][-1] == " "
            return term.screen_text()

        def cross(zone: str, here: tuple[int, int], there: tuple[int, int]) -> Frame:
            place(game, a, zone, here)
            place(game, b, zone, there)
            return snapshot(game, a, b)[0]

        sheet = cross("vatside-clinics", (55, 3), (43, 3))
        text = paint(sheet)
        assert tiles(term, model, 55, 3) == "@" and tiles(term, model, 43, 3) == "☺"
        assert tiles(term, model, 40, 2, 11) == "← WAKE HALL"
        assert tiles(term, model, 54, 2, 7) == "PLAZA →"
        assert text.count("← WAKE HALL") == 1

        # A partial disclosure is insufficient even when the previous
        # frame at this camera position held the whole word.
        partial = deepcopy(sheet)
        body = partial.data["body"]
        vp = body["viewport"]
        for field in ("tiles", "charted"):
            body[field][3-vp["y"]][46-vp["x"]] = -1
        assert "← WAKE HALL" not in paint(partial)
        assert tiles(term, model, 46, 3) == " "
        assert tiles(term, model, 43, 3) == "☺"

        # Both step away. No displaced letters remain in the cache.
        paint(cross("vatside-clinics", (55, 4), (43, 4)))
        assert tiles(term, model, 40, 3, 11) == "← WAKE HALL"
        assert tiles(term, model, 54, 3, 7) == "PLAZA →"
        assert "WAKE" not in tiles(term, model, 40, 2, 11)
        assert tiles(term, model, 55, 4) == "@"

        paint(cross("sodium-row", (9, 10), (10, 13)))
        assert tiles(term, model, 1, 9, 11) == "←NEON STAIR"
        assert tiles(term, model, 12, 9) in " ·∙,"
        assert tiles(term, model, 13, 9) == "↑" and tiles(term, model, 9, 10) == "@"
        paint(cross("terraces-blocks", (57, 4), (67, 4)))
        assert tiles(term, model, 54, 3, 9) == "STAIR C ↓"
        assert tiles(term, model, 67, 3, 9) == "VAT ROW ↑"
        if w > 80:
            paint(cross("core-plaza", (74, 3), (71, 2)))
            assert tiles(term, model, 70, 1, 12) == "CLINIC ROW →"
            assert tiles(term, model, 70, 4, 12) == "← NEON STAIR"
            assert tiles(term, model, 69, 4) == tiles(term, model, 82, 4) == "─"
