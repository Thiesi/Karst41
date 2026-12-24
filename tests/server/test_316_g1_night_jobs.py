"""#316 G1: Vesper's night jobs (technical lead's rulings 7447619862).

Owner-approved texts (#316 7426472962, approved 7426492054), copied
byte-exact. Three new story jobs follow `vesper-first-thing`, one at a
time; the six generic board jobs stay as they are. Okafor's line is
spoken at the hand-over, then the receipt, then any notice (creative
lead, via the technical lead). Mission actors of one job are one cohort
(Game 5.5), and a fleeing mission actor stays on its leash.
"""

from dataclasses import replace
from pathlib import Path
from random import Random

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.server.contract_engine import COMPLETED
from karst41.server.contracts.engine import Fact
from karst41.server.dialogue import Facts, evaluate
from karst41.server.npcs.templates import MISSION_LEASH
from karst41.server.protocol import Frame
from karst41.server.rules.combat import distance
from karst41.content.schema import StageTarget
from tests.character_helpers import act, create, place
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
ENVELOPE, LEDGER, DRONES = 'vesper-night-envelope', 'vesper-night-ledger', 'vesper-night-drones'
ITEM = 'story_vesper_envelope'
OKAFOR = "That's Vesper's hand on the front. Give it here before it gets wet."
RECEIPTS = {ENVELOPE: 'Okafor files the envelope without opening it. The drawer it goes in is nearly empty.',
            LEDGER: "A thumb mark beside the Halo. You follow the white nick in it down to the next line.",
            DRONES: 'The last drone stops mid-notice. The paper says FINAL in three places.'}
ROOMS = {'r-entry': "The city's front counter, down here. Everyone's on file. Nobody's waiting.", 'r-foyer': "Where the city checks who's asking before it answers.", 'r-records': 'Every ration the city ever counted, line by line, name by name.', 'r-cache': "The Ledger's petty cash. Even the city keeps a drawer.", 'r-hall-panel': 'The hall doors upstairs, from underneath.'}
AFTER = {'stairwell-c-oduya': "No notices this morning. I'd frame the quiet if I could.",
         'stairwell-c-pell': 'Kestrel will say they were recalled.',
         'stairwell-c-haskell': "Three, was it? I'd have got one."}


@pytest.fixture(scope='module')
def content():
    return load_content(ROOT/'src/karst41/content')


def caller_after_first_thing(content, archetype=1):
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'G1'})
    game.step(2)
    create(game, client, archetype=archetype, card='none', name='Noor')
    pid = client.session.player_id
    owner = game.core.contracts
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    owner.state.engine.completed.setdefault(pid, set()).add('vesper-first-thing')
    game.step(2)
    game.commit_characters()
    game.commit_commerce()
    return game, client, owner, pid


def take(game, client, owner, pid, job):
    proposal = owner.propose(pid, owner.offer(job, pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    return next(i for i, j in owner.state.engine.instances.items() if j.template == job)


def log(client):
    return [(line['text'], line.get('kind')) for line in client.session.log_ring]


def test_g1_three_story_jobs_follow_the_first_thing_with_the_approved_texts(content):
    jobs = content.contracts
    for job, previous, name, chits in ((ENVELOPE, 'vesper-first-thing', 'An envelope for the Wake Hall', 150),
                                       (LEDGER, ENVELOPE, 'A line in the Ledger', 100),
                                       (DRONES, LEDGER, 'Notices in the Terraces', 150)):
        template = jobs[job]
        assert (template.name, template.giver, template.story, template.chain) == (name, 'vesper', True, 'vesper-first-thing')
        assert template.unlock_conditions == ('completed_contract '+previous,)
        assert (template.reward.chits, template.reward.xp) == ((chits, chits), 200)
        assert template.stages[-1].receipt_line == RECEIPTS[job]
    collect, deliver = jobs[ENVELOPE].stages
    assert (collect.label, deliver.label) == ("Take Vesper's envelope", 'Carry the envelope to Nurse Okafor')
    assert collect.target == StageTarget('zone_object', zone='sodium-tin-halo', object='vesper', item=ITEM)
    assert deliver.target == StageTarget('zone_tile', zone='vatside-wake-hall', tile=(35, 18))
    assert (deliver.requires_item, deliver.speech_by, deliver.speech) == (ITEM, 'npc-cast-okafor', OKAFOR)
    assert content.items[ITEM].name == "Vesper's envelope"
    (audit,) = jobs[LEDGER].stages
    assert audit.label == "Look in the Civic Ledger's records"
    # Ruling D (7463711795): the records room only, where the receipt is true; no pool.
    assert audit.target == StageTarget('core_room', core='lat-civic-ledger', room='r-records')
    assert audit.target_pool == ()
    (clear,) = jobs[DRONES].stages
    assert clear.label == 'Stop the letting office drones'
    assert clear.target == StageTarget('npc', zone='terraces-blocks', object='letting-office', npc='npc-maintenance-drone')
    assert (clear.quantity, clear.resolution) == (3, 'lethal')


def test_g1_the_six_board_jobs_stay_as_they_are(content):
    names = {job: content.contracts[job].name for job in content.contracts if job.startswith('vesper-local-')}
    assert names == {'vesper-local-fetch': 'Sealed local delivery', 'vesper-local-hack': 'Audit the local cabinet',
                     'vesper-local-escort': content.contracts['vesper-local-escort'].name,
                     'vesper-local-clear': 'Clear the service approach',
                     'vesper-local-plant': content.contracts['vesper-local-plant'].name,
                     'vesper-local-survey': content.contracts['vesper-local-survey'].name}
    assert not any(content.contracts[job].story for job in names)


def test_g1_vesper_offers_one_night_job_at_a_time(content):
    game, client, owner, pid = caller_after_first_thing(content)
    open_jobs = lambda: [job for job in (ENVELOPE, LEDGER, DRONES)
                         if not owner.requirements(pid, content.contracts[job], broker=True)]
    assert open_jobs()[0] == ENVELOPE and LEDGER not in open_jobs() and DRONES not in open_jobs()
    owner.state.engine.completed[pid].add(ENVELOPE)
    assert LEDGER in open_jobs() and DRONES not in open_jobs()
    owner.state.engine.completed[pid].add(LEDGER)
    assert DRONES in open_jobs()


def test_g1_okafor_speaks_then_the_receipt_then_the_notices(content):
    """Creative lead: her line as her speech, then the receipt as narration,
    nothing in between; the contract notices come after the receipt. The
    pacing between them is pinned in tests/door/test_316_g1_handover_pace.py."""
    game, client, owner, pid = caller_after_first_thing(content)
    place(game, client, 'sodium-tin-halo', (34, 9))
    iid = take(game, client, owner, pid, ENVELOPE)
    owner.actions.perform(client.session, iid, owner.state.engine.instances[iid].stages[0].targets[0])
    game.step(5)
    game.commit_commerce()
    assert any(game.core.commerce.items[i].template == ITEM for i in owner.game.players[pid].inventory)
    hall = game.core.world.zones['vatside-wake-hall']
    okafor = next(a for a in hall.actors.values() if a.behaviour.get('template') == 'npc-cast-okafor')
    place(game, client, 'vatside-wake-hall', (okafor.x+1, okafor.y))
    game.step(3)
    focus = (game.core.characters.sim.views[client.session.id].previous or {}).get('body', {}).get('focus')
    assert focus['verb'] == 'hand over' and focus['label'] == "Vesper's envelope"
    before = len(client.session.log_ring)
    client.send(Frame('key', {'k': 'e', 't': 0}))
    for _ in range(25 * 10):  # The beats are paced (tests/door/test_316_g1_handover_pace.py).
        game.step()
        game.commit_commerce()
        game.frames_for(client)
    assert owner.state.engine.instances[iid].state == 'complete'
    lines = log(client)[before:]
    spoken = lines.index(('Nurse Bea Okafor: '+OKAFOR, 'speech'))
    assert lines[spoken:spoken+4] == [('Nurse Bea Okafor: '+OKAFOR, 'speech'), (RECEIPTS[ENVELOPE], 'place'),
                                      ('Objective recorded.', 'system'), (COMPLETED, 'system')], lines
    assert client.session.id not in game.core.dialogue.menus  # E handed over; no talk page.


def wait_out_the_pace(game, client):
    """The notices follow a receipt by its reading time (technical lead,
    #379; pinned in tests/door/test_316_g1_handover_pace.py)."""
    for _ in range(25 * 10):
        game.step()
        game.commit_commerce()
        game.frames_for(client)


def test_g1_entering_the_ledger_records_logs_its_receipt(content):
    game, client, owner, pid = caller_after_first_thing(content)
    owner.state.engine.completed[pid].add(ENVELOPE)
    iid = take(game, client, owner, pid, LEDGER)
    instance = owner.state.engine.instances[iid]
    progress = instance.stages[0]
    before = len(client.session.log_ring)
    for target in progress.targets:
        draft = owner.state.fork()
        owner.observe(draft, Fact(pid, 'hack', 'entered', target, f'{target.core}:{target.room}',
                                  f'{iid}:{progress.stage.id}:{progress.attempt}:entered:{target.room}',
                                  instance=iid, stage=progress.stage.id, attempt=progress.attempt))
        owner.write(draft)
        game.commit_commerce()
    wait_out_the_pace(game, client)
    assert owner.state.engine.instances[iid].state == 'complete'
    lines = log(client)[before:]
    receipt = lines.index((RECEIPTS[LEDGER], 'place'))
    assert lines[receipt+1] == (COMPLETED, 'system'), lines


def test_only_the_runner_who_files_the_line_gets_the_counterfoil(content):
    """§5.5.4. Share a room and a source without sharing a receipt."""
    from tests.lattice.test_engine import intent, jack
    from tests.lattice.test_encounters import room

    game, reader, owner, pid = caller_after_first_thing(content, 0)
    owner.state.engine.completed[pid].add(ENVELOPE)
    iid = take(game, reader, owner, pid, LEDGER)
    second = game.connect({'user_id': 2, 'handle': 'Mica', 'node_name': 'G1'})
    create(game, second, archetype=0, card='none', name='Mica')
    lat = game.core.lattice

    def document(client, p):
        kind, body = lat.encounters.view(client.session, p, lat.view(client.session, p))
        assert kind == "lattice"
        return body

    def visit(client):
        place(game, client, 'core-plaza', (30 if client is reader else 56, 5))
        presence = jack(game, client)
        presence.cell = 'lat-core-c14'
        intent(game, client, 'lat.enter', core='lat-civic-ledger')
        room(game, client, 'r-foyer')
        assert 'exhibit' not in document(client, presence)
        room(game, client, 'r-records')
        game.commit_commerce()
        return presence

    other = visit(second)
    p = visit(reader)
    assert other.instance == p.instance and other.room == p.room == 'r-records'
    assert owner.state.engine.instances[iid].state == 'complete'
    text = ['TIN HALO     CHIT      ISSUE', '14.06        00416     1 BOWL',
            '14.07        00416     1 BOWL', 'Queries  /  Civic Hall Annex']
    seen = document(reader, p)
    assert seen['exhibit'] == text
    assert 'exhibit' not in document(second, other)
    assert 'halo-tally' not in owner.state.journal.get(second.session.player_id, {})
    assert owner.state.journal[pid]['halo-tally']['asset'] == 'lattice-halo-tally'
    assert not owner.exhibit(pid, p, 'r-foyer')
    assert all(not data.get('recorded') for data in seen['room']['data'])
    # Opening E changes the presentation, not the right to see the receipt.
    for client, presence, filed in ((reader, p, True), (second, other, False)):
        intent(game, client, 'interact')
        kind, panel = lat.encounters.view(client.session, presence, lat.view(client.session, presence))
        assert kind == 'menu' and panel['circuit']['page'] == 'room'
        assert (panel['circuit'].get('exhibit') == text) is filed
        assert ('00416' in str(panel)) is filed


def test_failed_ledger_write_leaves_neither_a_claim_nor_an_excerpt(content):
    from types import SimpleNamespace
    game, client, owner, pid = caller_after_first_thing(content)
    owner.state.engine.completed[pid].add(ENVELOPE)
    iid = take(game, client, owner, pid, LEDGER)
    p = SimpleNamespace(core='lat-civic-ledger', room='r-records', player_id=pid, descent=None)
    owner.entered(p)
    assert not owner.exhibit(pid, p, p.room)
    game.commit_commerce(error=True)
    assert not owner.exhibit(pid, p, p.room)
    assert 'halo-tally' not in owner.state.journal.get(pid, {})
    assert owner.state.engine.instances[iid].state == 'active'
    owner.entered(p)
    game.commit_commerce()
    assert owner.exhibit(pid, p, p.room)


def test_g1_the_third_drone_down_logs_its_receipt(content):
    game, client, owner, pid = caller_after_first_thing(content)
    owner.state.engine.completed[pid].update({ENVELOPE, LEDGER})
    iid = take(game, client, owner, pid, DRONES)
    place(game, client, 'terraces-blocks', (60, 10))
    owner.scenes.reconcile()
    game.step(2)
    game.commit_commerce()
    me = game.core.world.actors[pid]
    drones = sorted((a for a in game.core.world.actors.values() if a.behaviour.get('mission') == iid), key=lambda a: a.id)
    assert len(drones) == 3
    before = len(client.session.log_ring)
    first, second = content.contracts[DRONES].tallies['clear']
    # Nothing has counted if the kill failed to stick.
    drones[0].health = 0
    game.core.npcs.died(me, drones[0])
    assert not owner.state.engine.instances[iid].stages[0].counts
    game.commit_commerce(error=True)
    assert (first, 'place') not in log(client)[before:]
    assert not owner.state.engine.instances[iid].stages[0].counts
    for index, drone in enumerate(drones):
        drone.health = 0
        game.core.npcs.died(me, drone)
        game.commit_commerce()
        if index < 2:
            assert RECEIPTS[DRONES] not in [text for text, _ in log(client)[before:]]
            assert log(client)[before:].count((first, 'place')) == 1
            assert log(client)[before:].count((second, 'place')) == index
            assert not client.session.pace
    wait_out_the_pace(game, client)
    assert owner.state.engine.instances[iid].state == 'complete'
    lines = log(client)[before:]
    receipt = lines.index((RECEIPTS[DRONES], 'place'))
    done = lines.index((COMPLETED, 'system'))
    # The notice follows the receipt; only the kill's own reward line may sit between.
    assert receipt < done and all(kind == 'reward' for _, kind in lines[receipt+1:done]), lines


def test_g1_the_civic_ledger_is_a_floor_plan_with_its_place_lines(content):
    core = content.cores['lat-civic-ledger']
    assert core.floor_plan
    for room in core.rooms:
        body = content.text[room.lore[0]].body
        assert next(line.strip() for line in body.splitlines() if line.strip()) == ROOMS[room.id]


def test_g1_stairwell_c_remembers_the_drones(content):
    for slug, text in AFTER.items():
        talker = content.dialogue[slug]
        before_pay = Facts(awaiting_pay=frozenset({DRONES}), met=frozenset({slug}))
        if slug == 'stairwell-c-oduya':
            assert talker.lines[0].when == ('told stairwell-c-oduya three',)
            assert talker.lines[1].when == ('told stairwell-c-oduya kettle',)
            assert talker.lines[2].when == ('told stairwell-c-oduya ask-copy',)
            assert "catch on my door" in evaluate(talker, before_pay, Random(0)).text
            assert talker.lines[3].when == ('told stairwell-c-oduya paid-up',)
            assert (talker.lines[4].text, talker.lines[4].when) == (text, ('completed_contract '+DRONES,))
        else:
            assert (talker.lines[0].text, talker.lines[0].when) == (text, ('finished_contract '+DRONES,))
            assert evaluate(talker, before_pay, Random(0)).text == text
        done = Facts(completed=frozenset({'vesper-first-thing', DRONES}), met=frozenset({slug}))
        assert evaluate(talker, done, Random(0)).text == text
        assert evaluate(talker, Facts(completed=frozenset({'vesper-first-thing'}), met=frozenset({slug})), Random(0)).text != text


def test_g1_validator_checks_the_hand_over_speech_and_the_receipt(content):
    job = content.contracts[ENVELOPE]
    deliver = job.stages[1]
    for bad, message in ((replace(deliver, speech_by='npc-nobody'), 'speech_by'),
                         (replace(deliver, speech_by=None), 'speech needs speech_by'),
                         (replace(deliver, receipt_line='two\nlines'), 'receipt_line')):
        tree = replace(content, contracts={**content.contracts, ENVELOPE: replace(job, stages=(job.stages[0], bad))})
        assert any(message in problem.message for problem in validate(tree)), message
    assert not validate(content)


def test_g1_a_jobs_actor_is_forgotten_once_it_leaves_active(content):
    """Technical lead (#379, review notes 7449428623 and 7449610544):
    `acted_by` drops a job once it is no longer active, so a commit that
    failed after an observe leaves nothing behind for long."""
    game, client, owner, pid = caller_after_first_thing(content)
    owner.state.engine.completed[pid].add(ENVELOPE)
    iid = take(game, client, owner, pid, LEDGER)
    progress = owner.state.engine.instances[iid].stages[0]
    target = progress.targets[0]
    draft = owner.state.fork()  # Observed, never written: as a failed commit leaves it.
    owner.observe(draft, Fact(pid, 'hack', 'entered', target, f'{target.core}:{target.room}',
                              f'{iid}:{progress.stage.id}:{progress.attempt}:entered:{target.room}',
                              instance=iid, stage=progress.stage.id, attempt=progress.attempt))
    assert owner.acted_by.get(iid) == pid
    game.step(2)
    assert owner.acted_by.get(iid) == pid  # Still active: kept.
    draft = owner.state.fork()
    owner.withdraw(draft, iid, pid)
    owner.write(draft)
    game.commit_commerce()
    assert owner.state.engine.instances[iid].state != 'active'
    game.step(2)
    assert iid not in owner.acted_by


IN_HAND = {ENVELOPE: "Take this to Nurse Okafor at the Wake Hall. Don't open it, sweetheart. It's about you, and it's dull.",
           LEDGER: ("The Plaza's Ledger has me down for a ration I never drew. Go in and look, sweetheart. It's the "
                    "city's core. Loud gets your name to the Precinct. Louder brings Wardens to wherever you're sitting."),
           DRONES: ("The letting office has three drones serving notices on the wrong doors. Mrs. Oduya's had four. "
                    "Stop them, sweetheart. They hit back.")}
# #316 stumble (a) (owner, 7500203438): with the envelope in hand, stage 1 has its own line.
STILL_SEALED = 'Okafor, at the Wake Hall, sweetheart. Still sealed, I hope.'


def in_hand(job: str, stage: int) -> str:
    return STILL_SEALED if (job, stage) == (ENVELOPE, 1) else IN_HAND[job]


WORK = {ENVELOPE: (0, 1), LEDGER: (0,), DRONES: (0,)}  # Each job's work stages, before turn-in.
FIRST_DONE = ("Good. That's a thing done. My forecast's sixty. Or jack in at my market board, go two east, "
              "and take it from my back room. Your choice, sweetheart.")


def test_g1_vespers_in_hand_lines_sit_after_her_job_in_hand_and_before_the_hook(content):
    """Owner-approved texts (7426472962, 7426492054): one in-hand line per night job,
    where her `job-in-hand-*` lines sit, after the after-run lines and before
    `first-done-hook` and `first-done`. No done lines. Gated on the job's open work
    stage (`contract_stage`), one line per stage as `job-in-hand-0..3` are (technical
    lead's ruling B, 7463711795)."""
    lines = content.dialogue['vesper'].lines
    ids = [line.id for line in lines]
    mine = [line for line in lines if line.id.startswith('night-in-hand-')]
    assert [(line.id, line.when, line.text, line.required) for line in mine] == [
        (f'night-in-hand-{job.split("-")[-1]}-{stage}', (f'contract_stage {job} {stage}',), in_hand(job, stage), True)
        for job in (ENVELOPE, LEDGER, DRONES) for stage in WORK[job]]
    at = ids.index(mine[0].id)
    assert ids[at-1] == 'job-in-hand-3' and ids[at:at+len(mine)] == [line.id for line in mine]
    assert max(i for i, lid in enumerate(ids) if lid.startswith('after-run-') and lid != 'after-run-anyone') < at
    assert at+len(mine) < ids.index('first-done-hook') < ids.index('first-done')


def said(content, **facts) -> str:
    return evaluate(content.dialogue['vesper'], Facts(met=frozenset({'vesper'}), **facts), Random(0)).text


DUE = {
    ENVELOPE: "You gave it to her? Did you see where she put it? Come on. Turn it in on the board. I'll show you my copy.",
    LEDGER: "Two entries? Here. Get your pay off the board. Let me dry a bit of the bar so you can show me.",
    DRONES: "There's something here for you. Two things, counting the money. Turn it in on the board, sweetheart.",
}


@pytest.mark.parametrize('job', [ENVELOPE, LEDGER, DRONES])
def test_g1_vesper_says_the_in_hand_line_while_the_work_is_open_and_invites_settlement_at_turn_in(content, job):
    """Ruling B (creative lead's check 7463698107 §1): while the job's work is open
    she says its line, over the hook a Halo run or the forecast would bring; with
    the work done and held for turn-in the experimental branch has a personal
    invitation in place of the old forecast prompt. Check the original prompt
    with only the first job paid, then each new invitation through live facts."""
    done = frozenset({'vesper-first-thing'})
    run = {'lat-tin-halo': {'at': 1.0, 'traced': False, 'took': 'nothing', 'said': False}}
    assert said(content, completed=done) == FIRST_DONE
    for stage in WORK[job]:
        assert said(content, completed=done, contracts={job: stage}) == in_hand(job, stage)
        assert said(content, completed=done, contracts={job: stage}, core_runs=run, got_forecast=True) == in_hand(job, stage)
    assert said(content, completed=done, contracts={job: len(WORK[job])}) == DUE[job]
    game, client, owner, pid = caller_after_first_thing(content)
    completed = owner.state.engine.completed[pid]
    for earlier in (ENVELOPE, LEDGER, DRONES)[:(ENVELOPE, LEDGER, DRONES).index(job)]:
        completed.add(earlier)
    iid = take(game, client, owner, pid, job)
    owner.game.players[pid].progress['met_talkers'] = ['vesper']  # Met her for the first job.
    vesper = content.dialogue['vesper']
    page = lambda: evaluate(vesper, game.core.dialogue.facts(client.session, vesper), Random(0)).text
    assert page() == IN_HAND[job]
    instance = owner.state.engine.instances[iid]
    instance.index, instance.state = len(instance.stages), 'complete'  # The work done, not yet turned in.
    assert page() == DUE[job]


def test_g1_vesper_says_take_this_as_she_hands_over_the_envelope_and_her_next_line_lights_the_mark_once(content):
    """Ruling C (creative lead's check 7463698107 §2): accepting on her Work board
    logs only "Contract accepted. Nobody can join it now." (ContractEngine.start),
    so the collect step carries her in-hand line as her speech, the carrier
    Okafor's line uses; "Objective recorded." follows it by its reading time.
    It counts as heard for her talker.

    #316 stumble (a) (technical lead's ruling, 7500203438): her stage-1 line is
    now its own owner-approved line ("Okafor, at the Wake Hall…"), unheard at
    the hand-over, so #376's mark lights once as the canon rule gives it
    (unheard lines only) and goes off once she has said it. Before, the
    stage-1 line repeated the hand-over speech, so the mark stayed off."""
    from tests.characters.test_316d_speech_mark import vesper_mark
    game, client, owner, pid = caller_after_first_thing(content)
    place(game, client, 'sodium-tin-halo', (34, 9))
    iid = take(game, client, owner, pid, ENVELOPE)
    assert ('Contract accepted. Nobody can join it now.', 'system') in log(client)
    assert not any(IN_HAND[ENVELOPE] in text for text, _ in log(client))  # Not on accept.
    collect = content.contracts[ENVELOPE].stages[0]
    assert (collect.speech, collect.speech_by) == (IN_HAND[ENVELOPE], 'npc-vendor-sodium-tin-halo-vesper')
    before = len(client.session.log_ring)
    owner.actions.perform(client.session, iid, owner.state.engine.instances[iid].stages[0].targets[0])
    wait_out_the_pace(game, client)
    lines = log(client)[before:]
    spoken = next(i for i, (text, kind) in enumerate(lines) if kind == 'speech' and text.endswith(': '+IN_HAND[ENVELOPE]))
    assert lines[spoken+1] == ('Objective recorded.', 'system'), lines
    assert owner.state.engine.instances[iid].index == 1
    assert IN_HAND[ENVELOPE] in owner.game.players[pid].progress['heard_lines']['vesper']
    assert vesper_mark(game, client)  # Her page's stage-1 line is new and unheard.
    vesper = next(a for a in game.core.world.zones['sodium-tin-halo'].actors.values()
                  if a.behaviour.get('template') == 'npc-vendor-sodium-tin-halo-vesper')
    place(game, client, 'sodium-tin-halo', (vesper.x-1, vesper.y))  # Off the counter: E talks to her.
    game.step(2)
    since = len(client.session.log_ring)
    act(game, client, Frame('key', {'k': 'e', 't': 0}))
    game.step(3)
    game.commit_commerce()
    assert any(kind == 'speech' and text.endswith(': '+STILL_SEALED) for text, kind in log(client)[since:])
    game.core.dialogue.close(client.session)
    game.step(2)
    assert not vesper_mark(game, client)  # Heard: once only.


def test_public_jack_is_a_street_lead_and_never_completes_the_ledger(content: ContentTree) -> None:
    game, client, owner, pid = caller_after_first_thing(content)
    owner.state.engine.completed[pid].add(ENVELOPE)
    iid = take(game, client, owner, pid, LEDGER)
    # The job exists on the street before its room can be visited.
    place(game, client, 'sodium-tin-halo', (10, 12))
    context = owner.game.sim.views[client.session.id]
    local = context.previous['body']['objective']
    assert local['place'] == 'Halo market board'
    assert local['marks'][0][:2] == [9, 14] and not local['route']
    # The market sign is public. Reaching it never pays for a visit.
    place(game, client, 'sodium-tin-halo', (8, 14))
    halo = context.previous['body']
    assert halo['jack_focus']['id'] == 'halo-market-board'
    assert halo['objective']['place'] == 'Halo market board'
    assert halo['objective']['marks'][0][:2] == [9, 14] and not halo['objective']['route']
    actor = owner.world.actors[pid]
    instance = owner.state.engine.instances[iid]
    assert owner.guide(instance, instance.stages[0], actor, {}).place == 'Halo market board'
    place(game, client, 'sodium-tin-halo', (9, 6))
    assert context.previous['body']['objective']['marks'] == local['marks']
    place(game, client, 'sodium-row', (16, 5))
    assert context.previous['body']['objective']['route'] == 'Meridian Plaza'
    place(game, client, 'core-plaza', (80, 31))
    street = context.previous['body']
    assert street['objective']['place'] == 'Public jack 4'
    assert street['objective']['marks'][0][:2] == [80, 30]
    assert street['jack_focus']['id'] == 'plaza-public-4'
    assert owner.state.engine.instances[iid].state == 'active'
    assert not owner.state.engine.instances[iid].stages[0].counts


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_walk_to_the_public_jack_in_the_room_without_connecting(content: ContentTree, size: tuple[int, int]) -> None:
    from tests.world.test_on_foot import Reader

    r = Reader(content, 'sodium-tin-halo', (34, 11), size=size, residents=True)
    owner = r.game.core.contracts
    owner.state.engine.completed.setdefault(r.actor.id, set()).update({'vesper-first-thing', ENVELOPE})
    iid = take(r.game, r.client, owner, r.actor.id, LEDGER)
    r.session.needs_full_view = True
    r.advance()
    assert r.display.body['objective']['marks'][0][:2] == [9, 14]
    r.go('.')
    assert r.avatar.walking
    for _ in range(160):
        r.advance()
        if not r.avatar.walking:
            break
    assert not r.avatar.walking and not r.avatar.travel
    assert r.actor.zone == 'sodium-tin-halo' and r.display.body['jack_focus']['id'] == 'halo-market-board'
    assert 'J jack in' in r.screen()
    assert r.actor.id not in r.game.core.lattice.presences
    assert owner.state.engine.instances[iid].state == 'active'
    r.go('j')
    r.advance()
    assert r.actor.id in r.game.core.lattice.presences


def test_unseen_drones_have_only_the_published_office_address(content: ContentTree) -> None:
    game, client, owner, pid = caller_after_first_thing(content)
    owner.state.engine.completed[pid].update({ENVELOPE, LEDGER})
    iid = take(game, client, owner, pid, DRONES)
    place(game, client, 'terraces-blocks', (45, 3))
    owner.scenes.reconcile()
    game.step(2)
    body = owner.game.sim.views[client.session.id].previous['body']
    assert body['objective']['place'] == 'Letting office'
    assert body['objective']['marks'][0][:2] == [103, 10]
    instance = owner.state.engine.instances[iid]
    stage = instance.stages[0]
    target = owner.scenes.unit(instance, stage, 0)
    drone = game.core.world.actors[target]
    actor = game.core.world.actors[pid]
    guide = owner.guide(instance, stage, actor, {'actors': []})
    assert guide.marks == ((103, 10),)
    assert owner.guide(instance, stage, actor, {'actors': [{'id': target}]}).marks == (drone.position,)
