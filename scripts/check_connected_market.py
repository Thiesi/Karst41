"""One real listing, competing confirmations and a service restart.

Private loopback only. Uses S23's grade, pool and funding fixtures.
The buyers confirm from different addresses. With --drop the winner
disconnects after sending the collection confirmation. If the delivery
stays in impound the caller comes back for it after a full restart.
"""
from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import time
from typing import Any

from accept_s04_netbbs import Database, DatabaseLane, TelnetServer, browse_doors
from accept_s10_netbbs import CombatCaller
from accept_s16_netbbs import commit_key
from accept_s23_netbbs import (
    ContractProbe, amount, choose, close_market, confirm, fixture,
    prepare_weapon, wait,
)
from measure_connected_evening import CALLERS, REPO, Connection, Server, records, settle, walk
from netbbs.auth.users import get_user_by_id

PLAZA, HUB = "core-plaza", "core-tram-hub"
DESKS = (
    (PLAZA, "plaza-public-1"), (HUB, "hub-public-west"),
    (PLAZA, "plaza-public-2"), (PLAZA, "plaza-public-3"),
    (HUB, "hub-public-east"), (PLAZA, "plaza-public-4"),
    (PLAZA, "civic-notice-board"), ("vatside-wake-hall", "wake-terminal"),
)


class Street(ContractProbe):
    async def walk(self, connection: Connection, target: Any) -> None:
        # Never clear a tile on behalf of a test visitor.
        await super().walk(connection, target if callable(target) else lambda: target)


def page(c: Connection) -> str:
    return " ".join(c.caller.screen.screen_text().split())


async def arrive(probe: Street, c: Connection, index: int, bank: int) -> None:
    name = CALLERS[index][0] + "鉄"
    await walk(probe, c, (37, 16))
    await c.caller.write(b"e")
    await wait(lambda: "DECANT RECORD" in page(c))
    await settle(c.session, c.caller)
    await c.caller.write(b"\r")
    await wait(lambda: "Name (Enter signs" in page(c))
    await c.caller.write(name.encode() + b"\r")
    game = probe.game
    await wait(lambda: c.session.player_id in game.players and not game.unread(c.session.player_id))
    await settle(c.session, c.caller)
    assert game.players[c.session.player_id].name == name
    fixture(probe, c, 5, bank)
    zone, terminal = DESKS[index]
    await probe.route(c, zone)
    await probe.near(c, terminal)
    await settle(c.session, c.caller)
    assert probe.service.core.market.terminal(c.session).spec.id == terminal
    print("At", index, terminal, flush=True)


async def open_desk(probe: Street, c: Connection) -> None:
    panels = probe.service.core.market.views.menus
    await commit_key(probe, c, b"\x1b[20~", lambda: c.session.id in panels)
    assert panels[c.session.id].kind == "terminal"
    await choose(probe, c, b"m")
    await wait(lambda: panels[c.session.id].kind == "market")


async def list_at_desk(probe: Street, c: Connection, iid: str) -> str:
    trade = probe.service.core.market
    assert not trade.market.listings
    await choose(probe, c, b"l")
    await choose(probe, c, b"\r", iid)
    await amount(probe, c, "price", "Asking chits", "50")
    await amount(probe, c, "buyout", "Buyout chits", "100")
    await wait(lambda: trade.views.menus[c.session.id].kind == "expiry")
    await choose(probe, c, b"\r", "86400")
    await wait(lambda: "Net at ask 47 ch" in page(c) and "Buyout net 95 ch" in page(c))
    await confirm(probe, c, lambda: bool(trade.market.listings))
    lid, = trade.market.listings
    assert probe.commerce.items[iid].owner == "market"
    return lid


def settlement(server: Server, pids: list[str], lid: str, iid: str,
               banks: list[int], who: int, collected: bool) -> None:
    core = server.core
    trade = core.market
    assert len(trade.market.listings) == 1
    listing = trade.market.listings[lid]
    assert listing.status == "sold" and listing.winner == pids[who] and listing.price == 100
    expected = banks.copy()
    expected[0] += 95
    expected[who] -= 100
    assert [core.characters.players[p].chits_bank for p in pids] == expected
    assert trade.core.relays.record()["factions"]["kestrel"]["treasury"] == 5
    owner = pids[who]
    assert core.commerce.items[iid].owner == (owner if collected else "impound:" + owner)
    impounds = trade.lat.interlock.state["impounds"]
    assert [p for p, box in impounds.items() if iid in box["items"]] == ([] if collected else [owner])
    assert [p for p in pids for item in core.characters.players[p].inventory if item == iid] == (
        [owner] if collected else [])


async def compete(probe: Street, seats: list[Connection], lid: str,
                  banks: list[int]) -> dict[str, Any]:
    trade = probe.service.core.market
    bidder = seats[-1]
    await choose(probe, bidder, b"d", lid)
    await amount(probe, bidder, "bid", "Bid chits", "60")
    await confirm(probe, bidder, lambda: trade.market.highest(lid) is not None)
    assert probe.game.players[bidder.session.player_id].chits_bank == banks[-1] - 60
    await wait(lambda: "held in escrow" in page(bidder))
    await asyncio.gather(*(choose(probe, c, b"u", lid) for c in seats[1:]))
    for i, c in enumerate(seats[1:], 1):
        await wait(lambda: "Y confirm" in page(c) and "Buyout total 100 ch" in page(c))
        assert f"Bank after {banks[i] - 100} ch" in page(c)
        assert ("Already held" in page(c)) == (c is bidder)
        if c is bidder:
            assert "Already held 60 ch" in page(c) and "From your bank now 40 ch" in page(c)
        assert all(p is c or probe.game.players[p.session.player_id].name not in page(c)
                   for p in seats[1:])
        probe.save(c, f"price-{i}")

    observed: Counter[int] = Counter()
    seen: set[str] = set()
    core = probe.service.core
    receive = core.receive

    def count(session: Any, frame: Any) -> None:
        if (frame.type == "intent" and frame.data.get("name") == "menu_select"
                and frame.data["args"].get("key") == "y"):
            observed[core.loop.last_tick] += 1
            seen.add(session.id)
        receive(session, frame)

    await wait(lambda: all(c.session.ack_revision == c.session.view_revision for c in seats[1:]))
    core.receive = count
    try:
        # One Y per buyer, no retries. Arrival order is deliberately unknown.
        first = time.perf_counter()
        for c in seats[1:]:
            await c.caller.write(b"y")
        sent_ms = (time.perf_counter()-first)*1000
        await wait(lambda: trade.market.listings[lid].status == "sold")
        await asyncio.sleep(2)
        await wait(lambda: not probe.commerce.pending and not probe.commerce.waiting)
    finally:
        core.receive = receive
    assert seen == {c.session.id for c in seats[1:]} and observed.total() == len(seats)-1
    who = [c.session.player_id for c in seats].index(trade.market.listings[lid].winner)
    print("Buyer", who, "windows", list(observed.values()), flush=True)
    visible = []
    for i, c in enumerate(seats):
        probe.save(c, f"result-{i}")
        text = page(c)
        flags = {"seller": "Market sale:" in text, "winner": "purchase waits" in text,
                 "escrow": "escrow returns" in text,
                 "changed": "terms changed" in text.lower()}
        assert flags == {"seller": i == 0, "winner": i == who,
                         "escrow": c is bidder, "changed": i not in (0, who)}, (i, flags)
        visible.append([key for key, v in flags.items() if v])
    return {"winner": who, "writes_ms": round(sent_ms, 3),
            "confirmations_by_interval": list(observed.values()), "visible": visible}


async def collect(probe: Street, seats: list[Connection], iid: str, who: int,
                  drop: bool) -> bool:
    trade = probe.service.core.market
    await asyncio.gather(*(close_market(probe, c) for c in seats))
    await asyncio.gather(*(open_desk(probe, c) for c in seats))
    await asyncio.gather(*(choose(probe, c, b"c") for c in seats))
    for i, c in enumerate(seats):
        panel = trade.views.menus[c.session.id]
        assert panel.kind == "collect"
        assert [row["id"] for row in trade.views.rows(c.session, panel)] == (
            [iid] if i == who else [])
    winner = seats[who]
    person = probe.game.players[winner.session.player_id]
    await choose(probe, winner, b"\r", iid)
    await wait(lambda: "Y confirm" in page(winner) and "No fee" in page(winner))
    if not drop:
        await confirm(probe, winner, lambda: iid in person.inventory)
        await wait(lambda: "Market delivery collected" in page(winner))
        return True

    # Drop only this simulated Telnet caller once the collection
    # confirmation reaches the server. No control over storage timing.
    await settle(winner.session, winner.caller)
    heard = asyncio.Event()
    core = probe.service.core
    receive = core.receive

    def observe(session: Any, frame: Any) -> None:
        receive(session, frame)
        if (session is winner.session and frame.type == "intent"
                and frame.data.get("name") == "menu_select"
                and frame.data["args"].get("key") == "y"):
            heard.set()

    core.receive = observe
    try:
        await winner.caller.write(b"y")
        await asyncio.wait_for(heard.wait(), 10)
        winner.writer.close()
    finally:
        core.receive = receive
    await winner.writer.wait_closed()
    await winner.pump
    probe.connections.remove(winner)
    await wait(lambda: winner.session.closed, 90)
    await wait(lambda: not probe.commerce.pending and not probe.commerce.waiting)
    return iid in person.inventory


async def redial(probe: Street, person: Any, terminal: str,
                 item: str) -> None:
    reader, writer = await asyncio.open_connection("127.0.0.1", probe.node.port)

    async def send(data: bytes) -> None:
        writer.write(data)
        await writer.drain()

    await send(b"\xff\xfb\x1f\xff\xfa\x1f\x00\x50\x00\x18\xff\xf0"
               b"\xff\xfb\x18\xff\xfa\x18\x00xterm-256color\xff\xf0")
    caller = CombatCaller(lambda: reader.read(65536), send, 80, 24, False)
    await caller.expect("Available doors")
    await caller.write(b"\x1b[B\r")
    zone = probe.service.world.zones[person.zone]
    await caller.until(lambda: zone.template.meta.name in caller.screen.screen_text().splitlines()[0],
                       timeout=30)

    async def pump() -> None:
        while chunk := await reader.read(65536):
            caller.output.extend(chunk)
            caller.replay()

    task = asyncio.create_task(pump())
    session, = (s for s in probe.game.sessions.active.values() if s.player_id == person.id)
    c = Connection(caller, writer, task, session, probe.game.sim.avatars[session.user_id])
    probe.connections.append(c)
    assert session.caps["tier"] == "16" and session.user_id == person.bbs_user_id
    await settle(session, caller)
    await probe.near(c, terminal)
    await open_desk(probe, c)
    await choose(probe, c, b"c")
    views = probe.service.core.market.views
    panel = views.menus[session.id]
    assert panel.kind == "collect"
    assert [row["id"] for row in views.rows(session, panel)] == [item]
    await choose(probe, c, b"\r", item)
    await wait(lambda: "Y confirm" in page(c) and "No fee" in page(c))
    probe.save(c, "at-collection")
    bank = person.chits_bank
    await confirm(probe, c, lambda: item in person.inventory)
    await wait(lambda: "Market delivery collected" in page(c))
    assert person.chits_bank == bank and not views.rows(session, panel)
    print("One delivery, no other entries, no charge, receipt visible", flush=True)
    await probe.leave(c, "returned-winner")


async def resume(root: Path, door_python: Path, proof: dict[str, Any]) -> None:
    import karst41

    # Only for the already stopped synthetic market probe in this checkout.
    assert root == REPO / ".test-tmp" / "native-race" and root.resolve() == root
    assert (root / "node.db").is_file() and (root / "world").is_dir()
    assert proof["restart_matches"] and proof["dropped_on_collection"] and not proof["collected"]
    wheel = json.loads((root / "native-client.json").read_text("utf-8"))
    package = Path(karst41.__file__).parent
    digest = sha256()
    for path in sorted(package.rglob("*.py")):
        digest.update(path.relative_to(package).as_posix().encode() + b"\0"
                      + path.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    assert wheel["python_tree_sha256"] == digest.hexdigest() and wheel["renderer"] == "present"
    probe = Street(root, door_python, False, door_environment={"DOOR_KARST41_PRESENTATION": "1"})
    await probe.service.start()
    core = probe.service.core
    probe.game, probe.commerce, probe.combat = core.characters, core.commerce, core.combat
    probe.db = Database(root / "node.db")
    probe.lane = DatabaseLane(probe.db.path)

    async def handler(session: Any) -> None:
        user, session.sixteen_colors = probe.accounts.popleft()
        await browse_doors(session, probe.lane, user)
        await session.write_line("You return to the node.")

    probe.node = TelnetServer("127.0.0.1", 0, handler, terminal_type_wait_seconds=.1)
    await probe.node.start()
    try:
        count = proof["seats"]
        who = proof["winner"]
        assert count in (5, 8) and 0 < who < count
        names = {p.name: p for p in probe.game.players.values()}
        assert len(names) == count
        visitors = [names[name+"鉄"] for name, *_ in CALLERS[:count]]
        ids = [p.id for p in visitors]
        person = visitors[who]
        name, width = CALLERS[who][:2]
        assert person.bbs_handle.casefold() == f"S10{name}{width}".casefold()
        lid, = core.market.market.listings
        iid = core.market.market.listings[lid].item
        prior = probe.commerce.items[iid].record()
        banks = [300 + 11 * i for i in range(count)]
        settlement(probe.service, ids, lid, iid, banks, who, False)
        probe.accounts.append((get_user_by_id(probe.db, int(person.bbs_user_id)), True))
        assert person.zone == DESKS[who][0]
        await redial(probe, person, DESKS[who][1], iid)
        settlement(probe.service, ids, lid, iid, banks, who, True)
        await wait(lambda: probe.service.status()["players"] == 0)
        await asyncio.sleep(3)
    finally:
        await probe.close()
    assert not probe.errors and not probe.moved_aside and not probe.service.exit_code
    assert probe.service.failure is None
    after = records(probe.game)
    fresh = Server(root / "world", tcp=True, freeze_heap=True)
    await fresh.start()
    try:
        assert records(fresh.core.characters) == after
        settlement(fresh, ids, lid, iid, banks, who, True)
        assert fresh.core.commerce.items[iid].record() == {**prior, "owner": person.id}
    finally:
        await fresh.stop()
    assert not fresh.exit_code and fresh.failure is None
    print("Confirmed on restart: one item in buyer inventory, no duplicate, same balances.")


async def run(door_python: Path, count: int, drop: bool) -> None:
    tmp = REPO / ".test-tmp"
    root = tmp / "native-race"
    if not __debug__ or REPO != Path.cwd():
        raise SystemExit("Run at the repo root, with assertions enabled.")
    if any(p.is_symlink() or p.is_junction() for p in (tmp, root)):
        raise SystemExit("Use plain directories inside this checkout.")
    root.mkdir(parents=True, exist_ok=False)
    probe = Street(root, door_python, False, door_environment={"DOOR_KARST41_PRESENTATION": "1"})
    await probe.start()
    seats: list[Connection] = []
    banks = [300 + 11 * i for i in range(count)]
    try:
        assert probe.renderer == "present"
        async with asyncio.TaskGroup() as group:
            for i, (name, w, *_) in enumerate(CALLERS[:count]):
                h = {80: 24, 120: 36, 132: 50}[w]
                c = await probe.open(w, h, name, unread=True, sixteen=w == 80, truecolor=w == 132)
                seats.append(c)
                group.create_task(arrive(probe, c, i, banks[i]))
                await asyncio.sleep(.8)
        await asyncio.sleep(2)
        assert probe.service.status()["players"] == count
        pids = [c.session.player_id for c in seats]
        seller = seats[0]
        iid = await prepare_weapon(probe, seller)
        initial = probe.commerce.items[iid].record()
        print("Off the belt", flush=True)
        await asyncio.gather(*(open_desk(probe, c) for c in seats))
        lid = await list_at_desk(probe, seller, iid)
        print("Listed", flush=True)
        proof = await compete(probe, seats, lid, banks)
        who = proof["winner"]
        settlement(probe.service, pids, lid, iid, banks, who, False)
        collected = await collect(probe, seats, iid, who, drop)
        settlement(probe.service, pids, lid, iid, banks, who, collected)
        print("Collected", collected, "disconnect", drop, flush=True)
        for i, c in enumerate(seats):
            if drop and i == who:
                continue
            await probe.leave(c, "done-" + str(i))
        await wait(lambda: probe.service.status()["players"] == 0, 60)
        await asyncio.sleep(3)
    finally:
        await probe.close()
    assert not probe.errors and not probe.moved_aside, (probe.errors, probe.moved_aside)
    assert not probe.service.exit_code and probe.service.failure is None
    original = records(probe.game)
    assert len({row[0] for row in original.values()}) == len(original) == count
    fresh = Server(root / "world", tcp=True, freeze_heap=True)
    await fresh.start()
    try:
        assert original == records(fresh.core.characters)
        settlement(fresh, pids, lid, iid, banks, who, collected)
        item = fresh.core.commerce.items[iid].record()
        assert {**item, "owner": initial["owner"]} == initial
    finally:
        await fresh.stop()
    assert not fresh.exit_code and fresh.failure is None
    proof.update(seats=count, restart_matches=True, escrow_seat=count - 1, escrow=60,
                 debit=100, credit=95, fee=5, collected=collected, dropped_on_collection=drop)
    print("Matching item, owners, balances, fee, listing and records on restart.", flush=True)
    if drop and not collected:
        await resume(root, door_python, proof)
        proof["collected_on_return"] = True
    (root / "sale.json").write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--door-python", type=Path, required=True)
    parser.add_argument("--callers", type=int, choices=(5, 8), required=True)
    parser.add_argument("--drop", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args.door_python, args.callers, args.drop))
