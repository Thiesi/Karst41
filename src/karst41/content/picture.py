"""Public illustrations for the door. No ANSI or executable drawing commands."""

import re
from importlib import resources

from karst41.content.ids import is_slug
from karst41.content.schema import Picture


def problems_with(picture: Picture) -> list[str]:
    problems = []
    if not is_slug(picture.id):
        problems.append("expected a picture slug")
    if picture.cutout:
        if (picture.cutout not in picture.inks or picture.foreground
                or picture.lettering or picture.small_lettering or not picture.id.startswith('figure-')):
            problems.append("only an unlettered foreground figure can use a transparent ink")
    if len(picture.foreground) > 5 or any(not 0 <= x <= 100 for x in picture.foreground):
        problems.append("use up to five percentage anchors")
    if set(picture.night) - picture.inks.keys():
        problems.append("night substitutes existing inks only")
    for inks in (picture.inks, picture.night):
        for key, (ansi, index, rgb) in inks.items():
            if len(key) != 1 or not key.isascii() or not key.isprintable():
                problems.append("an ink key must be a printable ASCII character")
            if not (0 <= ansi < 16 and 0 <= index < 256 and re.fullmatch(r"#[a-fA-F0-9]{6}", rgb)):
                problems.append(f"invalid colour for ink {key!r}")
    for optional, rows, lettering in ((False, picture.rows, picture.lettering),
                                     (True, picture.small, picture.small_lettering)):
        if not rows:
            if not optional or lettering:
                problems.append("missing drawing")
            continue
        width = len(rows[0])
        if (len(rows) % 2 or len(rows) > 80 or not 1 <= width <= 160 or
                any(len(row) != width for row in rows)):
            problems.append("expected pairs of equal scanlines, up to 160 by 40 cells")
        if set("".join(rows)) - picture.inks.keys():
            problems.append("unknown ink in drawing")
        for x, y, text, fg, bg in lettering:
            if (not text or not text.isascii() or not text.isprintable()
                    or x < 0 or x + len(text) > width or not 0 <= y < len(rows) // 2
                    or fg not in picture.inks or bg not in picture.inks):
                problems.append("lettering must fit the drawing and use printable ASCII and known inks")
    return problems


def shipped_pictures() -> dict[str, Picture]:
    """Read packaged drawings only. No path or filename comes from a frame.

    Missing or malformed art must never strand a caller. The regular
    content loader diagnoses defects for authors and the operator.
    """
    from karst41.content.formats import read_record

    result = {}
    folder = resources.files("karst41.content").joinpath("pictures")
    if not folder.is_dir():
        return result
    for entry in folder.iterdir():
        if not entry.name.endswith(".json"):
            continue
        try:
            pic, errors = read_record(entry.read_text(encoding="utf-8"), entry.name, Picture)
        except (OSError, UnicodeError):
            continue
        if not errors and pic and pic.id + ".json" == entry.name and not problems_with(pic):
            result[pic.id] = pic
    return result
