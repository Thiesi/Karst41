"""Entity 2.1. A visit must recover the same cells in the same order."""

import base64
import json
from random import Random
import struct
import zlib

import pytest

from karst41.server.players import pack_memory, unpack_memory
from tests.character_helpers import create
from tests.harness import HeadlessServer


def original(memory: dict[tuple[int, int], str], width: int, height: int) -> str:
    """Independent scan of the whole map in the original on-disk order."""
    legend = sorted(set(memory.values()))
    bits = bytearray((width * height + 7) // 8)
    terrain = bytearray()
    for i in range(width * height):
        tile = i % width, i // width
        if tile in memory:
            bits[i // 8] |= 1 << (i % 8)
            terrain.extend(struct.pack(">H", legend.index(memory[tile])))
    value = [width, height, legend, base64.b64encode(bits).decode(), base64.b64encode(terrain).decode()]
    return base64.b64encode(zlib.compress(json.dumps(value, separators=(",", ":")).encode())).decode()


@pytest.mark.parametrize('size', (0, 1, 200, 651, 3321))
def test_game_5_2_reordered_discoveries_and_partial_bytes(size: int) -> None:
    width, height = 81, 41
    points = [(x, y) for x in range(width) for y in range(height)]
    Random(219).shuffle(points)
    cells = {at: f"tile-{i % 271}" for i, at in enumerate(points[:size])}
    blob = pack_memory(cells, width, height)
    assert blob == original(cells, width, height)
    assert unpack_memory(blob, width, height) == cells


def test_game_5_2_same_size_changes_are_saved_without_editing_a_previous_snapshot(game: HeadlessServer) -> None:
    caller = game.connect()
    create(game, caller, card="none")
    game.step(2)
    manager = game.core.characters
    avatar = manager.sim.avatars[caller.session.user_id]
    player = manager.players[caller.session.player_id]
    zone = manager.world.zones[avatar.zone].template
    view = avatar.perception
    cells = view.remembered[avatar.zone]
    before = cells.copy()
    manager.saved_stamps.pop(player.id, None)
    manager.snapshot(player, avatar)
    first = view.packed
    assert first and first[1] == before and first[1] is not cells
    manager.snapshot(player, avatar)
    assert view.packed is first
    at = next(iter(cells))
    cells[at] = next(kind for kind in manager.content.tiles if kind != cells[at])
    manager.snapshot(player, avatar)
    second = player.progress["memory"][avatar.zone]
    assert view.packed is not first
    assert unpack_memory(first[2], zone.width, zone.height) == before
    assert unpack_memory(second, zone.width, zone.height) == cells
