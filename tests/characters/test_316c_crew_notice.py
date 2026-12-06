"""#316 batch 3a, item 2d (technical lead's ruling on the newcomer run 7425671450).

"Crews end on a service restart. Use G to invite." held a new Wake's first
street (#254 told it there) though they have no crew. Nobody attaches crewed
or invited: a logout ends the crew (`Crews.disconnect` -> `registry.remove`)
and an invitation needs an online recipient. So the notice is told once per
run on the player's first crew business (an invitation received or sent, or
joining) and never on attach, and the G page always carries
"Crews end on a service restart."
"""

import json

from karst41.server.crew_engine import CrewMenu
from tests.character_helpers import create, create_in_the_opening, place
from tests.harness import HeadlessServer

NOTICE = "Crews end on a service restart. Use G to invite."
PAGE_LINE = "Crews end on a service restart."
CLINIC_ROW = "vatside-clinics"


def heard(game: HeadlessServer, client) -> int:
    return sum(json.dumps(f.data, ensure_ascii=False).count(NOTICE) for f in game.frames_for(client))


def caller(game: HeadlessServer, number: int, name: str):
    client = game.connect({'user_id': number, 'handle': name, 'node_name': 'S316'})
    create(game, client, name=name, card='none')
    return client


def test_a_new_wake_hears_nothing_in_the_hall_or_on_clinic_row(game: HeadlessServer) -> None:
    client = game.connect()
    create_in_the_opening(game, client)
    game.step(40)
    place(game, client, CLINIC_ROW, (3, 2))
    game.step(40)
    assert heard(game, client) == 0


def test_the_invited_and_the_inviter_hear_it_once_on_their_first_crew_business(game: HeadlessServer) -> None:
    a, b = caller(game, 1, 'Noor'), caller(game, 2, 'Wren')
    game.step(2)
    assert heard(game, a) == heard(game, b) == 0  # Not on attach.
    crews = game.core.crews
    crews.perform(a.session, 'invite', b.session.player_id)
    assert heard(game, a) == 1 and heard(game, b) == 1
    crews.perform(b.session, 'accept', next(iter(crews.registry.invites)))
    crews.perform(a.session, 'leave')
    game.step(20)
    assert heard(game, a) == heard(game, b) == 0  # Once per run: accepting and leaving add nothing.


def test_joining_is_crew_business_too(game: HeadlessServer) -> None:
    a, b = caller(game, 1, 'Noor'), caller(game, 2, 'Wren')
    crews = game.core.crews
    crews.announced.add(game.core.characters.players[a.session.player_id].bbs_user_id)
    crews.registry.invite(a.session.player_id, b.session.player_id, game.clock.now_tick())  # No log, no notice.
    game.frames_for(b)
    crews.perform(b.session, 'accept', next(iter(crews.registry.invites)))
    assert heard(game, b) == 1


def test_the_g_page_always_carries_the_line(game: HeadlessServer) -> None:
    a, b = caller(game, 1, 'Noor'), caller(game, 2, 'Wren')
    crews = game.core.crews
    assert crews.body(a.session, CrewMenu(0, game.clock.now_tick()))['detail'].split('\n')[-1] == PAGE_LINE
    crews.perform(a.session, 'invite', b.session.player_id)
    crews.perform(b.session, 'accept', next(iter(crews.registry.invites)))
    assert crews.body(a.session, CrewMenu(0, game.clock.now_tick()))['detail'].split('\n')[-1] == PAGE_LINE
