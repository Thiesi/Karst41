"""#316 batch 2, item 5 (technical lead 7424706099; #370 ready-time review 7419903563).

`names_place` (door/chrome.py) drops the objective's place when the label
already names it, so a label that mentioned the place only in passing, or
named another zone, would lose the place it needs. No shipped label does.
This test keeps it that way: no stage label and no turn-in text names a
zone other than one its objective can point at. A future label that does
fails here and comes back to review instead of silently dropping a place.
"""

from pathlib import Path
from types import SimpleNamespace

import pytest

from karst41.content.loader import load_content
from karst41.door.chrome import names_place
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]


@pytest.fixture(scope='module')
def owner():
    return HeadlessServer(load_content(ROOT/'src/karst41/content'), character_state={}).core.contracts


def zone_names(owner) -> dict[str, str]:
    return {zid: zone.meta.name for zid, zone in owner.content.zones.items() if zone.meta.name}


def strays(text: str, allowed: set[str], names: dict[str, str]) -> list[str]:
    """Zones `text` names, as `names_place` reads it, that are not `allowed`."""
    return sorted(name for zid, name in names.items() if zid not in allowed and names_place(text, name))


def test_no_stage_label_names_a_zone_its_targets_are_not_in(owner):
    names, seen, problems = zone_names(owner), 0, []
    for cid, job in sorted(owner.content.contracts.items()):
        for stage in job.stages:
            if not stage.label:
                continue
            seen += 1
            allowed = {target.zone for target in (stage.target, *stage.target_pool) if target.zone}
            if found := strays(stage.label, allowed, names):
                problems.append((cid, stage.id, stage.label, found))
    assert seen > 100 and len(names) >= 10  # The scan covers the shipped stages and named zones.
    assert problems == []


def test_no_turn_in_text_names_a_zone_without_its_board(owner):
    names, problems = zone_names(owner), []
    for cid, job in sorted(owner.content.contracts.items()):
        instance = SimpleNamespace(giver=job.giver, story=job.story, service=job.service)
        text = owner.panels.turn_in(instance)
        handlers = owner.turnin_named(instance)
        allowed = {zid for zid, handler, _ in owner.contract_boards() if handler in handlers}
        if found := strays(text, allowed, names):
            problems.append((cid, text, found))
    assert problems == []


def test_the_scan_catches_a_label_that_names_another_zone(owner):
    names = zone_names(owner)
    assert strays('Meet the courier in Clinic Row', {'sodium-row'}, names) == ['Clinic Row']
    assert strays('Bring it back to the Tin Halo', {'sodium-tin-halo'}, names) == []
