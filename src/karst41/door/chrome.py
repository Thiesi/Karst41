"""The shared frame, view headers, shells and transient chrome.

P2 preserves the existing draw order and glyph/style output. Content
renderers receive Layout and draw only inside their content rectangles.
"""

import re
from itertools import product
from typing import Any

from karst41.layout import Layout, Rect
from karst41.door.cells import CellBuffer, clean_text, display_width, truncate
from karst41.door.palette import Palette
from karst41.door.fit import default_log_rows, wrap_text


def box(buffer: CellBuffer, rect: Rect, palette: Palette, title: str = "") -> None:
    x, y, w, h = rect.x, rect.y, rect.width, rect.height
    style = palette.style("border")
    buffer.fill(x, y, w, h, palette.style())
    buffer.put(x, y, "┌" + "─" * (w - 2) + "┐", style)
    buffer.put(x, y + h - 1, "└" + "─" * (w - 2) + "┘", style)
    for row in range(y + 1, y + h - 1):
        buffer.put(x, row, "│", style)
        buffer.put(x + w - 1, row, "│", style)
    if title:
        buffer.put(x + 2, y, truncate(" " + title + " ", w - 4), palette.style("title"))


MARKED = 'marked on the map'


def names_place(label: str, place: str) -> bool:
    """#316 batch (7398929966 (1)): `label` already names `place`, as whole
    words and ignoring case and a leading "The": "return to the Tin Halo or
    Vesper's board" names "The Tin Halo"."""
    core = re.sub(r'^the\s+', '', place.strip(), flags=re.IGNORECASE)
    return bool(core) and re.search(r'(?<!\w)' + re.escape(core) + r'(?!\w)', label, re.IGNORECASE) is not None


def objective_parts(objective: dict[str, Any]) -> dict[str, Any]:
    """#334 (job guidance, #316 7245182632): what, where and which way.

    - `label`: the stage's label, with progress only when the stage has
      more than one target;
    - `where`: the target's zone; `marked on the map` in its zone when the
      target is marked; nothing beside it (the ways replace it), when the
      next zone is the target's zone, or when the label already names the
      zone (it isn't repeated, `names_place`);
    - `route`: `via <next zone>`, or nothing;
    - `ways`: the stage's ways beside the target, `E by hand 5s`, seconds
      and a real cost (`E by hand 4s 2 shock`) only when non-zero: the
      objective's cost shows only here (terminal UI 11, #334 7272457539);
    - `window`: a field window's `180s left`, or nothing.
    """
    label = clean_text(str(objective.get('next_action', ''))).strip()
    if objective.get('progress'):
        label += ' ' + clean_text(str(objective['progress']))
    place, route = clean_text(str(objective.get('place') or '')), clean_text(str(objective.get('route') or ''))
    ways = [' '.join(part for part in (clean_text(str(way.get('key', ''))), clean_text(str(way.get('label', ''))),
                                       f"{way['seconds']:g}s" if way.get('seconds') else '',
                                       clean_text(str(way.get('cost') or ''))) if part)
            for way in objective.get('approach') or ()]
    where = ('' if ways or place and (place == route or names_place(label, place))
             else place or (MARKED if objective.get('marks') else ''))
    if route == place and names_place(label, route):
        route = ''
    return {'label': label, 'where': where, 'route': 'via ' + route if route else '', 'ways': ways,
            'window': clean_text(str(objective.get('window') or ''))}


def whole_words(text: str, budget: int) -> str:
    """The longest whole-word prefix of `text` within `budget`, keeping at
    least its first word and never adding `...` (#334)."""
    words = text.split(' ')
    shown = words[0]
    for word in words[1:]:
        if display_width(shown + ' ' + word) > budget:
            break
        shown += ' ' + word
    return shown


def objective_groups(objective: dict[str, Any], width: int | None = None) -> list[str]:
    """#334: the 80x24 hint row's objective groups, two spaces apart:
    `Next: <label>, <where>`, then `via <route>`, then the ways. Too wide:
    the zone goes, then the label is cut at whole words. `Next:`, the first
    verb and the first word of the route are never dropped; the route's zone name is cut at
    whole words too."""
    parts = objective_parts(objective)
    head = 'Next: ' + parts['label']
    lead = [parts['window']] if parts['window'] else []
    def groups(where: str, label_budget: int | None = None, route_budget: int | None = None) -> list[str]:
        text = head if label_budget is None else whole_words(head, label_budget)
        route = parts['route'] if route_budget is None else whole_words(parts['route'], route_budget)
        return [*lead, text + (', ' + where if where else ''), *([route] if route else []), *parts['ways']]
    full = groups(parts['where'])
    if width is None or display_width('  '.join(full)) <= width:
        return full
    bare = groups('')
    if display_width('  '.join(bare)) <= width:
        return bare
    others = display_width('  '.join(bare[len(lead)+1:])) + 2 if len(bare) > len(lead)+1 else 0
    budget = width - display_width('  '.join(lead)) - (2 if lead else 0) - others
    cut = groups('', max(budget, display_width('Next: ' + parts['label'].split(' ')[0])))
    if display_width('  '.join(cut)) <= width or not parts['route']:
        return cut
    route_budget = max(display_width('via ' + parts['route'].removeprefix('via ').split(' ')[0]),
                       width - display_width('  '.join(cut[:len(lead)+1])) - 2
                       - (display_width('  '.join(parts['ways'])) + 2 if parts['ways'] else 0))
    return groups('', max(budget, display_width('Next: ' + parts['label'].split(' ')[0])), route_budget)


def objective_rows(objective: dict[str, Any], width: int) -> list[tuple[str, str]]:
    """#334: the objective's side-panel rows at 132x50 (the presentation NOW
    section and the legacy panel), as (text, part): the label wrapped at
    whole words in at most 3 rows, the window, `at <zone>` or `marked on the
    map`, the route row, then the ways. No `...` cuts. A label that 2 rows
    would cut gets a third row, so no word is dropped (#368: "return to the
    Tin Halo or Vesper's board" at 132x50, 7398910206 and 7398925861); one
    longer than 3 rows is cut at whole words in the third."""
    parts = objective_parts(objective)
    label = wrap_text(parts['label'], width) or ['']
    if len(label) > 3:
        label = [*label[:2], whole_words(' '.join(label[2:]), width)]
    rows = [(text, 'label') for text in label]
    if parts['window']:
        rows.append((parts['window'], 'window'))
    if parts['where']:
        rows.append((parts['where'] if parts['where'] == MARKED else 'at ' + parts['where'], 'where'))
    if parts['route']:
        rows.append((whole_words(parts['route'], width), 'route'))
    rows += [(way, 'way') for way in parts['ways']]
    return rows


def _objective_hint(objective: dict[str, Any], width: int | None = None) -> str:
    """UI 11 with #334's guidance: the objective's groups as one string."""
    return '  '.join(objective_groups(objective, width))


TRAILING_PAREN = re.compile(r'\s*\([^()]*\)\s*$')


def short_name(label: str) -> str:
    """Terminal UI 11 (#253): a shortened E/J name keeps its last whole word
    before any trailing parenthetical, skipping words that are only digits or
    punctuation: `Public terminal (Plaza 1)` becomes `terminal`, `Locker 7`
    becomes `Locker`, `Dr. Ilse Vantongeren` becomes `Vantongeren`. With no
    such word left, the label stays whole and the normal drop order applies."""
    words = [word for word in TRAILING_PAREN.sub('', clean_text(label)).split() if any(ch.isalpha() for ch in word)]
    return words[-1] if words else clean_text(label).strip()


# Terminal UI 6 (#261): honorifics and initials never stand for a person.
HONORIFIC = re.compile(r'^(?:Dr|Mr|Mrs|Ms|Mx)\.$|^\w\.$')


def word_prefix(text: str, budget: int) -> str:
    """The longest whole-word prefix of `text` that fits `budget` with `...`.

    Only a first word that alone can't fit is cut inside, to fit with `...`
    (terminal UI 6, #261): the one in-word cut, for a word over budget - 1.
    """
    words = clean_text(text).split()
    shown = ''
    for word in words:
        candidate = (shown + ' ' + word).strip()
        if display_width(candidate + '...') > budget:
            break
        shown = candidate
    if shown:
        return shown + '...'
    return truncate(words[0] if words else '', budget)


ARTICLES = ('the', 'a', 'an')


def zone_minimum(name: str) -> str:
    """A cut zone name's least: its first whole word after a leading article, with `...`."""
    words = clean_text(name).split()
    if len(words) > 1 and words[0].casefold() in ARTICLES:
        words = words[1:]
    return (words[0] + '...') if words else ''


def zone_cut(name: str, budget: int) -> str:
    """Terminal UI 2 (#261): the zone whole, else a whole-word prefix with
    `...` that leaves out a leading article (`The Tin Halo` cut is `Tin...`);
    only when its first word can't fit is that word cut inside itself."""
    name = clean_text(name).strip()
    if display_width(name) <= budget:
        return name
    words = name.split()
    if len(words) > 1 and words[0].casefold() in ARTICLES:
        words = words[1:]
    return word_prefix(' '.join(words), budget)


def here_label(label: str, budget: int) -> str:
    """Terminal UI 6, HERE (#261), first that fits: the label; its #253 short
    form keeping the trailing parenthetical; the short form alone; a
    whole-word prefix with `...`."""
    label = clean_text(label).strip()
    if display_width(label) <= budget:
        return label
    short = short_name(label)
    paren = TRAILING_PAREN.search(label)
    for candidate in ((short + ' ' + paren.group().strip()) if paren else '', short):
        if candidate and candidate != label and display_width(candidate) <= budget:
            return candidate
    return word_prefix(label, budget)


def person_word(name: str) -> str:
    """A name's last whole word, skipping honorifics, initials and words of
    only digits or punctuation; empty when nothing is left to choose."""
    words = [word for word in clean_text(name).split()
             if any(ch.isalpha() for ch in word) and not HONORIFIC.match(word)]
    return words[-1] if words else ''


def panel_names(names: list[str], budgets: list[int], kinds: list[str] | None = None) -> list[str]:
    """Terminal UI 6 (#261): the side panel's name rows, NEARBY and TARGET
    together, from presented names only. Pass only the rows that are drawn.
    A `here` row shortens by the HERE rule (`here_label`), and joins the
    same collision set (#260).

    Each row shows its full name when it fits, else its last whole word
    (`person_word`). Two rows that would then read the same while their full
    names differ both fall back to a whole-word prefix with `...`; rows
    whose full names are equal are unaffected. A name with no word left to
    choose uses the prefix.
    """
    names = [clean_text(name).strip() for name in names]
    kinds = kinds or ['name'] * len(names)
    shown = []
    for name, budget, kind in zip(names, budgets, kinds):
        if kind == 'here':
            shown.append(here_label(name, budget))
            continue
        word = person_word(name)
        shown.append(name if display_width(name) <= budget
                     else word if word and display_width(word) <= budget else word_prefix(name, budget))
    def clashes(texts: list[str]) -> list[bool]:
        return [any(texts[i] == texts[j] and names[i] != names[j] for j in range(len(names)) if j != i)
                for i in range(len(names))]

    shown = [word_prefix(name, budget) if clash and text != name else text
             for name, budget, text, clash in zip(names, budgets, shown, clashes(shown))]
    # Last step (#260): prefixes that still collide show their ends instead.
    return [word_suffix(name, budget) if clash and text != name else text
            for name, budget, text, clash in zip(names, budgets, shown, clashes(shown))]


def word_suffix(text: str, budget: int) -> str:
    """`...` plus as many whole words from the end of `text` as fit (#260):
    `Enforcer Drone 12` in 16 cells is `...Drone 12`."""
    words = clean_text(text).split()
    shown = ''
    for word in reversed(words):
        candidate = (word + ' ' + shown).strip()
        if display_width('...' + candidate) > budget:
            break
        shown = candidate
    return '...' + shown if shown else word_prefix(text, budget)


def lesson_hint(lesson: dict[str, Any], width: int, context: list[tuple[str, str]], *,
                walk: str = '', services: str = '', shared: bool = False) -> str:
    """Keep the live verbs alongside the lesson. Never cut the lesson.

    The short address can save a key in a crowd. At a public jack
    prioritise access to the desk over a reminder about the walk.
    """
    full_ctx = [(prefix + ' ' + clean_text(label)).rstrip() for prefix, label in context]
    # Short form (terminal UI 11, #253): the key and verb, then the name's
    # last whole word before any trailing parenthetical, never an ellipsis:
    # `E talk to Vantongeren`, `E jack in at terminal`, `E use door`.
    # Two short forms that would read the same both stay whole (#253).
    shorts = [short_name(label) for _, label in context]
    short_ctx = [(prefix + ' ' + (clean_text(label).strip() if shorts.count(short) > 1 else short)).rstrip()
                 for (prefix, label), short in zip(context, shorts)]
    text, short = clean_text(str(lesson.get('text', ''))), clean_text(str(lesson.get('short', '')))
    heads = [text] + ([short] if short and short != text else [])
    forms = [full_ctx]
    if shared:
        # Two verbs on the very same desk. Say its name once before
        # shortening any names or dropping a way in.
        forms.append([full_ctx[0], context[1][0].removesuffix(' at')])
    if short_ctx != full_ctx:
        forms.append(short_ctx)
    steps = (walk, '') if walk else ('',)
    for service in ((services, '') if services else ('',)):
        gaps = ('  ', ' ') if service else ('  ',)
        help_keys = ('? help', '') if service else ('? help',)
        # Keep desk access, then general help, then the walk reminder.
        for help_key, step, head, groups, gap in product(help_keys, steps, heads, forms, gaps):
            row = gap.join(filter(None, (head, step, *groups, service, help_key)))
            if display_width(row) <= width:
                return row
    head = heads[-1]
    row = head + '  ? help'
    return row if display_width(row) <= width else head


def focus_hint(hint: str, width: int, context: list[tuple[str, str]],
               objective: dict[str, Any] | None = None, *,
               fit_all: bool = False, primary: bool = False,
               objective_in_panel: bool = False, escape: str = '', add_help: bool = True) -> str:
    """UI 11: objective/cost, E/J, then whole help groups; never clip a key."""
    raw = '  '.join((prefix + ' ' + label).rstrip() for prefix, label in context)
    if primary:
        # A prompt/channel is one priority field, not optional help groups.
        if escape:
            escape = truncate(clean_text(escape), width)
            field = truncate(clean_text(hint), max(0, width - display_width(escape) - 2))
            return '  '.join(text for text in (field, escape) if text)
        return truncate(clean_text(hint), width)
    if not fit_all and ((not raw and not objective) or raw and not hint.startswith(raw)):
        return hint
    if raw and not hint.startswith(raw):
        context, raw = [], ''
    if objective and not objective_in_panel and objective.get('approach'):
        # #334: beside the target, the stage's ways stand in for the keys
        # they name, so the same key never shows twice on the row.
        keys = {str(way.get('key', '')).upper() for way in objective['approach']}
        context = [(prefix, label) for prefix, label in context
                   if not set(clean_text(prefix).split(' ')[0].upper().split('/')) & keys]
    labels = [clean_text(label).strip() for _, label in context]
    prefixes = [clean_text(prefix) for prefix, _ in context]
    objective_group = _objective_hint(objective) if objective and not objective_in_panel else ''

    def shorts() -> list[str]:
        # Terminal UI 11 (#253, S48c3c): a name shortens to its last whole
        # word before any trailing parenthetical, never with an ellipsis.
        # Two short forms on the row that would read the same stay whole.
        forms = [short_name(label) if label else '' for label in labels]
        return [label if forms.count(form) > 1 else form for label, form in zip(labels, forms)]

    def row_width(names: list[str]) -> int:
        groups = [prefix+(' '+name if name else '') for prefix, name in zip(prefixes, names)]
        return display_width('  '.join(([objective_group] if objective_group else [])+groups))

    # A generic map reminder has no destination in it. Fit the actual
    # handover, person or door first. Keep real place names and times.
    if (objective_group and prefixes and not objective.get('place') and objective.get('marks')
            and row_width(shorts()) > width):
        objective_group = _objective_hint({**objective, 'marks': ()})
    # Try the short names before dropping J, then E. The full objective
    # only shortens after both lower-priority groups are gone.
    while prefixes and row_width(shorts()) > width:
        if len(prefixes) == 1 and prefixes[0].startswith('E/'):
            # A combined group still drops the J alias before its E action.
            prefixes[0] = 'E '+prefixes[0].partition(' ')[2]
            continue
        prefixes.pop()
        labels.pop()
    if objective and not prefixes and not objective_in_panel:
        objective_group = _objective_hint(objective, width)
    # Each name is whole or its short form; E's name is restored first.
    names = shorts()
    for index, label in enumerate(labels):
        whole = names[:index] + [label] + names[index+1:]
        if row_width(whole) <= width:
            names = whole
    groups = ([objective_group] if objective_group else []) + [prefix + (' ' + name if name else '')
              for prefix, name in zip(prefixes, names)]
    tail = [group for group in hint[len(raw):].strip().split('  ') if group]
    if objective:
        # The server's plain objective string also carries its journal help.
        # The structured objective above owns the text (#334); its Next and
        # window groups are not repeated, and an older one-group form becomes
        # Q jobs.
        window = objective_parts(objective)['window']
        tail = ['Q jobs' if 'Next:' in group and 'Q jobs' in group else group
                for group in tail if group != window and ('Next:' not in group or 'Q jobs' in group)]
    if add_help:
        tail = ['? help', *(group for group in tail if group != '? help')]
    for group in tail:
        if display_width('  '.join([*groups, group])) <= width:
            groups.append(group)
    return '  '.join(groups)


def lattice_hint(hint: str, width: int, objective: dict[str, Any] | None, room: Any) -> str | None:
    """#316 stumble (b1) (presentation lead 7499961374, technical lead
    7500203438): in the Lattice, a job's `Next:` leads the hint row under the
    street's rule (UI 11): the objective, then the E/B/jack context in the
    server's order, then `? help` and the other key groups, each whole. None
    (today's row) with no job, or while live ICE is in the room: there the
    combat row keeps the hint row and JOB carries the job; `Next:` comes back
    when none is left."""
    ice = room.get('ice') if isinstance(room, dict) else room
    if not objective or ice:
        return None
    groups = [group for group in hint.split('  ') if group]

    def context(group: str) -> bool:
        key, _, label = group.partition(' ')
        return key in ('E', 'B') or label in ('jack out', 'escape')
    keys = [tuple(group.partition(' ')[::2]) for group in groups if context(group)]
    raw = '  '.join(group for group in groups if context(group))
    rest = [group for group in groups if not context(group)]
    return focus_hint('  '.join([raw, *rest]) if raw else '  '.join(rest), width, keys, objective, fit_all=True)


def render_frame(buffer: CellBuffer, layout: Layout, palette: Palette, header: str,
                 lines: list[dict[str, Any]], hint: str) -> None:
    box(buffer, layout.frame, palette, truncate(header, layout.header.width))
    style = palette.style("border")
    buffer.put(layout.separator.x, layout.separator.y, "├" + "─" * (layout.separator.width - 2) + "┤", style)
    for y in range(layout.divider.y, layout.divider.bottom):
        buffer.put(layout.divider.x, y, "│", style)
    pad: list[int] = []
    rows = default_log_rows(lines, layout.log.width, layout.log.height, pad=pad)
    for index, line in enumerate(rows):  # #256: blank rows above, the newest on the bottom row.
        buffer.put(layout.log.x, layout.log.y + pad[0] + index, line["text"], palette.style(line["role"]))
    buffer.put(layout.hint.x, layout.hint.y, truncate(hint, layout.hint.width), palette.style("hint"))


def _zone_header(buffer: CellBuffer, layout: Layout, body: dict[str, Any], palette: Palette) -> None:
    me = body["me"]
    slots = layout.header_slots
    # Terminal UI 2 (#261): the zone is never cut inside a word.
    header = zone_cut(str(me['zone_name']), slots.zone_title.width - 2) + "  "
    buffer.put(slots.zone_title.x, slots.zone_title.y, truncate(header, slots.zone_title.width), palette.style("title"))
    safety = "CONTESTED─TRUCE─PvP G5+" if me["safety"] == "contested" and me.get("truce") else me["safety"].upper()
    sx = min((slots.heat_safety_right if me.get("heat_until") else slots.safety_right) - len(safety), slots.zone_title.x + display_width(header))
    buffer.put(sx, slots.zone_title.y, safety, palette.style("safety_" + me["safety"]))
    start = sx+len(safety)+2
    if me.get("marked_until"):
        # #316 batch 2b: canon's header list includes Marked (UI 2); HUNTED sits beside it.
        buffer.put(start, slots.zone_title.y, truncate("MARKED", max(0, slots.service_right-start)), palette.style("warning"))
        start += len("MARKED")+2
    if me.get("hunted"):
        # UI 2.1 (S44): HUNTED is a danger fact; it comes before the service summary.
        buffer.put(start, slots.zone_title.y, truncate("HUNTED", max(0, slots.service_right-start)), palette.style("warning"))
        start += len("HUNTED")+2
    if service := body.get('service'):
        buffer.put(start, slots.zone_title.y, truncate(service.get('summary', ''), max(0, slots.service_right-start)), palette.style('ui_highlight'))
    buffer.put(slots.clock.x, slots.clock.y, me.get("clock", ""), palette.style("title"))
    if me.get("heat_until"):
        buffer.put(slots.heat.x, slots.heat.y, "HEAT", palette.style("warning"))


def render_view_shell(buffer: CellBuffer, layout: Layout, palette: Palette,
                      kind: str, body: dict[str, Any]) -> None:
    if kind == "menu":
        box(buffer, layout.overlay, palette, str(body.get("title", "")))
    elif kind == "zone":
        _zone_header(buffer, layout, body, palette)
    elif kind == "lattice":
        area = layout.header_slots.lattice_title
        buffer.put(area.x, area.y, truncate(str(body.get("title", "LATTICE")), area.width), palette.style("title"))


def render_effects(buffer: CellBuffer, layout: Layout, palette: Palette,
                   toast: tuple[str, str, float] | None, flashed: bool) -> None:
    if toast:
        buffer.put(layout.log.x, layout.separator.y, truncate(toast[0], layout.log.width), palette.style(toast[1]))
    if flashed:
        for x in range(layout.frame.x, layout.frame.right - 1):
            buffer.put(x, layout.frame.y, "-", palette.style("warning"))
        for y in range(layout.frame.y + 1, layout.frame.bottom - 1):
            buffer.put(layout.frame.x, y, "|", palette.style("warning"))
            buffer.put(layout.frame.right - 1, y, "|", palette.style("warning"))


def cursor(layout: Layout, hint: str, visible: bool) -> bytes:
    if not visible:
        return b"\x1b[?25l"
    column = min(layout.hint.right, layout.hint.x + 1 + display_width(hint))
    return f"\x1b[{layout.hint.y + 1};{column}H\x1b[?25h".encode("ascii")
