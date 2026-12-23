"""Draw only the place records already disclosed by the server (P6)."""

from dataclasses import dataclass
from typing import Any

from karst41.place import Theme, DEFAULT_THEME, theme_over
from karst41.door.palette import Style
from karst41.door.cells import Cell, CellBuffer
from karst41.door.present.paint import Paint
from karst41.door.present.pictures import compose
from karst41.picture import from_wire


def stable(x: int, y: int) -> int:
    return (x * 73856093 ^ y * 19349663) & 0xFFFF


@dataclass
class Places:
    look: dict[str, Any]
    viewport: dict[str, int]
    night: bool = False
    illustrated: bool = False

    def __post_init__(self) -> None:
        # Protocol updates may mutate the caller's viewport dictionary.
        # Retain its value so a camera scroll always rebuilds this cache.
        self.viewport = dict(self.viewport)
        self.base = theme_over(DEFAULT_THEME, Theme(**self.look['theme']))
        self.grounds: dict[tuple[int, int], tuple[Theme, tuple[float, float]]] = {}
        for region in self.look.get('regions', []):
            theme = Theme(**region['theme'])
            merged: dict[Theme, Theme] = {}
            if 'rect' in region:
                rx, ry, rw, rh = region['rect']
                centre = rx + (rw - 1) / 2, ry + (rh - 1) / 2
                cells = ((x, y) for y in range(ry, ry + rh) for x in range(rx, rx + rw))
            else:
                cx, cy, radius = region['circle']
                centre = cx, cy
                cells = ((x, y) for y in range(cy - radius, cy + radius + 1)
                         for x in range(cx - radius * 2, cx + radius * 2 + 1)
                         if (x - cx) ** 2 + 4 * (y - cy) ** 2 <= 4 * radius ** 2)
            for at in cells:
                if (self.viewport['x'] <= at[0] < self.viewport['x'] + self.viewport['w']
                        and self.viewport['y'] <= at[1] < self.viewport['y'] + self.viewport['h']):
                    previous = self.grounds.get(at, (self.base, (0., 0.)))[0]
                    # Each immutable base/overlay pair has one result, even
                    # when a disclosed region covers thousands of cells.
                    if previous not in merged:
                        merged[previous] = theme_over(previous, theme)
                    self.grounds[at] = merged[previous], centre
        # A name cut down to a couple of letters against the edge of
        # the viewport reads like another symbol. Only ink whole words.
        self.signs: dict[tuple[int, int], tuple[str, str]] = {}
        self.marks: dict[tuple[int, int], tuple[str, str]] = {}
        self.inlay: dict[tuple[int, int], str] = {}
        self.words: set[tuple[int, int]] = set()
        self.directions: dict[tuple[int, int], tuple[int, int, str]] = {}
        left = self.viewport['x'] if self.illustrated else 0
        for field, dest in (('signs', self.signs), ('marks', self.marks)):
            for mark in self.look.get(field, []):
                x, y = mark['at']
                text = mark['text']
                # Arrows painted under a public sign are directions too.
                word = self.illustrated and (any(c.isalnum() for c in text)
                                             or text in ('↑', '↓', '←', '→') and mark['role'].startswith('thing_sign_'))
                if word and (x + len(text) - len(text.lstrip()) < left
                             or x + len(text.rstrip()) > left + self.viewport['w']):
                    continue
                if (field == 'marks' and word and not mark.get('double') and any(c.isalpha() for c in text)
                        and any(c in '↑←→↓' for c in text)):
                    # One label for the whole run, including the spaces.
                    line = x, y, text
                    self.directions.update(((x+i, y), line) for i in range(len(text)))
                for i, ch in enumerate(text):
                    dest[x+i, y] = ch, mark['role']
                    if word and field == 'marks':
                        self.words.add((x+i, y))
                    if mark.get('double'):
                        self.inlay[x+i, y] = mark['double'][2*i:2*i+2]
        self.facades: dict[tuple[int, int], Cell] = {}
        self.canopies: dict[tuple[int, int], Cell] = {}
        self.glints = {tuple(at) for at in self.look.get('glints', [])}
        self.cells: dict[tuple[tuple[int, int], str, bool, bool, bool], tuple[str, Style]] = {}
        self.terrain_buffer: CellBuffer | None = None
        self.terrain_geometry: tuple[int, ...] | None = None
        self.terrain_states: dict[tuple[int, int], tuple[object, ...]] = {}
        self.terrain_rows: tuple[tuple[tuple[int, ...], ...], ...] = ()
        self.terrain_legend: str | None = None
        self.terrain_hazards: frozenset[tuple[int, int]] = frozenset()
        self.terrain_indices: list[list[int]] = []
        self.terrain_ids: list[list[str]] = []
        self.terrain_roofs: set[tuple[int, int]] = set()
        self.terrain_near_walls: set[tuple[int, int]] = set()
        self.pendants: tuple[CellBuffer, CellBuffer] | None = None

    def load_walls(self, paint: Paint) -> None:
        if self.illustrated and self.look.get('pendants'):
            lights = from_wire(self.look['pendants'])
            if len(lights) == 1:
                pic = next(iter(lights.values()))
                if (len(pic.rows) == 28 and len(pic.small) == 20
                        and len(pic.rows[0]) == len(pic.small[0]) == 20):
                    self.pendants = (compose(pic, paint.tier, False, self.night),
                                     compose(pic, paint.tier, True, self.night))
        for field, dest in (('facades', self.facades), ('canopies', self.canopies)):
            for x, y, image in self.look.get(field, []):
                facade = paint.pictures.get(image, 40, self.night)
                if facade:
                    dest.update({(x+i, y+j): cell for j, row in enumerate(facade.cells[:-1])
                                 for i, cell in enumerate(row)})

    def theme(self, at: tuple[int, int]) -> Theme:
        return self.grounds.get(at, (self.base, (0., 0.)))[0]

    def cell(self, paint: Paint, entry: dict[str, Any], at: tuple[int, int], *,
             roof: bool, beside_wall: bool, live: bool) -> tuple[str, Style]:
        # The look and viewport are immutable for this cache. Memory dimming,
        # warnings and live overlays are applied by the caller afterwards.
        # These are elevations on the public street chart, not floor
        # behind a wall. Only a disclosed solid tile can carry the ink.
        if entry.get('wall') and (face := self.facades.get(at)) is not None:
            return face.glyph, face.style
        key = at, entry.get('id', ''), roof, beside_wall, live
        if key not in self.cells:
            glyph, style = self._cell(paint, entry, at, roof=roof, beside_wall=beside_wall)
            sign = self.illustrated and entry.get('wall') and not roof and at in self.signs
            word = (at in self.words and entry.get('plain') and not entry.get('ground_only'))
            if not (live or sign):
                dim = paint.known(style)
                style = Style(style.fg, dim.bg, style.attrs, style.tier) if word else dim
            self.cells[key] = glyph, style
        return self.cells[key]

    def paving(self, at: tuple[int, int], floor: set[int]) -> bool:
        """Is this tile disclosed pavement without a warning?"""
        x, y = at[0] - self.viewport['x'], at[1] - self.viewport['y']
        return (0 <= y < len(self.terrain_indices) and 0 <= x < len(self.terrain_indices[y])
                and self.terrain_indices[y][x] in floor and at not in self.terrain_hazards)

    def unlettered(self, paint: Paint, at: tuple[int, int]) -> tuple[str, Style]:
        """Sample the paving before lettering, without disturbing the terrain cache."""
        x, y = at[0] - self.viewport['x'], at[1] - self.viewport['y']
        beside = (x, y) in self.terrain_near_walls
        live = not self.terrain_states[x, y][2]
        entry = {'id': ':charted-ground', 'plain': True, 'ground_only': True}
        glyph, style = self.cell(paint, entry, at, roof=False, beside_wall=beside, live=live)
        if not live and paint.tier == '16' and glyph == '·' and sum(at) % 3 and not beside:
            glyph = ' '
        return glyph, style

    def _cell(self, paint: Paint, entry: dict[str, Any], at: tuple[int, int], *,
              roof: bool, beside_wall: bool) -> tuple[str, Style]:
        theme, centre = self.grounds.get(at, (self.base, (0., 0.)))
        if entry.get('wall'):
            if roof:
                return ' ', paint(theme.wall_fg, 'ground_black')
            if at in self.signs:
                ch, role = self.signs[at]
                return ch, paint(role, 'ground_black' if self.illustrated or paint.tier == '16' else theme.wall_bg)
            return ('█', paint(theme.wall_fg)) if paint.tier == '16' else (' ', paint(theme.wall_fg, theme.wall_bg))
        if entry.get('plain'):
            if paint.tier == '16':
                # Keep the seam at the wall. Elsewhere a broken weave
                # gives ANSI furniture enough negative space to stand out.
                glyph = ' ' if self.illustrated and stable(*at) % 3 == 0 else '·'
                style = paint('floor')  # UI 2.2 ANSI floor: grey on black.
            else:
                index = stable(*at) if theme.pattern == 'grain' else int(max(abs(at[0] - centre[0]) / 2, abs(at[1] - centre[1])))
                glyph = theme.texture[index % len(theme.texture)]
                style = paint(theme.ground_fg, theme.ground_bg)
            if glyph == ' ' and beside_wall:
                glyph = '·'
            if at in self.marks and not entry.get('ground_only'):
                glyph, role = self.marks[at]
                if at in self.words and role in ('paint', 'road', 'fibre'):
                    role = 'chalk'
                style = paint(role, 'ground_black' if paint.tier == '16' else theme.ground_bg)
            if glyph == ' ' and beside_wall:
                glyph = '·'  # A painted space cannot erase the wall/floor distinction.
            return glyph, style
        # Defer the cyclic import to the few cells with rule glyphs.
        from karst41.door.present.zone import cell as rule_cell
        if entry.get('water'):
            glyph, base = rule_cell(paint, entry)
            if at in self.glints:
                base = paint(self.look['glint_role'])
            bg = paint.palette.style('ground_black' if paint.tier == '16' else theme.ground_bg).fg
            return glyph, Style(base.fg, bg, base.attrs, base.tier)
        # Rule glyph and role always win; decoration changes no tile meaning.
        glyph, base = rule_cell(paint, entry)
        bg = paint.palette.style('ground_black' if paint.tier == '16' else theme.ground_bg).fg
        return glyph, Style(base.fg, bg, base.attrs, base.tier)


def for_frame(paint: Paint, body: dict[str, Any]) -> Places | None:
    look = body.get('looks')
    if not look:
        return None
    saved = getattr(paint, 'place_cache', None)
    night = bool((body.get('street') or {}).get('night'))
    illustrated = bool(body.get('street'))
    # The legend's current tile names don't change the floor beneath
    # the caller. A newly visible name must not rebuild a whole street.
    paintable = look if 'names' not in look else {k: v for k, v in look.items() if k != 'names'}
    if (saved is None or saved.look != paintable or saved.viewport != body['viewport']
            or saved.night != night or saved.illustrated != illustrated):
        saved = Places(paintable, body['viewport'], night, illustrated)
        saved.load_walls(paint)
        paint.place_cache = saved
    return saved
