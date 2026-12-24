"""#316: Vesper's forecast, and the Tin Halo runner's nudge toward it.

The owner's approvals: the nudge (#316 7386361081) and the forecast slice
(7386824397), designed in 7386460637, 7386729584 and 7386756807. The
presentation lead's calls are 7387052125, accepted in 7387073339. The
technical lead's build rulings are 7403195707:
1. The lift stays once per season per identity, then you buy.
2. Only plans that haven't started count; an active-only plan gives the
   quiet read.
3. The current read is the same T, or the plan's present revision.
4. T comes from the event engine's own functions.
5. `forecast` is a talk-page offer kind.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
HALO = 'lat-tin-halo'
VESPER = 'npc-vendor-sodium-tin-halo-vesper'
RUNNER = 'halo-unmoored-runner'
FORECAST = 'committed-event-rumour'
KEPT = 'Kept with your forecasts: '


@pytest.fixture(scope='module')
def content():
    tree = load_content(ROOT/'src/karst41/content')
    tree.zones = {k: replace(z, meta=replace(z.meta, spawners=tuple(
        s for s in z.meta.spawners if s.npc == VESPER))) for k, z in tree.zones.items()}
    # Her core without its ICE: the lift is under test, not her defences.
    core = tree.cores[HALO]
    tree.cores[HALO] = replace(core, rooms=tuple(replace(room, ice=()) for room in core.rooms))
    return tree


def world(content, names=('Noor',)):
    game = HeadlessServer(deepcopy(content), character_state={})
    callers = []
    for index, name in enumerate(names):
        caller = game.connect({'user_id': index+1, 'handle': name, 'node_name': 'S316'})
        create(game, caller, archetype=0, card='none', name=name)
        game.core.characters.players[caller.session.player_id].progress['wake_combat'] = 'skipped'
        callers.append(caller)
    return game, callers


def player_of(game, caller):
    return game.core.characters.players[caller.session.player_id]


def logged(caller) -> list[str]:
    return [line['text'] for line in caller.session.log_ring]


def lift_forecast(game, caller) -> None:
    """Into Vesper's core from her board, then a real lift of her forecast in room-3."""
    place(game, caller, 'sodium-tin-halo', (10, 14))
    game.step(3)
    act(game, caller, Frame('key', {'k': 'j', 't': 0}))
    game.step(20)
    game.commit_commerce()
    lat = game.core.lattice
    presence = lat.presences[caller.session.player_id]
    presence.sector, presence.cell = 'lat-sodium-row', 'lat-sodium-row-c03'
    lat.encounters.enter(caller.session, HALO, risk=True)
    enc = lat.encounters
    presence.room = 'room-3'
    data = next(d for d in enc.core(presence).graph.room('room-3').data if d.id == FORECAST)
    source = lat.sources.refresh(enc.source(presence, data), data, game.clock.now_tick())
    enc.start_lift(presence, data.id, source.generation)
    for _ in range(100):
        game.step(1)
        game.commit_commerce()
        if not presence.procedure:
            return
    raise AssertionError('the lift never finished')


def open_vesper(game, caller) -> None:
    dialogue = game.core.dialogue
    zone = game.core.world.zones['sodium-tin-halo']
    place(game, caller, zone.id, (34, 12))
    game.step(3)
    game.commit_commerce()
    vesper = next(a for a in zone.actors.values() if a.behaviour.get('template') == VESPER)
    for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
        try:
            place(game, caller, zone.id, (vesper.position[0]+dx, vesper.position[1]+dy))
        except ValueError:
            continue
        if (contact := dialogue.contact(caller.session, vesper.id)) is not None:
            break
    else:
        raise AssertionError('no tile beside Vesper reaches her')
    dialogue.open(caller.session, contact, game.clock.now_tick())
    game.commit_commerce()
    game.step()


def page(game, caller) -> dict:
    return game.core.characters.sim.external_views[caller.session.id][1]


def press(game, caller, key: str) -> None:
    game.core.dialogue.input(caller.session, Frame('key', {'k': key, 't': 0}), game.clock.now_tick())
    game.commit_commerce()
    game.step()


# --- repro: what main gets wrong ----------------------------------------------

def test_lifting_her_forecast_keeps_a_record_with_your_forecasts(content):
    """Main writes only an invisible lattice_units entry (encounters.py:923-927)."""
    game, (noor,) = world(content)
    lift_forecast(game, noor)
    assert player_of(game, noor).progress.get('event_forecasts'), 'no forecast record was kept'
    assert any(text.startswith(KEPT) for text in logged(noor))


def test_vesper_sells_the_forecast_her_after_run_line_says_you_took(content):
    """#362's "You took my forecast instead of buying it" points at a sale main doesn't have."""
    game, (noor,) = world(content)
    player_of(game, noor).chits_hand = 200
    open_vesper(game, noor)
    actions = {action['key']: action['label'] for action in page(game, noor)['actions']}
    assert 'f' in actions and '60' in actions['f'], actions
    press(game, noor, 'f')
    assert player_of(game, noor).chits_hand == 140
    assert player_of(game, noor).progress.get('event_forecasts')


ASK_FORECAST = ("Vesper keeps her forecast in her own core. Buy it off her, or jack in and take it "
                "from her back room, if you don't mind her having an opinion.")


def test_the_halo_runner_keeps_read_it_first_and_asks_carry_the_forecast(content):
    """#316 step 2 (7426312864, owner 7426434085): the nudge becomes an ask after the first
    job, answered in the owner's wording (7425953356); `forecast-read` (#369 7408065403,
    ruling 7408115660) stays first, then the second-visit greeting pair."""
    runner = content.dialogue[RUNNER]
    assert [(line.id, line.when) for line in runner.lines] == [
        ('forecast-read', ('got_forecast',)),
        ('ink', ('told halo-unmoored-runner back', 'not_marked')),
        ('ask-forecast', ()), ('ask-compass', ()), ('back', ()), ('back-ask', ()), ('cup', ()),
        ('greeting', ('visits_below 1',)), ('greeting-again', ())]
    from karst41.server.dialogue import Facts, evaluate
    from random import Random
    facts = Facts(got_forecast=True, told={RUNNER: ('back',)})
    assert evaluate(runner, facts, Random(7)).id == 'forecast-read'
    assert runner.lines[0].text == "Read it? Then you know more than most of this bar. Don't tell them."
    offer = next(offer for offer in runner.offers if offer.ref == 'ask-forecast')
    assert offer.kind == 'ask' and offer.asks == 'Where does Vesper keep her forecast?'
    assert offer.when == ('completed_contract vesper-first-thing', 'not_marked')
    assert next(line for line in runner.lines if line.id == 'ask-forecast').text == ASK_FORECAST
    assert 'back of booth Three' in next(line for line in runner.lines if line.id == 'back').text
    assert next(o for o in runner.offers if o.ref == 'cup').when == ('not_marked', 'not_told '+RUNNER+' cup')


# --- helpers for the city's schedule ---------------------------------------------

def calm(game) -> None:
    """No live plan: cancel whatever the first roll committed."""
    events = game.core.events
    draft = events.scheduler.fork()
    transitions = [draft.cancel(plan.id, events.now(), 'Test calm.') for plan in tuple(draft.reserved())]
    if transitions:
        assert events.write(draft, transitions)
        game.commit_commerce()


def commit_plan(game, template: str, where: tuple[str, ...] | None = None):
    """A rolled (not forced) plan of `template`, committed now; it starts an hour on."""
    calm(game)
    events = game.core.events
    draft = events.scheduler.fork()
    plan = draft.reserve(events.content.events[template], events.now(), 7, events.eligible, where=where)
    assert events.write(draft, [])
    game.commit_commerce()
    return events.scheduler.plans[plan.id]


def held(game, caller) -> dict:
    return player_of(game, caller).progress.get('event_forecasts', {})


def buy(game, caller, chits: int = 200) -> None:
    player_of(game, caller).chits_hand = chits
    open_vesper(game, caller)
    press(game, caller, 'f')


def her_line(game, caller) -> str:
    return game.core.dialogue.menus[caller.session.id].line


LINES = {
    'plan': "Here's what's coming, sweetheart. It's true until it isn't, and then I'll tell you that too.",
    'quiet': "Nothing's coming, sweetheart. Quiet's a forecast too, and you'd be surprised who pays for it.",
    'held': "You already know what I know, sweetheart. That's the whole product.",
}


# --- the sale ----------------------------------------------------------------------

def test_with_a_plan_committed_she_sells_its_detailed_read_and_the_log_keeps_it(content):
    game, (noor,) = world(content)
    plan = commit_plan(game, 'choir-surge')
    buy(game, noor)
    assert her_line(game, noor) == LINES['plan']
    assert player_of(game, noor).chits_hand == 140
    record = held(game, noor)[plan.id]
    assert record['revision'] == plan.revision and record['detailed'] is True
    assert 'Defenders: ' in record['text'] and '(in ' not in record['text']  # Saved UTC only.
    window = game.core.events.window(plan)
    assert window in record['text'] and '-' in window.split()[2]
    [entry] = [text for text in logged(noor) if text.startswith(KEPT)]
    assert entry == KEPT + record['text'].replace(window, window+' (in 1 h)') + ' Read them at any public terminal: F9, V, then H.'


def test_with_nothing_committed_she_sells_the_quiet_read(content):
    game, (noor,) = world(content)
    calm(game)
    until = game.core.events.forecasts.quiet_until()
    buy(game, noor)
    assert her_line(game, noor) == LINES['quiet']
    record = held(game, noor)['quiet']
    clock = game.core.events.time(until).split()[2]
    assert (record['until'], record['text']) == (until, f"Nothing's coming before {clock} UTC.")
    [entry] = [text for text in logged(noor) if text.startswith(KEPT)]
    assert entry.startswith(KEPT + f"Nothing's coming before {clock} UTC (in ")
    assert entry.endswith('). Read them at any public terminal: F9, V, then H.')


def test_a_caller_who_holds_the_current_read_pays_nothing_and_a_later_quiet_time_is_a_new_sale(content):
    game, (noor,) = world(content)
    calm(game)
    buy(game, noor)
    first = held(game, noor)['quiet']['until']
    press(game, noor, 'f')
    assert (her_line(game, noor), player_of(game, noor).chits_hand) == (LINES['held'], 140)
    # A roll passes with nothing committed: T moves later, and the held read isn't marked changed.
    forecasts = game.core.events.forecasts
    forecasts.quiet_until = lambda: first + 20*60
    assert forecasts.quiet_state(held(game, noor)['quiet']) == 'quiet'
    press(game, noor, 'f')
    assert (her_line(game, noor), player_of(game, noor).chits_hand) == (LINES['quiet'], 80)
    assert held(game, noor)['quiet']['until'] == first + 20*60
    assert sum(text.endswith('V, then H.') for text in logged(noor)) == 1  # The pointer only once.


def test_a_caller_who_cannot_afford_it_gets_the_counters_refusal_and_keeps_their_chits(content):
    game, (noor,) = world(content)
    calm(game)
    buy(game, noor, chits=59)
    toasts = [frame.data['text'] for frame in game.frames_for(noor) if frame.type == 'toast']
    assert 'You do not have enough chits on hand.' in toasts
    assert player_of(game, noor).chits_hand == 59 and 'quiet' not in held(game, noor)


def test_a_faction_member_pays_through_the_normal_vendor_formula(content):
    game, (noor,) = world(content)
    calm(game)
    player = player_of(game, noor)
    player.faction = 'kestrel'  # Not Freelance; Sable standing 0 (her counter is Sable's).
    open_vesper(game, noor)
    actions = {action['key']: action['label'] for action in page(game, noor)['actions']}
    assert actions['f'] == 'Forecast (66 chits)'


def test_her_read_of_a_ring_fall_never_names_the_ring(content):
    """7386824397: the ring stays with the Ring-fall Chart and the Ferrymen Kin read."""
    game, _ = world(content)
    calm(game)
    events = game.core.events
    draft = events.scheduler.fork()
    template = events.content.events['ring-fall']
    plan = draft.reserve(template, events.now(), 3, lambda t, where: True)
    assert events.write(draft, [])
    game.commit_commerce()
    key, record = events.forecasts.read()
    assert key == plan.id and record['detailed'] is True
    assert 'ring named by chart' in record['text']
    assert not any(events.place(place) in record['text'] for place in plan.where)


def test_a_running_plan_alone_gives_the_quiet_read(content):
    """Ruling 7403195707 item 2."""
    game, _ = world(content)
    plan = commit_plan(game, 'curfew')
    game.clock.advance(int((plan.starts_at - game.core.events.now()) * 10) + 20)
    game.step(20)
    game.commit_commerce()
    assert game.core.events.scheduler.plans[plan.id].state == 'active'
    events = game.core.events  # Rolls during the jump may have planned others: only the Curfew stays.
    draft = events.scheduler.fork()
    later = [draft.cancel(p.id, events.now(), 'Test.') for p in tuple(draft.reserved()) if p.state == 'planned']
    if later:
        assert events.write(draft, later)
        game.commit_commerce()
    key, record = game.core.events.forecasts.read()
    assert key == 'quiet' and record['until'] >= plan.ends_at


# --- the lift ----------------------------------------------------------------------

def test_the_lift_writes_the_same_record_after_the_transfer_line_and_counts_the_take(content):
    game, (noor,) = world(content)
    plan = commit_plan(game, 'choir-surge')
    lift_forecast(game, noor)
    record = held(game, noor)[plan.id]
    assert record['detailed'] is True and record['text'] == game.core.events.forecasts.read()[1]['text']
    log = logged(noor)
    at = log.index("Transfer committed: Vesper's forecast.")
    assert log[at+1].startswith(KEPT) and log[at+1].endswith('V, then H.')
    assert game.core.lattice.encounters.runs[noor.session.player_id].took == [FORECAST]


def test_a_bought_surge_read_keeps_its_defenders_when_reread_under_h(content):
    game, (noor,) = world(content)
    plan = commit_plan(game, 'choir-surge')
    buy(game, noor)
    views = game.core.events.views
    assert views.detailed(noor.session, plan)  # No Choir perk, no Tenant's Ear: her detail only.
    assert 'Defenders: ' in views.shown(noor.session, plan)


# --- the quiet record in the forecast menu ---------------------------------------

def test_the_quiet_record_reads_quiet_then_changed_or_passed(content):
    game, (noor,) = world(content)
    calm(game)
    buy(game, noor)
    forecasts = game.core.events.forecasts
    record = held(game, noor)['quiet']
    assert forecasts.quiet_state(record) == 'quiet'
    assert game.core.events.views.quiet_line(noor.session).startswith("Nothing's coming before ")
    commit_plan(game, 'choir-surge')
    assert forecasts.quiet_state(record) == 'changed'
    assert game.core.events.views.quiet_line(noor.session) == ''
    passed = dict(record, read_at=game.core.events.now()+1, until=game.core.events.now())
    assert forecasts.quiet_state(passed) == 'passed'


@pytest.mark.parametrize('seconds, text', [(1, '1 min'), (60, '1 min'), (61, '2 min'), (2400, '40 min'),
                                           (3600, '1 h'), (3900, '1 h 5 min'), (7500, '2 h 5 min')])
def test_relative_time_rounds_up_and_never_shows_zero(seconds, text):
    from karst41.server.event_forecast import soon
    assert soon(seconds) == text


# --- the runner's nudge --------------------------------------------------------------

def runner_line(game, caller) -> str:
    from random import Random
    from karst41.server.dialogue import evaluate
    talker = game.core.characters.content.dialogue[RUNNER]
    return evaluate(talker, game.core.dialogue.facts(caller.session, talker), Random(0)).id


def forecast_asked(game, caller) -> bool:
    from karst41.server.dialogue import eligible_offers
    talker = game.core.characters.content.dialogue[RUNNER]
    return any(offer.ref == 'ask-forecast'
               for offer in eligible_offers(talker, game.core.dialogue.facts(caller.session, talker)))


def test_the_runners_forecast_ask_opens_after_the_first_job_and_read_it_follows_the_take(content):
    game, (noor,) = world(content)
    assert runner_line(game, noor) == 'greeting' and not forecast_asked(game, noor)
    game.core.contracts.state.engine.completed.setdefault(noor.session.player_id, set()).add('vesper-first-thing')
    assert runner_line(game, noor) == 'greeting' and forecast_asked(game, noor)  # An ask now, not a page line.
    lift_forecast(game, noor)
    game.core.lattice.leave(noor.session)
    game.step(2)
    assert runner_line(game, noor) == 'forecast-read'


# --- owner decision 2 (#369 7408065403, ruling 7408115660): a purchase stops the nudge too ---

def done_first_job(game, caller) -> None:
    game.core.contracts.state.engine.completed.setdefault(caller.session.player_id, set()).add('vesper-first-thing')


def test_after_a_purchase_the_runner_says_read_it(content):
    game, (noor,) = world(content)
    done_first_job(game, noor)
    calm(game)
    assert runner_line(game, noor) == 'greeting' and forecast_asked(game, noor)
    buy(game, noor)
    assert player_of(game, noor).chits_hand == 140
    assert 'bought' in player_of(game, noor).progress['forecast_got']
    assert runner_line(game, noor) == 'forecast-read'


def test_a_lifter_who_runs_her_core_again_and_takes_nothing_keeps_read_it(content):
    """Behaviour change: `core_took` read only the latest run; `got_forecast` is durable."""
    game, (noor,) = world(content)
    done_first_job(game, noor)
    lift_forecast(game, noor)
    assert 'lifted' in player_of(game, noor).progress['forecast_got']
    game.core.lattice.leave(noor.session)
    game.step(2)
    game.commit_commerce()
    lat = game.core.lattice
    place(game, noor, 'sodium-tin-halo', (10, 14))  # A second run, entered and left with nothing taken.
    game.step(3)
    act(game, noor, Frame('key', {'k': 'j', 't': 0}))
    game.step(20)
    game.commit_commerce()
    presence = lat.presences[noor.session.player_id]
    presence.sector, presence.cell = 'lat-sodium-row', 'lat-sodium-row-c03'
    lat.encounters.enter(noor.session, HALO, risk=True)
    lat.leave(noor.session)
    game.step(2)
    game.commit_commerce()
    assert player_of(game, noor).progress['core_runs'][HALO]['took'] == []
    assert runner_line(game, noor) == 'forecast-read'


def test_the_already_held_path_writes_no_fact(content):
    game, (noor,) = world(content)
    calm(game)
    buy(game, noor)
    player = player_of(game, noor)
    assert 'bought' in player.progress['forecast_got']
    del player.progress['forecast_got']  # As if this character had never been marked.
    press(game, noor, 'f')
    assert her_line(game, noor) == LINES['held'] and player.chits_hand == 140
    assert 'forecast_got' not in player.progress


def test_a_failed_sale_commit_writes_no_fact_and_no_record(content):
    game, (noor,) = world(content)
    calm(game)
    player_of(game, noor).chits_hand = 200
    open_vesper(game, noor)
    game.core.dialogue.input(noor.session, Frame('key', {'k': 'f', 't': 0}), game.clock.now_tick())
    game.commit_commerce(error=True)
    game.step()
    player = player_of(game, noor)
    assert player.chits_hand == 200 and 'forecast_got' not in player.progress
    assert 'quiet' not in player.progress.get('event_forecasts', {})
    press(game, noor, 'f')  # The retry commits: charged once, the fact written with the record.
    assert player.chits_hand == 140 and 'bought' in player.progress['forecast_got']


def test_an_old_save_with_only_the_core_run_take_still_hears_read_it(content):
    """The backfill (ruling 7408115660 item 4): lifted on main, before the fact existed."""
    game, (noor,) = world(content)
    done_first_job(game, noor)
    progress = player_of(game, noor).progress
    progress['core_runs'] = {HALO: {'at': 1.0, 'traced': False, 'took': [FORECAST], 'said': True}}
    progress.pop('forecast_got', None)
    assert runner_line(game, noor) == 'forecast-read'


def test_the_forecast_answer_is_the_owners_text_and_no_nudge_line_is_left():
    """Owner decision 1 (#369 7408065403) as amended (#316 7425953356, "back room"), now the
    answer to step 2's ask (7426312864), word for word."""
    import json
    lines = json.loads((ROOT/'src/karst41/content/dialogue/halo-unmoored-runner.json').read_text(encoding='utf-8'))['lines']
    assert not any(line['id'] == 'forecast-nudge' for line in lines)
    assert next(line for line in lines if line['id'] == 'ask-forecast')['text'] == ASK_FORECAST
