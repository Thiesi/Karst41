"""Communal stitching. A projection of committed records, never a second ledger."""

from collections.abc import Mapping, Sequence

from karst41.content.loader import ContentTree


class Quilts:
    def __init__(self, content: ContentTree) -> None:
        self.patterns = {node.id: node.stitches for node in content.dialogue.values()
                         if node.stitches and content.active("dialogue", node.id)}
        self.boards: dict[str, list[tuple[str, str]]] = {}
        self.totals: dict[str, dict[str, tuple[int, ...]]] = {}
        for zone in content.zones.values():
            for obj in zone.meta.objects:
                voice = obj.params.get('dialogue')
                if isinstance(voice, str) and voice in self.patterns:
                    self.boards.setdefault(voice, []).append((zone.id, obj.id))
                    self.totals.setdefault(zone.id, {})[obj.id] = (0, 0, 0)

    def restore(self, told: Mapping[str, Sequence[str]], change: int = 1) -> None:
        """Once at startup per saved character, inversely on committed deletion."""
        for voice, choices in self.patterns.items():
            reply = next((ref for ref in choices if ref in told.get(voice, ())), None)
            if reply:
                self.stitch(voice, reply, change)

    def stitch(self, voice: str, reply: str, change: int = 1) -> None:
        """No names, IDs, order of arrival or other conversations are retained."""
        for zone, oid in self.boards.get(voice, ()):
            rows = self.totals[zone]
            counts = list(rows[oid])
            counts[self.patterns[voice].index(reply)] += change
            # Copy on change. The old zone stamp must stay immutable while
            # a second caller looks at the same board.
            self.totals[zone] = {**rows, oid: tuple(counts)}
