"""#316 G4: every purchase line is whole at 80x24 in both renderers (P12).

A purchase line is a reply to the buyer's own key, so it is not paced; it
must show whole on the first render after the purchase commits.
"""

import pytest

from karst41.server.protocol import Frame
from tests.character_helpers import create, place
from tests.door.test_316_g1_handover_pace import Door, content  # noqa: F401 (fixture)
from tests.harness import HeadlessServer
from tests.server.test_316_g4_purchase_lines import expected

ONE_PER_LINE = sorted({line: key for key, (_, line) in expected().items()}.values())


def counter_side(game, zone_id: str, object_id: str) -> tuple[int, int]:
    zone = game.core.world.zones[zone_id]
    x, y = zone.objects[object_id].spec.tile
    for tile in ((x, y+1), (x+1, y), (x-1, y), (x, y-1), (x+1, y+1), (x-1, y+1), (x+1, y-1), (x-1, y-1)):
        if zone.passable(tile) and not any(a.position == tile for a in zone.actors.values()):
            return tile
    raise AssertionError(f'no free tile beside {object_id}')


@pytest.mark.parametrize('renderer', ['presentation', 'legacy'])
@pytest.mark.parametrize('vendor, item', ONE_PER_LINE)
def test_g4_each_purchase_line_is_whole_at_80x24_on_the_first_render(info, content, vendor, item, renderer):
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'G4'}, width=80, height=24)
    game.step(2)
    create(game, client, archetype=1, card='none', name='Noor')
    player = game.core.characters.players[client.session.player_id]
    player.progress['wake_combat'] = 'skipped'
    player.chits_hand = 5000
    record = content.vendors[vendor]
    place(game, client, record.zone, counter_side(game, record.zone, record.object_id))
    door = Door(info, game, client)
    door.step(30)
    client.send(Frame('intent', {'name': 'vendor.buy', 'args': {'target': record.object_id, 'item': item}}))
    door.step(1)
    lines = [text for _, text in door.lines()]
    line = expected()[(vendor, item)][1]
    said = next(text for text in lines if text.endswith(line))
    door.step(1)
    screen = door.screens[renderer][-1][1]
    assert said in screen, (renderer, said, screen)
