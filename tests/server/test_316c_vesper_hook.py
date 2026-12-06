"""#316 batch 3a (owner-approved texts, #316 7425953356 (1), (2), (4); rulings there and from the technical lead).

- `first-done` points at the forecast and her core.
- `first-done-hook` carries the Ninety-Nine pointer once the caller has run her
  core or holds her forecast. The closed grammar has no OR, so the technical
  lead ruled two adjacent lines with one approved text: `first-done-hook`
  (`core_ran lat-tin-halo`) and `first-done-hook-forecast` (`got_forecast`),
  directly before `first-done`, with first-done's conditions and `required`.
- The new condition `core_ran CORE`: the caller has any saved run of CORE.
- The Halo runner's nudge says "back room" (since #316 step 2, the answer to
  its forecast ask, `ask-forecast`).
"""

from __future__ import annotations

import json
from pathlib import Path
from random import Random

import pytest

from karst41.content.loader import load_content
from karst41.content.schema import DIALOGUE_CONDITIONS
from karst41.content.validate import validate
from karst41.server.dialogue import Facts, condition, evaluate

ROOT = Path(__file__).parents[2]
HALO = 'lat-tin-halo'
FIRST_JOB = 'vesper-first-thing'
FIRST_DONE = ("Good. That's a thing done. My forecast's sixty. Or jack in at my market board, go two east, "
              "and take it from my back room. Your choice, sweetheart.")
HOOK = ("Old Works has a voice that calls itself Ninety-Nine, and Ilka Strand pays for anyone who'll listen. "
        "The street's shut for now, sweetheart. Doors open.")
NUDGE = ("Vesper keeps her forecast in her own core. Buy it off her, or jack in and take it from her back room, "
         "if you don't mind her having an opinion.")
RUN = {'at': 1.0, 'traced': False, 'took': 'nothing', 'said': False}  # A saved run of hers, nothing owed.


@pytest.fixture(scope='module')
def content():
    return load_content(ROOT/'src/karst41/content')


def said(content, **facts) -> tuple[str, str]:
    chosen = evaluate(content.dialogue['vesper'], Facts(met=frozenset({'vesper'}), **facts), Random(0))
    return chosen.id, chosen.text


def test_the_texts_are_the_owners_word_for_word():
    vesper = json.loads((ROOT/'src/karst41/content/dialogue/vesper.json').read_text(encoding='utf-8'))['lines']
    runner = json.loads((ROOT/'src/karst41/content/dialogue/halo-unmoored-runner.json').read_text(encoding='utf-8'))['lines']
    by_id = {line['id']: line for line in vesper}
    assert by_id['first-done']['text'] == FIRST_DONE
    assert by_id['first-done-hook']['text'] == by_id['first-done-hook-forecast']['text'] == HOOK
    # #316 step 2 (7426312864): the nudge is now the answer to the runner's forecast ask.
    assert next(line for line in runner if line['id'] == 'ask-forecast')['text'] == NUDGE


def test_the_two_hook_lines_sit_directly_before_first_done_with_its_conditions(content):
    lines = content.dialogue['vesper'].lines
    ids = [line.id for line in lines]
    at = ids.index('first-done')
    assert ids[at-2:at+1] == ['first-done-hook', 'first-done-hook-forecast', 'first-done']
    base = lines[at].when
    assert base == (f'completed_contract {FIRST_JOB}', 'not_signatory')
    assert lines[at-2].when == (*base, f'core_ran {HALO}') and lines[at-1].when == (*base, 'got_forecast')
    assert lines[at-2].required and lines[at-1].required and lines[at].required


def test_the_order_is_job_pointer_then_the_hook_after_a_run_or_the_forecast(content):
    done = frozenset({FIRST_JOB})
    assert said(content, completed=done) == ('first-done', FIRST_DONE)
    assert said(content, completed=done, core_runs={HALO: RUN}) == ('first-done-hook', HOOK)
    assert said(content, completed=done, got_forecast=True) == ('first-done-hook-forecast', HOOK)
    assert said(content, completed=done, core_runs={'lat-civic-ledger': RUN}) == ('first-done', FIRST_DONE)


def test_core_ran_reads_any_saved_run_of_that_core():
    assert DIALOGUE_CONDITIONS['core_ran'] == ('CORE',)
    assert condition(f'core_ran {HALO}', None, Facts(core_runs={HALO: RUN}))
    assert condition(f'core_ran {HALO}', None, Facts(core_runs={HALO: {**RUN, 'said': True, 'traced': True}}))
    assert not condition(f'core_ran {HALO}', None, Facts())
    assert not condition(f'core_ran {HALO}', None, Facts(core_runs={'lat-civic-ledger': RUN}))


def test_the_validator_checks_core_rans_core():
    tree = load_content(ROOT/'src/karst41/content')
    assert not [p for p in validate(tree) if 'core_ran' in str(p)]
    vesper = tree.dialogue['vesper']
    lines = tuple(type(line)(**{**vars(line), 'when': (*line.when[:-1], 'core_ran lat-no-such-core')})
                  if line.id == 'first-done-hook' else line for line in vesper.lines)
    tree.dialogue['vesper'] = type(vesper)(**{**vars(vesper), 'lines': lines})
    assert any("'lat-no-such-core' does not exist" in str(p) for p in validate(tree))


def test_canon_lists_core_ran():
    canon = (ROOT/'docs/world/04-dramatis-personae.md').read_text(encoding='utf-8')
    assert '| `core_ran CORE` | the caller has at least one saved run of that core' in canon
