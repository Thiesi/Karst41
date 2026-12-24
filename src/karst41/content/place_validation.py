"""Entities 1.21 and UI 2.2: reject misleading or unreadable dressing."""

from dataclasses import asdict
import re
import unicodedata
from collections.abc import Callable

from karst41.content import schema as s
from karst41.content.ids import display_width, valid_id
from karst41.content.loader import ContentTree
from karst41.content.places import (DEFAULT_THEME, ground_only_tiles, mark_cells, plain, public_tiles, region_tiles,
                                    theme_over, wall, water)
from karst41.door.fit import wrap_text
from karst41.door.palette import Palette
from karst41.door.present.paint import BAND_STEP, Paint, light_distance
from karst41.picture import problems_with

# UI 2.2: decoration may not masquerade as a thing, actor or warning.
RULE_GLYPHS = frozenset('@☺☻τ§Ω$■+≡☼Θ*♦»‼░▒▓≈█π')
GRAIN_GLYPHS = frozenset("·∙,'` ")


def dressing(text: str) -> bool:
    return bool(text) and all(display_width(ch) == 1 and not unicodedata.category(ch).startswith('C')
                              and ch not in RULE_GLYPHS for ch in text)


def validate_places(tree: ContentTree, report: Callable[[str, str, str], None]) -> None:
    themes = tree.themes.themes if tree.themes else {}
    roles = tree.palette.roles if tree.palette else {}
    palette_data = asdict(tree.palette) if tree.palette else {}
    paints: dict[tuple[str, str], Paint] = {}

    def paint_for(tier: str, variant: str) -> Paint:
        key = tier, variant
        if key not in paints:
            paints[key] = Paint(Palette(palette_data, tier, variant))
        return paints[key]

    def role_ok(role: str | None, kind: str, rid: str) -> bool:
        if role not in roles:
            report(kind, rid, f'palette role {role!r} does not exist')
            return False
        return True

    def ansi_backgrounds(theme: s.Theme, kind: str, rid: str) -> None:
        for bg in (theme.ground_bg,theme.wall_bg):
            if bg in roles and any(type(n) is not int or not 0<=n<=7
                                   for n in roles[bg].get('16',{}).values()):
                report(kind,rid,'16-colour background must be 0-7')

    # A change in the grain never changes the contrast test. Check each
    # mapped combination once per tree, repeating errors for every owner.
    checked: dict[tuple[str, str, str, str, bool, str], list[str]] = {}
    occupied = [r for r in roles if r.startswith(('npc_', 'player_', 'thing_'))]
    people = [r for r in roles if r.startswith(('npc_', 'player_')) and not r.endswith('_light')]

    def check(paint: Paint, theme: s.Theme, tier: str, variant: str) -> list[str]:
        ground, structure, light = paint.roles_for(theme)
        problems: list[str] = []
        if tier == '16':
            # TR-1 rule 7: ANSI uses categories, not numeric L*
            # distances. Things keep their roles, people use P5's
            # bright mapping, Halvard stays 7 and jacked bodies 8.
            if paint.palette.style(structure).fg != 8:
                problems.append(f'16/{variant}: wall foreground must be grey 8')
            for role in occupied:
                expected = paint(role)
                if paint.on_theme(role, theme) != expected:
                    problems.append(f'16/{variant}: categorical role mapping fails for {role!r}')
                if role.startswith(('npc_', 'player_')) and paint.on_theme(role, theme, jacked=True) != paint.jacked(expected):
                    problems.append(f'16/{variant}: categorical jacked mapping fails for {role!r}')
            return problems
        bands = paint.bands_on(ground, structure)
        if bands.structure < BAND_STEP or bands.things < bands.structure + BAND_STEP:
            problems.append(f'{tier}/{variant}: structure/things contrast fails against theme ground')
        for role in people:
            chosen = role + '_light' if light or theme.luma == 'light' else role
            if chosen not in roles:
                problems.append(f'light theme requires {chosen!r} in every tier and variant')
                continue
            style = paint.on_theme(role, theme)
            if light_distance(style.fg, bands.ground) < bands.people:
                problems.append(f'{tier}/{variant}: people contrast fails for {chosen!r} against theme ground')
        return problems

    def contrast(theme: s.Theme, kind: str, rid: str) -> None:
        if not tree.palette or not all(r in roles for r in (theme.ground_bg, theme.wall_bg)):
            return
        for tier in s.TIERS:
            for variant in s.VARIANTS:
                paint = paint_for(tier, variant)
                key = tier, variant, *paint.roles_for(theme), theme.luma
                if key not in checked:
                    checked[key] = check(paint, theme, tier, variant)
                for problem in checked[key]:
                    report(kind, rid, problem)

    for tid, theme in themes.items():
        if not valid_id('themes', tid):
            report('themes', tid, 'theme id must be a slug')
        if not theme.texture or any(ch not in GRAIN_GLYPHS for ch in theme.texture):
            report('themes', tid, 'texture must contain only ground grain glyphs')
        for value in (theme.ground_bg, theme.ground_fg, theme.wall_bg, theme.wall_fg):
            if value is not None:
                role_ok(value, 'themes', tid)
        ansi_backgrounds(theme,'themes',tid)
        if theme.ground_bg is not None and theme.wall_bg is not None:
            contrast(theme_over(DEFAULT_THEME, theme), 'themes', tid)

    stations: set[s.Tile] = set()
    for zid, look in tree.looks.items():
        zone = tree.zones.get(zid)
        if look.map_cell is not None:
            col, row = look.map_cell
            if look.map_cell in stations or not (0 <= col <= 2 and 0 <= row <= 3):
                report('looks', zid, 'city map stop needs its own cell on the three by four diagram')
            stations.add(look.map_cell)
            if (not look.map_note or not look.map_note.isascii() or not look.map_note.isprintable()
                    or len(look.map_note) > 72 or re.search(r'\b(cyberpunk|hackers?|cyberspace)\b', look.map_note, re.I)):
                report('looks', zid, 'a stop needs one short city map note in the city voice')
            if zone and sum(map(display_width, zone.meta.name)) > 18:
                report('looks', zid, 'city map name is too long for the smallest diagram')
        if zone is None:
            report('looks', zid, 'look zone does not exist')
            continue
        if look.theme not in themes:
            report('looks', zid, f'theme {look.theme!r} does not exist')
            continue
        base = theme_over(DEFAULT_THEME, themes[look.theme])
        effective = [base]
        ground_at: dict[s.Tile, s.Theme] = {}
        for region in look.regions:
            if region.theme not in themes:
                report('looks', zid, f'region theme {region.theme!r} does not exist')
                continue
            if (region.rect is None) == (region.circle is None):
                report('looks', zid, 'region needs exactly one rect or circle')
                continue
            if region.rect is not None and (region.rect[2] <= 0 or region.rect[3] <= 0):
                report('looks', zid, 'region rectangle needs positive dimensions')
                continue
            if region.circle is not None and region.circle[2] <= 0:
                report('looks', zid, 'region circle needs a positive radius')
                continue
            if region.rect is not None:
                x, y, w, h = region.rect
                outside = x < 0 or y < 0 or x + w > zone.width or y + h > zone.height
            else:
                x, y, radius = region.circle
                outside = x - 2 * radius < 0 or y - radius < 0 or x + 2 * radius >= zone.width or y + radius >= zone.height
            if outside:
                report('looks', zid, 'region is outside the map')
                continue
            # Check actual ordered overlaps, without exponential combinations
            # of regions that cannot occur at the same tile.
            composites: dict[s.Theme, s.Theme] = {}
            for at in region_tiles(region):
                if zone.tile_at(at) is not None:
                    below = ground_at.get(at, base)
                    if below not in composites:
                        composites[below] = theme_over(below, themes[region.theme])
                    ground_at[at] = composites[below]
        effective.extend(set(ground_at.values()))
        for theme in set(effective):
            contrast(theme, 'looks', zid)
            ansi_backgrounds(theme,'looks',zid)
            for bg in (theme.ground_bg, theme.wall_bg):
                role_ok(bg,'looks',zid)

        def tile_type(at: s.Tile) -> s.TileType | None:
            return tree.tiles.get(zone.tile_at(at))

        public = public_tiles(zone)
        ground_only = ground_only_tiles(zone, tree.tiles, public) if public else set()
        hidden = {ex.tile for ex in zone.meta.exits if ex.hidden}

        def face_side(at: s.Tile, n: s.Tile) -> bool:
            """#316 batch item 1 (technical lead 7417141531, ruling (b)): `n`
            keeps the letter's wall at `at` from drawing as roof.

            The presentation renderer draws a wall as roof, a blank, when no
            4-neighbour carries a disclosed non-wall class
            (`door/present/zone.py`, `_beside` with `open_tiles`). A chart
            discloses a ground-only tile with no class (CHARTED_GROUND), and a
            hidden or non-public tile not at all. So a public letter needs a
            public neighbour the chart shows by its own class: passable, not
            a wall, not hidden and not ground-only. Then sight, memory and the
            chart each give that neighbour a class in every state. The old
            NOT YET at (92,1) put its Y over the Old Works shutter, which the
            chart shows as bare ground, so the Y drew as roof.

            A letter outside the public region is disclosed only by sight or
            memory, and keeps the passable non-wall neighbour rule. Residual,
            ruled acceptable: sight can show such a wall without its
            neighbour. vatside-wake-hall's ` RANGE ` R at (23,11), seen from
            (16,18) at radius 10 with a fresh memory, is wall while (23,10)
            and (23,12) are unknown; `looks.masked` still withholds the sign
            until every letter's cell is known. Also excluded: the camera's
            edge row, where a face's floor just outside the view draws it as
            roof for one step, as any sign entering the view is cut."""
            tile = tile_type(n)
            if tile is None or wall(tile) or not tile.passable:
                return False
            return at not in public or (n in public and n not in hidden and n not in ground_only)

        for x, y, label, note in look.ways:
            if (x, y) not in public or (x, y) in hidden:
                report('looks', zid, 'a directory entry must be on the public street chart')
        if look.familiar and (not look.ways or zone.meta.instanced):
            report('looks', zid, 'remembered signs need an ordinary public directory')
        for x, y, label, _ in look.familiar:
            at = x, y
            tile = tile_type(at)
            if (at in public or not tile or not tile.passable or tile.hazard
                    or tile.interaction not in (None, 'vendor', 'terminal', 'door')
                    or any(ex.tile == at and (ex.hidden or ex.requirement or ex.relay or ex.alternatives)
                           for ex in zone.meta.exits)
                    or any(obj.housing and at in s.Region(*obj.housing.origin, 6, 4).tiles()
                           for obj in zone.meta.objects)):
                report('looks', zid, f'{label} needs an unrestricted interior stop')
        signs = look.ways + look.familiar
        for _, _, label, note in signs:
            if not all(s and s.isascii() and s.isprintable() for s in (label, note)):
                report('looks', zid, 'a directory needs printable public labels and notes')
            if len(label) > 24 or len(note) > 144:
                report('looks', zid, 'a directory label or note is too long')
        if len(set(way[2] for way in signs)) != len(signs):
            report('looks', zid, 'a directory must distinguish its destinations')

        destinations_by_name = {label: (x, y) for x, y, label, _ in look.ways}
        exits = {ex.tile for ex in zone.meta.exits}
        for label, oid in look.self_service.items():
            obj = next((o for o in zone.meta.objects if o.id == oid), None)
            if (not obj or not obj.params.get('name') or obj.tile != destinations_by_name.get(label)
                    or obj.params.get('contract_handler')
                    or not (obj.kind in ('bank', 'hardware') or obj.kind == 'vendor' and obj.params.get('vendor')
                            or obj.kind == 'terminal' and obj.params.get('desk'))):
                report('looks', zid, 'self-service needs a named counter at its public sign')
        for label, counter in look.counters.items():
            anchor = destinations_by_name.get(label)
            if (not anchor or anchor in exits or label in look.entrances or label in look.landings
                    or not any(o.tile == anchor and o.kind == 'door' for o in zone.meta.objects)
                    or not any(o.id == counter and (o.kind == 'vendor' and o.params.get('vendor')
                               or o.kind == 'terminal' and o.params.get('name')
                               and o.params.get('contract_handler') in (*tree.factions, 'vesper'))
                               for o in zone.meta.objects)):
                report('looks', zid, 'a shop walk needs a posted door and a vendor or work desk')
        doors = {ex.tile: (ex.target_zone, ex.target_tile) for ex in zone.meta.exits
                 if ex.kind == 'door' and ex.tile in public and ex.tile not in hidden
                 and not (ex.relay or ex.requirement or ex.alternatives)}
        for label, entries in look.entrances.items():
            anchor = destinations_by_name.get(label)
            if (not anchor or anchor not in doors or anchor not in entries
                    or label in look.landings or len(entries) != len(set(entries))
                    or any(doors.get(at) != doors[anchor] for at in entries)):
                report('looks', zid, 'a shared sign needs distinct public doors to one room')
        for label, places in look.landings.items():
            anchor = destinations_by_name.get(label)
            if not anchor or not places or len(places) != len(set(places)):
                report('looks', zid, 'a stop needs a directory entry and distinct standing places')
                continue
            for at in places:
                tile = tile_type(at)
                # A posted counter can be its own standing place. The
                # chart still withholds its class. No second object or
                # exit can be used to disclose a different destination.
                if (at not in public or at in exits or at in ground_only and at != anchor or not tile
                        or not tile.passable or tile.hazard or tile.interaction not in (None, 'vendor', 'terminal')
                        or max(abs(at[0] - anchor[0]), abs(at[1] - anchor[1])) > 1):
                    report('looks', zid, f'{label} needs safe public standing room by the sign')

        if board := look.marquee:
            controls = [c for core in tree.cores.values() for room in core.rooms for c in room.controls
                        if c.target.zone == zid and c.target.object == board.terminal and c.messages]
            if len(controls) != 1 or set(controls[0].messages) != set(board.posters):
                report('looks', zid, 'match the posters to one sign control')
            x, y, w, h = board.street
            if min(x, y) < 0 or min(w, h) <= 0 or x+w > zone.width or y+h > zone.height:
                report('looks', zid, 'stand within the street to see the signs')
            faces = {sign.at: len(sign.text) for sign in look.signs}
            if (not board.signs or not board.posters or len(set(board.signs)) != len(board.signs)
                    or any(faces.get(at, 0) < len(text) for at in board.signs for text in board.posters)):
                report('looks', zid, 'the lettering must fit every sign on the circuit')
            for name in board.posters.values():
                pic = tree.pictures.get(name)
                if (not pic or not name.startswith('scene-') or not pic.small or pic.foreground
                        or pic.cutout or any('{' in tag for _, _, tag, *_ in (*pic.lettering, *pic.small_lettering))):
                    report('looks', zid, f'expected a static sign picture in two sizes for {name}')
        lettering: set[s.Tile] = set()
        for sign in look.signs:
            good_role = role_ok(sign.role, 'looks', zid)
            if not sign.role.startswith('thing_'):
                report('looks', zid, 'sign letters require a thing-band role')
            if not dressing(sign.text) or any(not (ch.isalnum() or ch in " .,:;'\"-/()") for ch in sign.text):
                report('looks', zid, 'sign uses a rule glyph or non-letter dressing')
            cells = [(sign.at[0] + i, sign.at[1]) for i in range(len(sign.text))]
            lettering.update(cells)
            for at in cells:
                tile = tile_type(at)
                if tile is None or not wall(tile) or not any(
                        face_side(at, (at[0] + dx, at[1] + dy)) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    report('looks', zid, 'sign letters must sit on wall-face tiles that cannot draw as roof')
                    break
            if good_role and tree.palette:
                for theme in set(effective):
                    for tier in s.TIERS:
                        for variant in s.VARIANTS:
                            paint = paint_for(tier, variant)
                            # UI 2.2 mandates a black face behind ANSI letters.
                            bg = 0 if tier == '16' else paint.palette.style(theme.wall_bg).fg
                            if tier == '16':
                                if paint.palette.style(sign.role).fg == bg:
                                    report('looks', zid, f'16/{variant}: sign letters must differ from the black wall background')
                                continue
                            if light_distance(paint.palette.style(sign.role).fg, bg) < BAND_STEP:
                                report('looks', zid, f'{tier}/{variant}: sign contrast fails against wall face')
        for template, study in look.sights.items():
            npc = tree.npcs.get(template)
            if not npc or not npc.drone or npc.training or npc.presents:
                report('looks', zid, 'a sight needs an undisguised street drone')
            if (not study.lost.strip() or not study.lost.isprintable() or sum(map(display_width, study.lost)) > 66
                    or '—' in study.lost or re.search(r'\b(cyberpunk|hackers?|cyberspace)\b', study.lost, re.I)):
                report('looks', zid, 'a sight needs a line of up to 66 cells for losing contact')
            poses = study.level, study.retreat, study.cornered
            if len({pic.id for pic in poses}) != len(poses):
                report('looks', zid, 'a sight needs three distinct poses')
            for pic in poses:
                if (not pic.id.startswith('sight-') or pic.id in tree.pictures or problems_with(pic)
                        or pic.schema != s.CONTENT_SCHEMA or pic.foreground or pic.cutout
                        or pic.lettering or pic.small_lettering or len(pic.inks) > 24 or pic.night
                        or len(pic.rows) != 16 or len(pic.rows[0]) != 20
                        or len(pic.small) != 8 or len(pic.small[0]) != 20):
                    report('looks', zid, 'a sight needs an unlettered study at 20 by 8 and 20 by 4')
        if p := look.pendants:
            if (not p.id.startswith('pendants-') or p.id in tree.pictures or problems_with(p)
                    or p.schema != s.CONTENT_SCHEMA or p.foreground or p.cutout
                    or p.lettering or p.small_lettering or len(p.inks) > 24 or len(p.night) > 8
                    or len(p.rows) != 28 or len(p.rows[0]) != 20
                    or len(p.small) != 20 or len(p.small[0]) != 20):
                report('looks', zid, 'hanging lights need two unlettered strips at both heights')
        for mark in look.marks:
            role_ok(mark.role, 'looks', zid)
            points = [mark.at] if mark.at is not None else list(mark.line or ())
            if mark.lamps:
                line = look.services.get(mark.lamps)
                if (not line or not line.gatehouse or not line.last_call or not mark.at
                        or mark.text != '··········' or mark.role not in ('guide', 'guide_blue')):
                    report('looks', zid, 'floor lamps need ten dots and a guide colour for a working gatehouse')
            if any(zone.tile_at(at) is None for at in points):
                report('looks', zid, 'mark is outside the map')
                continue
            if mark.double:
                if (not mark.at or mark.lamps or len(mark.double) != 2 * len(mark.text)
                        or not dressing(mark.double)
                        or any(c.isalnum() or c in '°∩' for c in mark.text + mark.double)
                        or any(not mark.double[i:i+2].strip() for i in range(0, len(mark.double), 2))):
                    report('looks', zid, 'a wide inlay needs one nonverbal drawing per floor tile')
            if ((mark.at is None) == (mark.line is None) or not mark_cells(mark)
                    or mark.line is not None and (mark.text or len(mark.glyph) != 1)
                    or mark.at is not None and (mark.glyph or not mark.text)):
                report('looks', zid, 'mark needs text at a tile or one straight glyph line')
            for at, ch in mark_cells(mark):
                tile = tile_type(at)
                if ch == ' ' and any((other := tile_type((at[0]+dx, at[1]+dy))) and wall(other)
                                     for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))):
                    report('looks', zid, f'mark space at {at} borders a wall; move that space off wall-adjacent ground')
                if any(ex.hidden and ex.tile == at for ex in zone.meta.exits):
                    report('looks', zid, 'a hidden exit must never carry floor paint')
                if not dressing(ch) or tile is None or not plain(tile):
                    report('looks', zid, 'marks must use dressing glyphs on plain passable floor')
                    break
        if look.glints:
            role_ok(look.glint_role, 'looks', zid)
        for at in look.glints:
            tile = tile_type(at)
            if tile is None or not water(tile):
                report('looks', zid, 'glints must lie on water')
        for tid, name in look.names.items():
            if tid not in tree.tiles or not dressing(name):
                report('looks', zid, 'names must label existing tiles with safe text')
        painted: set[s.Tile] = set()
        for x, y, image in look.facades:
            picture = tree.pictures.get(image)
            if not picture or picture.small or picture.lettering or picture.cutout or image.startswith('face-'):
                report('looks', zid, 'a facade needs a single fixed-size architectural picture')
                continue
            tiles = set(s.Region(x, y, len(picture.rows[0]), len(picture.rows) // 2).tiles())
            if (not tiles <= public or tiles & (hidden | ground_only | painted | lettering)
                    or not all((kind := tile_type(at)) and wall(kind) for at in tiles)):
                report('looks', zid, 'facades occupy only unbroken public walls, without overlap')
            painted.update(tiles)
        shared = {at for entries in look.entrances.values() if len(entries) > 1
                  for at in entries if at in doors}
        thresholds = {obj.tile for obj in zone.meta.objects if obj.kind == 'door'}
        for x, y, image in look.canopies:
            picture = tree.pictures.get(image)
            if not picture or picture.small or picture.lettering or picture.cutout or image.startswith('face-'):
                report('looks', zid, 'a canopy needs a single fixed-size architectural picture')
                continue
            # This publishes exactly the blank rectangle already outlined
            # by the public street chart, irrespective of what it contains.
            w, h = len(picture.rows[0]), len(picture.rows) // 2
            outside = s.Region(x-1, y-1, w+2, h+2)
            inside = set(s.Region(x, y, w, h).tiles())
            shell = set(outside.tiles()) - inside
            # A signed vestibule can have a public through door to a
            # shared lobby. No private, hidden or interior exit qualifies.
            portals = shell & exits
            shop = not portals and any((p.x, p.y, p.w, p.h) == (x-1, y-1, w+2, h+2)
                                       for p in zone.meta.pockets)
            lobby = len(portals) == 1 and portals <= (shared & thresholds)
            if (not (shop or lobby) or zone.meta.instanced or inside & (public | painted | exits)
                    or not shell <= public or not shell & lettering or not shell & thresholds
                    or any(obj.kind == 'apartment_door' for obj in zone.meta.objects)
                    or not all((kind := tile_type(at)) and wall(kind) for at in shell - thresholds)):
                report('looks', zid, 'a canopy must match the public outline of a signed shop or shared entrance')
            painted.update(inside)
        destinations = {obj.id for obj in zone.meta.objects}
        destinations.update(ex.id for ex in zone.meta.exits if not ex.hidden)
        for key, label in look.labels.items():
            if (key not in destinations or not dressing(label) or sum(map(display_width, label)) > 16
                    or any(not (ch.isalnum() or ch in " .'-") for ch in label)):
                report('looks', zid, 'labels name public exits or objects in 1 to 16 safe cells')
        routes = {ex.id for ex in zone.meta.exits
                  if ex.kind == 'tram' and not ex.hidden and not ex.requirement and not ex.relay}
        if look.rounds:
            # Terminal UI §2. Two headings and up to eight posted stops
            # fit beside the plan. No unprinted or private patrol routes.
            if (not look.ways or len(look.rounds) > 2 or sum(len(r.posts) for r in look.rounds) > 8
                    or len({r.worker for r in look.rounds}) < len(look.rounds)):
                report('looks', zid, 'staff rounds need a directory, one or two workers and at most eight posts')
            labels = [post for sheet in look.rounds for post, _ in sheet.posts]
            if len(set(labels)) != len(labels) or set(labels).intersection(way[2] for way in signs):
                report('looks', zid, 'staff rounds need distinct names for the posts and street signs')
            for sheet in look.rounds:
                worker = tree.npcs.get(sheet.worker)
                if (not worker or worker.weapon or worker.drone or worker.training or worker.presents
                        or worker.cover_name or not worker.dialogue or worker.name not in look.people
                        or sum(map(display_width, worker.name)) > 20
                        or not any(sp.npc == worker.id and sp.condition == 'always' for sp in zone.meta.spawners)):
                    report('looks', zid, 'staff rounds need a public, unarmed worker stationed here')
                    continue
                duties = [b.params for b in worker.behaviours if b.kind == 'patrol']
                stops = look.people[worker.name].stops
                if (len(duties) != 1 or not isinstance(duties[0].get('platform'), str)
                        or duties[0]['platform'] not in routes or not sheet.posts
                        or len(sheet.posts) != len(stops)
                        or duties[0].get('waypoints') != [[x, y] for x, y, _ in stops]
                        or any((x, y) not in public or (x, y) in hidden or (x, y) in ground_only
                               for x, y, _ in stops)):
                    report('looks', zid, 'the duty sheet must match the stops of a public tram worker in order')
                for post, note in sheet.posts:
                    for part, limit in ((post, 17), (note, 68)):
                        if (not part.strip() or not part.isascii() or not part.isprintable() or len(part) > limit
                                or re.search(r'\b(cyberpunk|hackers?|cyberspace)\b', part, re.I)):
                            report('looks', zid, 'a duty sheet needs readable public stops and instructions')
                if sheet.between:
                    for tid, topic in sheet.between:
                        speaker = tree.dialogue.get(tid)
                        if not speaker or not any(o.kind == 'tell' and o.ref == topic for o in speaker.offers):
                            report('looks', zid, 'recognising a worker needs two existing personal replies')
        indicators: set[str] = set()
        for key, service in look.services.items():
            if key not in routes or not re.fullmatch('[1-9]?', service.platform):
                report('looks', zid, 'a listed service needs a public tram exit and optional platform digit')
            if image := service.gatehouse:
                gate = tree.pictures.get(image)
                if (not service.platform or not gate or len(gate.rows) < 6 or len(gate.rows[0]) < 8
                        or sum(pic == image for _, _, pic in look.facades) != 1
                        or image in indicators):
                    report('looks', zid, 'a departure indicator needs its own numbered gatehouse of at least 8 by 3')
                indicators.add(image)
            if service.address and (not service.address.isprintable() or '—' in service.address
                                    or sum(map(display_width, service.address)) > 54
                                    or re.search(r'\b(cyberpunk|hackers?|cyberspace)\b', service.address, re.I)):
                report('looks', zid, 'a public address line must fit the ride in the city voice')
            call = service.last_call
            if call and (not service.gatehouse or not call.isprintable() or '—' in call
                         or sum(map(display_width, call)) > 52
                         or re.search(r'\b(cyberpunk|hackers?|cyberspace)\b', call, re.I)):
                report('looks', zid, 'a last call needs a gatehouse and one line in the city voice')
            if service.apron:
                drawing = tree.pictures.get(service.apron)
                if not service.apron.startswith('scene-') or not drawing or not drawing.small:
                    report('looks', zid, 'a platform view needs a public full and compact drawing')
            if service.scenery:
                for shot in service.scenery:
                    strip = tree.pictures.get(shot)
                    if (not shot.startswith('passing-') or not strip or strip.lettering or strip.small_lettering
                            or len(strip.rows) != 14 or len(strip.rows[0]) < 110
                            or len(strip.small) != 6 or len(strip.small[0]) < 72):
                        report('looks', zid, 'a tram view needs two unlettered strips for the carriage windows')
            if len(service.notices) > 6:
                report('looks', zid, 'a platform carries up to six short notices')
            for title, text in service.notices:
                if (not title or not text or not title.isprintable() or not text.isprintable()
                        or sum(map(display_width, title)) > 35 or len(wrap_text(text, 49)) > 4
                        or '—' in title + text or re.search(r'\b(cyberpunk|hackers?|cyberspace)\b', title + text, re.I)):
                    report('looks', zid, 'a platform notice needs a title and up to four lines in the city voice')
            for line in service.windows:
                if (not line or not line.isprintable() or sum(map(display_width, line)) > 68
                        or '—' in line or re.search(r'\b(cyberpunk|hackers?|cyberspace)\b', line, re.I)):
                    report('looks', zid, 'a tram window needs 1 to 68 safe cells in the city voice')
        if look.people:
            names = {name for npc in tree.npcs.values() for name in (npc.name, npc.cover_name) if name}
            for name, person in look.people.items():
                if name not in names or not 1 <= len(person.moments) <= 6:
                    report('looks', zid, 'a bystander needs a public name and one to six moments')
                if person.face and (not person.face.startswith('face-') or person.face not in tree.pictures):
                    report('looks', zid, 'a bystander portrait must be a public face')
                stops = set()
                for x, y, _ in person.stops:
                    if not (0 <= x < zone.width and 0 <= y < zone.height) or (x, y) in stops:
                        report('looks', zid, 'a bystander needs distinct stops inside the map')
                    stops.add((x, y))
                lines = [*person.moments, *(line for _, _, line in person.stops)]
                if person.night:
                    lines.append(person.night)
                if len(person.figures) not in (0, 1, len(lines)):
                    report('looks', zid, 'use one public outfit or a pose for every bystander line')
                for figure in person.figures:
                    cut = tree.pictures.get(figure)
                    if (not cut or not cut.cutout or not cut.rows or not cut.small
                            or len(cut.rows) > 16 or len(cut.rows[0]) > 16
                            or len(cut.small) > 8 or len(cut.small[0]) > 10):
                        report('looks', zid, 'a public pose needs full and compact foreground figures')
                for text, limit in [(person.detail, 74), *((sight, 53) for sight in lines)]:
                    if (not text.strip() or not text.isprintable() or sum(map(display_width, text)) > limit
                            or '—' in text or re.search(r'\b(cyberpunk|hackers?|cyberspace)\b', text, re.I)):
                        report('looks', zid, f'a bystander line needs 1 to {limit} safe cells in the city voice')
        if meeting := look.meeting:
            a, x, y = meeting.first
            b, u, v = meeting.second
            if a == b or abs(x-u) + abs(y-v) != 1 or not 1 <= len(meeting.frames) <= 4:
                report('looks', zid, 'a meeting needs neighbours and one to four gestures')
            for name, col, row in (meeting.first, meeting.second):
                profile = look.people.get(name)
                if (not profile or not any((col, row) == p[:2] for p in profile.stops)
                        or (col, row) not in public or (col, row) in hidden or (col, row) in ground_only):
                    report('looks', zid, 'a meeting requires two public stops for the named bystanders')
            lines = [text for text, _ in meeting.frames]
            if meeting.answer:
                tid, topic, offset, answer = meeting.answer
                speaker = tree.dialogue.get(tid)
                if (not speaker or speaker.name not in (a, b) or not 0 <= offset < len(lines)
                        or not any(o.kind == 'tell' and o.ref == topic for o in speaker.offers)):
                    report('looks', zid, 'a private meeting line needs a gesture and a personal reply')
                lines.append(answer)
            for line in lines:
                if (not line.strip() or not line.isprintable() or sum(map(display_width, line)) > 53
                        or '—' in line or re.search(r'\b(cyberpunk|hackers?|cyberspace)\b', line, re.I)):
                    report('looks', zid, 'a meeting line needs 1 to 53 safe cells in the city voice')
            for _, cut in meeting.frames:
                if (problems_with(cut) or not cut.cutout or not cut.small or cut.schema != s.CONTENT_SCHEMA
                        or len(cut.inks) > 24 or cut.night or len(cut.rows) > 22 or len(cut.rows[0]) > 28
                        or len(cut.small) > 10 or len(cut.small[0]) > 18):
                    report('looks', zid, 'a meeting needs full and compact two-person silhouettes')
        plates = {p.id: p for p in look.cutaways}
        if len(plates) != len(look.cutaways) or len(plates) > 8:
            report('looks', zid, 'at most eight distinct local scenes')
        for pic in plates.values():
            if (not pic.id.startswith('scene-') or pic.id in tree.pictures or problems_with(pic)
                    or pic.schema != s.CONTENT_SCHEMA or pic.foreground or pic.cutout
                    or len(pic.inks) > 24 or len(pic.night) > 12
                    or len(pic.small_lettering) + len(pic.lettering) > 14
                    or len(pic.rows) != 24 or not 106 <= len(pic.rows[0]) <= 110
                    or len(pic.small) != 12 or not 55 <= len(pic.small[0]) <= 72
                    or not any(o.picture == pic.id for o in look.observations)):
                report('looks', zid, 'a local scene needs a distinct, bounded drawing in both sizes')
        for i, observation in enumerate(look.observations):
            if observation.dispatch:
                jack = next((o for o in zone.meta.objects if o.id == observation.dispatch), None)
                if (not jack or jack.kind != 'terminal' or not observation.picture or not observation.rect
                        or observation.open_door or observation.disabled or observation.quilt or observation.close_up):
                    report('looks', zid, 'a private dispatch needs a local terminal and a nearby scene')
            if observation.ask and (not observation.touch or observation.ask not in look.people):
                report('looks', zid, 'a table can point only to a public bystander')
            if observation.touch:
                if (observation.picture not in plates or observation.when or not observation.rect
                        or observation.open_door or observation.disabled):
                    report('looks', zid, 'a touch needs a local scene with only a seat and optional reply')
                if observation.rect:
                    x, y, w, h = observation.rect
                    for earlier in look.observations[:i]:
                        if earlier.touch or not earlier.rect:
                            continue
                        u, v, a, b = earlier.rect
                        if x < u+a and y < v+b and u < x+w and v < y+h:
                            report('looks', zid, 'a table cannot be hidden behind another observation')
                for text, limit in zip(observation.touch, (12, 20, 124), strict=True):
                    if (not text.strip() or not text.isascii() or not text.isprintable() or len(text) > limit
                            or re.search(r'\b(cyberpunk|hackers?|cyberspace)\b', text, re.I)):
                        report('looks', zid, f'a table line needs 1 to {limit} safe cells in the city voice')
            if observation.close_up:
                obj = next((o for o in zone.meta.objects if o.id == observation.close_up), None)
                node = tree.dialogue.get(str(obj.params.get('dialogue'))) if obj else None
                if (not node or not node.terminal or not observation.picture or not observation.rect
                        or observation.open_door or observation.disabled or observation.quilt):
                    report('looks', zid, 'a close-up needs a local receiver and an independent drawing')
            if observation.quilt:
                cloth = next((obj for obj in zone.meta.objects if obj.id == observation.quilt), None)
                speaker = tree.dialogue.get(str(cloth.params.get('dialogue'))) if cloth else None
                if not observation.picture or not speaker or not speaker.stitches:
                    report('looks', zid, 'a quilt needs a picture and a local public stitch board')
            if observation.after_tell is not None:
                speaker, reply = observation.after_tell
                node = tree.dialogue.get(speaker)
                if not node or not any(o.kind == 'tell' and o.ref == reply for o in node.offers):
                    report('looks', zid, 'a personal observation needs an existing tell offer')
            if observation.open_door and not any(
                    obj.id == observation.open_door and obj.kind in ('door', 'apartment_door', 'gate', 'shutter')
                    for obj in zone.meta.objects):
                report('looks', zid, 'an observation may require only a local door')
            if observation.disabled and not any(
                    obj.id == observation.disabled and obj.kind in ('light', 'terminal')
                    for obj in zone.meta.objects):
                report('looks', zid, 'an outage needs a local light or terminal')
            if observation.picture in plates:
                if (not observation.rect or observation.quilt or observation.close_up
                        or observation.dispatch or observation.fill_blank):
                    report('looks', zid, 'a local scene needs a single street observation and rectangle')
            elif observation.picture:
                pic = tree.pictures.get(observation.picture)
                if (not pic or not observation.picture.startswith('scene-') or pic.cutout
                        or len(pic.rows) != 24 or len(pic.small) != 12
                        or len(pic.rows[0]) < 106 or len(pic.small[0]) < 55):
                    report('looks', zid, 'an observation needs a scene with both street sizes')
            if observation.rect:
                x, y, w, h = observation.rect
                if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > zone.width or y + h > zone.height:
                    report('looks', zid, 'observation rectangle outside the map')
            elif i != len(look.observations) - 1:
                report('looks', zid, 'only the last observation can cover the whole map')
            for text in [observation.text, *([observation.night] if observation.night else [])]:
                if (not text or not text.isprintable() or sum(map(display_width, text)) > 53 or '—' in text
                        or re.search(r'\b(cyberpunk|hackers?|cyberspace)\b', text, re.I)):
                    report('looks', zid, 'street observations need 1 to 53 safe cells in the city voice')
        if look.song and (len(look.song) != 2 or any(
                not line.strip() or not line.isprintable() or sum(map(display_width, line)) > 43
                for line in look.song)):
            report('looks', zid, 'Choir Surge takes two lines of up to 43 cells')
        for line in (*look.ambient, *look.song):
            if (not line or len(line) > 200 or '—' in line or any(unicodedata.category(ch).startswith('C') for ch in line)
                    or re.search(r'\b(cyberpunk|hackers?|cyberspace)\b', line, re.I)):
                report('looks', zid, 'ambient violates voice rules (safe text, 200 characters, no em-dash or banned terms)')
