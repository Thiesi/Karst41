"""S44: the Row's truce rules, natively (NetBBS Telnet to registered native stdio).

One renderer per run (legacy default door views, or the opt-in
presentation), each colour tier in turn. Real keys throughout: travel,
targeting, firing, walking, the Halo's door, talk pages and the Ask.

Declared fixtures (technical lead's ruling on #214):
- **The bar is shipped.** Since #318 (Row 1a) the Row is the demo's map,
  byte-identical to tests/npcs/fixtures/issue187-row-demo.map (the #187
  diagnosis map), so Upstairs' walls are the live Row's own. Until #318
  they were copied onto main's open Row as a geometry layer; the script
  now only checks they are there.
- Grade 5 for the player-vs-player rules, as in S38.
- Until the death scene, the keeper's guards hold fire (their weapon
  cooldown is pushed out, including a guard that spawns meanwhile), so the
  pursuit in and out of the bar and the Halo's door can be filmed before
  the player dies, and in the bar scene only the nearest guard pursues: the
  other leaves the world and respawns from its spawner (a guard holding
  fire stands still while it sees you, so two inside can box the doorway).
  Routing, sight and the 20 s give-up are untouched. Fire is released for
  the death.
- The bar scene starts from fixed tiles (#263): the caller walks to the
  street south of the bar, and the pursuer is placed south of the doorway,
  hunting the caller. A breach north of the bar otherwise loses the guard
  at the corner before the caller is seen behind the doorway.
- For the price-target step only, the targeted regular holds still (#225):
  a wanderer can leave the target slot before the warning is filmed, and
  the first-target notice comes once per session. Likewise the enforcers
  hold still while the Ask page is open: a step out of reach closes the
  page before the answer is filmed, and E can open a second guard beside
  the one walked to. The regulars also hold still for the E press only,
  and a page that opens on anyone but an enforcer is closed and the press
  retried (#247): E reaches the nearest talker, which can be a regular.
"""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import traceback
from typing import Any

from acceptance_place import clear as clear_tile
from accept_s10_netbbs import Connection, NativeProbe, wait
from acceptance_settle import settled as settle
from acceptance_text import paragraph
from acceptance_hall import crossed_quietly
from accept_p4_netbbs import navigate
from karst41 import truce_text
from karst41.content.formats import parse_map
from karst41.layout import compute
from karst41.server.world.actors import Actor
from tests.presentation.snapshots import snapshot

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT/'tests/npcs/fixtures/issue187-row-demo.map'
BAR = (6, 4, 20, 8)  # Upstairs, walls included: x0, y0, x1, y1.
# Behind the doorway, seen from the street (SEEN); out of that line (INSIDE).
SEEN, INSIDE, DOORWAY = (13, 6), (8, 6), {(13, 8), (14, 8)}
# The bar scene's fixed start (#263): the caller on the street south of the
# bar, the pursuer south of the doorway, so its line runs through it to SEEN.
STAGE, PURSUER_AT = (10, 11), (16, 12)
ROW, HALO = 'sodium-row', 'sodium-tin-halo'
SETTLED = 'Sable considers it settled.'


def inject_bar(probe: NativeProbe) -> list[list[int]]:
    """#318: Upstairs' walls are shipped; check them against the #187 fixture.

    Returns the fixture walls copied, now always none."""
    content = probe.service.world.content
    chars = {tile.char: tile.id for tile in content.tiles.values()}
    grid, problems = parse_map(FIXTURE.read_text(encoding='utf-8'), 'S44 bar fixture', chars)
    assert not problems, problems
    zone = probe.service.world.zones[ROW]
    x0, y0, x1, y1 = BAR
    assert all(zone.template.tile_at((x, y)) == grid[y][x] for y in range(y0, y1+1)
               for x in range(x0, x1+1)), "the shipped Row's Upstairs differs from the #187 fixture"
    assert all(zone.passable(tile) for tile in DOORWAY | {INSIDE, SEEN, STAGE, PURSUER_AT})
    return []


def in_bar(actor: Actor) -> bool:
    return 7 <= actor.x <= 18 and 5 <= actor.y <= 7


async def enter_row(probe: NativeProbe, caller: Connection) -> None:
    # S48c1b: a character crosses the drone's ring and nothing happens.
    await crossed_quietly(probe.service, caller.session.player_id, probe.walk(caller, (21, 14)))
    for destination in ('vatside-clinics', 'core-plaza', ROW):
        await probe.travel(caller, destination)


# #338: every walk timeout, with who stood near its destination. Written to
# s44-walk-timeouts.json on a failure and kept in the results.
WALK_TIMEOUTS: list[dict[str, Any]] = []
NEAR = 8  # Chebyshev radius around the destination for that record.


async def walk_keeping_clear(probe: Any, caller: Connection, me: Actor, destination: tuple[int, int],
                             tiles: dict[tuple[int, int], tuple[int, int]], moved: list[str]) -> None:
    """#338: the probe's walk waits while anyone holds its destination, and
    on a live Row a wanderer, resident or guard there timed it out. Until the
    caller stands on `destination`, every half second, anyone else on one of
    `tiles` (tile -> aside offset) is moved to the free tile nearest
    tile + aside through World.free_tile and World.enter, their own entry
    rules. The walk itself is unchanged; everyone moved goes into `moved`."""
    world = probe.service.world

    async def keep_clear() -> None:
        while me.position != destination:
            for tile, aside in tiles.items():
                moved.extend(clear_tile(world, ROW, tile, keep=(me,), aside=aside))
            await asyncio.sleep(.5)
    keeper = asyncio.create_task(keep_clear())
    try:
        try:
            await probe.walk(caller, destination)
        except AssertionError as timeout:
            zone = world.zones[ROW]
            record = {'destination': list(destination), 'caller': list(me.position), 'nearby': [
                {'id': a.id, 'template': a.behaviour.get('template'), 'position': list(a.position)}
                for a in sorted(zone.actors.values(), key=lambda a: a.id) if a is not me
                and max(abs(a.x-destination[0]), abs(a.y-destination[1])) <= NEAR]}
            WALK_TIMEOUTS.append(record)
            raise AssertionError((*timeout.args, record)) from timeout
    finally:
        keeper.cancel()
        # A clearing task that died would leave only a walk timeout; surface its cause.
        if keeper.done() and not keeper.cancelled() and keeper.exception() is not None:
            raise keeper.exception()


async def accept(root: Path, door_python: Path, width: int, height: int, modern: bool, show: bool) -> None:
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    assert not subprocess.check_output(['git', 'status', '--porcelain'], text=True).strip()
    root.mkdir(parents=True, exist_ok=False)
    renderer = 'present' if modern else 'legacy'
    probe = NativeProbe(root, door_python, show, door_environment={
        'DOOR_KARST41_PRESENTATION': '1' if modern else '0'}, show_all_tiers=True)
    await probe.start()
    rows: list[dict[str, Any]] = []
    layout = compute(width, height)
    try:
        core = probe.service.core
        walls = inject_bar(probe)
        zone = probe.service.world.zones[ROW]
        moved_aside: dict[str, dict[str, list[Any]]] = {}  # #338: per tier and walk, everyone moved aside.
        for tier in ('16', '256', 'truecolor'):
            walked = len(probe.moved_aside)  # #371: the probe walk's own entries for this tier.
            kwargs = {'archetype': 3, 'sixteen': tier == '16', 'truecolor': tier == 'truecolor'}
            caller = await probe.open(width, height, 'Row'+tier, **kwargs)
            assert caller.session.caps['tier'] == tier, caller.session.caps
            player = probe.game.players[caller.session.player_id]
            player.grade = 5
            probe.game.queue('save', player.bbs_user_id, player, immediate=True)
            me = caller.avatar.actor

            def screen() -> str:
                return caller.caller.screen.screen_text()

            async def delivered(who: Connection = caller) -> None:
                await settle(who.session, who.caller)  # Acknowledged and the last frame whole (#255).

            async def save(who: Connection, scenario: str, facts: dict[str, Any]) -> None:
                label = f's44-{scenario}-{width}x{height}-{tier}-{renderer}'
                await settle(who.session, who.caller)  # #255: acknowledged and the last frame whole.
                probe.save(who, label)
                (root/(label+'.json')).write_text(json.dumps(snapshot(who.caller.screen),
                    ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
                rows.append({'capture': label, 'scenario': scenario, 'size': [width, height], 'tier': tier,
                             'renderer': renderer, **facts,
                             'sha256': {suffix: sha256((root/(label+suffix)).read_bytes()).hexdigest()
                                        for suffix in ('.ans', '.txt', '.json')}})

            # 1. The price on arrival, then beside the first truce warning.
            await enter_row(probe, caller)
            arrival = truce_text.arrival('Sable')
            await wait(lambda: arrival in screen())
            await save(caller, 'price-arrival', {'notice': arrival})
            guards = [a for a in zone.actors.values() if a.behaviour.get('template') == 'npc-sable-enforcer']
            assert guards
            regular = next(a for a in zone.actors.values() if a.behaviour.get('template') == 'npc-sodium-regular')
            await caller.caller.write(b' ')  # The arrival notice has been seen.
            # Declared (#225): the regular holds still for this step. A wanderer
            # can leave the target slot before the warning is filmed, and the
            # first-target notice comes once per session, so re-targeting can't
            # recover it.
            pause = regular.behaviour.get('pause', 0)
            regular.behaviour['pause'] = 1 << 40
            await navigate(probe, caller, regular)
            await probe.target(caller, regular.id)
            at_npc = truce_text.at_npc('Sable')
            try:
                await wait(lambda: 'Truce: Sable answers' in screen() and at_npc in screen())
                await save(caller, 'price-target', {'notice': at_npc, 'warning': 'Truce: Sable answers',
                                              'fixture': 'regular held still (#225)'})
            finally:
                regular.behaviour['pause'] = pause

            # 2. The breach: HUNTED, and the keeper in pursuit on the open Row.
            async def hold_fire() -> None:
                # Declared: every keeper guard holds fire until the death scene,
                # including one that spawns meanwhile and takes up the answer.
                while True:
                    for guard in zone.actors.values():
                        if guard.behaviour.get('template') == 'npc-sable-enforcer':
                            guard.cooldowns['weapon'] = 10**12
                    await asyncio.sleep(.05)
            holding = asyncio.create_task(hold_fire())
            await asyncio.sleep(.1)
            async with asyncio.timeout(40):
                while not any(g.target == me.id for g in guards):
                    await navigate(probe, caller, regular)
                    await probe.target(caller, regular.id)
                    await caller.caller.write(b'f')
                    await asyncio.sleep(.25)
            await wait(lambda: 'Sable is coming for you.' in [ln['text'] for ln in caller.session.log_ring])
            assert core.truce and player.keeper_answer and player.keeper_answer['keeper'] == 'sable'
            await wait(lambda: 'HUNTED' in screen().splitlines()[0])
            await wait(lambda: any(g.behaviour.get('state') == 'hunt' and (g.x-me.x)**2+(g.y-me.y)**2 <= 100
                                   for g in guards), 60)
            await delivered()
            await save(caller, 'hunted-pursuit', {'hunted': True, 'guards': [list(g.position) for g in guards]})

            # 3. Into the bar; a guard follows in. Then out; it follows out.
            # Declared: one pursuer for this scene. Holding fire, a guard that
            # sees you stands still, so two guards inside can box the doorway.
            # The other leaves the world; its spawner brings it back.
            pursuer = min(guards, key=lambda g: ((g.x-me.x)**2+(g.y-me.y)**2, g.id))
            slots = core.npcs.spawners.slots
            held_slots = []
            for guard in guards:
                if guard is not pursuer:
                    # Its spawner slot waits until the death scene, so it
                    # cannot respawn mid-scene and box the doorway.
                    held_slots.append(guard.behaviour['slot'])
                    probe.service.world.leave(guard)
                    slots[guard.behaviour['slot']]['until'] = 10**12
            guards = [pursuer]
            # Declared (#263): the scene starts from fixed street tiles south
            # of the bar. A hunting guard routes only to where it last saw
            # you. After a breach north of the bar, the walk to SEEN rounds
            # the west corner out of its sight: it goes to that corner, sees
            # nothing, gives up after 20 s and walks home, never seeing SEEN.
            # #338: runs 46426887631 and 46429821028 timed out here.
            moved = moved_aside.setdefault(tier, {'stage': [], 'halo_door': []})
            await walk_keeping_clear(probe, caller, me, STAGE, {STAGE: (0, 4)}, moved['stage'])
            await wait(lambda: not any(a is not pursuer and a.position == PURSUER_AT
                                       for a in zone.actors.values()), 30)
            probe.service.world.enter(pursuer, ROW, PURSUER_AT)
            core.npcs.routes.pop(pursuer.id, None)  # Its cached hunt route started elsewhere.
            pursuer.target = me.id
            pursuer.behaviour.update(state='hunt', last_seen=core.clock.now_tick(), last_position=me.position)
            assert (pursuer.position == PURSUER_AT and pursuer.target == me.id
                    and pursuer.behaviour['state'] == 'hunt'
                    and pursuer.cooldowns.get('weapon', 0) > core.clock.now_tick()), \
                ('pursuer fixture', pursuer.position, pursuer.target, pursuer.behaviour.get('state'),
                 pursuer.cooldowns.get('weapon'))
            # The #187 shape: be seen behind the doorway, then step out of
            # its sight line, so the guard routes in to where it saw you.
            await probe.walk(caller, SEEN)
            await wait(lambda: any(g.target == me.id and tuple(g.behaviour.get('last_position', ())) == SEEN
                                   and core.combat.visible(g, me) for g in guards), 60)
            await probe.walk(caller, INSIDE)
            await wait(lambda: any(in_bar(g) and g.target == me.id for g in guards), 60)
            await delivered()
            follower = next(g for g in guards if in_bar(g))
            await save(caller, 'bar-pursuit-in', {'fixture_walls': len(walls), 'guard': list(follower.position),
                                            'fixture': f'pursuer placed at {list(PURSUER_AT)}, south of the doorway, '
                                                       f'after the caller walks to {list(STAGE)} (#263)',
                                            'player': list(me.position)})
            trail = [follower.position]

            async def record() -> None:
                # Sample the guard's every step (the server ticks at 10 Hz)
                # while the player walks out, not only after the walk.
                while True:
                    if follower.position != trail[-1]:
                        trail.append(follower.position)
                    await asyncio.sleep(.02)
            recorder = asyncio.create_task(record())
            try:
                await probe.walk(caller, (40, 12))
                await wait(lambda: follower.y >= 9 and follower.target == me.id, 60)
            finally:
                recorder.cancel()
            assert DOORWAY & set(trail), trail
            await delivered()
            await save(caller, 'bar-pursuit-out', {'guard_trail': [list(t) for t in trail], 'player': list(me.position)})

            # 4. The Halo's door refuses, with the minutes.
            door = next(ex for ex in zone.template.meta.exits if ex.target_zone == HALO)
            # #338: the door has one approach, (89,12), at the end of a
            # three-wide corridor (x 82-89, y 11-13). With the doorstep pair
            # at (85,11) and (87,13), one more body at (86,12) closed every
            # 4-way path (runs 46436919672, d5a8a8af 132x50 modern); #340
            # moves them to (86,11) and (87,11). The door and the corridor's
            # middle row stay kept clear, leaving the posts alone, because
            # hunting guards still follow the caller in; anyone moved goes to
            # the free tile nearest (80,9), north of the corridor mouth.
            lane = [door.tile] + [(x, door.tile[1]) for x in range(82, door.tile[0])]
            await walk_keeping_clear(probe, caller, me, door.tile,
                                     {tile: (80-tile[0], 9-tile[1]) for tile in lane}, moved['halo_door'])
            await delivered()

            def door_focused() -> bool:
                view = probe.game.sim.views[caller.session.id].previous or {}
                return ((view.get('body', {}).get('focus') or {}).get('id') == door.id
                        and not any(abs(o.spec.tile[0]-me.x) <= 1 and abs(o.spec.tile[1]-me.y) <= 1
                                    and o.spec.id in core.commerce.caches for o in zone.objects.values()))
            await wait(door_focused)
            await caller.caller.write(b'e')
            refusal = 'Sable\'s still asking about you. Try me in'
            await wait(lambda: any(refusal in ln['text'] for ln in caller.session.log_ring))
            assert me.zone == ROW
            await wait(lambda: refusal in screen())
            line = next(ln['text'] for ln in caller.session.log_ring if refusal in ln['text'])
            await save(caller, 'halo-refused', {'line': line})

            # 5. Death settles the debt. Fire is released, and the player goes
            # back within sight of the guards' posts (a guard that lost sight
            # 20 s ago has given up, as canon says). Not beside the Halo's
            # door or a post: the death's loot cache would take a later E.
            # Walk there first: a death mid-walk would time the walk out.
            await probe.walk(caller, (52, 14))
            holding.cancel()
            for key in held_slots:
                slots[key]['until'] = 0  # The held guard may respawn now.
            guards = [a for a in zone.actors.values() if a.behaviour.get('template') == 'npc-sable-enforcer']
            for guard in guards:
                guard.cooldowns['weapon'] = 0  # Fire released.
            await wait(lambda: me.stance in ('down', 'dead'), 120)
            await wait(lambda: me.stance == 'normal' and SETTLED in [ln['text'] for ln in caller.session.log_ring], 90)
            assert player.keeper_answer is None
            await wait(lambda: SETTLED in screen())
            log = [ln['text'] for ln in caller.session.log_ring]
            vat = max(i for i, text in enumerate(log) if text.startswith('You wake in the vat.'))
            assert log[vat+1] == SETTLED, log[vat:vat+2]
            await delivered()
            await save(caller, 'settled', {'line': SETTLED, 'zone': me.zone})
            await probe.leave(caller, f's44-left-a-{width}x{height}-{tier}-{renderer}')

            # 6. A fresh character opens an enforcer's page and asks.
            asker = await probe.open(width, height, 'Ask'+tier, **kwargs)
            await enter_row(probe, asker)
            await asker.caller.write(b' ')
            def posted() -> list[Actor]:
                # Guards back at their posts (after a hunt they walk home).
                return sorted((g for g in zone.actors.values()
                               if g.behaviour.get('template') == 'npc-sable-enforcer' and not g.target
                               and g.position == tuple(g.behaviour.get('home', ()))), key=lambda g: g.id)
            await wait(lambda: bool(posted()), 60)
            async with asyncio.timeout(60):
                while asker.session.id not in core.dialogue.menus:
                    guard = posted()[0] if posted() else None
                    if guard is None:
                        await asyncio.sleep(.2)
                        continue
                    spots = [t for t in ((guard.x-1, guard.y), (guard.x+1, guard.y), (guard.x, guard.y-1),
                                         (guard.x, guard.y+1))
                             if zone.passable(t) and not any(a.position == t for a in zone.actors.values())]
                    # #247 (review 6882115489): E breaks nearest-talker ties by
                    # id, so a regular standing beside the spot can win every
                    # press. Prefer a spot no regular touches.
                    clear = [t for t in spots if not any(
                        r.behaviour.get('template') == 'npc-sodium-regular'
                        and max(abs(r.x-t[0]), abs(r.y-t[1])) <= 1 for r in zone.actors.values())]
                    spot = (clear or spots)[0]
                    await probe.walk(asker, spot)
                    await delivered(asker)
                    if max(abs(guard.x-asker.avatar.actor.x), abs(guard.y-asker.avatar.actor.y)) > 1:
                        continue  # It moved on; find it again.
                    # Declared (#225): the guards hold still while the page is
                    # open; a step out of reach closes it before the answer.
                    # All of them: E opens the nearest talker, which can be a
                    # second guard beside the one walked to.
                    held = {g.id: (g, g.cooldowns.get('move', 0)) for g in zone.actors.values()
                            if g.behaviour.get('template') == 'npc-sable-enforcer'}
                    for g, _ in held.values():
                        g.cooldowns['move'] = 10**12
                    # #247: a wandering regular can also be the nearest talker.
                    # Hold the regulars for the press too, and accept only an
                    # enforcer's page; otherwise close it and try again.
                    paused = {r.id: (r, r.behaviour.get('pause', 0)) for r in zone.actors.values()
                              if r.behaviour.get('template') == 'npc-sodium-regular'}
                    for r, _ in paused.values():
                        r.behaviour['pause'] = 1 << 40

                    def release() -> None:
                        for g, move in held.values():
                            g.cooldowns['move'] = move
                    try:
                        await asker.caller.write(b'e')
                        try:
                            await wait(lambda: asker.session.id in core.dialogue.menus, 3)
                        except TimeoutError:
                            release()
                            continue
                        wrong = core.dialogue.menus[asker.session.id].contact.target not in held
                        if wrong:
                            release()  # Another talker answered.
                            await asker.caller.write(b'\x1b')
                            await wait(lambda: asker.session.id not in core.dialogue.menus)
                    finally:
                        # Every path, a timeout or failure included: the regulars
                        # are held for the press only, never left frozen.
                        for r, pause in paused.values():
                            r.behaviour['pause'] = pause
                    if wrong:
                        await asyncio.sleep(1)  # Let the regular wander off, then try again.
                        continue
            await wait(lambda: 'Ask about the peace' in asker.caller.screen.screen_text())
            await delivered(asker)
            await save(asker, 'enforcer-talk', {'label': 'Ask about the peace'})
            await asker.caller.write(b'a')
            shipped = next(line.text for line in core.characters.content.dialogue['row-enforcer'].lines
                           if line.id == 'ask-peace')
            page = compute(width, height).viewport
            await wait(lambda: core.dialogue.menus[asker.session.id].line == shipped)
            await delivered(asker)
            shown = asker.caller.screen.screen_text().splitlines()[page.y:page.bottom]
            assert paragraph(shown, shipped), (shipped, shown)
            await save(asker, 'enforcer-ask', {'question': "What's the arrangement here?", 'answer': shipped,
                                         'fixture': 'enforcers held still while the page is open (#225)',
                                         'talker': core.dialogue.menus[asker.session.id].contact.target
                                         if asker.session.id in core.dialogue.menus else None})
            for g, move in held.values():
                g.cooldowns['move'] = move
            # A guard walking back to its post leaves reach, which closes the
            # page by itself (S42); close it here only if it is still open.
            if asker.session.id in core.dialogue.menus:
                await asker.caller.write(b'\x1b')
                await wait(lambda: asker.session.id not in core.dialogue.menus)
            await probe.leave(asker, f's44-left-b-{width}x{height}-{tier}-{renderer}')
            moved_aside.setdefault(tier, {'stage': [], 'halo_door': []})['walk'] = probe.moved_aside[walked:]
        assert not probe.errors and probe.service.failure is None
        (root/'s44-results.json').write_text(json.dumps({
            'passed': True, 'head': head, 'transport': 'NetBBS Telnet -> registered native stdio',
            'renderer': renderer, 'size': [width, height], 'captures': rows,
            'fixtures': ["bar: Upstairs is shipped since #318 (the Row is the demo map, identical to "
                         'tests/npcs/fixtures/issue187-row-demo.map); no walls copied',
                         'grade 5 for the player-vs-player rules (S38 precedent)',
                         'keeper guards (and any that spawn) hold fire until the death scene; released for the death',
                         'one pursuer in the bar scene: the other guard leaves the world and respawns from its spawner',
                         f'bar scene start: the caller walks to {list(STAGE)} and the pursuer is placed at '
                         f'{list(PURSUER_AT)}, south of the doorway, hunting the caller (#263)',
                         f'until the caller reaches {list(STAGE)}, anyone else standing there is moved to the free '
                         'tile nearest (10,15) through World.free_tile and World.enter (#338); see moved_aside, by tier',
                         'until the caller reaches the Halo door (90,12), anyone else on it or on the corridor\'s '
                         'middle row (82..89,12) is moved to the free tile nearest (80,9), the same way (#338); '
                         'see moved_aside',
                         'anyone standing on a fixed probe.walk destination is moved to the free tile nearest it + (0,4), '
                         'the same way (#371); see moved_aside, by tier, under walk',
                         'price-target: the targeted regular holds still for that step, then wanders again (#225)',
                         'enforcer-ask: the enforcers hold still while the page is open, then are released (#225); the regulars hold still for the E press only, and a page opened on anyone but an enforcer is closed and retried (#247)'],
            'fixture_walls': walls, 'moved_aside': moved_aside, 'walk_timeouts': WALK_TIMEOUTS,
            'presentation_acceptance': False, 'h1_layout_approval': False,
            's25_layout_approval': False}, indent=2)+'\n', encoding='utf-8', newline='\n')
        probe.report(f'S44 PASS {width}x{height}/{renderer}: price, hunted, bar pursuit, Halo, settled, ask')
    except BaseException:
        (root/'failure-trace.txt').write_text(traceback.format_exc(), encoding='utf-8')
        if WALK_TIMEOUTS:
            (root/'s44-walk-timeouts.json').write_text(json.dumps(WALK_TIMEOUTS, indent=2)+'\n',
                                                       encoding='utf-8', newline='\n')
        raise
    finally:
        await probe.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--door-python', type=Path, required=True)
    parser.add_argument('--size', choices=('80x24', '132x50'), required=True)
    parser.add_argument('--presentation', choices=('legacy', 'modern'), required=True)
    parser.add_argument('--show', action='store_true')
    args = parser.parse_args()
    width, height = map(int, args.size.split('x'))
    asyncio.run(accept(args.root.resolve(), args.door_python, width, height,
                       args.presentation == 'modern', args.show))
