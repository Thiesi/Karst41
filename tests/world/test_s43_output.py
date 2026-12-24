"""S43 must match the committed, pre-optimization twenty-scene output."""

import gzip
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from scripts.measure_s43_invalidations import execute


BASELINE = Path(__file__).resolve().parents[2]/'docs/ops/captures/s43/invalidations-before.json.gz'
RAW = BASELINE.read_bytes()
assert sha256(RAW).hexdigest() == 'd3e5286031f82ea17d8c132ae13a7f21fb89a1566fc1e3df8c0a2136ae32fd12'
CASES = json.loads(gzip.decompress(RAW))['cases']
# S43's claim is that the off-loop work does not change what the server does.
# Two kinds of change after S43 may re-pin a case's frame and body hashes,
# each with a reason:
# - a content change (new actors or text in view; technical lead, #237);
# - a setup-path change where the bodies match the capture once `base`/`rev`
#   are normalised, and the traces, inputs and moves are unchanged
#   (technical lead, S48c1a; checked by scripts/compare_s43_normalised.py).
# Neither may re-pin the actor trace, the inputs or the successful moves.
# A third kind may (technical lead, #318 / PR #323):
# - a geometry change the owner opened under S25c (#316 7245032125: S25c for
#   sodium-row and sodium-tin-halo only) moves the caller's tiles and the posts
#   beside it, so the actor trace and the successful moves follow the new map.
#   Such an entry carries `"geometry": "S25c"`, its zone must be in
#   GEOMETRY_ZONES, and it still needs the branch code to reproduce every
#   original case on the old content (the PR shows that check).
# `inputs` is never re-pinnable. The original capture stays untouched as
# evidence.
REPINS = json.loads((BASELINE.parent/'content-repins.json').read_text(encoding='utf-8'))
REPINNABLE = ('frame_sha256', 'body_sha256')
GEOMETRY_REPINNABLE = ('actor_trace_sha256', 'successful_moves')
GEOMETRY_ZONES = frozenset({'sodium-tin-halo'})  # #318: the Row keeps its trace and moves.


def repinnable(case: str, entry: dict[str, Any]) -> tuple[str, ...]:
    zone = next(c['zone'] for c in CASES if f"{c['zone']}-{c['mode']}" == case)
    geometry = entry.get('geometry') == 'S25c' and zone in GEOMETRY_ZONES
    return REPINNABLE + (GEOMETRY_REPINNABLE if geometry else ())


def test_content_repins_carry_only_frame_and_body_with_a_reason() -> None:
    known = {f"{c['zone']}-{c['mode']}" for c in CASES}
    for case, entry in REPINS.items():
        assert case in known, case
        assert entry.get('reason') and isinstance(entry.get('pr'), int), case
        assert entry.get('geometry') in (None, 'S25c'), case
        if 'geometry' in entry:
            zone = next(c['zone'] for c in CASES if f"{c['zone']}-{c['mode']}" == case)
            assert zone in GEOMETRY_ZONES, case  # The flag only where it is allowed.
        assert set(entry) - {'reason', 'pr', 'geometry'} <= set(repinnable(case, entry)), (case, sorted(entry))
        assert 'inputs' not in entry, case
        assert set(entry) & set(REPINNABLE), case


def test_geometry_keys_need_the_flag_and_an_allowed_zone() -> None:
    case = next(f"{c['zone']}-{c['mode']}" for c in CASES if c['zone'] == 'sodium-row')
    halo = next(f"{c['zone']}-{c['mode']}" for c in CASES if c['zone'] == 'sodium-tin-halo')
    trace = {'actor_trace_sha256': '0'*64, 'body_sha256': '0'*64}
    assert 'actor_trace_sha256' not in repinnable(halo, trace)                         # No flag.
    assert 'actor_trace_sha256' not in repinnable(case, {**trace, 'geometry': 'S25c'})  # Not allowlisted.
    assert set(GEOMETRY_REPINNABLE) <= set(repinnable(halo, {**trace, 'geometry': 'S25c'}))
    assert 'inputs' not in repinnable(halo, {**trace, 'geometry': 'S25c'})


# Owner-commissioned experiment. The branch has no PR and cannot change
# the published history or even an already repinned actor trace. Only
# the precisely identified view fields below may differ from that history.
STREET_VIEWS = json.loads((BASELINE.parents[3]/'experiment/street-views.json').read_text(encoding='utf-8'))


def test_street_changes_are_view_only_and_explained_for_every_map() -> None:
    assert set(STREET_VIEWS) == {case['zone'] for case in CASES}
    for zone, entry in STREET_VIEWS.items():
        assert set(entry) == {'reason', 'idle', 'walk'}
        assert entry['reason'], zone
        for mode in ('idle', 'walk'):
            changes = entry[mode]
            assert changes and set(changes) <= set(REPINNABLE), (zone, mode)
            assert all(len(value) == 64 for value in changes.values())


@pytest.mark.parametrize('before', CASES, ids=[f"{c['zone']}-{c['mode']}" for c in CASES])
def test_pre_s43_encoded_frames_bodies_and_actor_traces(before: dict[str, Any]) -> None:
    after = execute(before['zone'], before['mode'], before['ticks'], observed=False)
    case = f"{before['zone']}-{before['mode']}"
    repin = REPINS.get(case, {})
    allowed = repinnable(case, repin)
    for key in ('frame_sha256', 'body_sha256', 'actor_trace_sha256', 'inputs', 'successful_moves'):
        expected = repin[key] if key in allowed and key in repin else before[key]
        if key in REPINNABLE:
            expected = STREET_VIEWS[before['zone']][before['mode']].get(key, expected)
        assert after[key] == expected, (before['zone'], before['mode'], key)
