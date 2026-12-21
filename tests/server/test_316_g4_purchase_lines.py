"""#316 G4: spending with a use (technical lead's build notes 7465742567).

The original texts (7426637601, approved 7426667659) with experimental
bar revisions. Only use can restore a stat. Check exact purchase wording. A stock row's `purchase_line` is logged once to the buyer
when the purchase commits: `purchase_by`'s speech, else narration (a place
line). A refused or failed purchase logs nothing.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.content.validate import validate
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
SOLENNE, VESPER = 'npc-cast-solenne', 'npc-vendor-sodium-tin-halo-vesper'
RATION = "A silver packet slides across the bar. It's warm from the till."
BARS = {'row-upstairs': ('con_row_amber', 'Amber, in good glass. Upstairs charges for the glass.'),
        'row-long-shift': ('con_row_shift', "Poured before you finish asking. The handle still has a warm spot."),
        'row-quarter-tone': ('con_row_low_note', 'Served without a word. The room stays quiet around it.'),
        'row-clause': ('con_row_tally', 'Somebody chalks a stroke on the slate for you.'),
        'row-spare-parts': ('con_row_coolant', "It isn't coolant, they promise. They let you keep the cap.")}
SPOKEN = {('row-solenne', 'drug_sable_pink'): (SOLENNE, 'Pink. Take it when the shakes start, not before. The crash comes either way.'),
          ('row-solenne', 'drug_sable_blue'): (SOLENNE, "Blue. Swallow it before you jack in. Down there it keeps you quiet. After, it doesn't."),
          ('vesper', 'prg_compass'): (VESPER, "Compass. It shows you what's really there. My back room has a liar in it, sweetheart. I'd know.")}
CLINIC = {'con_sablier_patch': 'Press it where it hurts. It does the rest.',
          'drug_sablier_focus': 'Steadier aim for a while. Shakier after.',
          'drug_sablier_calm': 'The shakes go twice as fast. Then they linger.'}
COMPASS_ASK = ('Ask about Compass', "What's Compass for?",
               "Shows you a core as it is. Some rooms lie. Vesper's does. She sells the Compass too. She thinks that's funny.")


@pytest.fixture(scope='module')
def content():
    return load_content(ROOT/'src/karst41/content')


def expected() -> dict[tuple[str, str], tuple[str | None, str]]:
    rows = {(bar, item): (None, line) for bar, (item, line) in BARS.items()}
    rows.update({(bar, 'con_kestrel_ration'): (None, RATION) for bar in BARS})
    rows.update({key: value for key, value in SPOKEN.items()})
    rows['halo-drinks', 'con_halo_sour'] = None, "A shaving of real peel. The curl clings to the bottom of the cup."
    rows['terraces-fruit', 'con_block_apple'] = None, "The paper starts going clear where the juice runs out."
    rows['hub-bowls', 'con_hub_noodles'] = None, "There is a dent in the rim for your thumb. Steam softens the ticket under it."
    for vid in ('sablier-clinic', 'sablier-pharmacy'):
        rows.update({(vid, item): (None, line) for item, line in CLINIC.items()})
    return rows


def test_g4_the_fifteen_purchase_lines_are_the_approved_texts_on_their_rows_and_nowhere_else(content):
    lines = {(vid, entry.item): (entry.purchase_by, entry.purchase_line)
             for vid, vendor in content.vendors.items() for entry in vendor.stock if entry.purchase_line}
    assert lines == expected()
    assert len({line for _, line in lines.values()}) == 15


def test_g4_the_halo_runner_answers_what_compass_is_for(content):
    runner = content.dialogue['halo-unmoored-runner']
    offer = next(offer for offer in runner.offers if offer.ref == 'ask-compass')
    assert (offer.kind, offer.label, offer.asks, offer.when) == ('ask', COMPASS_ASK[0], COMPASS_ASK[1], ('not_marked',))
    assert next(line for line in runner.lines if line.id == 'ask-compass').text == COMPASS_ASK[2]


def test_g4_the_validator_checks_the_speaker_and_the_line(content):
    def stock(**changes):
        vendor = content.vendors['row-upstairs']
        entry = replace(vendor.stock[0], **changes)
        return replace(content, vendors={**content.vendors, 'row-upstairs': replace(vendor, stock=(entry, *vendor.stock[1:]))})
    assert not validate(content)
    assert any('purchase_by' in str(error) for error in validate(stock(purchase_by='npc-nobody')))
    assert any('purchase_by needs a purchase_line' in str(error) for error in validate(stock(purchase_by=SOLENNE, purchase_line='')))
    assert any('purchase_line is one line' in str(error) for error in validate(stock(purchase_line='Two\nlines.')))
    assert any('purchase_line is one line' in str(error) for error in validate(stock(purchase_line=' Padded.')))


def caller(content):
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'G4'})
    create(game, client, name='Noor')
    game.core.characters.players[client.session.player_id].chits_hand = 5000
    return game, client


def beside(game, client, zone_id: str, object_id: str) -> None:
    zone = game.core.world.zones[zone_id]
    x, y = zone.objects[object_id].spec.tile
    avatar = game.core.characters.sim.avatars[client.session.user_id]
    for tile in ((x, y+1), (x+1, y), (x-1, y), (x, y-1), (x+1, y+1), (x-1, y+1), (x+1, y-1), (x-1, y-1)):
        if zone.passable(tile) and not any(a.position == tile for a in zone.actors.values()):
            place(game, client, zone_id, tile)
            return
    raise AssertionError(f'no free tile beside {object_id}')


def buy(game, client, vendor: str, item: str, *, error: bool = False):
    before = len(client.session.log_ring)
    target = game.core.commerce.content.vendors[vendor].object_id  # The counter, not the vendor record.
    act(game, client, Frame('intent', {'name': 'vendor.buy', 'args': {'target': target, 'item': item}}))
    game.commit_commerce(error=error)
    game.step()
    game.frames_for(client)
    game.step(12)  # One counter trade per second.
    return [(line['text'], line.get('kind'), line.get('speaker')) for line in list(client.session.log_ring)[before:]]


def object_of(content, vendor: str) -> tuple[str, str]:
    record = content.vendors[vendor]
    return record.zone, record.object_id


@pytest.mark.parametrize('vendor, item', [('row-upstairs', 'con_row_amber'), ('row-clause', 'con_kestrel_ration'),
                                          ('sablier-clinic', 'drug_sablier_calm')])
def test_g4_a_narrated_purchase_line_follows_the_purchase_as_a_place_line(content, vendor, item):
    game, client = caller(content)
    beside(game, client, *object_of(content, vendor))
    lines = buy(game, client, vendor, item)
    bought = next(i for i, (text, _, _) in enumerate(lines) if text.startswith('Bought '))
    assert lines[bought+1] == (expected()[(vendor, item)][1], 'place', None), lines
    assert sum(text == expected()[(vendor, item)][1] for text, _, _ in lines) == 1


@pytest.mark.parametrize('vendor, item', [('row-solenne', 'drug_sable_pink'), ('row-solenne', 'drug_sable_blue')])
def test_g4_solennes_purchase_line_is_her_speech(content, vendor, item):
    game, client = caller(content)
    beside(game, client, *object_of(content, vendor))
    lines = buy(game, client, vendor, item)
    line = SPOKEN[(vendor, item)][1]
    spoken = [(text, speaker) for text, kind, speaker in lines if kind == 'speech' and text.endswith(': '+line)]
    assert len(spoken) == 1, lines
    assert spoken[0][1] and spoken[0][0] == f'{spoken[0][1]}: {line}', lines  # Her body speaks, as the buyer knows her.
    bought = next(i for i, (text, _, _) in enumerate(lines) if text.startswith('Bought '))
    assert lines[bought+1][0] == spoken[0][0]


def test_g4_vespers_compass_line_is_her_speech(content):
    game, client = caller(content)
    beside(game, client, *object_of(content, 'vesper'))
    lines = buy(game, client, 'vesper', 'prg_compass')
    line = SPOKEN[('vesper', 'prg_compass')][1]
    bought = next(i for i, (text, _, _) in enumerate(lines) if text.startswith('Bought Compass'))
    text, kind, speaker = lines[bought+1]
    assert kind == 'speech' and speaker and text == f'{speaker}: {line}', lines
    assert sum(entry[0].endswith(line) for entry in lines) == 1


def test_g4_a_refused_or_failed_purchase_logs_no_purchase_line(content):
    game, client = caller(content)
    beside(game, client, *object_of(content, 'row-upstairs'))
    line = BARS['row-upstairs'][1]
    player = game.core.characters.players[client.session.player_id]
    player.chits_hand = 0
    assert not any(text == line for text, _, _ in buy(game, client, 'row-upstairs', 'con_row_amber'))  # Refused.
    player.chits_hand = 5000
    assert not any(text == line for text, _, _ in buy(game, client, 'row-upstairs', 'con_row_amber', error=True))  # Failed.
    assert player.chits_hand == 5000
    assert sum(text == line for text, _, _ in buy(game, client, 'row-upstairs', 'con_row_amber')) == 1
