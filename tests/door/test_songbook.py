"""Game 5.3. The words are public. The instrument and keys belong to the caller."""

from copy import deepcopy
from pathlib import Path

import pytest

from karst41.door.doorinfo import DoorInfo
from karst41.door.model import Display
from karst41.server.protocol import encode
from karst41.content.loader import load_content, ContentTree
from tests.harness import HeadlessServer
from tests.character_helpers import create
from tests.fake_terminal import FakeTerminal


class Cantor:
    def __init__(self, tree: ContentTree, width: int, height: int, tier: str) -> None:
        self.game = HeadlessServer(deepcopy(tree), character_state={})
        self.client = self.game.connect({'user_id': 1, 'handle': 'Bell界', 'node_name': 'P1'},
                                        width=width, height=height)
        create(self.game, self.client, archetype=2, name='Bell界', card='none')
        self.term = FakeTerminal(width, height)
        self.display = Display(DoorInfo(Path('.'), Path('.'), self.client.session.door_info,
                                        width, height, tier, 600), 'singer', presentation=True)
        self.step()
        self.display.prompt = self.display.key_prompt = None

    def step(self, key: str = '') -> str:
        now = self.game.clock.now_tick() * .11
        if key:
            for frame in self.display.key(key, now):
                self.client.send(frame)
        self.game.step()
        self.game.commit_characters()
        self.game.commit_commerce()
        for frame in self.game.frames_for(self.client):
            encode(frame)
            for reply in self.display.receive(frame, now):
                self.client.send(reply)
        data, ack = self.display.render(now)
        if ack:
            self.client.send(ack)
        self.term.write(data)
        return self.term.screen_text()


@pytest.fixture(scope="module")
def music() -> ContentTree:
    return load_content(Path("src/karst41/content"))


@pytest.mark.parametrize('size', [(80, 24, '16'), (100, 24, '16'), (93, 30, '256'),
                                   (120, 36, '256'), (132, 50, 'truecolor')])
def test_5_3_sing_on_two_and_keep_the_patch_on_one(
        music: ContentTree, size: tuple[int, int, str]) -> None:
    c = Cantor(music, *size)
    page = c.step('v')
    assert all(s in page for s in ('Crew 6 tiles', 'Sing 0.5s', 'Rest 12s', 'YOUR KEYS',
                                    'Through your Chapel First Ear', 'Sablier Med Patch', 'Enter sing'))
    for i, song in enumerate(music.hymns.values()):
        if i:
            page = c.step('down')
        data = c.display.body['song']
        assert data['score'] == song.score and data['lines'] == list(song.refrain)
        assert all(phrase in page for phrase in song.refrain)
        assert all(value in page for value in (song.name.upper(), data['timing'], 'Esc/B returns'))
        if i < 2:
            assert song.name in ('Steady', 'Mend') and 'Enter sing' in page
        if i == 2:
            assert 'Chapel Chord' in page and 'Enter sing' not in page
    assert 'Chapel Ninefold Lattice' in page
    assert 'Target 6 tiles' in page and 'Rest 60s' in page
    assert not c.display.resync_pending
    c.step('escape')
    c.step('v')
    page = c.step('2')
    assert 'Ability / Steady' in page and 'Sablier Med Patch' in page
    c.step('escape')
    page = c.step('2')
    call, answer = music.hymns['hymn_steady'].refrain
    assert call in page and answer not in page
    for _ in range(4):
        assert answer not in c.step()
    assert answer in c.step()
    page = c.step('v')
    body = c.display.body
    assert 'Enter sing' not in page and body['rows'][0]['cells'][2] == '12s'
    assert body['song']['keys'][:2] == ['Sablier Med Patch', 'Ability / Steady']
    assert len(body['song']['keys']) == 5
    page = c.step('enter')
    assert c.display.kind == 'menu' and 'Steady needs another 12s.' in page
    assert not c.game.core.combat.casts
    for _ in range(9):
        c.step()
    assert c.display.body['rows'][0]['cells'][2] == '11s'


def test_5_3_private_key_list_and_no_voice_without_a_cantor(music: ContentTree) -> None:
    from tests.combat.test_firing_view import play
    from tests.presentation.budget import Caller

    c = Caller(music, 80, 24, "16", "sodium-row", presentation=True)
    shop = c.game.core.commerce
    p = shop.game.players[c.avatar.actor.id]
    first = p.equipment['quick1']
    shop.items[first].owner = 'not-this-caller'
    page = play(c, 'v', 2)
    assert 'Cantor only' in page and 'Chapel First Ear' in page
    assert 'Enter sing' not in page and '1-5 replace' not in page
    assert 'Unavailable' in page and 'Sablier Med Patch' not in page
    play(c, '1', 2)
    assert p.equipment['quick1'] == first
    assert not p.progress.get('quick_abilities')
    assert not c.game.core.combat.casts
    assert c.display.kind == 'menu'


def test_5_3_an_interrupted_note_has_no_answer(music: ContentTree) -> None:
    c = Cantor(music, 80, 24, '16')
    actor = c.game.core.characters.sim.avatars[c.client.session.user_id].actor
    c.step('v')
    screen = c.step('enter')
    call, answer = music.hymns['hymn_steady'].refrain
    assert call in screen and c.display.kind == 'zone'
    actor.cooldowns['last_hit'] = c.game.clock.now_tick()
    for _ in range(8):
        c.step()
    assert not c.game.core.combat.casts
    assert 'ability:hymn_steady' not in actor.cooldowns
    assert not any(answer in msg['text'] for msg in c.client.session.log_ring)
