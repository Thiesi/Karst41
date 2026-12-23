"""#345 part 3b (recovery plan #316, step 3): Stairwell C's residents and the journal step.

The owner approved the text as written (#345 7296871451, creative lead
7296800898). The conditions are the technical lead's stage-index ones
(7296854611): stages 0 check-latch, 1 release-latch, 2 collect-parcel,
3 deliver-parcel, and 4 on completion. The journal step goes in the latch
record's `next_action`, with keys from the caller's keymap (7297060948).
"""

from pathlib import Path
from random import Random

import pytest

from karst41.content.loader import load_content
from karst41.server.contracts.panels import Panel
from karst41.server.dialogue import Facts, evaluate
from tests.contracts.test_first_job import first_job
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[1]
JOB = 'vesper-first-thing'
RECORD = 'stairwell-c-latch-record'
ODUYA = {'released': "It opened. Three weeks, and you did it in a minute. I've got mine.",
         'job': "Sent for something? Mind, it shuts again after two minutes. I'm not quick on the stairs.",
         'default': "My pills are behind that hatch. Third week. The super says there's no fault."}
PELL = {'released': 'Opened without a ticket. Kestrel will write it up as fixed.',
        'job': "The super opens it from that terminal. Three seconds, when he bothers. I don't do his job.",
        'default': "Kestrel block, Kestrel hatch, Kestrel super. Still stuck. Don't ask me to explain it."}
HASKELL = {'released': "Five, was it? I'd have got there.",
           'job': 'I tried holding the latch. Got to four and my shift started.',  # No job line: his default.
           'default': 'I tried holding the latch. Got to four and my shift started.'}
RESIDENTS = {'stairwell-c-oduya': ('Mrs. Oduya', (69, 25), True, ODUYA),
             'stairwell-c-pell': ('Pell', (75, 25), False, PELL),
             'stairwell-c-haskell': ('Haskell', (75, 26), True, HASKELL)}
# 7296871451 build notes: clear of the hatch, its approach, the loan terminal and the cabinet;
# and of the stair door (74,24) and its approach, which the evening's walks use.
KEEP_CLEAR = {(72, 24), (73, 25), (71, 25), (72, 25), (74, 24), (74, 25)}
STEP = ('Press {E} once at the latch. Stay still for 5 s. Or use the loan terminal ({J}) and flip the release, '
        '3 s. No fee, no trace. It shuts again after two minutes.')


@pytest.fixture(scope='module')
def content():
    return load_content(ROOT/'src/karst41/content')


def said(content, talker, **facts) -> str:
    return evaluate(content.dialogue[talker], Facts(met=frozenset({talker}), **facts), Random(0)).text


@pytest.mark.parametrize('talker', RESIDENTS)
def test_each_resident_says_the_approved_line_at_every_stage(content, talker):
    lines = RESIDENTS[talker][3]
    assert said(content, talker) == lines['default']
    for stage in (0, 1):
        assert said(content, talker, contracts={JOB: stage}) == lines['job'], stage
    for stage in (2, 3):  # The latch is released: collect, then deliver.
        assert said(content, talker, contracts={JOB: stage}) == lines['released'], stage
    # Handed over, not yet turned in: the job is complete at index 4 (len(stages)) and still held;
    # completed_contract only lands at payout (contracts/engine.py:548). #347, technical lead.
    assert said(content, talker, contracts={JOB: 4}) == lines['released']
    assert said(content, talker, completed=frozenset({JOB})) == lines['released']


# #316 G1: each resident's line once Vesper's drones job is done (owner-approved,
# #316 7426472962, approved 7426492054; pinned in tests/server/test_316_g1_night_jobs.py).
G1_AFTER = {"No notices this morning. I'd frame the quiet if I could.",
            'Kestrel will say they were recalled.',
            "Three, was it? I'd have got one."}


def test_the_eight_lines_are_exactly_the_approved_text(content):
    # Optional replies in this experiment sit outside the approved
    # greeting sequence. Keep checking its words and every new reply.
    expected = {'stairwell-c-oduya': {'ask-pills', 'ask-bag', 'ask-copy', 'ask-quiet', 'paid-up', 'after-hatch',
                                      'kettle', 'three', 'loop'},
                'stairwell-c-pell': {'ask-ticket'}, 'stairwell-c-haskell': {'ask-count', 'driver', 'peace'}}
    added = {'signature': 'Oh, there you are. You can take the coat off. I did.',
             'petal': ("See the little flower? I cut the petals out of the paper my pills come in. "
                       "I used to do whole gardens."),
             'third': "See? Three cups on the shelf now. Upside down for the dust.",
             'wash': "Yours is the blue one. Turn it round. There's a chip on this side.",
             'waiting': "There. Hear that? That's the catch on my door. I can leave the door on the catch again.",
             'tick': "Wait a minute. When the lift stops here, count to three. If you hear a little tick, that's another notice."}
    texts = {line.text for talker in RESIDENTS for line in content.dialogue[talker].lines
             if line.id not in expected[talker]}
    original = {text for _, _, _, lines in RESIDENTS.values() for text in lines.values()} | G1_AFTER
    assert len(original) == 8 + len(G1_AFTER)
    assert texts == original | set(added.values())
    neighbour = 'stairwell-c-oduya'
    assert said(content, neighbour, contracts={'vesper-night-drones': 0}) == added['tick']
    assert said(content, neighbour, awaiting_pay={'vesper-night-drones'}) == added['waiting']
    assert said(content, neighbour, told={neighbour: ['ask-copy']}) == added['signature']
    assert said(content, neighbour, told={neighbour: ['paid-up']}) == added['petal']
    assert said(content, neighbour, told={neighbour: ['ask-copy', 'kettle']}) == added['wash']
    assert said(content, neighbour, told={neighbour: ['ask-copy', 'kettle', 'three']}) == added['third']
    replies = {line.id: line.text for line in content.dialogue[neighbour].lines}
    assert replies['loop'] == ("Here, let me put my finger through. Feel how light it is now? We do that on "
                               "the stairs. Saves the other person having to ask.")
    assert replies['kettle'] == ("I'll move the bag. Here. The blue one's yours. Mind the chip. "
                                 "I used to knock like that on the test glass on Vat Row. Sometimes they knock back.")
    assert replies['three'] == "Three? In our house that meant I'm bringing somebody. I'll need another cup."
    for talker in RESIDENTS:
        node = content.dialogue[talker]
        assert {o.ref for o in node.offers} == expected[talker]
        replies = ('ask-copy', 'paid-up', 'kettle', 'three', 'loop', 'driver', 'peace')
        assert all(o.kind == ('tell' if o.ref in replies else 'ask') and o.asks
                   for o in node.offers)
        assert not node.barks


def test_the_residents_hold_posts_clear_of_the_hatch_terminal_cabinet_and_door(content):
    zone = content.zones['terraces-blocks']
    spawners = {s.id: s for s in zone.meta.spawners}
    for sid, (name, tile, seated, _) in RESIDENTS.items():
        spawner = spawners[sid]
        assert spawner.count == 1 and [(p.tile, p.seated) for p in spawner.posts] == [(tile, seated)]
        assert content.npcs[spawner.npc].name == name and content.npcs[spawner.npc].dialogue == sid
        assert tile not in KEEP_CLEAR and zone.tile_at(tile) == 'floor'
        assert any(pocket.contains(tile) for pocket in zone.meta.pockets), tile  # Sheltered: #347 review 7303413912.
        assert all(max(abs(tile[0]-x), abs(tile[1]-y)) > 1 for x, y in {(72, 24), (71, 25), (72, 25), (73, 25)}), tile


def test_the_residents_stand_at_their_posts_on_the_live_core(content):
    game = HeadlessServer(content, character_state={})
    caller = game.connect({'user_id': 1, 'handle': 'Visitor', 'node_name': 'conf'})
    from tests.character_helpers import create, place
    create(game, caller, card='none')
    place(game, caller, 'terraces-blocks', (73, 26))
    game.step(5)
    zone = game.core.world.zones['terraces-blocks']
    standing = {a.behaviour.get('template'): a.position for a in zone.actors.values()}
    for sid, (_, tile, _, _) in RESIDENTS.items():
        assert standing.get('npc-'+sid) == tile, (sid, standing.get('npc-'+sid))
        assert zone.safety_at(tile) == 'pocket', (sid, tile)  # No hostile reaches them at their posts.


@pytest.mark.parametrize('keymap, e, j', [('arrows', 'E', 'J'), ('vi', 'E', 'Ctrl-O')])
def test_the_journal_step_names_the_callers_keys(keymap, e, j):
    game, caller, owner, iid = first_job(ROOT)
    caller.session.keymap_id = keymap
    lines = owner.panels.card(caller.session, Panel(game.clock.now_tick(), tab='journal'), RECORD)[0]
    step = [line for line in lines if line.startswith('Next action: ')]
    assert step == ['Next action: '+STEP.format(E=e, J=j)], lines
    if keymap == 'vi':
        assert '(J)' not in step[0]  # Vi jack-in is Ctrl-O (core.py:338).


def test_a_record_made_before_the_build_keeps_its_text():
    # 7297060948 ruling 4: no migration. A stored row's text, with no keys to fill, shows as stored.
    game, caller, owner, iid = first_job(ROOT)
    old = 'E at the hatch: 5 s, no fee. Or J at the loan terminal, enter the cabinet and flip: 3 s, trace 0.'
    owner.state.journal[caller.session.player_id][RECORD]['next_action'] = old
    lines = owner.panels.card(caller.session, Panel(game.clock.now_tick(), tab='journal'), RECORD)[0]
    assert 'Next action: '+old in lines


def test_old_instructions_do_not_send_you_back_to_the_latch():
    game, caller, owner, iid = first_job(ROOT)
    pid = caller.session.player_id
    original = dict(owner.state.journal[pid][RECORD])
    panel = Panel(game.clock.now_tick(), tab='journal')
    job = owner.state.engine.instances[iid]
    owner.actions.perform(caller.session, iid, job.stages[1].targets[0])
    game.step(50)
    game.commit_commerce()
    job = owner.state.engine.instances[iid]
    assert job.index == 2

    def filed(status: str) -> None:
        lines = owner.panels.card(caller.session, panel, RECORD)[0]
        assert lines[0] == 'Filed   /   ' + status
        assert 'At the time: ' + STEP.format(E='E', J='J') in lines
        assert not any(line.startswith('Next action:') for line in lines)
        assert any(line.startswith('You wondered:') for line in lines)
        assert not any(line.startswith('Open question:') for line in lines)

    filed('Earlier step')
    job.state = 'complete'
    filed('Work complete')
    job.state = 'turned_in'
    job.paid.add(pid)
    filed('Paid')
    assert owner.state.journal[pid][RECORD] == original
