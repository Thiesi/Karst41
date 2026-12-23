"""Game 13.4 / S27: complete authored cast, personal records and held delivery."""

from pathlib import Path
from random import Random
import re

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.schema import DIALOGUE_CONDITIONS
from karst41.content.validate import validate
from karst41.server.dialogue import Facts, eligible_offers, evaluate, matches


FIXED = {'vantongeren', 'brann', 'halvard', 'quell', 'reyes', 'anouk',
         'dispatcher', 'ninety-nine', 'vesper'}
MINOR = {'amsel', 'lindgren', 'ranke', 'maartens', 'stroud', 'okafor', 'vane',
         'holt', 'old-tam', 'duarte', 'pale', 'ghost-of-terrace-nine', 'ansgar',
         'ode', 'strand', 'loos', 'ivey', 'marsh', 'dolf', 'solenne',
         'lamplighter', 'sefa', 'wren', 'bram', 'ute', 'kroll', 'aalto'}
RECRUITERS = {'vael', 'achterberg', 'quaye', 'iloh', 'vance', 'achebe-roux', 'kettle'}
# S48b: the hub cast outside the Wake Hall, active in s48-hub-cast.
HUB = {'achterberg', 'amsel', 'brann', 'dolf', 'ivey', 'lindgren', 'marsh', 'quaye', 'ranke',
       'solenne', 'vane', 'vesper'}
# S48b held these back (Season 1 evidence, Brann's Curfew and finale); they
# return with their chains.
HELD = {('brann', 'season_stage finale_done')}
HELD_RECORDS = {'s19-war-s1-1-stairwell', 's19-war-s1-2-curfew', 's19-war-s1-3-book', 's19-war-s1-4-line'}
# S48c2 holds Vantongeren's Season 1 record lines too (dialogue/vantongeren.json
# at 81d754f); S48b had already held Vane's copies. They return with S26.
HELD_RECORDS |= {'s19-sab-s1-1-retrieval', 's19-sab-s1-2-provenance', 's19-sab-s1-3-dreaming',
                 's19-sab-s1-4-batch'}
HALL = {'okafor', 'vantongeren'}  # S48c2: posted in the Wake Hall (bundle s48-wake-hall).
WORKERS = {'hub-clerk': 'npc-kestrel-staff', 'hub-shift': 'npc-commuter',
           'hub-porter': 'npc-hub-porter', 'hub-collector': 'npc-hub-collector',
           'stall': 'npc-hub-noodles', 'mender': 'npc-mender', 'resident': 'npc-resident',
           'lobby-host': 'npc-lobby-host',
           'grocer': 'npc-grocer', 'vat-tech': 'npc-vat-tech', 'vat-porter': 'npc-vat-porter',
           'complaints': 'npc-complaints', 'linen': 'npc-linen', 'patient': 'npc-patient',
           'photographer': 'npc-photographer', 'fountain': 'npc-fountain',
           'cleaner': 'npc-cleaner', 'petitioner': 'npc-petitioner', 'plaza-resident': 'npc-civilian'}
ORDERLIES = 'sablier-orderly'  # S48c3c-2: O1 to O3, in the same bundle, bound to the orderly template.


@pytest.fixture(scope='module')
def cast() -> ContentTree:
    return load_content(Path(__file__).parents[2]/'src/karst41/content')


# #319 (Row 1b): the eight round-3 sets the Row's residents speak, live with their spawners.
ROW_RESIDENTS = {'row-halvard-offduty', 'row-sablier-offduty', 'row-kestrel-crew', 'row-choir-listener',
                 'row-clause-regular', 'row-unmoored-runner', 'row-card-player', 'row-halo-doorstep',
                 'row-roll', 'row-unmoored-lookout'}  # #316 G3: the lookout at the shutter, live with his spawner.
# #335 (step 2b): the Halo's copies of three of them, replacing the generic Halo regulars.
HALO_COPIES = {'halo-clause-regular', 'halo-kestrel-crew', 'halo-unmoored-runner'}
# #345 (3b): Stairwell C's residents, the owner-approved text (#345 7296871451).
STAIRWELL_C = {'stairwell-c-oduya', 'stairwell-c-pell', 'stairwell-c-haskell'}


# The street intercoms and the public telephone cells.
WIRED = {('vatside-wake-hall', 'gurney-rail'): 'bedside',
         ('vatside-vat-row', 'return-glass'): 'test-glass',
         ('vatside-vat-row', 'black-clinic'): 'black-grille',
         ('terraces-lobby', 'lobby-concierge'): 'concierge',
         ('terraces-lobby', 'lobby-mailboxes'): 'mailbox-quilt',
         ('sodium-row', 'row-stage'): 'sound-check',
         ('sodium-row', 'row-ticket-tout'): 'row-booth',
         ('core-tram-hub', 'kestrel-ticket-office'): 'ticket-drawer',
         ('sodium-tin-halo', 'ferrymen-liaison'): 'field-set'}
PHONES = {'lat-core-c01': 'plaza-operator', 'lat-core-c22': 'ration-clerk',
          'lat-sodium-row-c10': 'sound-check', 'lat-vatside-c09': 'ward-line',
          'lat-terraces-c01': 'stair-bell', 'lat-core-c18': 'lost-property',
          'lat-sodium-row-c07': 'quarter-feed'}


def test_game_13_4_complete_cast_loads_without_activating_placement(cast: ContentTree) -> None:
    held_cast = (FIXED | MINOR | RECRUITERS | {'machine-mind-encounter'}) - HALL
    wired = set(WIRED.values()) | set(PHONES.values())
    assert set(cast.dialogue) == (held_cast | HALL | WORKERS.keys() | ROW_RESIDENTS | HALO_COPIES
                                  | STAIRWELL_C | wired | {'row-street-regular', 'row-enforcer', ORDERLIES})
    assert all(cast.active('dialogue', voice) and cast.dialogue[voice].terminal
               and not cast.dialogue[voice].machine_mind for voice in wired)
    assert validate(cast) == []
    assert set(cast.bundles['s27-cast'].members['dialogue']) == held_cast - HUB
    assert set(cast.bundles['s48-hub-cast'].members['dialogue']) == HUB
    assert all(not cast.active('dialogue', did) for did in held_cast - HUB)
    assert all(cast.active('dialogue', did) for did in HUB)
    assert cast.active('dialogue', 'row-street-regular')  # #147's explicit street binding.
    assert cast.active('dialogue', 'row-enforcer')  # S44: the Sable enforcers' set.
    assert all(cast.active('dialogue', did) for did in HALL | {ORDERLIES} | ROW_RESIDENTS | HALO_COPIES | STAIRWELL_C)
    for voice, placement in WORKERS.items():
        assert cast.active('dialogue', voice)
        assert cast.npcs[placement].dialogue == voice
    assert {(zone.meta.id, obj.id): obj.params['dialogue'] for zone in cast.zones.values()
            for obj in zone.meta.objects if obj.params.get('dialogue')} == WIRED
    assert not any(npc.dialogue in held_cast - HUB for npc in cast.npcs.values())
    assert {npc.id for npc in cast.npcs.values() if npc.dialogue} == {
        *WORKERS.values(), 'npc-sodium-regular', 'npc-plainclothes-warden', 'npc-sable-enforcer',
        'npc-vendor-sodium-tin-halo-vesper', 'npc-vendor-core-precinct-warden-quartermaster',
        'npc-cast-okafor', 'npc-cast-vantongeren', 'npc-sablier-orderly',
        *(f'npc-{did}' for did in ROW_RESIDENTS | HALO_COPIES | STAIRWELL_C),
        *(f'npc-cast-{did}' for did in HUB - {'vesper', 'lindgren'})}
    assert {cell.id: cell.dialogue for sector in cast.sectors.values()
            for cell in sector.cells if cell.dialogue} == PHONES


@pytest.mark.parametrize('slug', sorted(FIXED))
def test_game_13_4_every_fixed_talker_has_required_situations(cast: ContentTree, slug: str) -> None:
    talker = cast.dialogue[slug]
    for condition in ('first_meeting', 'marked', 'is_wake', 'enemy_of_me', 'season_stage finale_done'):
        if (slug, condition) in HELD:
            continue
        assert any(condition in line.when and line.required for line in talker.lines), (slug, condition)
    assert not talker.lines[-1].when
    # No hard-coded lease day or predicted event becomes an idle fact.
    assert all('day forty-one' not in line.text.lower() and 'day nine.' not in line.text.lower()
               for line in talker.lines)


@pytest.mark.parametrize('slug', sorted(FIXED))
def test_game_13_4_late_arrival_keeps_personal_dialogue_ahead_of_global_finale(
        cast: ContentTree, slug: str) -> None:
    talker = cast.dialogue[slug]
    assert evaluate(talker, Facts(season_stage='finale_done'), Random(0)).id == 'first'
    returning = Facts(met=frozenset({slug}), season_stage='finale_done')
    assert evaluate(talker, returning, Random(0)).id == 'wake'
    discharged = Facts(legal=True, met=frozenset({slug}), season_stage='finale_done')
    expected = 'greeting' if (slug, 'season_stage finale_done') in HELD else 'finale'
    assert evaluate(talker, discharged, Random(0)).id == expected


@pytest.mark.parametrize('legal', [False, True])
def test_game_9_1_vesper_acknowledges_the_paid_first_job_before_generic_status(
        cast: ContentTree, legal: bool) -> None:
    facts = Facts(legal=legal, met=frozenset({'vesper'}),
                  completed=frozenset({'vesper-first-thing'}), season_stage='finale_done')
    # S48b (creative lead): first-done covers the novice stretch, then gives way.
    expected = 'finale' if legal else 'first-done'
    assert evaluate(cast.dialogue['vesper'], facts, Random(0)).id == expected


def test_game_13_4_authored_references_resolve_even_while_bundle_is_dormant(cast: ContentTree) -> None:
    kinds = {'FACTION':'factions', 'CONTRACT':'contracts', 'ITEM':'items', 'EVENT':'events',
             'EVIDENCE':'evidence', 'SERVICE':'services', 'TALKER':'dialogue', 'CARD':'wake_cards'}
    offers = {'contract':'contracts', 'vendor':'vendors', 'recruit':'factions', 'travel':'zones',
              'forecast':'vendors'}  # #316: the vendor whose price rules apply.
    for talker in cast.dialogue.values():
        assert not talker.faction or talker.faction in cast.factions
        for condition in [c for line in talker.lines for c in line.when] + [c for offer in talker.offers for c in offer.when]:
            name, *args = condition.split()
            for kind, arg in zip(DIALOGUE_CONDITIONS[name], args, strict=True):
                if kind == 'PLATE':
                    assert any(look.marquee and arg.replace('_', ' ') in look.marquee.posters
                               for look in cast.looks.values())
                if kind == 'REPLY':
                    assert arg in {o.ref for o in cast.dialogue[args[0]].offers if o.kind == "tell"}
                if kind in kinds:
                    assert arg in getattr(cast, kinds[kind]), (talker.id, condition)
        for offer in talker.offers:
            if offer.kind in ('ask', 'tell'):  # Entities 1.11 (S44): the talker's own answer line.
                assert offer.ref in {line.id for line in talker.lines[:-1]}, (talker.id, offer)
                continue
            if offer.kind == 'read':  # S48c2: text assets <ref>-1, -2, ...
                assert f"{offer.ref}-1" in cast.text, (talker.id, offer)
                continue
            assert offer.ref in (cast.services | cast.vendors if offer.kind == 'service'
                                 else getattr(cast, offers[offer.kind])), (talker.id, offer)


def test_game_13_4_source_reactions_require_each_viewers_actual_record(cast: ContentTree) -> None:
    records = set(cast.bundles['s19-season-one'].members['evidence'])
    covered = set()
    for talker in cast.dialogue.values():
        for line in talker.lines:
            if not line.id.startswith('record-'):
                continue
            condition, = line.when
            name, eid = condition.split()
            assert name == 'has_evidence' and eid in records and line.required
            covered.add(eid)
            for stage in ('open', 'finale_done'):
                facts = Facts(legal=True, met=frozenset({talker.id}), evidence=frozenset({eid}), season_stage=stage)
                assert evaluate(talker, facts, Random(0)) is line
            # A second caller's empty journal cannot see this historical line.
            assert not evaluate(talker, Facts(legal=True, met=frozenset({talker.id})), Random(0)).id.startswith('record-')
    assert covered == records - HELD_RECORDS


def test_game_13_4_terminal_and_encounter_records_keep_distinct_delivery(cast: ContentTree) -> None:
    assert {did for did, talker in cast.dialogue.items() if talker.terminal} == (
        {'dispatcher', 'ninety-nine'} | set(PHONES.values()) | set(WIRED.values()))
    assert all(line.text.endswith('//99') for line in cast.dialogue['ninety-nine'].lines)
    encounter = cast.dialogue['machine-mind-encounter']
    assert encounter.machine_mind and not encounter.offers and not encounter.barks
    assert {line.tag for line in encounter.lines if line.required and 'season_stage finale_done' in line.when} == {'CUST', 'TEN'}
    assert not any(line.tag for line in cast.dialogue['wren'].lines)


def test_game_13_4_neutral_balance_keeps_both_required_encounter_registers(cast: ContentTree) -> None:
    bank = cast.dialogue['machine-mind-encounter']
    for condition, facts in (
            ('first_meeting', Facts(balance=0)),
            ('season_stage finale_done', Facts(balance=0, met=frozenset({bank.id}), season_stage='finale_done'))):
        assert {line.tag for line in bank.lines if line.required and condition in line.when
                and matches(line.when, bank, facts)} == {'CUST', 'TEN'}


def test_game_13_4_recruiters_offer_existing_terms_without_joining(cast: ContentTree) -> None:
    factions = set()
    for slug in RECRUITERS | {'vantongeren'}:
        talker = cast.dialogue[slug]
        action, = [offer for offer in eligible_offers(talker, Facts()) if offer.kind == 'recruit']
        assert action.hotkey == 'j' and action.ref == talker.faction
        assert not [offer for offer in eligible_offers(talker, Facts(faction=talker.faction)) if offer.kind == 'recruit']
        factions.add(action.ref)
    assert factions == set(cast.factions)


def test_game_13_4_ambient_and_graffiti_are_authored_without_emission(cast: ContentTree) -> None:
    asset = cast.text['text-tin-halo-ambient']
    lines = re.findall(r'"(.*?)"', asset.body, re.S)
    assert len(lines) == 10
    assert all(len(' '.join(line.split())) <= 200 for line in lines)
    for asset in ('text-tin-halo-ambient', 'text-graffiti-set-1'):
        assert not cast.active('text', asset)
