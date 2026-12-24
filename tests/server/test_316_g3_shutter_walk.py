"""#316 G3: the walk to the shutter (technical lead's build notes 7465742567).

Owner-approved texts (creative lead's 7426637601, approved 7426667659 (1)),
copied byte-exact. Tiles: the presentation lead's 7466048863 with the
technical lead's rulings 7466074449; final tag tiles 7466597889 (tag 1
re-picked, tag 3 one tile south of the first pick, which sat under a sign letter).
"""

from __future__ import annotations

from collections import deque
from dataclasses import replace
from pathlib import Path
from random import Random

import pytest

from karst41.content.loader import load_content
from karst41.content.validate import validate
from karst41.server.dialogue import Facts, evaluate
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
FIRST_JOB = 'vesper-first-thing'
TAGS = {'row-unmoored-tag-1': ((75, 11), "An Unmoored tag, fresh paint: an arrow up the street, and a door with a line through it. Somebody's map. Not yours yet."),
        'row-unmoored-tag-2': ((84, 4), "A tag around the terminal's frame: a small open mouth, and 99 beside it. Somebody wants this one read."),
        'row-unmoored-tag-3': ((94, 3), 'The last tag before the shutter: CONTRACTOR, in Unmoored hand, and an arrow into the steel.')}
C14 = 'lat-sodium-row-c14'
FRAGMENT = ("Old Works Edge, they call this cell. Flattering. The real edge is further on, and it's shut tonight. "
            "I just get left places, kid. //99")
LOOKOUT = 'row-unmoored-lookout'
LINES = [('marked', ('marked',), 'Red name at our shutter. Walk back up the street. Slowly.'),
         ('member', ('member_of unmoored',), 'Not tonight. Not even for us.'),
         ('enemy', ('enemy_of_me',), 'Truce holds. Walk on.'),
         ('greeting-first', ('visits_below 1',), "End of the Row. The shutter's ours, and it stays down tonight."),
         ('greeting', (), 'Still down. It was down a minute ago too.')]
ASKS = [('ask-behind', "Ask what's behind it", "What's behind the shutter?", ('not_marked',),
         'Contractor Street. Old Works. Ours. Not tonight.'),
        ('ask-99', 'Ask about Ninety-Nine', "Who's Ninety-Nine?", ('completed_contract vesper-first-thing', 'not_marked'),
         "A voice on our wire. Was a runner. That's all we say about it. Talks better than most of us, mind."),
        ('noise', "What was that noise at the Works?", "What was all that noise at the Old Works?",
         ('not_marked',), "Put your ear to the shutter. Nothing, is there? It's on the wire. "
         "Every third door's got a cable coming out of it. Try the third jack on the Row.")]
POST, SHUTTER = (97, 5), (96, 2)


@pytest.fixture(scope='module')
def content():
    return load_content(ROOT/'src/karst41/content')


def objects(content) -> dict:
    return {obj.id: obj for obj in content.zones['sodium-row'].meta.objects}


# --- the texts, word for word, in their carriers -------------------------------

def test_g3_three_unmoored_tags_carry_the_approved_looks(content):
    found = {oid: obj for oid, obj in objects(content).items() if oid.startswith('row-unmoored-tag-')}
    assert {oid: (obj.tile, obj.params['look']) for oid, obj in found.items()} == TAGS
    assert all(obj.kind == 'fixture' and obj.params['name'] == 'Unmoored tag' and not obj.essential
               for obj in found.values())


def test_g3_the_c14_fragment_is_the_approved_text_gated_on_the_first_job(content):
    cells = {cell.id: cell for cell in content.sectors['lat-sodium-row'].cells}
    assert (cells[C14].note, cells[C14].note_when) == (FRAGMENT, ('completed_contract vesper-first-thing',))
    assert [cid for cid, cell in cells.items() if cell.note] == [C14]


def test_g3_the_lookout_says_five_lines_and_three_asks_in_file_order(content):
    talker = content.dialogue[LOOKOUT]
    assert (talker.name, talker.faction, talker.terminal, talker.machine_mind) == ('Unmoored lookout', 'unmoored', False, False)
    assert talker.title == 'At the Old Works shutter'  # Creative lead's proposal (#316 7466507243), for the owner.
    page = [(line.id, line.when, line.text) for line in talker.lines if line.required]
    assert page == LINES
    answers = {line.id: line.text for line in talker.lines if not line.required}
    assert [(o.ref, o.label, o.asks, o.when, answers[o.ref]) for o in talker.offers] == ASKS
    assert all(o.kind == 'ask' for o in talker.offers)
    npc = content.npcs['npc-row-unmoored-lookout']
    assert (npc.name, npc.faction, npc.dialogue) == ('Unmoored lookout', 'unmoored', LOOKOUT)
    spawner = next(sp for sp in content.zones['sodium-row'].meta.spawners if sp.id == LOOKOUT)
    assert (spawner.npc, spawner.count, [post.tile for post in spawner.posts]) == ('npc-row-unmoored-lookout', 1, [POST])


@pytest.mark.parametrize('facts, expected', [
    ({'marked': True}, 'marked'),
    ({'member': True}, 'member'),
    ({'enemy': True}, 'enemy'),
    ({'visits': 0}, 'greeting-first'),
    ({'visits': 1}, 'greeting'),
])
def test_g3_every_lookout_line_is_reachable(content, facts, expected):
    talker = content.dialogue[LOOKOUT]
    kwargs = {'met': frozenset({LOOKOUT}), 'visits': {LOOKOUT: facts.get('visits', 1)}}
    if facts.get('marked'):
        kwargs['marked'] = True
    if facts.get('member'):
        kwargs['faction'] = 'unmoored'
    if facts.get('enemy'):
        kwargs['enemy'] = True
    chosen = evaluate(talker, Facts(**kwargs), Random(0))
    assert chosen.id == expected, (facts, chosen.id)


def test_g3_the_new_fields_are_validated(content):
    sector = content.sectors['lat-sodium-row']
    def with_cell(**changes):
        cells = tuple(replace(cell, **changes) if cell.id == C14 else cell for cell in sector.cells)
        return replace(content, sectors={**content.sectors, 'lat-sodium-row': replace(sector, cells=cells)})
    assert not validate(content)
    assert any('a cell note is one line' in str(e) for e in validate(with_cell(note='Two\nlines.')))
    assert any('a cell note is one line' in str(e) for e in validate(with_cell(note='')))
    assert any('note_when: visits_below needs a talker' in str(e) for e in validate(with_cell(note_when=('visits_below 2',))))
    assert any('no-such-job' in str(e) for e in validate(with_cell(note_when=('completed_contract no-such-job',))))


# --- in play -------------------------------------------------------------------

def street(done: bool = True, *, spawners: bool = False):
    content = load_content(ROOT/'src/karst41/content')
    if not spawners:
        content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    game = HeadlessServer(content, character_state={})
    caller = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'G3'})
    create(game, caller, archetype=0, card='none', name='Noor')
    pid = caller.session.player_id
    game.core.contracts.game.players[pid].progress['wake_combat'] = 'skipped'
    if done:
        game.core.contracts.state.engine.completed.setdefault(pid, set()).add(FIRST_JOB)
    game.commit_commerce()
    return game, caller, pid


def logged(caller, since: int = 0) -> list[str]:
    return [ln['text'] for ln in list(caller.session.log_ring)[since:]]


def press(game, caller, key: str, steps: int = 3) -> None:
    act(game, caller, Frame('key', {'k': key, 't': 0}))
    game.step(steps)
    game.commit_commerce()


def focus(game, caller, tile) -> str | None:
    place(game, caller, 'sodium-row', tile)
    avatar = game.core.characters.sim.avatars[caller.session.user_id]
    value = game.core.characters.sim.interaction_target(avatar).value
    return getattr(getattr(value, 'spec', None), 'id', None)


def test_g3_e_at_84_3_still_reaches_the_row_3_terminal_not_tag_2():
    """Tag 2 is in reach at (84,3), the terminal's only approach; the terminal
    wins on the id sort (simulation.py:178-180). This fails if the tag's id
    ever sorts before `row-public-3`."""
    game, caller, _ = street()
    assert focus(game, caller, (84, 3)) == 'row-public-3'
    assert focus(game, caller, (84, 5)) == 'row-unmoored-tag-2'


def test_g3_every_tile_beside_both_tag_3_and_the_shutter_reaches_the_shutter():
    game, caller, _ = street()
    zone = game.core.world.zones['sodium-row']
    tag = TAGS['row-unmoored-tag-3'][0]
    both = [(x, y) for x in range(tag[0]-1, tag[0]+2) for y in range(tag[1]-1, tag[1]+2)
            if max(abs(x-SHUTTER[0]), abs(y-SHUTTER[1])) <= 1 and (x, y) != SHUTTER and zone.passable((x, y))]
    assert both  # (95,2), (95,3) and (95,4)'s row as the map has them.
    assert {tile: focus(game, caller, tile) for tile in both} == {tile: 'boundary-oldworks-main' for tile in both}


@pytest.mark.parametrize('oid', sorted(TAGS))
def test_g3_each_tag_logs_its_look_on_e(oid):
    game, caller, _ = street()
    zone = game.core.world.zones['sodium-row']
    x, y = TAGS[oid][0]
    tile = next(t for t in ((x, y+1), (x-1, y), (x+1, y), (x-1, y+1), (x+1, y+1), (x, y-1), (x-1, y-1), (x+1, y-1))
                if zone.passable(t) and focus(game, caller, t) == oid)
    place(game, caller, 'sodium-row', tile)
    since = len(caller.session.log_ring)
    press(game, caller, 'e')
    assert logged(caller, since) == [TAGS[oid][1]]


def test_g3_the_lookout_stands_on_his_post_and_leaves_the_shutter_way_open():
    game, caller, _ = street(spawners=True)
    place(game, caller, 'sodium-row', (88, 8))
    game.step(40)
    zone = game.core.world.zones['sodium-row']
    lookouts = [a for a in zone.actors.values() if a.behaviour.get('template') == 'npc-row-unmoored-lookout']
    assert [a.position for a in lookouts] == [POST]
    blocked = {a.position for a in zone.actors.values()}
    start, goals = (88, 8), {(SHUTTER[0]+dx, SHUTTER[1]+dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)} - {SHUTTER}
    seen, queue = {start}, deque([start])
    while queue:
        x, y = queue.popleft()
        for n in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
            if n not in seen and zone.passable(n) and n not in blocked:
                seen.add(n)
                queue.append(n)
    assert goals & seen, 'no free path from the room opening to the shutter'
    assert POST not in goals and SHUTTER not in blocked


def lattice_route(game, start: str, goal: str) -> list[str]:
    cells = game.core.lattice.sectors.cells['lat-sodium-row']
    back, queue = {start: None}, deque([start])
    while queue:
        cid = queue.popleft()
        for n in cells[cid].neighbours:
            if n in cells and n not in back and cells[n].access_kind == 'public':
                back[n] = cid
                queue.append(n)
    route, at = [], goal
    while at != start:
        route.append(at)
        at = back[at]
    return route[::-1]


def walk_to(game, caller, goal: str) -> None:
    lattice = game.core.lattice
    presence = lattice.presences[caller.session.player_id]
    for cid in lattice_route(game, presence.cell, goal):
        lattice.move(caller.session, 'lat-sodium-row', cid)
        for _ in range(400):
            game.step()
            game.commit_commerce()
            if presence.cell == cid and not presence.destination:
                break
        assert presence.cell == cid


def jack_in_at_row_3(game, caller) -> None:
    place(game, caller, 'sodium-row', (84, 3))
    game.commit_commerce()
    press(game, caller, 'j', 20)
    assert caller.session.player_id in game.core.lattice.presences


def test_g3_the_c14_fragment_comes_once_on_entering_after_the_first_job_and_is_saved():
    game, caller, pid = street()
    jack_in_at_row_3(game, caller)
    since = len(caller.session.log_ring)
    walk_to(game, caller, C14)
    lines = logged(caller, since)
    assert lines.count(FRAGMENT) == 1
    assert lines[lines.index(FRAGMENT)-1] == 'You enter Old Works Edge.'
    player = game.core.contracts.game.players[pid]
    assert player.progress['cell_notes'] == ['lat-sodium-row:'+C14]
    assert player.record()['progress']['cell_notes'] == ['lat-sodium-row:'+C14]
    away = next(n for n in game.core.lattice.sectors.cells['lat-sodium-row'][C14].neighbours
                if game.core.lattice.sectors.cells['lat-sodium-row'][n].access_kind == 'public')
    walk_to(game, caller, away)
    since = len(caller.session.log_ring)
    walk_to(game, caller, C14)
    assert FRAGMENT not in logged(caller, since)


def test_g3_before_the_first_job_c14_says_nothing_and_marks_nothing():
    game, caller, pid = street(done=False)
    jack_in_at_row_3(game, caller)
    since = len(caller.session.log_ring)
    walk_to(game, caller, C14)
    assert 'You enter Old Works Edge.' in logged(caller, since) and FRAGMENT not in logged(caller, since)
    assert 'cell_notes' not in game.core.contracts.game.players[pid].progress


def test_g3_all_asks_open_as_gated(content):
    from karst41.server.dialogue import matches
    talker = content.dialogue[LOOKOUT]
    offers = {offer.ref: offer.when for offer in talker.offers}
    def open_(ref, **facts):
        return matches(offers[ref], talker, Facts(met=frozenset({LOOKOUT}), **facts))
    assert open_('noise') and not open_('noise', marked=True)
    assert open_('ask-behind') and not open_('ask-behind', marked=True)
    assert not open_('ask-99') and open_('ask-99', completed=frozenset({FIRST_JOB}))
    assert not open_('ask-99', completed=frozenset({FIRST_JOB}), marked=True)
