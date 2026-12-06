"""#316 batch 3a (owner-approved text, #316 7425953356 (3)).

TRACE 100 in a black-policy core said "the owner receives your name and body
location for five minutes." For a core an NPC owns (`owner_kind` npc, today
only Vesper's lat-tin-halo) that report reaches no player
(`Encounters.publish_report` sends to the owner faction's members), so the
line now says what it means for the run, with the owner's name filled in. A
black core that no NPC owns keeps today's text. No live black core is
faction-owned today, so the live neutral one (lat-house-lights) stands in.
"""

from karst41.server.protocol import Frame
from tests.character_helpers import act, place
from tests.server.test_350_4e_vesper_after_run import content, enter_halo, world  # noqa: F401

NPC_LINE = "TRACE 100: Vesper now knows it was you. The run goes on."
FACTION_LINE = "TRACE 100: the owner receives your name and body location for five minutes."


def logged(caller, since: int = 0) -> list[str]:
    return [line['text'] for line in list(caller.session.log_ring)[since:]]


def test_trace_100_in_vespers_core_says_she_knows(content):
    game, (caller,) = world(content)
    lat, presence = enter_halo(game, caller)
    assert lat.encounters.policy(presence) == 'black'
    since = len(caller.session.log_ring)
    lat.encounters.trace(presence, 100)
    said = [text for text in logged(caller, since) if text.startswith('TRACE ')]
    assert said[-1] == NPC_LINE and FACTION_LINE not in said
    assert 'TRACE 50: the owner is told someone is inside.' in said  # 50 is unchanged.


def test_trace_100_in_a_black_core_no_npc_owns_keeps_todays_text(content):
    game, (caller,) = world(content)
    place(game, caller, 'sodium-tin-halo', (10, 14))
    game.step(3)
    act(game, caller, Frame('key', {'k': 'j', 't': 0}))
    game.step(20)
    game.commit_commerce()
    lat = game.core.lattice
    presence = lat.presences[caller.session.player_id]
    core = 'lat-house-lights'  # trace_policy black, owner_kind neutral: the live non-NPC black core.
    assert lat.content.cores[core].owner_kind != 'npc' and lat.content.cores[core].trace_policy == 'black'
    presence.sector, presence.cell = next((sector, cell.id) for sector, cells in lat.sectors.cells.items()
                                          for cell in cells.values() if cell.core_id == core)
    lat.encounters.enter(caller.session, core, risk=True)
    assert presence.core == core
    since = len(caller.session.log_ring)
    lat.encounters.trace(presence, 100)
    said = [text for text in logged(caller, since) if text.startswith('TRACE ')]
    assert said[-1] == FACTION_LINE and NPC_LINE not in said
