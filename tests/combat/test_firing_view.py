"""Game 5.3 and UI 2. Fight the drones without cycling into Rasa Ivey."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.server.npcs.templates import make_actor
from karst41.server.protocol import Frame
from karst41.server.rules import combat as rules
from tests.character_helpers import create, place
from tests.presentation.budget import Caller


@pytest.fixture(scope="module")
def street() -> ContentTree:
    return load_content(Path("src/karst41/content"))


def runner(street: ContentTree, width: int = 80, height: int = 24, tier: str = "256") -> Caller:
    c = Caller(street, width, height, tier, "terraces-blocks", start=(103, 11), presentation=True)
    for i, tile in enumerate(((102, 11), (105, 10), (102, 13))):
        drone = make_actor(street.npcs["npc-maintenance-drone"], f"drone{i}", {"home": tile, "spawner": "office"})
        c.game.core.world.enter(drone, "terraces-blocks", tile)
    c.game.core.combat.exchange(drone, c.avatar.actor)
    return c


def play(c: Caller, key: str = "", ticks: int = 1) -> str:
    # Budget fixture's 101 ms terminal steps clear the 100 ms redraw gate.
    # The simulation clock still advances exactly one tick at a time.
    if key:
        c.key(key, c.game.clock.now_tick() * .101)
    for _ in range(ticks):
        now = c.game.clock.now_tick() * .101
        c.tick(now)
    c.display.force_full = True
    c.draw(now)
    return c.display.previous.screen_text()


@pytest.mark.parametrize("w,h,tier", [(80, 24, "16"), (120, 36, "256"), (132, 50, "truecolor")])
def test_5_3_sight_follows_real_keys_and_shot_deadlines(street: ContentTree, w: int, h: int, tier: str) -> None:
    c = runner(street, w, h, tier)
    assert "Tab threats" in play(c)
    picked = play(c, "tab", 2)
    assert "TARGET" in picked and "←1" in picked and "F raise weapon" in picked
    assert "Maintenance drone" in picked
    assert picked.splitlines()[-2].strip('│║ ').startswith('F raise weapon')
    assert "1 patch" in picked and "Esc clear" in picked and "Shift-Tab all" in picked
    assert "τ" in picked
    assert {a["glyph_id"] for a in c.display.body["actors"] if a["id"].startswith("drone")} == {"actor-drone"}
    assert c.display.body["aim"]["rounds"] == "50"
    assert "Hold 1.3s" in play(c, "f", 8)
    assert "Hold 0.1s" in play(c, ticks=12)
    assert "F fire" in play(c)
    assert "Ready in" in play(c, "f", 3)
    assert c.display.body["aim"]["rounds"] == "49"
    assert c.display.body["aim"]["outcome"] in ("Hit", "Miss")
    play(c, "escape", 2)
    assert "outcome" not in c.display.body["aim"]
    assert c.avatar.actor.target is None and not c.display.body.get("target")


def test_5_3_sight_keeps_the_case_that_fires(street: ContentTree) -> None:
    c = runner(street, 80, 24, "16")
    c.client.session.keymap_id = c.display.selected_keymap = "vi"
    play(c)
    assert "f raise weapon" in play(c, "tab", 2)
    assert "f raise weapon" in play(c, "F", 3)
    assert "Hold 1.3s" in play(c, "f", 8)
    assert "f fire" in play(c, ticks=13)
    play(c, "f", 3)
    assert c.display.body["aim"]["rounds"] == "49"
    assert c.display.body["aim"]["outcome"] in ("Hit", "Miss")


def test_5_3_a_baton_does_not_fire(street: ContentTree) -> None:
    c = runner(street)
    player = c.game.core.characters.players[c.avatar.actor.id]
    player.progress["weapon_slot"] = "melee"
    assert c.game.core.combat.weapon(player)[1].melee
    play(c, "tab", 2)
    play(c, "f", 2)
    assert any(f"You can strike in {rules.WARNING_SECONDS}s." in message["text"] for message in c.display.logs)
    assert "F strike" in play(c, ticks=20)


@pytest.mark.parametrize("size", [(80, 24), (120, 36), (132, 50)])
@pytest.mark.parametrize("seat", [(103, 8), (104, 9)])
def test_5_3_returning_to_the_office_only_picks_threats(
    street: ContentTree, size: tuple[int, int], seat: tuple[int, int],
) -> None:
    from tests.server.test_316_g1_night_jobs import DRONES, ENVELOPE, LEDGER, take

    c = Caller(street, *size, "256", "terraces-blocks", presentation=True, start=(103, 4))
    core, me = c.game.core, c.avatar.actor
    world, jobs = core.world, core.contracts
    # Another player in range of the same clerk has no such order.
    other = c.game.connect({"user_id": 2, "handle": "Other界", "node_name": "P2"})
    create(c.game, other, name="Other界", card="none")
    place(c.game, other, me.zone, seat)
    neighbour = world.actors[other.session.player_id]
    jobs.state.engine.completed.setdefault(me.id, set()).update({"vesper-first-thing", ENVELOPE, LEDGER})
    iid = take(c.game, c.client, jobs, me.id, DRONES)
    # The paper alone binds this caller. No need to spawn or find a
    # machine. The discretion also ends on withdrawal or expiry.
    order = jobs.state.engine.instances[iid]
    assert jobs.clearing_street(me.id, me.zone)
    assert not jobs.clearing_street(me.id, "core-plaza")
    order.withdrawn.add(me.id)
    assert not jobs.clearing_street(me.id, me.zone)
    order.withdrawn.remove(me.id)
    expiry = order.expires_at
    order.expires_at = jobs.now()
    assert not jobs.clearing_street(me.id, me.zone)
    order.expires_at = expiry
    order.runtime["event_plan"] = "convoy"
    assert not jobs.clearing_street(me.id, me.zone)
    del order.runtime["event_plan"]
    jobs.scenes.reconcile()
    units = [a for a in world.actors.values() if a.behaviour.get("mission") == iid]
    # The machines are round the back. The super is five steps away.
    for drone, x in zip(units, (101, 102, 103), strict=True):
        world.enter(drone, me.zone, (x, 19))
    ivey = next(a for a in world.actors.values() if a.behaviour.get("template") == "npc-cast-ivey")
    assert core.combat.visible(me, ivey) and core.combat.legal(me, ivey)
    assert not any(core.combat.visible(me, drone) for drone in units)
    assert not me.behaviour.get("threat_cycle") and not me.target
    screen = play(c, "tab", 2)
    assert not me.target and not c.display.body.get("target")
    assert "No threats in sight. Shift-Tab selects anyone." in screen
    core.combat.select(neighbour)
    assert neighbour.target == ivey.id

    play(c, "f", 2)
    assert (me.id, ivey.id) not in core.combat.warnings
    assert not me.target
    # The reverse key is an explicit choice. Forward drops a bystander
    # even after that choice. It can only pick up a disclosed hostile.
    screen = play(c, "shift-tab", 2)
    assert c.display.body["target"]["relation"] == "neutral" and "Tab threats" in screen
    play(c, "tab", 2)
    assert me.target is None or me.target in {a.id for a in units}
    assert (me.id, ivey.id) not in core.combat.warnings
    place(c.game, c.client, me.zone, (102, 11))
    play(c, "tab", 2)
    assert me.target in {a.id for a in units}
    assert not core.combat.visible(neighbour, world.actors[me.target])


def test_5_3_forward_threats_previous_anyone(street: ContentTree) -> None:
    c = runner(street)
    first = set()
    for _ in range(5):
        play(c, "tab", 2)
        first.add(c.avatar.actor.target)
    assert first == {"drone0", "drone1", "drone2"}
    for drone in first:
        c.game.core.world.leave(c.game.core.world.actors[drone])
    play(c, "tab", 2)
    assert c.avatar.actor.target is None
    play(c, "shift-tab", 2)
    assert "Ivey" in c.display.body["target"]["name"] and c.display.body["target"]["relation"] == "neutral"


def test_5_3_slow_return_fire_keeps_the_civilian_out_of_the_cycle(street: ContentTree) -> None:
    c = runner(street, 120, 36)
    core = c.game.core
    actor = c.avatar.actor
    # Leave only one drone. It has withdrawn well beyond the sidearm's
    # reach by the time the exchange expires. Ivey is much closer.
    for i in range(3):
        core.world.leave(core.world.actors[f"drone{i}"])
    tile = (101, 19)
    drone = make_actor(street.npcs["npc-maintenance-drone"], "flight", {"home": tile, "spawner": "office"})
    core.world.enter(drone, actor.zone, tile)
    drone.target = actor.id
    actor.cooldowns["combat"] = c.game.clock.now_tick()
    for _ in range(3):
        frame = play(c, "tab", 2)
        assert actor.target == drone.id
        assert c.display.body["target"]["range"] > 6 and "Too far" in frame
        assert "Tab threats" in frame and "Shift-Tab all" in frame
        assert actor.cooldowns.get("combat", 0) <= c.game.clock.now_tick()
    play(c, "shift-tab", 2)
    assert "Ivey" in c.display.body["target"]["name"]
    assert c.display.body["target"]["relation"] == "neutral"
    play(c, "tab", 2)
    assert actor.target == drone.id
    core.world.leave(drone)
    assert "Tab target" in play(c, "tab", 2)
    assert "Ivey" in c.display.body["target"]["name"]


@pytest.mark.parametrize("release", ["change_street", "previous"])
def test_5_3_stop_at_the_last_shot_even_after_reading_the_notice(street: ContentTree, release: str) -> None:
    c = runner(street)
    world, actor = c.game.core.world, c.avatar.actor
    play(c, "tab", 2)
    play(c, "f", 22)
    play(c, "f", 3)
    assert c.display.body["aim"]["rounds"] == "49"
    for i in range(3):
        if drone := world.actors.get(f"drone{i}"):
            world.leave(drone)
    play(c, ticks=rules.ticks(rules.COMBAT_SECONDS) + 2)
    assert actor.cooldowns["combat"] <= c.game.clock.now_tick()
    assert "aim" not in c.display.body  # Put the street back.
    for _ in range(2):
        screen = play(c, "tab", 2)
        assert not actor.target and not c.display.body.get("target")
        assert "No threats in sight. Shift-Tab selects anyone." in screen
    if release == "change_street":
        # Entering any street forgets the cycle, even the same street.
        world.enter(actor, actor.zone, actor.position)
        play(c, "tab", 2)
    else:
        play(c, "shift-tab", 2)
    assert "Ivey" in c.display.body["target"]["name"]
    assert c.display.body["target"]["relation"] == "neutral"
    assert "Tab target" in play(c)


def test_5_3_a_held_trigger_does_not_drown_out_the_outcome(street: ContentTree) -> None:
    c = runner(street)
    play(c, 'tab', 2)
    first = c.avatar.actor.target
    c.game.core.world.leave(c.game.core.world.actors[first])
    for _ in range(6):
        result = play(c, 'f', 2)
        assert not c.avatar.actor.target
        assert 'Tab threats' in result and c.display.body['aim']['rounds'] == '50'
    assert all('Select a visible target' not in row['text'] for row in c.client.session.log_ring)


def test_5_3_pending_commit_does_not_redirect_a_shot(street: ContentTree) -> None:
    c = runner(street)
    engine, commerce = c.game.core.combat, c.game.core.commerce
    actor = c.avatar.actor
    session, now = c.client.session, c.game.clock.now_tick()
    assert not commerce.pending
    commerce.pending = {"fixture": True}
    actor.target = "drone1"
    assert engine.input(session, Frame("key", {"k": "f"}), now)
    actor.target = "drone2"
    assert len(commerce.waiting) == 1
    commerce.pending = None
    commerce.waiting.popleft()()
    assert (actor.id, "drone1") not in engine.warnings
    assert (actor.id, "drone2") not in engine.warnings


def test_5_3_clock_and_quick_key_do_not_guess(street: ContentTree) -> None:
    c = runner(street)
    play(c, "tab", 2)
    actor, session = c.avatar.actor, c.client.session
    engine = c.game.core.combat
    player = engine.game.players[actor.id]
    player.progress["quick_abilities"] = {"1": "occupied"}
    assert not engine.patch_on_one(player, actor)
    player.progress["quick_abilities"].clear()
    actor.effects.append({"hush": True})
    assert not engine.patch_on_one(player, actor)
    actor.effects.clear()
    assert engine.patch_on_one(player, actor)
    now = c.game.clock.now_tick()
    stamp = engine.sight_stamp(actor, now)
    player.progress["item_cooldowns"] = {"heal": engine.now() + 5.2}
    assert "Patch in 6s" in engine.sight(actor, session, c.display.body, now)["keys"]
    assert engine.sight_stamp(actor, now) != stamp
    del player.progress["item_cooldowns"]
    actor.cooldowns.clear()
    engine.warnings[actor.id, actor.target] = now - rules.ticks(rules.COMBAT_SECONDS) - 1
    before = engine.sight(actor, session, c.display.body, now)
    assert before["action"] == "F aim/fire"
    engine.world.actors[actor.target].cooldowns["combat"] = now + 50
    assert engine.sight(actor, session, c.display.body, now) == before


@pytest.mark.parametrize("w,h,tier", [(80, 24, "16"), (120, 36, "256"), (132, 50, "truecolor")])
def test_5_5_watch_a_machine_turn_at_its_post(street: ContentTree, w: int, h: int, tier: str) -> None:
    c = runner(street, w, h, tier)
    play(c)
    play(c, "tab", 2)
    core, me = c.game.core, c.avatar.actor
    unit = core.world.actors[me.target]
    study = street.looks[me.zone].sights[unit.behaviour["template"]]
    unit.health = 4
    unit.target = me.id
    home = unit.position
    unit.behaviour.update(mission="sample", mission_roster=[me.id], leash=home, phase=0)
    # Low health alone doesn't select a pose. Let the NPC decide.
    assert core.combat.target_view(me)["pose"] == study.level.id
    play(c, ticks=5)
    assert unit.position != home and unit.behaviour["state"] == "flee"
    assert not core.npcs.leashed(unit)
    for pic, title in ((study.retreat, "FLEEING"), (study.cornered, "STANDS FAST")):
        target = c.display.body["target"]
        assert target["pose"] == pic.id and target["sheet"] == study.sheets[pic.id]
        assert "leash" not in target and "mission" not in target
        screen = c.display.previous.screen_text()
        assert title in screen and "10%" in screen and "Tab threats" in screen
        rows = [r[-23:-1] for r in screen.splitlines()]
        assert any(title in r and "←" in r for r in rows)
        # No illustration at the floor. An entire pose above the shot clock otherwise.
        art = sum(any(ch in r for ch in "▀▄") for r in rows)
        assert art == {24: 0, 36: 4, 50: 8}[h]
        if art:
            hand = next(i for i, row in enumerate(rows) if "IN HAND / 50 left" in row)
            assert all(i < hand for i, row in enumerate(rows) if "▀" in row or "▄" in row)
            assert "Sidearm" in rows[hand + 1] and c.display.body["aim"]["action"] in rows[hand + 2]
        if pic is study.retreat:
            play(c, ticks=16)
    assert core.npcs.leashed(unit) and "Too far" in screen
    assert not any(m["text"] == study.lost for m in c.display.logs)


def test_5_4_lost_sight_is_local_and_never_guesses_where_it_went(street: ContentTree) -> None:
    c = runner(street, 120, 36)
    core, me = c.game.core, c.avatar.actor
    friend = c.game.connect({"user_id": 2, "handle": "Other界", "node_name": "P2"})
    create(c.game, friend, name="Other界", card="none")
    place(c.game, friend, me.zone, (103, 10))
    other = core.characters.sim.avatars[friend.session.user_id].actor
    play(c, "tab", 2)
    unit = core.world.actors[me.target]
    study = street.looks[me.zone].sights[unit.behaviour["template"]]
    unit.target = me.id
    unit.health = 4
    unit.behaviour.update(state="flee", mission="sample", mission_roster=[me.id], leash=unit.position)
    other.target = unit.id
    assert core.combat.target_view(other) is None
    unit.behaviour["mission_roster"].append(other.id)
    assert core.combat.target_view(other)["motion"] == ""
    assert core.combat.target_view(me)["motion"] == "FLEEING"
    # The other body is closer. Keep this the first caller's mission
    # so the machine doesn't switch targets when it next evaluates.
    unit.behaviour["mission_roster"].remove(other.id)
    core.world.enter(me, me.zone, (111, 11))
    assert core.combat.visible(me, unit)
    play(c, ticks=11)
    assert not core.combat.visible(me, unit)
    assert not c.display.body.get("target")
    assert [m["text"] for m in c.display.logs].count(study.lost) == 1
    assert all(m["text"] != study.lost for m in friend.session.log_ring)
    unit.behaviour["mission_roster"].append(other.id)
    assert core.combat.target_view(other)["pose"] == study.level.id


def test_1_21_sights_need_three_safe_poses_of_a_street_machine(street: ContentTree) -> None:
    tree = deepcopy(street)
    look = tree.looks["terraces-blocks"]
    study = look.sights["npc-maintenance-drone"]
    damage = replace(study.cornered, small=study.cornered.small[:-2])
    tree.looks[look.id] = replace(look, sights={"npc-maintenance-drone": replace(study, lost="界" * 33)})
    assert not validate(tree)
    tree.looks[look.id] = replace(look, sights={"npc-maintenance-drone": replace(study, lost="界" * 34)})
    assert any("losing contact" in problem.message for problem in validate(tree))
    tree.looks[look.id] = replace(look, sights={
        "missing-machine": replace(study, lost="cursor\x1b", cornered=damage, retreat=study.level)})
    errors = " ".join(map(str, validate(tree)))
    for issue in ("undisguised street drone", "losing contact", "three distinct poses", "20 by 4"):
        assert issue in errors, errors
