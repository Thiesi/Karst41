"""UI §§5.1 and 8. The keyboard and inks belong to one body."""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.door.doorinfo import DoorInfo
from karst41.door.model import Display
from karst41.server.protocol import Frame, encode
from tests.character_helpers import act, read_record, state
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer


@pytest.fixture
def game(repo_root: Path) -> HeadlessServer:
    return HeadlessServer(load_content(repo_root / "src/karst41/content"), character_state={})


class Caller:
    def __init__(self, game: HeadlessServer, info: DoorInfo, illustrated: bool = True,
                 user: int = 1) -> None:
        self.game = game
        self.client = game.connect({**info.raw, "user_id": user}, width=info.width, height=info.height)
        self.display = Display(info, presentation=illustrated)
        self.terminal = FakeTerminal(info.width, info.height)
        self.read()

    def read(self, *keys: str) -> str:
        now = self.game.clock.now_tick() / 10
        for key in keys:
            for frame in self.display.key(key, now):
                self.client.send(frame)
        self.game.step(2)
        for frame in self.game.frames_for(self.client):
            encode(frame)
            for reply in self.display.receive(frame, now + .2):
                self.client.send(reply)
        data, ack = self.display.render(now + .3)
        if ack:
            self.client.send(ack)
        self.terminal.write(data)
        assert self.terminal.screen_text() == self.display.previous.screen_text()
        assert self.terminal.grid[-1][-1] == " "
        return self.terminal.screen_text()


@pytest.mark.parametrize(("width", "height", "tier"), [
    (80, 24, "16"), (100, 24, "256"), (132, 50, "truecolor"),
])
def test_the_number_then_the_name_on_the_same_band(
    game: HeadlessServer, info: DoorInfo, width: int, height: int, tier: str,
) -> None:
    caller = Caller(game, replace(info, width=width, height=height, color_depth=tier))
    door, client = caller.display, caller.client
    session = client.session
    book = game.core.characters
    assert "K keys/colour" in caller.read("?")
    caller.read("escape")
    early = caller.read("P")
    assert "day 1 of 90" in early and "CONSENT" in early and "without one" in early
    assert "skills" not in early and "delete character" not in early and "k keys & colours" in early
    assert "■ HIT" not in early
    caller.read("escape")
    player = book.players[session.player_id]
    book.take_card(session, "ferrymen")
    for hit in (True, False, True):
        book.lesson(player, "fired", True, shot_hit=hit)
    band = caller.read("p")
    for line in ("Ferrymen", "+10 standing", "■│■", "HIT", "MISS", "Health", "Stamina"):
        assert line in band
    assert "KEYS AND COLOURS" in caller.read("K")
    first = door.paint.pictures.sources
    vi = caller.read("V")
    assert "i kit" not in vi
    for text in ("Ctrl-O jack", "f fire", "p band", "B skips drone", "Menus use arrows"):
        assert text in vi
    for code, variant in (("2", "deutan"), ("1", "default"), ("3", "protan")):
        old = door.paint
        sheet = caller.read(code)
        assert door.palette.variant == variant and door.palette.tier == tier
        assert door.paint is not old and door.paint.pictures.sources == first and first
        for label in ("Hostile", "Crew", "Neutral", "!", "~", "+", "Vi  /  " + variant.title()):
            assert label in sheet
    assert session.keymap_id == door.selected_keymap == "vi"
    assert not [e for e in game.commit_characters() if e.get("player")]
    caller.read("B")
    caller.read("escape")
    assert book.unread(player.id) and not state(game)["players"]
    read_record(game, client)
    caller.read()
    assert "■│■" in caller.read("enter")
    # Keys with other meanings on the street are letters at a prompt.
    assert "yubn" in caller.read(*"yubn")
    caller.read("enter")
    effect = next(e for e in game.commit_characters() if e["action"] == "create")
    pair = {"keymap": "vi", "palette": "protan"}
    assert effect["player"]["name"] == "yubn" and effect["player"]["settings"] == pair
    caller.read()
    record = caller.read("p")
    assert "s skills" in record and "k keys & colours" in record and "d delete character" in record
    assert not book.unread(player.id)
    caller.read("down")
    row = door.body["cursor"]
    page = caller.read("k")
    assert "i kit" in page and "p record" in page and "B skips drone" not in page
    caller.read("a")
    caller.read("1")
    caller.read("escape")
    assert row == door.body["cursor"] == 1
    caller.read("escape")
    assert door.kind == "zone" and door.selected_keymap == session.keymap_id == "arrows"
    assert door.palette.variant == "default"
    assert effect["player"]["settings"] == pair  # An earlier write is immutable.
    assert [e["player"]["settings"] for e in game.commit_characters()
            if e.get("immediate") and e.get("player")][-1] == {"keymap": "arrows", "palette": "default"}


def test_before_naming_the_sign_and_help_show_the_same_keys(game: HeadlessServer, info: DoorInfo) -> None:
    caller = Caller(game, replace(info, width=80, height=24, color_depth="16"))
    for key in ("p", "k", "v", "escape", "escape"):
        caller.read(key)
    assert "hjkl walk. Follow the line" in caller.read()
    game.step(210)  # Let the first lesson give way to the quiet street controls.
    shown = caller.read()
    assert shown.count("hjkl walk") == 2  # On the ward sign and on the bottom line.
    assert "p band" in shown and "m map" in shown
    assert "q jobs" not in shown and "i kit" not in shown and "p record" not in shown
    assert "hjkl walk one step" in " ".join(caller.read("?").split())


def test_legacy_and_full_snapshots_after_two_quick_closes(game: HeadlessServer, info: DoorInfo) -> None:
    caller = Caller(game, info, illustrated=False)
    player = game.core.characters.players[caller.client.session.player_id]
    read_record(game, caller.client)
    caller.read()
    caller.read("enter")
    caller.read(*"Rose", "enter")
    game.commit_characters()
    caller.read()
    assert game.core.characters.players[player.id].name == "Rose"
    caller.read("P")
    first = caller.read("k")
    assert all(text in first for text in ("a arrows", "v vi", "1 default", "2 deutan", "3 protan", "Esc/B"))
    # Drop the intermediate menu. Only the authoritative street snapshot
    # will get to the caller. In legacy the palette keeps its own paper.
    assert "ui_paper" not in caller.display.palette.roles
    caller.read("2", "escape", "escape")
    assert caller.display.kind == "zone"
    assert caller.display.palette.variant == "deutan"
    assert "ui_paper" not in caller.display.palette.roles
    assert game.core.characters.players[player.id].settings["palette"] == "deutan"
    caller.read("p")
    caller.read("k")
    caller.read("v")
    assert "Ctrl-O" in caller.terminal.screen_text()
    assert caller.display.selected_keymap == "vi"
    again = HeadlessServer(game.core.loop.content, character_state=state(game))
    back = Caller(again, info)
    assert back.display.selected_keymap == back.client.session.keymap_id == "vi"
    assert back.display.palette.variant == "deutan"


def test_stale_or_unknown_settings_do_nothing_and_a_choice_is_private(game: HeadlessServer, info: DoorInfo) -> None:
    one = Caller(game, info)
    two = Caller(game, info, user=2)
    session = one.client.session
    book = game.core.characters
    me = book.players[session.player_id]
    other = book.players[two.client.session.player_id]
    me.settings.update(sitrep_hidden=True, ignored=["private"])
    one.read("p")
    first = session.view_revision
    one.read("k")
    controls = one.display.body
    for args, rev in (({"row": "controls", "key": "v"}, first),
                      ({"row": "band", "key": "v"}, session.view_revision),
                      ({"row": "controls", "key": ["v"]}, session.view_revision),
                      ({"row": "controls", "key": "d"}, session.view_revision)):
        act(game, one.client, Frame("intent", {"name": "menu_select", "expected_revision": rev,
                                             "args": args}))
        one.read()
    assert session.keymap_id == "arrows" and book.screens[session.id][0] == "controls"
    assert "palette" not in me.settings
    one.read("v")
    one.read("3")
    one.read("escape")
    one.read("escape")
    assert one.display.body["me"]["controls"] == {"keymap": "vi", "palette": "protan"}
    assert controls["controls"] == {"keymap": "arrows", "palette": "default"}
    assert me.settings["sitrep_hidden"] and me.settings["ignored"] == ["private"]
    assert other.settings == {"keymap": "arrows"} and two.client.session.keymap_id == "arrows"
    assert "controls" not in two.display.body["me"]
    assert not [effect for effect in game.commit_characters() if effect.get("player")]
    back = Caller(game, info)
    assert back.client.session.player_id == session.player_id
    assert back.display.selected_keymap == "arrows" and back.display.palette.variant == "default"
