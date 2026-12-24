"""P6: caller-masked place records; charting never changes sight or memory."""

from dataclasses import asdict
from typing import Any
from collections.abc import Callable, Iterable, Mapping, Sequence

from karst41.content.loader import ContentTree
from karst41.content import schema as s
from karst41.content.places import DEFAULT_THEME, mark_cells, region_tiles, theme_over
from karst41.server.world.zone import ZoneInstance


def lit_signs(look: s.Look, zone: ZoneInstance, visible: set[s.Tile]) -> tuple[str, set[s.Tile]]:
    """One street circuit. Only direct sight can read it or start a conversation."""
    if not (board := look.marquee):
        return "", set()
    terminal = zone.objects.get(board.terminal)
    word = terminal.state.get("message") if terminal else None
    if not word or word not in board.posters:
        return "", set()
    lit = {face.at for face in look.signs if face.at in board.signs
           and any((face.at[0] + i, face.at[1]) in visible for i in range(len(face.text)))}
    return (word if lit else ""), lit


def applies(sight: s.Observation, here: s.Tile, told: Mapping[str, Sequence[str]] | None,
            remembers: Callable[[tuple[str, ...]], bool] | None = None) -> bool:
    if sight.rect is not None:
        x, y, w, h = sight.rect
        if not (x <= here[0] < x + w and y <= here[1] < y + h):
            return False
    if sight.when and (remembers is None or not remembers(sight.when)):
        return False
    if sight.after_tell:
        speaker, reply = sight.after_tell
        return bool(told and reply in told.get(speaker, ()))
    return True


def under_hand(look: s.Look, here: s.Tile,
               told: Mapping[str, Sequence[str]] | None) -> s.Observation | None:
    """Tabletop views depend only on this seat and personal exchanges."""
    return next((o for o in look.observations if o.touch and applies(o, here, told)), None)


def close_up(look: s.Look, target: str, here: s.Tile, told: Mapping[str, Sequence[str]]) -> str:
    """Only for a reached fixed receiver. No live object or bystander conditions."""
    return next((s.picture for s in look.observations if s.close_up == target
                 and applies(s, here, told)), '')


def street(look: s.Look, zone: s.Zone, here: s.Tile, night: bool,
           objects: list[dict[str, Any]], exits: list[str],
           told: Mapping[str, Sequence[str]] | None = None,
           quilts: Mapping[str, tuple[int, ...]] | None = None, *, heat: bool = False,
           remembers: Callable[[tuple[str, ...]], bool] | None = None) -> dict[str, Any]:
    """Only the current observation and signs for already visible fixtures.

    Never send the list of vantage points or the position of an unseen
    object. A sign names the public fixture, never its current state.
    """
    caption, picture = '', ''
    personal = False
    held = None
    threads: tuple[int, ...] = ()
    for sight in look.observations:
        if not applies(sight, here, told, remembers):
            continue
        if sight.dispatch and (not heat or not any(
                o['id'] == sight.dispatch and o['state'].get('enabled') is not False for o in objects)):
            continue
        if sight.close_up and not any(o['id'] == sight.close_up for o in objects):
            continue
        if sight.open_door and not any(
                o['id'] == sight.open_door and o['state']['open'] is True for o in objects):
            continue
        if sight.disabled and not any(
                o['id'] == sight.disabled and o['state'].get('enabled') is False for o in objects):
            continue
        if sight.quilt:
            if (not quilts or sight.quilt not in quilts
                    or not any(o['id'] == sight.quilt for o in objects)):
                continue
            threads = quilts[sight.quilt]
        caption = sight.night if night and sight.night else sight.text
        personal = bool(sight.after_tell)
        picture = sight.picture
        held = sight.fill_blank
        break
    labels = [[*ex.tile, look.labels[ex.id]] for ex in zone.meta.exits
              if not ex.hidden and ex.id in exits and ex.id in look.labels]
    labels.extend([o['x'], o['y'], look.labels[o['id']]] for o in objects if o['id'] in look.labels)
    return {'night': night, 'line': caption, 'labels': labels,
            **({'personal': True} if personal else {}),
            **({'sheet': look.sheets[picture]} if picture and picture in look.sheets else {}),
            **({'fill_blank': list(held)} if held else {}),
            **({'scene': picture} if picture else {}), **({'stitches': list(threads)} if threads else {})}


def far_signs(content: ContentTree, zone: s.Zone, look: s.Look) -> frozenset[int]:
    """#318, the far-sign rule (technical lead, #316 7245032125): the signs
    whose text may be sent before their wall is seen.

    Only in a charted zone, and only when every letter sits on a wall face
    that borders public ground: an opaque, impassable tile with a public,
    passable, non-hidden tile beside it. The rule is static per template
    and look, so the zone view decides it once per zone on the caller's
    perception, not per view (no module-level cache: AGENTS 4).
    """
    result: set[int] = set()
    if zone.meta.charted and zone.meta.public:
        hidden = {ex.tile for ex in zone.meta.exits if ex.hidden}
        def kind(at: s.Tile) -> s.TileType | None:
            tile = zone.tile_at(at)
            return content.tiles.get(tile) if tile is not None else None
        def ground(at: s.Tile) -> bool:
            k = kind(at)
            return (k is not None and k.passable and at not in hidden
                    and any(region.contains(at) for region in zone.meta.public))
        def face(at: s.Tile) -> bool:
            k = kind(at)
            return (k is not None and k.opaque and not k.passable
                    and any(ground((at[0] + dx, at[1] + dy)) for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))))
        result = {i for i, sign in enumerate(look.signs)
                  if all(face((sign.at[0] + j, sign.at[1])) for j in range(len(sign.text)))}
    return frozenset(result)


def visible_names(look: s.Look, zone: s.Zone, visible: Iterable[s.Tile]) -> dict[str, str]:
    if not look.names:
        return {}
    # Resolve the template once. Never expose a name from memory alone.
    grid, width, height = zone.grid, zone.width, zone.height
    ids = {grid[y][x] for x, y in visible if 0 <= x < width and 0 <= y < height}
    return {tid: text for tid, text in look.names.items() if tid in ids}


def masked(content: ContentTree, zone: s.Zone, known: set[s.Tile],
           visible: set[s.Tile], *, known_at: Callable[[s.Tile], bool] | None = None,
           ground_only_at: Callable[[s.Tile], bool] | None = None,
           viewport: tuple[int, int, int, int] | None = None,
           far: frozenset[int] | None = None) -> dict[str, Any] | None:
    look = content.looks.get(zone.id)
    themes = content.themes.themes if content.themes else {}
    if look is None or look.theme not in themes:
        return None
    base = theme_over(DEFAULT_THEME, themes[look.theme])
    whole_known = known_at if known_at is not None else known.__contains__
    def dressed(at: s.Tile) -> bool:
        return whole_known(at) and not (ground_only_at and ground_only_at(at))
    result: dict[str, Any] = {'theme': asdict(base), 'regions': [], 'signs': [],
                              'marks': [], 'glints': [], 'names': {}}
    # Each facade is validated as a complete rectangle of public wall.
    # It never reveals a private room, a hidden door or a live state.
    if viewport:
        if look.pendants:
            result['pendants'] = look.lights
        vx, vy, vw, vh = viewport
        for x, y, image in look.facades:
            picture = content.pictures.get(image)
            if not picture:
                continue
            w, h = len(picture.rows[0]), len(picture.rows) // 2
            if (x + w > vx and y + h > vy and x < vx + vw and y < vy + vh
                    and all(dressed(at) for at in s.Region(x, y, w, h).tiles())):
                result.setdefault('facades', []).append([x, y, image])
        # A canopy is an exterior on the already public outline of a
        # shop. Seeing even one cell inside lifts it, including on recall.
        for x, y, image in look.canopies:
            picture = content.pictures.get(image)
            if not picture:
                continue
            w, h = len(picture.rows[0]), len(picture.rows) // 2
            if (x + w > vx and y + h > vy and x < vx + vw and y < vy + vh
                    and not any(whole_known(at) for at in s.Region(x, y, w, h).tiles())):
                result.setdefault('canopies', []).append([x, y, image])
    for region in look.regions:
        cells = region_tiles(region)
        theme = themes[region.theme]
        disclosed = cells & known
        if not disclosed:
            continue
        if theme.pattern == 'rings':
            if all(whole_known(at) for at in cells):
                result['regions'].append({'theme': asdict(theme),
                    **({'rect': list(region.rect)} if region.rect else {'circle': list(region.circle)})})
            continue
        # A grain is tile-local. Coalesce only identical adjacent runs
        # of *disclosed* cells. Neither the undisclosed shape nor its
        # centre is sent. Rings above still require the whole region.
        ink = asdict(theme)
        if region.rect and len(cells) == len(disclosed):
            result['regions'].append({'theme': ink, 'rect': list(region.rect)})
            continue
        rows: dict[int, list[int]] = {}
        for x, y in disclosed:
            rows.setdefault(y, []).append(x)
        strips: dict[tuple[int, int], list[int]] = {}
        for y, row in sorted(rows.items()):
            xs = sorted(row)
            start = end = xs[0]
            for x in [*xs[1:], None]:
                if x is not None and x == end + 1:
                    end = x
                    continue
                rect = strips.get((start, end))
                if rect and rect[1] + rect[3] == y:
                    rect[3] += 1
                else:
                    rect = strips[start, end] = [start, y, end - start + 1, 1]
                    result['regions'].append({'theme': ink, 'rect': rect})
                start = end = x
    if viewport is None:
        far = frozenset()
    elif far is None:
        far = far_signs(content, zone, look)
    for i, sign in enumerate(look.signs):
        cells = {(sign.at[0] + j, sign.at[1]) for j in range(len(sign.text))}
        if cells & known and all(dressed(at) for at in cells):
            result['signs'].append(asdict(sign))
        elif i in far and any(viewport[0] <= x < viewport[0] + viewport[2]
                              and viewport[1] <= y < viewport[1] + viewport[3] for x, y in cells):
            # Text only: the wall behind it stays unknown (#318).
            result['signs'].append(asdict(sign))
    for mark in look.marks:
        cells = mark_cells(mark)
        # Text is meaningful whole, like signs. A lane line is tile-local.
        if mark.at is not None:
            if any(at in known for at,ch in cells) and all(dressed(at) for at, ch in cells):
                floor_mark: dict[str, Any] = {'at': list(mark.at), 'text': mark.text, 'role': mark.role}
                if mark.double:
                    floor_mark['double'] = mark.double
                if mark.lamps and (service := look.services.get(mark.lamps)):
                    floor_mark['lamps'] = service.gatehouse
                result['marks'].append(floor_mark)
        else:
            result['marks'].extend({'at': list(at), 'text': ch, 'role': mark.role}
                                   for at, ch in cells if at in known and dressed(at))
    result['glints'] = [list(at) for at in look.glints if at in known and dressed(at)]
    if result['glints']:
        result['glint_role'] = look.glint_role
    result['names'] = visible_names(look, zone, visible & known)
    # Ambient is intentionally not transmitted; its emission is P8.
    return result
