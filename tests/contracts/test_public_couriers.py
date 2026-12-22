"""Game 9.3. Walk both sides of the actual clinic door with a delivery."""

from typing import Any

from karst41.content.loader import ContentTree
from karst41.server.contracts.panels import Panel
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
        assert objective(t) == start
        t.game.commit_commerce(error=error)
        assert (objective(t) == start) == error
    assert objective(t, one.id, two.id)['marks'] == [list(two.position)]
    assert '1 left' in objective(t)['next_action']
    assert objective(t, one.id) == objective(t)  # No unseen unit position.
    assert owner.actions.interact_npc(t.two, iid)
    assert t.game.commit_commerce()
    assert one.behaviour.get('escort') == t.pa
    assert two.behaviour.get('escort') == t.pb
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
    place(t.game, t.a, 'vatside-clinics', (3, 3))
    t.game.step(2)
    assert objective(t)['marks'][0][:2] == [12, 12]  # Street door only.
    place(t.game, t.a, 'vatside-clinics', (17, 7))
    t.game.step(2)
    assert objective(t)['marks'][0][:2] == [17, 8]  # Now in sight.
