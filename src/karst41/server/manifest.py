"""Game §§3.4, 12 (experiment). File as freight at a street checkpoint.

A signed slip only helps at the restricted edge on this particular leg.
No item, general travel permission, accelerated movement or paid job.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from math import ceil
from typing import TYPE_CHECKING

from karst41.content.schema import Exit
from karst41.server.guidance import first_hop
from karst41.server.players import Player
from karst41.server.sessions import Session

INBOUND = "Curfew restricts inbound Core entry. Outward routes and other public shelters remain open."

if TYPE_CHECKING:
    from karst41.server.event_engine import Events


@dataclass(frozen=True)
class Manifest:
    leg: str
    task: str
    source: str
    exit: Exit
    plan: str
    ends: float

    def filed(self, player: Player) -> bool:
        return player.progress.get("freight", {}).get(self.leg) == self.route()

    def route(self) -> dict[str, str]:
        return {"from": self.source, "gate": self.exit.id, "to": self.exit.target_zone}


def waybill(owner: Events, session: Session, exit: Exit, plan: str, ends: float) -> Manifest | None:
    """An appointment to come back later is never a travel credential."""
    player = owner.game.players.get(session.player_id)
    if not player or _heat(player) > owner.now():
        return None
    return _application(owner, session, exit, plan, ends)


def _heat(player: Player) -> float:
    return datetime.fromisoformat(player.warden_heat_until).timestamp() if player.warden_heat_until else 0


def freight_wait(owner: Events, session: Session, exit: Exit, plan: str, ends: float) -> str:
    """On a real refusal, give a shorter wait only if this job would qualify."""
    player = owner.game.players.get(session.player_id)
    avatar = owner.sim.avatars.get(session.user_id)
    if not player or not avatar or avatar.actor.marked:
        return ''
    clears, now = _heat(player), owner.now()
    if not now < clears < ends or (player.marked_until and
                                  datetime.fromisoformat(player.marked_until).timestamp() > now):
        return ''
    if not _application(owner, session, exit, plan, ends):
        return ''
    seconds = ceil(clears - now)
    when = f'{seconds}s' if seconds < 60 else f'{seconds//60}m {seconds%60:02d}s'
    return f'Warden heat. Ask for freight again in {when}.'


def _application(owner: Events, session: Session, exit: Exit, plan: str, ends: float) -> Manifest | None:
    """Reached only on the inbound side of an active entry restriction.

    The caller must be doing the errand, a signed job or its payable
    return, with the direct street crossing on the public route. Figures,
    other people's missions and even the caller's own client supply no facts.
    """
    avatar = owner.sim.avatars.get(session.user_id)
    player = owner.game.players.get(session.player_id)
    if (exit.kind != 'street' or exit.hidden or exit.requirement or exit.relay
            or not avatar or not player or player.legal_at or avatar.actor.zone != avatar.zone
            or avatar.actor.id != player.id or not owner.commerce.ready(session)):
        return None
    content = owner.content
    jobs = owner.core.contracts
    if not jobs:
        return None
    pid = player.id
    paid = jobs.state.engine.completed.get(pid, set())
    previous = player.progress.get('freight', {})
    zone = avatar.zone

    def paper(leg: str, task: str, target: str | None) -> Manifest | None:
        if not target or first_hop(content, zone, target) != exit.target_zone:
            return None
        form = Manifest(leg, task, zone, exit, plan, ends)
        return form if leg not in previous or form.filed(player) else None

    for job, stage in jobs.current_jobs(pid):
        spec = content.contracts.get(job.template)
        if not spec or not spec.signing or not spec.signing.freight or spec.id in paid:
            continue
        lead = spec.leads.get(stage.stage.id) if spec.leads else None
        target = lead.zone if lead else stage.stage.target.zone
        leg = 'return' if target == spec.signing.zone else 'out'
        if form := paper(spec.id + '/' + leg, spec.name, target):
            return form
    for job in jobs.turnin_jobs(pid):
        spec = content.contracts.get(job.template)
        if spec and spec.signing and spec.signing.freight and spec.id not in paid:
            if form := paper(spec.id + '/return', spec.name, spec.signing.zone):
                return form
    script = owner.core.opening.script if owner.core.opening else None
    if script and player.progress.get('errand'):
        for direction in script.errands:
            if direction.zone == zone and direction.target:
                return paper('introduction', 'Vantongeren\'s card', direction.target)
    return None
