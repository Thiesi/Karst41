"""Personal views of the same sheet. Game §§9.1, 9.4. No private crew history."""

from typing import TYPE_CHECKING

from karst41.content.schema import ContractTemplate
from karst41.server.contracts.engine import Instance
from karst41.server.crews import GUARD_SECONDS, GUARD_TILES

if TYPE_CHECKING:
    from karst41.server.contract_engine import Contracts, Proposal


def earn(job: ContractTemplate | None = None) -> str:
    if job and len(job.stages) == 1:
        step = job.stages[0]
        if (step.target.kind == 'core_room' and step.completion == 'entered'
                and step.quantity == 1 and not step.target_pool):
            return (f'First into the room earns. To earn too, guard their chair. '
                    f'Stay within {GUARD_TILES} tiles for {GUARD_SECONDS} s before they enter.')
    return f'Do a step or stand guard nearby for {GUARD_SECONDS} s and stay for the step.'


def rate(quoted: str, helper: bool) -> str:
    return ('Helper. No second pay. Your earlier choice stands.' if helper
            else 'Your rate: '+quoted)


def offer(owner: 'Contracts', pid: str, proposal: 'Proposal', job: ContractTemplate,
          quoted: str, helper: bool, stakes: list[str], signing: bool) -> list[str]:
    """The proposer can sign for the crew only after everybody opts in."""
    names = {p: owner.game.players[p].name for p in proposal.roster}
    creator = names[proposal.creator]
    waiting = [name for p, name in names.items() if p not in proposal.consent]
    if signing:
        voice = [job.signing.line]
        status = ['Everyone signed. Y starts the job.']
    else:
        voice = list(job.pitch)
        status = []
        if waiting:
            status.append('Waiting for '+', '.join(waiting)+'.')
        status.append(('You start with S when everyone signs.' if waiting else 'All signed. S to start.')
                      if proposal.creator == pid else creator+' starts the job.')
    terms = ['Crew: '+', '.join(names.values()), ' '.join(status)]
    terms.append('No fee or deadline. No late joins. Nothing spent.')
    work = [] if helper else [earn(job)]
    route = ['Route: '+job.approach_label] if job.approach_label != 'Listed route' else []
    wage = rate(quoted, helper)
    if signing:
        return [*voice, '', *terms, *route, *stakes, *work, wage]
    # The first offer has a second page at 80 columns. Keep this worker's
    # actual rate and how to earn it on the face, ahead of the long terms.
    return [*voice, '', wage, *work, *terms, *route, *stakes]


def turn_in(owner: 'Contracts', iid: str, pid: str, quoted: str) -> list[str]:
    """Disclose only this reader's entitlement. Check again at commit."""
    engine = owner.state.engine
    job = engine.instances[iid]
    due = engine.earners(job, owner.game.deleting)
    names = [owner.game.players[p.player].name if p.player in owner.game.players else 'Departed worker'
             for p in job.roster]
    if not due:
        return ['Crew: '+', '.join(names), 'Nobody earned a wage. Y closes the job without pay.']
    return ['Crew: '+', '.join(names), 'Y hands in the work for everyone. Only contributors get paid.',
            'Your reward: '+quoted if pid in due else 'Nothing on your copy. You get no pay.']


def progress(owner: 'Contracts', job: Instance, pid: str, helper: bool, quoted: str) -> list[str]:
    """What have I actually earned? Never infer credit from proximity."""
    if job.state == 'complete':
        if pid in owner.state.engine.earners(job, owner.game.deleting):
            return ['Your work is in the book.', 'Your reward: '+quoted]
        if helper:
            return [rate(quoted, True)]
        lines = ['No step credited to you. You get no pay.']
        if job.story and owner.content.contracts[job.template].signing:
            lines.append('Once the crew hands it in, ask for the job again.')
        return lines
    if helper:
        return [rate(quoted, True)]
    line = 'Your work is in the book.' if pid in job.contributions else earn(owner.content.contracts[job.template])
    return [rate(quoted, False), line]
