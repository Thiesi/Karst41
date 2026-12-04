"""#316: the quiet read's time T is a promise the scheduler keeps.

The technical lead's design (7386729584) and ruling 7403195707 item 4: T
is computed from the event engine's own functions, and no newly committed
plan starts before the T read just before its commit (forced plans
excluded). With nothing schedulable, T is the next roll plus 60 minutes.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.server.events import Scheduler
from karst41.server.rules.events import ADVANCE_SECONDS, ROLL_SECONDS
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
EPOCH = 1_800_000_000.0  # Any fixed UTC second; the scheduler reads no clock.
HOURS = 36
SEEDS = 60


@pytest.fixture(scope='module')
def city():
    content = load_content(ROOT/'src/karst41/content')
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    game = HeadlessServer(content, character_state={})
    return content, game.core.events.eligible


def test_no_rolled_plan_starts_before_the_quiet_read_taken_just_before_its_commit(city):
    content, eligible = city
    weights = {template.id: template.weight for template in content.events.values()}
    commits = exact = 0
    for seed in range(SEEDS):
        scheduler = Scheduler(f'quiet-{seed}', content.events, content.routes, {})
        now = EPOCH + seed*397  # Each seed starts at another point in the roll cycle.
        for _ in range(HOURS*60):
            slot = int(now // ROLL_SECONDS)
            if scheduler.last_roll is None or slot > scheduler.last_roll:  # This tick rolls.
                promised = scheduler.quiet_until(now, eligible)
                scheduler.advance(now, eligible)
                plan = scheduler.roll(now, eligible, weights)
                if plan is not None:
                    commits += 1
                    assert plan.starts_at >= promised, (seed, now, plan.template, plan.starts_at, promised)
                    exact += plan.starts_at == promised
            else:
                scheduler.advance(now, eligible)
            now += 60
    # Not vacuous: plans were committed, and T is sometimes met exactly.
    assert commits > SEEDS and exact > 0, (commits, exact)


def test_the_quiet_read_counts_a_running_plan_and_the_cooldown_after_it(city):
    """Ruling 7403195707 item 2: an active-only plan gives the quiet read, and T accounts for it."""
    content, eligible = city
    only = {'choir-surge': content.events['choir-surge']}  # One template, so the cooldown decides.
    scheduler = Scheduler('quiet-active', only, content.routes, {})
    now = EPOCH - EPOCH % ROLL_SECONDS
    plan = scheduler.roll(now, eligible, {'choir-surge': 1})
    assert plan is not None
    scheduler.advance(plan.starts_at, eligible)
    assert plan.state == 'active'
    cooled = plan.ends_at + only['choir-surge'].cooldown_seconds
    next_slot = -(-cooled // ROLL_SECONDS) * ROLL_SECONDS
    assert scheduler.quiet_until(plan.starts_at, eligible) == next_slot + ADVANCE_SECONDS


def test_with_nothing_schedulable_the_quiet_read_is_the_next_roll_plus_the_advance(city):
    content, _ = city
    scheduler = Scheduler('quiet-none', content.events, content.routes, {})
    now = EPOCH + 7
    assert scheduler.quiet_until(now, lambda template, where: False) == now + ADVANCE_SECONDS
    scheduler.last_roll = int(now // ROLL_SECONDS)  # This slot has rolled already.
    assert scheduler.quiet_until(now, lambda template, where: False) == (
        (scheduler.last_roll + 1) * ROLL_SECONDS + ADVANCE_SECONDS)
