"""Game §§5.5 and 13.4. The lost shoe has two ends of a line."""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.server.dialogue import Facts, eligible_offers
from karst41.server.players import Player
from karst41.server.protocol import Frame
from tests.character_helpers import place
from tests.world.test_on_foot import Reader


HUB = "core-tram-hub"
DESK = "kestrel-ticket-office"


@pytest.fixture(scope="module")
def central() -> ContentTree:
    return load_content(Path(__file__).parents[2] / "src/karst41/content")


def press(r: Reader, key: str, ticks: int = 4) -> str:
    r.go(key)
    for _ in range(ticks):
        r.advance()
    return ' '.join(r.screen().replace('║', ' ').split())


def test_departures_can_offer_a_private_reading_but_no_shop_or_faction(central: ContentTree) -> None:
    node = central.dialogue["ticket-drawer"]
    for change in (replace(node, faction="kestrel"), replace(node, name="A very long heading"),
                   replace(node, offers=central.dialogue["vantongeren"].offers)):
        bad = replace(central, dialogue={**central.dialogue, node.id: change})
        assert any("a timetable note" in p.message for p in validate(bad))


def test_the_ring_is_at_the_office_only_while_it_is_in_reach(central: ContentTree) -> None:
    r = Reader(central, HUB, (8, 5))
    s = r.session
    talk = r.game.core.dialogue
    assert talk.interaction(s, Frame("intent", {"name": "talk", "args": {"target": DESK}})) is None
    r.go('e')
    stale = r.display.key('l', r.now())[0]
    assert stale.data["args"] == {"row": "gate-0", "key": "l"}
    press(r, 'down')
    r.client.send(stale)
    for _ in range(4):
        r.advance()
    assert r.display.body.get('tickets') and s.id not in talk.menus
    r.actor.visible.discard((8, 4))
    assert not talk.office(s, True)
    r.actor.visible.add((8, 4))
    r.game.core.world.object_access = lambda actor, obj: obj.id != DESK
    assert not talk.office(s, True)
    r.game.core.world.object_access = lambda actor, obj: True
    assert talk.office(s, False)
    r.actor.x += 3
    assert not talk.office(s, True)
    assert 'ticket-drawer' not in r.player.progress.get('met_talkers', ())
    assert s.id not in talk.menus and s.id in r.manager.sim.maps


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_from_the_drawer_to_the_wire_and_back(central: ContentTree, size: tuple[int, int]) -> None:
    r = Reader(central, HUB, (8, 5), size, residents=True)
    r.player.progress.update(opening={'hints': [], 'done': True}, hints_seen=['shift-runs', 'read-back'])
    before = r.player.chits_hand, tuple(r.player.inventory)
    assert r.display.body['focus']['verb'] == 'read'
    assert '[L] Bottom drawer' in press(r, 'e')
    assert 'TRY THE LITTLE ONE' in press(r, 'l')
    assert r.display.body['still']['picture'] == 'scene-ticket'
    press(r, 'b')
    assert 'ticket-drawer' not in r.player.progress.get('told', {})
    assert not r.avatar.walking and not r.avatar.travel
    press(r, 'e')
    press(r, 'l')
    assert 'Turn the shoe over' in press(r, 'k')
    page = press(r, 's')
    assert 'Lost property at Central' in page
    assert page.count('Brass tacks.') == page.count("That's a left.") == 1
    assert any("Brass tacks." in line['text'] for line in r.display.logs)
    assert 'Trace it' not in r.screen()
    press(r, 'escape')
    place(r.game, r.client, HUB, (23, 5))
    for _ in range(5):
        r.advance()
    for key in ('j', 'down', 'down', 'right'):
        press(r, key, 19)
    assert r.display.body['me']['cell'] == 'lat-core-c18'
    assert 'The nails in a shoe' in press(r, 'e')
    assert 'Start at the heel' in press(r, 'p')
    assert 'The nails' not in r.screen()
    press(r, 'escape')
    press(r, 'j', 20)
    place(r.game, r.client, HUB, (8, 5))
    for _ in range(5):
        r.advance()
    press(r, 'e')
    assert 'Trace it with your thumb' in press(r, 'l')
    assert 'posts and a pillow' in press(r, 't')
    press(r, 'escape')
    assert 'Your thumb finds' in r.display.body['street']['line']
    told = Player.from_record(r.player.record()).progress['told']
    assert told['ticket-drawer'] == ['home', 'sole', 'turn'] and told['lost-property'] == ['nails']
    for facts, expected in ((Facts(told=told), {'rest'}), (Facts(), set())):
        clerk = eligible_offers(central.dialogue['lost-property'], facts)
        assert {o.ref for o in clerk} & {'nails', 'rest'} == expected
    assert (r.player.chits_hand, tuple(r.player.inventory)) == before
