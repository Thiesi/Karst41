"""Game §§6, 9.4 and architecture §5.5.4. The occupied room and real ANSI."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import load_content
from karst41.content.validate import validate
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.contracts.test_first_job import first_job
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer
from tests.lattice.test_encounters import room
from tests.lattice.test_engine import intent, jack
from tests.presentation.test_client_foundations import display


def view(game: HeadlessServer, client: Any, p: Any) -> dict[str, Any]:
    lat = game.core.lattice
    kind, body = lat.encounters.view(client.session, p, lat.view(client.session, p))
    return {'kind': kind, 'body': body, 'rev': 1}


def drawn(content: Any, document: dict[str, Any], needles: tuple[str, ...]) -> None:
    for w, h, tier in [(80, 24, "16"), (100, 30, "256"), (120, 36, "256"), (132, 50, "truecolor")]:
        model = display(content, w, h, tier=tier)
        model.paint.pictures.sources = content.pictures
        model.receive(Frame('view', document), 1)
        term = FakeTerminal(w, h)
        term.write(model.render(2)[0])
        screen = term.screen_text()
        assert all(word in screen for word in needles), (tier, screen, needles)
        for (x, y), style in term.renditions.items():
            char = term.grid[y][x]
            if char.isalnum():
                assert style.foreground != style.background, (tier, x, y, char, style, screen)


def after_receipt(game: HeadlessServer, client: Any) -> None:
    """Let the actual receipt have its reading time before testing the answer."""
    pace = client.session.pace
    assert pace and not pace.capturing and pace.ends > game.clock.now_tick()
    game.step(pace.ends - game.clock.now_tick() + 1)
    assert client.session.pace is None


def test_the_latch_is_shared_but_both_orders_need_a_release(repo_root: Path) -> None:
    game, reader, owner, first = first_job(repo_root)
    place(game, reader, 'terraces-blocks', (72, 26))
    neighbour = game.connect({'user_id': 2, 'handle': 'Clamp', 'node_name': 'test'})
    create(game, neighbour, archetype=2, card='none')
    pid = neighbour.session.player_id
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, neighbour, 'sodium-tin-halo', (34, 9))
    proposal = owner.propose(pid, owner.offer('vesper-first-thing', pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    second, = (i for i in owner.state.engine.instances if i != first)
    place(game, neighbour, 'terraces-blocks', (71, 25))
    job = owner.state.engine.instances[second]
    owner.actions.perform(neighbour.session, second, job.stages[0].targets[0])
    game.commit_commerce()

    lat = game.core.lattice
    lat.jack_in(reader.session, 'stairwell-c-loan')
    game.commit_commerce()
    p = lat.presences[reader.session.player_id]
    intent(game, reader, 'lat.enter', core='lat-stairwell-c')
    job = owner.state.engine.instances[second]
    owner.actions.perform(neighbour.session, second, job.stages[1].targets[0])
    game.step(50)
    game.commit_commerce()
    game.step(2)
    assert owner.state.engine.instances[second].index == 2
    assert owner.state.engine.instances[first].index == 1
    drawn(owner.content, view(game, reader, p), ('OPEN', 'Inspect your order'))
    intent(game, reader, 'interact')
    button = view(game, reader, p)
    drawn(owner.content, button, ('your own parcel', 'Release your order', '3s / no trace'))
    response = 'The wire knocks back against your palm. No trace added.'
    sound = 'A shelf knocks twice inside the parcel hatch.'

    def releases(client: Any) -> list[str]:
        return [item["text"] for item in client.session.log_ring
                if item["text"] in (response, sound) or "Nobody touches it" in item["text"]
                or "Release parcel hatch changes" in item["text"]]

    intent(game, reader, 'menu_select', row='control:parcel-release')
    releasing = view(game, reader, p)
    assert releasing["body"]["room"]["cutaway"]["picture"] == "scene-solenoid-free"
    drawn(owner.content, releasing, ("OPEN", "B cancels release"))
    game.step(p.procedure.until-game.clock.now_tick())
    assert not releases(reader) and not releases(neighbour)
    game.commit_commerce()
    assert owner.state.engine.instances[first].index == owner.state.engine.instances[second].index == 2
    assert not releases(reader)
    after_receipt(game, reader)
    assert releases(reader) == [response]
    assert releases(neighbour) == [sound]


def test_latch_in_the_wall_opens_only_on_commit_and_changes_the_panel(repo_root: Path) -> None:
    game, client, owner, _ = first_job(repo_root)
    lat = game.core.lattice
    lat.jack_in(client.session, 'stairwell-c-loan')
    game.commit_commerce()
    p = lat.presences[client.session.player_id]
    assert not view(game, client, p)['body']['room']
    intent(game, client, 'lat.enter', core='lat-stairwell-c')
    closed = view(game, client, p)
    assert closed['body']['room']['cutaway']['picture'] == 'scene-solenoid'
    assert all('cutaway' not in c for c in closed['body']['cells'])
    drawn(owner.content, closed, ('SHUT', '3s / no trace', 'marked', 'HOUSING WIRING'))
    room(game, client, 'wiring')
    room(game, client, 'service')
    intent(game, client, 'interact')
    sheet = view(game, client, p)
    assert not sheet['body']['actions'] and not sheet['body']['rows']
    drawn(owner.content, sheet, ('NO FAULT FOUND', 'SERVICE LABEL', 'Esc/B'))
    intent(game, client, 'menu_close')
    room(game, client, 'wiring')
    room(game, client, 'release')
    intent(game, client, 'interact')
    button = view(game, client, p)
    drawn(owner.content, button, ('Release parcel hatch', 'shut', '120s ordinary reset',
                                  '3s / no trace', 'Start release'))
    intent(game, client, 'menu_select', row="control:parcel-release")
    live = view(game, client, p)
    drawn(owner.content, live, ("SHUT", "B cancels release"))
    power = live["body"]["room"]["cutaway"]["charge_ticks"]
    assert power == 30  # Game 6.4, three seconds at ten ticks a second.
    assert "Inspect switch" not in live["body"]["room"]["cutaway"]["hint"]
    act(game, client, Frame("key", {"k": "B", "t": 0}))
    assert view(game, client, p)["body"]["room"]["cutaway"] == closed["body"]["room"]["cutaway"]
    intent(game, client, 'interact')
    intent(game, client, 'menu_select', row="control:parcel-release")
    game.step(power // 2)
    more = view(game, client, p)
    for w, h, tier in [(80, 24, "16"), (120, 36, "256"), (132, 50, "truecolor")]:
        model = display(owner.content, w, h, tier=tier)
        model.paint.pictures.sources = owner.content.pictures
        area = model.layout.viewport
        frames = []
        term = FakeTerminal(w, h)
        for rev, document in enumerate((closed, live, more, closed), 1):
            model.receive(Frame("view", {**document, "rev": rev}), rev)
            term.write(model.render(rev+.2)[0])
            assert term.screen_text() == model.previous.screen_text()
            frames.append({(x, y): (term.grid[y][x], term.renditions.get((x, y)))
                           for y in range(area.y, area.bottom - 11)
                           for x in range(area.x + 1, area.right - 1)})
        if h == 50:
            row = next(y for y, line in enumerate(term.grid) if "PARCEL LATCH" in "".join(line))
            center = "".join(term.grid[row]).index("PARCEL LATCH") + len("PARCEL LATCH")//2
            pins = {x for x in range(area.x, area.right) if term.grid[row-2][x] == '▀'}
            assert pins == {center-2, center, center+2}
            assert not "".join(term.grid[row-1][area.x:area.right]).strip()
        cold, first, half, again = frames
        assert again == cold  # No power painted into the shared drawing.
        assert {k for k in first if first[k] != cold[k]} < {k for k in half if half[k] != cold[k]}
        assert any(first[k] != cold[k] for k in first)
    game.step(p.procedure.until-game.clock.now_tick())
    assert view(game, client, p)['body']['room']['cutaway'] == closed['body']['room']['cutaway']
    game.commit_commerce()
    game.step(2)
    opened = view(game, client, p)
    cut = opened['body']['room']['cutaway']
    assert cut['picture'] == 'scene-solenoid-free' and not cut['permitted']
    assert owner.world.zones['terraces-blocks'].objects['stairwell-c-parcel-hatch'].open
    drawn(owner.content, opened, ('OPEN', 'Escape to the street', 'Light comes', 'through the hole.'))
    intent(game, client, 'interact')
    again = view(game, client, p)
    assert not again['body']['actions'] and 'Start release' not in str(again)
    after_receipt(game, client)
    assert [entry["text"] for entry in client.session.log_ring].count(
        "The wire knocks back against your palm. No trace added.") == 1


@pytest.fixture(scope="module")
def content() -> Any:
    tree = load_content(Path(__file__).parents[2]/'src/karst41/content')
    tree.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in tree.zones.items()}
    return tree


def test_read_a_public_insert_then_see_the_barrier_before_touching_it(content: Any) -> None:
    game = HeadlessServer(content, character_state={})
    client = game.connect()
    create(game, client, archetype=0, card='none')
    place(game, client, 'core-plaza', (30, 5))
    p = jack(game, client)
    p.cell = 'lat-core-c14'
    intent(game, client, 'lat.enter', core='lat-civic-ledger')
    index = view(game, client, p)
    drawn(content, index, ('Read the notice', 'Registry foyer', 'Hall panel'))
    assert {c['drawing'] for c in index['body']['cells']} == {
        'under-print', 'under-line', 'under-ration', 'under-credit', 'under-brass'}
    assert 'personhood-records' not in str(index)
    assert 'ice_turnstile' not in str(index)
    assert 'nothing wrong with the hand' not in str(index)
    intent(game, client, 'interact')
    sheet = view(game, client, p)
    assert 'nothing wrong with the hand' in sheet['body']['reading']['text']
    assert not sheet['body']['actions']
    drawn(content, sheet, ('IF THE PRINT WILL NOT TAKE', 'Esc/B', 'TRACE'))
    intent(game, client, 'menu_close')
    room(game, client, 'r-foyer')
    room(game, client, 'r-records')
    before = view(game, client, p)
    assert 'exhibit' not in before['body']
    intent(game, client, 'interact')
    assert 'targets Turnstile' in view(game, client, p)['body']['detail']
    intent(game, client, 'menu_cursor', delta=1)
    menu = view(game, client, p)
    assert 'Turnstile blocks this file' in menu['body']['detail']
    assert 'reading' not in menu['body']
    assert 'exhibit' not in menu['body']['circuit']
    assert not p.procedure and not p.target
    assert all(not i.activations.get(p.player_id) for i in game.core.lattice.encounters.defenders(p))
    # A legal excerpt is not a lift or a change to the ICE.
    record = {'asset': 'lattice-halo-tally', 'location': {'core': p.core, 'room': p.room}}
    game.core.contracts.state.journal[p.player_id] = {'halo-tally': record}
    intent(game, client, 'menu_close')
    drawn(content, view(game, client, p), ('14.06', '14.07', '00416', 'Civic Hall Annex', 'Turnstile', 'Q then J',
                                     'No lift needed.'))
    intent(game, client, 'interact')
    receipt = view(game, client, p)
    assert '00416' in receipt['body']['circuit']['exhibit'][1]
    drawn(content, receipt, ('14.06', '14.07', '00416', 'No lift needed.', 'B retreats.',
                             'targets Turnstile', 'Turnstile blocks passage',
                             'Personhood records', 'TRACE', 'Esc/B'))
    intent(game, client, 'menu_cursor', delta=1)
    drawn(content, view(game, client, p), ('14.06', '14.07', '00416', 'No lift needed.',
                                               'Turnstile blocks this file', 'Esc/B'))
    assert not p.procedure and not p.target
    assert all(not i.activations.get(p.player_id) for i in game.core.lattice.encounters.defenders(p))


def test_the_five_drawers_fit_before_the_public_caption(content: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    game = HeadlessServer(content, character_state={})
    client = game.connect()
    create(game, client, archetype=0, card='none')
    place(game, client, 'core-plaza', (30, 5))
    p = jack(game, client)
    p.cell = 'lat-core-c14'
    intent(game, client, 'lat.enter', core='lat-civic-ledger')
    index = view(game, client, p)
    model = display(content, 120, 36, tier="256")
    art = model.paint.pictures
    art.sources = content.pictures
    draw = art.draw
    painted: dict[str, int] = {}

    def record(buffer: Any, key: str, rect: Any, *args: Any, **kwargs: Any) -> bool:
        if draw(buffer, key, rect, *args, **kwargs):
            painted[key] = rect.height
            return True
        return False

    monkeypatch.setattr(art, 'draw', record)
    model.receive(Frame('view', index), 1)
    term = FakeTerminal(120, 36)
    term.write(model.render(2)[0])
    assert all(painted.get(cell['drawing'], 0) >= 3 for cell in index['body']['cells'])
    assert 'Read the notice' in term.screen_text()
    assert '→ Registry foyer' in term.screen_text() and '↓ Hall panel' in term.screen_text()
    assert term.cell(119, 35) == ' '

    # Sill saw PUBLIC INDE, REGISTRY FOYE and SERVICE CREDI on this cut.
    mid = display(content, 96, 27, tier='256')
    mid.paint.pictures.sources = content.pictures
    mid.receive(Frame('view', index), 1)
    screen = FakeTerminal(96, 27)
    screen.write(mid.render(2)[0])
    text = screen.screen_text()
    assert all(t in text for t in ('@ INDEX', 'FOYER', 'RECORDS', 'CREDIT', 'HALL PANEL'))
    assert 'Public index' in text and '→ Registry foyer' in text and '↓ Hall panel' in text
    assert screen.cell(95, 26) == ' '


def test_the_bar_under_the_bar_gives_a_live_price_not_the_page(content: Any) -> None:
    game = HeadlessServer(content, character_state={})
    client = game.connect()
    create(game, client, archetype=0, card='none')
    place(game, client, 'sodium-tin-halo', (10, 14))
    p = jack(game, client)
    p.cell = 'lat-sodium-row-c03'
    intent(game, client, 'lat.enter', core='lat-tin-halo')
    entrance = view(game, client, p)
    assert [c['drawing'] for c in entrance['body']['cells']] == [
        'under-threshold', 'under-board', 'under-backbar', 'under-backroom']
    assert 'halo-contract-archive' not in str(entrance) and 'core-credit' not in str(entrance)
    room(game, client, 'room-2')
    shelf = view(game, client, p)
    assert 'A different thumb' not in str(shelf)
    drawn(content, shelf, ('Lift 3s  +10 trace', 'Contract archive', '@ BACK BAR'))
    p.effects.install(content.programs['prg_nobody'], game.clock.now_tick())
    quiet = view(game, client, p)
    assert quiet['body']['cells'] == shelf['body']['cells']
    drawn(content, quiet, ('Lift 3s  +0 trace', 'Contract archive'))
    intent(game, client, 'interact')
    menu = view(game, client, p)['body']
    assert '+0 trace now (base 10)' in ' '.join(menu['detail'].split())
    intent(game, client, 'menu_select', row=menu['rows'][0]['id'])
    assert any('3s, 0 trace on start.' in row['text'] and 'Lifting Contract' in row['text']
               for row in client.session.log_ring)
    game.step(p.procedure.until-game.clock.now_tick())
    game.commit_commerce()
    game.step(2)
    copy = view(game, client, p)
    drawn(content, copy, ('Already taken', 'Contract archive'))
    assert copy['body']['cells'] == shelf['body']['cells']


def test_reject_a_private_insert_cross_room_exhibit_and_misleading_cutaway(repo_root: Path) -> None:
    tree = load_content(repo_root/'src/karst41/content')
    cabinet = tree.cores["lat-stairwell-c"]
    r, wire, service = cabinet.rooms
    r = replace(r, drawing='under-print')
    wire = replace(wire, cutaway=replace(wire.cutaway, open_picture=r.cutaway.open_picture,
                                         open_caption=r.cutaway.open_caption))
    tree.cores[cabinet.id] = replace(cabinet, rooms=(r, wire, service))
    ledger = tree.cores["lat-civic-ledger"]
    first = ledger.rooms[0]
    tree.cores[ledger.id] = replace(ledger, rooms=(
        replace(first, insert='scene-not-here', exhibit='halo-tally', lore=first.lore[:1],
                drawing='scene-imprint'), *ledger.rooms[1:]))
    errors = " ".join(map(str, validate(tree)))
    for issue in ("needs a public floor plan", "scene-not-here", "acquired in the same room",
                  "need an open control", "a room drawing needs a public floor plan", "unlettered drawing"):
        assert issue in errors, errors
