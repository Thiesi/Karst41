"""Game §§4 and 7. A personal introduction, independent of standing or membership."""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.server.dialogue import Facts, eligible_offers
from karst41.server.players import Player
from karst41.server.rules.character import CARD_STANDING
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2] / "src/karst41/content")


def press(r: Reader, key: str) -> str:
    r.go(key)
    for _ in range(7):
        r.advance()
    return ' '.join(r.screen().split())


@pytest.mark.parametrize('issuer,zone,at', [
    ('halvard', 'sodium-row', (12, 7)),
    ('sablier', 'vatside-clinics', (44, 8)),
    ('kestrel', 'core-tram-hub', (38, 4)),
    ('wardens', 'core-plaza', (17, 30)),
    ('choir', 'sodium-row', (39, 10)),
    ('red-sable', 'sodium-row', (46, 10)),
    ('unmoored', 'sodium-tin-halo', (28, 13)),
    ('ferrymen', 'sodium-tin-halo', (31, 14)),
])
def test_both_sides_of_the_card_at_a_reachable_post(
        city: ContentTree, issuer: str, zone: str, at: tuple[int, int]) -> None:
    card = city.wake_cards[issuer]
    intro = card.introduction
    assert intro is not None
    speaker = city.dialogue[intro.speaker]
    standing = {card.faction or issuer: CARD_STANDING}
    assert not any(o.ref == intro.reply for o in eligible_offers(speaker, Facts(standing=standing)))
    r = Reader(city, zone, at, (80, 24), residents=True)
    r.player.standing = dict(standing)
    r.player.progress.update(introduction=issuer, opening={"done": True, "hints": []},
                             hints_seen=["shift-runs", "read-back"])
    r.game.core.dialogue.forget(r.session)
    before = r.player.chits_hand, r.player.chits_bank, r.player.faction
    for _ in range(10):
        r.advance()
    if not speaker.terminal:
        assert 'E then I' in r.display.body['street']['glance']
    press(r, 'p')
    front = press(r, 'down')
    assert all(t in front for t in (card.name, intro.address, "Show this card", "Standing +10"))
    assert r.display.body['papers']['note'] == intro.invitation
    assert intro.ink not in str(r.display.body)
    press(r, 'escape')
    press(r, 'e')
    assert any(o['key'] == 'i' for o in r.display.body['actions'])
    press(r, 'i')
    assert not any(o['key'] == 'i' for o in r.display.body['actions'])
    assert r.player.progress['told'][intro.speaker] == [intro.reply]
    press(r, 'escape')
    if not speaker.terminal:
        assert 'E then I' not in r.display.body['street'].get('glance', '')
    press(r, 'p')
    back = press(r, 'down')
    assert "On the back" in back and intro.ink.split()[0] in back
    assert r.display.body['papers']['note'] == intro.ink
    assert (r.player.chits_hand, r.player.chits_bank, r.player.faction) == before
    restored = Player.from_record(r.player.record())
    assert restored.standing == standing and restored.progress['introduction'] == issuer
    assert restored.progress['told'][intro.speaker] == [intro.reply]


def test_an_introduction_names_a_personal_reply_in_this_faction(city: ContentTree) -> None:
    card = city.wake_cards['sablier']
    assert card.introduction
    broken = replace(card, introduction=replace(card.introduction, speaker='quaye'))
    bad = replace(city, wake_cards={**city.wake_cards, card.id: broken})
    assert any("personal reply from its issuer" in p.message for p in validate(bad))
