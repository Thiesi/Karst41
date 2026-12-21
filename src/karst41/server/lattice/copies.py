"""A character's own copies of readable, permanent Lattice sources."""

from dataclasses import dataclass

from karst41.content.loader import ContentTree
from karst41.server.players import Player


@dataclass(frozen=True)
class Copy:
    name: str
    where: str
    text: str
    cover: str = ""


def copies(player: Player, content: ContentTree) -> dict[str, Copy]:
    """Match both the source and its unit. A sibling character shares the
    identity's lift limit but not the reader's journal. A mission receipt
    or a coincidentally reused text asset isn't a copy of the public one.
    """
    records = player.progress.get("lattice_records", {})
    receipts = player.progress.get("lattice_receipts", {})
    if not records or not receipts:
        return {}
    result = {}
    for core in content.cores.values():
        for room in core.rooms:
            for data in room.data:
                if (data.scope != "identity" or data.kind != "text"
                        or not data.asset or data.asset not in records):
                    continue
                source = f":{core.id}:{data.id}:identity:{player.bbs_user_id}"
                unit = records[data.asset]
                asset = content.text.get(data.asset)
                if (asset and unit and any(key.endswith(source) and held == unit
                                           for key, held in receipts.items())):
                    result[f"copy:{core.id}:{data.id}"] = Copy(
                        data.label or data.id, f"{core.name} / {room.label}", asset.body, data.cover)
    return result
