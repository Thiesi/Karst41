"""Game 4 and 13.4. The first name spoken to you belongs to this visit."""

from dataclasses import replace

from karst41.content.validate import validate
from karst41.server.protocol import Frame
from karst41.server.rules.character import NAME_MAX, display_width
from tests.character_helpers import act, create, place
from tests.harness import FakeClient, HeadlessServer

HALL = 'vatside-wake-hall'


def hear(game: HeadlessServer, client: FakeClient, key: str) -> dict:
    act(game, client, Frame("key", {"k": key, "t": 0}))
    game.commit_commerce()
    game.step(2)
    return game.core.characters.sim.external_views[client.session.id][1]


def test_game_4_the_talker_uses_a_signed_name_and_keeps_the_shared_text(game: HeadlessServer) -> None:
    name = '霧' * 12
    assert display_width(name) == NAME_MAX == 24
    one = game.connect({'user_id': 1, 'handle': 'Other', 'node_name': 'hall'})
    two = game.connect({'user_id': 2, 'handle': 'Second', 'node_name': 'hall'})
    game.step()
    manager = game.core.characters
    assert not manager.signed_name(one.session)
    create(game, one, name=name, card='none')
    place(game, one, HALL, (14, 7))
    assert manager.signed_name(one.session) == name and not manager.signed_name(two.session)
    book = game.core.world.content.dialogue["vantongeren"]
    first = next(line for line in book.lines if line.id == "first")
    words = hear(game, one, "e")
    assert words["detail"] == name + ". " + first.text
    assert "Say it again" in [a["label"] for a in words["actions"]]
    again = hear(game, one, "s")
    assert again["detail"].startswith(name + ". The first time somebody said Ilse")
    assert any(again["detail"] in line['text'] for line in one.session.log_ring)
    assert all(name not in line['text'] for line in two.session.log_ring if line["kind"] == "speech")
    progress = manager.players[one.session.player_id].progress
    assert progress["heard_lines"]["vantongeren"] == [first.text]


def test_game_4_neither_a_pending_nor_a_refused_name_can_be_called(game: HeadlessServer) -> None:
    caller = game.connect()
    create(game, caller, name="NotYet", card="none", commit=False)
    manager = game.core.characters
    assert manager.pending[caller.session.id][0].name == "NotYet"
    assert manager.signed_name(caller.session) == ""
    game.commit_characters(error=True)
    game.step()
    assert manager.wakes[caller.session.id].stage == 'name'
    assert manager.signed_name(caller.session) == ""
    assert not any("NotYet" in line["text"] for line in caller.session.log_ring
                   if line["kind"] == "speech")


def test_game_13_4_fit_includes_the_longest_name(game: HeadlessServer) -> None:
    content = game.core.world.content
    doctor = content.dialogue['vantongeren']
    first = replace(doctor.lines[0], text='W' * 175, call_name=True)
    content.dialogue[doctor.id] = replace(doctor, lines=(first, *doctor.lines[1:]))
    script = content.scripts['wake-opening']
    last = script.beats[-1]
    owed = replace(last.lines[0], text='W' * 111, call_name=True)
    content.scripts[script.id] = replace(script, beats=(*script.beats[:-1],
        replace(last, lines=(owed, *last.lines[1:]))))
    errors = [problem.message for problem in validate(content)]
    assert any('line marked: longer than 200' in error for error in errors)
    assert any("line 10.1" in error and "log rows" in error for error in errors)
