"""#316 batch 3a (newcomer run 7425671450, section 4): "That program is cooling down." once per cooldown.

Pressing a program's key during its cooldown logged the refusal on every
press: 21 lines in one fight. The first press of a cooldown is told; repeat
presses during that same cooldown are refused silently; a new cooldown is
told again.
"""

from tests.lattice.test_encounters import enter
from tests.lattice.test_engine import runners  # noqa: F401
from tests.lattice.test_s48c3a_core_back import key

LEDGER = "lat-civic-ledger"
LINE = "That program is cooling down."


def told(client, since: int) -> int:
    return sum(1 for line in list(client.session.log_ring)[since:] if line["text"] == LINE)


def test_the_cooldown_refusal_is_logged_once_per_cooldown(runners) -> None:
    game, a, _, _ = runners
    presence = enter(game, a, LEDGER)
    player = game.core.characters.players[a.session.player_id]
    pid = presence.rig[0]
    now = game.core.clock.now_utc().timestamp()
    player.progress.setdefault("lattice_cooldowns", {})[pid] = now+60
    since = len(a.session.log_ring)
    for _ in range(5):
        key(game, a, "arrows", "1")
    assert told(a, since) == 1 and presence.cast is None
    player.progress["lattice_cooldowns"][pid] = now+120  # A new cooldown is told again.
    since = len(a.session.log_ring)
    key(game, a, "arrows", "1")
    key(game, a, "arrows", "1")
    assert told(a, since) == 1 and presence.cast is None
