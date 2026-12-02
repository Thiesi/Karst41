"""S13 layouts through the real display and independent ANSI terminal."""

from copy import deepcopy
import re
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.door.cells import display_width
from karst41.door.model import Display
from karst41.server.protocol import Frame, encode
from tests.character_helpers import act, create, place
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer, LATTICE_PEER


@pytest.fixture(scope="module")
def sector_views():
    content = load_content(Path(__file__).parents[2]/"src/karst41/content")
    game = HeadlessServer(content, character_state={})
    callers = []
    for uid, name, tile in ((1, "First", (30, 5)), (2, LATTICE_PEER.text, (31, 6))):
        caller = game.connect({"user_id": uid, "handle": f"BBS界{uid}", "node_name": "test"})
        create(game, caller, archetype=0, name=name, card="none")
        place(game, caller, "core-plaza", tile)
        act(game, caller, Frame("key", {"k": "j", "t": 0}))
        game.commit_commerce()  # Commit the authored entrance-cell discovery.
        callers.append(caller)
    lattice = game.core.lattice
    views = {}
    for sid, sector in lattice.sectors.records.items():
        for caller in callers:
            player = game.core.characters.players[caller.session.player_id]
            lattice.saved(player)["found_cells"] = {sid: [cell.id for cell in sector.cells]}
            presence = lattice.presences[player.id]
            presence.sector, presence.cell = sid, lattice.sectors.entrance(sid)
        views[sid] = lattice.view(callers[0].session, lattice.presences[callers[0].session.player_id])
    return content, views


def draw(info, content, body, width, height, tier):
    display = Display(replace(info, width=width, height=height, color_depth=tier))
    display.receive(Frame("welcome", {"keymap": asdict(content.keymaps), "palette": asdict(content.palette)}), 0)
    frame = Frame("view", {"rev": 1, "kind": "lattice", "body": body})
    encode(frame)
    display.receive(frame, 1)
    terminal = FakeTerminal(width, height)
    terminal.write(display.render(1)[0])
    return display, terminal


@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
@pytest.mark.parametrize("tier", ["16", "256", "truecolor"])
def test_design_ui_3_all_eleven_layouts_no_overlap_and_wide_peer(info, sector_views, size, tier, golden):
    # #350 4a (terminal UI 3 l.589-602): glyphs by kind, never (nn); cores as
    # buildings with their initial; a 2-row caption of where you are and every link.
    content, views = sector_views
    width, height = size
    for body in views.values():
        display, terminal = draw(info, content, body, width, height, tier)
        screen = terminal.screen_text()
        assert "INTEG ██████████ 100" in screen and "TRACE " in screen
        assert re.search(r"BODY .*SAFE", screen), screen
        assert "Runner界" in screen and "Pick" in screen and "Umbrella" in screen
        assert not re.search(r"\(\d\d\)", screen) and "[C" not in screen
        for name in ("RUNNER", "NEAR", "RIG"):
            assert "─ "+name+" ─" in screen
        positions = set()
        area = display.layout.viewport
        columns, rows = body["layout_size"]
        spacing = (area.height-3-3)//(rows-1)
        for cell in body["cells"]:
            x = area.x+2+cell["x"]*(area.width-5)//(columns-1)
            y = area.y+1+cell["y"]*spacing
            core = cell["kind"] == "core_entrance"
            occupied = {(px, y) for px in range(x-1, x+2)} if core else {(x, y)}
            assert not positions.intersection(occupied)
            positions.update(occupied)
            if core:
                assert terminal.cell(x, y) == ("?" if cell.get("offline") else
                                               next(ch.upper() for ch in cell["label"] if ch.isalpha()))
            else:
                assert terminal.cell(x, y) in "■╪∙∩∞"
        caption_rows = screen.splitlines()[area.y+area.height-3:area.y+area.height-1]
        here = next(cell for cell in body["cells"] if cell["id"] == body["me"]["cell"])
        assert caption_rows[0][area.x+1:].startswith(here["label"]), caption_rows
        golden(f"lattice_{body['sector']}_{width}x{height}", terminal, tier)


def test_body_hits_and_escape_are_visible_while_jacked(info, sector_views):
    content, views = sector_views
    body = deepcopy(views["lat-core"])
    display, terminal = draw(info, content, body, 80, 24, "256")
    normal = terminal.styles[(0, 0)]
    body["me"].update(hit_serial=1, body_hp=100, escape_ticks=15, interruptions=2)
    display.receive(Frame("view", {"rev": 2, "kind": "lattice", "body": body}), 2)
    terminal.write(display.render(2)[0])
    assert "ESCAPE 1.5s" in terminal.screen_text() and "Interruptions 2/3" in terminal.screen_text()
    assert "HP 100/" in terminal.screen_text() and terminal.styles[(0, 0)] != normal
    terminal.write(display.render(2.2)[0])
    assert terminal.styles[(0, 0)] == normal
    assert display.key("up", 3)[0].data["k"] == "up"
    assert display.key("7", 4)[0].data["k"] == "7"


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
@pytest.mark.parametrize('tier', ['16', '256', 'truecolor'])
def test_issue_67_fractional_ice_numbers_are_compact_without_changing_state(info, sector_views, size, tier):
    content, views = sector_views
    body = deepcopy(views['lat-core'])
    body['room'] = {'ice': [{'id': 'fractional-ice', 'name': 'Sandman',
        'integrity': 19.9925, 'maximum': 40, 'phase': 'idle', 'role': 'sentinel',
        'trigger': 'active', 'damage': 10.0075, 'meat': 0, 'counter': 'Move or shield.'}],
        'data': [], 'controls': []}
    body['me'].update(target='fractional-ice', integrity=19.9925)
    original = deepcopy(body)
    _, terminal = draw(info, content, body, *size, tier)
    screen = terminal.screen_text()
    assert '19.99/40' in screen  # #350 4d: the target's row keeps its integrity; the damage line is gone.
    assert 'INTEG ' in screen and ' 19.99' in screen
    assert '19.9925' not in screen and '10.0075' not in screen
    assert body == original


def captions(content):
    """Every shipped sector's cells with their caption inputs, all cells known."""
    for sid, sector in content.sectors.items():
        cells = [{"id": c.id, "x": c.pos[0], "y": c.pos[1], "label": c.label} for c in sector.cells]
        ids = {c.id for c in sector.cells}
        edges = [{"a": c.id, "b": o} for c in sector.cells for o in c.neighbours if o in ids and c.id < o]
        labels = {c.id: c.label for c in sector.cells}
        for cell in sector.cells:
            yield sid, sector, cells, edges, cell, [labels[o] for o in cell.neighbours if o in ids]


@pytest.mark.parametrize("size, most", [((80, 24), 3), ((132, 50), 2)])
def test_350_every_shipped_cell_captions_whole_where_you_are_first(sector_views, size, most):
    # Technical lead's caption ruling (a) on #350 4a and the presentation lead's
    # reading: row 1 starts with where you are; links follow, a whole "→ name"
    # each, beside the place when a group fits; never cut; at most 3 rows at
    # 80x24 and 2 at 132x50; every Sodium Row cell in 2.
    from karst41.door.views.lattice import caption
    from karst41.layout import compute
    content, _ = sector_views
    width = compute(*size).viewport.width-2
    three = []
    for sid, sector, cells, edges, cell, neighbours in captions(content):
        rows = caption(cells, edges, cell.id, width)
        assert len(rows) <= most, (sid, cell.id, rows)
        three += [cell.id] if len(rows) == 3 else []
        # The place is the cell's name alone; the frame title names the sector.
        assert rows[0] == cell.label or rows[0].startswith(cell.label+"  "), (sid, cell.id, rows)
        assert all(display_width(row) <= width and "..." not in row for row in rows), (sid, cell.id, rows)
        for label in neighbours:  # Each link whole, on exactly one row.
            assert sum(bool(re.search("[←↑→↓] "+re.escape(label)+"(  |$)", row)) for row in rows) == 1, \
                (sid, cell.id, label, rows)
        if sid == "lat-sodium-row":
            assert len(rows) <= 2, (cell.id, rows)
    assert len(three) <= (26 if size == (80, 24) else 0), three  # The cells listed on #350 4a.


def test_350_a_third_caption_row_costs_the_field_no_cell_or_link(info, sector_views):
    # At 80x24 the third row is the field's spare bottom row: every known cell
    # and link still draws, and the cell you're in is never pushed off.
    from karst41.door.views.lattice import caption
    from karst41.layout import compute
    content, views = sector_views
    width = compute(80, 24).viewport.width-2
    tall = {}
    for sid, sector, cells, edges, cell, _ in captions(content):
        if len(caption(cells, edges, cell.id, width)) == 3:
            tall.setdefault(sid, cell.id)
    assert tall  # The sectors with the 26 three-row cells listed on #350 4a.
    for sid, here in tall.items():
        body = deepcopy(views[sid])
        body["me"]["cell"] = here
        display, terminal = draw(info, content, body, 80, 24, "256")
        area = display.layout.viewport
        columns, rows = body["layout_size"]
        spacing = (area.height-3-3)//(rows-1)
        at = {c["id"]: (area.x+2+c["x"]*(area.width-5)//(columns-1), area.y+1+c["y"]*spacing) for c in body["cells"]}
        lowest = max(y for _, y in at.values())
        assert lowest < area.y+area.height-3  # The caption starts below every cell row.
        for cell in body["cells"]:
            x, y = at[cell["id"]]
            assert terminal.cell(x, y) != " ", (sid, cell["id"])
        for edge in body["edges"]:
            (ax, ay), (bx, by) = at[edge["a"]], at[edge["b"]]
            if max(abs(bx-ax), abs(by-ay)) > 2:
                assert terminal.cell((ax+bx)//2, (ay+by)//2) in "─│═║·:┄┆", (sid, edge)
        screen = terminal.screen_text().splitlines()
        label = next(c["label"] for c in body["cells"] if c["id"] == here)
        assert screen[area.y+area.height-3][area.x+1:].startswith(label), (sid, screen[area.y+area.height-3])
        assert screen[area.y+area.height-1][area.x+1:].strip(), (sid, "the third caption row")


def test_350_no_core_owner_shares_the_cells_colour_at_any_tier(sector_views):
    # Presentation lead (#351): buildings read apart from cells at every tier and
    # colour-vision variant, so no owner role equals the cell role.
    from karst41.door.views.lattice import owner_role
    from types import SimpleNamespace
    content, _ = sector_views
    roles = content.palette.roles
    owners = {owner_role(owner, SimpleNamespace(roles=roles)) for owner in
              ['private', 'neutral', 'civic', 'vesper', *[f.removeprefix('faction_') for f in roles if f.startswith('faction_')]]}
    for tier in ('truecolor', '256', '16'):
        for variant, cell in roles['lattice_cell'][tier].items():
            same = sorted(o for o in owners if roles[o][tier][variant] == cell)
            assert not same, (tier, variant, cell, same)


def test_351_a_slot_reserved_by_a_multi_slot_program_reads_as_reserved(info, sector_views):
    # #351 review 7314715919: inside a core the server names a slot held by a
    # multi-slot program "Reserved by N" with no program of its own
    # (encounters.py:1373-1374); it never reads as an empty, loadable slot.
    content, views = sector_views
    body = deepcopy(views["lat-core"])
    body["me"]["rig"] = [{"slot": 1, "program": "prg_umbrella", "name": "Umbrella", "cd": 0},
                         {"slot": 2, "program": None, "name": "Reserved by 1", "cd": 0},
                         {"slot": 3, "program": None, "name": "Empty", "cd": 0}]
    for size in ((80, 24), (132, 50)):
        _, terminal = draw(info, content, body, *size, "256")
        screen = terminal.screen_text()
        assert "2 Reserved by 1" in screen and "2 empty" not in screen
        assert "3 empty" in screen and re.search(r"1 Umbrella +ready", screen)


def test_351_links_past_the_caption_rows_are_counted_never_dropped(info, sector_views):
    # #351 review 7314715919: with names too long for the rows under the field,
    # the caption says how many more links there are.
    content, views = sector_views
    body = deepcopy(views["lat-sodium-row"])
    degree = {c["id"]: sum(c["id"] in (e["a"], e["b"]) for e in body["edges"]) for c in body["cells"]}
    here = body["me"]["cell"] = max(degree, key=degree.get)  # A four-link cell.
    near = {e["b"] if e["a"] == here else e["a"] for e in body["edges"] if here in (e["a"], e["b"])}
    assert len(near) == 4
    long = "A long cell name that fills a caption row"  # Each "→ name nnn" fits one row; four don't fit three.
    for cell in body["cells"]:
        if cell["id"] in near:
            cell["label"] = long+" "+cell["id"][-3:]
    display, terminal = draw(info, content, body, 80, 24, "256")
    area = display.layout.viewport
    rows = terminal.screen_text().splitlines()[area.y+area.height-3:area.y+area.height]
    shown = sum(row.count(long) for row in rows)
    marker = re.search(r"\+(\d+) more", "\n".join(rows))
    assert marker and shown+int(marker.group(1)) == len(near), rows


def test_351_danger_rows_are_never_dropped_when_the_panel_is_short(info, sector_views):
    # #351, technical lead's ruling from terminal UI 3 l.619-621: when even the
    # last level is too tall, the rig packs three to a row, then optional rows
    # give way into "+n more"; RUNNER, body safety, black-ICE risk, every SWEEP,
    # ESCAPE and the active cast stay. The presentation lead's extreme state:
    # a warning ICE, escape, cast, sweep, two events and crew at 80x24.
    from tests.door.test_encounter_render import encounter_views
    content, bodies = encounter_views()
    body = deepcopy(bodies["silt"])  # A warning Sweeper, a sweep, an escape, black-ICE risk.
    assert body["room"]["ice"][0]["phase"] == "warning" and body["sweep_warnings"] and body["me"]["escape_ticks"]
    cells = [cell["id"] for cell in body["cells"]]
    body["sweep_warnings"] = [*body["sweep_warnings"], {"cell": cells[-1], "ticks": 31}]
    body["event"] = {"plans": [{"summary": "Choir Surge 10m"}, {"summary": "Curfew 20m"}]}
    body["runner_target"] = {"id": "x", "name": "Target", "integrity_percent": 50, "burn_allowed": True}
    body["crew"] = [{"name": "Ally", "hp_pct": 64, "zone": "here"}]
    body["published_patrol"] = True
    body["me"].update(cast={"name": "Pick", "ticks": 5}, shield={"name": "Bunker", "budget": 14}, decoy=10,
                      rig=[{"slot": i+1, "program": "p", "name": n, "cd": 0} for i, n in enumerate(
                          ("Pick", "Umbrella", "Understudy", "Smoke", "Anchor", "Tourniquet", "Signet"))])
    display, terminal = draw(info, content, body, 80, 24, "16")
    screen = terminal.screen_text()
    side = "\n".join(row[display.layout.side.x:display.layout.side.x+display.layout.side.width]
                     for row in screen.splitlines()[display.layout.viewport.y:
                                                   display.layout.viewport.y+display.layout.viewport.height])
    for kept in ("─ RUNNER ", "INTEG 100  TRACE 0", "BODY NPC RISK", "BLACK ICE / BODY RISK",
                 "ESCAPE 1.9s", "Pick 0.5s", "─ RIG ", "7 "):
        assert kept in side, (kept, side)
    assert side.count("SWEEP ") == 2, side
    assert re.search(r"\+\d+ more", side), side
    assert re.search(r"‼ Sweeper \S+  warning", screen), screen  # The ICE warning, below the graph (#350 4d row).


def test_351_with_only_danger_rows_left_the_rig_says_what_it_cannot_show(info, sector_views):
    # #351 review 7315889310: many sweeps, an escape, a cast and black-ICE risk
    # at 80x24 leave only never-dropped rows; the rig keeps its heading and
    # counts the slots it can't show, never a silent cut.
    from tests.door.test_encounter_render import encounter_views
    content, bodies = encounter_views()
    body = deepcopy(bodies["silt"])
    cells = [cell["id"] for cell in body["cells"]]
    body["sweep_warnings"] = [{"cell": cid, "ticks": 20+i} for i, cid in enumerate(cells[:8])]
    assert len(body["sweep_warnings"]) == 8  # One row more than 80x24 holds with the rig.
    body["me"].update(cast={"name": "Pick", "ticks": 5},
                      rig=[{"slot": i+1, "program": "p", "name": n, "cd": 0} for i, n in enumerate(
                          ("Pick", "Umbrella", "Understudy", "Smoke", "Anchor", "Tourniquet", "Signet"))])
    display, terminal = draw(info, content, body, 80, 24, "16")
    side = [row[display.layout.side.x:display.layout.side.x+display.layout.side.width]
            for row in terminal.screen_text().splitlines()[display.layout.viewport.y:
                                                           display.layout.viewport.y+display.layout.viewport.height]]
    text = "\n".join(side)
    assert text.count("SWEEP ") == 8 and "ESCAPE 1.9s" in text and "Pick 0.5s" in text, text
    assert "BLACK ICE / BODY RISK" in text and "─ RIG " in text, text
    assert re.search(r"\+\d+ more slots", text), text


def test_351_a_found_hidden_link_reads_apart_from_the_dot_field(info, sector_views):
    # #351 presentation lead's ruling on review 7316616058: the field is ASCII
    # "." in the dim role; a found hidden horizontal link keeps "·" in the
    # cells' light role. On Sodium Row with c19 found, the c18-c19 link is "·"
    # in light, and no field cell on that row is "·".
    content, views = sector_views
    body = views["lat-sodium-row"]
    assert any(c["id"] == "lat-sodium-row-c19" for c in body["cells"])  # Found.
    display, terminal = draw(info, content, body, 80, 24, "256")
    area = display.layout.viewport
    columns, rows = body["layout_size"]
    spacing = (area.height-3-3)//(rows-1)
    at = {c["id"]: (area.x+2+c["x"]*(area.width-5)//(columns-1), area.y+1+c["y"]*spacing) for c in body["cells"]}
    (ax, y), (bx, _) = at["lat-sodium-row-c18"], at["lat-sodium-row-c19"]
    # The cells' light, as the terminal shows it: a found cell that isn't yours (c19 itself).
    light = terminal.styles[at["lat-sodium-row-c19"]]
    field = terminal.styles[(area.x+1, area.y)]
    link = list(range(ax+1, bx))
    assert link and all(terminal.cell(x, y) == "·" and terminal.styles[(x, y)] == light for x in link)
    assert light != field
    spans = {x for e in body["edges"] if e["kind"] == "hidden" and at[e["a"]][1] == at[e["b"]][1] == y
             for x in range(min(at[e["a"]][0], at[e["b"]][0])+1, max(at[e["a"]][0], at[e["b"]][0]))}
    stray = [x for x in range(area.x, area.x+area.width) if terminal.cell(x, y) == "·" and x not in spans]
    assert not stray, stray
    assert "." in terminal.screen_text().splitlines()[area.y]  # The field itself is ASCII ".".


def test_351_the_lamp_tile_keeps_its_light_colour(sector_views):
    # #351 review 7317440165: the zone lamp tile's colour is the `light` role
    # (tiles.json, zone_view.py:83); the Lattice's cells have their own role.
    content, _ = sector_views
    assert content.tiles["light"].colour == "light"
    roles = content.palette.roles
    assert roles["light"]["16"]["default"] == 11 and roles["light"]["256"]["default"] == 229
    assert roles["light"]["truecolor"]["default"] == "#FDE68A"
    assert roles["lattice_cell"] != roles["light"]
