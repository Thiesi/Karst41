"""The doctor's copy of your body beside Civic's record of your days."""

from typing import Any

from karst41.door.cells import CellBuffer, display_width, truncate
from karst41.door.fit import key_row, wrap_text
from karst41.door.palette import Palette
from karst41.door.present.paint import Paint
from karst41.door.screens import bound_key
from karst41.layout import Layout, Rect


def row_text(cells: list[str], width: int) -> str:
    label, value = cells
    # The row detail repeats a long implant name. Protect the label too.
    value = truncate(value, width - min(display_width(label), 10) - 1)
    label = truncate(label, width - display_width(value) - 1)
    return label + ' ' * (width - display_width(label) - display_width(value)) + value


def practice(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> None:
    """Compare today's real use receipts, independently of point spending."""
    data = body['papers']
    rows = body['rows']
    x = area.x
    y = area.y + (area.height - len(rows) - 5) // 2
    buf.put(x, y, 'Practice today   /   UTC', paint('panel_label'))
    y += 2
    for i, (row, gain) in enumerate(zip(rows, data['daily'])):
        if i and i % 3 == 0:  # Game 3.3 groups of three.
            y += 1
        role = 'paper_light' if i == body['cursor'] else (
            'log_reward' if row['id'] in data['related'] else 'panel_label')
        buf.put(x, y, truncate(row['cells'][0], 12), paint(role))
        units = min(20, max(1, round(20 * gain / data['cap']))) if gain > 0 else 0
        buf.put(x + 13, y, '█' * (units // 2) + '▌' * (units % 2), paint('log_reward'))
        n = (units + 1) // 2
        buf.put(x + 13 + n, y, '░' * (10 - n), paint('panel_rule'))
        buf.put(x + 25, y, truncate(f"+{gain:g}", 7), paint(role))
        y += 1


def controls(buf: CellBuffer, body: dict[str, Any], area: Rect, paint: Paint) -> bool:
    """Compare the street inks on the terminal actually displaying them."""
    settings = body['controls']
    keymap = body.get('_bindings')
    if not keymap or area.width < 76 or area.height < 15:
        return False
    width = min(area.width, 90)
    left = area.x + (area.width - width)//2
    right = left + width - 46
    top = area.y + (area.height - 15)//2
    active = paint('paper_light', reverse=True)
    label = paint('panel_text')
    key = paint('key_text')
    line = paint('panel_rule')
    buf.put(left, top, 'ON FOOT', paint('paper_light'))
    buf.put(right, top, 'COLOURS   /   ' + {'16': '16', '256': '256', 'truecolor': 'RGB'}[paint.tier],
            paint('paper_light'))
    buf.put(left, top+1, '─' * width, line)
    for i, action in enumerate(body['actions'][:2]):
        text = f" {action['key'].upper()} {action['label'].title()} "
        buf.put(left + i*14, top+2, text, active if settings['keymap'] == action['label'] else key)

    def binding(action: str) -> str:
        return bound_key(keymap, settings['keymap'], action)

    for i, row in enumerate((('up_left', 'up', 'up_right'), ('left', '', 'right'),
                             ('down_left', 'down', 'down_right'))):
        for j, direction in enumerate(row):
            cap = binding('move_' + direction) if direction else '@'
            buf.put(left+1+j*8, top+4+i, truncate(cap, 7).center(7),
                    paint('panel_text' if direction else 'key_text', 'wall_dark'))
    buf.put(left, top+8, 'Shift + move to run', label)
    examples = [('interact', 'use'), ('jack', 'jack'), ('fire', 'fire')]
    if body['unsigned']:
        examples.extend([('target_next', 'target'), ('character', 'band'), ('help', 'help')])
        if settings['keymap'] == 'vi':
            buf.put(left, top+9, 'At range, B skips drone', label)
    else:
        examples.extend([('inventory', 'kit'), ('character', 'record'), ('map', 'map')])
    for i, (action, word) in enumerate(examples):
        buf.put(left + (i % 2)*13, top+10+i//2, truncate(binding(action) + ' ' + word, 13), key)

    # Every sample names and marks its role even on a monochrome print.
    samples = (('Hostile', '!', 'player_hostile'), ('Neutral', '~', 'player_neutral'),
               ('Crew', '+', 'player_crew'), ('Marked', '@', 'player_marked'),
               ('Health', 'HP', 'bar_hp'), ('Critical', 'HP', 'hp_critical'),
               ('Open', '!', 'word_open'))
    for i, (name, _, _) in enumerate(samples):
        buf.put(right, top+4+i, name, label)
    for j, action in enumerate(body['actions'][2:]):
        x = right + 11 + j*12
        variant = action['label']
        chosen = variant == settings['palette']
        col = paint if chosen else Paint(Palette({'roles': paint.palette.roles}, paint.tier, variant))
        text = f"{action['key']} {variant.title()}"
        buf.put(x, top+2, text.center(11), active if chosen else key)
        for i, (_, mark, role) in enumerate(samples):
            buf.put(x+1, top+4+i, f'{mark:>2}  ░▒▓██', col(role))
    buf.put(right, top+12, 'In use    ' + '  /  '.join(body['rows'][0]['cells']), paint('log_reward'))
    buf.put(left, top+13, '─' * width, line)
    buf.put(left, top+14, 'A / V movement     1 / 2 / 3 colour     Menus use arrows    Esc/B back', key)
    return True


def render(buf: CellBuffer, body: dict[str, Any], layout: Layout, paint: Paint) -> bool:
    data = body['papers']
    rows, cur = body['rows'], body['cursor']
    width, height = min(126, layout.full_text_area.width), layout.viewport.height
    left = (layout.width - width) // 2
    top = layout.viewport.y
    bottom = layout.viewport.bottom - 1
    gap = 3 if width <= 118 else 5
    a = min(36, 30 + (width - 76) // 8)
    right = left + a + gap
    b = width - a - gap
    card = data['mode'] == 'introduction'
    art = paint.pictures.whole(data.get('art', ''), b if card else b - 46, height - 2)
    draw = art and not card
    chart = 'daily' in data and b >= 78 and height >= 7 + len(rows)
    if chart:
        b -= 34
    elif draw:
        b -= art.width + 2
    b = min(62, b)
    text: list[tuple[str, str]] = []

    def add(s: str, role: str) -> None:
        text.extend((line, role) for line in wrap_text(s.strip(), b))

    def gap_line() -> None:
        text.append(('', 'panel_rule'))

    add(data['caption'], 'paper_light')
    for fact in data['facts']:
        gap_line()
        add(fact, 'panel_text')
    if 'selection' in data:
        gap_line()
        if card:
            add(data['selection'], 'log_reward')
        else:
            label = '   '.join(rows[cur]['cells'])
            add(label, 'log_reward')
            add(data['selection'], 'panel_label')
    if data['note']:
        if not card:
            gap_line()
        add(data['note'], 'log_speech')
    # Condense the form from the top. Keep the break before the note.
    while len(text) > height - 2 and ('', 'panel_rule') in text:
        text.remove(('', 'panel_rule'))
    if len(text) > height - 2:
        return False  # The ordinary record gives a long detail the full width.

    count = f"{cur + 1} / {len(rows)}"
    buf.put(left, top, truncate(data['heading'], width - len(count) - 2), paint('paper_light', bold=True))
    buf.put(left + width - len(count), top, count, paint('panel_label'))
    pad = 1 if height >= 22 else 0
    available = bottom - top - 1 - 2 * pad
    start = max(0, min(len(rows) - available, cur - available + 1))
    for i, row in enumerate(rows[start:start + available], start):
        line = ' ' + row_text(row['cells'], a - 2) + ' '
        buf.put(left, top + 1 + pad + i - start, line,
                paint('paper_light' if i == cur else 'panel_text', reverse=i == cur))
    for y in range(top + 1 + pad, bottom - pad):
        buf.put(left + a + gap // 2, y, '│', paint('panel_rule'))
    if chart:
        practice(buf, body, Rect(left + width - 32, top + 1, 32, height - 2), paint)
    elif draw:
        panel = Rect(left + width - art.width, top + (height - art.height)//2, art.width, art.height)
        paint.pictures.draw(buf, data['art'], panel)
    y = top + 1 + min(3, (height - 2 - len(text)) // 2)
    if card:
        right += (width - (right - left) - b) // 2
        spare = height - 2 - len(text)
        if art and art.width <= b and spare >= art.height:
            h = art.height
            y = top + 1 + (spare - h) // 3
            if paint.pictures.draw(buf, data['art'], Rect(right, y, b, h)):
                y += h + int(spare > h)
    for i, (line, role) in enumerate(text, y):
        if line:
            x = right + (b - display_width(line))//2 if card else right
            buf.put(x, i, line, paint(role, bold=role == 'paper_light'))
    actions = {a['key']: a for a in body['actions']}
    if 'points' in data and list(actions) in (['s', 'd'], ['k', 's', 'd']):
        # Keep deletion available, away from ordinary progression.
        retire, skill = actions['d'], actions['s']
        n = data['points']
        secondary = retire['key'] + ' ' + retire['label']
        room = width - display_width(secondary) - 3
        extra = (f" ({n})" if 'k' in actions and room < 60
                 else f" ({n} point{'s' if n != 1 else ''} to spend)")
        main = [{**skill, 'label': skill['label'] + (extra if n else '')}]
        if 'k' in actions:
            main.append(actions['k'])
        buf.put(left, bottom, key_row(main, body.get('back', 'back'), room), paint('key_text'))
        buf.put(left + width - display_width(secondary), bottom, secondary, paint('panel_label'))
    else:
        keys = key_row(body['actions'], body.get('back', 'back'), width)
        buf.put(left + (width - display_width(keys)) // 2, bottom, keys, paint('key_text'))
    return True
