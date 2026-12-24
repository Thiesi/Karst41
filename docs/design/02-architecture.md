# Karst 41 — Technical Architecture

How the game runs as a native NetBBS door: one long-lived, authoritative
game service per node and one thin door client per caller, joined by a
versioned local protocol. This document is the contract every slice in
`docs/plan/slices/` builds against. `docs/upstream/` records the platform
requests and their released outcomes. Section 8 defines the supported
integration; the external runner remains an operator-managed alternative.

---

## 1. Constraints from the platform

First verified on 2026-10-22 against released NetBBS v7.33.0, source commit
`f354e898dc2664b13c35a4e2cbbbbfa80d84776d`: its door guide, Developer
Handbook and `src/netbbs/doors/{runtime,profiles,services,outbound,events}.py`.
[Platform catch-up](../plan/01-netbbs-platform.md) links the exact sources,
release history and Karst 41 implementation gaps reported in issue #56.
The S31 supported installation floor is **NetBBS >= 7.45.0** (raised
from 7.31.0 by the owner on 2026-10-30).

Re-verified on 2026-10-30 against released NetBBS v7.45.0 (feature
freeze), source commit `614725882b12749c2e90b40e0d051484d7f0ee47`, for
every change to those files and guides since v7.31.0. `door_api` is
still 5. Profiles, services, the launcher and account validation are
unchanged. The changes inside API 5 are additive door info fields, the
optional `season` event type, a host Enter guard at launch and quarter
block substitution. Karst 41 reads `charset` (§8.4) and draws no
quarter blocks. It does not use `datetime_format`: game time is shown in
the game's own terms. `season` matters only to the deferred opt-in
publication adapter (§8.3). The Enter guard only drops an Enter typed
right after the door picker's choice; it adds no keypress, so scripted
native harnesses send the same input as before. v7.45.0 is NetBBS's
feature-freeze release and is now the floor, so every native CI job pins
it and the fields below are always present on a supported node.

- A door is a **subprocess per caller**, launched with argv, never a shell,
  under the service account. Profile `time_limit` and `cpu_seconds` each
  accept 0-86400; zero removes NetBBS's corresponding ceiling. Defaults
  remain 3600 wall seconds and 300 accumulated CPU seconds. Host hard
  limits still apply. A finite CPU ceiling has equal soft/hard limits:
  exhaustion can kill the client without a cleanup signal or warning.
- Caller memory defaults to 256 MiB and is configurable; `RLIMIT_NPROC`
  remains shared by the UID. Caller `stop_grace_seconds` is 1-60, default
  5, distinct from the companion service grace. Reaping is bounded even
  if a descendant holds output open: grace plus about four seconds.
- Karst 41 uses native **stdio**, `encoding: utf-8`. Since v7.14.0 NetBBS
  transcodes output for CP437 callers; UTF-8 inside the subprocess does
  not mean every terminal uses UTF-8. PTY `OPOST|ONLCR` is irrelevant to
  this profile. ANSI colour/cursor addressing remains the game floor.
- `NETBBS_DOOR_INFO` supplies identity/geometry, `color_depth` (including
  `16`), integer `door_api`, boolean `unicode_style`, `transport`, node
  display `timezone`, `node_name`, stable opaque `node_id`, and an optional
  positive `session_limit_seconds`. Absence of the latter means no host
  deadline. Added within API 5 and sent by every supported node:
  `datetime_format` (v7.41.0), `charset` (v7.42.0: `utf-8`, `cp437` or
  `ascii`, the set NetBBS converts door output to) and `quadrants`
  (v7.43.0: whether U+2596-U+259F show; when false NetBBS replaces them
  with half or full blocks). There is no published `node_fingerprint`,
  guest flag or user level. A third-party door receives the shared guest
  account's identity.
- Native stdio resize uses rewritten door info plus opt-in `SIGUSR1`
  (`resize_signal: true`). Custom profile environment uses `DOOR_*`,
  including `DOOR_KARST41_INSTALL_DIR` and an optional
  `DOOR_KARST41_SESSION_LIMIT`; old `KARST41_*` aliases are standalone
  conveniences, not valid custom profile keys.
- The native subprocess receives a minimal environment, not its parent's
  `PYTHONPATH`. Install Karst 41 in the exact interpreter named by the
  profile; changing a development server's import path never updates a
  separately installed client. S22's native harness verifies the isolated
  interpreter's version and Python source digest before accepting proof.
- A profile permits one supervised companion service (§3.1), with its
  own memory limit and no NetBBS CPU-seconds limit. Persistent data stays
  in the operator-owned installation directory. Node backup copies of
  that directory are opt-in, unquiesced and never automatically restored.
- Door presence already names the door, visible only to callers allowed
  to enter it. Optional outbound board/chat/event/standings file drops
  exist, but require the door's minimum play level to be zero (§8.3).

Karst 41 still consists of two programs and a directory. These are
verified platform facts and planned S28-S31 integration contracts, not
claims that the remaining Karst 41 work is already implemented.

## 2. Components

```
NetBBS node process
 ├─ caller session A ── stdio ── karst41.door (client A) ─┐
 ├─ caller session B ── stdio ── karst41.door (client B) ─┤  local socket
 └─ NetBBS door service supervisor ───────────────────────┼─► karst41.server
                                                           │     ├─ simulation (10 Hz)
   SysOp shell ── karst41 admin ──────────────────────────┘     ├─ SQLite world.db (WAL)
                                                                  └─ content (read-only)
```

### 2.1 `karst41.server` (the game service)

- One process per node. `python -m karst41.server --install-dir DIR`.
- Owns the world: content loaded at start, live simulation in memory,
  persistent state in `DIR/world.db`.
- Listens on `DIR/run/karst41.sock` (Unix domain socket; `127.0.0.1`
  TCP with a port file `DIR/run/port` on Windows development hosts only).
- Runs the tick loop, the event engine, persistence, and the admin
  endpoint.
- Restartable at any time: persistence is designed so a crash loses at
  most the last write-behind interval (§6).

### 2.2 `karst41.door` (the caller client)

- One process per caller, launched by NetBBS as a native stdio door:
  executable = the interpreter of the venv Karst 41 is installed in,
  argv = `-m karst41.door`, profile environment
  `DOOR_KARST41_INSTALL_DIR` (standalone: `KARST41_INSTALL_DIR`).
- Reads `NETBBS_DOOR_INFO`, connects to the socket, authenticates (§4),
  then runs two loops: terminal input → protocol commands, protocol
  view models → terminal output.
- Owns everything about the terminal: capability tier, layout, rendering,
  diffing, key decoding, prompts, local menus' cursor state.
- Holds no game state beyond the last view model. If the server
  restarts, the client reconnects with backoff for up to 60 s and
  resumes; if it cannot, it says so and exits 0.

### 2.3 `karst41 admin` (operator CLI)

- `python -m karst41.admin --install-dir DIR <command>` talks to the
  same socket with an operator credential (§4) and runs commands: status,
  who, kick, mute, ban, unban, teleport, refund, give, reports, characters
  allow (raise a user's character cap), event force, event cancel, season
  status, season advance, reload zones, backup, restore check, verify
  (content and database invariants), secrets rotate, chronicle append,
  export leaderboard, export chronicle, stop. Every command is written to
  `logs/audit.log` with operator, command, target, and outcome.
- Never touches `world.db` directly while the server runs; a `--offline`
  mode exists for backup/restore and migrations when the server is down.

### 2.4 The installation directory

```
DIR/
  content/        the shipped content tree (zones, sectors, cores, tables, text, art)
  content.local/  operator overrides (same layout; wins on ID collision; may be empty)
  world.db        SQLite, WAL mode
  world.db.sessions   advisory-lock sidecar (same pattern War Dialer uses)
  run/            socket, karst41.pid, port file (created/removed by server)
  secrets/        door.secret, admin.secret (0600, created on first start)
  logs/           server.log (rotating), audit.log
  backups/        created by `karst41 admin backup`
```

The content tree is copied out of the installed package on first start
(so an operator can read and override it) and re-synced when the package
version changes; `content.local/` is never touched. This bootstrap is
S03's job (the server bootstrap); S05's runner uses the same startup
path, so it exists before the first zone loads.

## 3. Process lifecycle

### 3.1 Primary: released NetBBS door service supervision

S31 ships one primary preset requiring NetBBS >= 7.45.0. Companion
services shipped in v7.3.0; the block is no longer speculative:

```json
{
  "argv": ["-m", "karst41.server", "--install-dir", "{install_dir}"],
  "start": "with_node",
  "stop_grace_seconds": 10,
  "service_memory_mb": 512,
  "health": {"kind": "socket", "path": "{install_dir}/run/karst41.sock"}
}
```

Those five keys are the complete service field set. The program is the
door's `executable_path`, with `argv` after it; `{install_dir}` is the
only substitution. `install_dir` is required and is the working directory.
The narrow environment includes `NETBBS_DOOR_SERVICE=1`. `start` can also
be `on_first_caller`; the primary preset uses `with_node`. Grace is 1-60
seconds; memory is 64-4096 MiB, default 512. There is no service CPU cap.

NetBBS restarts with 1/2/4/.../60-second backoff. Five failures in five
minutes trip the breaker; SysOp Start/Restart clears it. Socket health
probes connect without a game hello; S31 verifies they do not create a
player or hold a session. Admission refuses down/unhealthy services before
launching a caller client. Shutdown stops services concurrently, first,
with SIGTERM then the configured grace and SIGKILL.

### 3.2 Alternative: externally managed service

`karst41 serve` remains a foreground command and the repo ships example
`rc.d` (NetBSD) and `systemd` units in `deploy/`. Remove the `service`
block when choosing this alternative; never run both owners. The door
client, when it cannot connect, tells the caller "The city is dark right
now" and asks the SysOp (in the log) to start the service. The client
**never** spawns the server: doing so from inside NetBBS's reaped process
group would let a caller's exit kill the world. Historical older-node
setups are not a second supported release preset or an excuse to omit the
minimum-version line. This external path also supports local development.

### 3.3 Server start sequence

1. Acquire the exclusive lease on `world.db.sessions`; refuse to start if
   another server holds it.
2. Load and validate content (`content/` then `content.local/`); fail
   loudly on any invariant in `01-entities.md` §5.
3. Start the writer thread (§6.2). It opens `world.db`, runs migrations
   (schema version in `meta`) and returns the startup snapshot; the server
   waits for it before admitting anyone.
4. Rebuild live state: zone instances, relay ownership, core states,
   season pointer, event cooldowns.
5. Create secrets if missing, bind the socket, write pid, start the tick
   loop and the event engine.
6. Log "world open" with content hash and season.

### 3.4 Server stop

`SIGTERM` or `karst41 admin stop`. One 10 s deadline covers steps 1-6:

1. Admissions: stop accepting connections.
2. Shutdown: tell clients `bye {reason: "maintenance"}` and apply the
   sleeper rule to everyone as if they had logged out.
3. Pump: hand the writer every pending save, receipt, report and audit.
4. Settle: apply every in-flight receipt's result on the loop (§6.2).
5. Close: the writer flushes what is still dirty and closes the
   connection on its own thread.
6. Lease: release it, remove `run/` files, exit 0.

Deadline: if the 10 s run out while the writer is still alive (typically
inside an fsync), skip what is left. Log the commands still queued or in
flight, keep the connection and the lease untouched, and exit with code 3.
Code 3 means "a live writer hit the deadline", so a service manager does
not restart it: a restart would only stall again.

Writer lost: if the writer thread has died, skip the drain at once. Log
the commands still queued or in flight, leave the connection and the lease
alone, and exit 1, an ordinary failure a service manager restarts.

In both cases the OS drops the lease with the process, and persistence is
crash-safe: WAL recovery applies at the next start, and nothing
unacknowledged counts as committed.

## 4. Authentication and trust

- Everything runs as the same OS user. The socket is `0600`. Trust is
  the filesystem, exactly as NetBBS's door guide states for native doors.
- The door client presents `hello {proto, door_info, hmac}` where the
  HMAC is over canonical door_info bytes with `secrets/door.secret`:
  UTF-8 JSON, keys sorted, compact separators (`,` and `:`), Unicode
  unescaped, no non-finite numbers or duplicate keys. The hex secret is
  decoded to 32 bytes before HMAC-SHA256. Sign the object as sent,
  before normalizing NetBBS's `user_id` to `bbs_user_id`; conflicting
  identity fields are rejected. This does
  not defend against a hostile process running as the service account (nothing
  can); it defends against a stray process on a multi-user development
  box and against a misconfigured install pointing at the wrong
  directory.
- Identity is `bbs_user_id` from door_info; the handle is display. A
  player record is keyed on `(origin, bbs_user_id)`.
- S31 sets the door registration's `min_play_level` above the actual
  guest account level (normally 1 for a level-0 guest), excluding guests.
  Third-party guests share one ID; do not create persistent
  characters for them, guess from a handle, or read NetBBS's database.
  This is a registration gate, not a `DoorProfile` field (§8.3).
- The admin CLI presents `secrets/admin.secret` the same way and is
  marked `operator` on its session.
- Rate limits from `00-game-design.md` §14 are enforced per session on
  the server.

## 5. Protocol

### 5.1 Framing

Length-prefixed JSON: 4-byte big-endian length, then a UTF-8 JSON object.
Maximum frame 256 KiB. One object per frame. `proto` is an integer; the
server rejects a `hello` with a major it does not speak. Additive fields
are always allowed; removal or meaning change bumps the major.

JSON over msgpack because the frames are small, the link is local, and
readability in tests and logs wins. If profiling in the load-test slice
shows serialisation matters, `ZoneView` deltas may switch to a compact
array form under the same frame type with `enc: "compact"`.

### 5.2 Client → server

| type | fields | notes |
|---|---|---|
| hello | proto, door_info, hmac, client_version, caps {width, height, tier, unicode} | first frame |
| resize | width, height | if the platform ever forwards it |
| key | k (normalised key name), t (client ms) | movement, actions; the server maps keys to intents using the session's keymap so a rebind is a server-owned setting |
| intent | name, args, request_id, expected_revision (for stateful selections) | explicit intents: move, sprint, target, fire, interact, use item, jack, program, chat, emote, menu open/close/select, contract accept, market action, crew action, settings |
| line | prompt id, text | answer to a line prompt |
| ack | rev | last view revision rendered (flow control) |
| ping | t | |
| bye | reason | |

`key` exists so the client can stay dumb and fast for movement and fire;
`intent` exists for everything with arguments. Both are accepted for the
same actions. Menu navigation is three intents: `menu_cursor` (delta or
absolute row), `menu_select` (row id plus action key), `menu_close`.

Frame types prefixed `admin.` are reserved for operator sessions
(`admin.status`, `admin.who`, `admin.stop` from S03/S05; later slices
add more) and `peer.*` for a future federation bridge; a caller session
that sends either is disconnected.

S04 uses the shipped keymap spellings `pgup`, `pgdn` and their `shift-`
forms. Cancelling a line prompt sends `intent {name: "prompt_cancel",
args: {id}}`, never an empty line submission. Delta add/replace/remove
operations use JSON pointers against the last `{kind, body}` view; an
invalid patch or base mismatch requests `intent {name: "resync", args:
{}}` without partially changing the displayed view. The client reports
the first spoken line it couldn't show whole with `intent {name:
"log_missed", args: {}}`, at most once per connection (S48c3b): a speech
entry that arrived on this connection and is cut as the newest entry, or
that is no longer the newest and has never been drawn whole (one hidden
by 2.5's stop rule before it ever showed counts). Replayed
history on attach never counts. The server decides what, if anything, to
show (today only the opening's Ctrl-P read-back hint, in the Wake Hall)
and ignores the intent silently otherwise. The server holds the limit
too: it honours the first `log_missed` per connection and drops the rest,
and the hint's once-only state lives on the character, server-side.

S03 wire spellings: `line.id` identifies the prompt, `caps.tier` is
`"16"`, `"256"` or `"truecolor"`, and `caps.unicode` is `true`.
Terminal dimensions are integers, at least 80×24 and at most 1000×1000.
Timestamps `t` are nonnegative integer client milliseconds. `rev` and
`base` are nonnegative integers; an ack beyond the last sent revision
is ignored. `request_id` and `expected_revision` are required for
stateful selections, optional for ordinary movement. Both directions
reject duplicate object keys and non-finite JSON numbers.

`admin.status`, `admin.who` and `admin.stop` have no required payload.
Their result is a private `view` of kind `text`; the body's `lines`
contains the JSON result. Every accepted operator command is audited.
An operator hello never replaces a caller with the same user ID.

Bye reasons are strings, not a closed enum: `maintenance` for a service
stop, `timeout` for an idle hello, `slow_consumer` for queue overflow,
`banned`, `auth`, `protocol`, `forbidden`, `replaced` and `logout`.
A stalled authenticated writer is closed without attempting another
frame on that writer. Clients must handle unknown reasons as a generic
disconnect rather than assuming that every disconnect is an auth error.

### 5.3 Server → client

| type | fields | notes |
|---|---|---|
| welcome | proto, server_version, player (summary), keymap, palette, motd | |
| view | rev, kind (zone, lattice, menu, wake, dead, text), body | full snapshot |
| delta | rev, base, ops[] | JSON-patch-like ops on the last view; the client falls back to requesting a full view if base does not match |
| log | lines[] {channel, text, role, at, id?}, replay? | opaque line IDs suppress replay duplicates |
| prompt | id, kind (key, line), label, max_len | |
| toast | text, role, seconds, kind?, price?, logged? | transient banner |
| bye | reason, text | |
| pong | t | |

After the strict `welcome`/`bye` handshake, the door drops unknown server
frame types and emits one diagnostic per type per launch through its
standard-library logger at INFO level. The door installs no terminal log
handler. Known wrong-direction frames and invalid known frames remain
protocol errors. The service's reads, the shared validator and `encode`
remain strict. JSON syntax, duplicate-key and finite-number checks, the
256 KiB bound and protocol-major rejection are unchanged.

For an unknown full-view kind, the door retains its last screen and
rendered revision. It does not acknowledge the discarded revision or
request resync. It ignores subsequent deltas until a known full view
arrives; that view restores ordinary delta handling. A valid delta that
introduces an unknown kind also suspends updates without partially
changing the screen. Local repaint or other messages can still acknowledge
the last rendered revision. This avoids reconnect loops and resync storms;
the server's ordinary acknowledgement lag may cause further full views.

This makes additive mismatches survivable, not supported. Door and service
upgrades remain lockstep. S41 must reach operators in an earlier upgrade
than P11's first additional server frame; shipping them together would not
protect a door still older than S41. See the
[operator upgrade note](../ops/protocol-upgrades.md).

The server sends at most one `view` or `delta` per session per tick, and
only when something the session can see changed. It coalesces if the
client is more than 3 revisions behind (`ack`), sending a fresh `view`
instead of stacking deltas. This keeps a slow Telnet link from filling
its pipe.

S09 keeps 500 authorized log lines per session and transfers that ring
once to a reconnect within the 60-second grace period. Reconnect and
view resync replay the last 50 lines with their original opaque IDs and
`replay: true`. Clients keep a 500-line ring and ignore repeated IDs.
History is not persisted across service restarts. Chat strips terminal
commands and controls, normalizes NFC, and caps each transmitted text at
200 display columns with a UTF-8 byte budget for the 64 KiB frame limit.

Social state stays in the pure core. Player reports leave through an
outbox: the I/O layer commits the reports row and database audit row in
one transaction, appends `logs/audit.log`, then acknowledges `Reported.`.
A failed write never reports success. Ignore and sitrep privacy live in
player settings; ignore keys are stable BBS identity IDs, not handles.
S20 supplies faction membership and S22 installs crew routing membership.

### 5.4 View models

`ZoneView.body`:

```
viewport: {x, y, w, h}            zone-tile rectangle the client should draw
tiles: [[legend index, ...], ...] visible now; -1 unseen, -2 remembered
remembered: [[legend index, ...], ...] last known terrain; -1 unknown
legend: [{id, glyph, role}]      tile types in stable ID order
actors: [{id, x, y, glyph, role, name?, stance, hp?}]
objects: [{id, x, y, kind, state, glyph}]
me: {name, handle, faction, grade, hp, hp_max, sta, sta_max, shock, chits, marked_until, heat_until, zone, zone_name, safety, clock, cooldowns{}, effects[]}
target: {id, name, faction, hp_pct, range, cover, relation} | null
nearby: [{id, name, role, relation}]
crew: [{id, name, zone, hp_pct, jacked}]
event: {name, remaining} | null
hint: text                         one-line contextual key help
```

Presentation fields (P0, plan `03-presentation-integration.md`; each is
built by the slice named, and every one is additive, so older clients
ignore it):

```
legend[]: {..., glyph_modern?}       modern-tier glyph, terminal UI §1 (P4; selected by V2)
actors[]: {..., class, jacked?}      presented class, see 5.5.4 (P4)
objects[]: {..., role}               role by kind, not `text`/`muted` (P4)
me: {..., district, pvp}             district id; whether PvP can reach you here (P4)
me: {..., truce?, truce_text?}       public keeper short name and peace text (S38)
me: {..., hunted?}                   a truce keeper still answers you, any zone (S44)
me: {..., danger_release?}           stamp on the clock of log `at`: danger/combat lines with `at` at or before it
                                     lose terminal UI 2.5 protection; monotonic per caller; the client keeps
                                     the highest seen per connection and ignores absence (S48c2)
charted: [[legend index | -1 | -3, ...], ...]  public layout without sight, see 5.5.5 (P6)
outs: [[x, y], ...]                  exit cells flagged `out` that this view already discloses in `tiles` as
                                     visible now or remembered: drawn `»` (terminal UI 2.2). Never a withheld
                                     cell, never a charted-only cell (5.5.5's ground-only cells keep hiding
                                     their class), never a hidden exit. The tile and its interaction are
                                     unchanged (S48c3c)
looks: {theme, regions[], signs[], marks[], glints[], names{}}  place layer, masked, see 5.5.4 (P6)
place: {places[{name, rect, at, text, view?}], here}   named places and the fixed camera (V3)
scene: {lights[], pieces[]}          set dressing for the picture, masked (V3)
focus: {id, label, verb, short?} | null  what E does now, see 5.5.2 (P3)
jack_focus: {id, label, verb} | null what J does now (Ctrl-O in vi), see 5.5.2 (P3)
```

`looks.names` labels tile ids for HERE. A look's `ambient` lines are
not sent in the view; they reach the caller as `ambient` log lines
(5.5.3). The view carries the synthesised `charted` grid; the zone's
`charted` flag and `public` region stay on the server.
In `charted`, `-1` is outside the disclosed public layout and `-3` means
ground only. The same `-3` covers every withheld object, interaction or
hazard tile; it never identifies which kind was withheld. The client
draws the dimmed theme or region ground and stable grain there, without
rule glyphs, signs, floor marks or glints. Visible terrain and genuine
memory take precedence. The legacy renderer ignores this additive grid.

`LogLine` gains `kind`, for speech `speaker` and `speaker_role`, and for
authored script lines `script` (5.5.3). `LatticeView` cells gain `owner` and `tier` for cores (a private
core reads `private`), the sector gains `theme`, links gain `label`, and
black ICE is marked from the caller's survey state, never from the
template (P4).

P4 retains `glyph` and object `legacy_role` for the current renderer.
`actors[].glyph_id` names the actor's own shape even while `jacked`;
the drone registry id is `actor-drone` (`τ`). The current renderer still
uses its historical drone fallback and jacked glyph; the later renderer
selects these shapes and semantic object roles. No rule reads either
presentation field. A sector's optional `theme` id falls back to its
district until authored sector themes land. Link `label` joins the
already disclosed endpoint labels. A core cell's owner is `private`
for a private core; a relay core uses committed live ownership.

`remembered` matches the viewport and contains only terrain previously
seen by this player. The renderer uses it when `tiles` contains `-2`;
hidden actors and current object state never enter either memory grid.
The viewport clips to the zone's extent and at most 4096 cells, bounding
snapshots for unusually large terminals. Usual layout dimensions and
four-tile scrolling are unchanged. Camera changes send a full snapshot;
other updates use the JSON-pointer operations in section 5.3.

**Local experiment only, pending adoption.** A welcome may also carry
a bounded public dictionary of terminal pictures. Content validation
and a matching client decode and check the artwork independently.
Images contain no actor state, commands, file names or private data.
The street view supplies public fixed materials and signs separately
from currently visible actors and controls. The illustrated view may
cut to a new camera position with a terminal diff. A protocol resync
still forces a repaint. Ink references with a `!:` prefix have one
key and two base64 digits per colour. Keep both the 256 KiB frame
limit and the 512 KiB cap on expanded picture rows. On the sign
circuit a server-issued choice selects a plate. Publish the words
on sign faces in direct sight only, after the interlock commits.
Far directions keep the name in quieter ink. Neither the message
nor the ink change goes into memory.

The local packer can try a second zlib window (9 bits, 512 bytes)
on scans larger than that window. Send just the shorter stream.
Build this once per loaded world. The door retains the exact same
decoder, per-drawing checks, expansion bounds and frame limit.

Keep the practice strip in the provisional Wake's existing lessons
record. The owner alone receives `street.grip` during the live lesson,
`street.range_copy` at the pistol return sign and `band.grip` at
naming. These are the same optional string, up to twelve H or M marks
in order (game design §4). A paper copy offers no target or shot.
Send no odds, rolls or other identity. An older record with only the
fired flag has no strip. Retain the existing write for each fired shot.

A recollection may supply `fill_blank`. It carries one printable
ASCII letter and an offset into the first line of static lettering.
It needs a blank at that offset on both cuts. Draw it on the final
buffer only. Keep the public sign and cached picture unchanged.
The sign circuit can replace the entire view, letter included.

A caller's abilities menu may carry a `song` with that page's
public score and verse, the caller's own quick keys, access,
reach and timing. No cast targets, inventory IDs, positions or
other callers' states. The singer hears the opening line on cast
and its answer on completion. Another player may hear the answer
on actually receiving a hymn's benefit. Use only a recipient's
own change or new timed effect, with no identity, direction or
report to the singer.

The paid reader's contract view can carry `ink` on a private writing
page. It includes their name, heading, note paragraphs, saved line
index (or null) and a public portrait key only on the saved line.
The cursor remains independent. Discard the extra composition if
the picture or the complete text and actions cannot fit together.
The server still checks the current row, payment and completion.

An inscription can carry an `address` comprising a zone ID and
one public directory sign there. Use the caller's visited network
and, for a familiar sign, their own memory of its tile. A validated
G on the saved line sets a session bookmark. Rebuild the directions
at every crossing. A private `lesson.visit` marks reaching that
final sign, even if nobody is there. The server may put the reader
first using `street.recognise` only by public name in the intersection
of current nearby entries and directly visible people. No search of
the actor registry, private identity, follow or remote interaction.
A successful save uses the same transient confirmation as payment.
Keep failures and protected notices on their ordinary schedule.

A private signed `order` on a one-job Q page can repeat the worker's
own name, whether the job is shared, the count of steps, the labels
of past steps and the last of those steps' common receipt line. No
future text, individual attribution, other caller's wage, target
locations from the instance or private speech. In a crew this is a
crew report, even when printed beside a personal wage of zero. The
existing order, duration, page break, signature, reply and claim checks
still apply. For both solo and crew jobs use the actual delivery check
before saying whether a copy is in hand.

The private inventory row or current signed delivery can carry a
`study`. Check custody, the binding to the job for Q and the selected
item for I. Send three pairs of verbs and descriptions, the item and
reader names and just one caption. Select the caption from the
reader's saved conversation. The accompanying strip uses the public
picture grammar as plain rows, 40 columns by 78 scanlines, up to 24
inks and 12 labels. The only substitution allowed is the reader's own
name. Keep it out of the welcome. The street objective can suggest
the first gesture to the person carrying the item.

H turns the thing over locally. Arrows turn it both ways. Enter
follows the caption and finally puts it away. Do not send menu keys
through the picture or write its page back into a server revision.
Close it on a change of object, loss of custody or a server prompt.
Nothing has been opened, given away or learnt by looking. Talking
in person uses the usual private, committed reply.

The crew panel may supply a guard's own reading, on foot and in
direct sight of the guarded body. It is absent for a private or
inaccessible crewmate or another instance of the Silt. A guard
reading never uses the beacon or substitutes for a signed step.

In flight, an optional list of fellow passengers is assembled at
publication under game §5.6. No persisted roster. No invented NPCs.
A service may name three unlabelled strips of passing scenery. A
percentage within each leg comes from the ride deadline. The door
shows that view inside the clear window cells of the carriage.
No view advances map discovery. See [adoption](../experiment/adoption.md).

S07 adds `me.grade`, `chits`, `lease_days`, `legal_at`, `xp` and
`discharge_xp`. Since 2026-11-12 `discharge_xp` carries the grade 5
Signatory XP target (game design §3.4); the field keeps its name. Lease
days and that XP target are separate visible fields; personhood does not
remove grade-based protection.
On the experimental branch a Ghost also gets `me.stealth_key`,
the label of their bound key. This is a private control, absent
for other archetypes. The stance on the caller's own actor still
drives the display. No second flag, sight query or indication
of who could see them.
`WakeView.body` is `{kind: "menu" | "text", body, stage, hint}`. The nested
body uses the existing menu/text renderer and input contract. Art remains
the S33 extension. A name prompt shows its BBS-derived default; an empty
submission accepts that default on the server.

`LatticeView.body`: `cells` (positions and edges in view), `presences`,
`me` (integrity, trace, rig slots with cooldowns), `room` (data, controls,
ice with integrity), `hint`.

S15 control rows include `state` and `reset_in`; entrance cells include
`offline`. `lat.flip {control}` starts a three-second interruptible
procedure. Its completion rechecks room, content revision, permission
and the selected work-order layout. Hardware uses a content-first menu
and a chosen Cut power action followed by the final Y keystroke. Closing
that menu changes no power state. The door renders the dimmed `[C?]`
marker from server state. Private manifests expose only unsecured stored
units; resident core logs paginate through authoritative menu cursors.


S13 adds `sector`, `layout_size`, explicit `edges`, cell access/labels and
uplink markers. Hidden cells and their edges are omitted until found.
`edge_glyphs` carries the registry's CP437 `[horizontal, vertical]` pair
for `open`, `gated` and `hidden` links. The door uses these presentation
values; topology and access rules are unchanged.
The new door requires this field. During this upgrade, hold new door
launches, drain existing callers, update the package and restart the
service before reopening the door. Do not run a new door against a
still-running older service; content remains server-only (S02).
`me` includes body HP, hit serial, movement ticks and bounded escape
progress; `body_safety` stays visible. The body remains a physical actor,
while its session subscribes to a sector. Social menus preserve this
subscription and resume the Lattice view on close. Optional three-frame
`transition {direction, frame}` decoration does not delay mechanics.
Ordinary sector updates use the same revisioned delta path as zone views;
kind/sector changes, overlay return and resync start with a full snapshot.
Operators use `admin.lattice.who` (no payload) or the audited debugging
`admin.lattice.reveal {player, sector, cell}`; callers cannot send either.

Local experiment, §3 of the terminal design. For a switch under
load in a cutaway, the reader operating it receives one optional
integer, `room.cutaway.charge_ticks`. This is the total duration
of that reader's flip. Use `me.cast.ticks` for the time left.
The switch state and picture still follow the last committed
effect. Other readers receive no timing about this operation.

`MenuView.body`: `title, kind, columns[], rows[] (cells + id), cursor,
actions[] (key, label), page, pages, detail (text for the selected
row)`. Cursor movement is an `intent` so the server can keep the menu's
state authoritative and the client stateless; the client renders the
cursor at the row the server says.

`TextView.body`: `title, lines[], page, pages` for found texts, the
Chronicle, help.

### 5.5 Presentation contracts

These hold for every view kind. They keep the presentation a pure
function of what the caller is entitled to know, and keep rules out of
presentation data.

#### 5.5.1 One layout geometry

One pure module computes the screen layout from terminal size and
layout tier: named rectangles for header, viewport, side panel, log,
hint, text area and overlay. The door's layout, the server's camera and
every server-side wrap or page width (Wake briefing, City Map pages,
contract panels, encounter and private-core text, menu page size) import
it. Nothing else derives a width from the terminal size. Client and
server ship in one package, so this needs no protocol field. A test
asserts that no server module computes layout outside it.

#### 5.5.2 Interaction focus

Each subsystem that consumes E exposes a pure query beside its `input`
handler: what E would do for this session now, as a target id, label
and verb, or nothing. The server composes the queries in the same order
as E dispatch, and both the dispatch and `ZoneView.focus` use the
composed result, so the hint line can never name something E would not
do. A test asserts that the predicted handler is the dispatched handler
over every interactable tile of the fixture world and the shipped hubs,
in physical and jacked states. Changing the order is a rule change,
made only by explicit decision.

Focus names a hidden exit only while the caller stands on its tile
(D-T4), where Interact already uses it. It never names one from an
adjacent tile, and never anything outside the caller's sight.

`jack_focus` uses the same composition and disclosure rules, including
the current keymap. Both fields are also present in a published
`LatticeView`: E inspects the current room or cell, or uses its uplink;
J returns to the street. Their presence does not change either action.

A query distinguishes passing input onward from consuming it without a
world target. Menus, prompts and disabled states can consume a key while
publishing null focus. Disclosure masks the selected target; it never
substitutes a lower-priority visible target. Actor labels use the same
per-caller name disclosure as the rest of the view. Queries never open
menus, discover cells, grant loans, queue writes or emit messages.

In the local experiment, game §5.6 gives the public sign you
just chose a vote between eligible street actions. It names no
actor and confers no permission. A `self_service` entry pairs a
public sign with the named counter at that tile. A staffed shop
without one still leads with its keeper. A terminal's fallback query and
handler can offer an authored `desk` (market or bounties). A named
public terminal without a contract handler can host that service.
The market rechecks access at dispatch. Service inputs continue
through the existing revision, request and payment checks.

A ticket counter can also offer one private reading. Its
`dialogue` names a terminal with no faction, shop or public
stitches. Reserve L on its live departure board. The name fits
18 cells. Check the current gate row and menu terms, then
recheck the visible counter, range, access and signed character.
Use ordinary conversation, memory and close-up rules. E still
opens departures and Enter still requests a walk. A targeted
talk input cannot stand in for L.

The public staff sheet is another local directory. Its post numbers
and directions are independent of who is in the room. Due flags
use the same platform clock as the patrol, including a held car.
A changed duty can invalidate an old Enter. It never moves the
cursor. Selection asks to walk to a fixed address. In the street
`recognise` can only pick out an entry already in the caller's
`nearby` list **and** the direct-sight `street.people` set.
Use the caller's own exchanges or the post they just walked to.
No actor lookup when constructing the sheet.

A personal dialogue reply (game §13.4) can take one place per
session in the existing player queue. Capture the page, revision,
offer and caller identity. Revalidate on resumption. Never queue
a proposed copy of progress or bet on the success of the earlier
write. Public stitches retain their immediate transaction fence.

The local experiment also holds one key for up to one second
(game §13.4) in that bounded queue. Only a personal dialogue or
discovery write names the character whose record is pending,
even after the outbox drains. The key must be another caller's.
Allow a first contact, a direct jack key at a fixed terminal or
the handover of one bound story item. The last case must match
the original target, item, stage and attempt at dispatch.
Require the same session, actor, stance, position and hit count.
A different input cancels. Re-resolve the whole key against the
current world including competing services. No deferred trade,
channel, mobile jack or bypass of the ordinary admission checks.

The composed decision supplies the selected handler's target. Earlier
handlers still run in order, including existing modifier synchronisation
and forced exits before they pass input onward. The hint uses the
existing hint rectangle, naming E first and J when both have targets.
Its wording requires the P3 presentation review; it adds no HERE panel.
An unnamed target still owns its input, but its internal id is never a
display label. A focus may add an optional `short`, an authored form for
side-panel rows that cannot fit `label` (a salvage node's `Hull (3 left)`);
the hint row keeps `label`, and clients that do not know `short` ignore it. Active channel progress owns the hint row. For focus
hints, the client fits whole key-help groups after the E/J context,
with the objective and current cost ahead of context (terminal UI 11).
It shortens each label to its last whole word before any trailing
parenthetical (two that would read the same stay whole), then drops J and E
in that order, before shortening objective target text. `Next:`, its
verb and current cost remain. Help is first among remaining groups when
it fits. The existing terminal cell-width and clipping helpers apply.
The lesson-hint row (S48c2) follows the same rule.

#### 5.5.3 Log kinds

Every log line passes through one emit entry point that requires a
`kind`: `place`, `ambient`, `speech`, `danger`, `combat`, `system`,
`reward` or `notice`. Speech carries `speaker` and `speaker_role`.
A line emitted by an authored script (S48c2's opening runner and its
successors) carries `script`, the line's ID. The client never merges such
a line with another (terminal UI 2.5). Nothing about it is drawn.
Operator and service notices (crew restarts, maintenance) use `notice`,
not the world log. P4 delivers notices on the existing toast surface;
they do not enter the world ring or reconnect replay. `speaker` is the
displayed speaker name, and `speaker_role` is its presented class for
this recipient, never a hidden faction. Reconnect queues historical replay
before character attachment can emit a new first-entry line, so that
line is delivered once and after older history.

**Local experiment.** A reply can have both a world line and a
transient banner. Send the line and banner together in that order.
Only on that banner set the optional boolean `logged`. It tells an
updated door to use the matching history entry it just received.
Keep both frames, the ordinary replay policy and the confirmation
timer. No notice about a price or the service uses this flag.
Ambient lines come from one emitter with a
per-caller rate budget and their own random stream derived per zone
instance; they never draw from the zone's simulation RNG. Ambient lines
are suppressed in combat and travel, and the client never lets ambient
lines push a `danger` or `combat` line out of view within ten seconds.

#### 5.5.4 Disclosure

The door draws only from view fields, and the server builds view fields
only from what this caller may know. For presentation that means:

- **Ground.** A tile is known when it is visible now, remembered, or
  charted (5.5.5). Looks, scene pieces, lights, signs and marks are sent
  only on known tiles. A piece partly on known ground is clipped to its
  known tiles, except kinds that are only meaningful whole (rings,
  halos, signs), which are sent only when all their tiles are known.
  A two-cell inlay follows the same disclosure as its entire mark.
  In the local experiment the public lamps belong to the margins.
  A zone can also have its own illustrated observations. Supply only
  the chosen `street.sheet` in the view, separate from the welcome.
  Choose by seat and the caller's own exchanges. The door can keep
  the last composed drawing. Add personal lettering at draw time.
  A seat may suggest an existing person via `street.recognise` only
  when the ID is already in both nearby and the direct street view.
- **People and live state** (actors, object state, hazards) still need
  sight. Charted ground never reveals them.
- **Figures** in pictures are drawn only from `actors` in the same
  view, and any allegiance mark on a figure comes from the actor's
  presented class.
  In the local experiment a meeting at two adjacent public stops
  can send a single paired foreground image with both current IDs.
  Both profiles must be in direct sight at their respective stops.
  Omit it during a personal moment or a closer scene. The door
  requires both figures in the viewport before sharing a slot.
  Fall back to the separate figures if they cannot fit together.
  At most four frames divide the twelve seconds of a glance. Each
  is an unlettered cutout of at most 28 by 22 scanlines and 18 by
  10 in the small drawing with at most 24 inks. Send just the
  current pose in the view, outside the shared picture book. One
  short line can differ for someone with a committed reply to
  one of the people in the picture.
- **Presented class.** `actors[].class` is what the caller sees:
  `caller`, `civilian`, `warden`, `security`, `service`, `hostile` or
  `drone`. For NPCs it comes from the template's `presents` (entities
  1.8), which a disguised NPC sets to its cover (the plainclothes
  Warden presents `civilian`); without it, the class is derived from
  faction and behaviour. A template that sets `presents` also requires
  a validated `cover_name` (entities 1.8), used for displayed names and
  speech until reveal. The view sends a name, colour and figure
  consistent with the presented class, never the true faction of a
  disguised NPC (D-T8), with one exception: once a disguised NPC acts
  against a caller (attacks, arrests or hunts them; fleeing from them
  is not acting against them), that caller's views show its true class
  for as long as that NPC instance exists.
  The reveal is per caller: other callers keep seeing the cover until
  it acts against them. The server keeps the reveal with the NPC
  instance, not in content.
  A covered template must have an uncovered counterpart spawned in the
  same zone with matching name, class, colour role, behaviour kinds,
  anchoring, interactions, dialogue binding and loot (entities 1.8). The content
  validator checks the complete counterpart, not separate partial matches.
  TARGET uses the class label and neutral NPC role for an unaffiliated
  NPC, consistent with its cover counterpart. The `Freelance` label
  remains the unaffiliated caller's label. Disguised NPC dialogue titles
  use the same per-caller displayed name, including after reveal.
- **The fixed camera.** A place's authored viewpoint stands inside the
  public-ground region (5.5.5), never on a hidden exit, in a private
  interior or in an instanced zone. The validator checks this. The
  server sends it only when its tile is known to the caller; otherwise
  the door chooses a viewpoint from tiles in the view.
- **Quilt (experiment).** A visible stitch board can carry the three
  aggregate counts from game §13.4 in `street.stitches`. Withhold the
  counts unless the corresponding object appears in this view and a
  local observation selects the cloth. Never send anyone else's reply
  record, name, or order of arrival with the counts.
- **City Map.** Only districts and zones the caller has visited are
  named. In the city experiment the caller can carry one destination
  from that map. The server rebuilds its way through visited public
  stops. On a quiet street it can lend the address slot to the next
  posted exit (`lesson.trip`). This discloses no live lock, occupancy,
  private address or position of an actor. It consumes no lesson.
- **Client memory.** The door may keep what views have sent this caller
  in this zone (for example to cache pictures), and nothing else. It
  discards it on a zone change.

#### 5.5.5 Charted public ground (D1)

A zone flagged `charted` in its zone data (entities 1.1) shows its
public layout on arrival, without sight. `charted` and `public` are zone
data, not look data, because they change what callers are shown and
what walks may use. The public-ground region is the zone's `public`
rectangles plus the rectangle of every pocket flagged `charted`. The
validator rejects a region that breaks the rules below; it is never
trimmed to fit. The server synthesises the `charted` grid per view from
that region; it never writes the caller's memory, so nothing charted
becomes remembered.

Withheld public tiles use the uniform ground-only marker in 5.4 rather
than leaving holes in the layout. It comes from static template data,
never a live object's state or a dynamic hazard. No hidden-exit tile is
disclosed, and ground-only cells disclose neither their tile class nor
whether they are passable.

A non-hidden door, gate, shutter, apartment-door or requirement-exit
face may be public if a cardinal neighbour is reachable by the flood
fill below. Its cell carries only ground-only `-3`, even when its map
tile is plain floor. Admitting the face never extends that flood fill
through it or admits an adjacent barrier. Hidden-exit and private
exclusions still apply to the face.

The validator rejects a `public` region that:

- contains a hidden exit or a passable tile next to one;
- contains a passable tile that cannot be reached from the zone's
  unrestricted exits and spawn points without crossing a hidden exit,
  an exit with a requirement (pass, key, faction) or a lockable door,
  so no corridor behind a hidden exit and no room behind a gate is
  ever charted; the adjacent barrier face alone is allowed as above;
- overlaps a private interior (apartments, owner-door rooms);
- belongs to an instanced zone.

The fixed camera and Auto's walks read the same region. Flagging a zone
`charted` or changing its `public` region moves the mechanics
fingerprint for that zone only, and each such move is approved in the
PR that makes it.

#### 5.5.6 Rules never read presentation

Simulation, sight, movement, combat and NPC code never read looks,
scenes, themes, places or the presented class. Where a rule or a
disclosure depends on something a look also shows, it reads a field in
the zone data, and the validator checks that the look agrees: lit
pockets (game design 5.2) are flagged `lit`, which the validator
accepts only on a zone whose safety is `pocket` or on a pocket region,
and charted ground
`charted` with its `public` region (5.5.5), on the zone or pocket,
never inferred from a look. The mechanics fingerprint (P1) covers zone
data, including those fields, and never looks: a look-only change
leaves it unchanged.

## 6. Simulation and persistence

### 6.1 Tick loop

- 10 Hz. Each tick: drain session inputs (bounded), advance every
  **active** zone instance and sector (one with at least one presence or
  a pending timer), run NPC behaviours in active zones, resolve combat
  and program actions whose cast timers expired, apply hazards, advance
  event timers, then publish views.
- Zones with no players and no pending timers are **dormant** and cost
  nothing. Spawner and relay timers wake them lazily (compute elapsed
  time on wake, like War Dialer's lazy clocks) so the world moves while
  nobody is watching without simulating everything constantly.
- Determinism: each zone instance has its own seeded RNG; tests can run
  a zone forward with scripted inputs and assert outcomes.
- In the I/O loop the next real tick is an absolute boundary on
  the service's monotonic clock. Wait for the writer for at most
  half a tick or until that boundary, whichever comes first. If
  the work already used the interval, yield to other tasks before
  checking the clock again. Advance at most once per observed
  tick. During a writer pause use the tick observed on that poll
  so a stopped simulation cannot make the loop spin. The pure
  step and a manual clock need no scheduling logic.

Geometry admission checks retain actor entry permissions, including
private-room boundaries. Housing supplies each occupant's public
doorstep as the escape origin, because the existing apartment action
lets that occupant leave without opening the physical private door.
The actual occupied tile must still be passable, and no layout may
introduce a hazard into its safe room. A tenant at home must not freeze
unrelated public controls, nor make a private floor a public bypass.
`entry_policy(None, tile)` identifies public ground every actor may
enter; actor-specific permission may additionally admit private floors.
A geometry proposal floods that public component once, then checks only
actors whose escape origin is outside it. Housing indexes its static
room tiles directly; lease and visitor permissions remain live checks.
Fallback Interact preserves an interactive physical prop underfoot
before considering an adjacent public network terminal. Passive light,
camera and salvage field markers do not intercept the fallback. Explicit `J` still jacks in. This
keeps Shaft Foot's season-console status usable beside its telemetry.
Housing resolves a dedicated public doorstep to its door before adjacent
props, while respecting a prop underfoot. Dropping a delivery key beside
the doorstep must not divert entry into the private core-log menu.
An exit on the caller's own tile resolves ahead of an adjacent talker's
dialogue, vendor's trade or salvage node's harvest, in
the same composed resolver that focus and dispatch share. An exit on an
adjacent tile is not promoted. Only the selected route may consume a
selected E or J. Physical dialogue choices are identified by their
`dialogue` kind, including those delivered by the composite `contracts`
route. Contract actions, boards and empty open-screen markers are never
jumped. A commerce choice or salvage node underfoot also keeps its precedence. Only E
promotes the exit; explicit targeted talk and J retain their order.
For E, combat's `rescue` choice can pass physical dialogue with an
actor. Combat checks crew, distance, hostility and the live deadline
for both focus and dispatch. A vat cannot claim this priority. Open
screens, explicit talk and contract mission actions retain their order.
On the experimental branch, E at a table deliberately chosen from
the public directory can pass an adjacent physical conversation
to reach the table. Both the selected point and the actual seat
must resolve to the same personal observation with a touch action.
This applies only to fallback touch, after checks for physical
objects, and only until the caller chooses again or moves.
Every other pair keeps the route order.
A salvage node's harvest query returns `{id, label, verb: "harvest"}`,
the label built from the node's live grade item name and units after
`Salvage.sync` (`Hull salvage (3 left)`). A node with no units returns
nothing and passes E onward, so it neither takes E nor shows focus.

Admission/reconnect preserves a valid saved position. If an expired
opening makes it invalid, `World.free_tile` searches the public spawn's
reachable component and chooses the nearest free, non-hazardous tile.
Every candidate respects actor entry permissions. The fallback cannot
select an isolated room or an unauthorized apartment behind a wall.

### 6.2 Persistence

The character subsystem loads pure snapshots at boot and returns a write
outbox. Only the I/O layer executes it through storage. Creation commits
the player, item grants, identity state and instance serial in one
transaction; only its successful receipt attaches the body and exposes
rewards. Failure returns the card screen for an explicit retry. Deletion
commits removal of the player and owned items while retaining identity
history before the Wake restarts. A failed proposal cannot fall through
into a later periodic flush.

Safe/pocket logout removes the body and flushes immediately. Elsewhere a
sleeper stays for 60 seconds; reconnect reclaims that same body. Its UTC
offline timestamp reconciles remaining sleeper time at restart before
input. Expiry follows authored zone links to the nearest safe/pocket zone;
the Wake Hall is the fallback while the city graph is incomplete. S10
supplies combat flags and clone-debt consequences; S07 has no combat.

- SQLite in WAL mode with a single writer thread. It owns the one live
  connection: it creates it (migrations and seeds included), runs every
  read and write on it, and closes it. No SQLite call runs on the event
  loop. The loop freezes each write as an immutable command carrying its
  originating tick, and the writer runs commands in one bounded FIFO, in
  submission order. Live entities are marked dirty on the loop; the
  writer flushes dirty players every 5 s, world state every 30 s, and
  immediately on: death, trade, market action, item transfer, relay
  change, contract state change, season change, logout, evidence
  publication, work-order allocation, contribution, ballot, settlement
  and event-plan commitment.
- Settlement barrier: a receipt's commit does not end its turn. Its result
  is applied on the loop (callbacks, deferred work, refreshed saves), and
  only then is any later save, receipt or flush submitted. Dirty state
  for the receipt's records is re-frozen from the settled live state, so
  an older snapshot never overwrites a durable reward.
- Reads: the startup snapshot comes from the writer before admission.
  Later lookups (bans, season) read a loop-side cache, refreshed by the
  writer every 30 s; a committed change updates it on the loop before it
  is acknowledged.
- A commit whose result never reaches the loop has an unknown outcome. It
  is never reported as rolled back and never retried automatically.
- If the writer falls far behind, the simulation pauses until it catches
  up; inputs and views keep flowing.
- Every flush is one transaction. A crash loses at most 5 s of position
  and health. Rewarded actions and their receipts are committed before
  success is acknowledged or broadcast; ordinary dirty-state flushes
  cannot make that guarantee on their own.
- Backups: `karst41 admin backup` uses SQLite's online backup API into
  `backups/<timestamp>/world.db` plus a manifest with content hash and
  schema version, the pattern War Dialer established.
  NetBBS's optional directory copy neither quiesces the service nor
  guarantees matching database/WAL generations. S28 must keep a completed
  consistent snapshot and verify restore with the service stopped and
  the exclusive lease held. A node backup reporting success is not proof
  that its copied live game directory is recoverable.
- Migrations: numbered Python modules under `karst41/server/storage/migrations`,
  applied in a transaction at start; refuse to open a newer schema.

### 6.3 Content loading

- Content is data files (`01-entities.md` §1). A validator runs every
  invariant at load and as a test over the shipped tree.
- `content.local/` overrides by ID. `karst41 admin reload zones`
  hot-swaps zones with no players in them; everything else requires a
  restart.

## 7. Client rendering and input

Detailed in `03-terminal-ui.md`. Architectural points:

- The client keeps a **cell buffer** (glyph, fg, bg, attrs per terminal
  cell), renders each view model into it, and emits only the cells that
  changed since the last frame, with cursor-movement minimisation. Full
  redraw on tier change and on a client-side `Ctrl-L`. A whole `view`
  frame is diffed against the screen as it stands, like a delta (P5),
  and colour codes send only what changed.
- Eye-level pictures (street and scene views) are painted in slices on
  the door's event loop, between keys and frames, from a per-caller
  cache keyed by position, heading and the known ground the picture was
  painted from, so newly known ground repaints. Input never waits for a picture;
  the newest position wins and intermediate pictures are dropped.
- Display width of every glyph is measured with the same East Asian
  width rules NetBBS uses; the client never assumes one column per code
  point. Names from the BBS may contain anything.
- Key decoding handles CSI/SS3 arrows, function keys, `Esc` timeouts,
  bracketed paste (discarded), and mouse reports (discarded, and mouse
  reporting is never enabled).
- The client sends `key` for movement and fire immediately on decode;
  everything else goes through intents. Local typing for a line prompt
  is echoed locally and sent on Enter.
- The client is a pure function of (view models, log, prompts, caps). It
  is testable headless with a fake terminal that records the cell buffer.

## 8. NetBBS integration

Local acceptance must use an installed current client, as deployment does.
Run the profile interpreter with `-I` to check its installed Karst 41
version before launching a node. The native harness writes
`native-client.json` and refuses a version or source mismatch. Retain that
receipt with the terminal transcripts; a source server paired with an old
protocol-compatible client is a compatibility test, not current-client
rendering acceptance. This enforces S31's existing minimal-environment
contract without weakening the NetBBS profile.

### 8.1 Registration

Native stdio door, `max_sessions` raised to the node's player cap (16
by default), `multinode_certified: true`, `encoding: utf-8`,
`resize_signal: true`, `install_dir: <DIR>`, `memory_mb: 128`, caller
`stop_grace_seconds: 5`, and the service block in §3.1. The long-session
primary policy explicitly sets `time_limit: 0` and `cpu_seconds: 0`:
no unannounced finite accumulated-CPU cutoff on an unbounded session.
Host hard limits remain, and S29 measures the unchanged 120 CPU-seconds
per hour efficiency target before S31 certifies the preset. An operator
choosing a finite wall cap must size any finite CPU cap from measured
whole-session CPU plus headroom, not mistake it for a per-hour budget.

Custom environment uses `DOOR_KARST41_INSTALL_DIR=<DIR>`; a separate
game session cap is optional. A preset JSON is shipped in `deploy/` for
import on the Compatibility screen. S31 records the registered-only
play level separately, tests Check setup and both service ownership paths,
and publishes the minimum NetBBS version in the install guide.

### 8.2 Wall-time cap

S30 represents the deadline as optional. A positive host
`session_limit_seconds` always bounds the launch. A positive explicit
`DOOR_KARST41_SESSION_LIMIT` (standalone `KARST41_SESSION_LIMIT`)
can shorten it; zero/unset means no additional game cap. Use the minimum
positive bound. If neither exists, omit countdowns and timeout exit;
do not silently insert the current client's 3600-second fallback.
Zero is a profile/override opt-out, not a valid positive host deadline.
With a deadline, toast at five minutes/one minute and leave five seconds
early. A reconnect never resets the host launch clock. The established
body/sleeper and reconnect rules remain authoritative.

### 8.3 Presence

NetBBS already names the door in Who's online, respecting its access
gate. The game's own `sitrep` remains authoritative for world presence.
See [upstream 05](../upstream/05-door-presence-and-outbound.md), not 04.

API 3 supplies board file drops, API 4 adds live chat, and API 5 adds
events/standings. Requests are picked up during a live caller session,
roughly every two seconds. Match receipts by their `request` field,
never a constructed result filename. Optional publication uses committed
semantic facts only; paths, credentials and receipt-file I/O stay in the
client I/O adapter, outside simulation and the game protocol.

**Default policy: no BBS publication.** NetBBS accepts posts, chat and
events only while `min_play_level == 0`; nonzero rejects even previously
allowlisted destinations. That conflicts with safe registered-only play
on the current third-party guest contract. Do not lower the gate, invent
guest identities or bypass NetBBS's audience policy to enable publicity.
S21/S26 expose in-game committed facts/standings independently; S31 may
add an opt-in adapter only after a guest-safe, audience-compatible host
contract exists. That enhancement does not block the release or S17.
The [catch-up plan](../plan/01-netbbs-platform.md) preserves the exact
event/standings/receipt requirements for that future optional work.

### 8.4 Platform API and terminal admission

`door_api` is a single integer, independent of Karst 41's protocol
major. Historical missing fields mean legacy API 2; API 3 shipped with
v7.3.0, 4 with v7.12.0, 5 with v7.31.0. S31 supports API 5 for the
certified release, clearly refusing older/missing, malformed (including
boolean) and newer unknown versions before world entry. Ignore unknown
additive fields within a supported version and permit optional fields
to be absent, with one exception: `charset`, which every supported node
sends (below). Do not guess unknown-version semantics. A future API bump
requires a bounded compatibility review, not silent acceptance.

S30 honors the boolean `unicode_style`. False means the caller requested
ASCII styling; explain the ANSI graphic requirement and return cleanly
before world entry, inviting selection of Unicode or CP437 in NetBBS.
`unicode_style` is not the terminal's character set: it is true for every
preference except ASCII, including CP437 terminals and a Telnet caller on
Auto whose terminal NetBBS could not detect, who gets ASCII output.
`charset` is authoritative: `ascii` gets the same explanatory return as
`unicode_style: false`. That caller may be an undetected Telnet caller
on Auto rather than one who chose ASCII, so the text never says they
chose it; both cases get the same instruction to select Unicode or
CP437 in NetBBS. The modern glyph tier requires `charset` to be `utf-8`
(terminal UI §1). `charset` is the one required field added within
API 5. Every supported node sends it, so its absence means a NetBBS
older than the 7.45.0 floor: refuse before world entry with a message
that tells the SysOp NetBBS 7.45.0 or later is required, not one that
calls the door info malformed. A present value other than `utf-8`,
`cp437` or `ascii` is malformed door info and refused like a bad
`door_api`. Check in that order: `door_api`, then a missing `charset`
(the floor message), then its value, then the `ascii` return, so a host
below the floor always gets the floor message.
Karst 41 draws no quarter blocks; any future art that does must follow
`quadrants`, or draw half blocks itself.
Do not force a preference change or add an ASCII tier. True permits the
CP437-compatible glyph set, and the modern tier when the first-play check
confirms it (terminal UI §1); absence is unknown and uses the
existing graphic default. S31 tests actual CP437 transcoding as well as
UTF-8, resize and 16-colour output. `node_id` is not a credential or a
Link fingerprint; S32 may not assume the absent `node_fingerprint`.

## 9. Federation readiness (designed, not built)

Decisions that cost nothing now and prevent a rewrite later:

- **Origin.** The server's world has a stable `origin` id created at
  first start (random 128-bit, stored in `meta`). All instance IDs carry
  it. Player identity is `(origin, bbs_user_id)`.
- **Authority.** Every zone, sector, core, relay, and faction state row
  has an `authority` field, currently always the local origin. A future
  bridge assigns remote authorities to remote regions and proxies views.
- **Protocol reservation.** Frame types `peer.*` are reserved. The
  server's session model already distinguishes `caller`, `operator`, and
  (reserved) `peer` roles.
- **No global state without an owner.** Season depth, leaderboards, and
  the Chronicle are per authority; a federated season would be a merge
  rule, not a shared row.
- **Transport-agnostic core.** The simulation never touches sockets;
  sessions are objects with a send queue. A Link-relay transport
  (NetBBS issue #168's real-time relay) would be one more session
  factory.

## 10. Testing strategy

- **Unit**: rules from `00-game-design.md` as pure functions (to-hit,
  damage, trace, standing deltas, rent, clone debt) with the numbers
  asserted from the design doc.
- **Content**: the validator over the shipped tree; every zone loads;
  every core's controls resolve; every asset referenced exists; the
  relations matrix matches the documented asymmetries.
- **Simulation**: a headless server driven by a test harness that
  creates sessions, injects intents, and steps ticks deterministically.
  Multi-session scenarios (two players see each other, combat between
  two sessions, relay capture with a runner and a holder, cut-power
  during a run).
- **Client**: the renderer over a fake terminal at 80×24, 132×50, and a
  wide-character handle; key decoder tables.
- **Protocol**: golden frames; version rejection; delta/ack coalescing.
- **Load**: a bot client (`karst41.bot`) that plays a scripted loop;
  16 bots for an hour keep tick time under 40 ms. Measure actual client
  CPU at both terminal sizes against §11; record configured/inherited
  ceilings and whole-session headroom separately. A CPU limit is not a
  per-hour allowance, and SIGKILL is not graceful logout.
- **Ops**: backup/restore round trip; migration from every shipped
  schema; server restart with players connected.

The test runner is `pytest`; there are no network tests that leave the
machine.

## 11. Performance budget

| Item | Budget |
|---|---|
| Tick (16 players, 6 active zones) | ≤ 40 ms p99 |
| View delta per session per tick | ≤ 2 KiB typical, ≤ 16 KiB worst |
| Client render per frame | ≤ 5 ms at 80×24, excluding picture painting; the 132×50 figure is set from P1's baseline |
| Eye-level picture per step (reference host) | ≤ 100 ms p95, painted in slices (target ≤ 5 ms each) |
| Key wait while a picture paints | ≤ 20 ms (the acceptance figure) |
| Picture bytes while walking | ≤ 64 KiB/s sustained, bursts ≤ 32 KiB; one-off whole pictures (stop, cut) ≤ 128 KiB, at most one a second; provisional until measured over the NetBBS SSH and web transports |
| Picture cache per caller | ≤ 24 MiB, LRU |
| Client CPU per hour of play | ≤ 120 s, pictures included; efficiency target, independent of configurable accumulated CPU ceiling |
| Server RSS (16 players, full content) | ≤ 200 MiB |
| Server start (full content) | ≤ 3 s |

## 12. Observability

- `logs/server.log`: structured lines (JSON per line), rotating, levels.
- `logs/audit.log`: every operator action and every player report.
- `karst41 admin status`: uptime, players, active zones, tick p50/p99,
  persistence lag, event state, season depth.
- No telemetry leaves the machine.

## 13. Security and abuse

- Server-authoritative everything. The client cannot assert state.
- Input validated by type and range before it reaches the simulation.
- Chat and names are sanitised for control characters and width; the
  client renders them through the same width-safe path as everything
  else. ANSI in chat is stripped.
- No filesystem paths, shell commands, or BBS credentials ever cross the
  protocol.
- Bans key on `bbs_user_id`; a banned caller sees a fixed message and the
  door exits 0.

## 14. Packaging

- A single Python package `karst41` with `server`, `door`, `admin`,
  `bot` entry points, `content/` as package data, and `deploy/` templates
  in the sdist.
- Python 3.12+, no runtime dependencies outside the standard library
  (SQLite, asyncio, json). Test dependencies: pytest.
- Installed into its own venv (recommended) or NetBBS's; both work
  because the door profile names the interpreter explicitly.
- Versioning: semantic. The protocol major is independent of the package
  version and is asserted by both ends.

## 15. Operational contracts from the lore

### 15.1 Actions and readable state

A physical terminal's optional `params.cell` names a public cell of
`params.sector`; omission uses that sector's ordinary entry. Content
validation and admission both reject gated, hidden or absent cells.
This permits a local loan terminal beside a mission cabinet without
granting a key, discovering a hidden route or altering district uplinks.
Vesper's parcel latch has one physical objective and a typed linked
control. Its manual release joins `interlock_state` and
`contracts_state` in one write; a committed Lattice flip advances the
same objective. Switching methods before completion consumes no branch
receipt. A combined contract/vendor counter keeps a Trade hotkey so
commissioning a board does not remove its shop.

Contract prerequisites are checked against current authoritative facts
both when proposing and when starting. The card and refusal message
describe unmet requirements in ordinary language. A paid story helper
can assist without re-earning entry standing, while retaining zero
additional reward and no rewritten branch. Future event predicates use
`Contracts.event_active`, bound by S24 to committed event state.
Unavailable dialogue/season context fails closed until its owner binds
it; authoring content does not publish offers.

Permanent program learning uses one pure acquisition rule for contract
rewards, counters and data. It writes `known_programs` and current-season
`program_acquisitions` with the owning reward/payment/source receipt.
The Lattice binds Commerce's current-season provider; it does not infer
a season from the story's age. Acquisition restrictions do not revoke
previously learned programs or turn faction loans into permanent copies.

Add typed intents to the existing protocol, not a command parser:
`journal.open`, `evidence.inspect`, `evidence.publish`,
`work_order.reserve`, `work_order.perform`, `work_order.allocate`,
`lat.survey`, `lat.sample`, `expedition.enter`, `expedition.resume`,
`finale.choose`, and `calibration.set`. Each includes a target ID where
needed. Physical position, permissions, costs, expiry, safety and the
stage's input verb are checked by the server. Text fields are names or
chat, never secret answers. Duplicate request IDs return stored results.

A stale allocation, market purchase or finale selection returns the
current detail view without spending resources or selecting a different
row. The player's chosen hotkey opens the concrete cost/consequence
preview; confirmation is the last action only where irreversible.

The local market experiment binds Y to one server quote. Keep
the character, balance, item and its condition, current bid, other
party where applicable and absolute expiry on the server. Send
only the public name and terms, buyer's own debit and amount
already held. A clock tick changes a named countdown, never the
terms. Recheck when presenting, accepting and starting a queued
transaction. Withdraw Y if the quote lapses. The quote is transient
and never read from a frame.

`ZoneView` and `LatticeView` add `objective` (next action, target, cost,
progress, retry rule), `hazards[]` (scope, warning, active duration,
escape), `service` (state, allocation, expiry) and `escape` (available
route/action). `LatticeView` includes body safety and black-ICE risk. Its optional
`runner_target` names only a selected co-located, same-instance runner,
with server-derived integrity percent and `burn_allowed`; remote crew
markers never become local combat targets.
`MenuView` detail can show a record's observation, source, claim,
publication choices, expiry and expected revision. Required information
has a compact summary; paginated source prose is optional.

The server reveals only authorized journal records, visible geometry
and public forecasts. Opponents' ballots, unchosen names, sealed
publication and hidden core data never appear in a view or generic log.

### 15.2 Atomic effects and restart

The pure simulation returns proposed state deltas, receipts and outbound
messages. The storage layer commits a stateful rewarded action and its
receipt in one transaction; the I/O layer publishes success only after
commit. While commit is pending, the affected action key is reserved.
Failure releases it with a retryable result. Ordinary movement remains
on the dirty-state schedule. Tests inject commit failure before and
after durable write, then resend the same request.

S19 forks its pure contract state before an action. The source joins
`contracts_state` to the same Commerce write as items, participant
patches, identity caps and other source state; its success callback
installs that draft before another queued proposal runs. Storage owns
the meta record and clears an older dirty snapshot after commit. Live
enrollment proposals create no mission actors or rewards; only the
confirmed accepted roster becomes durable. Journals, branch choices,
service effects and their owning reward receipts follow this boundary.
Finalize the source callback before flushing deferred impacts: those
impacts can immediately propose another source write. The next proposal
must see both the retired source and the installed contract draft.
Mission lifts bind their supplied items before inventory stacking and
record the exact instance, stage, attempt and source in
`progress.mission_sources`. Expiry, withdrawal, retry and turn-in retire
obsolete payloads, player/identity source receipts and the source's
availability record together; failed cleanup writes retain all of them.
Acquired journal evidence remains available. Permanent cash, programs
and schematics belong to an explicit contract reward rather than a
temporary mission source. Cleanup runs after the source's own callback,
so it cannot recreate a retired source after the cleanup commits.

S21 commits `relays_state` with affected player/identity rewards and
`interlock_state` through the same source boundary. Explicit claims are
live channels; restart aborts them rather than counting offline capture
time. Successful runner control receipts bind the original named claim.
The ledger retains exact fractional influence, ownership history for
rent, rolling capture reward limits and daily identity payout receipts.
Only committed, attributed captures enter its capture-fact log.
Failed capture proposals retry after one injected-clock second, with one
holder notice per failed claim episode. Ended claims drop the retry marker;
another ready claim can use the writer while the first is cooling down.
Authenticated `admin.relay.list {}` and
`admin.relay.set {relay, faction}` use typed IDs, with `neutral` clearing
ownership. Set acknowledges its committed source write and awards no
capture credit. Callers cannot use either operator frame.

Optional fare choices commit a wallet debit and route-bound
`progress.paid_passes` receipt together. `paid_trip` binds the exact pass
to persisted S08 transit. Both live and offline arrival consume that
pass in the arrival checkpoint; a stop before departure retains it.
An untagged exit retains ordinary S08 travel. `Exit.relay` explicitly
opts a cable or outbound gate into its price/free-route card; content
validation requires the corresponding relay and a public cable fallback.
Silt contract sources are authored as `mission_data` on the contract.
The generated band resolves their sector/band/data binding into its
own visible cells. The source site stays stable across layout seeds;
the verified lift adds the exact mission custody. No client supplies
a generated room address as authority. An inactive chain adds neither
an offer nor a Silt source.
In the Lattice, E inspects the server's current public
cell or normal core room for accepted survey objectives, without an
extra channel or cooldown. Capture the objective attempt and location
before queuing its atomic receipt; later acceptance cannot count an
earlier inspection. Movement discovery remains a separate S16 receipt.
Actual nearby guards from S22's participation window may contribute to
a source action; the contract ledger still filters its frozen roster.
One final action may award ordinary run XP and fixed work-order XP;
compose the latter over the source's player/identity draft in that same
transaction. Work-order allocation and payment never run as a later
notification. An expiring clinic discount invalidates an older confirmed
quote without charging or drawing a surgery roll.

S16 reward and skill-use functions operate on player/identity drafts.
NPC defeat joins XP to the spawn retirement and loot receipt; data-lift
XP joins the source decrement and item transfer. A post-commit callback
may announce a reward but never decides or pays it. Per-identity core
days, PvP windows and relay hold caps commit with the player. Generated
Silt visits and training cannot create discovery or use rewards.
PvP death includes both players and both identity records in that one
receipt: the victim's clone/debt settlement and the winner's reward/cap.
Clear stale write-behind identity records for every committed recipient.
The I/O writer cancels transfers whose player or secondary recipient was
deleted or is being deleted. Character deletion also blocks later ordinary
save snapshots from background actors and old callbacks. A periodic drone
checkpoint cannot recreate the deleted player or its owned items.

One pure `Modifiers` collector composes installed items, substance phases
and optional ability/event layers from the supplied UTC time. Consumers
read effective stats through it, never raw implant maps. Permanent skill
groups remain separate. Surgery, doses, Chrome ejection and detox state
are committed before effects appear. Detox uses an existing clinic
pocket and persisted UTC deadline, including after logout/restart.

S24 binds `core.progression.surge_preview(player) -> str | None` to the
committed public event forecast. An enabled producer returns useful text,
including when no Surge is announced. Before that producer exists, S16
returns `None` and the Tenant's Ear detail pane says its forecast has no
effect yet. The hook grants no event, answer, stat bonus, or authority.

One settlement transaction consumes the season's eligible ballots,
freezes rankings, writes the winning choice or tie, applies one bounded
balance delta, records the Chronicle and installs next-season modifiers.
Personal finale receipts change only that identity's standing/benefits.
A second caller, repeated run or recovery cannot repeat either effect.

Persist committed event plans and seeds before selling their forecasts.
The `meta.events_state` receipt stores scheduler position, cooldowns,
plans, allocations and claimed sources. Plan activation, surplus salvage
and event key caches join one commerce transaction. Publish warnings,
forecasts and active effects only after it commits. End/cancel removes
only event-owned surplus, uncollected caches and geometry layers; it
never removes items already collected or restores an old service map.
Allocations freeze impact footprints, route waypoints and event-only
offer terms before previews. A definition signature detects incompatible
deployment changes; restart commits cancellation and a revision before
applying geometry. No table migration is required for this additive
world-schema-4 metadata. Public Convoy death/checkpoints join contract
facts to the same event receipt. Beacon consumption and its detour
revision also commit together. A failed save publishes neither side.
Expected source failures stay inside the event subsystem. Persist the
failed roll boundary; discard an unpublished candidate. Rebuild a failed
published start from committed state, then atomically cancel it without
retaining a proposed reward claim. The I/O layer drains structured
diagnostics, including failures encountered before the listener opens.
The hot receipt retains live plans, monotonic serials and cooldowns plus
128 recent closed plans. Current transition records remain through their
commit/notification before retirement. Closing a held plan atomically
saves a compact personal outcome; personal reads are separately bounded
at 128. The held menu can display that outcome without loading old
global plans. Long-term Chronicle/publication consumers must retain the
facts they need in their own ledgers, not scan this bounded hot history.
Retire ended-event NPC spawn slots in the same committed source path.
Keep static/active slots and any slot awaiting its death receipt. Retry
retirement after that receipt, including after restart. Snapshot NPC
state immediately before storage so intervening ordinary spawns and
their monotonic serial survive; successful cleanup removes only its
retired keys from live state. Failed saves remove nothing.
At restart, reconcile wall-time expiry before input; resume uptime timers
without catching up an offline backlog. Rebuild expeditions from their
safe checkpoint. Service reservation, allocation, public control expiry,
relay ownership and season/event overlays remain separate fields so
removing one layer cannot undo another. Their composed map must preserve
essential services, outward travel and safe-zone immunity.

Physical route permissions are another committed-source consumer.
`Characters.route_permissions(player)` defaults to an empty immutable
set; S26 binds it to committed story/season state before caller input.
It does not trust client flags or arbitrary saved progress. Physical
membership checks use the character's current faction, independently of
standing. Alternative credentials share the ordinary travel path and
cannot bypass Curfew or control locks. Persisted in-flight journeys
retain their original arrival even if access later closes.

Story settlement rechecks the character's completed-template receipt,
including parallel crew copies accepted before the first payout. A
second completed copy closes with zero reward in a durable transaction;
failed closure retains the old state. Historical paid publication cards
quote their recorded option. Original workers may explicitly resume
generated/story participation without resetting another worker's progress
or changing frozen terms; withdrawals discard prior participation credit.
Work orders retain their separate reservation/withdrawal rules.
Typed permits default to personal custody. An explicit public audience
also supports a fixed story branch's bounded public route record. All
workers in that accepted instance share one expiry; another payout
cannot extend it. Fixed branch consent remains personal at acceptance.

S23 market sources add changed `market_listings`, `market_bids` and
`bounties` rows and their serial allocation to the same commerce receipt
as bank escrow, item ownership, S18 impound and S21 treasury. A sale adds
Kestrel treasury, never influence. Row deltas avoid rewriting all auction
history on each bid. Closed/claimed rows make expiry and death payouts
idempotent after restart. Bounty poster IDs remain in operator audit,
not caller views.

The death hook stages bounty payouts in the existing death receipt and
preserves combat, Marked and victim-cache rules. Retirement releases its
market obligations before the existing character deletion. Failure keeps
the character and escrow; an intermediate crash leaves returned items
in the character inventory for retry.

Market and bounty mutations require `request_id` and
`expected_revision`, current terminal access and the shared per-session
one-action-per-second budget. Optional `terminal` identifies the service
object; `bounty.post.target` is the local character ID. Operator frames
are `admin.market.list`, `admin.market.cancel {listing}`,
`admin.bounty.list` and `admin.bounty.refund {bounty}`. List requests accept
an optional positive `page` (default 1), return at most 100 records and
include `page`, `pages` and `total`. Market list pages include only current
held bids for their selected listings; historical records remain stored.
This bounds protocol frames in long-running worlds. These commands share the
existing operator admission and completion audit. S28 wires the CLI.

Closed listing, bid and bounty records are immutable financial history.
Proposals clone open listings, held bids and active bounties, sharing
terminal history without modifying it. The held-bid lookup is derived
from stored rows, never a second escrow authority. Delta generation skips
identical shared history and persists only changed rows. Any future state
that remains mutable must be copied as live data before mutation.

### 15.3 Delivery boundaries

S02 defines the full closed data schema and validates explicit bundle
manifests. A fixture bundle may omit city content; an activated release
bundle may not have unresolved references. S19 delivers contract stages,
receipts, evidence and work orders; S24 supplies scheduled event overlays;
S25 authors all remaining ordinary city maps; S27 supplies dialogue and
records. S26 activates and validates the complete Season 1 bundle and its
solo/crew finale. Seasons 2 and 3 remain design specifications until their
own complete bundles and acceptance runs exist.

From S08, `m1-zone-preview` is the active ten-zone hub bundle. Its name
is retained for installed overrides. Future S25 connections are visible
construction objects without dangling exit targets. Faction lean remains
lore until S20 supplies faction records. Map services remain anchors until
their consuming slices land. This is the M1 development world, not the
complete city release.

The ordinary service starts S07 persistent characters and the Wake.
`serve --spawn-zone <id>` selects temporary S06 bodies for movement probes;
it does not create saved characters. Both modes share S08 travel.

S08 changes zone ownership and listeners together, resets the camera and
view store on arrival, and persists per-zone memory/discovery separately.
Timed travel uses injected UTC deadlines, removes the body from both
zones, and saves the exact exit and arrival deadline in player progress.
Disconnect before boarding cancels the wait. Disconnect in flight keeps
the ride; restart reconciles arrival before destination logout rules.
SQLite remains exclusively in the storage/I/O layer. Item template IDs
are loaded with character state for pass/key requirements.
