"""Architecture 5.5.2: one E/J decision, unchanged mechanics and disclosure."""

from copy import deepcopy
from dataclasses import asdict, replace
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import load_content
from karst41.content.schema import ObjectSpec, StageTarget
from karst41.door import chrome
from karst41.door.cells import display_width
from karst41.door.model import Display
from karst41.layout import compute
from karst41.server.bus import Event
from karst41.server.commerce import CommerceMenu
from karst41.server.lattice.presence import Presence
from karst41.server.loop import TickContext
from karst41.server.interaction import object_interaction
from karst41.server.views import presentation
from karst41.server.protocol import Frame
from karst41.server.world.zone import ObjectState
from tests.character_helpers import create, place
from tests.harness import HeadlessServer
from tests.fake_terminal import FakeTerminal
from tests.door.conftest import info
from tests.presentation.interaction_matrix import ORDER, run_matrix


E = Frame('key', {'k': 'e', 't': 0})


@pytest.fixture
def focus_game(repo_root: Path) -> tuple[HeadlessServer, Any]:
    game = HeadlessServer(load_content(repo_root/'src/karst41/content'), character_state={})
    caller = game.connect()
    create(game, caller, archetype=0, card='none')
    game.commit_characters()
    game.commit_commerce()
    return game, caller


def dispatch(game: HeadlessServer, caller: Any, frame: Frame = E) -> None:
    game.core._echo(Event('input', {'session': caller.session, 'frame': frame, 'tick': game.clock.now_tick()}))


def test_arch_5_5_2_predicted_equals_dispatched_and_pre_p3_behavior(repo_root: Path) -> None:
    labels: set[tuple[str, str]] = set()
    def inspect(core: Any, session: Any, prediction: Any) -> None:
        if prediction and prediction.choice.focus:
            focus = prediction.choice.focus
            assert_label_source(core, session, focus)
            labels.add((focus.verb, focus.label))
    result, rows = run_matrix(repo_root, inspect_focus=inspect)
    baseline = json.loads(Path(__file__).with_name('interaction-baseline.json').read_text())
    # The unmodified base was run separately with its own code and content.
    # Retain ALL original positions and ALL J outcomes. At two desks a
    # former alias for J now opens the named menu. Check both outcomes.
    trial = json.loads(Path(__file__).with_name('living-interaction.json').read_text(encoding='utf-8'))
    assert baseline['sha256'] == trial['prior']
    shared = []
    desks = {'core-precinct': (42, 19, 'bounties', 'bounty-desk'),
             'sodium-tin-halo': (9, 14, 'market', 'halo-market-board')}
    jacks = {(z, p, transport): outcome for z, p, jacked, action, transport, outcome in rows
             if not jacked and action == 'jack' and z in desks}
    changed = 0
    for z, p, jacked, action, transport, outcome in rows:
        if list(p) in trial['added_tiles'].get(z, ()):
            continue
        if action == 'interact':
            if not jacked and z in desks:
                x, y, kind, terminal = desks[z]
                if max(abs(x - p[0]), abs(y - p[1])) <= 1:
                    panel = outcome['menus']['market']
                    assert (panel['kind'], panel['terminal']) == (kind, terminal)
                    assert not (outcome['presence'] or outcome['travel'] or outcome['waiting'] or outcome['pending'])
                    assert outcome['body'] == [z, *p, 'normal', 130, 70]
                    # Compare the original E/J physical transition against
                    # the remaining J at exactly this tile and transport.
                    outcome = jacks[z, p, transport]
                    assert outcome['presence'] and outcome['body'][3] == 'jacked'
                    changed += 1
            outcome = {k: outcome[k] for k in ('body', 'presence', 'travel', 'waiting')}
        shared.append([z, p, jacked, action, transport, outcome])
    assert changed == 2 * 9 * 2  # both desks, nine approaches, key and intent
    assert len(shared) == baseline['cases']
    encoded = json.dumps(shared, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()
    assert sha256(encoded).hexdigest() == trial['unchanged']
    # Also pin all current handlers and outcomes, including the additions.
    assert result == trial['expected']
    # Opening Sablier's board now selects the first available job. Undo
    # only these 18 cursor positions in a copy and compare the entire
    # previous matrix, including page, handlers, effects and messages.
    previous = []
    moved = 0
    for z, p, jacked, action, transport, result_row in rows:
        if (z == 'vatside-clinics' and not jacked and action == 'interact'
                and max(abs(p[0] - 17), abs(p[1] - 8)) <= 1):
            result_row = deepcopy(result_row)
            board = result_row['menus']['contracts']
            assert (board['target'], board['tab'], board['cursor']) == ('clinic-public-west', 'jobs', 1)
            board['cursor'] = 0
            moved += 1
        previous.append([z, p, jacked, action, transport, result_row])
    assert moved == 9 * 2
    encoded = json.dumps(previous, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()
    assert sha256(encoded).hexdigest() == trial['before_board_cursor']
    packet = json.loads((repo_root/'docs/ops/captures/issue104-hint-labels/focus-labels.json').read_text())
    # The original capture stays as evidence; later renames and new labels
    # are re-pin records beside it (technical lead, S48c2).
    expected = {tuple(pair) for pair in packet['matrix_pairs']}
    record = repo_root/'docs/ops/captures/issue104-hint-labels/focus-labels-repins.json'
    for repin in json.loads(record.read_text(encoding='utf-8'))['repins']:
        assert repin['reason'], repin
        expected -= {tuple(pair) for pair in repin['removed']}
        expected |= {tuple(pair) for pair in repin['added']}
    removed = {tuple(pair) for pair in trial['labels']['removed']}
    added = {tuple(pair) for pair in trial['labels']['added']}
    assert removed <= expected and not added & expected
    assert sorted(labels) == sorted((expected - removed) | added)


def assert_label_source(core: Any, session: Any, focus: Any) -> None:
    """Every matrix label names its selected entity; ids are not a fallback."""
    if not focus.label:
        assert focus.verb in ('jack in', 'jack out')
        return
    actor = core.characters.sim.avatars[session.user_id].actor
    if focus.id in core.world.actors:
        assert focus.label == presentation.name(core.world.actors[focus.id], actor, core.characters.content)
        return
    zone = core.world.zones[actor.zone]
    if focus.id in zone.objects:
        obj = zone.objects[focus.id]
        if obj.spec.kind == 'salvage_node':
            # #211: built live from the node's grade item name and units.
            name = next(item.name for item in core.characters.content.items.values()
                        if item.salvage and item.salvage.grade == obj.state['grade'])
            assert focus.verb == 'harvest' and focus.label == f"{name} ({obj.state['units']} left)"
            return
        if focus.verb == 'talk to' and (voice := obj.spec.params.get('dialogue')):
            assert focus.label == core.characters.content.dialogue[voice].name
            return
        if focus.verb == 'open' and 'counter_name' in obj.spec.params:
            assert obj.spec.kind == 'vendor' and obj.spec.params.get('name')
            assert focus.label == obj.spec.params['counter_name']
            return
        assert focus.label == obj.spec.params.get('name')
        return
    for exit in zone.template.meta.exits:
        if focus.id == exit.id:
            assert focus.label == core.world.zones[exit.target_zone].template.meta.name
            return
    presence = core.lattice.presences.get(session.player_id)
    if presence:
        cell = core.lattice.sectors.cells[presence.sector][presence.cell]
        if cell.dialogue and focus.id == 'cell:'+presence.sector+':'+cell.id:
            assert not cell.core_id and not cell.uplink
            assert focus.label == core.characters.content.dialogue[cell.dialogue].name
            assert focus.verb == 'talk to'
            return
        assert focus.id == presence.sector+':'+cell.id and focus.label == cell.label
        return
    pytest.fail(f'No authored label source for {focus!r}')


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
@pytest.mark.parametrize('tier', ['16', '256', 'truecolor'])
@pytest.mark.parametrize('keymap', ['arrows', 'vi'])
def test_ui_3_focus_changes_only_existing_hint_cells(focus_game: tuple[HeadlessServer, Any], info: Any,
                                                  size: tuple[int, int], tier: str, keymap: str) -> None:
    game, caller = focus_game
    core = game.core
    caller.session.caps.update(width=size[0], height=size[1])
    caller.session.keymap_id = keymap
    place(game, caller, 'vatside-wake-hall', (34, 15))
    game.commit_commerce()
    game.step()
    body = core.characters.sim.views[caller.session.id].previous['body']
    assert body['focus']['id'] == 'wake-outfitter'
    legacy = deepcopy(body)
    legacy.pop('focus')
    legacy.pop('jack_focus')
    fire, inventory = ('f', 'i') if keymap == 'vi' else ('F', 'I')
    legacy['hint'] = (f'Tab target  {fire} fire  X weapon  1-5 quick  V abilities  '
                      f'E interact  {inventory} inventory  ? help')
    def render(document: dict[str, Any]) -> FakeTerminal:
        model = Display(replace(info, width=size[0], height=size[1], color_depth=tier))
        model.receive(Frame('welcome', {'keymap': asdict(core.characters.content.keymaps),
            'palette': asdict(core.characters.content.palette), 'player': {'settings': {'keymap': keymap}}}), 0)
        model.receive(Frame('view', {'rev': 1, 'kind': 'zone', 'body': document}), 1)
        terminal = FakeTerminal(*size)
        terminal.write(model.render(1)[0])
        return terminal
    before, after = render(legacy), render(body)
    hint = compute(*size).hint
    changed = {y for y in range(size[1]) if before.grid[y] != after.grid[y]
        or any(before.renditions.get((x, y)) != after.renditions.get((x, y)) for x in range(size[0]))}
    assert changed == {hint.y}
    assert 'E open Wake Outfitter' in after.screen_text().splitlines()[hint.y]
    jack_key = 'Ctrl-O' if keymap == 'vi' else 'J'
    assert jack_key+' jack in at Hall terminal' in after.screen_text().splitlines()[hint.y]
    row = after.screen_text().splitlines()[hint.y][hint.x:hint.right].rstrip()
    context = ['E open Wake Outfitter', jack_key+' jack in at Hall terminal']
    optional = legacy['hint'].split('  ')
    assert row.split('  ')[:2] == context
    assert all(group in optional for group in row.split('  ')[2:]), (row, optional)
    assert '? help' in row
    if size[0] == 132:
        assert f'{fire} fire' in row and f'{inventory} inventory' in row


@pytest.mark.parametrize('kind', ['light', 'camera', 'salvage_field', 'descent_console'])
def test_arch_5_5_2_s25a_underfoot_and_explicit_j(focus_game: tuple[HeadlessServer, Any], kind: str) -> None:
    game, caller = focus_game
    core = game.core
    zone = core.world.zones['vatside-wake-hall']
    terminal = next(obj for obj in zone.objects.values() if obj.spec.kind == 'terminal')
    tile = terminal.spec.tile[0]+1, terminal.spec.tile[1]
    place(game, caller, zone.id, tile)
    game.commit_commerce()
    zone.objects['fixture-prop'] = ObjectState(ObjectSpec('fixture-prop', tile, kind,
        params={'name': 'Sealed season door', 'season_door': True} if kind == 'descent_console' else {}))
    e, jack = core.interaction_views(caller.session)
    assert jack and jack['id'] == terminal.spec.id
    assert e and e['id'] == ('fixture-prop' if kind == 'descent_console' else terminal.spec.id)
    dispatch(game, caller)
    assert (caller.session.player_id in core.lattice.presences) == (kind != 'descent_console')
    if kind == 'descent_console':
        assert caller.session.log_ring[-1]['text'] == 'Sealed season door'
        dispatch(game, caller, Frame('key', {'k': 'j'}))
        assert caller.session.player_id in core.lattice.presences


def test_arch_5_5_2_recheck_range_access_and_mobile_after_each_choice(
        focus_game: tuple[HeadlessServer, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    game, caller = focus_game
    core = game.core
    actor = core.world.actors[caller.session.player_id]
    zone = core.world.zones[actor.zone]
    x, y = actor.position
    fixed = (("d", x, y), ("a", x+2, y), ("c", x, y-1), ("b", x+1, y+1))
    zone.objects.clear()
    for name, tx, ty in fixed:
        zone.objects[name] = ObjectState(ObjectSpec(name, (tx, ty), "terminal"))
    closed = {"b"}
    monkeypatch.setattr(core.world, "object_access", lambda person, spec: spec.id not in closed)
    monkeypatch.setattr(core.lattice, "mobile_terminal", lambda person, target: ("mobile", target))
    assert core.lattice.terminal(actor) is zone.objects["c"]
    assert core.lattice.terminal(actor, "a") == ("mobile", "a")
    assert core.lattice.terminal(actor, "b") == ("mobile", "b")
    assert core.lattice.terminal(actor, "d") is zone.objects["d"]
    closed.clear()
    assert core.lattice.terminal(actor) is zone.objects["b"]
    closed.update({"b", "c", "d"})
    assert core.lattice.terminal(actor) == ("mobile", None)
    actor.x += 1
    assert core.lattice.terminal(actor) is zone.objects["a"]


def test_arch_5_5_2_unseen_winner_is_masked_without_falling_through(focus_game: tuple[HeadlessServer, Any]) -> None:
    game, caller = focus_game
    core = game.core
    zone = core.world.zones['vatside-wake-hall']
    # An opaque intervening wall can hide a cabinet within Interlock's
    # existing three-tile inspection range. Do not change that rule in P3.
    place(game, caller, zone.id, (15, 5))
    zone.objects.clear()
    obj = ObjectState(ObjectSpec('fixture-hidden-cabinet', (18, 5), 'hardware', {'name': 'Hidden cabinet'}))
    zone.objects[obj.spec.id] = obj
    core.lattice.interlock.hardware = {(zone.id, obj.spec.id): {}}
    zone.geometry[16, 5] = 'wall'
    zone.geometry_revision += 1
    result = core.resolve_interaction(caller.session, E)
    assert result.route.name == 'interlock' and result.choice.focus.id == obj.spec.id
    assert core.interaction_views(caller.session)[0] is None
    dispatch(game, caller)
    assert core.lattice.interlock.menus[caller.session.id][:2] == (zone.id, obj.spec.id)


@pytest.mark.parametrize('keymap,key', [('arrows', 'j'), ('vi', 'ctrl-o')])
def test_arch_5_5_2_j_keymap_and_jacked_return(focus_game: tuple[HeadlessServer, Any], keymap: str, key: str) -> None:
    game, caller = focus_game
    core, session = game.core, caller.session
    session.keymap_id = keymap
    avatar = core.characters.sim.avatars[session.user_id]
    lat = core.lattice
    sector = 'lat-vatside'
    cell = lat.sectors.entrance(sector)
    presence = Presence(avatar.actor.id+':presence', avatar.actor.id, sector, cell,
                        ('prg_pick', 'prg_umbrella', None), loaned_rig=True)
    lat.presences[session.player_id] = presence
    avatar.actor.stance = 'jacked'
    focus, jack = core.interaction_views(session)
    assert jack == {'id': avatar.actor.id, 'label': '', 'verb': 'jack out'}
    predicted = core.resolve_interaction(session, Frame('key', {'k': key}))
    assert predicted.route.name == 'lattice'
    dispatch(game, caller, Frame('key', {'k': key}))
    assert session.player_id not in lat.presences or presence.escape is not None


def test_arch_5_5_2_lattice_cells_inspect_before_using_uplinks(focus_game: tuple[HeadlessServer, Any]) -> None:
    game, caller = focus_game
    core, session = game.core, caller.session
    lat = core.lattice
    actor = core.characters.sim.avatars[session.user_id].actor
    inspected = uplinks = 0
    calls: set[str] = set()
    for sector, cells in lat.sectors.cells.items():
        for cell in cells.values():
            presence = Presence(actor.id+':presence', actor.id, sector, cell.id,
                                ('prg_pick', 'prg_umbrella', None), loaned_rig=True)
            lat.presences[session.player_id] = presence
            actor.stance = 'jacked'
            lat.encounters.menus.clear()
            session.log_ring.clear()
            result = core.resolve_interaction(session, E)
            if result.route.name == 'contracts':
                assert cell.dialogue and not (cell.uplink or cell.core_id)
                assert result.choice.kind == 'dialogue'
                assert result.choice.focus.id == 'cell:'+sector+':'+cell.id
                assert_label_source(core, session, result.choice.focus)
                dispatch(game, caller)
                game.commit_commerce()
                assert not presence.destination and not presence.instance
                assert core.contracts.dialogue.menus[session.id].contact.talker == cell.dialogue
                dispatch(game, caller, Frame('key', {'k': 'escape'}))
                assert session.id not in core.contracts.dialogue.menus
                calls.add(cell.id)
                continue
            assert result.route.name == 'lattice'
            dispatch(game, caller)
            if result.choice.kind == 'encounter':
                inspected += 1
                assert result.choice.focus.id == sector+':'+cell.id
                assert session.id in lat.encounters.menus
                assert presence.destination is None  # Inspection precedes an uplink.
            elif cell.uplink:
                uplinks += 1
                assert result.choice.focus.id == sector+':'+cell.id
                assert session.id not in lat.encounters.menus
                assert presence.destination == (cell.uplink.sector, cell.uplink.cell) or session.log_ring
            else:
                assert result.choice.focus is None and presence.destination is None
    assert inspected and uplinks
    assert calls == {
        'lat-core-c01', 'lat-core-c18', 'lat-core-c22',
        'lat-sodium-row-c07', 'lat-sodium-row-c10',
        'lat-terraces-c01', 'lat-vatside-c09',
    }


def query_state(game: HeadlessServer, caller: Any) -> dict[str, Any]:
    core = game.core
    return deepcopy({
        'players': [player.record() for player in core.characters.players.values()],
        'identities': core.characters.identities,
        'items': [item.record() for item in core.commerce.items.values()],
        'actors': {key: asdict(actor) for key, actor in core.world.actors.items()},
        'objects': {zid: {oid: asdict(obj) for oid, obj in zone.objects.items()}
                    for zid, zone in core.world.zones.items()},
        'rng': {zid: zone.rng.getstate() for zid, zone in core.world.zones.items()},
        'presence': {pid: asdict(p) for pid, p in core.lattice.presences.items()},
        'commerce': (core.commerce.pending, core.commerce.outbox, core.commerce.waiting),
        'characters_outbox': core.characters.outbox,
        'session': (caller.session.send_queue, caller.session.log_ring, caller.session.pending_prompts),
    })


@pytest.mark.parametrize('jacked', [False, True])
def test_arch_5_5_2_queries_are_pure(focus_game: tuple[HeadlessServer, Any], jacked: bool) -> None:
    game, caller = focus_game
    core, session = game.core, caller.session
    place(game, caller, 'vatside-wake-hall', (34, 15))
    game.commit_commerce()
    if jacked:
        core.lattice.jack_in(session)
    before = query_state(game, caller)
    for key in ('e', 'j'):
        for route in core.input_routes():
            route.query(session, Frame('key', {'k': key}))
        core.resolve_interaction(session, Frame('key', {'k': key}))
    assert query_state(game, caller) == before


@pytest.mark.parametrize('mode', ['commerce', 'chat-key', 'chat-intent', 'travel', 'down'])
def test_arch_5_5_2_modal_and_disabled_states_do_not_advertise_world_targets(
        focus_game: tuple[HeadlessServer, Any], mode: str) -> None:
    game, caller = focus_game
    core, session = game.core, caller.session
    place(game, caller, 'vatside-wake-hall', (34, 15))
    game.commit_commerce()
    frame = E
    if mode == 'commerce':
        core.commerce.menus[session.id] = CommerceMenu('inventory')
        expected = 'commerce'
    elif mode.startswith('chat'):
        # Two tiles from the outfitter counter, so its NPC service does not
        # own E before the chat handler. No NPC placement changes are needed.
        place(game, caller, 'vatside-wake-hall', (36, 15))
        game.commit_commerce()
        session.pending_prompts['chat'] = {'id': 'chat', 'channel': 'say'}
        if mode == 'chat-intent':
            frame = Frame('intent', {'name': 'interact', 'args': {}})
            # Existing chat blocks keys, not Interact intents. Preserve that
            # distinction rather than "fixing" it during presentation work.
            expected = 'terminal'
        else:
            expected = 'chat'
    elif mode == 'travel':
        from karst41.server.world.exits import schedule
        avatar = core.characters.sim.avatars[session.user_id]
        ex = core.world.zones[avatar.zone].template.meta.exits[0]
        avatar.travel = schedule(replace(ex, kind='lift'), game.clock.now_utc().timestamp())
        expected = 'characters'
    else:
        core.characters.players[session.player_id].progress['combat'] = {'stage': 'down'}
        expected = 'combat'
    result = core.resolve_interaction(session, frame)
    assert result.route.name == expected
    assert result.choice.focus is None or mode == 'chat-intent'
    assert [route.name for route in core.input_routes()] == list(ORDER)
    dispatch(game, caller, frame)


@pytest.mark.parametrize('key', ['J', 'Ctrl-O'])
def test_ui_3_focus_hint_shortens_only_labels_and_keeps_help(key: str) -> None:
    context = [('E talk to', 'Long界 name '*20), (f'{key} jack in at', 'Terminal界 '*20)]
    raw = '  '.join((prefix+' '+label).rstrip() for prefix, label in context)
    hint = chrome.focus_hint(raw+'  Move: arrows  Shift: sprint  ? help  Ctrl-X leave', 78, context)
    groups = hint.split('  ')
    assert display_width(hint) <= 78
    # Terminal UI 11 (S48c3c-2): each name shortens to its last whole word.
    assert groups[0] == 'E talk to name'
    assert groups[1] == key+' jack in at Terminal界'
    assert all(group in ('Move: arrows', 'Shift: sprint', '? help', 'Ctrl-X leave') for group in groups[2:])
    short = [('E open', 'Counter'), (key+' jack in at', 'Terminal')]
    raw = '  '.join(prefix+' '+label for prefix, label in short)
    result = chrome.focus_hint(raw+'  This group cannot possibly fit in the remaining space  ? help  M map', 78, short)
    assert result == raw+'  ? help  M map'


@pytest.mark.parametrize('width', [78, 130])
@pytest.mark.parametrize('key', ['J', 'Ctrl-O'])
def test_ui_11_objective_and_cost_precede_shortened_context(width: int, key: str) -> None:
    # #334 (terminal UI 11, 7272457539): beside the target the cost rides
    # with its way, and the way stands in for the E it names. Away from the
    # target the objective carries no cost. Either way it leads the row.
    objective = {'next_action': 'Survey here', 'progress': '0/1', 'cost': '2s',
                 'approach': [{'key': 'E', 'label': 'by hand', 'seconds': 2, 'cost': '2 shock'}]}
    context = [('E open', 'Sablier '+('counter '*20)), (key+' jack in at', 'Tutorial '+('terminal '*20))]
    raw = '  '.join((prefix+' '+label).rstrip() for prefix, label in context)
    hint = chrome.focus_hint(raw+'  Next: Survey here 0/1 | 2s | E act Q jobs  F8 relays',
                             width, context, objective)
    groups = hint.split('  ')
    assert groups[0] == 'Next: Survey here 0/1'
    assert groups[1] == 'E by hand 2s 2 shock'
    assert groups[2] == key+' jack in at terminal'
    assert display_width(hint) <= width
    del objective['approach']
    groups = chrome.focus_hint(raw+'  Next: Survey here 0/1 | 2s | E act Q jobs  F8 relays',
                               width, context, objective).split('  ')
    assert groups[:3] == ['Next: Survey here 0/1', 'E open counter', key+' jack in at terminal']


def test_ui_11_drop_j_then_e_before_shortening_objective() -> None:
    context = [('E open', 'Sablier counter'), ('J jack in at', 'Tutorial terminal')]
    raw = '  '.join(prefix+' '+label for prefix, label in context)
    # #334: no cost away from the target, so the labels are longer by about
    # what ` | 2s` took, keeping the same fit pressure.
    objective = {'next_action': 'Survey the marked parcel at the old gate', 'progress': '0/1', 'cost': '2s'}
    hint = chrome.focus_hint(raw+'  Next: legacy', 78, context, objective)
    assert hint.startswith('Next: Survey the marked parcel at the old gate 0/1  E open Sablier')
    assert 'J jack in at' not in hint
    objective['next_action'] = 'Survey the marked parcel at the far end of the old gate'
    hint = chrome.focus_hint(raw+'  Next: legacy', 78, context, objective)
    assert 'E open' not in hint and 'J jack in at' not in hint
    assert objective['next_action'] in hint  # Still no objective shortening.
    objective['next_action'] += ' beyond the long passage '*8
    objective['cost'] = '5s E: manual 5 s, network 0 trace'
    hint = chrome.focus_hint(raw+'  Next: legacy', 78, context, objective)
    # #334 (7272457539): the objective is cut at whole words, never with
    # `...`; `Next:` and its verb stay; no cost away from the target.
    assert hint.startswith('Next: Survey ') and '...' not in hint and 'manual' not in hint
    assert display_width(hint) <= 78
    objective['approach'] = [{'key': 'E', 'label': 'by hand', 'seconds': 5, 'cost': '2 shock'},
                             {'key': 'J', 'label': 'loan terminal', 'seconds': 3, 'cost': ''}]
    hint = chrome.focus_hint(raw+'  Next: legacy', 78, context, objective)
    # Beside it, each way's key, seconds and cost stay together.
    assert hint.startswith('Next: Survey ') and '...' not in hint
    assert '  E by hand 5s 2 shock  J loan terminal 3s' in hint
    assert display_width(hint) <= 78


def test_ui_11_names_shorten_to_their_last_whole_word() -> None:
    # Terminal UI 11 (#253), the general fitter from S48c3c-2: a name's last
    # whole word, never an ellipsis; E's name is restored first when it fits.
    context = [('E open', '界'*60+' counter'), ('J jack in at', 'Tutorial terminal')]
    raw = '  '.join(prefix+' '+label for prefix, label in context)
    assert chrome.focus_hint(raw+'  ? help  M map', 78, context) == 'E open counter  J jack in at Tutorial terminal  ? help  M map'
    # A name with no word left to keep stays whole: drop J, then that E group.
    context = [('E open', '7'*76), ('J jack in at', 'Tutorial terminal')]
    raw = '  '.join(prefix+' '+label for prefix, label in context)
    assert chrome.focus_hint(raw+'  ? help  M map', 78, context) == '? help  M map'
    # Two short forms that would read the same both stay whole, so J drops.
    context = [('E open', 'Sablier counter'), ('J jack in at', 'Tutorial counter')]
    raw = '  '.join(prefix+' '+label for prefix, label in context)
    assert chrome.focus_hint(raw+'  ? help', 50, context) == 'E open Sablier counter  ? help'
    assert chrome.focus_hint('E open Counter  M map  ? help', 78,
                             [('E open', 'Counter')]) == 'E open Counter  ? help  M map'


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_ui_11_zone_renderer_retains_objective_without_focus(
        focus_game: tuple[HeadlessServer, Any], info: Any, size: tuple[int, int]) -> None:
    # Unnamed or occluded targets may have no focus. Their active objective
    # still owns the compact hint, rather than falling back to tail clipping.
    # #334: beside the target the ways carry the seconds; the full cost text
    # stays on the Q card, not the row (terminal UI 11, 7272457539).
    objective = {'next_action': 'Release the parcel hatch at the end of the corridor',
                 'progress': '0/1', 'cost': '5s E: manual 5 s, network 0 trace',
                 'approach': [{'key': 'E', 'label': 'by hand', 'seconds': 5, 'cost': ''},
                              {'key': 'J', 'label': 'loan terminal', 'seconds': 3, 'cost': ''}]}
    game, caller = focus_game
    caller.session.caps.update(width=size[0], height=size[1])
    game.step()
    body = deepcopy(game.core.characters.sim.views[caller.session.id].previous['body'])
    body.update(objective=objective, hint='Next: legacy marker', focus=None, jack_focus=None)
    model = Display(replace(info, width=size[0], height=size[1]))
    model.receive(Frame('welcome', {'keymap': asdict(game.core.characters.content.keymaps),
                                   'palette': asdict(game.core.characters.content.palette)}), 0)
    model.receive(Frame('view', {'rev': 1, 'kind': 'zone', 'body': body}), 1)
    terminal = FakeTerminal(*size)
    terminal.write(model.render(1)[0])
    row = terminal.screen_text().splitlines()[compute(*size).hint.y]
    assert 'Next: Release' in row and 'E by hand 5s  J loan terminal 3s' in row
    assert objective['cost'] not in row


def test_ui_3_channel_progress_owns_hint_row(focus_game: tuple[HeadlessServer, Any]) -> None:
    game, caller = focus_game
    place(game, caller, 'vatside-wake-hall', (34, 15))
    game.commit_commerce()
    sim = game.core.characters.sim
    channel = {'owner': 'contract', 'label': 'Planting', 'remaining': 1.5}
    sim.avatars[caller.session.user_id].actor.behaviour['channel'] = channel
    game.clock.advance()
    sim.publish(TickContext(game.clock.now_tick(), game.clock, game.core.bus, (caller.session,), game.core.characters.content))
    body = sim.views[caller.session.id].previous['body']
    assert body['focus']['id'] == 'wake-outfitter'  # Mechanics still select the same target.
    assert body['hint'] == 'Planting 1.5s  Stay still; Esc/B cancels.'


@pytest.mark.parametrize('verb,object_verb,tile_verb', [
    ('fetch', 'take', 'take'), ('plant', 'plant at', 'plant'),
    ('hack', 'hack', 'hack'), ('survey', 'survey', 'survey')])
def test_ui_3_contract_hint_words(focus_game: tuple[HeadlessServer, Any], verb: str,
                                 object_verb: str, tile_verb: str) -> None:
    game, caller = focus_game
    actor = game.core.characters.sim.avatars[caller.session.user_id].actor
    target = StageTarget('object', zone=actor.zone, object='wake-outfitter')
    choice = game.core.contracts.actions.target_interaction(actor, target, verb)
    assert choice.focus.record() == {'id': 'wake-outfitter', 'label': 'Wake Outfitter', 'verb': object_verb}
    target = StageTarget('tile', zone=actor.zone, tile=actor.position)
    choice = game.core.contracts.actions.target_interaction(actor, target, verb)
    assert choice.focus.label == 'here' and choice.focus.verb == tile_verb


def test_ui_3_unnamed_objects_keep_input_target_without_raw_id() -> None:
    obj = ObjectState(ObjectSpec('raw-internal-object-id', (1, 1), 'door', {}))
    choice = object_interaction(obj, 'use')
    assert choice.value is obj and choice.tile == obj.spec.tile and choice.focus is None


def test_arch_5_5_2_unnamed_recruiter_still_opens_selected_board(
        focus_game: tuple[HeadlessServer, Any]) -> None:
    game, caller = focus_game
    zone = game.core.world.zones['vatside-wake-hall']
    board = next(obj for obj in zone.objects.values() if obj.spec.params.get('recruiters'))
    board.spec = replace(board.spec, params={k: v for k, v in board.spec.params.items() if k != 'name'})
    # Input fixture, not movement acceptance: the board's own tile wins.
    place(game, caller, zone.id, board.spec.tile)
    game.commit_commerce()
    # S48c1a: a character with no card yet gets the card table, still unnamed.
    choice = game.core.resolve_interaction(caller.session, E)
    assert choice.route.name == 'wake' and choice.choice.focus is None
    game.core.characters.identities[caller.session.user_id]['wake_card'] = 'unmoored'
    choice = game.core.resolve_interaction(caller.session, E)
    assert choice.route.name == 'factions' and choice.choice.focus is None
    dispatch(game, caller)
    assert game.core.factions.menus[caller.session.id].target == board.spec.id
