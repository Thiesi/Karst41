"""Game 3.3–3.5. Read the file while the ninety-day clock runs."""

from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.server.players import Player
from karst41.server.progression_views import bar, character_sheet, skill_menu
from karst41.server.rules import character
from karst41.server.skills import LINE_GROUP, USE_RULES
from tests.combat.test_firing_view import play
from tests.presentation.budget import Caller


@pytest.fixture(scope="module")
def ward() -> ContentTree:
    return load_content(Path("src/karst41/content"))


@pytest.mark.parametrize("w,h,tier", [(80, 24, "16"), (100, 24, "256"),
                                      (120, 36, "256"), (132, 50, "truecolor")])
def test_3_4_two_clocks_and_each_line_of_practice(ward: ContentTree, w: int, h: int, tier: str) -> None:
    c = Caller(ward, w, h, tier, "sodium-row", presentation=True)
    file = play(c, "p", 2)
    assert "0/90 days elapsed" in file and "0/1500 XP" in file
    assert "delete character" in file and "s skills" in file
    footer = next(row for row in file.splitlines() if "delete character" in row)
    assert footer.index("s skills") < footer.index("Esc/B back") < footer.index("d delete character")
    assert "Grade 1" in file and "300 to next grade" in file
    assert "Labour lease" in file and "+30 standing" in file
    for i, line in enumerate(LINE_GROUP):
        text = play(c, "down" if i else "s", 2)
        assert "+ spend 1 grade point" in text and "Esc/B back" in text
        assert "Use gain today 0/2" in text and "capped at 100" in text
        assert "10 more for +1" in text
        assert c.display.body["cursor"] == i
        assert "Practice today" in text or w < 120
        # The explanation and the use amount both have to be on the glass.
        definition = ward.skills[line]
        assert definition.practice and definition.practice.split()[0] in text
        action, rate = next(iter(definition.uses.items()))
        allowed, expected = USE_RULES[action]
        assert line in allowed and rate == expected
        assert f"+{rate:g}" in text
    assert "Labour lease" in play(c, "escape", 2)
    play(c, "escape", 2)
    assert "papers" not in c.display.body


def test_3_4_signature_before_day_ninety_and_day_ninety_without_a_grade(ward: ContentTree) -> None:
    p = Player("p", "node", "user", "Barge", "Barge", "cantor", "2026-01-01T00:00:00+00:00")
    assert len({bar(v) for v in (0, .1, 1, 5, 10, 99.9, 100)}) == 7
    assert {len(bar(v)) for v in range(101)} == {12}
    p.update_progression(1500)
    sheet = character_sheet(p, ward, {}, 0, 3)["papers"]
    assert sheet["points"] == 12
    assert "Labour lease" in sheet["caption"] and "3/90" in sheet["facts"][0]
    assert "Registered" in sheet["facts"][1]
    p.grade, p.xp = 1, 0
    p.legal_at = "2026-04-01T00:00:00+00:00"
    sheet = character_sheet(p, ward, {}, 0, character.LEASE_DAYS)["papers"]
    assert "Personhood granted" in sheet["caption"] and "90/90" in sheet["facts"][0]
    assert "By right" in sheet["facts"][1] and "Rent" in sheet["facts"][1]


def test_3_5_panel_uses_utc_receipts_independently_of_spending(ward: ContentTree) -> None:
    p = Player("p", "node", "u", "Barge", "Barge", "ghost", "2026-01-01T00:00:00+00:00")
    p.skills.update(kinetic=6.2, melee=2.7, armour=1)
    p.progress["skill_use"] = {"gains": {"kinetic": .2}, "day": "1970-01-01"}
    page = skill_menu(p, ward, 0, 0)["papers"]
    assert page["daily"][:3] == [.2, 0, 0]
    assert "0.1 more for +1 Frame" in page["facts"][-1]
    page = skill_menu(p, ward, 0, 86400)["papers"]
    assert page["daily"][:3] == [0, 0, 0]
    assert "0.1 more for +1 Frame" in page["facts"][-1]
