"""#319: a consumable refused on cooldown says why (presentation lead, #319 7264566674).

The bar drinks share the food class with the Kestrel ration (#328 review
7264174528), so a drink then a ration within 10 s is refused. The toast
says when to try again: food in its own words, every other class in the
general line, N rounded up from 10 down to 1, never the raw class id.
Toast only, no log line.
"""

from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.server.items import CONSUMABLE_SECONDS, cooldown_line, make_item
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.harness import HeadlessServer


@pytest.mark.parametrize('cooldown_class, remaining, line', [
    ('food', 10, 'Eat or drink again in 10 seconds.'),
    ('food', 9.2, 'Eat or drink again in 10 seconds.'),
    ('food', 0.3, 'Eat or drink again in 1 second.'),
    ('heal', 10, 'Too soon. Wait 10 seconds.'),
    ('stim', 0.9, 'Too soon. Wait 1 second.'),
    ('heal', 1.0, 'Too soon. Wait 1 second.'),
    ('heal', 1.01, 'Too soon. Wait 2 seconds.'),
])
def test_319_the_cooldown_line_names_the_wait(cooldown_class, remaining, line):
    assert cooldown_line(cooldown_class, remaining) == line
    assert cooldown_class not in line.lower().replace('too soon', '')


def test_319_the_food_line_fits_its_toast():
    assert len(cooldown_line('food', CONSUMABLE_SECONDS)) == 33  # Presentation lead's 80x24 budget.


def use(game, client, iid):
    act(game, client, Frame('intent', {'name': 'inv.use', 'args': {'item': iid}}))
    game.commit_commerce()
    game.step(1)


@pytest.mark.parametrize('first, then, line_10, line_1', [
    ('con_row_coolant', 'con_kestrel_ration', 'Eat or drink again in 10 seconds.', 'Eat or drink again in 1 second.'),
    ('con_sablier_patch', 'con_sablier_patch', 'Too soon. Wait 10 seconds.', 'Too soon. Wait 1 second.'),
])
def test_319_a_refused_use_toasts_when_to_try_again_and_logs_nothing(first, then, line_10, line_1):
    content = load_content(Path(__file__).parents[2]/'src/karst41/content')
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Cool', 'node_name': '319'})
    create(game, client, card='none')
    place(game, client, 'sodium-row', (66, 12))
    game.step(2)
    player = game.core.characters.players[client.session.player_id]
    commerce = game.core.commerce
    ids = []
    for n, template in enumerate((first, then, then)):
        item = make_item(f'test-origin:item:3190000{n}', content.items[template], player.id, 'now')
        commerce.items[item.id] = item
        player.inventory.append(item.id)
        ids.append(item.id)
    player.health = 1  # A patch has something to heal.
    game.core.characters.sim.avatars[client.session.user_id].actor.health = 1
    use(game, client, ids[0])
    game.frames_for(client)
    use(game, client, ids[1])  # 0.1 s after the first use: 9.9 s left.
    frames = game.frames_for(client)
    toasts = [f.data['text'] for f in frames if f.type == 'toast']
    logged = [line['text'] for f in frames if f.type == 'log' for line in f.data['lines'] if line.get('kind') == 'system']
    assert toasts == [line_10] and not logged
    assert all(f.data['seconds'] == 4 and f.data['role'] == 'ui_text' for f in frames if f.type == 'toast')
    assert ids[1] in player.inventory
    until = player.progress['item_cooldowns'][content.items[then].consumable.cooldown_class]
    game.step(round((until - game.clock.now_utc().timestamp() - 0.5) * 10))  # Half a second left.
    use(game, client, ids[2])
    assert [f.data['text'] for f in game.frames_for(client) if f.type == 'toast'] == [line_1]
