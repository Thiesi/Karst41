"""A6: pair original, cache-only and final validation on pinned data.

Uses local Git objects only. Never executes code from the content input.
Baseline Python comes from merged A5; the snapshot copies JSON/map data.
"""

import argparse
from collections import Counter
from dataclasses import asdict, replace
from hashlib import sha256
import json
from pathlib import Path
import platform
import re
import shutil
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import process_time
from types import ModuleType
from typing import Any, Callable
import io
import tokenize
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT)]

from karst41.content import place_validation
from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.door.present.paint import Paint
from scripts.source_layout import at_revision, revision_argument

Reporter = Callable[[str, str, str], None]
PlaceValidator = Callable[[ContentTree, Reporter], None]

BASE = 'c2f990312d1c6cf88200f56dc4722fe83f9f7321'
INPUT = '3e585c71eebf8c8cd19a591016dfe78a788c5b9b'
# Last shipment before the new palette and maps. A6 compares identical
# inputs across validators. The live shipment gets its own full run.
COMPANIONS = '5e7176d5564f9cbdfee25eb59049b1d580d011fc'
PREFIX = 'src/karst41/content/'
VALIDATION_CPU_SECONDS = 3.0  # Existing S25b TR-8 / test_hub_maps gate.
PINNED_ROW_COMPANIONS = ('zones/sodium-tin-halo.json', 'zones/sodium-tin-halo.map', 'cores/lat-house-lights.json',
                         'cores/lat-tin-halo.json')


def git(*args: str) -> bytes:
    return subprocess.check_output(['git', *(revision_argument(arg, root=ROOT) for arg in args)], cwd=ROOT)


def module(name: str, source: bytes) -> ModuleType:
    # Dataclasses resolve their defining module while trusted Git code loads.
    result = ModuleType(name)
    sys.modules[name] = result
    # Historical evidence: compile trusted old source against the renamed
    # runtime. Only Python identifiers change; strings and raw Git bytes do not.
    tokens = tokenize.tokenize(io.BytesIO(source).readline)
    names = ((token.type, 'karst41' if token.type == tokenize.NAME
              and token.string == 'blacksite' else token.string) for token in tokens)
    exec(compile(tokenize.untokenize(names), name, 'exec'), result.__dict__)
    return result


def validator(name: str, source: bytes, paint: type[Paint]) -> tuple[PlaceValidator, dict[str, int]]:
    result = module(name, source)
    counts = {'palette_conversions': 0, 'paints': 0}

    def convert(value: Any) -> dict[str, Any]:
        counts['palette_conversions'] += 1
        return asdict(value)

    def construct(palette: Any) -> Any:
        counts['paints'] += 1
        return paint(palette)

    result.asdict, result.Paint = convert, construct
    return result.validate_places, counts


def measure(tree: ContentTree, function: PlaceValidator, counts: dict[str, int],
            repeats: int) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    original = place_validation.validate_places
    samples, operations, expected = [], [], None
    try:
        place_validation.validate_places = function
        for _ in range(repeats):
            for key in counts:
                counts[key] = 0
            start = process_time()
            problems = validate(tree)
            samples.append(process_time() - start)
            messages = [asdict(problem) for problem in problems]
            if expected is not None and messages != expected:
                raise ValueError('diagnostics changed between identical validations')
            expected = messages
            operations.append(dict(counts))
    finally:
        place_validation.validate_places = original
    digest = sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest()
    if any(item != operations[0] for item in operations):
        raise ValueError('operation counts changed between identical validations')
    return {'cpu_seconds': samples, 'median_cpu_seconds': median(samples),
            'operations_per_validation': operations[0], 'diagnostics': len(expected),
            'ordered_diagnostics_sha256': digest}, expected


def snapshot(destination: Path, input_ref: str, *, historical: bool = False) -> dict[str, str]:
    if historical:
        # Current signs, leads and controls require the new geometry and
        # palette. Put the original P6b data over its matching companions,
        # never over half of today's city. No source code from the archive.
        data = git('archive', '--format=zip', COMPANIONS+':'+PREFIX.rstrip('/'))
        destination.mkdir()
        with ZipFile(io.BytesIO(data)) as archive:
            for name in archive.namelist():
                if not name.endswith(('.json', '.map', '.md', '.txt')):
                    continue
                path = destination/name
                if not path.resolve().is_relative_to(destination.resolve()):
                    raise ValueError(f'not a content path: {name}')
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.read(name))
    else:
        # The camera and renderer comparisons have their own input refs.
        shutil.copytree(ROOT/PREFIX, destination,
                        ignore=shutil.ignore_patterns('*.py', '__pycache__'))
    prefix = at_revision(input_ref, PREFIX, root=ROOT)
    base_prefix = at_revision(BASE, PREFIX, root=ROOT)
    # Diff subtree objects so the rename itself is never a content change.
    names = {prefix+name for name in git('diff', '--name-only',
             BASE+':'+base_prefix.rstrip('/'), input_ref+':'+prefix.rstrip('/')).decode().splitlines()
             if name.endswith(('.json', '.map'))}
    names.update(str(Path(name).with_suffix('.map')).replace('\\','/')
                 for name in tuple(names) if name.startswith(prefix+'zones/') and name.endswith('.json'))
    if prefix+'zones/sodium-row.json' in names:
        # #318: shipped content now has the demo's Row and Halo (S25c). The
        # pinned Row keeps the pinned files that point into its geometry, so
        # the snapshot stays one consistent input: the Halo it exits into and
        # the cores' hardware on their old tiles. No pinned file changes.
        names.update(prefix+name for name in PINNED_ROW_COMPANIONS)
    hashes = {}
    for name in sorted(names):
        data = git('show', f'{input_ref}:{name}')
        target = destination/Path(name).relative_to(prefix)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        hashes[name] = sha256(data).hexdigest()
    return hashes


def bind_pinned_crowd(tree: ContentTree) -> list[dict[str, str]]:
    """Supply S42's required link without altering pinned geometry/files."""
    zone = tree.zones.get('sodium-row')
    if zone is None:
        return []
    covered = next((sp for sp in zone.meta.spawners if sp.id == 'plainclothes-warden'
                    and sp.npc == 'npc-plainclothes-warden'), None)
    if covered is None or covered.poses_as is not None:
        return []
    if not any(sp.id == 'sodium-regular' and sp.npc == 'npc-sodium-regular' for sp in zone.meta.spawners):
        raise ValueError('pinned Row has no declared Sodium regular counterpart')
    tree.zones[zone.id] = replace(zone, meta=replace(zone.meta, spawners=tuple(
        replace(sp, poses_as='sodium-regular') if sp.id == covered.id else sp
        for sp in zone.meta.spawners)))
    return [{'zone': zone.id, 'spawner': covered.id, 'field': 'poses_as',
             'value': 'sodium-regular', 'reason': 'S42 required crowd binding; pinned files unchanged'}]


def bind_record_text(tree: ContentTree, shipped: ContentTree) -> list[dict[str, str]]:
    """Fit the three old decant lines to the current 42-cell schema."""
    script = tree.scripts['wake-opening']
    short = {d.archetype: d.text for d in shipped.scripts[script.id].details}
    roles = ('ghost', 'cantor', 'operator')
    tree.scripts[script.id] = replace(script, details=tuple(
        replace(d, text=short[d.archetype]) if d.archetype in roles else d
        for d in script.details))
    return [{'script': script.id, 'field': 'details.'+role, 'value': short[role],
             'reason': '42-cell record line from this shipment; pinned files unchanged'}
            for role in roles]


def run(input_ref: str, repeats: int) -> dict[str, Any]:
    if not re.fullmatch('[0-9a-f]{40}', input_ref) or repeats < 1:
        raise ValueError('input-ref must be a full Git id; repeats must be positive')
    paint_path = 'src/karst41/door/present/paint.py'
    validation_path = PREFIX+'place_validation.py'
    before_paint = module('_a6_before_paint', git('show', f'{BASE}:{paint_path}')).Paint
    old_source = git('show', f'{BASE}:{validation_path}')
    new_source = (ROOT/validation_path).read_bytes()
    phases = [('before', *validator('_a6_before_validation', old_source, before_paint)),
              ('cache_only', *validator('_a6_cache_validation', new_source, before_paint)),
              ('after', *validator('_a6_after_validation', new_source, Paint))]
    report = {'head': git('rev-parse', 'HEAD').decode().strip(),
              'baseline': BASE, 'input_ref': input_ref, 'python': platform.python_version(),
              'platform': platform.platform(), 'boundary': 'full validate(tree), CPU only; load/I/O excluded',
              'source_sha256': {path:sha256((ROOT/path).read_bytes()).hexdigest()
                                for path in (paint_path, validation_path)}, 'cases': []}
    with TemporaryDirectory(prefix='karst41-a6-') as temporary:
        content = Path(temporary)/'p6b'
        report['p6b_companion_ref'] = COMPANIONS
        report['input_files_sha256'] = snapshot(content, input_ref, historical=True)
        shipped = load_content(ROOT/PREFIX)
        trees = [('shipped', shipped),
                 ('prior_shipment_plus_p6b', load_content(content)),
                 ('p6b_plus_light_fixture', load_content(content, ROOT/'tests/fixtures/p6'))]
        for label, tree in trees:
            adaptations = [] if tree is shipped else bind_pinned_crowd(tree) + bind_record_text(tree, shipped)
            result, diagnostics = {'case': label, 'schema_adaptations': adaptations}, {}
            for name, function, counts in phases:
                result[name], diagnostics[name] = measure(tree, function, counts, repeats)
                print(json.dumps({'case': label, 'phase': name,
                                  'median_cpu_seconds': result[name]['median_cpu_seconds']}), flush=True)
            if diagnostics['before'] != diagnostics['cache_only']:
                raise ValueError(f'{label}: caching changed diagnostics or their order')
            before = Counter(json.dumps(item, sort_keys=True) for item in diagnostics['before'])
            after = Counter(json.dumps(item, sort_keys=True) for item in diagnostics['after'])
            removed = before - after
            if after - before or any('structure/things contrast fails against theme ground' not in item
                                     for item in removed):
                raise ValueError(f'{label}: unexpected sign-policy diagnostic change')
            if diagnostics['after'] or max(result['after']['cpu_seconds']) >= VALIDATION_CPU_SECONDS:
                raise ValueError(f'{label}: {len(diagnostics["after"])} final errors; '
                                 f'max CPU {max(result["after"]["cpu_seconds"]):.3f}s fails S25 gate')
            result.update(cache_diagnostics_identical_in_order=True,
                          sign_floor_diagnostics_removed=sum(removed.values()))
            report['cases'].append(result)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-ref', default=INPUT)
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError('preserve existing evidence; choose a new output path')
    result = run(args.input_ref, args.repeats)
    args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
