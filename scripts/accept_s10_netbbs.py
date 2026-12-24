"""S10 real NetBBS native stdio: training, PvP, clones, loot and safety.

Uses explicit grade-five/funding/shock fixtures to isolate combat.
S16 adds a disclosed Chapel Throat loan for the tier-one Jam scenario.
Movement, targeting, firing and menus use real keys.
No teleports. Run the NetBBS interpreter with --show in a real terminal.
"""

import argparse
import asyncio
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, replace
import json
from hashlib import sha256
import importlib.util
from pathlib import Path
import re
import time
import os
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any

from accept_s04_netbbs import Database, DatabaseLane, DoorProfile, REPO, TelnetServer, browse_doors, create_door, create_user
from accept_s06_netbbs import ZoneCaller
from acceptance_duel import Borders, DuelLedger, border_failure, fighter
from acceptance_hall import return_to
from acceptance_place import clear
from acceptance_settle import marked, settled as settle, settled_now
from acceptance_renderer import stamp as stamp_renderer
import karst41
from karst41.content.loader import ContentTree
from karst41.door.client import presentation_on
from karst41.server.app import Server
from karst41.server.inventory import Inventory
from karst41.server.items import make_item
from karst41.server.rules import character
from karst41.server.world.exits import MAX_HOLD_SECONDS
from karst41.version import PACKAGE_VERSION
from tests import storage_reader


async def wait(condition: Any, timeout: float = 10) -> None:
    async with asyncio.timeout(timeout):
        while not condition(): await asyncio.sleep(.02)


class CombatCaller(ZoneCaller):
    # #290: borders are counted (each time one appears), so the duel can say
    # how many fell before, during and after it. Seen means any at all.
    @property
    def borders(self) -> Borders:
        return self.__dict__.setdefault("_borders", Borders())

    @property
    def hit_borders(self) -> int:
        return self.borders.count

    @property
    def hit_border_seen(self) -> bool:
        return self.borders.count > 0

    def replay(self) -> None:
        super().replay()
        self.borders.see(self.screen.grid[0])


@dataclass
class Connection:
    caller: CombatCaller
    writer: asyncio.StreamWriter
    pump: asyncio.Task[None]
    session: Any
    avatar: Any


def refuse_full_temp() -> None:
    """Native proofs leave the most behind, so they check as the test suite does."""
    spec = importlib.util.spec_from_file_location('scratch_guard', REPO/'tests'/'scratch_guard.py')
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    if problem := guard.temp_problem():
        raise SystemExit(problem)


class NativeProbe:
    def __init__(self, root: Path, python: Path, show: bool, *,
                 door_environment: dict[str, str] | None = None, show_all_tiers: bool = False) -> None:
        refuse_full_temp()
        # Resolving a Unix venv's Python symlink launches the base interpreter
        # instead, losing the installed wheel. Preserve the venv path.
        self.root,self.python,self.show = root.resolve(),python.absolute(),show
        # S48 made the new presentation the door's default. A script that
        # names no renderer keeps the old one it was written against
        # (technical lead, S48a); the renderer that ran is recorded.
        self.door_environment = {'DOOR_KARST41_PRESENTATION': '0', **(door_environment or {})}
        self.renderer = 'present' if presentation_on(self.door_environment) else 'legacy'
        self.started_at = time.time()  # Only results this run writes get its renderer.
        self.show_all_tiers = show_all_tiers
        # Production start-up freezes the start-up heap (#277, D5-GC); the native probe measures that service.
        self.service = Server(self.root/"world",tcp=True,freeze_heap=True)
        self.connections: list[Connection] = []
        self.accounts: deque[tuple[Any,bool]] = deque()
        self.homes: dict[str,tuple[int,int]] = {}  # Arrival tile per session (open, then create).
        self.errors: list[str] = []
        # #371: everyone `walk` moved off a fixed destination, in order.
        self.moved_aside: list[dict[str, Any]] = []
        self.console = ThreadPoolExecutor(max_workers=1, thread_name_prefix='native-proof-console') if show else None
        self.console_jobs: list[Future[None]] = []
        self.console_max_seconds = 0.0

    def display_write(self, data: bytes) -> None:
        # A slow physical console must never stall NetBBS's key relay or the
        # inline game service. Preserve every ANSI byte in one ordered writer.
        if self.console:
            self.console_jobs.append(self.console.submit(self._write_console, data))

    def _write_console(self, data: bytes) -> None:
        started = time.monotonic()
        while data:
            count = os.write(1, data)
            if count <= 0:
                raise BrokenPipeError('Native proof console closed')
            data = data[count:]
        self.console_max_seconds = max(self.console_max_seconds, time.monotonic()-started)

    async def start(self) -> None:
        self.root.mkdir(parents=True,exist_ok=True)
        # NetBBS sanitizes PYTHONPATH. Verify the interpreter in isolation,
        # so a source-server/old-installed-client run cannot count as proof.
        check = await asyncio.create_subprocess_exec(str(self.python), '-I', '-c',
            'import json,karst41; from pathlib import Path; from hashlib import sha256\n'
            'root=Path(karst41.__file__).parent; digest=sha256()\n'
            'for path in sorted(root.rglob("*.py")):\n'
            ' digest.update(path.relative_to(root).as_posix().encode()+b"\\0"+path.read_bytes().replace(b"\\r\\n",b"\\n")+b"\\0")\n'
            'print(json.dumps({"version":karst41.__version__,"file":karst41.__file__,"python_tree_sha256":digest.hexdigest()}))',
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        output, errors = await asyncio.wait_for(check.communicate(), 30)
        if check.returncode:
            raise RuntimeError('Native client version check failed: '+errors.decode(errors='replace'))
        client = json.loads(output)
        if client['version'] != PACKAGE_VERSION:
            raise RuntimeError(f"Native client {client['version']} differs from server {PACKAGE_VERSION}; install the current wheel in --door-python.")
        root, digest = Path(karst41.__file__).parent, sha256()
        for path in sorted(root.rglob('*.py')):
            digest.update(path.relative_to(root).as_posix().encode()+b'\0'+path.read_bytes().replace(b'\r\n', b'\n')+b'\0')
        if client['python_tree_sha256'] != digest.hexdigest():
            raise RuntimeError('Native client source differs from the server; rebuild and install the current wheel.')
        client['renderer'] = self.renderer
        (self.root/'native-client.json').write_text(json.dumps(client, indent=2)+'\n', encoding='utf-8')
        started = time.monotonic()
        await self.service.start()
        self.server_start_seconds = time.monotonic()-started
        self.game,self.commerce,self.combat = self.service.core.characters,self.service.core.commerce,self.service.core.combat
        self.db = Database(self.root/"node.db"); self.lane = DatabaseLane(self.db.path)
        owner = create_user(self.db,"S10SysOp",password="LocalProbe-S10",user_level=10)
        create_door(self.db,"Karst 41",str(self.python),args=("-m","karst41.door"),creator=owner,
            profile=DoorProfile(install_dir=str(REPO),encoding="utf-8",max_sessions=16,multinode_certified=True,
                time_limit=900,environment={**self.door_environment, "DOOR_KARST41_INSTALL_DIR":str(self.service.install_dir)}).validate())
        async def handler(session: Any) -> None:
            user,sixteen = self.accounts.popleft()
            # Exercise NetBBS's real native-door 16-colour capability path.
            if sixteen: session.sixteen_colors = True
            try:
                await browse_doors(session,self.lane,user)
                await session.write_line("You return to the node.")
            except Exception as exc:
                self.errors.append(repr(exc)); raise
        self.node=TelnetServer("127.0.0.1",0,handler,terminal_type_wait_seconds=.1)
        await self.node.start()

    def report(self, message: str) -> None:
        with (self.root/"progress.log").open("a",encoding="utf-8") as stream: stream.write(message+"\n")
        if self.console:
            self.display_write((message+'\n').encode('utf-8'))
        else:
            print(message,flush=True)

    async def open(self, width: int, height: int, label: str, archetype: int = 0,
                   sixteen: bool = False, capture_cards: bool = False,
                    truecolor: bool = False, capture_wake: bool = False, unread: bool = False) -> Connection:
        user=create_user(self.db,f"S10{label}{width}",password="LocalProbe-S10",user_level=10)
        self.accounts.append((user,sixteen))
        reader,writer=await asyncio.open_connection("127.0.0.1",self.node.port)
        async def send(data: bytes) -> None:
            writer.write(data); await writer.drain()
        writer.write(b"\xff\xfb\x1f\xff\xfa\x1f"+width.to_bytes(2,"big")+height.to_bytes(2,"big")+b"\xff\xf0")
        term = b'xterm-direct' if truecolor else b'xterm-256color'
        writer.write(b"\xff\xfb\x18\xff\xfa\x18\x00"+term+b"\xff\xf0")
        if truecolor:
            writer.write(b'\xff\xfb\x27\xff\xfa\x27\x00\x00COLORTERM\x01truecolor\xff\xf0')
        await writer.drain()
        caller=CombatCaller(lambda:reader.read(65536),send,width,height,self.show and (sixteen or self.show_all_tiers))
        caller.display_write = self.display_write
        await caller.expect("Available doors");await caller.write(b"\x1b[B\r")
        try:
            # Local Windows venv startup can exceed ten seconds; this is
            # readiness, not the game's input or simulation latency gate.
            await caller.until(lambda:"Wake Hall" in caller.screen.screen_text().splitlines()[0],timeout=30 if os.name == 'nt' else 10)
        except BaseException:
            (self.root/f"failed-launch-{label}-{width}.ans").write_bytes(caller.output)
            (self.root/f"failed-launch-{label}-{width}.txt").write_text(caller.screen.screen_text(),encoding="utf-8")
            writer.close();await writer.wait_closed()
            raise
        async def pump() -> None:
            while chunk:=await reader.read(65536): caller.output.extend(chunk);caller.replay()
        task=asyncio.create_task(pump())
        known={c.session.id for c in self.connections}
        session=next(s for s in self.game.sessions.active.values() if s.id in self.game.wakes and s.id not in known)
        connection=Connection(caller,writer,task,session,None)
        self.connections.append(connection)
        # S48c1a creation, with ordinary keys: the caller wakes in the hall
        # with an unread body (looking at the card table only to capture it;
        # Esc leaves no card taken), opens the decant record with E at the street door,
        # chooses a template and a name, all with keys. A disclosed setup step
        # then puts the body back on its arrival tile (acceptance_hall.return_to),
        # so every script starts from the same place and state as before.
        # unread=True (S48c1b) stops before the record and leaves the body
        # unread: the training drone wakes only for an unread body, so a
        # script that fights it does so first, then calls create().
        connection.avatar=self.game.sim.avatars[session.user_id]
        self.homes[session.id]=connection.avatar.actor.position
        settled=lambda:settled_now(session,caller)  # #255: acknowledged and the last frame whole.
        if capture_cards:
            await self.walk(connection,(8,9))
            await settle(session,caller);await caller.write(b"e")
            await wait(lambda:'Take no card' in caller.screen.screen_text() and 'Halvard-Ostrom' in caller.screen.screen_text()
                       and settled())
            self.save(connection, f'issue67-recruiters-{width}x{height}')
            await caller.write(b"\x1b")
            await wait(lambda:session.id not in self.game.screens and settled())
        if unread:
            return connection
        await self.create(connection,width,height,label,archetype,sixteen,capture_wake)
        return connection

    async def create(self, connection: Connection, width: int, height: int, label: str,
                     archetype: int = 0, sixteen: bool = False, capture_wake: bool = False) -> None:
        """The S48c1a record and name with ordinary keys, then the disclosed
        return to the arrival tile. open() calls it unless unread=True."""
        caller,session=connection.caller,connection.session
        wake=self.game.wakes[session.id]
        home=self.homes[session.id]
        settled=lambda:settled_now(session,caller)  # #255: acknowledged and the last frame whole.
        await self.walk(connection,(37,16))
        await settle(session,caller);await caller.write(b"e")
        await wait(lambda:wake.stage=="record" and "DECANT RECORD" in caller.screen.screen_text() and settled())
        if capture_wake:
            # Technical lead (S48c2, amendment 3): P5 pauses at the record as
            # a reader would, so its record lines (9.1/9.2) are said before
            # the capture: no record line waiting and the speech gap over. No
            # keys are sent. Owed anchors from before the record (2.1, 3.1,
            # 3.3 on P5's walk) speak first under it (amendment 4 as extended
            # by the owner, 2026-11-29, #321), each with its own pace, so the
            # record lines queue behind them and can take over half a minute
            # (31.9 s headless on P5's path; it was about 6 s).
            from karst41.server.clock import TICK_HZ
            from karst41.server.script import GAP_SECONDS
            opening,clock=self.service.core.opening,self.service.core.clock
            def record_heard()->bool:
                state=opening.states.get(session.id)
                voice=session.voice_tick
                return state is None or (not any(opening.lines[q[0]][1].record for q in state["queue"])
                    and (voice is None or clock.now_tick()-voice>=GAP_SECONDS*TICK_HZ))
            await wait(record_heard,90)
            state=opening.states.get(session.id)
            if state and state["spoken"]:  # Log lines are not views: wait for the last one on screen.
                needle=opening.text(opening.lines[state["spoken"][-1]][1])[:30]
                await wait(lambda:needle in caller.screen.screen_text())
            # The frame's bytes arrive after the ack: acknowledged and the
            # last frame whole before the capture (#252, #255).
            await settle(session,caller)
            self.save(connection, f'wake-record-{width}x{height}-{session.caps["tier"]}')
        for index in range(archetype):
            await caller.write(b"\x1b[B")
            await wait(lambda:wake.cursor==index+1)
        await settle(session,caller)
        await caller.write(b"\r");await wait(lambda:"Name (Enter signs, Esc returns):" in caller.screen.screen_text())
        await caller.write(f"{label}界{width}".encode()+b"\r")
        await wait(lambda:session.player_id in self.game.players and not self.game.unread(session.player_id))
        return_to(self.service,session,home)
        await wait(lambda:"Wake Hall" in caller.screen.screen_text().splitlines()[0] and settled())
        if sixteen: assert session.caps["tier"]=="16",session.caps

    async def walk(self, connection: Connection,
                   target: tuple[int,int] | Callable[[], tuple[int,int] | None]) -> None:
        av=connection.avatar
        zone=self.service.world.zones[av.zone]
        deadline=time.monotonic()+120
        while True:
            # A moving actor's arrival pose is reselected after each key.
            # Fixed tile callers keep the same exact destination and bound.
            destination=target() if callable(target) else target
            if av.actor.position==destination:
                break
            assert time.monotonic()<deadline,("walk timeout",zone.id,av.actor.position,destination)
            if destination is None:
                await asyncio.sleep(.2)
                continue
            start=av.actor.position
            passing=tuple(a for a in zone.actors.values() if a is not av.actor and a.behaviour.get("training") and a.owner!=av.actor.id)
            blocking=lambda:{a.position for a in zone.actors.values() if a is not av.actor and not any(a is p for p in passing)}
            occupied=blocking()
            if not callable(target) and destination in occupied:
                if abs(start[0]-destination[0])+abs(start[1]-destination[1])==1:
                    # #371 (the #338 pattern): an actor standing on a fixed
                    # destination held the caller until the deadline (S11's
                    # (44,3), run s370). Anyone there is moved to the free tile
                    # nearest it + (0,4) through World.free_tile and World.enter,
                    # their own entry rules, and recorded in `moved_aside`.
                    # #375: only at the last step, and the key follows with
                    # nothing awaited but the caller's own move cooldown.
                    moved=clear(self.service.world,zone.id,destination,keep=(av.actor,*passing))
                    self.moved_aside.append({"zone":zone.id,"tile":list(destination),"moved":moved})
                    self.report(f"MOVED ASIDE {zone.id} {destination}: {', '.join(moved)}")
                    occupied=blocking()
                else:
                    # #375: further out, plan through it. A patrol crossing the
                    # tile walks on; cleared early, S11's core-plaza wardens
                    # were set back on their own approach and moved up to 28
                    # times in a row (s389).
                    occupied=occupied-{destination}
            pending,previous=deque([start]),{start:None}
            exits={e.tile for e in zone.template.meta.exits if e.kind=="street"}
            while pending and destination not in previous:
                x,y=pending.popleft()
                for tile in ((x+1,y),(x,y+1),(x-1,y),(x,y-1)):
                    if tile not in previous and tile not in occupied and zone.passable(tile) and (tile not in exits or tile==destination):
                        previous[tile]=(x,y);pending.append(tile)
            if destination not in previous:
                await asyncio.sleep(.2)
                continue
            step=destination
            while previous[step]!=start: step=previous[step]
            await wait(lambda:self.service.clock.now_tick()>=max(av.actor.cooldowns.get("move",0),av.actor.cooldowns.get("knockdown",0)))
            vector=step[0]-start[0],step[1]-start[1]
            await connection.caller.write({(1,0):b"\x1b[C",(-1,0):b"\x1b[D",(0,1):b"\x1b[B",(0,-1):b"\x1b[A"}[vector])
            try:
                await wait(lambda:av.actor.position!=start or av.zone!=zone.id,.6)
            except TimeoutError:
                # Moving traffic may claim the planned tile before the input.
                # Replan from the acknowledged body rather than stall ten seconds.
                continue
            if av.zone!=zone.id: break

    async def target(self, connection: Connection, actor_id: str, *, everyone: bool = False) -> None:
        # Game 5.3. Tab stays on threats during combat. Shift-Tab is
        # the caller's explicit choice to cycle through everyone.
        cycle = b"\x1b[Z" if everyone else b"\t"
        async with asyncio.timeout(10):
            while connection.avatar.actor.target!=actor_id:
                old=connection.avatar.actor.target
                await connection.caller.write(cycle)
                await wait(lambda:connection.avatar.actor.target!=old,1)

    async def travel(self, connection: Connection, destination: str) -> None:
        av=connection.avatar
        origin=av.zone
        exit_=next(e for e in self.service.world.zones[origin].template.meta.exits if e.target_zone==destination)
        await self.walk(connection,exit_.tile)
        # Share the original transition bound with view acknowledgement.
        # S39 makes focus deterministic at the threshold; never wait for a
        # wandering talker to release it.
        async with asyncio.timeout(10):
            if av.zone==origin:
                def arrival_acknowledged() -> bool:
                    view=self.game.sim.views[connection.session.id].previous or {}
                    body=view.get('body',{})
                    return (view.get('kind')=='zone' and body.get('me',{}).get('zone')==origin
                        and any(actor['id']==av.actor.id and (actor['x'],actor['y'])==exit_.tile
                                for actor in body.get('actors',[]))
                        and connection.session.ack_revision==connection.session.view_revision)
                await wait(arrival_acknowledged)
                view=self.game.sim.views[connection.session.id].previous
                focus=(view or {}).get('body',{}).get('focus') or {}
                assert av.actor.position==exit_.tile and focus.get('id')==exit_.id and focus.get('verb')=='go to', focus
                await connection.caller.write(b"e")
            await wait(lambda:av.zone==destination)
        await wait(lambda:self.service.world.zones[destination].template.meta.name in connection.caller.screen.screen_text().splitlines()[0])

    def fixture(self, connection: Connection) -> None:
        player=self.game.players[connection.session.player_id]
        player.update_progression(1700)
        player.chits_hand,player.chits_bank=1000,500
        actor=connection.avatar.actor
        actor.health=actor.health_max=character.health_max(player.attributes["vitals"])
        actor.stamina=actor.stamina_max=character.stamina_max(player.attributes["nerve"],player.attributes["frame"])
        actor.shock=75
        actor.cooldowns["last_hit"]=self.service.clock.now_tick()
        inventory=Inventory(self.commerce.items,self.game.content.items)
        serial=self.combat.next_serial()
        missing=200-sum(self.commerce.items[i].stack for i in player.inventory if self.commerce.items[i].template=="ammo_9x")
        while missing>0:
            serial+=1;amount=min(50,missing)
            inventory.add(player,make_item(f"{player.origin}:item:{serial}",self.game.content.items["ammo_9x"],player.id,self.service.clock.now_utc().isoformat(),amount))
            missing-=amount
        self.commerce.serial=serial
        self.game.snapshot(player,connection.avatar)
        self.game.queue("save",player.bbs_user_id,player,items=[i.record() for i in self.commerce.items.values() if i.owner==player.id],immediate=True)
        self.service._character_writes()

    async def leave(self, connection: Connection, label: str) -> None:
        caller=connection.caller;mark=len(caller.output)
        await caller.write(b"\x18y");await wait(lambda:b"Left Karst 41." in caller.output[mark:])
        await caller.write(b" ")
        await wait(lambda:b"Available doors" in re.sub(rb"\x1b\[[0-?]*[ -/]*[@-~]",b"",bytes(caller.output[mark:])))
        await caller.write(b"b");await wait(lambda:b"You return to the node." in caller.output[mark:])
        self.save(connection,label)
        connection.writer.close();await connection.writer.wait_closed();await connection.pump
        self.connections.remove(connection)

    def save(self, connection: Connection, label: str) -> None:
        (self.root/(label+".ans")).write_bytes(connection.caller.output)
        (self.root/(label+".txt")).write_text(connection.caller.screen.screen_text(),encoding="utf-8")

    async def capture(self, connection: Connection, label: str, *, since: int | None = None) -> None:
        """#295: an in-game capture waits for a settled screen first, the view
        acknowledged and the last frame whole (acceptance_settle). With
        `since=mark`, from `await probe.mark(connection)` before an action
        known to redraw, it also waits for a whole frame after the mark, so it
        can't capture the old screen. Leave and failure saves keep `save()`."""
        await settle(connection.session, connection.caller, since=since)
        self.save(connection, label)

    async def mark(self, connection: Connection) -> int:
        """#295: a mark for `capture(since=...)`, taken on a settled stream so
        an old frame still in flight can't pass for the new one."""
        return await marked(connection.session, connection.caller)

    async def close(self) -> None:
        for index,connection in enumerate(self.connections):
            self.save(connection,f"unfinished-{index}")
            connection.writer.close();connection.pump.cancel()
        await self.node.stop();self.lane.close();await self.service.stop();self.db.close()
        if self.console:
            await asyncio.to_thread(self.console.shutdown, wait=True)
            for job in self.console_jobs:
                job.result()
            (self.root/'console-output.json').write_text(json.dumps({
                'threaded': True, 'writes': len(self.console_jobs),
                'max_write_seconds': self.console_max_seconds}, indent=2)+'\n', encoding='utf-8')
        stamp_renderer(self.root, self.renderer, self.started_at)  # After cleanup, so a bad file can't skip it.


def s10_patrol_fixture(content: ContentTree) -> ContentTree:
    """A9's carried-over fixture: a live Clinic patrol on the east side.

    Only S10 installs this in-memory copy. The duel and tram route stay
    west of x=28; the patrol's spawn and ordinary walking loop are east
    of x=69. HP, Mark, detection, pursuit and firing rules are untouched.
    S11 retains the authored patrol and integrated pursuit proof.
    """
    original = content.npcs['npc-warden-patrol']
    scoped_id = 'npc-warden-patrol-s10'
    points = [[70, 23], [74, 23], [74, 26], [70, 26]]
    content.npcs[scoped_id] = replace(original, id=scoped_id, behaviours=tuple(
        replace(behaviour, params={**behaviour.params, 'waypoints': points})
        if behaviour.kind == 'patrol' else behaviour
        for behaviour in original.behaviours))
    zone = content.zones['vatside-clinics']
    content.zones[zone.meta.id] = replace(zone, meta=replace(zone.meta,
        spawners=tuple(replace(spawner, npc=scoped_id, region=None, tile=(70, 23))
            if spawner.id == 'warden-patrol' else spawner
            for spawner in zone.meta.spawners)))
    return content


async def s10_tram_evacuation(probe: NativeProbe, winner: Connection) -> None:
    """Take the shorter public escape, with an S10-only scheduled ride wait."""
    avatar = winner.avatar
    origin, destination = avatar.zone, 'core-tram-hub'
    zone = probe.service.world.zones[origin]
    exit_ = next(e for e in zone.template.meta.exits if e.target_zone == destination)
    assert exit_.kind == 'tram'
    await probe.walk(winner, exit_.tile)

    def arrived() -> bool:
        assert avatar.actor.stance == 'normal', 'S10 winner died during evacuation'
        assert avatar.zone in (origin, destination), 'S10 winner changed zone unexpectedly during evacuation'
        return avatar.zone == destination

    if not arrived():
        if avatar.travel is None:
            def boarding_ready() -> bool:
                arrived()  # A down/dead/recovered winner fails before boarding.
                view = probe.game.sim.views[winner.session.id].previous
                focus = (view or {}).get('body', {}).get('focus') or {}
                return (avatar.actor.position == exit_.tile
                    and winner.session.ack_revision == winner.session.view_revision
                    and focus.get('id') == exit_.id and focus.get('verb') == 'board for')
            await wait(boarding_ready)
            await winner.caller.write(b'e')
            await wait(lambda: arrived() or avatar.travel is not None)
        if avatar.travel is not None:
            ride = avatar.travel
            assert ride.exit.id == exit_.id
            now = probe.combat.now()
            # Game 5.6 / gazetteer: actual next departure and 10-second ride,
            # plus the existing bounded hold and original transition margin.
            allowance = max(0, ride.arrival-now) + MAX_HOLD_SECONDS + 10
            probe.report(f'TRAM S10: departure wait {max(0, ride.departure-now):.1f}s, '
                f'ride {ride.arrival-ride.departure:.1f}s, allowance {allowance:.1f}s; '
                f'HP {avatar.actor.health}, Marked {avatar.actor.marked}')
            await wait(arrived, allowance)
    assert arrived()
    await probe.travel(winner, 'core-plaza')


async def accept(root: Path, door_python: Path, show: bool) -> None:
    probe=NativeProbe(root,door_python,show)
    original_content = probe.service._content
    probe.service._content = lambda: s10_patrol_fixture(original_content())
    await probe.start()
    probe.report('FIXTURE S10: Clinic Warden spawn (70,23), patrol '
        '(70,23)-(74,23)-(74,26)-(70,26); live NPC, unchanged pursuit rules')
    results=[]
    try:
        for width,height in ((80,24),(132,50)):
            # S48c1b: the drone wakes only for an unread body, so each caller
            # fights it before reading the record; "done" is held and applied
            # at creation (checked on the created character below).
            a=await probe.open(width,height,"Cantor",2,True,unread=True)
            b=await probe.open(width,height,"Ghost",1,unread=True)
            for connection,parking,label,archetype,sixteen in ((a,(22,14),"Cantor",2,True),(b,(24,14),"Ghost",1,False)):
                assert probe.game.unread(connection.session.player_id)
                await probe.walk(connection,(21,14))
                await wait(lambda:any(n.owner==connection.avatar.actor.id for n in probe.service.world.actors.values()))
                await connection.caller.write(b"\t")
                started=time.monotonic()
                async with asyncio.timeout(35):
                    while probe.game.players[connection.session.player_id].progress.get("wake_combat")!="done":
                        await connection.caller.write(b"f");await asyncio.sleep(.2)
                probe.report(f"PASS private training {width}x{height}: {time.monotonic()-started:.1f}s, nonlethal, real Tab/F")
                await probe.create(connection,width,height,label,archetype,sixteen)
                assert probe.game.players[connection.session.player_id].progress.get("wake_combat")=="done"
                assert not any(n.owner==connection.avatar.actor.id and n.behaviour.get("training")
                               for n in probe.service.world.actors.values())
                await probe.walk(connection,parking)
            # Bind Steady and Jam through the real server-driven menu.
            # S16's real implant gate applies. This combat-only probe lends
            # the prerequisite; surgery and acquisition belong to S16/S25.
            cantor = probe.game.players[a.session.player_id]
            throat_serial = probe.combat.next_serial()+1
            probe.commerce.serial = throat_serial
            throat = make_item(f"{cantor.origin}:item:{throat_serial}",
                probe.game.content.items["imp_res_throat"],cantor.id,
                probe.service.clock.now_utc().isoformat())
            probe.commerce.items[throat.id] = throat
            cantor.implants["spine"] = throat.id
            probe.service.core.progression.sync_actor(cantor)
            probe.report(f"FIXTURE S10 {width}x{height}: installed Chapel Throat loan for Jam; no surgery claim")
            actor=a.avatar.actor
            await a.caller.write(b"v");await wait(lambda:a.session.id in probe.combat.menus)
            await wait(lambda:"ABILITIES" in a.caller.screen.screen_text())
            await wait(lambda:a.session.ack_revision==a.session.view_revision)
            await a.caller.write(b"1");await wait(lambda:probe.game.players[a.session.player_id].progress.get("quick_abilities",{}).get("1")=="hymn_steady")
            for index in range(5):
                await a.caller.write(b"\x1b[B");await wait(lambda:probe.combat.menus[a.session.id]==index+1)
            await wait(lambda:a.session.ack_revision==a.session.view_revision)
            await a.caller.write(b"2");await wait(lambda:probe.game.players[a.session.player_id].progress["quick_abilities"].get("2")=="dis_jam")
            await a.caller.write(b"\x1b");await wait(lambda:a.session.id not in probe.combat.menus)
            await wait(lambda:"Wake Hall" in a.caller.screen.screen_text().splitlines()[0])
            await wait(lambda:a.session.ack_revision==a.session.view_revision)
            actor.shock=60;actor.cooldowns["last_hit"]=probe.service.clock.now_tick()
            await a.caller.write(b"1");await wait(lambda:actor.cooldowns.get("ability:hymn_steady",0)>probe.service.clock.now_tick())
            assert actor.shock<=40
            # A quiet alley keeps this focused duel separate from S11's
            # integrated Warden/heat scenario. The real population stays live.
            for connection,tile in ((a,(25,25)),(b,(27,25))):
                await probe.travel(connection,"vatside-clinics");await probe.walk(connection,tile)
            for connection in (a,b): probe.fixture(connection)
            for connection,other in ((a,b),(b,a)):
                await probe.target(connection,other.avatar.actor.id)
                await wait(lambda:"TARGET" in connection.caller.screen.screen_text())
                await connection.caller.write(b"f")
            await asyncio.sleep(2.2)
            await a.caller.write(b"2")
            await wait(lambda:any(e.get("weapon_multiplier")==1.5 for e in b.avatar.actor.effects))
            # #290: the duel keeps a ledger, so a failed check names the flag it missed.
            jam=True;duel=DuelLedger(("A","B"),a.caller.hit_borders);started=time.monotonic()
            async with asyncio.timeout(100):
                while all(c.avatar.actor.stance!="down" for c in (a,b)):
                    for connection in (a,b): await connection.caller.write(b"f")
                    duel.sample(time.monotonic()-started,(fighter(a.avatar.actor),fighter(b.avatar.actor)),a.caller.hit_borders)
                    await asyncio.sleep(.2)
            loser=next(c for c in (a,b) if c.avatar.actor.stance=="down")
            duel_seconds=round(time.monotonic()-started,1)
            borders_after_duel=a.caller.hit_borders
            duel_summary=duel.summary(duel_seconds,"A" if loser is a else "B")
            shock_seen,both_hurt=duel.shock_seen,duel.both_hurt
            probe.report(f"DUEL {width}x{height}: {json.dumps(duel_summary,sort_keys=True)}")
            assert not duel.missed(),duel.failure(f"{width}x{height}",duel_seconds,duel_summary["loser"])
            winner=b if loser is a else a
            player=probe.game.players[loser.session.player_id]
            await wait(lambda:loser.avatar.actor.stance=="dead",7)
            await wait(lambda:"SABLIER DECANT" in loser.caller.screen.screen_text())
            assert player.chits_hand==900 and player.chits_bank==500 and player.xp==1696
            cid,cache=next((cid,cache) for cid,cache in probe.commerce.caches.items() if cache.get("victim")==player.id)
            assert all(probe.commerce.items[i].template!="arm_wake_coverall" for i in cache["items"])
            # Adjacent move into the loser's former tile; E opens the cache.
            await probe.walk(winner,tuple(cache["tile"]))
            await winner.caller.write(b"e");await wait(lambda:winner.session.id in probe.commerce.menus)
            await wait(lambda:probe.game.sim.overlays.get(winner.session.id,(None,{}))[0]=="menu")
            await wait(lambda:winner.session.ack_revision==winner.session.view_revision)
            screen=probe.commerce.menus[winner.session.id]
            rows=probe.commerce.body(winner.session,screen)["rows"]
            iid=next(r["id"] for r in rows if probe.commerce.items[r["id"]].template=="con_kestrel_ration")
            for index in range(next(i for i,r in enumerate(rows) if r["id"]==iid)):
                await winner.caller.write(b"\x1b[B");await wait(lambda:probe.commerce.menus[winner.session.id].cursor==index+1)
            await wait(lambda:winner.session.ack_revision==winner.session.view_revision)
            await winner.caller.write(b"\r");await wait(lambda:iid not in probe.commerce.caches[cid]["items"])
            await winner.caller.write(b"\x1b");await wait(lambda:winner.session.id not in probe.commerce.menus)
            # Clinic Row's Wardens pursue a Marked caller. Leave immediately
            # after looting, while the loser recovers; do not idle in the alley.
            # Another winner death must fail, never be absorbed as recovery.
            assert winner.avatar.actor.stance=="normal"
            evacuation=time.monotonic()
            await s10_tram_evacuation(probe, winner)
            assert winner.avatar.actor.stance=="normal"
            probe.report(f"PASS winner evacuation {width}x{height}: {time.monotonic()-evacuation:.1f}s, no additional death")
            await wait(lambda:loser.avatar.actor.stance=="normal",25)
            assert loser.avatar.zone=="vatside-wake-hall" and loser.avatar.actor.health==loser.avatar.actor.health_max
            assert any(probe.commerce.items[i].bound for i in player.inventory)
            for connection,tile in ((winner,(5,3)),(loser,(7,3))):
                if connection.avatar.zone=="vatside-wake-hall": await probe.travel(connection,"vatside-clinics")
                if connection.avatar.zone!="core-plaza": await probe.travel(connection,"core-plaza")
                await probe.walk(connection,tile)
            before=b.avatar.actor.health
            # A may be the Marked winner. Tab can still be locked to a
            # Warden pursuing A. Select the other player with Shift-Tab.
            await probe.target(a,b.avatar.actor.id,everyone=True)
            await a.caller.write(b"f");await asyncio.sleep(.3)
            assert b.avatar.actor.health==before
            assert any("Protected" in row["text"] for row in a.session.log_ring)
            # both_hurt and shock_seen were checked when the duel ended (#290).
            assert a.caller.hit_border_seen,border_failure(f"{width}x{height}",duel.borders_before,
                borders_after_duel-duel.borders_before,a.caller.hit_borders-borders_after_duel,duel_summary)
            saved=next(p for p in (await storage_reader.committed_state(probe.service))["players"] if p["id"]==player.id)
            assert saved["chits_hand"]==900 and saved["chits_bank"]==500
            probe.report(f"PASS combat {width}x{height}: both HP fall, shock slow, Jam, down/dead/decant, clone charge 100, loot, loan kit, plaza safety, 16-colour border")
            await probe.leave(a,f"combat-cantor-{width}x{height}");await probe.leave(b,f"combat-ghost-{width}x{height}")
            results.append({"size":[width,height],"combat_seconds":duel_seconds,"both_hurt":both_hurt,
                "shock_slow":shock_seen,"jam":jam,"clone_charge":100,"bank":500,"cache_loot":True,"safe_refusal":True,"hit_flash_16":True})
        assert not probe.errors,probe.errors
        (probe.root/"result.json").write_text(json.dumps({"passed":True,"transport":"NetBBS Telnet native stdio",
            "warden_position_fixture": {"zone": "vatside-clinics", "spawn": [70,23],
                "waypoints": [[70,23],[74,23],[74,26],[70,26]]},
            "scenario_funding":True,"grade_fixture":5,"shock_fixture":75,"teleports":False,"human_playtest":False,"runs":results},indent=2),encoding="utf-8")
    finally: await probe.close()


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--door-python",type=Path,required=True)
    parser.add_argument("--show",action="store_true")
    args=parser.parse_args()
    asyncio.run(accept(args.root,args.door_python,args.show))
