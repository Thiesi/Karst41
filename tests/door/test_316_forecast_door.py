"""#316 (#369): Vesper's forecast as a caller sees it, keys driven through the door.

The presentation lead's play-through at 1a3dc1d9 (#369 7408005884) found
three defects, and the technical lead ruled their fixes (7408065403):
1. A Choir Surge read covers every Lattice sector and listed all eleven, so
   the first-sale log entry at 80x24 lost its defenders and the pointer.
   A scope of every sector now reads `every sector`.
2. The pointer named V, then H, but at a public terminal the services menu
   is F9. It now reads `F9, V, then H.`, and those keys, pressed at a public
   terminal, land on YOUR RECENT FORECASTS under the default and vi keymaps.
3. At 132x50 the quiet row in YOUR RECENT FORECASTS overran its column. The
   Starts cells drop ` UTC`, which the column header already says.

Each caller drives a presentation and a legacy door model from the same
frames, as tests/test_s48e_evening.py does.
"""

from __future__ import annotations

import re
from collections import defaultdict
from copy import deepcopy

import pytest

from karst41.door.layout import compute
from karst41.door.present.chrome import PROTECT_SECONDS
from karst41.server.clock import TICK_HZ
from karst41.server.event_forecast import KEPT, POINTER
from tests.character_helpers import create, place
from tests.server.test_316_forecast import calm, commit_plan, content, open_vesper, player_of  # noqa: F401
from tests.test_s48e_evening import CUT, Caller
from tests.harness import HeadlessServer

TERMINAL_ZONE, TERMINAL_TILE = 'sodium-tin-halo', (9, 14)  # The Halo market board, a public terminal.
KEY_NAMES = {'F9': 'f9'}


def caller_at(content, width: int, height: int, keymap: str = 'default', uid: int = 1) -> tuple[HeadlessServer, Caller]:
    game = HeadlessServer(deepcopy(content), character_state={})
    caller = Caller(game, uid, 'Ann', width, height, defaultdict(list))
    create(game, caller.client, archetype=0, card='none')
    player_of(game, caller.client).progress['wake_combat'] = 'skipped'
    if keymap != 'default':
        caller.session.keymap_id = keymap
        for model in caller.models.values():
            model.selected_keymap = keymap
    caller.session.needs_full_view = True
    game.step()
    caller.drain()
    return game, caller


def settle(game, caller, ticks: int = 10) -> None:
    for _ in range(ticks):
        game.commit_commerce()
        game.step()
    caller.drain()


def beside(game, caller, zone: str, tile: tuple[int, int]) -> None:
    """Stand the caller on a free tile next to `tile`, facing it."""
    world = game.core.world.zones[zone]
    actor = caller.actor
    for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        spot = (tile[0]+dx, tile[1]+dy)
        if world.can_enter(actor, spot):
            place(game, caller.client, zone, spot)
            settle(game, caller, 3)
            return
    raise AssertionError(f'no free tile beside {tile} in {zone}')


def titled(screen: str) -> str | None:
    """The open menu's box title, read off the screen (the market panel is an external view)."""
    found = re.search(r'┌─ ([A-Z][A-Z ]+?) ─', screen)
    return found.group(1) if found else None


def pointer_keys() -> list[str]:
    """The keys the pointer names, in order: `Read them ...: F9, V, then H.`"""
    named = POINTER.split(': ', 1)[1].rstrip('.').replace(', then ', ', ')
    return [KEY_NAMES.get(key, key.lower()) for key in named.split(', ')]


def log_rows(screen: str, width: int, height: int) -> list[str]:
    area = compute(width, height).log
    rows = screen.splitlines()
    return [rows[y][area.x:area.right] for y in range(area.y, area.bottom)]


def words(rows) -> list[str]:
    return ' '.join(row.strip('║│ ') for row in rows).split()


def contains(haystack: list[str], needle: str) -> bool:
    want = needle.split()
    return any(haystack[i:i+len(want)] == want for i in range(len(haystack)-len(want)+1))


def buy_from_vesper(game, caller) -> None:
    """Her page opened (not under test), then F pressed through the door."""
    player_of(game, caller.client).chits_hand = 400
    open_vesper(game, caller.client)
    settle(game, caller, 3)
    assert caller.session.id in game.core.dialogue.menus, caller.screen()
    caller.press('f')
    settle(game, caller, 10)


# --- 1. a Surge read fits the 3-row log at 80x24 --------------------------------

@pytest.mark.parametrize('kind', ['present', 'legacy'])
def test_a_first_surge_sale_shows_its_defenders_and_the_pointer_whole_at_80x24(content, kind):
    game, caller = caller_at(content, 80, 24)
    plan = commit_plan(game, 'choir-surge')
    assert set(plan.where) == set(content.sectors), plan.where  # A Surge covers every sector.
    # The setup's own cancel alert is protected for PROTECT_SECONDS (P12 rule 5); let it age.
    caller.drain()  # The door model times protection from receipt.
    game.step(int((PROTECT_SECONDS+1)*TICK_HZ))
    caller.screens()
    buy_from_vesper(game, caller)
    [entry] = [line['text'] for line in caller.log if line.get('text', '').startswith(KEPT)]
    assert 'Defenders: ' in entry and entry.endswith(POINTER), entry
    rows = log_rows(caller.screens()[kind], 80, 24)
    assert contains(words(rows), entry), (kind, rows)  # Whole: her defenders and the pointer show.
    assert 'every sector' in entry, entry


# --- 2. the pointer's keys, pressed at a public terminal --------------------------

@pytest.mark.parametrize('keymap', ['default', 'vi'])
def test_the_pointers_keys_at_a_public_terminal_open_your_recent_forecasts(content, keymap):
    game, caller = caller_at(content, 80, 24, keymap)
    calm(game)
    buy_from_vesper(game, caller)
    caller.press('escape')
    settle(game, caller, 3)
    beside(game, caller, TERMINAL_ZONE, TERMINAL_TILE)
    for key in pointer_keys():
        caller.press(key)
        settle(game, caller, 3)
    for kind, screen in caller.screens().items():
        assert titled(screen) == 'YOUR RECENT FORECASTS', (keymap, kind, pointer_keys(), titled(screen))


# --- 3. the quiet row whole at 132x50 ----------------------------------------------

@pytest.mark.parametrize('kind', ['present', 'legacy'])
def test_the_quiet_row_shows_whole_at_132x50(content, kind):
    game, caller = caller_at(content, 132, 50)
    calm(game)
    events = game.core.events
    # The longest quiet row: T more than an hour and minutes away, `(in 1 h 59 min)`.
    events.forecasts.quiet_until = lambda: events.now() + 118*60 + 30  # Shown as `(in 1 h 59 min)`.
    buy_from_vesper(game, caller)
    caller.press('escape')
    settle(game, caller, 3)
    beside(game, caller, TERMINAL_ZONE, TERMINAL_TILE)
    for key in ('f9', 'v', 'h'):  # The terminal's own keys; the pointer is defect 2's test.
        caller.press(key)
        settle(game, caller, 3)
    screen = caller.screens()[kind]
    assert titled(screen) == 'YOUR RECENT FORECASTS', screen
    [row] = [line for line in screen.splitlines() if 'Nothing coming' in line]
    assert not any(mark in row for mark in CUT), (kind, row)
    assert re.search(r'Nothing coming\s+quiet\s+\d\d \w\w\w \d\d:\d\d \(in 1 h 59 min\)', row), (kind, row)
