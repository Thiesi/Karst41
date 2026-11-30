"""The feel-lane check (technical review §1.1 and §8.2, #228).

A PR whose description declares the feel lane ("Lane: feel lane") must
meet three conditions. This script checks them and names every one that
fails:

1. **No Python outside presentation strings.** A changed `.py` file must
   be on `STRING_MODULES` (or be a test), and its change must touch only
   string literals in text positions, or a named fit limit
   (`FIT_LIMITS`). Python under `src/karst41/content/` counts too: it is
   the loader, schema and validator, not content. CI, packaging,
   deployment and scripts (`CODE_PATHS`) count as code.
2. **No fingerprint moves.** P3's interaction digest and the mechanics
   fingerprint are recomputed at the merge base and at the head, with the
   merge base's harness, and compared. The owner-approved records
   (`PINNED`) must not change either.
3. **No persistence or visibility code.** No file under `GUARDED` may
   change, whatever the change is.

Run by `.github/workflows/feel-lane.yml`, always from the default
branch's copy, so a PR cannot change the rule that judges it. The pure
functions (`declares_feel_lane`, `string_change`, `check`) are tested in
`tests/deploy/test_feel_lane_check.py`.
"""

import argparse
import ast
import json
import os
import re
import string
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from collections.abc import Callable, Iterable

# A lane label: "Lane:" anywhere in the prose, with emphasis on either side
# of the colon ("**Lane**:"), or a "## Lane" heading. Not "Feel lane: ..." or
# "rule lane: ...". Code, comments and quotes are not prose (see `prose`).
LABEL = re.compile(r"(?<![A-Za-z] )(?<![A-Za-z0-9])lane[*_]*[ \t]*(?::|\n)", re.IGNORECASE)
# What a label names: "feel" or "rule", leniently ("*feel* lane", "Feel (strings
# only)", "feel_lane", a no-break space). Anything else is no lane.
NAMED = re.compile(r"[\s*_ ]*(feel|rule)(?![A-Za-z])", re.IGNORECASE)
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?(?:^ {0,3}\1[`~]*[ \t]*$|\Z)", re.MULTILINE | re.DOTALL)
# A code span never crosses a blank line, and an unmatched backtick is
# literal (CommonMark), so a stray backtick cannot hide a declaration.
_SPAN = re.compile(r"(`+)(?!`)(?:(?!\n[ \t]*\n).)*?(?<!`)\1(?!`)", re.DOTALL)
_QUOTE = re.compile(r"^ {0,3}>.*$", re.MULTILINE)
# Only a closed comment, looked for after code spans are gone, so a quoted
# `<!--` hides nothing.
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_MENTION = re.compile(r"feel[ -]lane", re.IGNORECASE)

# Modules whose player-visible text a feel-lane PR may change. Only string
# literals in text positions may change in them (see `string_change`).
# Modules that also decide what one caller is shown about another are not
# here; they are in GUARDED.
STRING_MODULES = frozenset({
    "src/karst41/door/chrome.py",            # frame, view headers, transient chrome
    "src/karst41/door/screens.py",           # connection and help screens
    "src/karst41/door/fit.py",               # talk, menu and log fitting (P12)
    "src/karst41/door/present/chrome.py",    # presentation chrome (P5)
    "src/karst41/door/present/screen.py",    # presentation screen frame (P5)
    "src/karst41/door/views/lattice.py",     # Lattice drawing
    "src/karst41/formatting.py",             # compact numeric text
    "src/karst41/hints.py",                  # E/J hint groups (terminal UI 11)
    "src/karst41/truce_text.py",             # the truce price lines (S44)
    "src/karst41/server/event_views.py",     # event menus and notices
    "src/karst41/server/market_views.py",    # market menus
    "src/karst41/server/progression_views.py",
    "src/karst41/server/relay_views.py",
    "src/karst41/server/contracts/panels.py",
    "src/karst41/server/wake.py",            # Wake screens
})

# Tests may change their expected text alongside the strings they check.
TEST_PREFIX = "tests/"

# Numeric module constants a feel-lane PR may change: fit limits only, each
# within the 80x24 talk page (layout.compute(80, 24).menu.talk is 66 x 14).
FIT_LIMITS = {
    # A line may take at most the page's rows less the leave row, its gap
    # and one offer (content/validate.py, TALK_OFFERS_MAX).
    ("src/karst41/door/fit.py", "TALK_LINE_ROWS"): (1, 14 - 2 - 1),
    # A label is at most the page's width.
    ("src/karst41/door/fit.py", "TALK_LABEL_CELLS"): (1, 66),
}

# Files outside Python that are code: CI, packaging, deployment, scripts.
CODE_PATHS = (".github/", "deploy/", "scripts/", "pyproject.toml", "MANIFEST.in", ".gitattributes")
# Code without source, anywhere: the head's package runs in `head-prints`,
# and a sourceless module would run there unseen (head review 7269378557).
BINARY_CODE = (".pyc", ".pyo", ".pyd", ".so", ".dll", ".dylib", ".pth")
# Under src/, only Python and content data; anything else is code.
CONTENT_PREFIX = "src/karst41/content/"

# Owner-approved fingerprint records (condition 2).
PINNED = frozenset({
    "tests/presentation/interaction-baseline.json",          # P3 digest
    "docs/ops/captures/issue104-hint-labels/focus-labels-repins.json",  # P3 focus labels
    "tests/presentation/mechanics.json",                     # mechanics fingerprint
})

# Persistence and visibility code (condition 3). A trailing slash names a
# directory.
GUARDED = {
    "persistence": (
        "src/karst41/server/storage/",       # database, writer thread, lease, migrations
        "src/karst41/server/io.py",          # loop side of persistence (S47)
        "src/karst41/server/players.py",     # player records, remembered terrain
        "src/karst41/server/copying.py",     # copies on the save path
        "src/karst41/version.py",            # storage and protocol versions
    ),
    "visibility": (
        "src/karst41/server/world/sight.py",       # line of sight
        "src/karst41/server/world/zone.py",        # remembered terrain at login (#326)
        "src/karst41/server/views/",               # sight, memory, camera, caller masks, deltas
        "src/karst41/npc_presentation.py",         # template disclosure, covers
        "src/karst41/server/npcs/engine.py",       # public relation (NEARBY)
        "src/karst41/server/combat/engine.py",     # presented relation (NEARBY, cover)
        "src/karst41/server/core.py",              # interaction disclosure
        "src/karst41/door/present/zone.py",        # caller-masked places and NEARBY drawing
        "src/karst41/door/present/places.py",      # disclosed place records
        "src/karst41/door/views/zone.py",          # authorised zone view
    ),
}

CONDITIONS = {
    1: "Python outside content and presentation strings",
    2: "a fingerprint moves",
    3: "persistence or visibility code changes",
}


@dataclass(frozen=True)
class Failure:
    condition: int
    path: str
    reason: str


def prose(body: str | None) -> str:
    """The description without fenced code, inline code spans or blockquote lines,
    so quoting the declaration syntax never declares a lane."""
    text = _SPAN.sub("", _FENCE.sub("", (body or "").replace("\r\n", "\n")))
    return _QUOTE.sub("", _COMMENT.sub("", text))


def lane_labels(body: str | None) -> list[str | None]:
    """What each lane label in the prose names: "feel", "rule", or None when it
    names neither (#330 head review 7269437235)."""
    text = prose(body)
    named = (NAMED.match(text, label.end()) for label in LABEL.finditer(text))
    return [match.group(1).lower() if match else None for match in named]


def declared_lanes(body: str | None) -> set[str]:
    """The lanes the description declares in its prose: none, one, or (an error) both."""
    return {lane for lane in lane_labels(body) if lane}


def declares_feel_lane(body: str | None) -> bool:
    """True when the description declares the feel lane and only the feel lane."""
    return declared_lanes(body) == {"feel"}


def guarded(path: str) -> str | None:
    for kind, prefixes in GUARDED.items():
        if any(path == p or (p.endswith("/") and path.startswith(p)) for p in prefixes):
            return kind
    return None


# --- condition 1: string-only changes -------------------------------------------

_LOOKUPS = {"getattr", "setattr", "hasattr", "delattr", "__import__", "import_module"}
# Methods whose first argument is a key, prefix, separator or needle, not
# text (#330 head reviews 7267628314 and 7267765572).
_KEYED = {"get", "pop", "setdefault", "startswith", "endswith", "removeprefix", "removesuffix",
          "find", "rfind", "index", "rindex", "count", "split", "rsplit", "partition", "rpartition",
          "strip", "lstrip", "rstrip"}


def _fields(text: str) -> tuple[list[tuple[str | None, str | None, str | None]], list[str]]:
    """The str.format fields and %-specifiers a string carries."""
    try:
        braces = [(name, spec, conv) for _, name, spec, conv in string.Formatter().parse(text)
                  if name is not None]
    except ValueError:
        braces = [("<unparsable>", None, None)]
    percents = re.findall(r"%(?:\([^)]*\))?[-#0 +]*(?:\*|\d+)?(?:\.(?:\*|\d+))?[diouxXeEfFgGcrsa%]", text)
    return braces, percents


def _parents(tree: ast.AST) -> dict[ast.AST, ast.AST]:
    return {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}


def _position(node: ast.AST, parents: dict[ast.AST, ast.AST]) -> str | None:
    """Why a string at this place is not plain text, or None if it is."""
    child, parent = node, parents.get(node)
    while isinstance(parent, (ast.Tuple, ast.List, ast.Set)):
        child, parent = parent, parents.get(parent)
    if isinstance(parent, ast.Compare):
        return "is compared"
    if isinstance(parent, ast.Subscript) and child is parent.slice:
        return "is a lookup key"
    if isinstance(parent, ast.Dict) and child in parent.keys:
        return "is a dictionary key"
    if isinstance(parent, (ast.MatchValue, ast.MatchSingleton, ast.MatchMapping)):
        return "is a match pattern"
    if isinstance(parent, ast.Call) and isinstance(parent.func, (ast.Name, ast.Attribute)):
        name = parent.func.id if isinstance(parent.func, ast.Name) else parent.func.attr
        if name in _LOOKUPS:
            return f"names an attribute or module ({name})"
        if child in parent.args and isinstance(parent.func, ast.Attribute):
            first = parent.args.index(child) == 0
            if first and (name in _KEYED or name == "replace"):
                return f"is a lookup or match argument (.{name})"
            if isinstance(parent.func.value, ast.Name) and parent.func.value.id == "re" and first:
                return f"is a regular expression (re.{name})"
    if isinstance(parent, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
        targets = parent.targets if isinstance(parent, ast.Assign) else [parent.target]
        if any(isinstance(t, ast.Name) and t.id == "__all__" for t in targets):
            return "is an exported name (__all__)"
    up = parent
    while up is not None:
        if isinstance(up, ast.FormattedValue) and up.format_spec is not None:
            return "is an f-string format spec"
        up = parents.get(up)
    return None


def _normalise(tree: ast.AST, path: str) -> list[tuple[ast.AST, Any, str | None]]:
    """Blank every string literal and allowed fit limit, in walk order; return
    (node, value, fit limit name or None) for each."""
    blanked: list[tuple[ast.AST, Any, str | None]] = []
    limits = {name for module, name in FIT_LIMITS if module == path}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in limits and isinstance(node.value, ast.Constant) \
                and type(node.value.value) is int:
            blanked.append((node.value, node.value.value, node.targets[0].id))
            node.value.value = 0
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            blanked.append((node, node.value, None))
            node.value = ""
    return blanked


def string_change(path: str, old: str, new: str) -> str | None:
    """None if `new` differs from `old` only in text; otherwise why not."""
    try:
        old_tree, new_tree = ast.parse(old), ast.parse(new)
    except SyntaxError as error:
        return f"does not parse ({error.msg}, line {error.lineno})"
    parents = _parents(new_tree)
    old_values, new_values = _normalise(old_tree, path), _normalise(new_tree, path)
    if ast.dump(old_tree) != ast.dump(new_tree):
        return "changes code, not only text"
    for (_, before, _), (node, after, limit) in zip(old_values, new_values):
        if before == after or path.startswith(TEST_PREFIX):
            continue  # A test compares the text it expects; any literal may change there.
        line = getattr(node, "lineno", "?")
        if limit is not None:
            low, high = FIT_LIMITS[(path, limit)]
            if not low <= after <= high:
                return f"line {line}: {limit} must stay within {low}..{high} (the 80x24 talk page)"
            continue
        where = _position(node, parents)
        if where:
            return f"line {line}: a changed string {where}"
        if _fields(before) != _fields(after):
            return f"line {line}: a changed string changes its format fields"
    return None


# --- the check -----------------------------------------------------------------

def check(changes: Iterable[tuple[str, str]], source: Callable[[str, str], str | None],
          base_prints: dict[str, Any] | None, head_prints: dict[str, Any] | None) -> list[Failure]:
    """Every failed condition. `changes` is (status, path) with status A, M or D;
    `source(side, path)` returns a file's text on side "base" or "head"."""
    failures: list[Failure] = []
    for status, path in changes:
        if any(path == p or (p.endswith("/") and path.startswith(p)) for p in CODE_PATHS):
            failures.append(Failure(1, path, "CI, packaging, deployment or scripts: code"))
        elif path.lower().endswith(BINARY_CODE):
            failures.append(Failure(1, path, "compiled or importable code without source"))
        elif path.startswith("src/") and not path.endswith(".py") and not path.startswith(CONTENT_PREFIX):
            failures.append(Failure(1, path, "a non-Python file in the package, outside content"))
        elif path.endswith(".py"):
            listed = path in STRING_MODULES or path.startswith(TEST_PREFIX)
            if not listed:
                failures.append(Failure(1, path, "not a presentation-string module"))
            elif status != "M":
                failures.append(Failure(1, path, "added or removed" if status == "A" else "removed"))
            else:
                old, new = source("base", path), source("head", path)
                why = "could not be read" if old is None or new is None else string_change(path, old, new)
                if why:
                    failures.append(Failure(1, path, why))
        if path in PINNED:
            failures.append(Failure(2, path, "an owner-approved fingerprint record changes"))
        kind = guarded(path)
        if kind:
            failures.append(Failure(3, path, f"{kind} code"))
    if base_prints is None or head_prints is None:
        failures.append(Failure(2, "(fingerprints)", "could not be computed at both base and head"))
    else:
        for name in sorted(set(base_prints) | set(head_prints) | {"p3", "mechanics"}):
            sides = {"base": base_prints.get(name), "head": head_prints.get(name)}
            broken = [side for side, value in sides.items() if not (isinstance(value, dict) and "sha256" in value)]
            if broken:  # An equal error on both sides measures nothing (head review 7269378557).
                failures.append(Failure(2, f"({name})", f"not computed at the {' and '.join(broken)}: "
                                                       + "; ".join(_short(sides[side]) for side in broken)))
            elif base_prints.get(name) != head_prints.get(name):
                failures.append(Failure(2, f"({name})", f"moves: {_short(base_prints.get(name))} -> "
                                                       f"{_short(head_prints.get(name))}"))
    return failures


def _short(value: Any) -> str:
    if isinstance(value, dict) and "sha256" in value:
        return str(value["sha256"])[:12]
    if isinstance(value, dict) and "error" in value:
        return "error: " + str(value["error"])[:120]
    return str(value)[:40]


def report(failures: list[Failure]) -> str:
    if not failures:
        return "Feel lane: all three conditions hold (technical review §1.1)."
    lines = ["Feel lane: this PR fails the feel lane and belongs in the rule lane (technical review §1.1).", ""]
    for number in sorted({f.condition for f in failures}):
        lines.append(f"Condition {number} fails: {CONDITIONS[number]}.")
        lines.extend(f"- {f.path}: {f.reason}" for f in failures if f.condition == number)
        lines.append("")
    lines.append('Change the description to "Lane: rule lane" for a full review.')
    return "\n".join(lines)


# --- fingerprints --------------------------------------------------------------

def fingerprints(root: Path) -> dict[str, Any]:
    """P3's digest and the mechanics fingerprint of the tree at `root`.

    The caller puts the judging harness (`tests`) and `root/src` on the
    path, so the harness is the merge base's while the code and content
    are the side being measured.
    """
    from karst41.content.loader import load_content
    from tests.presentation.interaction_matrix import run_matrix
    from tests.presentation.mechanics import fingerprint

    out: dict[str, Any] = {}
    try:
        result, _ = run_matrix(root)
        out["p3"] = {"sha256": result["sha256"], "cases": result["cases"], "handlers": result["handlers"]}
    except Exception as error:  # A head that breaks the matrix moves it.
        out["p3"] = {"error": f"{type(error).__name__}: {error}"}
    try:
        out["mechanics"] = {"sha256": fingerprint(load_content(root/"src/karst41/content"))["sha256"]}
    except Exception as error:
        out["mechanics"] = {"error": f"{type(error).__name__}: {error}"}
    return out


# --- command line --------------------------------------------------------------

def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True).stdout.decode("utf-8")


def _changes(repo: Path, base: str, head: str) -> list[tuple[str, str]]:
    out = _git(repo, "diff", "--name-status", "--no-renames", "-z", base, head)
    parts = [p for p in out.split("\0") if p]
    return [(parts[i][0], parts[i + 1]) for i in range(0, len(parts), 2)]


def _show(repo: Path, rev: str, path: str) -> str | None:
    result = subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{path}"], capture_output=True)
    if result.returncode:
        return None
    try:
        return result.stdout.decode("utf-8")
    except UnicodeDecodeError:
        return None  # Unreadable source fails condition 1; it never passes as empty.


def _load(path: str | None) -> dict[str, Any] | None:
    if not path or not Path(path).is_file():
        return None
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("declared", help="print feel=true|false from $PR_BODY; fail if both lanes are declared")
    prints = sub.add_parser("fingerprints", help="compute fingerprints of a tree")
    prints.add_argument("--root", required=True, type=Path)
    prints.add_argument("--out", required=True, type=Path)
    run = sub.add_parser("check", help="check the three conditions")
    run.add_argument("--repo", required=True, type=Path)
    run.add_argument("--base", required=True)
    run.add_argument("--head", required=True)
    run.add_argument("--base-prints")
    run.add_argument("--head-prints")
    args = parser.parse_args(argv)

    if args.command == "declared":
        body = os.environ.get("PR_BODY")
        labels = lane_labels(body)
        lanes = {lane for lane in labels if lane}
        print(f"feel={'true' if lanes == {'feel'} else 'false'}")
        if None in labels:
            print("::error title=Feel lane::A lane label in the description names neither lane. Declare one "
                  "lane, \"Lane: feel lane\" or \"Lane: rule lane\" (technical review §1.1).", file=sys.stderr)
            return 1
        if not lanes and _MENTION.search(body or ""):
            # Ambiguous: never pass a PR that talks about the feel lane unjudged (head review 7269378557).
            print("::error title=Feel lane::The description mentions the feel lane but declares no lane in its "
                  "prose. Declare one lane, \"Lane: feel lane\" or \"Lane: rule lane\", outside code, comments "
                  "and quotes (technical review §1.1).", file=sys.stderr)
            return 1
        if len(lanes) > 1:
            print("::error title=Feel lane::The description declares both the feel lane and the rule lane. "
                  "Declare one lane (technical review §1.1).", file=sys.stderr)
            return 1
        return 0
    if args.command == "fingerprints":
        args.out.write_text(json.dumps(fingerprints(args.root.resolve()), indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
        return 0
    revs = {"base": args.base, "head": args.head}
    failures = check(_changes(args.repo, args.base, args.head),
                     lambda side, path: _show(args.repo, revs[side], path),
                     _load(args.base_prints), _load(args.head_prints))
    text = report(failures)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")
    for f in failures:
        print(f"::error title=Feel lane, condition {f.condition}::{f.path}: {f.reason}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
