"""Game 4/6.7: live core rules through the production headless core."""

from dataclasses import replace
from math import isclose

import pytest

from tests.character_helpers import place, state
from tests.harness import HeadlessServer
from tests.lattice.test_engine import actor, intent, jack, runners


def enter(game, client, core_id):
    presence = jack(game, client)
    presence.cell = next(c.id for c in game.core.lattice.sectors.records[presence.sector].cells
                         if c.core_id == core_id)
    intent(game, client, "lat.enter", core=core_id)
    assert presence.core == core_id
    return presence


def cast(game, client, program, target="", *, settle=True):
    intent(game, client, "lat.cast", program=program, target=target)
    presence = game.core.lattice.presences[client.session.player_id]
    assert presence.cast
    game.step(presence.cast.until-game.clock.now_tick())
    if settle:
        game.commit_commerce()  # Includes S16's completed meaningful-use receipt.


def room(game, client, target):
    intent(game, client, "lat.room", room=target)
    presence = game.core.lattice.presences[client.session.player_id]
    assert presence.room_destination == target
    game.step(presence.move_until-game.clock.now_tick())


def test_game_4_private_training_defeat_lift_and_leave(runners):
    game, a, b, c = runners
    place(game, a, "vatside-wake-hall", (34, 15))
    presence = enter(game, a, "lat-wake-hall")
    encounters = game.core.lattice.encounters
    ice = encounters.defenders(presence)[0]
    assert ice.integrity == 10 and presence.trace == 0
    cast(game, a, "prg_pick", ice.id)
    assert not ice.alive
    data = encounters.core(presence).graph.room(presence.room).data[0]
    source = game.core.lattice.sources.refresh(encounters.source(presence, data), data, game.clock.now_tick())
    intent(game, a, "lat.lift", target=data.id, generation=source.generation)
    game.step(presence.procedure.until-game.clock.now_tick())
    player = game.core.characters.players[presence.player_id]
    assert "lattice-training-record" not in player.progress.get("lattice_records", {})
    assert "journal_latest" not in player.progress
    effects = game.commit_commerce()
    assert "lattice-training-record" in player.progress["lattice_records"]
    assert player.progress["journal_latest"]["id"] == "copy:lat-wake-hall:decant-record"
    assert "journal_latest" not in game.core.characters.players[b.session.player_id].progress
    assert effects[0]["lattice_state"]["sources"][encounters.source(presence, data)]["generation"] == 1
    assert presence.trace == 0 and player.xp == 0
    intent(game, a, "interact")
    intent(game, a, "menu_select", row="read:lattice-training-record")
    view = game.core.characters.sim.external_views[a.session.id]
    assert view[0] == "menu" and view[1]["title"] == "YOUR DECANT RECORD"
    assert any("decant" in row["cells"][0] for row in view[1]["rows"])
    intent(game, a, "menu_close")
    # S48c1b (#220 item 6): the lesson entered its core directly, so leaving
    # the core leaves the Lattice; there is no district grid to return to.
    intent(game, a, "lat.leave")
    assert presence.player_id not in game.core.lattice.presences and actor(game, a).stance == "normal"


def test_issue_67_hit_log_rounds_text_and_preserves_fractional_combat(runners):
    game, client, _, _ = runners
    place(game, client, 'vatside-wake-hall', (34, 15))
    presence = enter(game, client, 'lat-wake-hall')
    encounters = game.core.lattice.encounters
    ice = encounters.defenders(presence)[0]
    ice.integrity, ice.maximum = 30, 40
    player = game.core.characters.players[presence.player_id]
    mods = game.core.progression.modifiers(player)
    multiplier = 1+mods.skill(player, 'programs')/200
    program = encounters.content.programs['prg_pick']
    encounters.content.programs[program.id] = replace(program,
        effect=replace(program.effect, amount=10.0075/multiplier))
    game.frames_for(client)
    cast(game, client, program.id, ice.id)
    assert isclose(ice.integrity, 19.9925)
    messages = [line['text'] for frame in game.frames_for(client) if frame.type == 'log'
                for line in frame.data['lines']]
    assert any('10.01. Integrity 19.99.' in message for message in messages)
    view = encounters.view(client.session, presence, game.core.lattice.view(client.session, presence))
    # The normal view payload, like simulation state, retains its fraction.
    assert isclose(view[1]['room']['ice'][0]['integrity'], 19.9925)


def test_game_4_training_instances_and_chat_are_private(runners):
    game, a, b, c = runners
    for client, tile in ((a, (34, 15)), (b, (35, 16))):
        place(game, client, "vatside-wake-hall", tile)
    one, two = enter(game, a, "lat-wake-hall"), enter(game, b, "lat-wake-hall")
    encounters = game.core.lattice.encounters
    assert one.instance != two.instance
    cast(game, a, "prg_pick", encounters.defenders(one)[0].id)
    assert encounters.defenders(two)[0].integrity == 10
    assert not game.core.lattice.view(a.session, one)["presences"]
    assert game.core.lattice.location(a.session) != game.core.lattice.location(b.session)
    game.frames_for(b)
    intent(game, a, "chat", channel="say", text="private lesson")
    assert not any("private lesson" in line["text"] for f in game.frames_for(b)
                   if f.type == "log" for line in f.data["lines"])


def test_game_4_training_cannot_kill_or_create_trace(runners):
    game, a, b, c = runners
    place(game, a, "vatside-wake-hall", (34, 15))
    presence = enter(game, a, "lat-wake-hall")
    hp = actor(game, a).health
    game.step(150)
    assert presence.integrity >= 1 and presence.trace == 0
    assert actor(game, a).health == hp and actor(game, a).stance == "jacked"


def test_game_6_7_public_entrance_does_not_make_core_escape_immediate(runners):
    game, a, b, c = runners
    presence = enter(game, a, "lat-civic-ledger")
    intent(game, a, "lat.jack_out")
    assert presence.escape and presence.player_id in game.core.lattice.presences
    game.step(presence.escape.until_tick-game.clock.now_tick())
    assert presence.player_id not in game.core.lattice.presences


def test_game_6_7_turnstile_retreat_and_completed_key(runners):
    game, a, b, c = runners
    presence = enter(game, a, "lat-civic-ledger")
    # A legitimate learned binding fixture; loading alone grants no opening.
    presence.rig = ("prg_skeleton", "prg_umbrella", None)
    room(game, a, "r-foyer")
    game.core.lattice.encounters.defenders(presence)[0].integrity = 0
    room(game, a, "r-records")
    gate = game.core.lattice.encounters.defenders(presence)[0]
    intent(game, a, "lat.room", room="r-cache")
    assert presence.room_destination is None and gate.id not in presence.opened
    room(game, a, "r-foyer")
    room(game, a, "r-records")
    cast(game, a, "prg_skeleton")
    assert gate.id in presence.opened
    room(game, a, "r-cache")


def test_game_6_7_cash_receipt_failure_retry_and_restart(runners):
    game, a, b, c = runners
    presence = enter(game, a, "lat-civic-ledger")
    # Isolate the source transaction from traversal/encounter assertions above.
    presence.room = "r-cache"
    encounters = game.core.lattice.encounters
    data = encounters.core(presence).graph.room(presence.room).data[0]
    key = encounters.source(presence, data)
    game.core.lattice.sources.refresh(key, data, game.clock.now_tick())
    player = game.core.characters.players[presence.player_id]
    original = player.chits_hand
    original_xp = player.xp
    run_xp = 40*encounters.core(presence).graph.spec.tier
    def lift():
        intent(game, a, "lat.lift", target=data.id, generation=0)
        game.step(presence.procedure.until-game.clock.now_tick())
    lift()
    assert player.xp == original_xp
    game.commit_commerce(error=True)
    assert player.chits_hand == original
    assert player.xp == original_xp
    assert game.core.lattice.sources.sources[key].generation == 0
    lift()
    effects = game.commit_commerce()
    assert player.chits_hand == original+80
    assert player.xp == original_xp+run_xp
    assert effects[0]["identity"]["run_xp_days"][presence.core] == game.clock.now_utc().date().isoformat()
    assert game.core.lattice.sources.sources[key].generation == 1
    saved = state(game)
    saved["lattice"] = effects[0]["lattice_state"]
    restored = HeadlessServer(game.core.loop.content, character_state=saved, clock=game.clock)
    assert restored.core.characters.players[player.id].chits_hand == original+80
    assert restored.core.characters.players[player.id].xp == original_xp+run_xp
    assert not restored.core.lattice.sources.refresh(key, data, game.clock.now_tick()).available
    intent(game, a, "lat.lift", target=data.id, generation=0)
    assert presence.procedure is None and player.chits_hand == original+80


def test_game_6_7_cooldown_survives_escape_and_new_presence(runners):
    game, a, b, c = runners
    presence = jack(game, a)
    cast(game, a, "prg_umbrella")
    player = game.core.characters.players[presence.player_id]
    deadline = player.progress["lattice_cooldowns"]["prg_umbrella"]
    intent(game, a, "lat.jack_out")
    presence = jack(game, a)
    intent(game, a, "lat.cast", program="prg_umbrella")
    assert presence.cast is None and presence.effects.shield is None
    assert player.progress["lattice_cooldowns"]["prg_umbrella"] == deadline


def test_game_6_7_refused_shield_downgrade_spends_no_caffeine(runners):
    game, a, b, c = runners
    presence = jack(game, a)
    content = game.core.loop.content
    presence.effects.install(content.programs["prg_bunker"], game.clock.now_tick())
    presence.effects.install(content.programs["prg_caffeine"], game.clock.now_tick())
    intent(game, a, "lat.cast", program="prg_umbrella")
    assert presence.cast is None and presence.effects.has("prg_caffeine", game.clock.now_tick())
    assert presence.effects.shield.budget == 60


def test_ui_3_back_after_menu_close_retreats_even_before_client_context_refresh(runners):
    game, a, b, c = runners
    presence = enter(game, a, 'lat-civic-ledger')
    intent(game, a, 'interact')
    assert a.session.id in game.core.lattice.encounters.menus
    intent(game, a, 'menu_close')
    assert a.session.id not in game.core.lattice.encounters.menus
    intent(game, a, 'menu_close')
    assert presence.instance is None and actor(game, a).stance == 'jacked'


def test_game_6_7_cancelled_lift_keeps_start_trace_and_transfers_nothing(runners):
    game, a, b, c = runners
    presence = enter(game, a, 'lat-civic-ledger')
    presence.room = 'r-cache'
    encounters = game.core.lattice.encounters
    data = encounters.core(presence).graph.room(presence.room).data[0]
    key = encounters.source(presence, data)
    source = game.core.lattice.sources.refresh(key, data, game.clock.now_tick())
    player = game.core.characters.players[presence.player_id]
    before_chits, before_trace = player.chits_hand, presence.trace
    intent(game, a, 'lat.lift', target=data.id, generation=source.generation)
    assert presence.procedure and presence.trace >= before_trace+10
    spent_trace = presence.trace
    intent(game, a, 'lat.cancel')
    game.step(40)
    assert presence.procedure is None and presence.trace >= spent_trace
    assert player.chits_hand == before_chits and source.generation == 0
    assert key not in player.progress.get('lattice_receipts', {})
    assert not game.core.commerce.pending


def test_game_6_7_contended_lift_charges_attempts_but_pays_one_generation(runners):
    game, a, b, c = runners
    presences = [enter(game, client, 'lat-civic-ledger') for client in (a,b)]
    encounters = game.core.lattice.encounters
    for presence in presences:
        presence.room = 'r-cache'
    data = encounters.core(presences[0]).graph.room('r-cache').data[0]
    key = encounters.source(presences[0], data)
    source = game.core.lattice.sources.refresh(key, data, game.clock.now_tick())
    players = [game.core.characters.players[p.player_id] for p in presences]
    before = sum(p.chits_hand for p in players)
    before_xp = sum(p.xp for p in players)
    for client, presence in zip((a,b), presences):
        trace = presence.trace
        intent(game, client, 'lat.lift', target=data.id, generation=source.generation)
        assert presence.procedure and presence.trace >= trace+10
    game.step(40)
    game.commit_commerce()
    game.step()
    assert all(p.procedure is None for p in presences)
    assert not game.core.commerce.pending
    assert sum(p.chits_hand for p in players) == before+80
    assert sum(p.xp for p in players) == before_xp+40*encounters.core(presences[0]).graph.spec.tier
    assert game.core.lattice.sources.sources[key].generation == 1
    assert sum(key in p.progress.get('lattice_receipts', {}) for p in players) == 1
