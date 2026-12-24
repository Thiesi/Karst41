"""An ordinary lift leaves a private, readable copy, including after a change of season."""

from dataclasses import replace
from typing import Any

from karst41.server.contracts.panels import Panel
from karst41.server.lattice.copies import copies
from karst41.server.protocol import Frame
from tests.character_helpers import act, place
from tests.lattice.test_engine import runners, intent, jack
from tests.lattice.test_encounters import room


def test_new_runner_can_select_practise_and_take_the_sheet_upstairs(runners: tuple[Any, ...]) -> None:
    game, reader, other, _ = runners
    place(game, reader, "vatside-wake-hall", (34, 15))
    presence = jack(game, reader)
    owner = game.core.contracts
    ice = owner.lat.encounters.defenders(presence)[0]
    player = owner.game.players[presence.player_id]
    panel = Panel(0, tab='journal')

    def page() -> dict[str, Any]:
        return owner.panels.body(reader.session, panel)

    def press(key: str) -> None:
        act(game, reader, Frame("key", {"k": key, "t": 0}))

    assert not presence.target
    press("tab")
    assert presence.target == ice.id
    press("1")
    assert presence.cast.target == ice.id
    game.step(presence.cast.until-game.clock.now_tick()+2)
    assert not ice.alive
    game.commit_commerce()
    press("e")
    prompt = owner.sim.external_views[reader.session.id][1]
    row = prompt["rows"][prompt["cursor"]]
    assert row["id"].startswith("lift:")
    intent(game, reader, "menu_select", row=row["id"])
    game.step(presence.procedure.until-game.clock.now_tick())
    assert "WOULD NOT" not in str(page())
    game.commit_commerce()
    press("b")
    game.step(4)
    assert player.id not in owner.lat.presences
    press("q")
    press("j")
    saved = owner.panels.menus[reader.session.id]
    assert saved.tab == "journal"
    shown = owner.panels.body(reader.session, saved)
    assert "WOULD NOT LET GO" in shown["detail"] and "Hall terminal" in shown["detail"]
    assert "WOULD NOT" not in str(owner.panels.body(other.session, panel))
    sibling = replace(player, id="other", progress={})
    assert not copies(sibling, owner.content)
    assert copies(player, owner.content)
    assert "lattice_receipts" in player.progress
    player.progress["lattice_receipts"].clear()
    assert not copies(player, owner.content)


def test_archive_is_retained_and_never_awarded_for_a_room_visit(runners: tuple[Any, ...]) -> None:
    game, reader, other, _ = runners
    place(game, reader, "sodium-tin-halo", (10, 14))
    presence = jack(game, reader)
    owner = game.core.contracts
    player = owner.game.players[presence.player_id]
    presence.cell = next(c.id for c in owner.lat.sectors.records[presence.sector].cells
                         if c.core_id == "lat-tin-halo")
    intent(game, reader, "lat.enter", core="lat-tin-halo")
    room(game, reader, "room-2")
    assert not copies(player, owner.content)
    enc = owner.lat.encounters
    data = next(d for d in enc.core(presence).graph.room(presence.room).data if d.kind == "text")
    key = enc.source(presence, data)
    source = owner.lat.sources.refresh(key, data, game.clock.now_tick())
    intent(game, reader, "lat.lift", target=data.id, generation=source.generation)
    game.step(presence.procedure.until-game.clock.now_tick())
    game.commit_commerce()
    copy, = copies(player, owner.content).values()
    assert "PAID IN FULL" in copy.text and copy.where == "Tin Halo / Back bar"
    changed = player.progress["lattice_receipts"]
    changed[key+":mission:other"] = changed.pop(key)
    assert not copies(player, owner.content)
    changed["old-season"+key[key.index(":"):]] = changed.pop(key+":mission:other")
    assert copies(player, owner.content)
