"""#335 (recovery plan #316, step 2b): the Halo's people, Compass at the
Halo, Pink and Blue at Solenne's, and the three step 2 lines.

The owner approved the lines as written (#316 7272426877) and the numbers
are the technical lead's (#316 7245343043, step 2 rulings).
"""

from pathlib import Path
from random import Random

import pytest

from karst41.content.loader import load_content
from karst41.server.dialogue import Facts, evaluate

ROOT = Path(__file__).parents[2]
HELD = "Back room's on Vesper's system. Jack in from the board if you want out the quiet way."
HALO_POSTS = {'halo-regular-crew': ('npc-halo-kestrel-crew', 'halo-kestrel-crew', (18, 8)),
              'halo-regular-stray': ('npc-halo-clause-regular', 'halo-clause-regular', (28, 8)),
              'halo-regular-runner': ('npc-halo-unmoored-runner', 'halo-unmoored-runner', (29, 13))}


@pytest.fixture(scope='module')
def content():
    return load_content(ROOT/'src/karst41/content')


def line_for(content, talker, **facts):
    return evaluate(content.dialogue[talker], Facts(met=frozenset({talker}), **facts), Random(0)).id


def test_335_the_halo_copies_replace_the_generic_regulars_one_each_at_their_seats(content):
    halo = content.zones['sodium-tin-halo'].meta
    # The template stays for the pinned P6 input's Halo (scripts/presentation_p6_validation.py); nothing spawns it.
    assert not any(s.npc == 'npc-halo-regular' for z in content.zones.values() for s in z.meta.spawners)
    spawners = {s.id: s for s in halo.spawners if s.id.startswith('halo-regular')}
    assert set(spawners) == set(HALO_POSTS)
    for sid, (npc, dialogue, tile) in HALO_POSTS.items():
        spawner = spawners[sid]
        assert (spawner.npc, spawner.count) == (npc, 1)
        assert [(p.tile, p.seated) for p in spawner.posts] == [(tile, True)]
        assert content.npcs[npc].dialogue == dialogue
        assert content.dialogue[dialogue].title == 'Tin Halo regular'


def test_335_the_runners_back_room_line_is_held_until_row_step_4(content):
    texts = [x.text for d in content.dialogue.values() for x in (*d.lines, *d.barks)]
    assert HELD not in texts
    runner = content.dialogue['halo-unmoored-runner']
    assert [b.text for b in runner.barks] == ["Everything's salvage eventually. Some of us just got there early."]


def test_335_vesper_stocks_compass_at_catalog_price(content):
    vesper = content.vendors['vesper']
    assert 'prg_compass' in [s.item for s in vesper.stock]
    entry = next(s for s in vesper.stock if s.item == 'prg_compass')
    assert vesper.tier == 'list' and entry.price_multiplier in (None, 1)  # Catalog base.
    assert content.programs['prg_compass'].price == 150


@pytest.mark.parametrize('iid, name, effect, duration, crash, price', [
    ('drug_sable_pink', 'Pink', ('shock_decay_multiplier', 1.5), 150, ('shock_decay_multiplier', 0.6), 55),
    ('drug_sable_blue', 'Blue', ('trace_multiplier', 0.85), 180, ('trace_multiplier', 1.15), 60),
])
def test_335_pink_and_blue_carry_the_ruled_numbers_with_existing_effect_keys(content, iid, name, effect, duration,
                                                                            crash, price):
    item = content.items[iid]
    assert (item.name, item.class_, item.tier, item.maker, item.base_price) == (name, 'drug', 1, 'Sable Works', price)
    assert dict(item.drug.effects) == dict([effect]) and dict(item.drug.crash) == dict([crash])
    assert (item.drug.duration, item.drug.addiction_window) == (duration, 1200)
    known = {k for other in content.items.values() if other.drug and other.id != iid
             for k in (*other.drug.effects, *other.drug.crash)}
    assert effect[0] in known  # No new effect key.


def test_335_solenne_sells_pink_and_blue_at_her_counter(content):
    vendor = content.vendors['row-solenne']
    assert (vendor.name, vendor.tier, vendor.faction, vendor.zone, vendor.object_id) == (
        'Mira Solenne', 'list', 'sable', 'sodium-row', 'row-drug-dealer')
    assert [s.item for s in vendor.stock] == ['drug_sable_pink', 'drug_sable_blue']
    counter = next(o for o in content.zones['sodium-row'].meta.objects if o.id == 'row-drug-dealer')
    assert counter.kind == 'vendor' and counter.params['vendor'] == 'row-solenne'
    solenne = next(s for s in content.zones['sodium-row'].meta.spawners if s.id == 'cast-solenne')
    x, y = counter.tile
    assert solenne.region.x == x and solenne.region.y == y - 1  # She stands at her counter.


@pytest.mark.parametrize('doc', ['docs/design/00-game-design.md', 'docs/world/06-catalog.md'])
def test_335_canon_lists_the_drugs_and_solennes_counter(doc):
    text = (ROOT/doc).read_text(encoding='utf-8')
    assert '| `drug_sable_pink` | Pink | Sable Works | shock decay ×1.5 | 150 s | shock decay ×0.6 | 20 min | 55 |' in text
    assert ('| `drug_sable_blue` | Blue | Sable Works | Lattice: trace gain −15 % | 180 s | trace gain +15 % '
            '| 20 min | 60 |') in text
    assert '| Mira Solenne | Sodium Row | `drug_sable_pink`, `drug_sable_blue` | list |' in text


def test_335_vesper_hands_over_the_job_while_it_is_held(content):
    # #337 presentation review (7285621471): one copy per stage 0-3 (contract_stage matches
    # exactly), so the line stops once the hand-over completes the job (index 4).
    ids = [x.id for x in content.dialogue['vesper'].lines]
    stages = [f'job-in-hand-{n}' for n in range(4)]
    assert ids.index('enemy') < min(ids.index(i) for i in stages) and max(ids.index(i) for i in stages) < ids.index('first-card')
    for n in range(4):
        held = {'vesper-first-thing': n}
        assert line_for(content, 'vesper', contracts=held, items=frozenset({'story_vesper_card'})) == f'job-in-hand-{n}'
        assert line_for(content, 'vesper', contracts=held, marked=True) == 'marked'  # Red names still come first.
    handed = line_for(content, 'vesper', contracts={'vesper-first-thing': 4}, items=frozenset({'story_vesper_card'}))
    assert handed == 'paper-due'  # Handed over. Point to pay, even with an introduction card.
    assert line_for(content, 'vesper', grade=1, completed=frozenset({'vesper-first-thing'})) == 'first-done'
    texts = {x.id: x.text for x in content.dialogue['vesper'].lines if x.id in stages}
    assert [texts[i] for i in stages] == [
        'Terraces, Stairwell C. The parcel hatch sticks. Open it however you like and bring me my parcel, sweetheart.',
        'Terraces, Stairwell C. The parcel hatch sticks. Open it however you like and bring me my parcel, sweetheart.',
        'Reach under the shelf when the bolt draws back. Brown paper. HALO in pencil. Mind the string.',
        "Whoever's carrying the parcel, put it here. String and all. If it's gone missing, ask for a copy at the hatch in Stairwell C.",
    ]


def test_335_the_doorstep_regular_notices_the_job_then_its_end(content):
    ids = [x.id for x in content.dialogue['row-halo-doorstep'].lines]
    assert ids.index('job-in-hand') < ids.index('job-done') < ids.index('wake')
    texts = {x.id: x.text for x in content.dialogue['row-halo-doorstep'].lines}
    assert texts['job-in-hand'] == "She gave you something, then. I've been out here all week."
    assert texts['job-done'] == "You've done one for her already? I still haven't gone in."
    assert line_for(content, 'row-halo-doorstep', grade=1, contracts={'vesper-first-thing': 1}) == 'job-in-hand'
    assert line_for(content, 'row-halo-doorstep', grade=1, completed=frozenset({'vesper-first-thing'})) == 'job-done'
    assert line_for(content, 'row-halo-doorstep', grade=1) == 'wake'
    assert line_for(content, 'row-halo-doorstep', grade=12, legal=True,
                    contracts={'vesper-first-thing': 1}) == 'greeting'  # Wake callers only.
