"""#316: Vesper's forecast. The read, her sale and the quiet read.

The owner's approval is #316 7386824397, the design 7386460637, 7386729584
and 7386756807, and the presentation lead's calls 7387052125 (accepted in
7387073339). The technical lead's build rulings are 7403195707.

A forecast is one read of the city's schedule:
- **A plan read.** While a plan is committed and hasn't started, the read
  is the soonest such plan in detail: its window, a Surge's defenders. It
  never names a Ring-fall's ring.
- **A quiet read.** Otherwise it is the earliest time any rolled plan can
  start (`Scheduler.quiet_until`).

Both are kept with the caller's forecasts (`progress['event_forecasts']`).
A plan read is kept under its plan id, as a terminal read is. The quiet read
is one record per character, under QUIET, replaced by a newer one.

Bought at her counter or lifted free from her core, it is the same record.
"""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from datetime import datetime, timezone
from math import ceil
from typing import Any

from karst41.content.schema import FORECAST_LINES, Offer
from karst41.server.event_forecasts import remember
from karst41.server.events import Plan
from karst41.server.sessions import Session
from karst41.server.vendors import price

QUIET = 'quiet'
"""The quiet read's key in `event_forecasts` (ruling 7403195707)."""
FORECAST_ASSET = 'committed-event-rumour'
"""Her core's data row whose lift writes the forecast (cores/lat-tin-halo.json)."""
LIST_PRICE = 60
"""Freelance list price, through the normal vendor formula (7386824397)."""
KEPT = 'Kept with your forecasts: '
POINTER = 'Read them at any public terminal: F9, V, then H.'
"""Added once, to a character's first kept forecast (7387052125; the keys corrected in
#369 7408065403: at a public terminal the services menu is F9)."""
GOT = 'forecast_got'
"""#369 (ruling 7408115660): `progress[GOT]` holds the first time this character bought
(`bought`) or lifted (`lifted`) the forecast. Set once per way, never cleared; the
dialogue condition `got_forecast` reads it."""
QUIET_NAME = 'Nothing coming'


def got_forecast(progress: dict[str, Any]) -> bool:
    """The `got_forecast` dialogue fact (ruling 7408115660): bought or lifted at least once.

    Also true for a character who lifted on main before the fact existed: a saved
    core run whose takes hold the forecast (item 4). As a side effect, a lifter
    who later runs her core and takes nothing keeps it, where `core_took` (latest
    run only) did not."""
    return bool(progress.get(GOT)) or any(
        FORECAST_ASSET in (run or {}).get('took', ()) for run in progress.get('core_runs', {}).values())


def soon(seconds: float) -> str:
    """`40 min`, `1 h 5 min`, `2 h`: minutes rounded up, never 0 (7387052125)."""
    minutes = max(1, ceil(seconds/60))
    hours, minutes = divmod(minutes, 60)
    if not hours:
        return f'{minutes} min'
    return f'{hours} h {minutes} min' if minutes else f'{hours} h'


class Forecasts:
    def __init__(self, owner: Any) -> None:
        self.owner = owner

    # --- the read -------------------------------------------------------

    def soonest(self) -> Plan | None:
        """Ruling 7403195707 item 2: only plans that haven't started count."""
        owner = self.owner
        plans = [plan for plan in owner.scheduler.reserved()
                 if plan.state == 'planned' and plan.starts_at > owner.now()
                 and plan.template in owner.content.events]
        return min(plans, key=lambda plan: (plan.starts_at, plan.id)) if plans else None

    def quiet_until(self) -> float:
        return self.owner.scheduler.quiet_until(self.owner.now(), self.owner.eligible)

    def read(self) -> tuple[str, dict[str, Any]]:
        """The forecast as it stands now, as (key, record)."""
        plan = self.soonest()
        if plan is not None:
            return plan.id, {'revision': plan.revision, 'detailed': True,
                             'text': self.owner.text(plan, detailed=True, ring=False)}
        until = self.quiet_until()
        return QUIET, {'kind': QUIET, 'until': until, 'text': self.quiet_text(until)}

    def quiet_text(self, until: float, relative: bool = False) -> str:
        """The approved record line, `Nothing's coming before 21:40 UTC.`, with the
        relative time before the full stop when asked for."""
        clock = datetime.fromtimestamp(until, timezone.utc).strftime('%H:%M UTC')
        later = f' (in {soon(until-self.owner.now())})' if relative and until > self.owner.now() else ''
        return f"Nothing's coming before {clock}{later}."

    def quiet_state(self, record: dict[str, Any]) -> str:
        """`changed` once a plan is committed after the read (rolled or forced),
        `passed` once its time has come with nothing committed, else `quiet`."""
        read_at = record.get('read_at', 0)
        if any(plan.announced_at > read_at for plan in self.owner.scheduler.plans.values()):
            return 'changed'
        return 'passed' if self.owner.now() >= record.get('until', 0) else QUIET

    def shown(self, key: str, record: dict[str, Any]) -> str:
        """A fresh record as the log shows it, with its relative time."""
        if key == QUIET:
            return self.quiet_text(record['until'], relative=True)
        plan = self.owner.scheduler.plans[key]
        return self.owner.text(plan, detailed=True, ring=False, relative=True)

    def current(self, key: str, record: dict[str, Any], held: dict[str, Any] | None) -> bool:
        """Ruling 7403195707 item 3: the caller already holds this read. That means
        the same quiet T, still quiet, or this plan's present revision with
        her detail."""
        if held is None:
            return False
        if key == QUIET:
            return held.get('until') == record['until'] and self.quiet_state(held) == QUIET
        return held.get('revision') == record['revision'] and (
            bool(held.get('detailed')) or held.get('text') == record['text'])

    def got(self, progress: dict[str, Any], way: str) -> None:
        """Marks `progress` as having bought or lifted the forecast, the first time only."""
        progress.setdefault(GOT, {}).setdefault(way, self.owner.now())

    def keep(self, progress: dict[str, Any], key: str, record: dict[str, Any]) -> str:
        """Writes the record into `progress`; returns the log entry for it."""
        first = not progress.get('event_forecasts')
        remember(progress, key, record, self.owner.now())
        return KEPT+self.shown(key, record)+(' '+POINTER if first else '')

    # --- her sale -------------------------------------------------------

    def price(self, session: Session, offer: Offer) -> int:
        player = self.owner.game.players[session.player_id]
        vendor = self.owner.content.vendors[offer.ref]
        return price(LIST_PRICE, 1.0, player.standing.get(vendor.faction or '', 0),
                     player.faction is None, vendor.price_multiplier)

    def sell(self, session: Session, offer: Offer, talker: Any, reply: Callable[[str], None]) -> None:
        """The talk page's Forecast offer. The page stays open, her line replaces
        its line, and the record goes to the log (7387052125)."""
        owner = self.owner
        player = owner.game.players[session.player_id]
        lines = {line.id: line.text for line in talker.lines if line.id in FORECAST_LINES}
        key, record = self.read()
        if self.current(key, record, player.progress.get('event_forecasts', {}).get(key)):
            reply(lines['forecast-held'])
            return
        cost = self.price(session, offer)
        if player.chits_hand < cost:
            raise ValueError(owner.commerce.NOT_ENOUGH_CHITS)
        progress = deepcopy(player.progress)
        entry = self.keep(progress, key, record)
        self.got(progress, 'bought')  # In the sale's own settle: a refused or failed save sets nothing.

        def committed(success: bool) -> None:
            if not success:
                owner.commerce.toast(session, 'The forecast could not be saved. Nothing was charged.')
                return
            reply(lines['forecast-quiet' if key == QUIET else 'forecast-plan'])
            owner.sim.log(session, entry)
        if not owner.commerce.settle(player, {'progress': progress, 'chits_hand': player.chits_hand-cost},
                                     owner.commerce.items, owner.commerce.caches, owner.commerce.serial,
                                     committed):
            raise ValueError('The city is settling another transfer. Try again.')
