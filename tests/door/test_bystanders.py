"""UI 2, architecture 5.4. Looking never improves a caller's sight."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.server.npcs.templates import make_actor
from karst41.server.protocol import Frame
from karst41.server.views.by_street import GLANCE
from karst41.server.views.zone_view import Perception, build
from karst41.server.world import on_foot
from tests.combat.test_firing_view import play
from tests.presentation.budget import Caller


@pytest.fixture(scope="module")
def places() -> ContentTree:
    return load_content(Path("src/karst41/content"))


@pytest.mark.parametrize("w,h,tier", [(80, 24, "16"), (120, 36, "256"), (132, 50, "truecolor")])
def test_ui_2_across_the_floor_to_a_person(places: ContentTree, w: int, h: int, tier: str) -> None:
    c = Caller(places, w, h, tier, "sodium-tin-halo", presentation=True)
    view = c.display
    image = play(c)
    assert "places" in image and "people" in image and "F fire" not in image
    assert "Halo bouncer" in play(c, ",")
    image = play(c, "right")
    who = view.observing
    assert who and view.body["street"]["people"][who]["face"] == "face-halo-kestrel-crew"
    assert all(v in image for v in ("Kestrel crew", "walk over", "ticket", "@", "Verifier界"))
    assert "Halo bouncer" in play(c, "left")
    play(c, ",")
    assert view.observing == who
    play(c, "e")
    assert view.kind == "zone" and c.avatar.actor.position == (10, 12)  # out of reach
    image = play(c, ".", 14)
    assert view.observing == who and view.body["street"]["people"][who]["beside"]
    assert c.avatar.actor.position != (10, 12)
    assert "E talk" in image
    image = play(c, "e", 4)
    assert view.observing is None and view.body["portrait"] == "face-halo-kestrel-crew"
    assert "Double shift" in image and "Ask why" in image
    assert "[,] look" in play(c, "b", 3)


def test_ui_2_local_look_leaves_without_a_meeting_and_yields_to_danger(places: ContentTree) -> None:
    c = Caller(places, 80, 24, "256", "sodium-tin-halo", presentation=True)
    view = c.display
    play(c, ",")
    play(c, "escape")
    assert view.observing is None and view.kind == "zone"
    play(c, ",")
    play(c, "right")
    play(c, ".", 2)
    assert c.avatar.walking
    play(c, "b", 3)
    assert view.observing is None and not c.avatar.walking
    play(c, ",")
    assert view.observing
    body = {**view.body, "hazards": [{"warning": 4, "escape": ["up"]}]}
    view.receive(Frame("view", {"rev": view.revision+1, "kind": "zone", "body": body}), 100)
    assert view.observing is None
    view.key(",", 101)
    assert view.observing is None


@pytest.mark.parametrize("km,fire,kit", [("vi", "f", "i"), ("arrows", "F", "I")])
def test_ui_10_getting_around_before_a_fight(places: ContentTree, km: str, fire: str, kit: str) -> None:
    c = Caller(places, 80, 24, "16", "terraces-blocks", presentation=True, start=(103, 4))
    view = c.display
    c.client.session.keymap_id = view.selected_keymap = km
    assert f"{kit} kit" in play(c, ticks=2).splitlines()[-2]
    assert f"{fire} fire" in view.body["hint"] and f"{kit} inventory" in view.body["hint"]
    now = view.last_render + 1
    assert view.key("?", now) == [Frame("intent", {"name": "walk_stop", "args": {}})]
    for i, (w, h) in enumerate(((80, 24), (80, 25), (80, 26), (80, 27), (80, 28), (80, 36),
                                (120, 36), (132, 50))):
        view.resize(replace(view.info, width=w, height=h))
        # Opening or resizing snapshots the guide locally. No new information.
        guide = view.local["_guide"]
        t = now + 1 + i
        view.render(t)
        cover = " ".join(view.previous.screen_text().split())
        for key in ("Getting around", "crew or invite", "Ctrl-P read the log",
                    "Tab target", f"{fire} fire/strike", f"{kit} kit and supplies"):
            assert key in cover, (w, h, key)
        for key, action in guide.keys:
            assert f"{key} {action}" in cover, (w, h, key)
        assert view.key("pgdn", t+.1) == []
        view.render(t+.3)
        instructions = view.previous.screen_text()
        assert "GETTING AROUND" in instructions and "IN A FIGHT" in instructions
        assert "A menu never pauses the city." in instructions
        for key, text in guide.tips:
            assert text in instructions, (w, h, key, text)
        assert "Shift-Tab" in instructions and "Press again when ready." in instructions
    assert view.key("escape", now + 10) == []
    assert view.local is None


def test_ui_2_your_name_once_on_each_sheet(places: ContentTree) -> None:
    c = Caller(places, 80, 24, "16", "terraces-blocks", presentation=True, start=(103, 4))
    play(c)
    name = c.display.body['me']['name']
    for key, label in (('p', 'CHARACTER'), ('s', 'SKILLS')):
        header = play(c, key, 3).splitlines()[0]
        assert f'{label} - {name}' in header and header.count(name) == 1
        assert 'CONTESTED' in header and 'PvP G5+' in header


def test_ui_10_bound_comma_and_vi(places: ContentTree) -> None:
    c = Caller(places, 80, 24, "256", "sodium-tin-halo", presentation=True)
    view = c.display
    view.selected_keymap = "vi"
    view.dirty = True
    assert "kjhl walk" in play(c)
    km = next(t for t in view.keymap["keymaps"] if t["id"] == "vi")
    km["bindings"]["inventory"] = [","]
    view.dirty = True
    assert "[,] look" not in play(c)
    result = view.key(",", 5)
    assert view.observing is None and result and result[0].data["k"] == ","


def test_5_4_no_second_sight_or_unmasking(places: ContentTree) -> None:
    c = Caller(places, 80, 24, "256", "sodium-row", presentation=True, start=(13, 6))
    world = c.game.core.world
    zone = world.zones["sodium-row"]
    person = make_actor(places.npcs["npc-plainclothes-warden"], "one", {})
    local = make_actor(places.npcs["npc-sodium-regular"], "two", {})
    peer = replace(local, kind="player", id="three")
    for a, mark in zip((person, local, peer), ((13, 7), (14, 7), (12, 7))):
        world.enter(a, zone.id, world.free_tile(zone.id, mark))

    def view(tick: int, scouted: bool = False) -> dict[str, Any]:
        return build(c.avatar.actor, zone, Perception(), places, 80, 24, '16:08',
                     False, tick, {person.position} if scouted else set(),
                     {person.id} if scouted else set())

    def seen(who: str) -> set[tuple[Any, ...]]:
        return {tuple(view(i * GLANCE)["street"]["people"][who].values()) for i in range(5)}

    assert seen(person.id) == seen(local.id)
    data = view(1)["street"]["people"]
    assert data[person.id]['figure'] == data[local.id]['figure'] == 'figure-hood'
    assert peer.id not in data and person.id in data and data[person.id]["talk"]
    # A shared portrait of a rain hood. No uniform or personal portrait,
    # even when the actor underneath it would have one in another zone.
    assert "Warden" not in str(data[person.id])
    assert data[person.id]["face"] == data[local.id]["face"] == "face-row-rain"
    world.enter(person, zone.id, world.free_tile(zone.id, (89, 3)))
    assert person.id not in view(2)["street"]["people"]
    scouted = view(2, True)
    assert any(n["id"] == person.id for n in scouted["nearby"])
    assert next(a['relay'] for a in scouted['actors'] if a['id'] == person.id)
    assert person.id not in scouted["street"]["people"]
    c.client.send(Frame("intent", {"name": "walk_near", "args": {"target": person.id}}))
    play(c, ticks=3)
    assert c.avatar.walking is None and c.avatar.actor.position == (13, 6)


@pytest.mark.parametrize("moved", (True, False))
def test_5_4_follow_the_last_disclosed_spot_only(places: ContentTree, moved: bool) -> None:
    c = Caller(places, 80, 24, "256", "sodium-tin-halo", presentation=True)
    play(c, ",")
    play(c, "right")
    target = c.display.observing
    assert target
    zone = c.game.core.world.zones["sodium-tin-halo"]
    person = zone.actors[target]
    old = person.position
    play(c, ".")
    assert c.avatar.walking and c.avatar.walking.goals == (old,)
    here = c.avatar.actor.position
    if moved:
        c.game.core.world.enter(person, zone.id, c.game.core.world.free_tile(zone.id, (34, 11)))
    play(c, ticks=18)
    assert c.avatar.walking is None and c.display.kind == "zone"
    if moved:
        # The last published step can finish. No trip to the empty seat,
        # no pursuit to a new one and no automatic use of either.
        assert max(abs(p-q) for p, q in zip(c.avatar.actor.position, here)) <= 1
        assert any("has moved on" in line["text"] for line in c.display.logs)
    else:
        assert max(abs(p-q) for p, q in zip(c.avatar.actor.position, old)) == 1
        assert c.display.body["street"]["people"][target]["beside"]


@pytest.mark.parametrize("w,h", [(80, 24), (132, 50)])
def test_5_2_walk_over_to_a_patient_taking_a_step(places: ContentTree, w: int, h: int) -> None:
    c = Caller(places, w, h, "256", "vatside-clinics", start=(2, 2), presentation=True)
    play(c, ",")
    v = c.display
    who = v.observing
    assert who and "Clinic patient" in v.previous.screen_text()
    play(c, ".")
    walk = c.avatar.walking
    assert walk and walk.person == who
    # The actual line outside Complaints. Keep the queue moving, and
    # check every published step. Arrival cannot start a conversation.
    for _ in range(32):
        before = c.avatar.actor.position
        play(c)
        assert on_foot.distance(before, c.avatar.actor.position) <= 1
        assert v.kind == "zone" and v.observing == who
        if not c.avatar.walking:
            break
    assert 0 < walk.adjustments <= 4 and not c.avatar.walking
    assert v.body["street"]["people"][who]["beside"]
    assert "hinge in my ankle" in play(c, "e", 4)


def test_5_2_5_4_four_public_steps_and_no_more(places: ContentTree) -> None:
    c = Caller(places, 80, 24, "256", "vatside-clinics", start=(2, 2), presentation=True)
    actor = c.avatar.actor
    assert on_foot.VISIBLE_STEPS == 4
    title = "Clinic patient"
    walk = on_foot.Walk(actor.zone, actor.position, actor.health, title, ((7, 2),), False,
                        person="one", wait_until=80, detours=3, gave_way=1)

    def shown(x: int, who: str = "one", name: str = title, *, relay: bool = False) -> dict[str, Any]:
        return {"actors": [{"id": who, "x": x, "y": 2, "relay": relay}],
                "nearby": [{"id": who, "name": name}],
                "street": {"people": {who: {"talk": True}}}}

    for view in (shown(8, "two"), shown(8, name="Warden"), shown(8, relay=True), shown(9)):
        assert not on_foot.in_sight(walk, actor, view)
    assert not on_foot.in_sight(replace(walk, yielded=True), actor, shown(8))
    assert not on_foot.in_sight(walk, replace(actor, visible=set()), shown(8))
    assert not on_foot.in_sight(walk, actor, {**shown(8), "street": {}})
    assert walk.goals == ((7, 2),) and not walk.adjustments
    for step, x in enumerate((8, 7, 8, 7), 1):
        walk.steps = (((3, 2), "right"),)
        assert on_foot.in_sight(walk, actor, shown(x))
        assert not walk.steps and walk.goals == ((x, 2),)
        assert on_foot.in_sight(walk, actor, shown(x))  # Still there.
        assert walk.adjustments == step
    assert (walk.wait_until, walk.detours, walk.gave_way) == (80, 3, 1)
    assert not on_foot.in_sight(walk, actor, shown(8))
    assert walk.goals == ((7, 2),)


def test_5_4_railway_work_is_at_the_published_platform(places: ContentTree) -> None:
    c = Caller(places, 80, 24, "256", "core-tram-hub", presentation=True, start=(42, 18))
    zone = c.game.core.world.zones["core-tram-hub"]
    worker = next(a for a in zone.actors.values() if a.name == "Fare collector")
    c.game.core.world.enter(worker, zone.id, (40, 18))
    view = build(c.avatar.actor, zone, Perception(), places, 80, 24, "05:00", True, 320)
    assert view["street"]["people"][worker.id]["line"] == "The collector looks under the platform seats."


def test_5_4_require_valid_public_observations(places: ContentTree) -> None:
    look = places.looks["sodium-row"]
    profile = replace(look.people["Sodium regular"], face="not-a-face", detail="\x1b",
                      stops=((-1, 0, "test"),))
    profile = replace(profile, figures=("no-such-figure", "face-dolf"))
    changed = replace(look, people={"unknown": profile})
    errors = str(validate(replace(places, looks={**places.looks, look.id: changed})))
    assert all(s in errors for s in ("public name", "public face", "distinct stops", "safe cells",
                                     "every bystander line", "compact foreground figures"))


def test_5_4_dolf_raises_the_glass_when_you_see_him_do_it(places: ContentTree) -> None:
    c = Caller(places, 80, 24, "256", "sodium-tin-halo", presentation=True, start=(24, 7))
    zone = c.game.core.world.zones["sodium-tin-halo"]
    who = next(a.id for a in zone.actors.values() if a.name == "Dolf")
    gestures = set()
    for i in range(12):
        view = build(c.avatar.actor, zone, Perception(), places, 80, 24, "23:00", True, i * GLANCE)
        person = view["street"]["people"][who]
        assert person["beside"]
        gestures.add((person["line"], person["figure"]))
    assert gestures == {
        ("Dolf holds a clean glass up to the dead sign.", "figure-rim"),
        ("Dolf rinses a glass. Then he rinses it again.", "figure-rim"),
        ("You see Dolf catch a drip on the back of a hand.", "figure-dolf"),
    }
