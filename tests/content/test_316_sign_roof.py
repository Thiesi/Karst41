"""#316 batch item 1 (technical lead 7389106461, ruling (b) 7417141531).

The presentation renderer draws a wall as roof (a blank) when no 4-neighbour
carries a disclosed non-wall class. The step 5 NOT YET tag at (92,1) lost its
Y that way: (96,1) is over the Old Works shutter, which the sodium-row chart
shows as bare ground, so the validator's passable-neighbour rule let through
a letter the renderer could not draw (presentation lead 7389085867).

Public letters now need a public neighbour the chart shows by its own class.
Letters outside the public region keep the passable non-wall rule.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content import schema as s
from karst41.content.loader import load_content
from karst41.content.place_validation import validate_places

ROOT = Path(__file__).parents[2]
ROOF = 'cannot draw as roof'


@pytest.fixture
def tree():
    return load_content(ROOT/'src/karst41/content')


def problems(tree) -> list[str]:
    errors: list[str] = []
    validate_places(tree, lambda kind, rid, message: errors.append(f'{rid}: {message}'))
    return errors


def with_sign(tree, zone: str, at: tuple[int, int], text: str = 'NOT YET'):
    look = tree.looks[zone]
    signs = tuple(sign for sign in look.signs if sign.text != text) + (s.LookSign(at, text, 'thing_sign_street'),)
    tree.looks[zone] = replace(look, signs=signs)


def test_every_shipped_sign_passes(tree):
    assert not [error for error in problems(tree) if 'sign' in error], problems(tree)


def test_the_old_not_yet_placement_over_the_shutter_fails(tree):
    with_sign(tree, 'sodium-row', (92, 1))  # Its Y on (96,1), over the shutter at (96,2).
    assert any(ROOF in error for error in problems(tree)), problems(tree)


def test_the_accepted_placement_passes(tree):
    with_sign(tree, 'sodium-row', (89, 1))
    assert not [error for error in problems(tree) if 'sign' in error]


def test_a_letter_whose_only_open_neighbour_is_ground_only_fails(tree):
    """A synthetic case: a fixture object on the floor under NOT YET's N at (89,1)."""
    zone = tree.zones['sodium-row']
    floor = (89, 2)
    assert tree.tiles[zone.tile_at(floor)].passable and floor in {t for r in zone.meta.public for t in r.tiles()}
    stand = s.ObjectSpec('test-316-crate', floor, 'hardware', {'name': 'Crate'})
    tree.zones['sodium-row'] = replace(zone, meta=replace(zone.meta, objects=(*zone.meta.objects, stand)))
    assert any(ROOF in error and 'sodium-row' in error for error in problems(tree)), problems(tree)


def test_a_letter_outside_the_public_region_keeps_the_passable_rule(tree):
    """vatside-wake-hall's RANGE and ISSUE are not public: sight discloses them."""
    zone = tree.zones['vatside-wake-hall']
    public = {t for region in zone.meta.public for t in region.tiles()}
    look = tree.looks['vatside-wake-hall']
    inner = [sign for sign in look.signs if not all((sign.at[0]+i, sign.at[1]) in public for i in range(len(sign.text)))]
    assert {sign.text.strip() for sign in inner} == {'RANGE', 'ISSUE'}
    assert not [error for error in problems(tree) if 'sign' in error]
