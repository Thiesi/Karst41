"""Pure talker selection and bark scheduling (game 13.4, entities 1.11).

The adapter supplies committed facts, a zone RNG and ticks. Selecting a
line neither changes the player nor grants an offered action.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from random import Random
from typing import Any

from karst41.content.schema import FORECAST_LINES, Bark, DialogueLine, DialogueNode, Offer
from karst41.server.clock import TICK_HZ
from karst41.server.rules.character import UNREAD, signatory

BARK_RADIUS = 6  # Game 13.4: nearby audience, measured by the adapter.
DEFAULT_BARK_SECONDS = 90  # Game 13.4; content can specify its own interval.
OPPOSING_SKIP = .7  # Game 13.4: balances one and two.
EXTREME_OPPOSING_SKIP = .9  # Game 13.4: balance three.

Talker = DialogueNode


@dataclass(frozen=True)
class Facts:
    """One viewer's committed state, with no unpublished world proposals."""

    grade: int = 1
    archetype: str = 'hardline'
    faction: str | None = None
    standing: Mapping[str, int] = field(default_factory=dict)
    legal: bool = False
    marked: bool = False
    enemy: bool = False
    balance: int = 0
    met: frozenset[str] = frozenset()
    items: frozenset[str] = frozenset()
    contracts: Mapping[str, int] = field(default_factory=dict)
    completed: frozenset[str] = frozenset()
    awaiting_pay: frozenset[str] = frozenset()
    copies: frozenset[str] = frozenset()
    inscriptions: Mapping[str, str] = field(default_factory=dict)
    told: Mapping[str, Collection[str]] = field(default_factory=dict)
    evidence: frozenset[str] = frozenset()
    receipts: frozenset[str] = frozenset()
    services: Mapping[str, str] = field(default_factory=dict)
    season_stage: str = 'open'
    chronicle: Mapping[int, str] = field(default_factory=dict)
    events: frozenset[str] = frozenset()
    visits: Mapping[str, int] = field(default_factory=dict)
    """Talk-page opens per counting talker (S48c3c-2), saturated at its cap."""
    core_runs: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    """#350 4e: the caller's latest run of each core, as saved: at, traced, took, said.
    `core_ran CORE` (#316 batch 3a) is true while it holds an entry for CORE."""
    got_forecast: bool = False
    """#369: bought or lifted the city forecast at least once (`progress['forecast_got']`)."""
    recent_runs: Mapping[str, float] = field(default_factory=dict)
    """#350 4e: core -> when anyone's latest run of it ended, only within the recent window."""
    hurt: bool = False
    reprinted: bool = False
    shipped: bool = False
    card: str = ""
    plate: str = ""
    """Committed words the caller can see on a local sign, with no identity."""
    heard_runs: Mapping[str, float] = field(default_factory=dict)
    """#350 4e: core -> the end time of the run whose "anyone" line this caller heard."""
    no_share: frozenset[str] = frozenset()
    orders: Mapping[str, str] = field(default_factory=dict)
    """Giver's copy behind a stage greeting. Server only, never on a page."""


def visit_cap(talker: Talker) -> int:
    """The largest N a talker's lines use in `visits_below`; 0 means it does not count."""
    return max((int(text.split()[1]) for line in talker.lines for text in line.when
                if text.split()[:1] == ['visits_below']), default=0)


def condition(text: str, talker: Talker | None, facts: Facts) -> bool:
    """Evaluate the validated closed condition set from entities 1.11.

    `talker` is None for a terminal note (#316 step 5); validation keeps the
    talker's own conditions (`schema.TALKER_CONDITIONS`) off notes.
    """
    name, *args = text.split()
    if name == 'first_meeting':
        return talker.id not in facts.met
    if name in ('met', 'not_met'):
        return (args[0] in facts.met) == (name == 'met')
    if name in ('grade_below', 'grade_at_least'):
        return facts.grade < int(args[0]) if name == 'grade_below' else facts.grade >= int(args[0])
    if name == 'hurt':
        return facts.hurt
    if name == 'shipped':
        return facts.shipped
    if name == 'sign_reads':
        return facts.plate == args[0].replace('_', ' ')
    if name == 'card':
        return facts.card == args[0]
    if name == 'reprinted':
        return facts.reprinted
    if name in ('unnamed', 'named'):
        # Before the record is read. A named caller can still be a
        # Wake for the full ninety days of the lease (bible 8.1).
        return (facts.archetype == UNREAD) == (name == 'unnamed')
    if name == 'is_wake':
        return not facts.legal
    if name in ('standing_below', 'standing_at_least'):
        value = facts.standing.get(args[0], 0)
        return value < int(args[1]) if name == 'standing_below' else value >= int(args[1])
    if name in ('member_of', 'not_member_of'):
        return facts.faction == args[0] if name == 'member_of' else facts.faction != args[0]
    if name == 'enemy_of_me':
        return facts.enemy
    if name in ('marked', 'not_marked'):
        return facts.marked if name == 'marked' else not facts.marked
    if name == 'has_contract':
        return args[0] in facts.contracts
    if name == 'contract_stage':
        return facts.contracts.get(args[0]) == int(args[1])
    if name == 'completed_contract':
        return args[0] in facts.completed
    if name == 'finished_contract':
        return args[0] in facts.awaiting_pay or args[0] in facts.completed
    if name == 'no_share':
        return args[0] in facts.no_share
    if name == 'copied':
        return f'copy:{args[0]}:{args[1]}' in facts.copies
    if name in ('told', 'not_told'):
        return (args[1] in facts.told.get(args[0], ())) == (name == 'told')
    if name == 'wrote':
        return args[0] in facts.completed and facts.inscriptions.get(args[0]) == args[1]
    if name == 'has_item':
        return args[0] in facts.items
    if name == 'season_stage':
        return facts.season_stage == args[0]
    if name == 'chronicle_choice':
        return facts.chronicle.get(int(args[0])) == args[1]
    if name == 'event_active':
        return args[0] in facts.events
    if name == 'archetype':
        return facts.archetype == args[0]
    if name == 'balance':
        return args[0] == ('CUST' if facts.balance < 0 else 'TEN' if facts.balance > 0 else 'EVEN')
    if name == 'has_evidence':
        return args[0] in facts.evidence
    if name == 'receipt':
        return args[0] in facts.receipts
    if name == 'service_state':
        return facts.services.get(args[0]) == args[1]
    if name in ('legal', 'not_legal'):
        return facts.legal if name == 'legal' else not facts.legal
    if name in ('signatory', 'not_signatory'):  # Grade 5 or personhood: renting and joining.
        held = signatory(facts.grade, 'legal' if facts.legal else None)
        return held if name == 'signatory' else not held
    if name == 'visits_below':
        return facts.visits.get(talker.id, 0) < int(args[0])
    if name == 'core_ran':  # #316 batch 3a: any saved run of that core, by this caller.
        return args[0] in facts.core_runs
    if name == 'core_traced':  # #350 4e: their trace reached 100 in that run, not yet told.
        run = facts.core_runs.get(args[0]) or {}
        return bool(run.get('traced')) and not run.get('said')
    if name == 'got_forecast':
        return facts.got_forecast
    if name == 'core_took':
        took = (facts.core_runs.get(args[0]) or {}).get('took')
        return took is not None and (not took if args[1] == 'nothing' else args[1] in took)
    if name == 'core_run_recent':
        at = facts.recent_runs.get(args[0])
        own = facts.core_runs.get(args[0]) or {}
        # Once per caller per run, and never after that caller's own known line (TL ruling 2).
        return (at is not None and facts.heard_runs.get(args[0]) != at
                and not (own.get('said') and own.get('at') == at))
    raise ValueError(f'Unknown dialogue condition: {name}')


def matches(conditions: tuple[str, ...], talker: Talker | None, facts: Facts) -> bool:
    return all(condition(text, talker, facts) for text in conditions)


def evaluate(talker: Talker, facts: Facts, rng: Random) -> DialogueLine:
    """First eligible line, with optional opposing voice weighting only."""
    answers = {offer.ref for offer in talker.offers if offer.kind in ('ask', 'tell')}
    if any(offer.kind == 'forecast' for offer in talker.offers):
        answers |= set(FORECAST_LINES)  # #316: her sale lines answer the offer only.
    for line in talker.lines:
        if line.id in answers or not matches(line.when, talker, facts):
            continue
        opposing = (line.tag == 'CUST' and facts.balance > 0
                    or line.tag == 'TEN' and facts.balance < 0)
        if opposing and not line.required:
            skip = EXTREME_OPPOSING_SKIP if abs(facts.balance) >= 3 else OPPOSING_SKIP
            if rng.random() < skip:
                continue
        return line
    raise ValueError(f'Talker {talker.id} has no eligible fallback line')


def page_line(talker: Talker, facts: Facts) -> DialogueLine | None:
    """#316 batch 3b: the line a talker's page would show, without chance.

    `evaluate` without its opposing-voice skip, so NEARBY's speech mark
    never flickers on a coin toss. The mark asks whether this line's words
    were heard (terminal UI 2.4 item 5: "a line you haven't heard from them
    yet").
    """
    answers = {offer.ref for offer in talker.offers if offer.kind in ('ask', 'tell')}
    if any(offer.kind == 'forecast' for offer in talker.offers):
        answers |= set(FORECAST_LINES)
    return next((line for line in talker.lines
                 if line.id not in answers and matches(line.when, talker, facts)), None)


def news(talker: Talker, facts: Facts, heard: Collection[str]) -> bool:
    """#316 batch 3b (owner, #376 7443972124): would the page show words not yet heard?

    `heard` is the talker's heard texts, template text before substitution,
    so twin lines with the same words count as heard together.
    """
    now = page_line(talker, facts)
    return now is not None and now.text not in heard


def runs_used(line: DialogueLine) -> tuple[tuple[str, str], ...]:
    """#350 4e: what showing `line` uses up, as (kind, core) pairs.

    "said" for a known line (`core_traced`), "heard" for the anyone line
    (`core_run_recent`); the adapter writes them with the open.
    """
    used = []
    for text in line.when:
        name, *args = text.split()
        if name in ('core_traced', 'core_run_recent'):
            used.append(('said' if name == 'core_traced' else 'heard', args[0]))
    return tuple(used)


def eligible_offers(talker: Talker, facts: Facts, topic: str = "") -> tuple[Offer, ...]:
    return tuple(offer for offer in talker.offers if offer.follow == topic and matches(offer.when, talker, facts))


@dataclass
class BarkScheduler:
    """Per-talker deadlines; ticking or inspecting alone never emits text."""

    next_due: dict[str, int] = field(default_factory=dict)
    recent: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def heard(self, talker: Talker, bark: Bark) -> None:
        """Remember a public line once for this pool of speakers. A burst
        of unheard choices must not displace the line people actually heard.
        """
        if len(talker.barks) > 1:
            previous = self.recent.get(talker.id, ())
            self.recent[talker.id] = (bark.text, *previous[:1])


    def choose(self, talker: Talker, tick: int, rng: Random, *,
               nearby: bool, interacting: bool, key: str | None = None) -> Bark | None:
        """`key` names the speaker (P8: one NPC instance); it defaults to the talker."""
        key = key or talker.id
        if (not nearby or interacting or not talker.barks
                or tick < self.next_due.get(key, 0)):
            return None
        pool = talker.barks
        recent = self.recent.get(talker.id)
        if recent and all(b.weight == pool[0].weight for b in pool):
            # One choice for everyone in earshot. Leave deliberate biases
            # alone. An equally likely chorus can take turns.
            other = tuple(b for b in pool if b.text not in recent)
            pool = other or tuple(b for b in pool if b.text != recent[0]) or pool
        bark = rng.choices(pool, weights=[b.weight for b in pool], k=1)[0]
        self.next_due[key] = tick+bark.min_interval_seconds*TICK_HZ
        return bark
