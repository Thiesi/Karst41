"""Server-owned Wake screens and input state; game design 4 / UI 7."""

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from karst41.layout import card_detail, card_detail_fits, compute as screen_layout, wrapped
from karst41.content.loader import ContentTree
from karst41.server.rules import character as rules
from karst41.server.rules.character import ARCHETYPES, default_name, gurney_name
from karst41.server.script import SCRIPT_ID


def pages(lines: list[str], count: int) -> list[list[str]]:
    """Pages of at most `count` rows, filled by whole paragraphs (#216).

    A paragraph moves to the next page rather than break mid-sentence,
    unless it alone is longer than a page. No page starts with, ends with
    or is only blank lines.
    """
    paragraphs: list[list[str]] = [[]]
    for line in lines:
        if line.strip():
            paragraphs[-1].append(line)
        elif paragraphs[-1]:
            paragraphs.append([])
    result: list[list[str]] = [[]]
    for paragraph in (p for p in paragraphs if p):
        need = len(paragraph) + (1 if result[-1] else 0)
        if result[-1] and len(result[-1]) + need > count:
            result.append([])
        if result[-1]:
            result[-1].append("")
        for line in paragraph:
            if len(result[-1]) == count:
                result.append([])
            result[-1].append(line)
    return result


def briefing(content: ContentTree, screen: int, width: int, height: int,
             ref: str = "wake-briefing") -> list[list[str]]:
    layout = screen_layout(width, height)
    return pages(wrapped(content.text[f"{ref}-{screen}"].body, layout.briefing.width), layout.briefing.rows)


# The card table's rows after the deck (#220 decision 4: the table stays open
# until a card is taken). A character with a template also gets a way to the
# recruiter menu (technical lead, #241 ruling (b)); an unread body does not.
# Words: creative lead; order and the verbs following the row: presentation lead.
ASK_ROW = ("ask", "Ask about joining", "ask about joining",
           "Joining isn't a card. See who's recruiting, what they ask, and where you stand.")
NONE_ROW = ("none", "Take no card", "take none", "You leave the cards. No standing changes.")


def card_rows(content: ContentTree, ask: bool) -> list[str]:
    """Row ids in menu order: the cards, then `ask` (if offered), then `none`."""
    return [*content.wake_cards, *(["ask"] if ask else []), "none"]


def cards(content: ContentTree, cursor: int, width: int, height: int, ask: bool = False,
          *, standing: dict[str, int] | None = None) -> dict[str, Any]:
    """The recruiter cards at the Wake Hall table (S48: taken at the table)."""
    detail_width = screen_layout(width, height).wake_detail_width
    deck = list(content.wake_cards.values())
    extra = [*([ASK_ROW] if ask else []), NONE_ROW]
    rows = [{"id": card.id, "cells": [card.name]} for card in deck] + [{"id": rid, "cells": [label]} for rid, label, _, _ in extra]
    cursor = min(cursor, len(rows) - 1)
    if cursor < len(deck):
        # Entities 1.20 (#242): the full pitch when it fits the detail area,
        # else the recruiter's own short speech. Neither is ever cut.
        card = deck[cursor]
        detail = content.text[card.pitch].body
        if card.pitch_short and not card_detail_fits(detail, width, height):
            detail = content.text[card.pitch_short].body
        lines, verb = card_detail(detail, width, height), "take a card"
    else:
        _, _, verb, detail = extra[cursor - len(deck)]
        lines = wrapped(detail, detail_width)
    body = menu("THE WAKE - Recruiter cards", rows, cursor, "\n".join(lines),
                f"Enter {verb}  Esc/B put the cards down", verb, "put the cards down")
    if cursor < len(deck):
        issuer = card.faction or card.id
        if card.introduction:
            body['hint'] += '  P reads it once taken' if ask else '  P reads it after naming'
        # Show this caller the effect, including a late card that changes nothing.
        result = f'Start at +{rules.CARD_STANDING} standing.'
        if ask:
            now = (standing or {}).get(issuer, 0)
            result = (f'Keep {now:+d} standing.' if now >= rules.CARD_STANDING
                      else f'Standing {now:+d} → +{rules.CARD_STANDING}')
        body['recruiter'] = {
            'seal': 'seal-'+issuer,
            'text': result,
            'note': 'One card. No oath.',
            **({'address': card.introduction.address} if card.introduction else {}),
        }
    return body


# S48 (#220): the stages that show a menu over the hall; `hall` is play.
GRIP_MARKS = 12  # Game 4. The last twelve punches fit beside an outcome at 80 columns.
MENU_STAGES = ("record", "name", "saving")
SAVED = ("stage", "archetype", "name", "cursor", "screen", "page", "serial", "card", "lessons", "met", "visits", "tile", "source",
         "opening")


def menu(title: str, rows: list[dict[str, Any]], cursor: int, detail: str, hint: str = "Enter selects",
         action: str = "select", back: str = "") -> dict[str, Any]:
    body = {"title": title, "kind": "select", "columns": ["Choice"], "rows": rows,
            "cursor": cursor, "actions": [{"key": "enter", "label": action}],
            "page": 1, "pages": 1, "detail": detail, "hint": hint, "clear_prompt": True}
    if back:
        body["back"] = back  # The action bar's Esc/B label; renderers default to "back".
    return body


@dataclass
class Wake:
    stage: str = "hall"
    archetype: str = "hardline"
    name: str = ""
    cursor: int = 0
    screen: int = 1
    page: int = 0
    error: str = ""
    dirty: bool = True
    prompt_id: str = ""

    serial: int = 0
    card: str | None = None
    lessons: dict[str, Any] = field(default_factory=dict)
    met: list[str] = field(default_factory=list)
    visits: dict[str, int] = field(default_factory=dict)
    """Talk-page opens per counting talker (S48c3c-2), applied at creation."""
    tile: list[int] | None = None
    source: str = ""
    opening: dict[str, Any] = field(default_factory=dict)
    """The opening runner's state (S48c2), until the character is created."""

    @classmethod
    def restore(cls, value: dict[str, Any]) -> "Wake":
        wake = cls(**{key: deepcopy(value[key]) for key in SAVED if key in value})
        # A Wake saved in a menu resumes in the hall; the record only opens
        # on a key the caller presses (technical lead, S48c1).
        if wake.stage != "hall":
            wake.stage = "hall"
        return wake

    def saved(self) -> dict[str, Any]:
        return {key: deepcopy(getattr(self, key)) for key in SAVED}

    def punches(self) -> str:
        """Only settled shots in this Wake's practice, including after redial."""
        strip = self.lessons.get('grip', '')
        return strip[-GRIP_MARKS:] if isinstance(strip, str) and set(strip) <= {'H', 'M'} else ''

    def punch(self, hit: bool) -> None:
        self.lessons['grip'] = (self.punches() + ('H' if hit else 'M'))[-GRIP_MARKS:]

    def band(self, content: ContentTree) -> dict[str, Any]:
        band: dict[str, Any] = {
            "number": gurney_name(self.serial), "days": rules.LEASE_DAYS,
            "owner": content.factions["sablier"].name if "sablier" in content.factions else "",
        }
        if strip := self.punches():
            band["grip"] = strip
        if card := content.wake_cards.get(self.card or ""):
            band["card"] = f"{card.name}   /   +{rules.CARD_STANDING} standing"
        return band

    def inspect_band(self, content: ContentTree, *, days: int, spent: bool,
                     health: str, stamina: str) -> dict[str, Any]:
        """Looking at your wrist does not read the record or take a card."""
        band = self.band(content)
        owner = band["owner"]
        term = (f"{owner}   /   day {days + 1} of {rules.LEASE_DAYS}" if days < rules.LEASE_DAYS
                else "Lease elapsed")
        row = {"id": "band", "cells": [band["number"], term]}
        if "card" in band:
            card = "Tucked under the band. The standing counts when you sign. No oath."
        elif spent:
            card = "You took your one card on an earlier visit."
        else:
            card = "The rack holds introductions. You can sign without one."
        note = content.text.get("wake-band")
        reverse = note.body.strip() if note else ""
        return {**menu("YOUR WRISTBAND", [row], 0,
                       "\n".join(filter(None, (health + "    " + stamina, band.get("card"), card, reverse))),
                       "Read your record at the desk or the street door. Esc/B back"),
                "columns": ["Number", "Lease"], "actions": [],
                "wrist": {**band, "term": term, "health": health, "stamina": stamina,
                          "reverse": reverse, "lifted": bool(self.lessons.get("lifted")), "note": card}}

    def body(self, content: ContentTree, handle: str, width: int, height: int) -> dict[str, Any]:
        layout = screen_layout(width, height)
        detail_width = layout.wake_detail_width
        if self.stage == "record":
            # The decant record: the caller reads their own template (#220 beat 9).
            rows = [{"id": slug, "cells": [slug.title()]} for slug, _ in ARCHETYPES]
            slug = rows[self.cursor]["id"]
            detail = "\n".join(wrapped(content.text["wake-archetype-" + slug].body, detail_width))
            body = menu(f"DECANT RECORD - {gurney_name(self.serial)} - Template", rows, self.cursor, detail,
                        # Words: #220 beat 7, as the presentation lead applied them (S48c1a).
                        "? help  Enter read this line  Esc/B put the record down",
                        "read this line", "put the record down")
            stats = rules.attributes(slug)
            # Like the held lesson itself, this line belongs to one
            # caller. Prefer the first applicable conditional over the
            # fallback for a caller who bypassed the practice floor.
            script = content.scripts.get(SCRIPT_ID)
            echo = next((d.text for d in script.details if d.archetype == slug
                         and all(self.lessons.get(f) for f in d.requires)), "") if script else ""
            body["record"] = {
                "origin": content.starts[slug].origin if slug in content.starts else "",
                "echo": echo,
                "number": gurney_name(self.serial), "scan": "record-" + slug,
                "health": rules.health_max(stats["vitals"]),
                "stamina": rules.stamina_max(stats["nerve"], stats["frame"]),
                "load": rules.carry_kg(stats["frame"]),
                "tolerance": rules.tolerance(stats["vitals"], slug),
            }
            kind = "menu"
        else:
            kind = "text"
            if self.stage == "name":
                lines = ["Your name is yours. Your BBS handle stays visible.", "",
                         "2-24 display columns: letters, digits, space, - _ '",
                         "Leave blank for " + default_name(handle), self.error]
                title, hint = "THE WAKE - Choose your name", "Enter signs  Esc returns"
            elif self.stage == "briefing":
                book = briefing(content, self.screen, width, height)
                self.page = min(self.page, len(book) - 1)
                lines = book[self.page]
                title = f"VANTONGEREN - Briefing {self.screen}/3 ({self.page + 1}/{len(book)})"
                hint = "Any key continues  S skips to cards  Esc/B leaves"
            else:
                title, lines, hint = "THE WAKE", ["You wait for the record to settle."], "Saving your place."
            body = {"title": title, "lines": lines, "page": 1, "pages": 1, "hint": hint, "clear_prompt": self.stage != "name"}
            if self.stage == "name":
                body["band"] = {**self.band(content), "template": self.archetype.title(),
                                "scan": "record-" + self.archetype}
            if self.stage == "briefing":
                body["flow"] = True  # Prose: a renderer may re-wrap each paragraph to its own width.
        if self.error and self.stage != "name":
            body["hint"] = self.error
        return {"kind": kind, "body": body, "stage": self.stage, "hint": body["hint"]}

    def advance_briefing(self, content: ContentTree, width: int, height: int, key: str) -> None:
        if key.lower() == "s":
            self.stage, self.cursor = "card", len(content.wake_cards)
            return
        self.page += 1
        if self.page >= len(briefing(content, self.screen, width, height)):
            self.screen, self.page = self.screen + 1, 0
            if self.screen > 3:
                self.stage, self.cursor = "card", len(content.wake_cards)
