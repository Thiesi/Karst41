"""A timed commission. Print only the public route and this worker's terms."""

from collections import Counter
from typing import TYPE_CHECKING, Callable

from karst41.content.schema import ContractTemplate, StageTarget
from karst41.server.contracts import crew_paper
from karst41.server.contracts.engine import (
    ACTIVE_GENERATED, GENERATED_SECONDS, Offer, Participant, draw_targets,
)

if TYPE_CHECKING:
    from karst41.server.contract_engine import Contracts, Proposal


def itinerary(job: ContractTemplate, offer: Offer, size: int,
              place: Callable[[StageTarget], str]) -> list[str]:
    """The actual draw, in stage order. Only static names from the card.
    Repeated units at the same stop need a count. Distinct stops need a
    line apiece, even when they happen to have identical display names.
    """
    lines = []
    for progress in draw_targets(job, offer, size):
        stage = progress.stage
        action = {
            'carried': 'Take', 'delivered': 'Deliver', 'entered': 'Enter',
            'planted': 'Mark', 'recorded': 'Read', 'arrived': 'Meet',
            'defeated': 'Disable' if stage.resolution == 'subdue' else 'Destroy',
        }.get(stage.completion, stage.label or stage.verb)
        for target, units in Counter(progress.targets).items():
            count = f'{units} x ' if units > 1 else ''
            lines.append(f'{action}   {count}{place(target)}')
        if stage.destination:
            lines.append('To   '+place(stage.destination))
    return lines


def closed(owner: 'Contracts', reader: Participant, offer: Offer) -> str:
    """Explain a closed posting without using another worker's history."""
    engine = owner.state.engine
    if offer.until is not None and owner.now() >= offer.until:
        return 'The board has changed. Choose a fresh slip.'
    if engine.claim_key(reader.identity, offer.id) in engine.claims:
        return 'Paid on this slip. See Done while it stays on file.'
    for job in engine.instances.values():
        if job.offer == offer.id and job.state != 'turned_in' and reader.player in {p.player for p in job.roster}:
            return ('You already signed. R on your withdrawn copy resumes it.'
                    if reader.player in job.withdrawn else 'You already signed. See your copy in Jobs.')
    if engine.active_count(reader.player) >= ACTIVE_GENERATED:
        return f'All {ACTIVE_GENERATED} slots full. Finish or withdraw from a job first.'
    return ''


def period() -> str:
    return f'No fee. Turn in within {GENERATED_SECONDS // 60} min of starting.'


def terms(owner: 'Contracts', pid: str, proposal: 'Proposal', job: ContractTemplate,
          route: list[str], wage: str, signing: bool) -> list[str]:
    """The same stops on every copy. The rate is personal."""
    if len(proposal.roster) == 1:
        return [*job.pitch, *route, 'Solo. '+period(), job.consequence, 'Your reward: '+wage]
    people = {p: owner.game.players[p].name for p in proposal.roster}
    waiting = [name for p, name in people.items() if p not in proposal.consent]
    crew = ['Crew: '+', '.join(people.values()),
            'Waiting for '+', '.join(waiting)+'.' if waiting else 'All signed.']
    if not signing:
        crew.append(('S starts once all sign.' if proposal.creator == pid
                     else people[proposal.creator]+' starts once all sign.'))
    front = ['Your rate: '+wage, crew_paper.earn()]
    back = [*crew, period()+' No late joins.', job.consequence]
    if signing:
        return [*route, *back, *reversed(front)]
    return [*job.pitch, *route, *front, *back]
