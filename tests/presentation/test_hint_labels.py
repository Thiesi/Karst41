"""Issue 104 / terminal UI 11: labels and aliases preserve input choices."""

from dataclasses import asdict, replace
import re
from typing import Any

import pytest

from karst41.content.schema import ObjectSpec
from karst41.content.validate import validate
from karst41.door import chrome
from karst41.door.model import Display
from karst41.hints import focus_context
from karst41.layout import compute
from karst41.server.interaction import object_interaction
from karst41.server.protocol import Frame
from karst41.server.world.zone import ObjectState
from tests.character_helpers import place
from tests.door.conftest import info
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer
from tests.presentation.test_interaction_focus import focus_game


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
@pytest.mark.parametrize('tier', ['16', '256', 'truecolor'])
@pytest.mark.parametrize('keymap', ['arrows', 'vi'])
def test_ui_11_shared_terminal_has_one_group_and_no_generic_e(
    focus_game: tuple[HeadlessServer, Any], info: Any,
    size: tuple[int, int], tier: str, keymap: str,
) -> None:
    game, caller = focus_game
    caller.session.caps.update(width=size[0], height=size[1])
    caller.session.keymap_id = keymap
    place(game, caller, 'vatside-wake-hall', (36, 15))
    game.commit_commerce()
    game.step()
    body = game.core.characters.sim.views[caller.session.id].previous['body']
    assert body['focus'] == body['jack_focus']
    assert body['focus']['id'] == 'wake-terminal'
    model = Display(replace(info, width=size[0], height=size[1], color_depth=tier))
    model.receive(Frame('welcome', {'keymap': asdict(game.core.characters.content.keymaps),
        'palette': asdict(game.core.characters.content.palette),
        'player': {'settings': {'keymap': keymap}}}), 0)
    model.receive(Frame('view', {'rev': 1, 'kind': 'zone', 'body': body}), 1)
    terminal = FakeTerminal(*size)
    terminal.write(model.render(1)[0])
    row = terminal.screen_text().splitlines()[compute(*size).hint.y]
    alias = 'E/Ctrl-O' if keymap == 'vi' else 'E/J'
    assert row.count(alias+' jack in at Hall terminal') == 1
    assert 'E act' not in row and 'E interact' not in row
    assert '  J jack in at' not in row and '  Ctrl-O jack in at' not in row


@pytest.mark.parametrize(('other_id', 'other_verb'), [
    ('other-terminal', 'jack in at'), ('terminal', 'inspect'),
])
def test_ui_11_equal_names_do_not_hide_distinct_targets_or_verbs(other_id: str, other_verb: str) -> None:
    focus = {'id': 'terminal', 'verb': 'jack in at', 'label': 'Public terminal'}
    jack = {'id': other_id, 'verb': other_verb, 'label': 'Public terminal'}
    assert focus_context(focus, jack) == [
        ('E jack in at', 'Public terminal'), ('J '+other_verb, 'Public terminal')]


def test_ui_11_person_wording_only_changes_inspection(focus_game: tuple[HeadlessServer, Any]) -> None:
    game, _ = focus_game
    obj = ObjectState(ObjectSpec('person', (1, 1), 'vendor',
                                {'name': 'Counter attendant', 'inspect_verb': 'look at'}))
    inspection = object_interaction(obj, 'inspect')
    assert inspection.focus.verb == 'look at' and inspection.value is obj
    assert object_interaction(obj, 'open').focus.verb == 'open'
    content = game.core.characters.content
    person = next(o for o in content.zones['vatside-wake-hall'].meta.objects if o.id == 'vantongeren-desk')
    person.params['inspect_verb'] = 'grant membership'
    assert any('inspect_verb' in problem.message for problem in validate(content))


def test_ui_11_objective_retains_jobs_help_without_generic_e() -> None:
    context = [('E survey', 'Parcel')]
    objective = {'next_action': 'Survey Parcel', 'progress': '0/1', 'cost': '2s'}
    row = chrome.focus_hint('E survey Parcel  Next: legacy | E act Q jobs', 130, context, objective)
    # #334 (terminal UI 11, 7272457539): the cost shows only beside the
    # target, with its way; away from it the row has none.
    assert row.startswith('Next: Survey Parcel 0/1  E survey Parcel')
    assert 'Q jobs' in row and 'E act' not in row and '2s' not in row
    objective['approach'] = [{'key': 'E', 'label': 'by hand', 'seconds': 2, 'cost': '2 shock'}]
    row = chrome.focus_hint('E survey Parcel  Next: legacy | E act Q jobs', 130, context, objective)
    assert row.startswith('Next: Survey Parcel 0/1  E by hand 2s 2 shock')
    assert 'Q jobs' in row and 'E act' not in row and 'E survey' not in row


@pytest.mark.parametrize('jack_key', ['J', 'Ctrl-O'])
def test_ui_11_combined_group_drops_j_before_a_fitting_e(jack_key: str) -> None:
    focus = {'id': 'terminal', 'label': 'Tutorial terminal', 'verb': 'jack in at'}
    context = focus_context(focus, focus, jack_key)
    raw = context[0][0]+' '+context[0][1]
    # #334: away from the target the row carries no cost, so the labels are
    # longer by about what ` | 5s no fee` took, keeping the fit pressure.
    objective = {'next_action': 'Survey the marked loan cabinet by the stair', 'progress': '0/1', 'cost': '5s no fee'}
    row = chrome.focus_hint(raw+'  Next: legacy', 78, context, objective)
    # S48c3c-2: the short name comes before any drop, so `E/J` still fits;
    # the wider `E/Ctrl-O` drops its alias.
    group = 'E/J' if jack_key == 'J' else 'E'
    assert row == f'Next: Survey the marked loan cabinet by the stair 0/1  {group} jack in at terminal'
    objective['next_action'] = 'Survey the marked loan cabinet in the cellar'
    row = chrome.focus_hint(raw+'  Next: legacy', 78, context, objective)
    assert row == 'Next: Survey the marked loan cabinet in the cellar 0/1  E jack in at terminal'


def test_ui_11_every_shipped_generic_public_terminal_uses_one_name_form(
    focus_game: tuple[HeadlessServer, Any],
) -> None:
    game, _ = focus_game
    public = []
    for zone in game.core.characters.content.zones.values():
        for obj in zone.meta.objects:
            name = str(obj.params.get('name', ''))
            if obj.kind == 'terminal' and ('public' in obj.id.split('-')
                    or re.search(r'\bpublic\b', name, re.IGNORECASE)):
                public.append(obj.id)
                assert re.fullmatch(r'Public terminal \([A-Z][^()]+\)', name), (zone.id, obj.id, name)
    assert public


def test_ui_11_shipped_people_use_look_at_and_things_keep_inspect(
    focus_game: tuple[HeadlessServer, Any],
) -> None:
    game, _ = focus_game
    # Role names catch omitted markers; explicit overrides also cover named
    # people whose names carry no occupation. Boards and counters are things.
    roles = re.compile(r'\b(recruiter|liaison|technicians?|tout|concierge|dealer|grocer|quartermaster|contract handler)$',
                       re.IGNORECASE)
    people = things = 0
    for zone in game.core.characters.content.zones.values():
        for spec in zone.meta.objects:
            name = str(spec.params.get('name', ''))
            if not name:
                continue
            person = bool(name.startswith('Dr. ') or roles.search(name)
                          or spec.params.get('inspect_verb') == 'look at')
            obj = ObjectState(spec)
            choice = object_interaction(obj, 'inspect')
            # #316 G7 (c): an object with a scene may read "sit at" (entities 1.2).
            expected = 'sit at' if 'scene' in spec.params and spec.params.get('inspect_verb') == 'sit at' else (
                'look at' if person else 'inspect')
            assert choice.focus.verb == expected, (zone.id, spec.id, name)
            assert choice.value is obj and choice.tile == spec.tile
            assert object_interaction(obj, 'open').focus.verb == 'open'
            people += person
            things += not person
    assert people and things
