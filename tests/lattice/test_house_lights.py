"""Game §6.4 and architecture §5.5.4. What you can see of the show."""

from dataclasses import replace
from typing import Any

from karst41.content.validate import SIGN_CELLS, validate
from karst41.server.clock import TICK_HZ
from karst41.server.dialogue import eligible_offers, page_line
from karst41.server.interlock import FLIP_SECONDS
from karst41.server.lattice.presence import Presence
from karst41.server.protocol import Frame
from karst41.server.views.zone_view import Perception, build
from tests.character_helpers import act, place
from tests.harness import FakeClient, HeadlessServer
from tests.lattice.test_316_2b_control_row import room_menu
from tests.lattice.test_encounters import enter
from tests.lattice.test_engine import actor, intent, runners
from tests.lattice.test_interlock import flip


def test_the_lighting_comes_back_on_in_the_pit(runners: tuple[Any, ...]) -> None:
    game, a, b, c = runners
    zid = "sodium-row"
    place(game, a, zid, (40, 16))
    place(game, b, zid, (26, 19))
    place(game, c, zid, (20, 17))
    zone = game.core.world.zones[zid]
    lattice = game.core.lattice
    presence = enter(game, a, "lat-house-lights")
    instance = lattice.encounters.core(presence)
    # Isolate the actual control and targets from ICE in the archive.
    presence.room = next(r.id for r in instance.graph.rooms.values()
                         if any(ctrl.id == "row-lighting" for ctrl in r.controls))
    for ice in instance.ice.values():
        ice.integrity = 0

    def see(client: FakeClient) -> dict[str, Any]:
        return build(actor(game, client), zone, Perception(), game.core.loop.content,
                     80, 24, "17:33", False, game.clock.now_tick())

    assert see(b)["street"]["scene"] == "scene-mike"
    flip(game, a, "row-lighting")
    assert game.core.commerce.pending and see(b)["street"]["scene"] == "scene-mike"
    game.commit_commerce()
    assert see(b)["street"]["scene"] == "scene-unlit"
    assert zone.objects["house-lights-sign-grid"].state.get("enabled") is not False
    answer = "The switch jumps against the beat. +10 trace."
    sound = "A relay snaps under the stage lights."
    assert [m["text"] for m in a.session.log_ring if m["text"] in (sound, answer)] == [answer]
    assert [m["text"] for m in b.session.log_ring if m["text"] in (sound, answer)] == [sound]
    back = see(c)
    assert all(o["id"] != "row-stage" for o in back["objects"])
    assert back["street"].get("scene") != "scene-unlit"
    game.clock.advance(30 * TICK_HZ - 1)
    lattice.interlock.compose()
    assert see(b)["street"]["scene"] == "scene-unlit"
    game.clock.advance(1)
    lattice.interlock.compose()
    assert see(b)["street"]["scene"] == "scene-mike"


def at_press(game: HeadlessServer, runner: FakeClient, at: tuple[int, int] = (40, 16)) -> Presence:
    place(game, runner, "sodium-row", at)
    presence = enter(game, runner, "lat-house-lights")
    presence.room = "room-4"
    act(game, runner, Frame("key", {"k": "e", "t": 0}))
    menu = room_menu(game, runner)
    assert [r["cells"] for r in menu["rows"]] == [
        ["Put up", "STILL ME"], ["Put up", "DAY OFF"], ["Put up", "HI MUM"]]
    assert "60s" in menu["detail"] and "+10 base trace" in " ".join(menu["detail"].split())
    return presence


def test_a_minute_on_six_doors(runners: tuple[Any, ...]) -> None:
    game, a, b, c = runners
    zone = game.core.world.zones["sodium-row"]
    place(game, b, zone.id, (89, 11))
    place(game, c, zone.id, (50, 24))
    press = at_press(game, a)
    perceptions = {client.session.id: Perception() for client in (b, c)}

    def see(client: FakeClient) -> dict[str, Any]:
        return build(actor(game, client), zone, perceptions[client.session.id], game.core.loop.content,
                     120, 36, "17:33", False, game.clock.now_tick())

    def signs(view: dict[str, Any]) -> list[str]:
        return [s["text"].strip() for s in view["looks"]["signs"]]

    before = see(b)
    assert "TIN HALO" in signs(before)
    assert not any(o["id"] == "house-lights-sign-grid" for o in before["objects"])
    dialogue = game.core.dialogue
    contact = game.core.world.content.dialogue["row-unmoored-runner"]

    def words(client: FakeClient) -> str:
        key = dialogue.street_key(client.session)
        cached = dialogue.street_read(client.session, key)
        facts = dialogue.facts(client.session, contact)
        assert facts.plate == cached.plate
        return page_line(contact, facts).id

    assert words(b) == words(c) == "greeting"
    intent(game, a, "menu_select", row="post:1:sign-grid")
    assert press.procedure and press.procedure.message == "DAY OFF"
    game.step(press.procedure.until - game.clock.now_tick())
    heat = press.trace
    assert game.core.commerce.pending and "DAY OFF" not in signs(see(b))
    effects = game.commit_commerce()
    assert press.trace == heat + 10
    effect = effects[0]["interlock_state"]["effects"]["lat-house-lights:sign-grid"]
    assert effect["message"] == "DAY OFF"
    now = see(b)
    assert "TIN HALO" in signs(before) and "DAY OFF" not in signs(before)
    assert "TIN HALO" not in signs(now) and "DAY OFF" in signs(now)
    assert now["street"]["scene"] == "scene-sign-day"
    assert "DAY OFF" not in signs(see(c)) and see(c)["street"].get("scene") != "scene-sign-day"
    assert 'wet street says "DAY OFF"' in now["street"]["line"]
    assert any(face["role"] == "paint" for face in now["looks"]["signs"])
    assert not any(face["role"] == "paint" for face in before["looks"]["signs"])
    assert words(b) == "nothing-due" and words(c) == "greeting"
    # A scout's report can show the wall, never its active lettering.
    data = build(actor(game, c), zone, Perception(), game.core.loop.content,
                 132, 50, "17:33", False, game.clock.now_tick(), scouted=actor(game, b).visible)
    assert "DAY OFF" not in signs(data)
    assert not any(face["role"] == "paint" for face in data["looks"]["signs"])
    # A caller in the pit may see lights at the edge of a large plan.
    # Their eye-level view should stay on the stage.
    pit = build(replace(actor(game, c), x=26, y=19), zone, Perception(), game.core.loop.content,
                132, 50, "17:33", False, game.clock.now_tick())
    assert pit["street"]["scene"] == "scene-mike"
    game.clock.advance(60 * TICK_HZ - 1)
    game.core.lattice.interlock.compose()
    assert "DAY OFF" in signs(see(b))
    game.clock.advance(1)
    game.core.lattice.interlock.compose()
    assert signs(see(b)) == signs(before)
    assert see(b)["street"] == before["street"]
    assert words(b) == "greeting"


def test_only_a_committed_plate_lights_up(runners: tuple[Any, ...]) -> None:
    game, a, _, _ = runners
    terminal = game.core.world.zones["sodium-row"].objects["house-lights-sign-grid"]
    runner = at_press(game, a)
    intent(game, a, "menu_select", row="post:9:sign-grid")
    assert not runner.procedure and "message" not in terminal.state
    intent(game, a, "menu_select", row="post:0:sign-grid")
    assert runner.procedure and runner.procedure.message == "STILL ME"
    intent(game, a, "lat.cancel")
    game.step(FLIP_SECONDS * TICK_HZ)
    assert not runner.procedure and not game.core.commerce.pending and "message" not in terminal.state
    act(game, a, Frame("key", {"k": "e", "t": 0}))
    intent(game, a, "menu_select", row="post:2:sign-grid")
    assert runner.procedure and runner.procedure.message == "HI MUM"
    game.step(runner.procedure.until - game.clock.now_tick())
    heat = runner.trace
    assert game.core.commerce.pending
    game.commit_commerce(error=True)
    assert runner.trace == heat and "message" not in terminal.state


def test_a_second_runner_can_replace_the_plate_during_a_flip(runners: tuple[Any, ...]) -> None:
    game, a, b, _ = runners
    first = at_press(game, a)
    second = at_press(game, b, (39, 16))
    intent(game, a, "menu_select", row="post:0:sign-grid")
    intent(game, b, "menu_select", row="post:2:sign-grid")
    assert first.procedure and second.procedure and first.procedure.until < second.procedure.until
    terminal = game.core.world.zones["sodium-row"].objects["house-lights-sign-grid"]
    game.step(first.procedure.until - game.clock.now_tick())
    game.commit_commerce()
    assert terminal.state["message"] == "STILL ME" and second.procedure
    game.step(second.procedure.until - game.clock.now_tick())
    game.commit_commerce()
    assert terminal.state["message"] == "HI MUM"
    act(game, a, Frame("key", {"k": "e", "t": 0}))
    menu = room_menu(game, a)
    assert "HI MUM" in menu["detail"] and menu["rows"][-1]["cells"] == ["Restore shop names"]
    intent(game, a, "menu_select", row="control:sign-grid")
    assert first.procedure
    game.step(first.procedure.until - game.clock.now_tick())
    game.commit_commerce()
    assert "message" not in terminal.state and terminal.state["enabled"]


def test_the_ticket_and_the_apprentice_leave_the_liar_alone(runners: tuple[Any, ...]) -> None:
    game, a, _, _ = runners
    place(game, a, "sodium-row", (40, 16))
    runner = enter(game, a, "lat-house-lights")
    lat = game.core.lattice

    def floor() -> dict[str, Any]:
        return lat.encounters.view(a.session, runner, lat.view(a.session, runner))[1]

    assert [c["label"] for c in floor()["cells"]] == [
        "Ballast", "Tube rack", "Catwalk", "Offcuts", "Sign press", "Pay box"]
    for room, sheet, phrase in (("room-1", "scene-glass-note", "Nine years"),
                                ("room-3", "scene-sign-mum", "waves at the lamps")):
        runner.room = room
        assert all(cell.get("drawing") for cell in floor()["cells"])
        act(game, a, Frame("key", {"k": "e", "t": 0}))
        page = floor()
        assert page["reading"]["picture"] == sheet and phrase in page["reading"]["text"]
        assert not page["actions"]
        act(game, a, Frame("key", {"k": "escape", "t": 0}))
    runner.room = "room-5"
    guarded = floor()
    assert guarded["label"].startswith("SUSPECT: ") and guarded["observation_label"] == "Pay box"
    assert not any(c.get("drawing") for c in guarded["cells"])
    assert "insert" not in guarded["room"] and len(guarded["room"]["ice"]) == 4
    act(game, a, Frame("key", {"k": "e", "t": 0}))
    dispute = floor()
    assert "reading" not in dispute and dispute["circuit"]["alarms"]
    assert any("UNVERIFIED" in r["cells"][0] for r in dispute["rows"])


def test_the_apprentice_can_talk_about_the_rack_after_any_run(runners: tuple[Any, ...]) -> None:
    game, a, *_ = runners
    contact = game.core.world.content.dialogue["row-unmoored-runner"]
    facts = game.core.dialogue.facts(a.session, contact)

    def hands(**changes: Any) -> bool:
        return any(o.ref == "cut-outs" for o in eligible_offers(contact, replace(facts, **changes)))

    assert not hands() and not hands(core_runs={"lat-tin-halo": {}})
    assert hands(core_runs={"lat-house-lights": {}})
    assert not hands(core_runs={"lat-house-lights": {}}, marked=True)
    miss = replace(contact.lines[0], when=("sign_reads UNKNOWN",))
    city = game.core.world.content
    other = replace(contact, lines=(miss, *contact.lines[1:]))
    broken = replace(city, dialogue={**city.dialogue, contact.id: other})
    assert any("no sign reads" in str(e) for e in validate(broken))


def test_the_controls_only_offer_printable_plates_that_fit_the_signs(runners: tuple[Any, ...]) -> None:
    game, *_ = runners
    city = game.core.loop.content
    core = city.cores["lat-house-lights"]
    press = core.rooms[4]
    control, = press.controls
    assert control.reset_seconds == 60 and SIGN_CELLS == 20
    look = city.looks["sodium-row"]
    assert look.marquee and len(look.marquee.signs) == 6
    for changes, reason in [
        ({"messages": ("STILL ME", "STILL ME")}, "distinct short sign messages"),
        ({"messages": ("A" * 21,)}, "distinct short sign messages"),
        ({"messages": ("GO\x1b",)}, "distinct short sign messages"),
        ({"messages": ("GO",)}, "match the posters"),
        ({"permission": "contract"}, "public sign grid"),
        ({"echo": ("Street", "Receiver")}, "immediate street door or light"),
        ({"echo": ("界" * 28, "Receiver")}, "54 printable cells"),
        ({"echo": ("Street", "Ring\x1b")}, "54 printable cells"),
    ]:
        fake = replace(press, controls=(replace(control, **changes),))
        edited = replace(core, rooms=tuple(fake if room == press else room for room in core.rooms))
        broken = replace(city, cores={**city.cores, core.id: edited})
        assert any(reason in str(e) for e in validate(broken))
    fake_look = replace(look, marquee=replace(look.marquee, signs=((0, 0),)))
    broken = replace(city, looks={**city.looks, look.id: fake_look})
    assert any("fit every sign" in str(e) for e in validate(broken))


def test_a_letter_in_the_hand_is_private_and_never_part_of_the_grid(runners: tuple[Any, ...]) -> None:
    game, a, b, c = runners
    city = game.core.world.content
    zone = game.core.world.zones["sodium-row"]
    speech = game.core.dialogue
    pid = b.session.player_id
    speech.game.players[pid].progress["told"] = {"row-unmoored-runner": ["cut-outs", "bend"]}
    speech.game.touch(pid)
    press = at_press(game, a)
    place(game, b, zone.id, (73, 12))
    place(game, c, zone.id, (74, 12))
    cache = {b.session.id: Perception(), c.session.id: Perception()}

    def see(client: FakeClient) -> dict[str, Any]:
        return build(actor(game, client), zone, cache[client.session.id], city, 120, 36,
                     "17:33", False, game.clock.now_tick(),
                     remembers=lambda w: speech.remembers(client.session, w))

    earlier = see(b)
    assert earlier["street"]["fill_blank"] == [4, "R"]
    assert earlier["street"]["scene"] == "scene-solder"
    assert "fill_blank" not in see(c)["street"]
    place(game, b, zone.id, (77, 12))
    here = see(b)
    assert here["street"]["fill_blank"] == [10, "R"]
    assert any(face["text"].strip() == "SPA E PA TS" for face in here["looks"]["signs"])
    intent(game, a, "menu_select", row="post:1:sign-grid")
    assert press.procedure
    game.step(press.procedure.until - game.clock.now_tick())
    game.commit_commerce()
    for client in (b, c):
        current = see(client)
        assert current["street"]["scene"] == "scene-sign-day"
        assert "fill_blank" not in current["street"]
    game.clock.advance(60 * TICK_HZ)
    game.core.lattice.interlock.compose()
    assert see(b)["street"]["fill_blank"] == [10, "R"]
    assert "fill_blank" not in see(c)["street"]
    look = city.looks[zone.id]
    first = next(o for o in look.observations if o.fill_blank)
    for change in ({"fill_blank": (3, "R")}, {"fill_blank": (4, "\x1b")}, {"when": ()}):
        other = replace(look, observations=(replace(first, **change), *look.observations))
        edited = replace(city, looks={**city.looks, zone.id: other})
        assert any("a held letter" in str(e) for e in validate(edited))
