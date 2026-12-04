"""#316 batch item 7 (technical lead 7409328156): each `Facts` field's docstring sits under it.

#369 put `got_forecast` between `core_runs` and its docstring, which left the
"#350 4e: the caller's latest run ..." string under `got_forecast`'s own one.
"""

import ast
import inspect

from karst41.server import dialogue


def test_no_facts_field_carries_two_docstrings_and_core_runs_keeps_its_own():
    tree = ast.parse(inspect.getsource(dialogue.Facts))
    body = tree.body[0].body
    docs = {}
    for before, node in zip(body, body[1:]):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            assert isinstance(before, ast.AnnAssign), f'a second docstring follows line {before.lineno}: {node.value.value!r}'
            docs[before.target.id] = node.value.value
    assert docs['core_runs'].startswith("#350 4e: the caller's latest run of each core"), docs.get('core_runs')
    assert docs['got_forecast'].startswith('#369: bought or lifted'), docs.get('got_forecast')
