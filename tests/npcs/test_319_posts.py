"""#319 (Row 1b): residents hold authored posts; the five bars sell.

Posts are holding only in this step (the round-4 demo's `Post`, without
errands, swaps or hold times, which are step 5): each post is one person's
home, where they spawn and stay. The eight round-3 sets stand where the
creative lead staged them (7244882477) on the shipped map.
"""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.content.schema import Post, Spawner
from karst41.content.validate import validate
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.harness import HeadlessServer
from tests.test_dialogue_runtime import press

ROW = 'sodium-row'
# Spawner -> (template, [(home tile, seated)]), as staged in the round-4 demo.
STAGED = {
    'upstairs-halvard': ('npc-row-halvard-offduty', [((12, 6), True)]),
    'upstairs-sablier': ('npc-row-sablier-offduty', [((9, 6), True)]),
    'long-shift-crew': ('npc-row-kestrel-crew', [((27, 4), True), ((34, 9), False)]),
    'quarter-tone-listeners': ('npc-row-choir-listener', [((40, 6), True), ((39, 9), False)]),
    'clause-regulars': ('npc-row-clause-regular', [((55, 5), True), ((56, 9), False)]),
    'spare-parts-runners': ('npc-row-unmoored-runner', [((73, 5), True), ((71, 9), False)]),
    'card-court-players': ('npc-row-card-player', [((49, 18), True), ((55, 18), True)]),
    'halo-doorstep-1': ('npc-row-halo-doorstep', [((86, 11), False)]),  # #340: side by side, north wall.
    'halo-doorstep-2': ('npc-row-roll', [((87, 11), False)]),
    'row-unmoored-lookout': ('npc-row-unmoored-lookout', [((97, 5), False)]),  # #316 G3: by the shutter.
}
BARS = {'row-bar-1': ('row-upstairs', 'con_row_amber'), 'row-bar-2': ('row-long-shift', 'con_row_shift'),
        'row-bar-3': ('row-quarter-tone', 'con_row_low_note'), 'row-bar-4': ('row-clause', 'con_row_tally'),
        'row-bar-5': ('row-spare-parts', 'con_row_coolant')}


@pytest.fixture(scope='module')
def content():
    return load_content(Path(__file__).parents[2]/'src/karst41/content')


def with_spawners(content, zone_id: str, spawners) -> object:
    tree = deepcopy(content)
    zone = tree.zones[zone_id]
    tree.zones[zone_id] = replace(zone, meta=replace(zone.meta, spawners=tuple(spawners)))
    return tree


def problems(tree) -> list[str]:
    return [p.message for p in validate(tree)]


def residents(game: HeadlessServer) -> dict[str, list]:
    zone = game.core.world.zones[ROW]
    found: dict[str, list] = {}
    for actor in zone.actors.values():
        if actor.behaviour.get('posted'):
            found.setdefault(actor.behaviour['spawner'], []).append(actor)
    return found


def row(content, *, only_posted: bool = False):
    tree = content
    if only_posted:
        tree = with_spawners(content, ROW, [s for s in content.zones[ROW].meta.spawners if s.posts])
    game = HeadlessServer(tree, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Row', 'node_name': '319'})
    create(game, client, card='none')
    place(game, client, ROW, (40, 12))
    game.step(30)  # The spawners fill the street.
    return game, client


def test_319_all_the_sets_are_staged_on_their_posts(content):
    spawners = {s.id: s for s in content.zones[ROW].meta.spawners if s.posts}
    assert {sid: (s.npc, [(p.tile, p.seated) for p in s.posts]) for sid, s in spawners.items()} == STAGED
    assert sum(s.count for s in spawners.values()) == 15  # #316 G3 adds the lookout.
    assert all(s.count == len(s.posts) for s in spawners.values())
    # Main's other Row people are unchanged by this step.
    others = {s.id: s.npc for s in content.zones[ROW].meta.spawners if not s.posts}
    assert others == {'sable-enforcer': 'npc-sable-enforcer', 'sodium-regular': 'npc-sodium-regular',
                      'plainclothes-warden': 'npc-plainclothes-warden', 'cast-solenne': 'npc-cast-solenne'}


def test_319_each_resident_spawns_on_its_own_post_and_holds_it(content):
    game, _ = row(content)
    found = residents(game)
    assert {sid: sorted(a.position for a in actors) for sid, actors in found.items()} == {
        sid: sorted(tile for tile, _ in posts) for sid, (_, posts) in STAGED.items()}
    before = {a.id: a.position for actors in found.values() for a in actors}
    game.step(200)
    assert {a.id: a.position for actors in residents(game).values() for a in actors} == before


def test_319_holding_draws_no_rng_and_does_no_movement_work(content):
    """Only posted people on the Row: once they stand on their posts, the
    zone's random stream doesn't move and no move cooldown is ever set."""
    game, _ = row(content, only_posted=True)
    zone = game.core.world.zones[ROW]
    state = zone.rng.getstate()
    game.step(200)
    assert zone.rng.getstate() == state
    assert not any('move' in a.cooldowns for a in zone.actors.values() if a.behaviour.get('posted'))


def test_319_a_resident_moved_off_its_post_walks_back(content):
    game, _ = row(content, only_posted=True)
    runner = next(a for a in residents(game)['spare-parts-runners'] if a.position == (71, 9))
    game.core.world.enter(runner, ROW, (66, 12))
    game.step(200)
    assert runner.position == (71, 9)


def test_319_a_fallen_resident_returns_to_the_post_it_owns(content):
    """A resident away from its post still owns it: a respawn of the other
    member of the crowd never takes it."""
    game, _ = row(content, only_posted=True)
    crew = residents(game)['long-shift-crew']
    away = next(a for a in crew if a.position == (34, 9))
    fallen = next(a for a in crew if a is not away)
    seat = fallen.position
    game.core.world.enter(away, ROW, (40, 13))
    away.behaviour['home'] = (34, 9)
    game.core.npcs.spawners.removed(fallen, game.core.npcs.combat.now(), deadline=0)
    game.core.world.leave(fallen)
    zone = game.core.world.zones[ROW]
    spawner = next(s for s in zone.template.meta.spawners if s.id == 'long-shift-crew')
    assert {game.core.npcs.spawners.location(zone, spawner) for _ in range(40)} == {seat}
    game.step(5)
    back = [a for a in residents(game)['long-shift-crew'] if a is not away]
    assert [a.position for a in back] == [seat]


@pytest.mark.parametrize('change, message', [
    (lambda s: replace(s, tile=(40, 12)), 'give exactly one of tile, region and posts'),
    (lambda s: replace(s, count=3), 'posts need one post per person'),
    (lambda s: replace(s, posts=(s.posts[0], s.posts[0])), 'duplicate post tile'),
    (lambda s: replace(s, posts=(Post((0, 0)), s.posts[1])), 'must be passable and clear of objects, exits and spawn'),
    (lambda s: replace(s, posts=(Post((23, 4)), s.posts[1])), 'must be passable and clear of objects, exits and spawn'),  # The Long Shift's bar.
    (lambda s: replace(s, posts=(Post((90, 12)), s.posts[1])), 'must be passable and clear of objects, exits and spawn'),  # The Halo exit.
    (lambda s: replace(s, posts=(Post((3, 12)), s.posts[1])), 'must be passable and clear of objects, exits and spawn'),  # Spawn.
    # Canon (#185): never a door, its approach tile or an open entrance.
    (lambda s: replace(s, posts=(Post((35, 8)), s.posts[1])), 'must not be on a door or its approach'),  # The Long Shift's door tile.
    (lambda s: replace(s, posts=(Post((35, 9)), s.posts[1])), 'must not be on a door or its approach'),  # Its street approach.
    (lambda s: replace(s, posts=(Post((35, 7)), s.posts[1])), 'must not be on a door or its approach'),  # Its inside approach.
    (lambda s: replace(s, posts=(Post((97, 2)), s.posts[1])), 'must not be on a door or its approach'),  # Beside the boundary door object.
    (lambda s: replace(s, posts=(Post((13, 8)), s.posts[1])), 'must not be in an open entrance'),  # Upstairs' open mouth.
    (lambda s: replace(s, posts=(Post((14, 8)), s.posts[1])), 'must not be in an open entrance'),
    (lambda s: replace(s, posts=(Post((84, 3)), s.posts[1])), 'must not be in an open entrance'),  # The one-wide passage to the terminal.
])
def test_319_the_validator_rejects_bad_posts(content, change, message):
    spawners = [change(s) if s.id == 'long-shift-crew' else s for s in content.zones[ROW].meta.spawners]
    assert any(message in p for p in problems(with_spawners(content, ROW, spawners)))


def test_319_the_staged_posts_clear_every_door_approach_and_entrance(content):
    """The 14 demo home posts pass the canon rule; diagonal to a door is not its approach."""
    assert problems(content) == []
    doorway = {(34, 9): (35, 8), (39, 9): (38, 8), (56, 9): (57, 8), (71, 9): (70, 8)}
    tiles = {tile for _, posts in STAGED.values() for tile, _ in posts}
    assert set(doorway) <= tiles
    assert all(abs(p[0] - d[0]) == abs(p[1] - d[1]) == 1 for p, d in doorway.items())


def test_319_a_post_on_a_hazard_is_rejected(content):
    tree = deepcopy(content)
    zone = tree.zones[ROW]
    hazard = next(t.id for t in tree.tiles.values() if t.hazard and t.passable)
    grid = [list(r) for r in zone.grid]
    grid[9][34] = hazard
    tree.zones[ROW] = replace(zone, grid=tuple(tuple(r) for r in grid))
    assert any('must be free of hazards' in p for p in problems(tree))


def test_319_a_cover_posing_as_a_posted_crowd_must_share_its_posts(content):
    crowd = next(s for s in content.zones[ROW].meta.spawners if s.id == 'clause-regulars')
    cover = Spawner('cover', 'npc-plainclothes-warden', 1, 60, posts=(Post((58, 9)),), poses_as='clause-regulars')
    tree = with_spawners(content, ROW, [*content.zones[ROW].meta.spawners, cover])
    tree.npcs['npc-plainclothes-warden'] = replace(tree.npcs['npc-plainclothes-warden'],
        cover_name=tree.npcs[crowd.npc].name, presents='civilian')
    assert any('poses_as must match the posts' in p for p in problems(tree))
    same = with_spawners(tree, ROW, [*content.zones[ROW].meta.spawners, replace(cover, posts=crowd.posts)])
    assert not any('poses_as must match the posts' in p for p in problems(same))


def test_319_the_round_3_lines_carry_the_creative_leads_fixes(content):
    talkers = {content.npcs[template].dialogue for template, _ in STAGED.values()} - {'row-unmoored-lookout'}  # #316 G3.
    assert len(talkers) == 9 and 'row-roll' in talkers  # The night clerk has a voice of her own.
    for talker in talkers:
        node = content.dialogue[talker]
        conditions = {c.split()[0] for line in node.lines for c in line.when}
        assert not conditions & {'drawn', 'provoked'}, talker  # Step 3.
        wake = [line for line in node.lines if 'is_wake' in line.when]
        if talker in ('row-halvard-offduty', 'row-sablier-offduty', 'row-clause-regular', 'row-halo-doorstep'):
            assert wake and all('not_signatory' in line.when for line in wake), talker  # §5.1, #226.
    barks = [b.text for b in content.dialogue['row-halo-doorstep'].barks]
    assert barks == ["One more and I'll go in. I said that an hour ago.",
                     "Door's open. Door's always open. That's not the same as welcome.",
                     "She knows I'm out here. She always knows.",
                     "I came to ask her one thing. I'm working up to it."]  # As played in round 4 (#185, #316 7245032125).
    clause = content.dialogue['row-clause-regular']
    lease = "Days on the lease. A stroke a day. Ninety and you're your own, and we drink. Nobody gets chalked off early."
    # Owner-approved (#316 7245343043); a talk line for a Wake on the lease,
    # first time asked, ahead of the round-3 wake line (creative lead 7264241905).
    # #316 step 2 (G2): the ask's answer line sits before the greeting.
    assert [line.id for line in clause.lines] == [
        'tally', 'legal', 'lease', 'wake', 'veteran', 'ask-name', 'chalk', 'sixty', 'greeting']
    assert clause.lines[2].text == lease and clause.lines[2].when == ('is_wake', 'not_signatory', 'visits_below 1')
    assert lease not in {b.text for b in clause.barks}
    every = [line.text for t in talkers for line in content.dialogue[t].lines] + [
        b.text for t in talkers for b in content.dialogue[t].barks]
    assert not any('where Sable can count' in text for text in every)  # §5.3.


def test_319_e_beside_a_resident_opens_its_talk_page(content):
    game, client = row(content)
    game.core.world.enter(game.core.characters.sim.avatars[client.session.user_id].actor, ROW, (35, 9))
    game.step(2)
    press(game, client, 'e')
    game.commit_commerce()
    game.step(2)
    assert client.session.id in game.core.dialogue.menus


def test_319_every_bar_sells_its_house_drink(content):
    for bar, (vendor_id, drink) in BARS.items():
        spec = next(o for o in content.zones[ROW].meta.objects if o.id == bar)
        assert spec.params['vendor'] == vendor_id
        vendor = content.vendors[vendor_id]
        assert (vendor.zone, vendor.object_id, vendor.name) == (ROW, bar, spec.params['name'])
        assert [s.item for s in vendor.stock] == [drink, 'con_kestrel_ration']
        assert content.active('vendors', vendor_id)


def test_319_a_house_drink_gives_stamina_and_takes_ten_shock(content):
    from tests.server.test_commerce import carried
    game, client = row(content, only_posted=True)
    actor = game.core.characters.sim.avatars[client.session.user_id].actor
    player = game.core.characters.players[client.session.player_id]
    spec = next(o for o in content.zones[ROW].meta.objects if o.id == 'row-bar-5')
    zone = game.core.world.zones[ROW]
    beside = next((spec.tile[0] + dx, spec.tile[1] + dy) for dx, dy in ((0, 1), (1, 1), (-1, 1), (1, 0), (-1, 0))
                  if zone.passable((spec.tile[0] + dx, spec.tile[1] + dy))
                  and not any(a.position == (spec.tile[0] + dx, spec.tile[1] + dy) for a in zone.actors.values()))
    game.core.world.enter(actor, ROW, beside)
    game.step(2)
    press(game, client, 'e')
    game.commit_commerce()
    game.step(2)
    menu = game.core.commerce.menus.get(client.session.id)
    assert menu is not None and menu.kind == 'vendor' and menu.target == 'row-bar-5'  # Spare Parts' counter.
    rows = game.core.commerce.body(client.session, menu)['rows']
    assert 'con_row_coolant' in {r['id'] for r in rows}
    act(game, client, Frame('intent', {'name': 'menu_select', 'args': {'row': 'con_row_coolant', 'key': 'enter'}}))
    game.commit_commerce()
    drink = carried(game, client, 'con_row_coolant')
    press(game, client, 'escape')
    game.step(2)
    player.shock, player.stamina = 30, 50
    actor.shock, actor.stamina = 30, 50
    act(game, client, Frame('intent', {'name': 'inv.use', 'args': {'item': drink}}))
    game.commit_commerce()  # Read before a tick decays shock or refills stamina.
    assert (player.shock, player.stamina) == (20, 60)


def test_319_a_wake_on_the_lease_hears_the_lease_line_first_then_the_round_3_line(content):
    """Creative lead 7264241905: the lease line is read when asked, by a Wake
    still on the lease; the round-3 wake line stays reachable after it."""
    game, client = row(content)
    actor = game.core.characters.sim.avatars[client.session.user_id].actor
    game.core.world.enter(actor, ROW, (56, 10))  # Below the Clause regular's doorway post (56,9).
    game.step(2)
    heard = []
    for _ in range(2):
        press(game, client, 'e')
        game.commit_commerce()
        game.step(2)
        kind, body = game.core.characters.sim.external_views[client.session.id]
        assert kind == 'menu' and body['kind'] == 'talker', body
        heard.append(body['detail'])
        press(game, client, 'escape')
        game.commit_commerce()
        game.step(2)
    lines = {line.id: line.text for line in content.dialogue['row-clause-regular'].lines}
    assert heard == [lines['lease'], lines['wake']]


def test_319_the_lease_count_is_shared_by_both_clause_regulars(content):
    """`talk_visits` is keyed by the talker (the dialogue id), which both
    Clause regulars share: after the doorway regular explains the lease, the
    seated one answers with the round-3 wake line."""
    game, client = row(content)
    actor = game.core.characters.sim.avatars[client.session.user_id].actor
    zone = game.core.world.zones[ROW]
    lines = {line.id: line.text for line in content.dialogue['row-clause-regular'].lines}
    heard = []
    for post in ((56, 9), (55, 5)):
        taken = {a.position for a in zone.actors.values() if a is not actor}
        beside = next((post[0] + dx, post[1] + dy) for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1))
                      if zone.passable((post[0] + dx, post[1] + dy)) and (post[0] + dx, post[1] + dy) not in taken
                      and all(max(abs(post[0] + dx - p[0]), abs(post[1] + dy - p[1])) > 1
                              for p in taken if p != post))
        game.core.world.enter(actor, ROW, beside)
        game.step(2)
        press(game, client, 'e')
        game.commit_commerce()
        game.step(2)
        heard.append(game.core.characters.sim.external_views[client.session.id][1]['detail'])
        press(game, client, 'escape')
        game.commit_commerce()
        game.step(2)
    assert heard == [lines['lease'], lines['wake']]
    player = game.core.characters.players[client.session.player_id]
    assert player.progress['talk_visits'] == {'row-clause-regular': 1}
