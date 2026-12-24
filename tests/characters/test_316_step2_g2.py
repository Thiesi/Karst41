"""#316 step 2, G2: asks and second-visit lines for the Row, the Halo and Wake Hall.

Texts: the creative lead's 7426312864, approved by the owner as written in
7426434085 (copied byte-exact). Second-visit lines follow the pattern of
`row-clause-regular`: the line a newcomer hears gets `visits_below 1`, the new
line takes visit two and up. Asks use the `ask` offer kind; on the Row and in
the Halo they keep the street's `not_marked` gate. The Halo runner's forecast
nudge is now an ask after the first job.
"""

from random import Random

import pytest

from karst41.server.dialogue import Facts, eligible_offers, evaluate
from tests.character_helpers import create, place
from tests.harness import HeadlessServer

AGAIN = {
    'row-street-regular': ('wake', 'wake-again', 'Five bars and a door at the end. Takes a minute to walk and a night to finish.'),
    'row-card-player': ('greeting', 'greeting-again', "Crate's still there. We don't deal strangers in. We let them watch."),
    'row-choir-listener': ('greeting', 'greeting-again', 'You came back quiet. Thank you.'),
    'row-enforcer': ('wake', 'wake-again', 'Still empty-handed. Good. Stay that way.'),
    'row-halo-doorstep': ('wake', 'wake-again', "Not gone in yet either? Good. I'm not the only one."),
    'row-halvard-offduty': ('wake', 'wake-again', "Back down the Row. Best glass, shortest walk. You'll stop pretending it's the walk."),
    'row-kestrel-crew': ('greeting', 'greeting-again', "Still walking it? Should've put a tram in. I say that every shift."),
    'row-sablier-offduty': ('wake', 'wake-again', "Lease paper still dry? Good. You'd be amazed how many come back with pulp."),
    'halo-clause-regular': ('greeting', 'greeting-again', "Checked again. Still nothing. I'll check after this one."),
    'halo-kestrel-crew': ('greeting', 'greeting-again', "Next double's at six. Don't let me miss it."),
    'halo-unmoored-runner': ('greeting', 'greeting-again', 'Back. The Halo grows on you. Like rust.'),
}

ASKS = {
    'row-street-regular': [
        ('ask-bars', 'Ask about the bars', 'Whose bar is whose?', ('not_marked',), "Upstairs by the Stair is Halvard and Sablier. Long Shift's Kestrel. Quarter Tone's the Choir, so keep it down. The Clause takes anyone. Spare Parts is Unmoored. Then the Halo."),
    ],
    'row-card-player': [
        ('ask-solenne', 'Ask about the counter', "Who's selling by the court?", ('not_marked',), "Solenne. Sable's goods, her counter. Pink for the shakes, Blue before you jack in."),
    ],
    'row-choir-listener': [
        ('ask-listen', "Ask what they're listening for", 'What are you listening for?', ('not_marked',), "Under the bass. Some nights the room hums a note nobody's playing. We don't say what it is. We turn the music down."),
    ],
    'row-clause-regular': [
        ('ask-name', 'Ask about the name', "Why 'the Clause'?", ('not_marked',), 'Every lease has a clause. Nobody in here has read it. Seemed a good name for a bar.'),
    ],
    'row-enforcer': [
        ('ask-cost', 'Ask what it costs', 'What happens if I draw?', ('not_marked',), "Fire on this street and we come, and the Halo shuts its door. Fire at another runner and you're Marked a quarter hour. Nobody here works you till it's gone."),
    ],
    'row-halo-doorstep': [
        ('ask-waiting', "Ask who they're waiting for", 'Who are you waiting for?', ('not_marked', 'not_told row-halo-doorstep join', 'not_told row-roll join'), "Someone who said they'd meet me at the Halo. That was a while back. If they come, I'll go in."),
    ],
    'row-halvard-offduty': [
        ('ask-why', 'Ask why they drink here', 'Why come down here?', ('not_marked',), "Upstairs, everything's logged. Down here they only log the tab."),
    ],
    'row-kestrel-crew': [
        ('ask-trams', 'Ask about the trams', 'Who runs the trams?', ('not_marked',), "Kestrel owns them. The Dispatcher runs them. Nobody's met the Dispatcher. It held me nine minutes at the Rim tonight and never said why."),
    ],
    'row-sablier-offduty': [
        ('ask-pink', 'Ask about the pink ones', 'What do the pink ones do?', ('not_marked',), "The shakes pass quicker, then slower once it wears off. Solenne sells them by the card court. I'm not your doctor tonight."),
    ],
    'row-unmoored-runner': [
        ('ask-jack', 'Ask about jacking in', 'Where do I jack in?', ('not_marked',), "Any public terminal. The Row's got three. Come back to a public cell for a clean break. Trace down here is Sable's, so jack light."),
        ('ask-oldworks', 'Ask about Old Works', "What's Old Works?", ('completed_contract vesper-first-thing', 'not_marked'), "The next street over, past the Halo. Shuttered from their side tonight. Row 3's terminal is the closest you'll get."),
    ],
    'dolf': [
        ('ask-back', 'Ask about the back room', "What's through there?", ('not_marked',), 'No.'),
        ('ask-vesper', 'Ask about Vesper', "What's Vesper like?", ('not_marked',), "She prices everything. Then she's fair about it. Most people only notice the first part."),
    ],
    'halo-clause-regular': [
        ('ask-days', "Ask what they're checking", 'What are you checking for?', ('not_marked',), "The days. Forty down, fifty to go. Then it's my name on the paper and nobody else's."),
    ],
    'halo-kestrel-crew': [
        ('ask-here', 'Ask why the Halo', 'Why not the Long Shift?', ('not_marked',), "Long Shift's full of the shift. In here nobody asks me which tram was late."),
    ],
    'halo-unmoored-runner': [
        ('ask-forecast', "Ask about Vesper's forecast", 'Where does Vesper keep her forecast?', ('completed_contract vesper-first-thing', 'not_marked'), "Vesper keeps her forecast in her own core. Buy it off her, or jack in and take it from her back room, if you don't mind her having an opinion."),
    ],
    'okafor': [
        ('ask-way', 'Ask the way', 'Where do I go now?', (), "Out the door, down Clinic Row, across the Plaza to the Neon Stair. Vesper's card says the Tin Halo. Far end of Sodium Row."),
    ],
    'vantongeren': [
        # The original introduction lasts up to the caller's own meeting.
        ('ask-vesper', 'Ask about Vesper', "Who's Vesper?", ('not_met vesper',), 'A broker on Sodium Row. I send her the ones I think will last. She finds them work. I find out who lasted.'),
    ],
}

JOB = 'completed_contract vesper-first-thing'


def newcomer(tid: str, **facts) -> Facts:
    """A Wake who has met the talker: not legal, grade 1, so `is_wake` and `not_signatory` hold."""
    return Facts(grade=1, legal=False, met=frozenset({tid}), **facts)


def test_the_counts_match_the_approval():
    assert len(AGAIN) == 11
    assert sum(len(rows) for rows in ASKS.values()) == 18


@pytest.mark.parametrize('tid', sorted(AGAIN))
def test_a_newcomer_hears_the_old_line_first_and_the_new_one_from_the_second_visit(game, tid):
    talker = game.core.world.content.dialogue[tid]
    split, again, text = AGAIN[tid]
    first = evaluate(talker, newcomer(tid, visits={tid: 0}), Random(0))
    assert first.id == split
    for seen in (1, 4):
        line = evaluate(talker, newcomer(tid, visits={tid: seen}), Random(0))
        assert (line.id, line.text) == (again, text)
    ids = [line.id for line in talker.lines]
    assert ids.index(again) == ids.index(split) + 1
    old = talker.lines[ids.index(split)]
    assert old.when[-1] == 'visits_below 1' and talker.lines[ids.index(again)].when == old.when[:-1]


@pytest.mark.parametrize('tid, row', [(tid, row) for tid, rows in sorted(ASKS.items()) for row in rows],
                         ids=lambda v: v if isinstance(v, str) else v[0])
def test_each_ask_carries_the_approved_question_label_gate_and_answer(game, tid, row):
    line_id, label, asks, gate, answer = row
    talker = game.core.world.content.dialogue[tid]
    offer = next(offer for offer in talker.offers if offer.ref == line_id)
    assert (offer.kind, offer.label, offer.asks, offer.when) == ('ask', label, asks, gate)
    line = next(line for line in talker.lines if line.id == line_id)
    assert (line.text, line.when, line.required) == (answer, (), False)
    # An answer is never a page line, whatever the visit count.
    for seen in (0, 1, 5):
        assert evaluate(talker, newcomer(tid, visits={tid: seen}), Random(0)).id != line_id


@pytest.mark.parametrize('tid, ref', [('row-unmoored-runner', 'ask-oldworks'), ('halo-unmoored-runner', 'ask-forecast')])
def test_the_job_gated_asks_open_only_after_vespers_first_job(game, tid, ref):
    talker = game.core.world.content.dialogue[tid]
    before = {offer.ref for offer in eligible_offers(talker, newcomer(tid))}
    after = {offer.ref for offer in eligible_offers(talker, newcomer(tid, completed=frozenset({'vesper-first-thing'})))}
    assert ref not in before and ref in after


def test_a_marked_caller_gets_no_street_asks_but_wake_hall_still_answers(game):
    content = game.core.world.content
    for tid, rows in ASKS.items():
        offered = {offer.ref for offer in eligible_offers(content.dialogue[tid], newcomer(
            tid, marked=True, completed=frozenset({'vesper-first-thing'})))}
        for line_id, _, _, gate, _ in rows:
            assert (line_id in offered) == ('not_marked' not in gate), (tid, line_id)
    assert all('not_marked' not in row[3] for tid in ('okafor', 'vantongeren') for row in ASKS[tid])


def test_the_halo_nudge_line_is_gone():
    from pathlib import Path
    import json
    root = Path(__file__).parents[2]
    lines = json.loads((root/'src/karst41/content/dialogue/halo-unmoored-runner.json').read_text(encoding='utf-8'))['lines']
    assert 'forecast-nudge' not in [line['id'] for line in lines]


def test_live_a_second_talk_page_shows_the_second_visit_line(game: HeadlessServer):
    """Through the real page open: the visit count is kept with the open, so the
    Halo's Kestrel crew says the second-visit line on the second page."""
    caller = game.connect()
    create(game, caller, archetype=1, card='none')
    zone = game.core.world.zones['sodium-tin-halo']
    place(game, caller, zone.id, (34, 12))  # The Halo wakes; its crowd spawns.
    game.step(3)
    game.commit_commerce()
    content = game.core.world.content
    crew = next(a for a in zone.actors.values()
                if content.npcs.get(a.behaviour.get('template')) is not None
                and content.npcs[a.behaviour['template']].dialogue == 'halo-kestrel-crew')
    contact = None
    for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
        try:
            place(game, caller, zone.id, (crew.position[0]+dx, crew.position[1]+dy))
        except ValueError:
            continue
        if (contact := game.core.dialogue.contact(caller.session, crew.id)) is not None:
            break
    assert contact is not None
    shown = []
    for _ in range(2):
        game.core.dialogue.open(caller.session, contact, game.clock.now_tick())
        game.commit_commerce()  # A counting talker's page shows once its visit is kept.
        game.step()
        shown.append(game.core.dialogue.menus[caller.session.id].line)
        game.core.dialogue.close(caller.session)
        game.step(2)
    greeting = next(line.text for line in content.dialogue['halo-kestrel-crew'].lines if line.id == 'greeting')
    assert shown == [greeting, AGAIN['halo-kestrel-crew'][2]]
