"""Pure shared geometry: architecture 5.5.1 and terminal UI 2.

Page metrics preserve existing wrapping and page counts. They describe
legacy pagination policies, separately from drawable rectangles.
"""

from dataclasses import dataclass, replace
import textwrap
from typing import Literal

from karst41.content.ids import display_width as cell_width

LayoutTier = Literal["current"]
MIN_LOG_WIDTH = 4  # Terminal UI 6: two continuation cells plus a two-cell glyph.


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    width: int
    height: int

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height


@dataclass(frozen=True)
class Page:
    width: int
    rows: int


@dataclass(frozen=True)
class MenuLayout:
    columns: Rect
    listing: Rect
    detail: Rect
    actions: Rect
    cursor_page: int
    # P12: a talker page (no rows) uses the whole inner width from the
    # listing's top row through the actions row for its line and actions.
    talk: Rect

    def listing_for(self, count: int) -> tuple[bool, Rect]:
        """Whether a select menu shows its column header, and its list area.

        The header is the lowest-priority row (presentation lead, #241):
        when the list would not fit with it, the header gives way and the
        list takes its row. Only a list that still does not fit scrolls.
        """
        if self.columns.height == 0:
            return False, self.listing  # for_detail gave the header's row to the list.
        if count <= self.listing.height or self.columns.bottom != self.listing.y:
            return True, self.listing
        return False, Rect(self.listing.x, self.columns.y, self.listing.width, self.listing.height + self.columns.height)

    def for_detail(self, rows: int) -> 'MenuLayout':
        """#316 batch 2b (presentation lead 7491049454): where the detail sits
        below the list (80 columns), it takes the `rows` its wrapped text
        needs, growing upward, and the list gives way. The list keeps at
        least one row: when it would have none, the column header's row goes
        to it (the header gives way first, #241). So the detail grows to
        every row but one from the header down; past that, `...` cuts it.
        Where the detail sits depends only on its own text. A detail beside
        the list (wide terminals) is left as it is."""
        detail, listing = self.detail, self.listing
        if detail.x != listing.x or detail.y < listing.bottom or rows <= detail.height:
            return self
        height = min(rows, detail.bottom - self.columns.y - 1)
        top = detail.bottom - height
        grown = Rect(detail.x, top, detail.width, height)
        if top - listing.y >= 1:
            return replace(self, listing=Rect(listing.x, listing.y, listing.width, top - listing.y), detail=grown)
        return replace(self, columns=Rect(self.columns.x, self.columns.y, self.columns.width, 0),
                       listing=Rect(listing.x, self.columns.y, listing.width, top - self.columns.y), detail=grown)


@dataclass(frozen=True)
class HeaderLayout:
    zone_title: Rect
    lattice_title: Rect
    clock: Rect
    heat: Rect
    safety_right: int
    heat_safety_right: int
    service_right: int
    handle_width: int


@dataclass(frozen=True)
class Layout:
    width: int
    height: int
    tier: LayoutTier
    frame: Rect
    header: Rect
    header_slots: HeaderLayout
    viewport: Rect
    side: Rect
    divider: Rect
    separator: Rect
    log: Rect
    hint: Rect
    text_area: Rect
    full_text_area: Rect
    overlay: Rect
    wide: bool
    menu: MenuLayout
    contract_menu: MenuLayout
    briefing: Page
    city: Page
    contracts: Page
    wake_detail_width: int
    encounter_width: int
    private_core_width: int

    def menu_for(self, contracts: bool = False) -> MenuLayout:
        return self.contract_menu if contracts else self.menu


def street_area(width: int, height: int) -> tuple[Rect, int]:
    """The camera needs exactly the same space as the full layout."""
    if width < 80 or height < 24:
        raise ValueError("Karst 41 needs an ANSI UTF-8 terminal of at least 80x24.")
    logs = min(8, 3 + (height - 24) * 5 // 16)
    return Rect(1, 1, width - 25, height - 4 - logs), logs


def compute(width: int, height: int, tier: LayoutTier = "current") -> Layout:
    if tier != "current":
        raise ValueError("unknown layout tier")
    viewport, logs = street_area(width, height)
    side = Rect(width - 23, 1, 22, viewport.height)
    wide = width >= 100
    menu_width = min(width - 6, 110 if wide else 70)
    menu_height = min(20 if height == 24 else height - 6, viewport.height)
    overlay = Rect((width - menu_width) // 2,
                   1 + (viewport.height - menu_height) // 2, menu_width, menu_height)
    list_width = (menu_width - 5) // 2 if wide else menu_width - 4
    detail_x = overlay.x + list_width + 3 if wide else overlay.x + 2
    detail_y = overlay.y + 1 if wide else overlay.y + max(3, menu_height - 6)
    detail_width = menu_width - list_width - 5 if wide else menu_width - 4
    detail = Rect(detail_x, detail_y, detail_width, max(0, overlay.bottom - 2 - detail_y))
    columns = Rect(overlay.x + 2, overlay.y + 1, list_width, 1)
    actions = Rect(overlay.x + 2, overlay.bottom - 2, menu_width - 4, 1)
    cursor_page = max(1, menu_height - (5 if wide else 9))
    talk = Rect(actions.x, overlay.y + 2, actions.width, actions.bottom - (overlay.y + 2))
    menu = MenuLayout(columns, Rect(overlay.x + 2, overlay.y + 2, list_width,
                                   menu_height - (5 if wide else 8)),
                      detail, actions, cursor_page, talk)
    # A wide contract arrives in lines of 50. At 100-109 columns the
    # normal split would rewrap those lines, losing terms before ].
    page_width = 50 if wide else detail_width
    if not wide:
        contract_menu = MenuLayout(columns,
            Rect(overlay.x + 2, overlay.y + 2, list_width, 1),
            Rect(overlay.x + 2, overlay.y + 4, detail_width, menu_height - 6),
            actions, cursor_page, talk)
    elif detail.width < page_width:
        lend = page_width - detail.width
        contract_menu = replace(menu,
            columns=replace(columns, width=columns.width-lend),
            listing=replace(menu.listing, width=list_width-lend),
            detail=replace(detail, x=detail.x-lend, width=page_width))
    else:
        contract_menu = menu
    return Layout(
        width=width, height=height, tier=tier, frame=Rect(0, 0, width, height),
        header=Rect(2, 0, width - 8, 1),
        header_slots=HeaderLayout(Rect(2, 0, width - 18, 1), Rect(2, 0, width - 6, 1),
            Rect(width - 8, 0, 5, 1), Rect(width - 14, 0, 4, 1),
            width - 10, width - 16, width - 16, width - 20),
        viewport=viewport, side=side, divider=Rect(side.x - 1, 1, 1, viewport.height),
        separator=Rect(0, viewport.bottom, width, 1),
        log=Rect(1, viewport.bottom + 1, width - 2, logs),
        hint=Rect(1, height - 2, width - 2, 1),
        text_area=Rect(viewport.x + 1, viewport.y + 1, viewport.width - 2, viewport.height - 2),
        full_text_area=Rect(2, 2, width - 4, viewport.height - 2),
        overlay=overlay, wide=wide, menu=menu, contract_menu=contract_menu,
        briefing=Page(width - 29, max(1, viewport.height - 3)),
        city=Page(width - 28, max(1, height - 10)),
        contracts=Page(page_width, contract_menu.detail.height),
        wake_detail_width=(min(width - 6, 110) - 5) // 2 if wide else min(width - 10, 66),
        encounter_width=max(20, width // 2 - 12 if wide else width - 16),
        private_core_width=52 if wide else 66)


def wrapped(text: str, width: int, hyphens: bool = True) -> list[str]:
    """Server menu text: each paragraph wrapped at `width`, then a blank row.

    `hyphens=False` keeps hyphenated words whole ("forty-one"), as the card
    detail needs (#242); other menus keep their existing wrap.
    """
    return [line for paragraph in text.split("\n\n")
            for line in [*textwrap.wrap(paragraph.replace("\n", " "), max(12, width), break_on_hyphens=hyphens), ""]]


def paper_lines(paragraph: str, width: int) -> list[str]:
    """Preserve the standard wrap and allow for wide names before paging.

    Once a page is full the door cannot recover a line wrapped off the
    bottom. Split only lines that would overflow the actual cell count.
    """
    if width < 2:
        raise ValueError("A line must fit a wide glyph")
    lines = textwrap.wrap(paragraph, width) or ['']
    if paragraph.isascii():
        return lines
    rows: list[str] = []
    for line in lines:
        while line:
            occupied = 0
            for index, char in enumerate(line):
                occupied += cell_width(char)
                if occupied > width:
                    break
            else:
                rows.append(line)
                break
            cut = line.rfind(' ', 0, index + 1)
            if cut <= 0:
                cut = index
            rows.append(line[:cut].rstrip(' '))
            line = line[cut:].lstrip(' ')
    return rows or ['']


def card_detail(text: str, width: int, height: int) -> list[str]:
    """A recruiter pitch wrapped for the card detail area at this size."""
    return wrapped(text, card_detail_size(width, height)[0], hyphens=False)


def card_detail_size(width: int, height: int) -> tuple[int, int]:
    """The recruiter card detail area, columns and rows (entities 1.20, #242)."""
    layout = compute(width, height)
    return layout.wake_detail_width, layout.menu.detail.height


def card_detail_fits(text: str, width: int, height: int) -> bool:
    """`text` wrapped at the card detail width takes no more rows than it has."""
    lines = card_detail(text, width, height)
    rows = card_detail_size(width, height)[1]
    while lines and not lines[-1]:
        lines.pop()
    return len(lines) <= rows
