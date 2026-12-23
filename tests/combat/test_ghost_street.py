"""Game §§3.5, 5.2, 5.3. A change of stance, seen from either end of Clinic Row."""

from datetime import timedelta
from pathlib import Path
from typing import Any

from karst41.server.protocol import Frame
from tests.character_helpers import act, place
from tests.combat.test_engine import body, build_duel, fire
from tests.fake_terminal import FakeTerminal
from tests.presentation.test_client_foundations import display


def snapshot(game: Any, viewer: Any, bystander: Any) -> list[Frame]:
    for client in (viewer, bystander):
        game.frames_for(client)
        client.session.acknowledge(client.session.view_revision)
        client.session.needs_full_view = True
    game.step()
    return [[frame for frame in game.frames_for(client) if frame.type == 'view'][-1]
            for client in (viewer, bystander)]


def test_the_ghost_changes_their_own_light_and_the_other_callers_sight(repo_root: Path) -> None:
    game, a, b = build_duel(repo_root, first_archetype=1)
    actor = body(game, a)
    a.session.keymap_id = 'vi'
    game.step(4)
    plain, _ = snapshot(game, a, b)
    act(game, a, Frame("key", {"k": "z", "t": 0}))
    quiet, near = snapshot(game, a, b)
    assert actor.stance == "stealth" and game.core.combat.visible(body(game, b), actor)
    assert any(c["id"] == actor.id for c in near.data["body"]["actors"])
    assert quiet.data["body"]["me"]["stealth_key"] == "Z"
    assert "stealth_key" not in near.data["body"]["me"]
    assert any("Stealth on." in entry["text"] for entry in a.session.log_ring)
    assert not any("Stealth on." in entry["text"] for entry in b.session.log_ring)
    act(game, a, Frame("key", {"k": "Z", "t": 0}))
    off, _ = snapshot(game, a, b)
    assert actor.stance == "normal" and any("Stealth off." in entry["text"] for entry in a.session.log_ring)
    player = game.core.characters.players[a.session.player_id]
    player.warden_heat_until = (game.clock.now_utc() + timedelta(seconds=598)).isoformat()
    act(game, a, Frame("key", {"k": "z", "t": 0}))
    hunted, _ = snapshot(game, a, b)
    player.warden_heat_until = None
    act(game, a, Frame("key", {"k": "Z", "t": 0}))
    for w, h, tier in [(80, 24, "16"), (120, 36, "256"), (132, 50, "truecolor")]:
        model = display(game.core.loop.content, w, h, tier=tier)
        model.paint.pictures.sources = game.core.loop.content.pictures
        term = FakeTerminal(w, h)
        lamps = []
        for tick, view in enumerate([plain, quiet, off, near], 1):
            model.receive(view, tick)
            term.write(model.render(tick)[0])
            shot = term.screen_text()
            assert model.previous.screen_text() == shot and term.grid[-1][-1] == " "
            assert ("STEALTH" in shot) == (tick == 2)
            assert ("Z stealth" in shot) == (tick in (1, 3))
            if tick < 4:
                area = model.layout.viewport
                lamps.append([term.renditions.get((x, y))
                              for y in range(area.y, area.bottom)
                              for x in range(area.x, area.right) if term.grid[y][x] == "@"])
        assert lamps[0] == lamps[2] and lamps[0] != lamps[1]
        model.receive(hunted, 5)
        term.write(model.render(5)[0])
        assert "HEAT 9m 58s" in term.screen_text() and "STEALTH" in term.screen_text()
    place(game, b, "vatside-clinics", (32, 3))
    _, before = snapshot(game, a, b)
    assert any(n["id"] == actor.id for n in before.data["body"]["nearby"])
    act(game, a, Frame("key", {"k": "z", "t": 0}))
    _, far = snapshot(game, a, b)
    assert not game.core.combat.visible(body(game, b), actor)
    for field in ("actors", "nearby"):
        assert not any(n["id"] == actor.id for n in far.data["body"][field])
    place(game, b, "vatside-clinics", (26, 3))
    game.core.characters.players[a.session.player_id].progress["weapon_slot"] = "melee"
    answer = "Your attack breaks stealth."
    fire(game, a, b)
    game.step(22)
    assert actor.stance == "stealth"
    assert not any(entry["text"] == answer for entry in a.session.log_ring)
    fire(game, a, b)
    assert actor.stance == "normal"
    assert [entry["text"] for entry in a.session.log_ring].count(answer) == 1
    assert not any(entry["text"] == answer for entry in b.session.log_ring)
