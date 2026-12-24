"""Game 9.3. Walk both sides of the actual clinic door with a delivery."""

from typing import Any

import pytest

from karst41.content.loader import ContentTree
from karst41.server.contracts.panels import Panel
from karst41.server.protocol import Frame
from karst41.server.world import on_foot
from tests.character_helpers import place
from tests.presentation.test_board_paper import post
from tests.presentation.test_crew_paper import Table, tree


def objective(t: Table, *seen: str) -> dict[str, Any]:
    body = {'viewport': {}, 'me': {}, 'actors': [{'id': aid} for aid in seen]}
    t.owner.decorate(t.one, body)
    return body['objective']


def test_only_the_commit_moves_the_arrow_to_the_receiving_desk(tree: ContentTree) -> None:
    t = Table(tree, 4)
    post(t, 'sablier-commission-escort')
    iid = t.start()
    t.key(t.one, 'b')
    t.key(t.two, 'b')
    place(t.game, t.a, 'vatside-clinics', (17, 7))
    place(t.game, t.b, 'vatside-clinics', (18, 7))
    t.game.step(4)
    t.game.commit_commerce()
    owner = t.owner
    one, two = [a for a in owner.world.actors.values() if a.behaviour.get('mission') == iid]
    start = objective(t)
    assert start['next_action'].startswith('Meet') and start['target'] == 'clinic-public-west'
    assert objective(t, one.id, two.id)['marks'] == [list(one.position)]

    for error in (True, False):
        assert owner.actions.interact_npc(t.one, iid)
        with pytest.raises(ValueError, match="No new lead"):
            owner.actions.interact_npc(t.two, iid)
        assert not any('A courier falls in' in d['text'] for d in t.two.log_ring)
        assert objective(t) == start
        t.game.commit_commerce(error=error)
        assert (objective(t) == start) == error
    assert sum('A courier falls in. Still to meet: 1.' in d['text'] for d in t.two.log_ring) == 1
    assert objective(t, one.id, two.id)['marks'] == [list(two.position)]
    assert '1 left' in objective(t)['next_action']
    assert objective(t, one.id) == objective(t)  # No unseen unit position.
    assert owner.actions.interact_npc(t.two, iid)
    assert t.game.commit_commerce()
    assert one.behaviour.get('escort') == t.pa
    assert two.behaviour.get('escort') == t.pb
    assert any("Last courier away. Meet at Vantongeren's desk" in d['text'] for d in t.one.log_ring)
    road = objective(t)
    assert road['target'] == 'vantongeren-desk' and road['route'] == 'Wake Hall'
    assert road['marks'][0][:2] == [2, 2]
    assert road['progress'] == '0/2'  # The promises aren't arrivals.
    detail = owner.panels.body(t.one, Panel(1))['detail']
    assert "Next: Walk to Vantongeren's desk" in detail and 'south of' not in detail

    # Both workers reach the desk first. No assistance for the drones.
    # A greedy step can circle the clinic at (6, 8). Following the worker
    # alone can leave a courier two paces out when the worker is in reach.
    place(t.game, t.a, 'vatside-wake-hall', (12, 6))
    place(t.game, t.b, 'vatside-wake-hall', (11, 5))
    assert objective(t)['next_action'].startswith('Wait by')
    path = {a.id: [] for a in (one, two)}
    for _ in range(260):
        t.game.step()
        # The arrival write retires its own actor. Inspect the final
        # paid step after movement but before that commit can remove it.
        for courier in (one, two):
            if courier.zone:
                path[courier.id].append((courier.zone, courier.position))
        t.game.commit_commerce()
        job = owner.state.engine.instances[iid]
        if job.state == 'complete':
            break
    assert job.state == 'complete' and job.contributions == {t.pa, t.pb}
    for steps in path.values():
        for (z1, a), (z2, b) in zip(steps, steps[1:]):
            if z1 != z2:
                assert a == (2, 2) and z2 == 'vatside-wake-hall'
            else:
                assert abs(a[0]-b[0])+abs(a[1]-b[1]) <= 1
        zone, (x, y) = steps[-1]
        assert zone == 'vatside-wake-hall' and max(abs(x-12), abs(y-5)) <= 1
    assert not {one.id, two.id}.intersection(owner.world.actors)
    assert objective(t)['route'] == 'Clinic Row'
    assert 'Clinic Row desk' in objective(t)['next_action']
    owner.game.players[t.pa].progress['errand'] = True
    place(t.game, t.a, 'vatside-clinics', (3, 2))
    t.game.step(2)
    assert objective(t)['marks'][0][:2] == [12, 12]  # Street door only.
    av = owner.sim.avatars[t.one.user_id]
    assert not owner.sim.street_body(t.one).get('lesson')
    t.a.send(Frame('key', {'k': '.', 't': 0}))
    path_home = []
    for _ in range(120):
        t.a.send(Frame('ack', {'rev': t.one.view_revision}))
        t.game.step()
        t.game.commit_commerce()
        pos = av.actor.position
        path_home.append(pos)
        if pos == (11, 13):
            assert (17, 8) in av.actor.visible  # Glimpse across a closed corner.
            assert objective(t)['marks'][0][:2] == [12, 12]
        if not av.walking:
            break
    assert (11, 13) in path_home and (12, 12) in path_home and not av.walking
    assert owner.sim.street_body(t.one)['focus']['id'] == 'clinic-public-west'
    assert objective(t)['marks'][0][:2] == [17, 8]  # Now in sight.


def test_changing_a_lead_tells_the_old_leader_after_commit(tree: ContentTree) -> None:
    t = Table(tree, 4)
    post(t, 'sablier-commission-escort')
    iid = t.start()
    t.key(t.one, 'b')
    t.key(t.two, 'b')
    place(t.game, t.a, 'vatside-clinics', (17, 7))
    place(t.game, t.b, 'vatside-clinics', (18, 7))
    t.game.step(4)
    t.game.commit_commerce()
    for worker in (t.one, t.two):
        assert t.owner.actions.interact_npc(worker, iid)
        assert t.game.commit_commerce()
    for error in (True, False):
        assert t.owner.actions.interact_npc(t.one, iid)
        assert not any('from you' in d['text'] for d in t.two.log_ring)
        assert t.game.commit_commerce(error=error)
    assert sum('takes the lead from you' in d['text'] for d in t.two.log_ring) == 1
    assert not any('takes the lead' in d['text'] for d in t.one.log_ring)


def test_a_chosen_exit_passes_only_the_optional_change_of_escort(tree: ContentTree) -> None:
    t = Table(tree, 4)
    post(t, 'sablier-commission-escort')
    iid = t.start()
    t.key(t.one, 'b')
    t.key(t.two, 'b')
    place(t.game, t.a, 'vatside-clinics', (17, 7))
    place(t.game, t.b, 'vatside-clinics', (18, 7))
    t.game.step(4)
    t.game.commit_commerce()
    owner = t.owner
    for worker in (t.one, t.two):
        assert owner.actions.interact_npc(worker, iid)
        t.game.commit_commerce()
    one, two = [a for a in owner.world.actors.values() if a.behaviour.get('mission') == iid]
    place(t.game, t.a, 'vatside-clinics', (2, 3))
    place(t.game, t.b, 'vatside-clinics', (3, 3))
    one.x, one.y = 2, 4
    two.x, two.y = 3, 4
    t.game.step()
    assert owner.sim.street_body(t.one)['focus']['verb'] == 'take lead'
    t.a.send(Frame('key', {'k': '.', 't': 0}))
    t.game.step()
    assert owner.sim.street_body(t.one)['focus']['label'] == 'Wake Hall'
    t.a.send(Frame('key', {'k': 'e', 't': 0}))
    t.game.step()
    assert owner.sim.avatars[t.one.user_id].zone == 'vatside-wake-hall'
    assert one.behaviour['escort'] == t.pa and two.behaviour['escort'] == t.pb


def test_a_job_walk_can_only_continue_to_its_listed_desk_in_sight(tree: ContentTree) -> None:
    t = Table(tree)
    place(t.game, t.a, 'vatside-clinics', (12, 12))
    t.game.step(2)
    a = t.owner.sim.avatars[t.one.user_id].actor
    door, desk = (12, 12), (17, 8)
    terminal = 'clinic-public-west'
    task = {'next_action': 'Meet here', 'marks': [[*door, '+']], 'target': terminal}
    walk = on_foot.marked_walk(a, {'objective': task}, tree.looks[a.zone])
    assert walk and walk.desks == (terminal,)
    obj = {'x': desk[0], 'y': desk[1], 'id': terminal}
    inside = dict(task, marks=[[*desk, '§']])
    for change in (dict(next_action='Go elsewhere'), dict(route='Wake Hall'), dict(marks=[list(desk)])):
        assert not on_foot.through_door(walk, a, {'objective': inside | change, 'objects': [obj]}, (desk,))
    for objects in ([], [dict(obj, id='sablier-main-clinic')]):
        assert not on_foot.through_door(walk, a, {'objective': inside, 'objects': objects}, (desk,))
    assert walk.goals == (door,)
    assert on_foot.through_door(walk, a, {'objective': inside, 'objects': [obj]}, (desk,))
    assert walk.goals == (desk,) and not walk.desks
