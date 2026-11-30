Closes #228. **Lane: rule lane.** CI and scripts only, so no S11 run (technical lead). Technical review §1.1 and §8.2.

**For the technical lead to review:** the allowlist, the path list and the six choices below.

## What it does
`.github/workflows/feel-lane.yml` runs `scripts/feel_lane_check.py` on every PR event, including description edits.
- **Only declared PRs are judged.** A PR is checked only if its description declares the feel lane anywhere, as in `**Lane:** feel lane`, `**Lane: feel lane**` or `Lane: feel-lane`. Any other PR passes at the first step. "Lane: rule lane, not feel lane" and a bullet such as "**Feel lane:** …" are not declarations (tested). Of the last 200 PR descriptions, only this PR's probe matched.
- **On failure** it names every failed condition and every path behind it, then says: "this PR fails the feel lane and belongs in the rule lane (technical review §1.1)". The lines go to the log, the job summary and one annotation per path.
- **The judge is the default branch's copy of the script,** the same as the merge gate, so a PR can't change the rule that judges it. There is one exception, the `Bootstrap` step: until this PR merges, main has no script, so the PR's copy judges. After the merge that step never applies.
- **What is compared:** the merge base of the PR's base and head against the head, so later commits on main don't count against a PR.

## Condition 1: Python outside content and presentation strings
A changed `.py` file passes only if it is on the allowlist (or is a test), it was modified rather than added or removed, and its AST is identical to the base once every string literal is blanked. Each changed string must also:
- sit in a text position. It must not be compared (`==`, `in`), a subscript or dict key, a match pattern, an f-string format spec, or a `getattr`/`import_module` name;
- keep its format fields: the same `{…}` fields and `%` specifiers.

**Allowlist** (`STRING_MODULES`). No module in `src/` holds only text, so these are the modules where player-visible text lives. Only their literals may change:

| Module | What it holds |
|---|---|
| `src/karst41/door/chrome.py` | frame, view headers, transient chrome |
| `src/karst41/door/screens.py` | connection and help screens |
| `src/karst41/door/fit.py` | talk, menu and log fitting (P12) |
| `src/karst41/door/present/chrome.py` | presentation chrome (P5) |
| `src/karst41/door/present/screen.py` | presentation screen frame (P5) |
| `src/karst41/door/views/lattice.py` | Lattice drawing |
| `src/karst41/formatting.py` | compact numeric text |
| `src/karst41/hints.py` | E/J hint groups (terminal UI 11) |
| `src/karst41/truce_text.py` | the truce price lines (S44) |
| `src/karst41/server/event_views.py` | event menus and notices |
| `src/karst41/server/market_views.py` | market menus |
| `src/karst41/server/progression_views.py` | progression menus |
| `src/karst41/server/relay_views.py` | relay menus |
| `src/karst41/server/contracts/panels.py` | contract panels |
| `src/karst41/server/wake.py` | Wake screens |

**Fit limits** (`FIT_LIMITS`): `TALK_LINE_ROWS` and `TALK_LABEL_CELLS` in `door/fit.py`. Each may change as a positive integer, and only in that module.

## Condition 2: a fingerprint moves
- **Recomputed.** P3's digest (sha256, cases, handlers) and the mechanics fingerprint are computed at the merge base and at the head, and any difference fails. Both runs use the merge base's harness (`tests/`), so a PR can't change what is measured. The head run uses the head's `src/` and its fixtures. If either run can't compute a value, that fails too.
- **Pinned records.** These owner-approved records must not change:
  - `tests/presentation/interaction-baseline.json` (P3);
  - `docs/ops/captures/issue104-hint-labels/focus-labels-repins.json` (the P3 focus labels);
  - `tests/presentation/mechanics.json`.

  I found no other fingerprint under an owner approval. `exit-underfoot-baseline.json` is re-pinned by the technical lead and the engineer, not the owner.
- **Cost:** about 25 s for both values on one side.

## Condition 3: persistence or visibility code changes
Any change to these paths fails, whatever it is (`GUARDED`):

**Persistence**
- `src/karst41/server/storage/` (database, writer thread, lease, migrations)
- `src/karst41/server/io.py` (loop side of persistence, S47)
- `src/karst41/server/players.py` (player records, remembered terrain)
- `src/karst41/server/copying.py` (copies on the save path)
- `src/karst41/version.py` (storage and protocol versions)

**Visibility and disclosure**
- `src/karst41/server/world/sight.py` (line of sight)
- `src/karst41/server/world/zone.py` (remembered terrain at login, #326)
- `src/karst41/server/views/` (sight, memory, camera, caller-masked looks, caller-specific presentation, deltas)
- `src/karst41/npc_presentation.py` (template disclosure, covers)
- `src/karst41/server/npcs/engine.py` (`public_relation`, NEARBY)
- `src/karst41/server/combat/engine.py` (`presented_relation`, NEARBY and covers)
- `src/karst41/server/core.py` (interaction disclosure)
- `src/karst41/door/present/zone.py` (caller-masked places, NEARBY drawing)
- `src/karst41/door/present/places.py` (disclosed place records)
- `src/karst41/door/views/zone.py` (the authorised zone view)

No allowlisted module is guarded (tested). Every listed path exists (tested).

## Choices for you to rule on
1. **Python under `src/karst41/content/` counts as Python.** §1.1 says "no Python outside content (`src/karst41/content/`)", but the Python there is the loader, schema and validator. #329 changed `schema.py` and `validate.py` and is plainly rule lane. Only content data is free.
2. **Tests may change, but only their literals.** A line change usually updates the test that expects the line, so test files are treated like the allowlist, with one difference: a literal may change in any position, because tests compare text. A new or removed test file fails, and so does any code change in a test.
3. **`.github/` counts as code (condition 1).** On `pull_request` a PR runs its own copy of the workflow. A PR that edits `feel-lane.yml` is therefore flagged when the job runs. But an edit that stops the job running can't be caught from inside it, so the record should still check that `feel-lane.yml` is untouched.
4. **Logic modules are also listed under condition 3** (`npcs/engine.py`, `combat/engine.py`, `core.py`), even though condition 1 already fails them. That way a failure names the right condition, and adding something to the allowlist later can't open a visibility hole.
5. **Content data that drives disclosure isn't caught.** For example, a template's `poses_as` in `npcs.json` is content, so condition 3 doesn't see it, and the mechanics projection doesn't include spawners. Catching it would need a content-field rule. I haven't built one; tell me if you want it.
6. **Residual risk in allowlisted modules.** A string in a text position there could still be used as a key somewhere else. The position rules and the fingerprints narrow this, but they can't rule it out.

## Not changed
- Technical review §8.2 still lists the check as "not built", and §1.1's by-hand interim stands. Moving it to §8.1 is a process-doc edit, yours or the owner's, after this merges. I can do it in a follow-up.
- Whether the job becomes a required status is the owner's setting.

## Tests and checks
- `tests/deploy/test_feel_lane_check.py` (36):
  - declarations and non-declarations;
  - text-only changes that pass (plain, `%`, f-string text, `.format`, docstring);
  - changes that fail: a compared string, a dict key, a lost `%s`, a renamed field, a format spec, a constant, a code change, a parse error;
  - fit limits in and out of their module;
  - each condition named in one report;
  - fingerprints that can't be computed;
  - unreadable source fails rather than passing as empty;
  - git output read as UTF-8;
  - every listed path exists, and none is both allowlisted and guarded.
- **#329 against its merge base 3aedabaf,** run locally as the job would. It fails all three conditions:
  - condition 1: `schema.py`, `validate.py`, `commerce.py`, `items.py`, `npcs/engine.py`, `npcs/spawn.py`, the test code and the new test files;
  - condition 2: P3 `034997e3…` → `1a30f4bf…` and mechanics `2a36db94…` → `2683089f…`. Computed with the merge base's harness, these are exactly the owner-approved values. The three pinned records changed too;
  - condition 3: `npcs/engine.py`.
- **A scratch commit on 3aedabaf (never pushed)** that changes one dialogue line and one string in `door/screens.py`: all three conditions hold, and both fingerprints equal the base's. Adding a parameter to `title()` fails condition 1 on `door/screens.py`.
- **In CI on this PR** (run 46345014481 at dbb54f0f): I briefly declared the feel lane in this description to exercise the check. It judged the PR and failed condition 1 on `.github/workflows/feel-lane.yml`, `scripts/feel_lane_check.py` and the new test file. Both fingerprints computed at the merge base and the head and matched, so condition 2 held. The description is back to the rule lane.
- **Second bug found and fixed:** the first probe run passed without judging, because the declaration pattern only matched at the start of a line, and PR descriptions name the lane mid-line ("Closes #228. **Lane: …**").
- **First bug found and fixed:** decoding `git show` with the locale codec failed on Windows, and the empty source made a code change pass. Git output is now read as UTF-8, and a file that can't be read fails.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_012bkp4ytbPTGC8oFoEgdERT

