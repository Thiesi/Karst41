"""#316 batch item 4 (technical lead 7416902997, from 7398929966 (1)).

At 80x24 the turn-in row named the Tin Halo twice: "Next: return to the Tin
Halo or Vesper's board, The Tin Halo  → Clinic Row". The place suffix is
dropped when the label already names that place; any other label keeps it.
"""

from __future__ import annotations

from karst41.door.chrome import objective_groups, objective_rows
from tests.presentation.test_368_now_label import TURN_IN, turnin_body


def test_the_turn_in_row_drops_the_place_its_label_already_names():
    objective = turnin_body('vatside-clinics', (17, 9))['objective']
    assert objective['place'] == 'The Tin Halo' and objective['route'], objective  # The repro's own state.
    groups = objective_groups(objective)
    assert groups[0] == 'Next: ' + TURN_IN, groups
    assert not any(text.endswith('The Tin Halo') for text in groups), groups
    assert not any(part == 'where' for _, part in objective_rows(objective, 40)), objective_rows(objective, 40)


def test_a_label_that_does_not_name_the_place_keeps_it():
    objective = {'next_action': 'Inspect the seals', 'place': 'The Tin Halo', 'route': 'Clinic Row'}
    assert objective_groups(objective)[0] == 'Next: Inspect the seals, The Tin Halo'
    assert ('at The Tin Halo', 'where') in objective_rows(objective, 40)


def test_a_place_named_only_inside_another_word_is_kept():
    objective = {'next_action': 'Find the Rowan seal', 'place': 'Row', 'route': 'Clinic Row'}
    assert objective_groups(objective)[0] == 'Next: Find the Rowan seal, Row'
