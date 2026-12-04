"""#316 batch item 3 (technical lead 7416902997, from 7392172947 (2) and 7319449830 (2)).

The first real jack-in's ritual named J under every keymap. It now names the
caller's own jack key: J on the default map, Ctrl-O under vi.
"""

from __future__ import annotations

import pytest

from karst41.content.loader import load_content
from karst41.content.validate import validate
from tests.character_helpers import place
from tests.server.test_316_step5_hook_lines import ROOT, logged, press, street


@pytest.mark.parametrize('keymap,key,named', [('arrows', 'j', 'J'), ('vi', 'ctrl-o', 'Ctrl-O')])
def test_the_jack_in_ritual_names_the_callers_jack_key(keymap, key, named):
    game, caller, _ = street()
    caller.session.keymap_id = keymap
    place(game, caller, 'sodium-row', (84, 3))  # Beside the row-3 terminal: a real jack-in.
    game.commit_commerce()
    since = len(caller.session.log_ring)
    press(game, caller, key, 20)
    assert caller.session.player_id in game.core.lattice.presences, logged(caller, since)
    assert f'Arrows follow links. {named} brings you back from a public cell.' in logged(caller, since)
    assert not any('{' in text for text in logged(caller, since))


def test_an_unbound_key_in_the_ritual_fails_validation():
    tree = load_content(ROOT/'src/karst41/content')
    ritual = tree.text['lattice-jackin']
    tree.text['lattice-jackin'] = type(ritual)(**{**vars(ritual), 'body': ritual.body.replace('{jack}', '{nowhere}')})
    assert any('jack-in ritual' in str(problem) and 'nowhere' in str(problem) for problem in validate(tree))
