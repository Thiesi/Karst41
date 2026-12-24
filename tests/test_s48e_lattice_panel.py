"""S48e walk finding 4: the Lattice side panel cuts a row at a whole word.

Presentation lead: at 80x24 the panel cut Vesper's release stage inside a
word ("5s E: manual 5 s, n..."). It now uses terminal UI 6's whole-word cut
(#261) for any row too wide for the panel; how the panel shows an objective
(wrap or an authored short form) is carried to the re-rank.
"""

import re

from karst41.server.protocol import Frame
from tests.character_helpers import place
from tests.test_s48e_evening import Caller, Walk


def test_the_release_stage_leads_to_the_cabinet_and_long_costs_cut_at_a_whole_word() -> None:
    walk = Walk()
    caller = Caller(walk.game, 1, 'Ilse', 80, 24, walk.seen)
    walk.callers.append(caller)
    walk.tick(5)
    walk.drone(caller, skip=True)
    walk.door(caller)
    walk.record(caller, 2)
    owner, pid = walk.game.core.contracts, caller.session.player_id
    # Fixture: the job taken and its first stage recorded through the engine;
    # the panel is what this test is about.
    proposal = owner.propose(pid, owner.offer('vesper-first-thing', pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    walk.game.commit_commerce()
    iid = next(i for i, j in owner.state.engine.instances.items() if j.template == 'vesper-first-thing')
    place(walk.game, caller.client, 'terraces-blocks', (73, 25))
    walk.tick(5)
    owner.actions.perform(caller.session, iid, owner.state.engine.instances[iid].stages[0].targets[0])
    walk.tick(5)
    walk.walk(caller, (71, 25), adjacent=True)
    walk.tick(3)
    caller.press('j')
    walk.tick(10)
    assert pid in walk.game.core.lattice.presences
    # Both renderers draw this panel with the same render_lattice; the
    # default one is the caller's own screen.
    for kind, screen in caller.screens().items():
        body = caller.models[kind].body
        objective = body['objective']
        assert 'E inspect  marked' in screen and 'manual' not in objective['cost'], (kind, screen)
        assert objective['target_mark'] == {'core': 'lat-stairwell-c', 'core_label': 'Stairwell C cabinet',
                                            'item': None, 'room': None}
        assert 'BODY Block St POCKET' in screen
        # The old long price is still valid for a manual job. Preserve
        # the whole-word regression even though the district now has
        # a more useful row for this specific job.
        model = caller.models[kind]
        cost = '5s E: manual 5 s, no fee. J: adjacent loan terminal, flip 3 s, trace 0. Both sheltered.'
        manual = {**objective, 'cost': cost}
        manual.pop('target_mark')
        manual.pop('entrance')
        now = caller.now() + 0.2
        model.receive(Frame('view', {'rev': model.revision+1, 'kind': 'lattice',
                                     'body': {**body, 'objective': manual}}), now)
        terminal = caller.terminals[kind]
        terminal.write(model.render(now)[0])
        screen = terminal.screen_text()
        side = model.layout.side
        panel = [row[side.x:side.right].strip() for row in screen.splitlines()[side.y:side.bottom]]
        cut = [row for row in panel if row.endswith('...')]
        assert cut, (kind, panel)
        for row in cut:
            # Whole words only: what precedes the cut ends a word of the full text.
            assert re.search(r'(^|\s)\S+\.\.\.$', row), (kind, row)
        assert not any(row.endswith(', n...') for row in panel), (kind, panel)
        assert '5s E: manual 5 s,...' in panel, (kind, panel)


def test_a_physical_jobs_alternative_does_not_name_an_unseen_entrance() -> None:
    from tests.door.test_350_4f_target_mark import jack, view

    runner = jack('lat-terraces', 'lat-terraces-c11', 'vesper-first-thing', at='release-latch')
    district = view(runner)
    assert 'entrance' in district['objective']
    assert district['objective']['target_mark']['room'] is None
    for visible in (False, True):
        for offline in (False, True):
            body = {**district, 'cells': [{**cell, 'known': visible, 'offline': offline}
                                          for cell in district['cells']]}
            runner.owner.decorate(runner.caller.session, body)
            if visible:
                assert body['objective']['entrance'] == ('Offline' if offline else 'E inspect')
            else:
                assert 'target_mark' not in body['objective'] and 'entrance' not in body['objective']
