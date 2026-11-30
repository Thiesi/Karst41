"""#228: the feel-lane check (technical review §1.1 and §8.2)."""

from pathlib import Path

import pytest

from scripts.feel_lane_check import (GUARDED, PINNED, STRING_MODULES, Failure, check, declared_lanes,
                                     declares_feel_lane, report, string_change)

ROOT = Path(__file__).parents[2]
TEXT = "src/karst41/door/screens.py"
PRINTS = {"p3": {"sha256": "a" * 64, "cases": 1, "handlers": {}}, "mechanics": {"sha256": "b" * 64}}


@pytest.mark.parametrize("body", [
    "**Lane:** feel lane",
    "**Lane: feel lane** (technical review §1.1).",
    "Part of #1.\n\nLane: Feel lane. A line change.",
    "Closes #228. **Lane: feel lane** (technical review §1.1).",
    "Part of #1. **Lane:** feel-lane, a line change.",
    "**Lane**: feel lane",                  # #330 head review 7268618700
    "**Lane**: Feel lane. One line.",
    "__Lane__ : feel lane",
    "## Lane\nfeel lane\n",
    "## Lane\n\n**Feel lane.**",
])
def test_228_a_declaration_is_recognised(body):
    assert declares_feel_lane(body)


@pytest.mark.parametrize("body", [
    None, "",
    "**Lane: rule lane** (technical review §1.1). It changes runtime Python, so it isn't feel lane.",
    "**Lane:** rule lane, not feel lane.",
    "- **Feel lane:** content and presentation strings only.",
    "The feel lane check is #228.",
    "Closes #228. **Lane: rule lane.** CI and scripts only.",
    "Slice: S48 §2. Rule lane. Base: main.",
    "**Feel lane:** feel lane PRs need a capture pair.",
    "Only the rule lane\nfeel lane PRs are lighter.",
    "## Rule lane\nfeel lane PRs are lighter.",
])
def test_228_anything_else_is_not_a_declaration(body):
    assert not declares_feel_lane(body)


@pytest.mark.parametrize("body", [
    "Examples: `**Lane:** feel lane`, `**Lane: feel lane**` and ``Lane: feel-lane``.",
    "Declare it like this:\n\n```\n**Lane:** feel lane\n```\n",
    "~~~md\nLane: feel lane\n~~~",
    "> Lane: feel lane\n\nA quoted earlier description.",
])
def test_228_quoted_syntax_declares_nothing(body):
    assert declared_lanes(body) == set() and not declares_feel_lane(body)


def test_228_prose_after_code_still_counts():
    body = "Syntax: `Lane: rule lane`.\n\n```\nLane: rule lane\n```\n\n**Lane:** feel lane. One line changes."
    assert declared_lanes(body) == {"feel"} and declares_feel_lane(body)


def test_228_this_prs_own_description_is_rule_lane():
    body = (Path(__file__).parent/"fixtures/pr-330-body.md").read_text(encoding="utf-8")
    assert "`**Lane:** feel lane`" in body  # It quotes the syntax.
    assert declared_lanes(body) == {"rule"} and not declares_feel_lane(body)


def test_228_both_lanes_fail_and_ask_for_one(monkeypatch, capsys):
    from scripts.feel_lane_check import main
    body = "**Lane:** feel lane.\n\nLater: **Lane: rule lane**."
    assert declared_lanes(body) == {"feel", "rule"} and not declares_feel_lane(body)
    monkeypatch.setenv("PR_BODY", body)
    assert main(["declared"]) == 1
    out, err = capsys.readouterr()
    assert out.strip() == "feel=false" and "Declare one lane" in err
    monkeypatch.setenv("PR_BODY", "**Lane:** feel lane")
    assert main(["declared"]) == 0 and capsys.readouterr().out.strip() == "feel=true"


def test_228_the_listed_paths_exist():
    for path in STRING_MODULES | PINNED:
        assert (ROOT/path).is_file(), path
    for prefixes in GUARDED.values():
        for path in prefixes:
            assert (ROOT/path).exists(), path


def test_228_no_module_is_both_string_only_and_guarded():
    from scripts.feel_lane_check import guarded
    assert not [path for path in STRING_MODULES if guarded(path)]


OLD = '''"""Screens."""

LIMIT = 4


def title(name):
    if name == "wake":
        return {"text": "Welcome back, %s." % name, "key": "title"}
    return {"text": f"Hello {name:>5}, caller.", "hint": "Press {key}".format(key="E")}
'''


@pytest.mark.parametrize("old, new", [
    ('"Welcome back, %s."', '"Back again, %s."'),
    ('"Hello {name:>5}, caller."', '"Evening {name:>5}. Mind the shutters."'),
    ('"Press {key}"', '"Press {key} to enter"'),
    ('"""Screens."""', '"""Local screens, reworded."""'),
])
def test_228_text_only_changes_pass(old, new):
    assert string_change(TEXT, OLD, OLD.replace(old, new)) is None


@pytest.mark.parametrize("old, new, why", [
    ('name == "wake"', 'name == "woke"', "is compared"),
    ('"key": "title"', '"keys": "title"', "dictionary key"),
    ('"Welcome back, %s."', '"Welcome back."', "format fields"),
    ('"Press {key}"', '"Press {button}"', "format fields"),
    ('{name:>5}', '{name:>9}', "format spec"),
    ('LIMIT = 4', 'LIMIT = 5', "changes code"),
    ('return {"text"', 'return {"text": name, "texts"', "changes code"),
    ('"Welcome back, %s." % name', '"Welcome back, %s." % name.upper()', "changes code"),
    ('def title(name):', 'def title(name:', "does not parse"),
])
def test_228_anything_but_text_fails(old, new, why):
    assert why in string_change(TEXT, OLD, OLD.replace(old, new))


def test_228_a_fit_limit_may_change_in_its_own_module_only():
    old = 'TALK_LINE_ROWS = 4\nOTHER = 2\n'
    assert string_change("src/karst41/door/fit.py", old, old.replace("= 4", "= 5")) is None
    assert "changes code" in string_change("src/karst41/door/fit.py", old, old.replace("= 2", "= 3"))
    assert "changes code" in string_change(TEXT, old, old.replace("= 4", "= 5"))
    assert "within 1..11" in string_change("src/karst41/door/fit.py", old, old.replace("= 4", "= 0"))


def source_of(files):
    return lambda side, path: files.get((side, path))


def conditions(failures):
    return sorted({(f.condition, f.path) for f in failures})


def test_228_content_data_text_and_tests_pass():
    old_test = 'def test_x():\n    assert line() == "Old line."\n'
    files = {("base", TEXT): OLD, ("head", TEXT): OLD.replace("Welcome back", "Evening"),
             ("base", "tests/door/test_x.py"): old_test,
             ("head", "tests/door/test_x.py"): old_test.replace("Old line.", "New line.")}
    changes = [("M", "src/karst41/content/dialogue/row-card-player.json"), ("M", TEXT),
               ("M", "tests/door/test_x.py"), ("M", "tests/door/golden/zone.ans"),
               ("A", "docs/ops/captures/x/before-80x24.txt")]
    assert check(changes, source_of(files), PRINTS, PRINTS) == []


def test_228_each_condition_is_named():
    changes = [("M", "src/karst41/server/commerce.py"),      # 1: logic
               ("M", "src/karst41/content/validate.py"),     # 1: content Python is not content
               ("A", "tests/door/test_new.py"),              # 1: a new Python file
               ("M", ".github/workflows/feel-lane.yml"),     # 1: CI configuration
               ("M", "tests/presentation/mechanics.json"),   # 2: a pinned record
               ("M", "src/karst41/server/storage/db.py"),    # 1 and 3: persistence
               ("M", "src/karst41/server/views/looks.py")]   # 1 and 3: visibility
    moved = {**PRINTS, "p3": {**PRINTS["p3"], "sha256": "c" * 64}}
    failures = check(changes, source_of({}), PRINTS, moved)
    assert conditions(failures) == [
        (1, ".github/workflows/feel-lane.yml"), (1, "src/karst41/content/validate.py"),
        (1, "src/karst41/server/commerce.py"), (1, "src/karst41/server/storage/db.py"),
        (1, "src/karst41/server/views/looks.py"), (1, "tests/door/test_new.py"),
        (2, "(p3)"), (2, "tests/presentation/mechanics.json"),
        (3, "src/karst41/server/storage/db.py"), (3, "src/karst41/server/views/looks.py")]
    text = report(failures)
    assert "belongs in the rule lane" in text
    for number in (1, 2, 3):
        assert f"Condition {number} fails" in text
    assert "(p3): moves: aaaaaaaaaaaa -> cccccccccccc" in text


def test_228_fingerprints_that_cannot_be_computed_fail_condition_2():
    assert conditions(check([], source_of({}), PRINTS, None)) == [(2, "(fingerprints)")]
    broken = {**PRINTS, "mechanics": {"error": "KeyError: 'zones'"}}
    assert "error: KeyError" in report(check([], source_of({}), PRINTS, broken))


def test_228_a_clean_report_says_so():
    assert report([]).startswith("Feel lane: all three conditions hold")
    assert "Condition 3 fails" in report([Failure(3, "src/karst41/version.py", "persistence code")])


def test_228_a_python_file_that_cannot_be_read_fails():
    assert conditions(check([("M", TEXT)], source_of({("base", TEXT): OLD}), PRINTS, PRINTS)) == [(1, TEXT)]


def test_228_git_output_is_read_as_utf8(tmp_path):
    import subprocess
    from scripts.feel_lane_check import _changes, _show
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@invalid", *args],
                       check=True, capture_output=True)
    git("init", "-q")
    (tmp_path/"screens.py").write_text('LINE = "Matrix界 ← back"\n', encoding="utf-8")
    git("add", "."), git("commit", "-qm", "one")
    (tmp_path/"screens.py").write_text('LINE = "Matrix界 ← back"\nX = 1\n', encoding="utf-8")
    git("commit", "-qam", "two")
    assert _changes(tmp_path, "HEAD~1", "HEAD") == [("M", "screens.py")]
    assert "界" in _show(tmp_path, "HEAD~1", "screens.py")
    assert _show(tmp_path, "HEAD~1", "missing.py") is None


def test_228_fit_limits_stay_within_the_80x24_talk_page():
    from karst41.content.validate import TALK_WIDTH
    from karst41.layout import compute
    from scripts.feel_lane_check import FIT_LIMITS
    talk = compute(80, 24).menu.talk
    assert FIT_LIMITS[("src/karst41/door/fit.py", "TALK_LINE_ROWS")] == (1, talk.height - 2 - 1)
    assert FIT_LIMITS[("src/karst41/door/fit.py", "TALK_LABEL_CELLS")] == (1, TALK_WIDTH)
    old = 'TALK_LINE_ROWS = 4\nTALK_LABEL_CELLS = 40\n'
    fit = "src/karst41/door/fit.py"
    rows = "TALK_LINE_ROWS = 4"
    assert string_change(fit, old, old.replace(rows, "TALK_LINE_ROWS = 11")) is None
    assert "within 1..11" in string_change(fit, old, old.replace(rows, "TALK_LINE_ROWS = 12"))
    assert "within 1..11" in string_change(fit, old, old.replace(rows, "TALK_LINE_ROWS = 5000"))
    assert string_change(fit, old, old.replace("= 40", "= 66")) is None
    assert "within 1..66" in string_change(fit, old, old.replace("= 40", "= 1000"))


KEYED = '''import re

__all__ = ["title"]


def title(d, s):
    label = d.get("title", "Untitled")
    if s.startswith("A") or s.split("|") or re.match("^Z", s):
        return s.replace("old", "new") + ", ".join(d) + "Seen {n}".format(n=1) + toast("Saved.")
'''


@pytest.mark.parametrize("old, new, why", [
    ('d.get("title"', 'd.get("name"', "lookup or match argument (.get)"),
    ('s.startswith("A")', 's.startswith("B")', "(.startswith)"),
    ('s.split("|")', 's.split(",")', "(.split)"),
    ('replace("old"', 'replace("older"', "(.replace)"),
    ('re.match("^Z"', 're.match("^Y"', "regular expression (re.match)"),
    ('["title"]', '["name"]', "exported name"),
])
def test_228_strings_that_look_things_up_fail(old, new, why):
    assert why in string_change(TEXT, KEYED, KEYED.replace(old, new))


@pytest.mark.parametrize("old, new", [
    ('"Untitled"', '"No title"'),          # a default value, not the key
    ('"new")', '"newer")'),                 # replace's replacement text
    ('", ".join', '" / ".join'),            # a join separator
    ('"Seen {n}"', '"Seen {n} times"'),
    ('"Saved."', '"Kept."'),
])
def test_228_text_beside_lookups_still_passes(old, new):
    assert string_change(TEXT, KEYED, KEYED.replace(old, new)) is None


@pytest.mark.parametrize("path", ["pyproject.toml", "deploy/systemd/karst41.service", "scripts/README.md",
                                  "MANIFEST.in", ".gitattributes", ".github/pull_request_template.md"])
def test_228_packaging_deployment_and_scripts_are_code(path):
    assert conditions(check([("M", path)], source_of({}), PRINTS, PRINTS)) == [(1, path)]


def test_228_html_comments_declare_nothing():
    assert declared_lanes("**Lane:** rule lane.\n\n<!-- Lane: feel lane -->") == {"rule"}
    assert declared_lanes("<!--\nLane: feel lane\n-->\nLane: rule lane") == {"rule"}


@pytest.mark.parametrize("body", [  # #330 head review 7268802639
    "Don't use the `x flag here.\n\n**Lane: feel lane**\n\nlater `y` ok",
    "Comments like `<!--` are ignored.\n\n**Lane: feel lane**",
    "A stray <!-- opener.\n\n**Lane: feel lane**",
    "One ` here,\n\nanother ` there.\n\n**Lane: feel lane**",
])
def test_228_a_stray_backtick_or_comment_opener_hides_nothing(body):
    assert declared_lanes(body) == {"feel"}


def test_228_a_mention_without_a_declaration_fails(monkeypatch, capsys):
    from scripts.feel_lane_check import main
    monkeypatch.setenv("PR_BODY", "This is a feel-lane PR.")
    assert main(["declared"]) == 1  # #330 head review 7269378557: never pass it unjudged.
    out, err = capsys.readouterr()
    assert out.strip() == "feel=false" and "declares no lane" in err and "Declare one lane" in err
    monkeypatch.setenv("PR_BODY", "**Lane: rule lane.** Not the feel lane.")
    assert main(["declared"]) == 0
    out, err = capsys.readouterr()
    assert out.strip() == "feel=false" and err == ""


def test_228_fingerprints_broken_the_same_way_on_both_sides_fail():
    error = {"p3": {"error": "ImportError: x"}, "mechanics": {"error": "KeyError: y"}}
    failures = check([], source_of({}), error, dict(error))  # #330 head review 7269378557
    assert conditions(failures) == [(2, "(mechanics)"), (2, "(p3)")]
    assert "not computed at the base and head" in report(failures)
    assert conditions(check([], source_of({}), {"p3": PRINTS["p3"]}, {"p3": PRINTS["p3"]})) == [(2, "(mechanics)")]


@pytest.mark.parametrize("path", ["src/sitecustomize.pyc", "src/karst41/fast.so", "src/karst41/content/x.pth",
                                  "tests/fixtures/world/x.pyd", "src/karst41/door/glyphs.txt"])
def test_228_code_without_source_and_package_files_outside_content_fail(path):
    assert conditions(check([("A", path)], source_of({}), PRINTS, PRINTS)) == [(1, path)]


def test_228_content_data_under_src_still_passes():
    assert check([("A", "src/karst41/content/maps/new.map"), ("M", "src/karst41/content/npcs.json")],
                 source_of({}), PRINTS, PRINTS) == []


@pytest.mark.parametrize("body", [  # #330 head review 7269437235
    "Lane: feel", "**Lane:** Feel (strings only)", "Lane: *feel* lane", "Lane: **feel** lane",
    "Lane: feel  lane", "Lane: feel_lane", "Lane: feel lane", "**Lane:** Feel — strings only",
])
def test_228_a_feel_lane_label_in_other_words_is_still_feel(body):
    assert declared_lanes(body) == {"feel"}


@pytest.mark.parametrize("body", ["**Lane:** strings only", "Lane: TBD", "## Lane\n\nTo be decided."])
def test_228_a_lane_label_naming_neither_lane_fails(body, monkeypatch, capsys):
    from scripts.feel_lane_check import lane_labels, main
    assert None in lane_labels(body)
    monkeypatch.setenv("PR_BODY", body)
    assert main(["declared"]) == 1
    out, err = capsys.readouterr()
    assert out.strip() == "feel=false" and "names neither lane" in err
