"""Close enough to see the grain. Three gestures, one unopened thing."""

from dataclasses import replace
from typing import Any

from karst41.door.cells import CellBuffer, display_width
from karst41.door.fit import wrap_text
from karst41.door.present.paint import Paint
from karst41.door.present.pictures import Pictures
from karst41.layout import Rect
from karst41.picture import from_wire


def draw(buffer: CellBuffer, area: Rect, body: dict[str, Any], paint: Paint) -> None:
    view, index = body["study"], body["_turn"]
    turns = view["turns"]
    verb, line = turns[index]
    last = index == len(turns) - 1
    gap = 6 if area.width >= 90 else 3
    width = min(area.width - 40 - gap, 43)
    x = area.x + (area.width - width + 40 + gap) // 2

    # An insert carried with this page. Cut just one frame before drawing
    # the letter, including the personal name, on this caller's buffer.
    raw = view["picture"]
    name = raw["id"]
    strip = from_wire({name: raw}).get(name)
    if strip:
        start = 13 * index
        pic = replace(strip, rows=strip.rows[start*2:(start+13)*2],
                      lettering=tuple((a, b-start, *rest) for a, b, *rest in strip.lettering
                                      if start <= b < start+13))
        Pictures(paint.tier, {name: pic}).draw(
            buffer, name, Rect(x-gap-40, area.y, 40, area.height), fields={"{name}": view["reader"]})

    lines = wrap_text(line, width)
    note = wrap_text(view["note"], width) if last else []
    y = area.y + (area.height - 13) // 2
    tick = " ".join("■" if i == index else "·" for i in range(len(turns)))
    buffer.put(x, y, verb, paint("paper_light", bold=True))
    buffer.put(x+width-display_width(tick), y, tick, paint("panel_label"))
    for j, text in enumerate(lines):
        buffer.put(x, y+2+j, text, paint("log_speech"))
    for j, text in enumerate(note):
        buffer.put(x, y+7+j, text, paint("log_reward" if view["heard"] else "log_place"))
    action = "Put it away" if last else turns[index+1][0]
    buffer.put(x, y+12, "Enter", paint("key_text", bold=True))
    buffer.put(x+7, y+12, action, paint("panel_text"))
