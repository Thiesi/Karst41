"""#316 step 2, G6 and G5: Vesper's shelf and the Plaza's civic notices.

Texts: the creative lead's 7426312864, approved by the owner as written in
7426434085 (copied byte-exact). Carriers: the technical lead's 7434784867.
- G6: a `fixture` object, looked at, never used. E logs its `look` through the
  generic object fallback (which otherwise logs the object's name).
- G5: a terminal's `notices`. Its menu gets a Notices row only when it carries
  them; choosing it logs each notice as one whole entry (P12). Jack-in and the
  board's contract stages are unchanged.
"""

from dataclasses import replace
from pathlib import Path

from karst41.content.loader import load_content
from karst41.content.validate import validate
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.harness import HeadlessServer

SHELF = ("A folded chair, a bottle down by one glass, and a card in her handwriting: "
         "IF YOU'RE READING THIS, DOLF SAID NO.")
NOTICES = (
    "CIVIC LEDGER. The records annex is closed to the public. Unauthorised access is logged with the Precinct.",
    "KESTREL NOTICE. Rim services may hold without warning. Holds are for your safety. "
    "The Dispatcher thanks you for your patience.",
    "FOUND, by the Stair: one boot, small. If it's yours, you've walked a long way in one.",
)


def logged(caller) -> list[str]:
    return [line['text'] for line in caller.session.log_ring]


def caller_in(game: HeadlessServer, zone: str, tile: tuple[int, int]):
    caller = game.connect()
    create(game, caller, archetype=1, card='none')
    place(game, caller, zone, tile)
    game.step(3)
    game.commit_commerce()
    return caller


def obj(game, zone: str, oid: str):
    return game.core.world.zones[zone].objects[oid]


# --- G6 -----------------------------------------------------------------------------

def test_the_shelf_is_a_named_fixture_in_vespers_back_room(game: HeadlessServer) -> None:
    shelf = obj(game, 'sodium-tin-halo', 'vesper-shelf').spec
    assert shelf.kind == 'fixture' and shelf.params == {'name': "Vesper's shelf", 'look': SHELF}
    x, y = shelf.tile
    assert 26 <= x <= 33 and 2 <= y <= 3  # Behind `halo-back-room` (30, 4), inside S25c.


def test_e_beside_the_shelf_logs_what_you_see(game: HeadlessServer) -> None:
    shelf = obj(game, 'sodium-tin-halo', 'vesper-shelf').spec
    caller = caller_in(game, 'sodium-tin-halo', (shelf.tile[0] + 1, shelf.tile[1]))
    focus = game.core.characters.sim.views[caller.session.id].previous['body']['focus']
    assert focus == {'id': 'vesper-shelf', 'label': "Vesper's shelf", 'verb': 'inspect'}
    act(game, caller, Frame('key', {'k': 'e', 't': 0}))
    assert logged(caller)[-1] == SHELF


def test_any_other_object_still_logs_its_name(game: HeadlessServer) -> None:
    """The fallback is unchanged for everything without a `look`: the Row's ticket tout."""
    tout = obj(game, 'sodium-row', 'row-ticket-tout').spec
    assert 'look' not in tout.params
    caller = None
    for dx, dy in ((1, 0), (0, 1), (0, -1), (1, 1), (1, -1)):
        try:
            caller = caller_in(game, 'sodium-row', (tout.tile[0] + dx, tout.tile[1] + dy))
            break
        except ValueError:
            continue
    assert caller is not None
    act(game, caller, Frame('key', {'k': 'e', 't': 0}))
    assert logged(caller)[-1] == 'Row ticket tout'


# --- G5 -----------------------------------------------------------------------------

def test_the_civic_board_carries_the_three_notices_and_stays_a_terminal(game: HeadlessServer) -> None:
    board = obj(game, 'core-plaza', 'civic-notice-board').spec
    assert board.kind == 'terminal' and tuple(board.params['notices']) == NOTICES
    assert board.params['name'] == 'Civic notice board'


def press(game, caller, key: str) -> None:
    """A menu key as the door sends it: `menu_select` with the key and the row under the cursor."""
    views = game.core.market.views
    panel = views.menus[caller.session.id]
    rows = views.rows(caller.session, panel)
    act(game, caller, Frame('intent', {'name': 'menu_select', 'args': {
        'row': rows[min(panel.cursor, len(rows)-1)]['id'], 'key': key}}))


def terminal_menu(game, caller):
    act(game, caller, Frame('key', {'k': 'f9', 't': 0}))
    views = game.core.market.views
    return views, views.menus.get(caller.session.id)


def test_the_boards_menu_has_a_notices_row_that_logs_each_notice_whole(game: HeadlessServer) -> None:
    caller = caller_in(game, 'core-plaza', (68, 29))
    views, panel = terminal_menu(game, caller)
    assert panel is not None and panel.kind == 'terminal' and panel.terminal == 'civic-notice-board'
    rows = [row['id'] for row in views.rows(caller.session, panel)]
    # Presentation lead 7434997714: Notices leads, with the cursor on it.
    assert rows == ['notices', 'market', 'bounties', 'jack', 'collect', 'forecast'] and panel.cursor == 0
    body = views.body(caller.session, panel)
    assert body['actions'][0] == {'key': 'n', 'label': 'notices'}
    before = len(logged(caller))
    press(game, caller, 'n')
    assert logged(caller)[before:] == list(NOTICES)  # One whole entry each, in order.
    assert caller.session.id not in views.menus  # The menu closes so the log shows.


def test_f9_then_enter_reads_the_notices_and_the_hint_names_them(game: HeadlessServer) -> None:
    caller = caller_in(game, 'core-plaza', (68, 29))
    hint = game.core.characters.sim.views[caller.session.id].previous['body']['hint']
    assert hint.endswith('  F9 notices') and 'F9 services' not in hint
    views, panel = terminal_menu(game, caller)
    before = len(logged(caller))
    press(game, caller, 'enter')
    assert logged(caller)[before:] == list(NOTICES) and caller.session.id not in views.menus


def test_a_terminal_without_notices_has_no_row_and_n_does_nothing(game: HeadlessServer) -> None:
    zone = game.core.world.zones['sodium-row']
    terminal = next(o.spec for o in sorted(zone.objects.values(), key=lambda o: o.spec.id)
                    if o.spec.kind == 'terminal')
    assert 'notices' not in terminal.params
    caller = None
    for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
        try:
            caller = caller_in(game, 'sodium-row', (terminal.tile[0] + dx, terminal.tile[1] + dy))
            break
        except ValueError:
            continue
    assert caller is not None
    assert game.core.characters.sim.views[caller.session.id].previous['body']['hint'].endswith('  F9 services')
    views, panel = terminal_menu(game, caller)
    assert panel is not None and panel.kind == 'terminal'
    assert [row['id'] for row in views.rows(caller.session, panel)][0] == 'market'
    assert 'notices' not in [row['id'] for row in views.rows(caller.session, panel)]
    before = len(logged(caller))
    press(game, caller, 'n')
    assert caller.session.id in views.menus and logged(caller)[before:] == []


# --- validation -----------------------------------------------------------------------

def broken(repo_root: Path, zone_id: str, oid: str, **change) -> list[str]:
    tree = load_content(repo_root/'src/karst41/content')
    zone = tree.zones[zone_id]
    objects = tuple(replace(o, **change) if o.id == oid else o for o in zone.meta.objects)
    tree.zones[zone_id] = replace(zone, meta=replace(zone.meta, objects=objects))
    return [p.message for p in validate(tree)]


def test_the_shipped_content_validates(repo_root: Path) -> None:
    assert validate(load_content(repo_root/'src/karst41/content')) == []


def test_a_fixture_needs_a_name_and_a_look_and_only_a_fixture_has_one(repo_root: Path) -> None:
    assert 'a fixture needs a name' in broken(repo_root, 'sodium-tin-halo', 'vesper-shelf', params={'look': SHELF})
    assert ('look belongs on a fixture, and a fixture needs a look'
            in broken(repo_root, 'sodium-tin-halo', 'vesper-shelf', params={'name': 'Shelf'}))
    assert ('look belongs on a fixture, and a fixture needs a look'
            in broken(repo_root, 'sodium-tin-halo', 'halo-back-room',
                      params={'name': 'Halo back room', 'open': False, 'locked': True, 'look': 'x'}))
    assert 'look must be one line of text' in broken(repo_root, 'sodium-tin-halo', 'vesper-shelf',
                                                     params={'name': 'Shelf', 'look': 'a\nb'})


def test_notices_belong_on_a_terminal_as_one_line_texts(repo_root: Path) -> None:
    message = "notices must be a terminal's list of one-line texts"
    assert message in broken(repo_root, 'core-plaza', 'civic-notice-board',
                             params={'name': 'Civic notice board', 'notices': []})
    assert message in broken(repo_root, 'core-plaza', 'civic-notice-board',
                             params={'name': 'Civic notice board', 'notices': ['one', 'two\nlines']})
    assert message in broken(repo_root, 'core-plaza', 'civic-descent', params={'notices': ['x']})
