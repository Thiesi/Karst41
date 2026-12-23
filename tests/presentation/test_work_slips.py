"""Private work slips in the live menu. No local estimate of settlement."""

from dataclasses import asdict, replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.door.cells import CellBuffer
from karst41.door.palette import Palette
from karst41.door.present.paint import Paint
from karst41.door.present.screen import render
from karst41.layout import compute
from karst41.server.contracts.panels import Panel
from karst41.server.players import Player
from karst41.server.protocol import Frame
from tests.character_helpers import place
from tests.server.test_316_g1_night_jobs import caller_after_first_thing, take
from tests.test_dialogue_runtime import open_talker, press

JOBS = ('vesper-first-thing', 'vesper-night-envelope', 'vesper-night-ledger', 'vesper-night-drones')


@pytest.fixture(scope='module')
def tree() -> ContentTree:
    return load_content(Path(__file__).parents[2] / 'src/karst41/content')


def test_no_copy_until_a_successful_write_and_no_second_payment(tree: ContentTree) -> None:
    game, client, owner, pid = caller_after_first_thing(tree)
    place(game, client, 'sodium-tin-halo', (34, 11))
    session, panels = client.session, owner.panels
    panel = Panel(1, 'vesper', 'vesper')
    panels.menus[session.id] = panel
    iid = take(game, client, owner, pid, JOBS[1])
    job = owner.state.engine.instances[iid]
    job.state, job.index = 'complete', len(job.stages)
    job.contributions.add(pid)

    def key(name: str) -> None:
        assert panels.input(session, Frame('key', {'k': name}), 3)

    def shown() -> str:
        return ' '.join(panels.body(session, panel)['detail'].split())

    secret = 'I saw this one choose to come back.'
    for fail in (True, False):
        key('t')
        key('y')
        assert secret not in shown()
        assert 'receipt' not in panels.body(session, panel)
        assert game.commit_commerce(error=fail)
        assert (secret in shown()) == (not fail)
        assert ('receipt' in panels.body(session, panel)) == (not fail)
    paid = panels.body(session, panel)
    assert '150 chits' in shown() and '200 XP' in shown()
    assert paid['receipt']['name'] == owner.game.players[pid].name
    assert {a['key'] for a in paid['actions']} == {'enter'}
    key('t')
    key('y')
    assert panels.input(session, Frame('intent', {'name': 'menu_cursor', 'args': {'delta': 1}}), 4)
    assert panels.body(session, panel) == paid
    assert not game.commit_commerce()
    key('enter')
    assert panels.body(session, panel)['rows'][0]['id'] == JOBS[2]
    key('b')
    assert session.id not in panels.menus
    key('q')
    key('d')
    panel = panels.menus[session.id]
    assert secret in shown()  # Read it later, away from the board.
    assert panels.body(session, panel)['rows'][0]['cells'][0] == 'Paid'
    assert 'Paid: 150 chits' in shown()
    assert 'receipt' not in panels.body(session, panel)


def test_returning_a_job_without_contributing_never_grants_a_copy(tree: ContentTree) -> None:
    game, client, owner, pid = caller_after_first_thing(tree)
    place(game, client, 'sodium-tin-halo', (34, 11))
    panel = Panel(1, 'vesper', 'vesper')
    iid = take(game, client, owner, pid, JOBS[1])
    job = owner.state.engine.instances[iid]
    job.state, job.index = 'complete', len(job.stages)
    for k in ('t', 'y'):
        owner.panels.act(client.session, panel, k, iid)
    game.commit_commerce()
    assert pid not in owner.state.engine.instances[iid].paid
    assert 'receipt' not in owner.panels.body(client.session, panel)
    panel.tab = 'done'
    filed = owner.panels.body(client.session, panel)
    assert 'choose to come back' not in filed['detail']
    assert filed['rows'][0]['cells'][0] == 'Unpaid'
    assert 'No payment on your copy.' in filed['detail']
    assert 'Paid:' not in filed['detail']


def test_four_distinct_returns_and_small_board_controls(tree: ContentTree) -> None:
    game, client, owner, pid = caller_after_first_thing(tree)
    owner.state.engine.completed[pid].clear()
    place(game, client, 'sodium-tin-halo', (34, 11))
    panel = Panel(1, 'vesper', 'vesper')
    palette = Palette(asdict(tree.palette), '256')
    paint = Paint(palette)
    paint.pictures.sources = tree.pictures
    seen = set()

    def screen(w: int, h: int) -> str:
        client.session.caps.update(width=w, height=h)
        b = owner.panels.body(client.session, panel)
        buf = CellBuffer(w, h, palette.style())
        render(buf, compute(w, h), paint, 'menu', b, [], b['hint'], 0., handle='Via界')
        assert buf.cells[-1][-1].glyph == ' '
        return buf.screen_text()

    for slug in JOBS:
        offer = owner.panels.body(client.session, panel)
        assert offer['rows'][0]['id'] == slug
        at_minimum = screen(80, 24)
        assert 'a solo' in at_minimum and 'Esc/B back' in at_minimum
        if owner.panels.body(client.session, panel)['pages'] > 1:
            assert 'page 1/' in at_minimum and '] more' in at_minimum
        iid = take(game, client, owner, pid, slug)
        job = owner.state.engine.instances[iid]
        job.state, job.index = 'complete', len(job.stages)
        job.contributions.add(pid)
        for k in ('t', 'y'):
            owner.panels.act(client.session, panel, k, iid)
        game.commit_commerce()
        seen.add(owner.panels.body(client.session, panel)['illustration'])
        for w, h in ((80, 24), (100, 24), (120, 36), (132, 50)):
            page = ' '.join(screen(w, h).split())
            assert 'PAID / Noor' in page, (slug, w, h)
            assert 'work board' in page and 'Esc/B leave' in page
            assert 'Paid:' in page and 'chits' in page
            assert tree.contracts[slug].name in page
        owner.panels.act(client.session, panel, 'enter', iid)
    assert len(seen) == len(JOBS)


@pytest.mark.parametrize(('archetype', 'chits'), [(1, 200), (3, 220)])
def test_3_2_9_1_pencil_marks_follow_the_actual_price_and_stage(
    tree: ContentTree, archetype: int, chits: int,
) -> None:
    game, client, owner, pid = caller_after_first_thing(tree, archetype=archetype)
    owner.state.engine.completed[pid].clear()
    place(game, client, 'sodium-tin-halo', (34, 11))
    panel = Panel(1, 'vesper', 'vesper')
    session = client.session
    palette = Palette(asdict(tree.palette), '16')
    paint = Paint(palette)
    paint.pictures.sources = tree.pictures
    for slug in JOBS:
        job = tree.contracts[slug]
        session.caps.update(width=80, height=24)
        board = owner.panels.body(session, panel)
        if slug == JOBS[0]:
            assert f'Your solo reward: {chits} chits' in board['detail']
            assert ('200 base + 20 negotiated' in board['detail']) == (chits == 220)
        if slug == JOBS[2]:
            assert board['illustration'] == 'slip-query'
        assert 'stub' not in board and job.signing
        iid = take(game, client, owner, pid, slug)
        current = owner.state.engine.instances[iid]
        for n, stage in enumerate(job.stages):
            current.index = n
            note = job.signing.notes[stage.id]
            for w, h in ((80, 24), (83, 25), (100, 24), (120, 36), (132, 50)):
                session.caps.update(width=w, height=h)
                b = owner.panels.body(session, panel)
                assert b['page'] == b['pages'] == 1, (slug, n, w, h)
                assert b['rows'][0]['cells'][0].startswith('Signed')
                assert b['stub'][b['hand']] == note
                assert not (set(job.signing.notes.values()) - {note}).intersection(b['stub'])
                assert 'Action: 0 s' not in b['detail']
                if slug == JOBS[2]:
                    assert b['illustration'] == 'slip-query'
                    assert 'J at public jack 4' in b['detail']
                buf = CellBuffer(w, h, palette.style())
                layout = compute(w, h)
                render(buf, layout, paint, 'menu', b, [], b['hint'], 0., handle='Via界')
                screen = buf.screen_text()
                assert 'Esc/B back' in screen and 'w withdraw' in screen
                area = layout.menu_for(True).detail
                rows = screen.splitlines()[area.y:area.bottom]
                text = ' '.join(' '.join(row[area.x:area.right] for row in rows).split())
                assert 'Next:' in text and 'Noor alone.' in text
                for field in ('Your reward:', 'chits', 'XP', 'Signed by'):
                    assert field in text
                if slug == JOBS[2]:
                    assert 'Halo market board' in text and 'Core uplink' in text
                    assert 'five right to the Ledger.' in text
                if w == 80 and slug == JOBS[2]:
                    assert 'DISPUTED' in text
                if w == 80 and slug == JOBS[3]:
                    assert 'Progress: 0/3' in text and 'The drones hit back.' in text
        current.state, current.index = 'complete', len(current.stages)
        current.contributions.add(pid)
        assert owner.panels.body(session, panel)['illustration'] == job.illustration
        for key in ('t', 'y'):
            owner.panels.act(session, panel, key, iid)
        assert game.commit_commerce()
        if slug == JOBS[0]:
            assert f'Paid: {chits} chits' in owner.panels.body(session, panel)['detail']
        owner.panels.act(session, panel, 'enter', iid)


def test_slips_are_checked_by_the_installed_content_validator() -> None:
    broken = load_content(Path(__file__).parents[2] / 'src/karst41/content')
    slug = JOBS[2]
    signing = broken.contracts[slug].signing
    assert signing
    bad = replace(broken.contracts[slug].personal_lines[0], paragraph=0, replies=('missing',))
    broken.contracts[slug] = replace(broken.contracts[slug], illustration='missing-drawing',
                                     personal_lines=(bad, bad),
                                     leads={'audit': replace(broken.contracts[slug].leads['audit'],
                                                              shortcuts={'sodium-tin-halo': 'vesper'})},
                                     pitch=('bad\nline',), afterword=(' ',),
                                     signing=replace(signing, notes={'later': 'bad'},
                                                     sealed='no-seal', unpaid=''))
    errors = str(validate(broken))
    for label in ('missing-drawing', 'pitch', 'afterword', 'signing note', 'no-seal',
                  'public jack', 'settlement lines', 'duplicate personal line', 'a personal line needs a short',
                  'saved replies from this speaker'):
        assert label in errors


def test_handwriting_belongs_to_the_paid_reader_and_their_last_saved_line(tree: ContentTree) -> None:
    game, client, owner, pid = caller_after_first_thing(tree)
    owner.state.engine.completed[pid].update(JOBS[:-1])
    place(game, client, 'sodium-tin-halo', (34, 11))
    session, panels, slug = client.session, owner.panels, JOBS[-1]
    panel = Panel(1, 'vesper', 'vesper')
    panels.menus[session.id] = panel
    iid = take(game, client, owner, pid, slug)

    def send(frame: Frame) -> None:
        assert panels.input(session, frame, 2)

    def key(name: str) -> None:
        send(Frame('key', {'k': name}))

    def readers() -> set[str]:
        return {did for did in ('stairwell-c-oduya', 'dolf', 'okafor')
                for o in game.core.dialogue.offers(session, tree.dialogue[did]) if o.ref == 'ask-copy'}

    with pytest.raises(ValueError):
        panels.paper(pid, iid)
    job = owner.state.engine.instances[iid]
    job.state, job.index = 'complete', len(job.stages)
    job.contributions.add(pid)
    key('t')
    key('y')
    game.commit_commerce()
    assert not readers()
    key('p')
    key('b')
    assert panels.body(session, panel)['receipt'] and not game.commit_commerce()
    key('p')
    key('enter')
    assert not readers() and game.commit_commerce(error=True)
    assert not readers()
    key('enter')
    game.commit_commerce()
    assert readers() == {'stairwell-c-oduya'}
    body = panels.body(session, panel)
    assert 'Mrs. Oduya' in body['detail']
    old = body['rows'][body['cursor']]['id']
    send(Frame('intent', {'name': 'menu_cursor', 'args': {'delta': 1}}))
    send(Frame('intent', {'name': 'menu_select', 'args': {'key': 'enter', 'row': old},
                          'request_id': 'ink-1', 'expected_revision': session.view_revision}))
    assert not game.commit_commerce()  # A delayed key cannot sign the next line.
    key('enter')
    assert readers() == {'stairwell-c-oduya'}
    game.commit_commerce()
    assert readers() == {'okafor'}
    key('enter')  # Put it down.
    key('escape')
    key('q')
    key('d')
    panel = panels.menus[session.id]
    assert 'Nurse' in panels.body(session, panel)['detail']
    key('p')
    send(Frame('intent', {'name': 'menu_cursor', 'args': {'delta': 1}}))
    key('enter')
    game.commit_commerce()
    assert readers() == {'dolf'}
    assert owner.game.players[pid].progress['inscriptions'] == {slug: 'debt'}
    assert len(owner.state.engine.claims) == 1


@pytest.mark.parametrize("line,zone,tile,answer,greeting", [
    (0, "terraces-blocks", (69, 26), "Two knocks", "take the coat off"),
    (1, "vatside-wake-hall", (35, 17), "Spread your fingers", "Wash up to the elbow"),
    (2, "sodium-tin-halo", (24, 7), "forty shirts", "behind the bar"),
])
def test_13_4_share_only_once_after_the_receipt(
    tree: ContentTree, line: int, zone: str, tile: tuple[int, int], answer: str, greeting: str,
) -> None:
    game, client, owner, pid = caller_after_first_thing(tree)
    session, talk = client.session, game.core.dialogue
    p = game.core.characters.players[pid]
    slug = JOBS[-1]
    job = tree.contracts[slug]
    note = job.inscriptions[line]
    p.progress["inscriptions"] = {slug: note.id}
    place(game, client, zone, tile)
    assert not any(o.ref == note.exchange for o in talk.offers(session, tree.dialogue[note.reader]))
    owner.state.engine.completed[pid].add(slug)
    before = p.chits_hand, dict(p.standing), list(p.inventory)
    open_talker(game, client)
    assert talk.menus[session.id].contact.talker == note.reader
    for error in (True, False):
        press(game, client, "m")
        assert owner.panels.annotation(pid, note) == note.lead
        assert answer not in talk.menus[session.id].line
        assert game.commit_commerce(error=error)
        assert owner.panels.annotation(pid, note) == (note.lead if error else note.memory)
    assert answer in talk.menus[session.id].line
    assert Player.from_record(p.record()).progress["told"][note.reader] == [note.exchange]
    assert not any(o.ref == note.exchange for o in talk.offers(session, tree.dialogue[note.reader]))
    press(game, client, "m")
    assert not game.commit_commerce()
    press(game, client, "b")
    p.progress["inscriptions"][slug] = job.inscriptions[(line+1) % 3].id
    open_talker(game, client)
    assert greeting in talk.menus[session.id].line
    assert (p.chits_hand, p.standing, p.inventory) == before


@pytest.mark.parametrize("talker,ref,core,source,asset", [
    ("okafor", "finger", "lat-wake-hall", "decant-record", "lattice-training-record"),
    ("vesper", "archive", "lat-tin-halo", "halo-contract-archive", "lattice-halo-contract-archive"),
])
def test_13_4_questions_follow_the_readers_copy(
    tree: ContentTree, talker: str, ref: str, core: str, source: str, asset: str,
) -> None:
    game, client, _, pid = caller_after_first_thing(tree)
    p = game.core.characters.players[pid]

    def available() -> bool:
        return any(o.ref == ref for o in game.core.dialogue.offers(client.session, tree.dialogue[talker]))

    assert not available()
    key = f"origin:{core}:{source}:identity:{p.bbs_user_id}"
    p.progress["lattice_receipts"] = {key: "unit"}
    assert not available()
    p.progress["lattice_records"] = {asset: "some other unit"}
    assert not available()
    p.progress["lattice_records"][asset] = "unit"
    assert available()
    p.progress["lattice_receipts"] = {key + ":mission:1": "unit"}
    assert not available()


def test_13_4_no_early_memories_or_private_sources(tree: ContentTree) -> None:
    job = tree.contracts[JOBS[-1]]
    note = replace(job.inscriptions[0], reader="okafor")
    node = tree.dialogue["okafor"]
    bad = replace(node.offers[0], when=("copied lat-tin-halo back-door",))
    broken = replace(tree, contracts={**tree.contracts, job.id: replace(job, inscriptions=(note,))},
                     dialogue={**tree.dialogue, node.id: replace(node, offers=(bad, *node.offers[1:]))})
    errors = str(validate(broken))
    assert "one-time exchange" in errors and "no permanent text" in errors


def test_signature_needs_broker_and_can_be_refused_at_either_end(tree: ContentTree) -> None:
    game, client, owner, pid = caller_after_first_thing(tree)
    owner.state.engine.completed[pid].clear()
    session, panels = client.session, owner.panels
    session.caps.update(width=80, height=24)
    palette = Palette(asdict(tree.palette), '16')
    paint = Paint(palette)
    paint.pictures.sources = tree.pictures

    def key(name: str) -> None:
        assert panels.input(session, Frame('key', {'k': name}), 3)

    def shown() -> str:
        b = panels.body(session, panels.menus[session.id])
        buf = CellBuffer(80, 24, palette.style())
        render(buf, compute(80, 24), paint, 'menu', b, [], b['hint'], 0., handle='Via界')
        return buf.screen_text()

    def public() -> None:
        place(game, client, 'sodium-tin-halo', (9, 7))
        panels.menus[session.id] = Panel(1, 'halo-contract-board', 'vesper')

    for slug in JOBS:
        public()
        board = panels.body(session, panels.menus[session.id])
        assert 'far end of the bar' in ' '.join(board['detail'].split())
        assert not {a['key'] for a in board['actions']} & {'a', 'c'}
        key('a')
        assert not owner.proposals
        key('escape')
        place(game, client, 'sodium-tin-halo', (34, 11))
        panels.menus[session.id] = Panel(1, 'vesper', 'vesper')
        key('a')
        paper = shown()
        assert 'SIGN' in paper and 'y sign' in paper and 'Esc/B cancel' in paper
        assert 'No one can join later.' in ' '.join(paper.split())
        if slug == JOBS[0]:
            assert '+5 with every faction' in paper
        key('escape')
        assert not owner.proposals and not game.commit_commerce()
        key('a')
        key('y')
        assert game.commit_commerce()
        key('escape')
        iid, job = next((i, j) for i, j in owner.state.engine.instances.items() if j.template == slug)
        job.state, job.index = 'complete', len(job.stages)
        job.contributions.add(pid)
        public()
        actor = owner.game.combat.actor(owner.game.players[pid])
        assert owner.turnin_guide(job, actor).marks == ((34, 10),)
        key('t')
        assert 'y turn in' in shown() and 'COLLECT' in shown()
        key('b')
        assert not job.paid and not game.commit_commerce()
        key('t')
        key('y')
        assert game.commit_commerce()
        assert pid in owner.state.engine.instances[iid].paid
        assert 'PAID' in shown()
        key('escape')


def test_drawer_waits_for_the_handover_and_for_the_right_focus(tree: ContentTree) -> None:
    game, client, owner, pid = caller_after_first_thing(tree)
    place(game, client, 'sodium-tin-halo', (34, 9))
    iid = take(game, client, owner, pid, JOBS[1])
    s, talk = client.session, game.core.dialogue

    def advance() -> None:
        for _ in range(10):
            game.step()
            game.commit_commerce()
            game.frames_for(client)

    owner.actions.perform(s, iid, owner.state.engine.instances[iid].stages[0].targets[0])
    advance()
    hall = game.core.world.zones['vatside-wake-hall']
    nurse = next(a for a in hall.actors.values() if a.behaviour.get('template') == 'npc-cast-okafor')
    place(game, client, hall.id, (nurse.x+1, nurse.y))
    advance()
    view = game.core.characters.sim.street_body
    assert view(s)['focus']['verb'] == 'hand over'
    assert view(s)['street']['scene'] != 'scene-spares'
    assert not any(o.ref == 'ask-drawer' for o in talk.offers(s, tree.dialogue['okafor']))
    client.send(Frame('key', {'k': 'e', 't': 0}))
    advance()
    assert owner.state.engine.instances[iid].state == 'complete'
    frame = view(s)
    assert frame['focus']['id'] == nurse.id
    assert frame['street']['scene'] == 'scene-spares'
    assert 'E then D' in frame['street']['glance']
    assert s.id not in talk.menus  # No automatic conversation.
    for missing in ({'focus': None}, {'focus': {**frame['focus'], 'label': 'Somebody'}},
                    {'focus': {**frame['focus'], 'verb': 'hand over'}}):
        blank = {**frame, **missing, 'street': {'people': frame['street']['people']}}
        talk.invite(s, blank)
        assert not blank['street'].get('scene')
    place(game, client, 'sodium-tin-halo', (34, 11))
    owner.claim(iid, pid)
    assert game.commit_commerce()
    assert JOBS[1] in owner.state.engine.completed[pid]
    assert any(o.ref == 'ask-drawer' for o in talk.offers(s, tree.dialogue['okafor']))
    advance()
    assert view(s)['street']['scene'] != 'scene-spares'
    talk.forget(s)
    assert s.id not in talk.street_facts
