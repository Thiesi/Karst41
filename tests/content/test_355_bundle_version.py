"""#355 P1: `ContentTree.active` is keyed on a version of the bundles mapping.

Every way of adding, replacing or removing a bundle, or replacing the whole
mapping, must be seen by the very next `active` call. test_277_focus covers
add, replace, pop and whole-mapping replacement against the pre-cache answer;
this covers the remaining dict paths, copies and the version itself.
"""

from __future__ import annotations

import pickle
from copy import copy, deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, VersionedDict, load_content
from karst41.content.schema import Bundle

ROOT = Path(__file__).parents[2]


@pytest.fixture(scope='module')
def content() -> ContentTree:
    return load_content(ROOT/'src/karst41/content')


def reference(tree: ContentTree, kind: str, record_id: str) -> bool:
    """`ContentTree.active` before #277 D4, verbatim."""
    return not any(bundle.status != 'active' and record_id in bundle.members.get(kind, ())
                   for bundle in tree.bundles.values())


def hidden(rid: str) -> Bundle:
    return Bundle('p1-authoring', 'authoring', {'contracts': (rid,)})


def test_bundles_is_always_versioned(content: ContentTree) -> None:
    tree = deepcopy(content)
    assert isinstance(content.bundles, VersionedDict) and isinstance(tree.bundles, VersionedDict)
    tree.bundles = {'p1-authoring': hidden('x')}  # A plain dict assigned whole is wrapped.
    assert isinstance(tree.bundles, VersionedDict)
    assert ContentTree(root=ROOT, local=None).bundles == {}
    assert isinstance(ContentTree(root=ROOT, local=None).bundles, VersionedDict)


def test_a_replaced_bundle_is_seen_by_the_next_active_call(content: ContentTree) -> None:
    tree = deepcopy(content)
    rid = next(iter(tree.contracts))
    tree.bundles['p1-authoring'] = hidden(rid)
    assert not tree.active('contracts', rid)
    tree.bundles['p1-authoring'] = replace(tree.bundles['p1-authoring'], status='active')
    assert tree.active('contracts', rid)  # The very next call, with no other change in between.
    tree.bundles['p1-authoring'] = replace(tree.bundles['p1-authoring'], status='authoring')
    assert not tree.active('contracts', rid)


@pytest.mark.parametrize('change', ['del', 'pop', 'pop_default', 'popitem', 'clear', 'setdefault', 'update',
                                    'update_kwargs', 'ior', 'assign_dict', 'assign_versioned'])
def test_every_dict_change_reaches_active(content: ContentTree, change: str) -> None:
    tree = deepcopy(content)
    rid = next(iter(tree.contracts))
    pairs = [('contracts', rid)] + [(kind, member) for bundle in tree.bundles.values()
                                    for kind, members in bundle.members.items() for member in members[:3]]
    if change in ('setdefault', 'update', 'update_kwargs', 'ior'):
        assert tree.active('contracts', rid)
        before = tree.bundles.version
        if change == 'setdefault':
            tree.bundles.setdefault('p1-authoring', hidden(rid))
        elif change == 'update':
            tree.bundles.update({'p1-authoring': hidden(rid)})
        elif change == 'update_kwargs':
            tree.bundles.update(**{'p1-authoring': hidden(rid)})
        else:
            tree.bundles |= {'p1-authoring': hidden(rid)}
        assert tree.bundles.version != before
        assert not tree.active('contracts', rid)
    else:
        tree.bundles['p1-authoring'] = hidden(rid)
        assert not tree.active('contracts', rid)
        if change == 'del':
            del tree.bundles['p1-authoring']
        elif change == 'pop':
            tree.bundles.pop('p1-authoring')
        elif change == 'pop_default':
            tree.bundles.pop('p1-authoring', None)
        elif change == 'popitem':
            assert tree.bundles.popitem()[0] == 'p1-authoring'  # The last one added.
        elif change == 'clear':
            tree.bundles.clear()
        elif change == 'assign_dict':
            tree.bundles = {bid: b for bid, b in tree.bundles.items() if bid != 'p1-authoring'}
        else:
            tree.bundles = VersionedDict((bid, b) for bid, b in tree.bundles.items() if bid != 'p1-authoring')
        assert tree.active('contracts', rid)
    assert [tree.active(*pair) for pair in pairs] == [reference(tree, *pair) for pair in pairs]


def test_a_new_mapping_with_the_same_version_is_not_mistaken_for_the_old(content: ContentTree) -> None:
    tree = deepcopy(content)
    rid = next(iter(tree.contracts))
    tree.bundles = VersionedDict({'p1-authoring': hidden(rid)})
    assert not tree.active('contracts', rid)
    replacement = VersionedDict({'p1-authoring': replace(hidden(rid), status='active')})
    replacement.version = tree.bundles.version  # Same version number, different mapping.
    tree.bundles = replacement
    assert tree.active('contracts', rid)


@pytest.mark.parametrize('duplicate', ['deepcopy', 'copy', 'pickle'])
def test_copies_answer_for_themselves(content: ContentTree, duplicate: str) -> None:
    tree = deepcopy(content)
    rid = next(iter(tree.contracts))
    assert tree.active('contracts', rid)  # The cache is warm before the copy.
    other = {'deepcopy': deepcopy, 'copy': copy, 'pickle': lambda t: pickle.loads(pickle.dumps(t))}[duplicate](tree)
    if duplicate == 'copy':  # A shallow copy shares the mapping, so a change shows in both.
        other.bundles['p1-authoring'] = hidden(rid)
        assert not other.active('contracts', rid) and not tree.active('contracts', rid)
        return
    assert isinstance(other.bundles, VersionedDict)
    other.bundles['p1-authoring'] = hidden(rid)
    assert not other.active('contracts', rid)
    assert tree.active('contracts', rid)  # The original kept its own answer.
