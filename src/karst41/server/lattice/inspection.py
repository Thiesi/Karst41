"""What selecting a row will actually do (Game §6).

Give no account of a hidden room or the contents of an unclaimed file.
A blocked attempt can wake ICE. Inspecting this menu never does.
"""

from typing import Any

View = dict[str, Any]


def direction(row: View | None, room: View, blocked_by: str) -> str:
    """One current row. Heads of contracts, warnings and controls take precedence."""
    if not row:
        place = room.get('place') or room.get('label', '')
        return (place+"\n\nNo controls or files here. Esc returns to the links.").strip()
    key, cells = row['id'], row['cells']
    if key.startswith("ice:"):
        defender = next((i for i in room.get('ice', ()) if "ice:"+i['id'] == key), None)
        if defender:
            return f"Enter targets {defender['name']}. Cast from your rig after this panel closes.\n\n{defender['counter']}"
    if key.startswith('risk:'):
        return ("BLACK ICE can injure your body, even on safe ground. "
                "Enter accepts this NPC risk. It gives other players no new rights.")
    if key.startswith('enter:'):
        return ("Try this first. If BLACK ICE needs permission to hurt your body, "
                "the link will refuse. You can back out.")
    if key.startswith(('read:', 'evidence:')):
        return "Read your record here. No new lift."
    if key.startswith('lift:'):
        source = next((r for r in room.get('data', ()) if key == f"lift:{r['id']}:{r['generation']}"), None)
        if cells[2] == 'recorded':
            return "Your identity already holds this record."
        if cells[2] == 'needs contract':
            return "This source needs an active contract."
        if cells[2] == 'replenishing':
            return "The source has not replenished."
        if blocked_by:
            return blocked_by+" blocks this file. Touching it can wake the defender. Target it first."
        if source:
            cost = f"+{source['trace_cost']:g} base trace on start" if source['trace_cost'] else 'no trace'
            if 'trace_now' in source and source['trace_now'] != source['trace_cost']:
                cost = f"+{source['trace_now']:g} trace now (base {source['trace_cost']:g})"
            verb = 'copies the file' if source['kind'] == 'text' else 'starts the lift'
            return f"Enter {verb}. Hold still for {source['cast_seconds']:g}s, {cost}. Esc cancels."
    if key == "survey":
        return ("Listen here. Try a hold during sampling once you have recorded a signal."
                if room else "Listen for hidden links to the next cells. Hold still during the survey.")
    if key == "sample":
        return "Start the hold during sampling. You need a signal you recorded here."
    if key == "descend":
        return "Go deeper. BLACK ICE can injure your body. Enter accepts NPC risk."
    if key.startswith("bait:"):
        return "Unverified route. Check the time and trace before committing."
    return "Enter selects this action. Esc backs out."
