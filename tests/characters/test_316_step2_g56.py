"""#316 step 2, G6 and G5: Vesper's shelf and the Plaza's civic notices.

Texts: the creative lead's 7426312864, approved by the owner as written in
7426434085 (copied byte-exact). Carriers: the technical lead's 7434784867.
- G6: a `fixture` object, looked at, never used. E logs its `look` through the
  generic object fallback (which otherwise logs the object's name).
- G5: a terminal's `notices`. Its menu gets a Notices row only when it carries
  them. Choosing it opens the notices on a page of their own, each whole (the
  flowed `text` page a `read` offer uses; technical lead 7446273791, after head
  review 7446198834), and logs each as one whole entry (P12). Esc/B returns to
  the services rows. Jack-in and the board's contract stages are unchanged.
"""

from dataclasses import replace
from pathlib import Path

import pytest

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
    """Take the contact off the ticket booth. Its old fallback must still work."""
    booth = obj(game, 'sodium-row', 'row-ticket-tout')
    assert booth.spec.params.get('dialogue') == 'row-booth'
    tout = booth.spec = replace(booth.spec, params={'name': 'Row ticket tout', 'inspect_verb': 'look at'})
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


NL = chr(10)


def paragraphs(lines: list[str]) -> list[str]:
    """A page's wrapped lines back as whole texts, one per paragraph."""
    return [' '.join(part.split(NL)) for part in NL.join(lines).split(NL*2) if part.strip()]


def page(game, caller) -> dict:
    kind, body = game.core.characters.sim.external_views[caller.session.id]
    assert kind == 'text'
    return body


def test_the_boards_menu_has_a_notices_row_that_opens_a_page_of_whole_notices(game: HeadlessServer) -> None:
    caller = caller_in(game, 'core-plaza', (68, 29))
    views, panel = terminal_menu(game, caller)
    assert panel is not None and panel.kind == 'terminal' and panel.terminal == 'civic-notice-board'
    rows = [row['id'] for row in views.rows(caller.session, panel)]
    # Presentation lead 7434997714: Notices leads, with the cursor on it.
    assert rows == ['notices', 'market', 'bounties', 'jack', 'collect', 'forecast'] and panel.cursor == 0
    body = views.body(caller.session, panel)
    assert body['actions'][0] == {'key': 'n', 'label': 'notices', 'yields': True}
    before = len(logged(caller))
    press(game, caller, 'n')
    assert logged(caller)[before:] == list(NOTICES)  # Logged once each, whole, for scrollback.
    shown = page(game, caller)
    # Head review 7446198834: at 80x24 the 3-row log holds one notice; the page holds all three.
    assert shown['title'] == 'CIVIC NOTICE BOARD - NOTICES' and shown['flow'] is True  # No (1/1) on one page.
    assert paragraphs(shown['lines']) == list(NOTICES)
    assert all(len(line) <= 51 for line in shown['lines'])  # The page width at 80x24, never cut.


def test_esc_on_the_notices_page_returns_to_the_services_rows(game: HeadlessServer) -> None:
    caller = caller_in(game, 'core-plaza', (68, 29))
    views, panel = terminal_menu(game, caller)
    press(game, caller, 'n')
    act(game, caller, Frame('key', {'k': 'escape', 't': 0}))
    kind, body = game.core.characters.sim.external_views[caller.session.id]
    assert kind == 'menu' and panel.kind == 'terminal' and panel.cursor == 0
    assert [row['id'] for row in views.rows(caller.session, panel)][0] == 'notices'
    press(game, caller, 'enter')
    act(game, caller, Frame('key', {'k': 'x', 't': 0}))  # Any key on the last page returns too.
    assert game.core.characters.sim.external_views[caller.session.id][0] == 'menu'
    act(game, caller, Frame('key', {'k': 'escape', 't': 0}))
    assert caller.session.id not in views.menus  # And Esc there closes the services, as before.


def test_f9_then_enter_reads_the_notices_and_the_hint_names_them(game: HeadlessServer) -> None:
    caller = caller_in(game, 'core-plaza', (68, 29))
    hint = game.core.characters.sim.views[caller.session.id].previous['body']['hint']
    assert hint.endswith('  F9 notices') and 'F9 services' not in hint
    views, panel = terminal_menu(game, caller)
    before = len(logged(caller))
    press(game, caller, 'enter')
    assert logged(caller)[before:] == list(NOTICES) and paragraphs(page(game, caller)['lines']) == list(NOTICES)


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


def test_a_fixture_needs_a_name_and_a_look_and_only_a_fixture_or_vat_can_have_one(repo_root: Path) -> None:
    assert 'a fixture needs a name' in broken(repo_root, 'sodium-tin-halo', 'vesper-shelf', params={'look': SHELF})
    assert ('look belongs on a fixture or vat, and a fixture needs a look'
            in broken(repo_root, 'sodium-tin-halo', 'vesper-shelf', params={'name': 'Shelf'}))
    assert ('look belongs on a fixture or vat, and a fixture needs a look'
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


# --- the 80x24 key row (presentation lead, #378 7446340174) ------------------------------

@pytest.mark.parametrize('size, row', [
    ((80, 24), 'm market  o bounties  j jack  c collect  v forecast  Esc/B back'),
    ((132, 50), 'n notices  m market  o bounties  j jack  c collect  v forecast  Esc/B back')])
def test_the_key_row_lets_notices_go_first_and_never_cuts(game: HeadlessServer, size, row) -> None:
    from karst41.door.fit import key_row
    from karst41.layout import compute
    caller = game.connect(width=size[0], height=size[1])
    create(game, caller, archetype=1, card='none')
    place(game, caller, 'core-plaza', (68, 29))
    game.step(3)
    game.commit_commerce()
    views, panel = terminal_menu(game, caller)
    body = views.body(caller.session, panel)
    assert key_row(body['actions'], 'back', compute(*size).menu.actions.width) == row
    press(game, caller, 'n')  # The key still works when the row stops naming it.
    assert page(game, caller)['title'] == 'CIVIC NOTICE BOARD - NOTICES'


def test_a_row_without_a_yielding_group_keeps_its_old_cut() -> None:
    from karst41.door.cells import truncate
    from karst41.door.fit import key_row
    actions = [{'key': k, 'label': label} for k, label in (('d', 'bid'), ('u', 'buyout'), ('l', 'list'),
               ('m', 'my listings'), ('c', 'collect'), ('k', 'cancel'), ('f', 'class'), ('s', 'sort'))]
    joined = '  '.join(f"{a['key']} {a['label']}" for a in actions)
    for width in (30, 66, 106):
        assert key_row(actions, 'back', width) == truncate(joined + '  Esc/B back', width)
    assert key_row([], 'returns', 66) == '  Esc/B returns'
    # Groups drop whole from the end once nothing yields any more; Esc/B stays whole.
    assert key_row([{'key': 'n', 'label': 'notices', 'yields': True}, *actions[:3]], 'back', 27) == 'd bid  u buyout  Esc/B back'
