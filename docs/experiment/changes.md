# What changed in the experimental build

The local branch starts at `5e7176d5`. It is intentionally wider than a
normal slice. This file records changes for review and recovery. No
review of a slice, live rollout or human sign-off is claimed.

## Street and faces

* `7b5be25c` records three earlier approaches. See [the
  studies](art-direction.md) and [the first walk](field-notes.md).
* `959f3a5b`, `605bc66b` and `f671ca5c` add data-driven terminal
  illustrations, portraits, figures, labels and a selectable plan.
  The permanent horizon is a public view of the place. Only actors the
  server has already disclosed enter the foreground. The plan gives
  their positions. A fight, an active target, a channel or a hazard
  gives the plan its full height. `=` toggles the plan when unbound.
  The ordinary brief view, overlays and vitals share one cell buffer.
* `4eb532d7` installs the art, ten opening locations and four journeys.
  The office end of Wake Hall now has equipment behind the wall
  instead of a sealed, empty floor. Block Street has five building
  faces. The doors and the service pocket remain at the base of each
  one. Vat Row has aisles between the banks. Additional public chart
  rectangles allow a caller to read the streets and see the shape of
  a building in advance. Static decorations reveal no state. Private
  objects, positions, changes and names still need their own disclosure.
  The new footprint and public chart are deliberate layout changes.
* The platform board reads actual schedules. Movement and cancellation
  still work during boarding. The city stays on screen. The ride is
  ten seconds with three different views through the glass. The
  passenger sees the destination even if a signal hold separates their
  service from the next one available for booking. Neither the interval
  nor the ride time has changed. Commuters occupy both approaches.
  A porter and fare collector work separate rounds. Their departure
  duties wait for a held car, then return to the ordinary timetable.
  No NPC is put on an exit or transported by the presentation.

## Adoption

This experiment proposes departures from the S25 layout, the P6
mechanics baseline and the approved camera, menu and palette rules.
A decision on the expanded public chart, playtesting of changed routes
and sign-off on the presentation are for the owner and project leads
before adoption. No dependency or terminal requirement has changed.
Use a new private installation for the experiment. Keep an existing
world on its matching game and content version.

## The local connection

* The service validates and supplies an optional public `pictures`
  dictionary in the caller welcome. It contains terminal scanlines and
  ink definitions, and no interaction data. The door has no content
  directory. An older door ignores the field. With an older server or
  an oversized pack the client keeps the ordinary map. This uses the
  existing local frame budget. It does not send JSON to the BBS.
* The map still scrolls at four tiles. On an illustrated street the
  next stretch is shown in one cut. A whole protocol snapshot can
  still be drawn as a terminal diff. A requested redraw, reconnect or
  resync repaints. Foreground-only colour changes can keep their
  background. Tests compare effective SGR renditions and cells,
  including wide input and the reserved terminal corner.
* Startup shares type information within a load and measures colours
  once per equivalent palette combination. Installed bytes, including
  hidden overrides, are still fingerprinted in the original order.
  The hashes and Unicode line endings have independent checks.

## Walking

* `.` follows the current objective or errand to within a step. With
  no mark it opens the street directory. `M`, then `W` opens that
  directory even on a job. Its 54 entries in nine places are posted,
  public landmarks. Their notes describe the streets. They make no
  promise that a specific person is present. The card now leads to
  Vesper's end of the bar. A key reminder can share the card's line
  without erasing its mark.
* The server plans from the public street chart, memory and visible
  people. It rechecks each step through ordinary movement, with weight,
  corners, bodies, clock and stamina rules unchanged. No interaction,
  street crossing, boarding or sprint is part of a walk. A caller can
  take over at any time. A local overlay sends a stop. A changed mark,
  danger in the last street view, harm, forced move, disconnect or an
  obstructed route can also break it off. This cannot promise safety
  on a contested street. A walk is never resumed from a save.
* The S18 apartment fixture, which borrows the ward to exercise its
  third private room, restores its old test floor in the northeast bay.
  It cannot paint the ward machinery over the private floor.
* With the live residents, the deterministic route from the ward,
  through the square and along the Row reached the three correct exits
  and Vesper in succession. The keyboard still chose each interaction.
  This is a regression test, separate from a real-node playthrough.

* Two jobs now have addresses. The ration slip takes you to a Plaza
  jack where you still have to find your way into the Ledger. The
  notices take you to the letting office. An unseen drone has no map
  pin. Once one is in sight it can replace the fixed address. Both
  starting points are the same public signs anyone can walk to.

## Vesper's work

* Her first offer now speaks to you before it quotes the rules. The
  passage in Story Arcs is adapted to the actual communal hatch and
  the jobs the bar can offer. The legal limit, pay and standing don't
  change. The existing eight introductions stay eight until the Lamp
  Compact is built (Game §9). The handover lines commissioned in #316
  remain. Checking, releasing and taking now have distinct receipts.
* Four public illustrations show the things on the bar. Each job has
  an afterword. The board only shows it on a committed personal payout.
  It can be read again under Done. The world keeps moving, the log
  stays in view, and an unavailable picture or a long page still has
  the ordinary contract layout. An offer, a helper, a failed write or
  a recalled key does not count as a payout.

## The line on the back

* The pen on the last job is yours to pick up. From that receipt, or
  from its entry under Q, D, P brings up three lines you could write.
  Arrows preview, Enter keeps a line, Esc puts down the pen. It can be
  changed. Showing the words to Mrs. Oduya, Okafor or Dolf opens a
  different conversation. Only the paid reader can write on their own
  copy. No other player receives the text.
* A validated inscription id lives in the existing player progress
  record via commerce settlement. The new dialogue condition `wrote`
  requires both personal completion and that saved id. There is no
  inventory item to trade, new currency, mechanical reward, extra
  lease right or publication. Ordinary questions write no flags.
* The cast now allows questions at Stairwell C. The original eight
  greetings and three later reactions still have their stage tests.
  The four invitations to actually collect pay supersede the generic
  follow-up at that point. The first-job forecast and longer-term
  rumour still work. These are proposed changes to the previously
  approved speech order in #316 and to the silent offers in #345.
  The new dialogue, paperwork and incidental character details need
  editorial approval before adoption.

## Coming off the table

Four templates have four body scans. Measures on a scan come from the
server rules. Hardline has two additional tolerance points. The record
used to imply two additional implants. The revised wording is also
visible on the unillustrated record. The original palette remains
available with the older presentation. On the new one the line you
sign becomes a wristband. The number, the lease, the name you choose
and the name of the owner appear together.

Each card has its issuer's seal. The standing floor and the freedom
to walk away are visible before you ask. Beside Okafor, the outfitter
or the door, an unnamed Wake can tell what E will open. Using a decant
vat reveals a detail on the glass or the hardware and still checks
supplies. The doctor's desk was labelled as another vendor. It is now
a desk you can look at. The doctor is still there to talk to. These
are deliberate amendments to #316 and S48c. No template, loan, lease
or card benefit has changed.

## Things that come back up

* A lift from an identity-scoped text source can now be read upstairs
  under Q, J. This checks both halves of the character's existing
  record, the asset and the matching source receipt. The source must
  still be in the installed content. Copy text comes from that edition,
  as in the room. Crew, mission and sibling characters' records are
  excluded. Publication, forecasts and job evidence remain separate.
* In the practice room an unnamed Wake can read the copy held against
  their gurney number. It used to offer a second lift. The existing
  character creation transaction still writes the two receipts.
* Six sheets now have particulars of their own. The nurse's remark,
  the kitchen, the signature on the civic roll, the neighbour's chit,
  the relief shift and the old envelope jobs are proposed found texts.
  These sheets grant no apartment, days, pay, faction or other benefit.
  The Q, J label is the ordinary journal route on the street.

## Below the floor

In the lesson you put your hand into the same place you find it in
the document. The guard crosses the print. Target, cast, transfer,
cancellation and the page that comes out are tied to the actual room.
There is no automatic shot. An identity that already has the sheet
does not give a different character a journal copy.

The public grid carries illuminated short names and four-character stamps.
The full names remain in the caption. The physical grid is projected
from disclosed coordinates, including gaps. No link, core entrance or
player is drawn from an undiscovered address. When the diagram has
room, the current bank has a small key. Inside a core, the occupied
floor plan has steel drawers. Timers, job marks with their accompanying
word, crew, counters and hit risks keep their existing priority.

This is a proposed alternative to UI §3 and the P7 studies. Sector
theme names select colours. Cell positions, links, lift costs, room
contents, traces, warnings and body safety rules are unchanged. The
movement test now plays successive frames onto one terminal. It keeps
all danger assertions and also repeats the crowded test on the new
renderer. New tests follow every edge in all eleven districts across
four terminal sizes, all three tiers, and a wide-character peer.

## Fire on Block Street

During the ten seconds of an exchange (Game §5.3), forward target
selection cycles only through visible, apparently hostile candidates.
Backwards selection still reaches everyone. Esc over a selected street
target clears it. Cancellation of a channel, boarding and local views
still comes first. A fire key held behind a pending save can no longer
be redirected onto a different selection.

The prompt names the weapon state, the firing delay and when a patch
is actually on key 1. It never uses an opponent's private combat timer.
The countdown is for the main selection. A spread weapon can still warn
a new bystander independently. Range, aim, ammunition, hit, cover, truce
and heat rules are unchanged. The combat panel uses a direction only
when the actor is in the caller's disclosed list. Ordinary maintenance
and courier drones now have the drone silhouette. Their rules remain
NPC rules. This is a proposed change to the input, class and visual
contracts. It does not implement the separate draw and holster proposal.

## The second body

The five seconds for a crew pickup no longer show a clone bill.
A committed death prints the new body beside your account. The
existing save transaction records a single private `last_decant` in
character progress. It contains the costs, fade, number of dropped
stacks, place and expiry. Q, J keeps the last bill. A failed write
doesn't replace it. The decision to keep this record needs review.

After a drop, M, W adds **Where you fell** on the illustrated streets
for the existing five-minute recovery period. The last row points to
the next ordinary exit, then to the remembered site. It uses the crew
and contract route search. It has no connection to the state of the
loot. Crossings, access and recovery all still require the usual keys.
The first test from the tank found no public way through the hall.
A two-tile trolley lane now joins all three halls and is part of their
public chart. Walking back from the tank now reaches the Block Street
exit. No cost, bank, insurance, crew right or timer has changed.

## Things you carry

The sidearm, uniform, card, early purchases and story goods have
small portraits. The selected row shows its full terms, including
the rounds you have for a gun and which things could end up in a
cache. Inventory and death share the protection rule. Protecting a
pocket still takes an action. The equipment and goods screens keep
the log and threat bar. Program offers now explain what the program
does. A patch drying on a wound has a cooldown in the gun sight.

I tried the bar at Upstairs. The regular on the next stool intercepted
E. He can now keep talking. O shows the menu at any of the five
marked bartops on the Row if the caller is in sight and in reach.
Opening the menu never buys. The talks use the existing counter
and stock checks. No change to prices or to Vesper's own handoff.

On the shopping side, U can eat or drink **one you already own**.
This button leaves secured, assigned, equipped and bound supplies
alone. It uses the inventory action with the existing ten-second
wait. The purchases which used to imply immediate consumption have
new lines. A committed dose reports the actual change. These lines
and hand details, the counter action and the changed shopping and
inventory display are proposed departures from #316 and UI §4.

## The labour record

P puts elapsed days, signature rights, debt, faction and cumulative
work on the same form. Under the Sablier labour claim you can sign
at grade five. Personhood still takes ninety days. You see the same
body scan you signed for if there is room on the form. Insurance
replaces secured kit (Bible §8.1).

S from that page gives an example for each way of learning. You see
the skills that raise the same attribute, the distance to the next
point and the actual use gains on the current UTC day. The grade
points you can spend stay separate. Examples are content. They do
not drive growth. No new benefit, spending path or persistence rule
is involved. This proposes a replacement for the UI §4 record layout.

## Behind a name

A comma picks out a person on the street. Left and Right choose.
The walk key walks towards the spot where you saw them. It stops
within a step as before. If you have company, E or Enter addresses
that person. You can leave the close view with B or Esc. Time keeps
moving. A fight puts the plan first.

Thirty-five new portraits join the six principals. The 53 profiles
across the opening streets use sight, place, time of day and current
platform duties. They're observations of someone's appearance or work.
They never move a body, create goods or start a conversation. There
is no observation for a player, a camera feed or a distant NPC.
Everyone with the same public name in a place has the same profile.
In particular, a local and someone going under cover as one get the
same lines and no identifying portrait. No position after the last
sighting is used to calculate a path.

The close view and the quiet street controls propose changes to UI §§2,
10 and 11. Keys yield to bindings. Ordinary speech uses the existing
contact checks. The legend distinguishes route paint from furniture.
The 213,097 byte welcome on the reference call with 103 illustrations
leaves 49,047 bytes of local frame space. The door draws the visible
part for the terminal. The test for a late confirmation now checks
the actual hatch line, the reading time and the following notice.

## A shift number

The noodle counter now has a cook. You can learn something the fare
collector needs or come to the counter because somebody sent you.
The key that tells the collector is yours to press. The two people
have something else to say next time. The later FINAL line keeps its
priority. Nobody receives an item, a job, a chit or standing.

Unlike the existing read-only `ask`, the proposed `tell` offer remembers
a fact. It stores a reference to the selected reply under the speaker
in the character's existing progress. A new exchange uses commerce
settlement, with no line on a failed write or a later menu. The
validated `told` and `not_told` conditions can refer only to these
exchanges. This proposes a small addition to Entities §1.11 and
a piece of personal fiction under Game §13.4. The cook, like any
other speaker, has to be present for you to have the conversation.

## Small windows and signs

The 80-column window gets a separate six-row composition of the vats,
the Row, the Halo, the Hub, the Plaza and the balconies. In particular
the bronze front and paired headlamps replace a strip of yellow pixels
at Central. Drawings stay at the same native resolution. Figures still
come from disclosed actors and yield to lettering.

On illustrated streets public shop signs and pavement words keep one
ink across the edge of sight. A cut at the horizontal edge still shows
rails and lines, but waits for a complete word. The client can never
draw a marking on a ground-only cell. A far sign carries its own letters
on black without a wall. Plain ground stays subdued in memory, and on
ANSI the broken pattern keeps a seam beside every wall. These are
intentional changes to the earlier P6 dimming and floor rules.

## Gatehouses and inhabited streets

Central gains five solid station fronts, ticket windows, a kitchen and
columns. The porter now turns at (23,8) to clear the new glass. Number
and countdown use the very same public service as the passenger board,
including an interlock hold. A clock disappears with the wall that
carries it. No door opens on the three sealed lines. The gatehouse
reference joins the proposed look data. Validation checks sign,
indicator and facade footprints, and tests walk both platforms.

From the Plaza end of Block Street, five apartments and shops project
three cells past the old wall. Behind them the switchbank and fruit
stall interrupt two empty stretches. Seven neighbours occupy four
different parts of the street. The laundry hand will mend a sleeve,
if asked, and recognises the stitch later. This grants no item or
mechanical advantage. The same kind of remembered answer powers
the lost glove at Central.

Three customers of the Halo and the laundry hand use Game §5.5 errands.
Each can leave their spot, walk to another fixture, pause, return and
settle again. Public moments follow positions. Stopped walks for
conversation, an occupied seat and a crowded counter are simulation
events. The proposed first hold and blocked-route timings are marked
in §5.5. The door never moves a figure on its own. No street swaps,
unknown encounters or changes to ownership. These experiments require
approval of the collision plan, posts, moving budget, optional
conversation and content fields before adoption.

## Second pass, the walk back

The [second walk](walk-two.md) is the dividing line between the two
passes. The following changes respond to things I encountered during it.

* Dialogue gains `finished_contract` for a caller on a complete roster
  or with a recorded completion. Ivey and the three people on the
  landing can now react in the interval before cashing in the job.
  Ivey has her own explanation for who pays. The housing and contract
  engines make no new charges.
* The lookout has a clue about the noise, and the optional questions
  about the decant sheet and the old contracts use `copied CORE SOURCE`.
  It asks the same question as the journal. Both the source receipt
  and this character's own copy must match. These remarks give away
  nothing about other callers.
* Each inscription may declare a reader, a one-time exchange and what
  remains on the slip. Use the same committed personal facts as the
  grey glove. Each conversation survives a change of wording. Repeating
  a key or failing a write cannot sign for someone. The paper has no
  market value, and no new player fields or protocol types are needed.

### Finding the first door

A gold line runs from the gurney, down past the cards and right through
the range. Short directions belong to parts of this floor. They persist
after a scripted hint, take keys from the caller's keymap and follow the
actual server choice for J. The personal rig remains a live connection.
The practice chair has its own invitation. Only the matching lines go
to the door. Before registration you can ask questions which grant
nothing, as well as read the existing briefing. Telling someone a new
fact, trade, recruitment and other writes stay unavailable.

The introduction is held until naming. Check the card at the rack and
on the wristband. The faction benefit still applies only on settlement
and only once per BBS identity. On the range the hint allows for raising
the pistol. Suppress further untargeted fire only for a numbered Wake
whose training pistol has already been taken back.

### Space for a closer look

The same 118 public drawings as bb75463a fit in 89,662 bytes of JSON
rather than 178,603. A fresh caller welcome measured 132,960 bytes
including palettes, keymaps and other fields. These are measurements
at this stage, before adding further scenes. The 256 KiB frame limit
is unchanged. Only the two rectangles of printable ink keys are
packed (zlib, Base64). No commands or nested JSON are compressed.
The door limits expansion as it decodes to two 160 by 80 scanline
rectangles per drawing, 512 KiB overall. It rejects incomplete or
joined streams and checks the same content invariants. It accepts
the original rows too. A missing album leaves the navigable plan.
No extra software or image transfer on the caller's terminal.

### Change the viewpoint on foot

The ward's wide establishing shot now gives way to the card rack,
the range and the wired chair as you cross the actual floor. A place
observation can name another validated pair of full and compact prints.
Only the server chooses that observation by position. The client
receives the selected public artwork name with the street view. Both
the space the player can walk and the source of the crowd stay the
same. Checked the three transitions and the six early questions,
including arrival at the rack before and after taking a card.

At Stair C the grille lights from within when the actual local
door is open in this view. This applies to either route and any
observer with sight. It does not expose a contract, a parcel,
the identity of the worker or a timer. The letting office has
a permanent red stamp and a stack of notices under the press.

### The sixth door and the soup

You can order at the actual bar or through Dolf. The sour is served
in a cup with a filed edge. The cook at Central serves a takeaway
bowl. You can finish it at the counter. Both are purchases with
the normal inventory, escrow, use and food cooldown rules. O opens
a menu, Enter buys, U only consumes something already yours. In
particular, the bartender across the solid bar uses the same bounded
reach as other shopkeepers. The collector's answer now makes sense
to someone who hears about the glove in the kitchen first.

Adoption changes the catalogue in game design §17.1. The sour uses
the price and effects of Coolant. Noodles cost the price of a ration
and give its stamina, without treating a crash. Both new outlets
also have the normal §8 resale budget (2,000 chits per counter per
UTC hour, 4,000 more citywide). Keep that effect in an economy review.

A personal exchange can select a street observation on commit.
The game only sends the chosen words and scene. It never publishes
the list of replies, or changes the street for another character.
At Central the glove on its hook gives way to two little handprints
in the steam. Both routes through the conversation are tested.
The Halo has a second point of view across three screens at Vesper's
end of the bar.

### The count on the road

A stage intercom and a field radio on the Ferrymen's table at the Halo
are two ends of another optional exchange. Try both orders. You can
take a request or find the record on your own. No pay, credits or
item transfer. The singer's line belongs to the existing road rules.
The radio uses real standing and gives the rules for joining. It is
a way to speak to someone on the road, with the usual proximity,
dialogue and saved reply checks. Recruitment stays with Wake Hall
and placed recruiters. See game design §7 and entities §1.11. Two
new illustrations of the instruments stand in for the distant voices.

### The last step

Checking the end of each printed walk with residents active found five
approaches to hardware instead of the promised service. The bank
requires standing at its window. At the Halo you need to be on Dolf's
side of the bar. The directory can now give a small set of adjacent,
public standing places. These cannot reveal a hidden object or exit,
nor do they override interaction priority. The lobby walk goes to the
western door, where you will actually come out. The mender's press now
explains where she goes when she's out. The showroom promises lasers.

Automatic walks can cross walkable shop fittings, and use doors seen
open. They never press a key at a door. The default E prompt says
open or close for ordinary doors in sight. A walk towards a worker
stops if they leave the place where you saw them. Tested the 56
directory walks with moving residents. The arrival test checks the
actual E or J target, not just its distance. Separate checks cover
a walk out of surgery and both steps through the open hatch, including
the refusal before that opening is visible.

## A signature at the bar

Each of the four commissions now names a preferred counter. Vesper's
slip shows who signs, what can go wrong and how much the work pays.
A solo caller still sees that the job is closed to others. A crew
still sees individual consent and contribution terms. Esc drops an
unsigned solo proposal or backs out of collection. Y uses the same
server transaction as before. No change to rates or standing.

The walk back leads to the end of the bar where the second job can
begin. It used to stop at the public board. The board offered a key
to start work that the broker distance check would then refuse.
That check stays in place. The board gives directions, shows terms
and still pays out. This amends #364's nearest board rule for the four
commissions only. The new guidance, signatures and spoken lines need
owner and editorial review before adoption.

## The things you leave behind

Okafor's SPARES drawer comes into view on the handover. The question
about what it holds stays with her when the job has paid. On a
direct approach to the right speaker, a conditional ask or tell may
now put a detail and its two keys in the picture caption. A speaker
can draw attention to a copy, the sound of the pipes, a line on a
notice. A player can ignore it. No speech or key is automatic.

These invitations use only committed story facts, direct sight, the
public name and the server's actual talk focus. The nearby speech
mark and the invitation share one read of those facts. Dispatch still
checks them again. A new picture at the Halo shows the sour and the
filed rim. Once Dolf hears what you owe, there is a shirt behind the
bar for the next Wake. Like the kitchen, the picture tells the
reader's part of the story. It does not mint an item or publish
anybody's decision.

## On the way

The route prefix is now "via". Arrows at a map edge or beside a
distance still give a bearing. On a narrow terminal, when a key would
otherwise be crowded off the line, a generic map reminder gives way
to the actual handover. A place name keeps its priority. M then W
remains available to find somewhere else while on a job. This amends
#334. The gold path in the ward stays. Its second ISSUE label goes.

Press E once to start releasing the hatch. Repeating the key is
unnecessary. The journal now says so and distinguishes live leads
from earlier instructions when work has moved on. A stored entry
keeps its text and source, even one made before this experiment.

## The cost of the cabinet

The Stairwell C cabinet has no trace monitor (World Lattice §3.8).
The switch list, selection, start line and trace charge now use the
same policy. The switch is shut or open. The list still fits its
widest ordinary state. Other switches retain their base cost. No
change to the three seconds, two-minute reset, mission check or
public stair door. The control view sends its own duration in place
of the unrelated lift duration, which happens to be the same.

### Read the thumb mark

In the Ledger there are two lines to compare. The arrival notice
no longer answers Vesper's question. A printed counterfoil appears
in the gap in the core diagram after the inspection commits. The
journal keeps it even if the runner has to get out immediately.
The exhibit is a short excerpt from the caller's own evidence,
in the room that produced it. It does not disclose the file beneath
it. Reading the full registry or the records of personhood is still
an independent lift, with its own time and risk. Existing completed
jobs are not replayed or backfilled.

This changes a #316 approved line and adds evidence to a stage.
Approve the text, journal entry and exhibit field before adoption.
Two runners can occupy the same live room from different terminals
and see different evidence. A failed write leaves both the journal
and the view alone. The receipt still has its protected reading time.

### Under Stair C

The loan cabinet shows the winding, the waxed joint and a crossed-out
service label. The active room picks the picture. The tongue pulls
back only when the real shared bolt moves. The control row quotes its
current state, cost and expiry. A visitor seeing the open hatch has
no claim to someone else's parcel. The network objective can mark
the linked switch while inside that cabinet. It leaves the district
disclosure rule in place. E reads the service history. There is a
button and a bit of thread in the casing.

A cutaway is limited to a short horizontal, local, unguarded circuit.
Four quiet rooms on the two authored floor plans can also carry a
public second page. E reads the page only in the occupied room when
there are no actions competing with it. Unmarked lore, including
walkthroughs in other cores, stays off the wire. The diagram, the
other runners and the live body readout remain the ordinary views.
No new keys. The regular E panel distinguishes risk, a file in
hand, a lift, a survey and a defender. Its warning about a guarded
file and the attempt itself use the same check. Consent, trace,
programs and damage still go through their original rule paths.

Review the new optional room fields, local texts, linked mark and the
replacement of the generic menu guidance. An early compact capture
revealed that a bright paper background fell back to black on ANSI 16.
Use reverse video for the quote and the filed slip. Replay tests check
ink against paper in the real output at all three colour tiers.

### One link down

The public grid was a run of numbered relays. Its dimensions, links,
uplinks, hidden cells, time costs and locks stay put. Names now track
the work taking place upstairs in the Core, Vatside and the Terraces.
At five ordinary public cells a handset symbol gives the caller's
interact key. You can ring the exchange, the ward, a doorbell, the
stage on Sodium Row and the ration clerk. His number is on the slip.
No handset in transit or inside a core. A known link gives its key.
Only reaching it gives a name and a conversation.

The unclaimed bowl leads out of the system, over to Vesper and back if
you choose. She gets to ask a question of her own. This is a private
errand that pays in what you learn. It neither hands in the Ledger job
nor asks you to steal the full register. The personal journal opens
one question. Successful tell writes unlock the answers on both
sides. A neighbour standing on the same connection gets none of them.

Approve the new terminal voices, labels, wire fields and Vesper's
eighth option before adoption. The wire takes reading and conversation
only. Guessed service, board and recruitment keys still have to pass
the physical check. Carrier and answer use the caller's Lattice log.

### Two cameras in Meridian Plaza

One reads you as a name on a lease. Its display, the bank sign and
the municipal clock get their lettering from the fields already on
your own screen. Nineteen years without a death on the square.
Forty years on the same water. The Warden and Civic wings, bank,
Exchange, stair and arcades are solid. Eleven new pieces of masonry
change the footprint. The two sets of stripes go round them. All
exits, counters, water and doors stay in place.

The other camera needs your permission. A street photographer offers
you two views, both from behind. You take a print home. The fountain
hand can recognise where you stood. In a separate story, finishing
the exchange with the ration clerk leaves the counterfoil with a
message in his hand. Both the encounter and Q then J show the print,
including on the smallest terminal. The clerk and photographer cannot
read anything else on the page. A successful answer supplies the
existing private conversation flag. There's no image of a caller, no
capture or record of a real identity, no new save format and no sale.

The sweeper has a route. The petitioner and fountain hand leave
their posts on the same machinery as the mender on Block Street.
Meeting the sweeper and the fare collector exposed a problem with
asking a moving person a second question. Game §5.5 now lets these
workers stop for the same short conversation as their neighbours.
The clock and the cars go on without them.

Review the new ground against any existing saves before adoption.
This branch uses new worlds only. Approve the new city voices, errand
slots, pause rule, indexed printed answers, optional picture fields,
map and artwork. On the experimental content the initial frame now
uses 195,118 of 262,144 bytes with 166 public drawings.

### Filing for a missing memory

The complaints clerk has a white form. Ask for the missing part
and she can find your copy by touch. Vane can tell you why he
designed it. It changes no lease, kit or standing. The clerk reacts
to injury, a patch actually in your kit and a later reprint. The
first two depend on your present body and belongings. The third
depends on the replacement receipt. The speech marks follow the
crossing between hurt and whole. The platform worker folds sheets
in the gap between the Clinic car's departures. You can help.

The Sablier Pharmacy sells the same six medicines as the main
clinic at list, with its own standard 2,000 chits of hourly
buy-back budget. It does no surgery. This implements the second
counter already in the gazetteer. The clinic still does the fitting.
The pills, body parts, freight pumps and laundry line all have
different views. Recruiter cards are a fixture, with the original
desk ID. Vane stands behind them and still takes questions in person.

The clinic's chart adds the outside walls of three commercial
pockets. A canopy covers only a blank area completely enclosed by
that public outline with a sign and a door. The picture contains
no actors or windows into the interior. First sight of any inside
tile lifts it for that viewer, even if they see only a sliver of
floor from the street. Remembered ground stays uncovered. No new
tile behind a door is charted. Private housing, hidden exits and
unmarked buildings are excluded. The freight yard has solid storage
bays. The contested relay, member terminal, protected ground, route
ends and controls stay put. Patients queue beyond the complaints
desk. The two doors that protect essential services refuse to close
by design. An open door with a placard offers its public directions
in sight. Recheck other doors and an ordinary jam on adoption.

Review the new ground and chart, exception to UI §2.3 blank unknown
ground for public shop drawings, new contacts, conditions, desk,
day and night scenes and the extra merchant before adoption.

### Read while you wait

The seat on the way back has something to read. I had walked to
the Hub with a minute to spare and nowhere to spend it. Sixteen
found texts in four exchanges now belong to four directions. The
child writing about the stairs knows something about arithmetic.
The handwritten reply on the back of a rent demand invites a
stranger to supper. The Dispatcher speaks once on each ride. In
particular, listen on the way home to the Terraces.

These are views of a real journey. Comma turns the notice under
the boarding clock. No extra server inputs. The map, bell, actors,
movement, signal holds, Esc and B keep working. You can ignore
the paper. It disappears with the trip or an immediate threat.
The two dials at the hiring desk, the public board and the two gate
indicators use the same service estimates. While boarding, the
rider sees their own service first even through a hold beyond the
nominal bell. Artwork carries two more exact display fields,
`{bell-2}` and `{bell-3}`, with space for a three-digit hold.

At the ticket window you can read both departures and start a
guided walk to either. You always decide about boarding at the
actual gate. The timetable is a public counter. No inventory,
pass, travel priority, new service, courier work or charge. This
retains the fare and clock in game §7. The shuttered platforms
have distinct barriers and answers. The clerk and Sunny still
have different jobs. Sunny can say what took those two fingers.
Ask without joining. The live dials, service art, route colours
and queue rails repeat across the physical counter and the view.

Review the new content, the ticket office, the recruiter as a
person behind a card rack and the use of the public address on
adoption. A future Season 2 settlement that cuts that voice must
also suppress or replace these calls. No such result is assumed
or enacted in the current world.

### A map drawn by walking

M now opens a personal diagram of the streets. First there's only
Wake Hall. The lines fill in between places the caller has actually
visited. The door draws the server's links on a grid specified in
the looks. In more space the sheet includes a public postcard of
the selected place, with no present-day bodies, sightings or
activity. The header's safety word always describes where you are.
The lower caption describes the selected stop.

Up and Down select in reading order. Enter still opens the long page.
On the old map the visited filter applied only to the selection
list. The district list still named every place in the district
and all public exits even led to unvisited names. Both lists now
honour architecture §5.5.4. The number and kind of public exits
stay. Street signs and things you've been told may still name
other places. Hidden exits never enter either drawing.

G on a connected destination walks to the first public sign on
the chosen line. Routes minimise crossings, then tram rides.
They give directions without checking remote locks, intervening
hazards, times, occupants or surveillance. Only reciprocal links
without an entry requirement or relay are considered. At every
crossing settle the next move in person, then M G for the next
leg. A destination set with G remains selected until arrival,
another local walk or the end of the session. It takes no steps
on its own. The job key remains independent. No one can send in
a route or an arbitrary tile. The same interruption rules apply.
A growing city will need additional diagrams. If a visited place
lacks a cell, the regular list remains available.

Also adjusted the live seconds at the ticket desk to use the
existing named countdown form. An Enter in transit that chooses
the same platform survives the tick. A new signal hold still
changes the choice.

### Street pocket guide

W on the map or the full stop away from a job opens that street's
directory. Each of the nine public boards shows a numbered plan.
Read with a number or Up and Down. Enter is still the decision to
walk. The printed direction is a bearing, not step instructions.
At 80 by 24 it sits above a two-colour drawing of the ground, with
space left for your own description and all of the street names. On
taller terminals the place itself appears over the plan.

This is a new presentation of the public chart in architecture
§5.5.5, including the part outside a small viewport. The server
reduces that chart to ground, solid outline, water and blank. Its
ground-only cells stay anonymous. No visit memory, live tile,
occupant, state behind a door, hidden exit or temporary hazard can
change the paper. Signs and your own position are separate. A
personal recovery destination can still appear only on your copy.
Your position and the selected number take precedence when the
scale puts multiple pins on one cell. The full directory with its
usual controls remains available without the chart or past ten pins.

Review the map and directory controls, the reduction of more than
one viewport at once, and the ten new drawing positions and notes
before adoption. No change to public regions or sight.

### Make room on the local connection

At 188 drawings the complete measured harness welcome occupied
219,918 bytes, including over 68 KB of ink tables. Each public
colour now travels as ten printable characters, a literal key,
one hex digit of ANSI, two of xterm and six of RGB. Up to 95
distinct keys per table. No expressions or decompression. Text,
drawings and the bounded scanline codec are unchanged. The same
welcome now occupies 183,310 bytes, leaving 78,834 free. All
188 drawings survive a real encode and decode exactly. The new
reader still accepts plain ink tables. Use matching experimental
peers. A door from before this change cannot read the packed inks.

### When the lights go

At the stage, a runner operating the Row lighting in House Lights
now cuts both your sight and the light on the microphone. Only an
already disclosed light or display can select an outage illustration.
Two street witnesses, a runner, commit and the full 30-second reset
are checked in `tests/lattice/test_house_lights.py`. The sign grid is
a different control. It does not publish player messages in this build.

### Six doors and a seventh line on paper

The five street bars keep their doors, prices, posted crowds and
different loyalties. Each now has a view from inside. Clock and
glass, depot mugs and boots, an upright, a ninety-day slate, a
severed plug. The court, shutter and forty-year-old cans have their
own views. The drawings on solid public walls stop before the alley,
the shutter approach and the door. The chalk at the Clause is a
choice. Only that reader sees their own name and live lease on return.

Both people outside the Halo used to draw on the same talker. Keep
the posts, population, rules and clear lane of #340. Give nights a
voice of her own. A curious passer-by can hear both halves of a story
in either order and choose a terminus for a tram the two clerks draw
on the back of their till roll. Each gets a different answer. The
ticket is a private paper in Q, J. There is no fare or route change.
The tout speaks through a grille. Convoy sales remain unbuilt. Sable
describes watch on draw and pursuit on attack as in game §5.5.
These are experimental variations on the previously approved Row
dialogue and posts. `test_two_shifts.py` checks both orders, choices,
a second caller in the same lane and the name at the Clause.

From the Stair the view pulls up level with the Long Shift, turns
toward the post with the tally marks and comes to rest under the
lit cans. The back passage has a different horizon. Public directional
arrows use the same legibility rule as text over ordinary public floor.
A mark cannot carry a direction into an unknown cell.

### What someone else did while you were out

For adoption review, game §13.4, entities §1.11, architecture §5.5.4.
All five entrances lead to the same lobby. The letterboxes have a
public quilt. Leave a single stitch for the next person passing
through. The three coloured rows carry a sample of the first six
marks and a total (shown as 99999+ beyond five digits). No names.
One saved character, one square. The player can leave before touching
a needle. The public mark lasts as long as that character does.

No new store, input text, timed activity feed or scan of other
people's records per view. Rebuild once from saved choices, update
after successful writes, withdraw on successful character deletion.
On the wire only three integers, only while the board is visible in
its authored scene. Other uses of `tell` remain private. Someone next
to you could still infer which square you added from the change.
The laundry hand's three yellow bars, the crooked last stitch,
the return greeting at the desk and the coat at the hatch connect
the pieces without requiring Vesper's job. The concierge answers
a question about a caller using your own history with the laundry,
never a log of other players.

There are now solid shelves, a bell desk, gate, letterboxes and
jack in the shared lobby. The five old doors remain off the letting
list. None of the live anchors supplies S18's private vestibule and
housing geometry. The future handoff in S25 still calls for at least
24 tested premises. No rents, keys, vacant flats, new routes or
access to a missing floor are sold here. The street exit still comes
out under the first block. The walk in each direction names it.

`tests/presentation/test_mailbox.py` checks the three personal
responses in four layouts, a second reader during a rejected write,
leaving while it saves, a restart in reverse roster order, deletion
and the validator's boundary between a private speaker and a board.
The authority for any future variation is the explicit stitch list,
never a name guessed from a reply.

### Between the clothes lines

Turn in under the numbered tram trestle. The three yellow stitches
replace a batch label at the press after the mending. Under the
balconies the Ring crosses a sliver of sky at night. Five front
doors carry identical lettering. You can see the empty bowls and
flowers from outside. The dividing wall at the parcel hatch still
hides its contents. New walls stand on the perimeter and behind the
utility court, clear of the encounter around Ivey. Both walking
routes to the hatch and the withdrawal to the vat need to stay open.

Marsh has questions at his post. The grocer serves one slice of
apple at six chits, ten stamina and the shared food cooldown, with
no extra effect for its peel. That part of the conversation is free.
The terminal price, inventory and use controls share the existing
shop and kit system. Review the new actor and one extra physical
counter, including up to another 2,000 chits of resale capacity
each UTC hour, before accepting the catalogue additions in game
§17.1. No cross-zone activation of the S25 bundle.

### When the glass knocks back

Two turns off the road between Block Street and the clinic, the
technician works the fans under Hall Two. At the test pane you can
listen and go, rest a palm against the glass, give a name, or let
the other hand withdraw first. Someone who has learned the knock
from Mrs. Oduya can try it here. Three different traces print with
the name of the witness. The one you saw comes back in your journal.
The person behind the glass is being transferred to Wake Hall. The
scene makes no claim about a template remembering a previous life,
or about what moved the needle. The sound and the impression are
your own encounter. Another reader's printout stays private.

The north road is narrower. A cross street and two gaps reach the
recovery vat, the test pane, the fans and the back clinic. Porters
now give directions from this street. Waking here after a death
still uses the existing recovery and safety rules. Use the vat to
check supplies. The intercom answers from behind a locked grille.
Gazetteer, Vat Row, suggests black surgery at this address. Current
game §§8.5 and 17, S16 and the S25 commerce bundle put the operative
service in the Sink. This experiment does not activate that bundle
or sell an operation at a closed clinic. Resolve the discrepancy with
the owner before opening it.

The encounter uses the same durable personal answers as the cuttings
in the journal. A named public object can now keep its immediate
illustrated surroundings while you speak and after you leave. The
object must be the one in that observation, in sight. No other
position or person comes with it. See `test_contact_glass.py`.

The S25b draft replaces the drain ladder and three sealed tram
gates with real routes. The authoring script transfers the ladder
label and posts all five services, with street directions and car
windows. No activation in the game. Ninety tests passed across the
glass, the cast, the posted walks and the commissioned draft,
including two successive generations of the city.

### Under the goods column

**An experimental rule for owner review.** Game §§3.4, 5.6 and 12,
the gazetteer's bearings, architecture §5.5 and entities §1.11. The
shipped ten streets leave only one route into Sodium Row. Every
trip to or from the first jobs runs through the Core. A live Curfew
can block an introduction for a real hour. The pass is sold at a
standing and price a new caller cannot count on.

The ordinary restriction stays active. On the way to meet Vesper
and on the four signed commissions the player now has a decision
at an inbound street gate. Leave, wait until the posted time, or
have your name put under GOODS. This is free, stays on your labour
record, and changes no date, standing, pay, heat, grade or reward.
An actual Warden pass has priority. No gate is unlocked. Nobody
else can use your papers. **The trade-off is real.** Once admitted
you can use the Core like any other entrant. You may spend that
one crossing doing something else. Review that concession and the
effect on demand for the full-price pass before adopting it.

* One introduction under the actual living errand flag and one
  outward and return entry per freight-enabled job, per character.
  The current target or payable return must really take that
  street. An unpaid passenger on somebody else's roster gets no
  return. The signature is for one specific street. It never works
  on trams, hidden, paid or credentialled routes. Reviewed story
  commissions are marked explicitly in content.
* The panel opens on the ordinary refused crossing. It takes F
  on that actual menu. No raw key held over from a fight, no
  presentation-only approval. A successful write leaves you here.
  The gate tests again on use. A live mark, Warden heat, the end
  of the lease or a change of destination can make the line useless.
  Never a way past a shutter or a combat restriction.
* An unused form survives reconnecting and the end of a Curfew for
  the same route and job leg. Only a restricted departure stamps it.
  The matching arrival spends it, even after an interrupted journey.
  P shows the totals. A spent form gives the private `shipped` fact
  that Dolf can hear about from you at the counter. He borrows
  Vesper's stamp. Both halves, carrying your name, go in Q then J.
  At 80 columns both this and his question about your last job
  can fit together. An illustrated reply can use the two empty
  rows inside the border to hold every question and Esc/B.
* Separate from that rule, the future S21 relay fixture now has
  two distinct short names to meet the 18-cell diagram contract.
  Vesper's Ledger reply is accounted for in the six-line order
  check. Neither the six lines nor their selection priority moved.

### The third note

Game §12, bible §10, arcs *Choir Surge*, UI §2.5. When I heard
the bell on my second walk there was a name and a countdown. A
sound that reaches the entire Lattice ought to make it a different
place for those fifteen real minutes.

* During the committed effect, a moving band between log and map
  joins the city to the wire. The cut ends in the Lattice find the
  same frequency. Both leave the diagram and all the alert space
  free. The server uses the ordinary twelve-second street clock.
  No client timers, extra ticks or sound support. What a caller hears
  depends on the street. The signal follows the existing effect
  window, including warning, cancellation and natural expiry.
* E then L at the stage on Sodium Row, or on its public Lattice line,
  teaches a note only while it's sounding. A listener at the third
  bar will take it from there, even after the event. Two glasses,
  a choice, a drawing on a beer mat and two versions of what you
  remember there. No one explains where the note comes from.
  Q then J keeps your own copy. The Quarter Tone is the 63rd
  reachable stop in the printed street directories.
* The event's likelihood, timing, ICE, Cantor effects and other
  benefits stay put. It is an optional encounter. None of the four
  commissions or the other stories requires a Surge.

### One conversation

On a small terminal a reply filled the portrait panel and filled
the log again, hiding what you had asked. UI §§2.5 and 3, S48c3b
and the experimental disposition of #392 need owner review.

* A portrait can now hold your own words above the answer. The
  transcript remains intact, including Ctrl-P, replay and the older
  renderer. A line printed whole on the portrait or keepsake takes
  no extra space in the strip below. The server supplies optional
  `asked` and `said` log ids for this exchange. No matching by words
  or handle. There is no assumption about the delivery of paced
  speech. With no room or no id the line stays in the ordinary log.
  Only a complete rendering counts for the read-back hint. Actions
  in close-up are capitalised and bracketed. No key change.
* The visible log still preserves the order of whole entries under
  its existing protections. A repeat within ten seconds now joins
  **only the last entry**, never one before intervening speech.
  Okafor's objective record can no longer jump back above her reply
  to join Vesper's. Consecutive repeats still count. A script beat
  remains distinct even when the words match, and a receipt cannot
  merge with an unprotected place line.
* The tests had been getting credit for a couple of phrases from
  that second copy in the log. On the right of a portrait the same
  phrases broke across a line at 80 columns. Clinic advice now
  leads with the patch. The invitation to sew leads with the fact
  that everyone sees the pattern.

### Shared swatches

With the first dozen new foreground figures in the worktree the
welcome had only 3,254 bytes to spare. The same 335 colour values
occurred 4,802 times. The loaded world now shares a table when
that saves space. Three hex digits address at most 4,096 colours,
each with its own ANSI index, xterm index and exact RGB string.
The same welcome came down from 258,890 to 234,707 bytes. These
are measurements with 290 drawings part way through the work.

The header uses a key outside the picture slug alphabet. No change
to the frame or scanline limits, drawing sizes, allowed characters
or fallback to a plain plan. The door reads the earlier experimental
formats too. A malformed reference invalidates its own drawing.
The full welcome must still decode to the exact shipped pictures.
This is experimental wire format work for architecture §5 review.

### In the foreground

Architecture §5.5.4 and entities §1.8. The first cut placed people
in actor id order. A closer person could disappear, a passer-by could
change a worker's clothes and two identical orderlies could crowd the
doctor right out of the picture.

* The new foreground takes the speaker first, then the people closest
  to you. No stencil appears twice in the same picture. On the plan
  below it every disclosed position is still drawn. That map now gets
  an optional `relay` mark on actors seen by scouting alone. They can
  appear on the map, never on a card or in the cutaway.
* Twenty-five more hand-drawn figures have small and full poses.
  The door gets one pose from the current public observation, or uses
  the presented class. The same cover gives the same figure. The
  server ties Dolf's glass, Vesper's screen, the orderly's tube and
  the commuter's ticket to the action you're reading. The clothing,
  mask and tools of a worker are part of the drawing. No sign is lost
  behind a head. The pictures move with your actual steps.
* The disappearing sitter test previously expected a journey to a
  vacated seat. It now checks both a successful approach and, after
  a move, a stop within one step with a reason. No chase through a
  wall or automatic conversation with a replacement.

### The door I asked for

Game §5.6 and architecture §5.5.2, for adoption review. On the third
walk E favoured a resident at the Plaza gate and a runner by the radio.
The test for all the posted walks had missed each of those approaches.
Added those exact positions as well as a moving approach and a return
from a live freight menu.

When you walk to an exit on the sign or follow a public mark there,
E can pass a bystander to take that public exit. It still costs a key.
It can also pass a nearby cabinet inspection on the way to the fourth
lobby door. It cannot pass a transaction, an inspection underfoot,
salvage, a prompt or a job interaction.
If the sign is for a speaker, it breaks ties only between people and
objects already in talking reach. Looking at someone by hand still
works. Your choice is tied to this session and tile. It survives the
stamp on the form, clears when you leave and grants no sight. Ordinary
unguided steps and standing directly on exits keep the same rules.

Vantongeren's card now gives directions back to the Row from every
charted detour after leaving the Hall. This also fixes its absence at
the street gate in the Terraces. The freight limit is still one
introduction for the character. The gate quotes the wait beside the UTC
stamp so you do not have to reconcile two clocks. At the lobby, the
directory points to the closest of five public doors. Interchangeable
entrances must be individually listed and validated against one
unrestricted room and landing. The single return stays on the west end.

### Walk with me

Game §§5.2 and 5.3, for adoption review. The Kestrel Mule is easy to
like until you have to turn round. Trial change for following units.
In a quiet stretch of the same safety class, a deliberate step back
into your own following unit lets it step into the space you vacate.
Both steps must be legal. Neither crosses a corner, skips a body,
ignores a private threshold or rides a movement cooldown. No giving
way on hazardous tiles, in open ground, while fighting, on hold,
during an order change or on a live cable. The unit spends its
own time at a walk. This does not move somebody else's drone.

The old greedy four-way follow lost ground against a controller
walking a long diagonal at the same speed. Take the controller's last
square if you can. Otherwise take an ordinary eight-way step, with
the NPCs' bounded route search if the way is blocked. No sprint,
recall, skill, attack, scout or control-range concession. A command
to hold, an order to reach an objective and the rules for crossing
from one street to another haven't changed.

### Things you trust to come back

The controller in O uses the same item drawings as the bag and the
shop. Eight models now have distinct silhouettes. See condition,
deployment, link, control radius and tool on one card. The link calls
out a connected Relay and the remaining combat wait on recall. It
does not name someone else's runner or report a remote position.

At a branch the sliding tray accompanies both balances, the amount
available to move in the selected direction and the outstanding clone
debt. Both prompts name the direction again. The confirmation names
the actual amount moved and the balances. Impound and market
collection have their own instructions. No change to a transaction
amount, risk, range, charge or ownership rule.

### The parcel comes to you

Game §9.4 and entities, for adoption review. Stairwell C's shelf now
slides forward on the existing release. E takes the parcel beside
the open hatch from either approach, including the loan jack side.
The doorway itself still works as before. J still uses the loan.
The new content switch requires a single instant fetch on a shelf
adjoining the preceding linked mission release. Both the shelf and
release must be accessible. The parcel is still bound to the job.

After a pause long enough for the mechanism to reset, the collection
stage formerly left a caller unable to operate the lever again. If
the door closes before pickup the same two releases now work for the
holder until pickup. The ordinary channel, interrupts, cost, sight,
permission and write commit still apply. Opening the door again
creates no new receipt or item. A stranger who walks up to an open
door gets no credit. Tested both routes after the two-minute reset,
an interrupted pull, failed saves and a second caller at the tray.

### A right of way

Three pieces of working architecture in Clinic Row occupied previously
open ground. The dryer cut off the Warden's bounded way back round
the pharmacy. It also left a three-person firing drill with room for
only one person. That drill now checks its full complement before
taking a shot. The tram shelter and eastern pipes closed both of the
other alleys used for the S10 duel and patrol test. Repainted all
three to leave both approaches open. One of the four wandering
patients starts in the queue by Complaints. The other three start
clear of that desk. Same patrol, same bounded pursuit and turn rules.

At the terminal floor the sign for a fall in the Terraces could be
one past the end of a nominal menu page. The diagram fits every
street on one page. Page Down now goes to the last sign, Page Up to
the first. Both moves are still selections, never travel.

Updated the tests for the first turn along Clinic Row, the number
of real counters, named shutters, a common construction boundary,
and the new dialogue conditions. The service fixture was cloning
the drawing and circuit of the hatch into a different cabinet. It
now clears the depiction along with the controls it replaces.

### A call after the reading

A commissioned cell survey should record the reading, even if a
public phone is at that address. E takes the reading first. After
the write succeeds, E dials. A failed transfer leaves E for retry.
The map and the action share that decision. An open encounter or
a training entrance still comes first. This does not make a new
permitted link, charge, time limit or survey target.

For this branch I ran the E/J input matrix in a separate extraction
of 5e7176d5 against its original game and content. Its 11,288
outcomes give the unchanged earlier a992dc7d digest. I then ran it
against this branch. The first comparison found **four** unwanted
changes to a jack beside the pharmacy. Moved the counter west one
tile. Kept the former position in the comparison. A second run
covers 11,456 outcomes, all 11,288 old cases plus 168 more around
the laundry press, test glass and new counter position.

The additional pin in test_interaction_focus checks the complete
new outcomes (8a914a60) and also, for the old case set, checks
every J outcome and E body, presence, travel and waiting result
against the independent old run. The latter are identical. In 1,894
old E cases one or more of handler, pending write, text or menu did
change. Most are calls on public cells, the rest are the new street
voices, counters and notices or the new blank writing controls on
a board. The comparison checks the new names against their actual
speaker, object, person or destination. Labels and verbs include
boarding and the state of doors already in sight. No original pin
or historical approval was overwritten. All changes remain subject
to review.

### Read it at the door

At the terminal floor I kept losing the address just as I got
within range of the person who could help me. Keep one short job
line on the seam between the floor and the log. It takes the
objective out of the side panel on short screens or when that
space goes to a crew, fight or train. It follows the active stage,
including quantities. On tall screens the side panel can keep it.
The key row names the next act and the binding that really works
here. Go that last step with the walk key if you need to. It stops
offering that step once you are on the mark.

Keep Vesper's name in the spare space beside her when the counter
or a wall gets in the way. The street guide's first page gives
the incidentals their meanings, including the protection of a
Pocket, the hardware and the speech marks. The next page shows
how to find a door, ride, speak and check your way back. The
complete binding list follows. This replaces the old help order.

### The city looks back

Civic has your picture. At the Meridian jacks the plate on the
Warden desk shows the name and the seconds left on the caller's
own heat. It can only come up with the live hardware in view. The
status, the personal record and the street share one server clock.
Only the caller sees their own countdown, even beside another runner.
No new records, pursuit rule, location reports or changes of duration.

Heat alone no longer takes the place of the street or keeps you
from checking a sign. Actual danger does. Keep the threat words
up even on another page. The registry warning inside the
Ledger, the face above the fountain and the slip printed at the
chair should read as different parts of the same visit.

### Holding fire

Toll's companion looked like a fourth enemy in the fight. Bright
hostile tools, bearings and a sight on the open floor distinguish
them now. The combat panel has room for a full name. Even a small
terminal can still lead with the actual trigger. Only an aimed
shot leaves a hit or miss on the sight, only until the current
weapon cycle ends. The ordinary log still has each result.

When the target goes, a held trigger falls silent during combat.
It cannot turn on the next machine or a bystander. Table-driven
partial receipts give the first and second confirmed falls each
a line of their own. No delay in a fight. A refused write has no
such effect. The finishing notice and combat rules stay intact.
Grades two through four get their own notices. The grade
five promise and the ninety days remain separate.

### Read it with one hand on the glass

The practice sheet, the cabinet latch, the Halo and the Ledger have
four public contact marks. Any core may name such a seal. The marks
can appear on entry and inspection, separately from any real data
or control states. No character need have entered the core before.
Rework the hand at the terminal floor and keep the compact drawing
on a tall narrow screen. Try opening the file from under the wire
as well as breaking it.

Carry the caller's location, safety and the current alarm through
selection. Keep the shot, damage, phase and selection in the choice
check. Like a latch nearing reset, the two Tripwire countdowns can
tick in transit. Both formats are anchored to their entire lines.
The test delays a choice through part of a volley, sees a cast
interrupted, recovers and copies the sheet. No new terms of
consent. Selecting the second entrance still takes an explicit
choice. The plain route still refuses dangerous feedback.

Two corrections to the earlier #350 wording need sign-off before
adoption. A zero-trace practice wire is spent after its last hit.
The Turnstile can refuse you the way forward or access to a source,
but the route back stays open. It knows if you used a key. The
ordinary wire that adds ten trace points a second remains dangerous.
The three-frame transition runs up or down the divider. This
replaces an empty return grid and an entry caption which could
cover the caller. The real street and the real numbers are in
place on the first frame back. This changes presentation and
publication during those ticks, with the same escape channel,
interruptions, subscriptions and disposition of the physical body.

### One copy for SPARES

Toll left the desk wishing the question led somewhere. Ask Bea
about the drawer after handing over the envelope. She gives the
caller one space. Leave her a copy of the first wages, the print
from the practice wire, either photograph or a complaint about a
missing memory. Only papers in this life are offered. The clerk
now returns the blue carbon. Bea tears a claim ticket in two,
keeps half and knows what went into the drawer on a later visit.
The caller can keep the space open indefinitely. Neither money nor
a game item ever changes hands. Reprints keep the private record.

An optional `follow` names a direct question on this speaker. It
offers one more exchange on the same connection. No nesting. Each
page still fits the smallest terminal and each key belongs to
one answer across both pages. No change to movement or Esc/B.
It's possible to remember that a question was asked and withhold a
second street invitation while still offering the conversation on
a future visit. A choice needs the right live page, a reachable
speaker, the existing eligibility checks and a successful save
for a personal answer. The choice is private. The three public
stitches have no such follow-ups. This extends the conversation
contract in entities §1.11. The Hall's standing signs can now
reflect a saved answer too.

Give Dolf a moment of recognition with a Hardline, let Vesper see
the corner of the clerk's note, and keep the first line of the
Ledger receipt true on both routes. The laundry hand explains her
signal even to someone who has already sewn a square. Let the
technician recognise the trace without suggesting the experiment
the caller might just have finished.

### On the back of the card

The rack tells the caller where to try. The address, current
standing and invitation sit under Card on the character record (P).
Show it with E then I at a posted contact, once. The seal is the
one you saw in the Hall. The paper shows the trace of the encounter.
Someone with an Unmoored card can now look at the pinhole for
themselves. The drink on Vance's word is a cap of tea, served there
and then. It confers no effect or saleable item.

Use eight people or radios a low-grade character can reach. Some of
the original recruiters still have no post in this part of Karst.
Don't claim a person is at a location through a sign. The physical
invitation needs direct sight and ordinary conversation reach. Where
the Mark closes a question it also closes the invitation. The
Ferrymen's number is on the radio menu. Membership, standing, price
and service rules remain separate.

These are proposed additions to entities §§1.11 and 1.20. An
optional introduction names a speaker in the issuer's faction,
a private reply, an address and two notes. Add the choice to the
signing player's progress on the same save as the standing. A later
choice at the rack uses the ordinary settlement with the identity
update. The once-per-account limit stays on the account. Neither
standing nor an old account's card proves that the current
character took it. On a pre-experiment save there's no new
introduction for a previously taken card.

### Read your body

The record has four new prints at two scales. The rail and the
shoulder that takes the weight. The jack under the Ghost's ear. A
frequency in the Cantor's jaw. An Operator's two raised fingers and
a drone about to obey. The card, band where it fits, personal
record and next decant use the same print. Pick the largest whole
one that fits both axes, including in a tall 80-column window.
Explain signing a blank band where you actually sign.

Show the origin next to the figures from the rules. It's the
template's history, not an assignment of past identity to this
person. An optional short line on a character start supplies it.
The existing opening script's template details now apply here.
The first matching line can depend on that caller's saved lesson
facts. Someone who skipped practice still has a physical reaction
to the print. No new lesson, acquisition or reward. Give the
Operator the actual contract premium in the choice text. These
are presentation and content contract proposals under the bible's
§8.1 and game §3.2.

The four records, practice and skipped readings after a reconnect,
band input and the rack are exercised at the minimum, narrow and
tall, 100 by 24, 120 by 36 and 132 by 50. The 317 public drawings
currently fit in a 251,539-byte test welcome.

### A disputed bowl

On the third walk Vesper said two hundred and the paper said
two hundred and twenty. Quote the actual base and the difference
from the solo offer calculation for an Operator. The extra twenty
doesn't affect XP or standing (game §§3.2 and 9.1). No payment
change. A filed job for which this reader never qualified now says
so. Only the people actually paid see Paid. An active sheet can
show progress across stages or targets without saying an instant
action takes zero seconds.

The signing can supply a short line for each current stage and a
sealed version of the illustration. Vesper's directions in pencil
point to the slot, the drawer and the minute on the Ledger before
those clues pay off. One disputed ration on her offer, both charges
on the slip once the assignment is complete. These are ordinary
public pen drawings. The state of the particular job selects one.
No new fact or action is transmitted about somebody else's work.

Under UI §11, try a miniature on a one-page, untimed signed job.
The optional stub carries only the same text with its paragraph
boundaries. On a tight page fit it without the picture or keep
the paged list. The instructions to fight the drones take
priority at 80 columns. The notice comes back once they're down.

The price, personal receipt, presentations and introductory records
passed 69 checks. A separate set on work boards and keymaps
produced 74 passes and four old HUD hint comparisons. See the
final verification for the later disposition of screen baselines.

### Through the square

On the way to a mark, sign or person, > changes your pace. Esc
stops you. Normal movement, an action or opening help still takes
over. This is a new binding on both keymaps, replacing the earlier
experiment's any-key promise. You can spend stamina to shorten
an uneventful trip, at the risk of leaving a drone behind or coming
into a fight winded. It is your choice on each walk. The first
step you can't afford drops you to a walk. Your regained stamina
stays yours until you ask again. No simultaneous run across a
door, activation, saved preference or movement time change. This
uses game §§3.1 and 5.2 including the water, shock, modifiers,
load and obstruction rules. Still at most one guided step per
published tick even with Sprint Legs.

In a deterministic comparison on a new Hardline with live residents,
the four walks after leaving the Hall, ending beside Vesper, took
44.6 seconds of movement. Asking for a sprint once per walk made
that 34.8 seconds. That excludes the time between walks. Both
reached the same four stops at 80 by 24, 120 by 36 and 132 by 50.
The tests also cover the water in the Plaza fountain and stopping
on a hit, a disconnect or a local key, at both speeds.

Both choices at a fork stay on the key line at all sizes. A latch
you can work with your hands used to say "hack" on the large
display. The vi test now reads the actual keymap in the welcome.
It checks both times and the objective in the new composition and
retains the old rendering's own reference.

### Walking without republishing the whole street

The eye and plan are live at ten ticks a second. I measured both sides of
ordinary movement before tuning, then replayed the same inputs and compared
position, encoded frame bytes and terminal bytes every tick. With the
headless player harness, I sprinted, walked and changed the plan on the
Plaza, Sodium Row and the Tin Halo with fresh and complete memories, at
80×24 ANSI, 120×36 256 and 132×50 RGB. Across all 858 ticks (726 redraws),
no byte changed from 324d4c15. The summed server work (step and in-memory
commits) on this Windows host fell from 21.1 to 12.6 seconds. Timing is
diagnostic, with one active player. It is not the multiplayer gate.

* Keep a private last survey. Copy old rows for the writer, cover what
  just passed from view and resolve live ground again. A new memory,
  camera or district starts clean. Learning a single withheld cell, even
  outside the crop, can change an entire sign, ring or shop. Only reuse
  the artwork mask while that knowledge stays the same. Tile names still
  require sight this instant. Another survey rebuilt from scratch at each
  step is a regression oracle, including a changed wall and a scout.
* Measure integer-led JSON rows through the encoder in one call. Keep the
  same choice of patch, nonfinite checks and frame limit.
* For ordinary radii, invert the existing canonical integer sight lines
  once into an immutable table. Every blocking cell still gets queried
  against live doors and geometry, even in another wall's shadow. The
  table holds offsets, never world data. All larger fields still use
  individual rays. Test against the independent pre-S43 rays on each
  side of an opening and closing door, edge cuts and interior views.

211 tests passed across combat, view deltas, P6, stale memories and
sight. The old 12 P6 visual baselines are a separate review.

### Rules, traces and pictures

I compared the old P1 projection at 5e7176d5 against gameplay after
69d05806. The full new reference includes even word changes in object
parameters and all 310 cell badges. No filters added to the projection.
A second independent hash, computed on the old and new documents, pins
the following unchanged parts across future deliberate refreshes.

* All 40 positions and outcomes of the isolated walk and all 17 tile
  rules. All ten map dimensions, spawn points, safety areas, sight
  radii, exits, state overrides and layouts.
* All 11 sector graphs, access, trace, uplink and core assignments. Only
  the new badge and stamp fields and five phones differ. These are in
  the full reference along with all new geometry, fixtures and charting.

| Map | Different base cells | Other changes in that projection |
| --- | ---: | --- |
| Meridian Plaza | 396 | Same fixtures |
| Precinct | 0 | Public chart |
| Central Tram Hub | 392 | Chart, closures, office, food, recruiter desk |
| Sodium Row | 0 | Five orders and two conversations |
| Tin Halo | 0 | Chart, Ferrymen contact and drinks |
| Block Street | 1161 | Chart, laundry press and grocer |
| Lobby | 231 | Chart and two conversations |
| Clinic Row | 434 | Chart, notices, desk and pharmacy one step west |
| Vat Row | 900 | Chart, return glass, clinic and boundary |
| Wake Hall | 180 | Chart and Vantongeren's desk |

These counts compare map cell types. A counter gaining a service or
becoming a public fixture can also change play without changing a cell.
The prior E and J sweep and the tests of the new interactions are
separate evidence. The reference does not include dynamic residents.

For S43, keep both the archived capture and its later approved changes
untouched. The separate [experimental overlay](street-views.json)
can only change the two view digests. Twenty reconstructed idle and
walking scenes on the new server match the old actor trace, HP, inputs
and successful movement exactly. Eight even keep the old emitted frame
hash, despite the new full view body. A delta need not repeat static
information. The 38 foundation and S43 output tests passed.

### Stopping while a city is loading

A real first copy and validation on this Windows host could take longer
than the two seconds allowed by the existing SIGTERM regression. It failed
on the original branch too. A larger art library only makes the problem
worse. Cancelling during preparation now stops at a file or phase boundary
and cleans up only our unpublished staging tree. Once publication starts,
finish the swap and version write. Don't roll back a published world.
Create each parent directory once during the copy.

Until publication, a cancelled start uses the session-only Core, the same
credentials, stop latch, writer pump and ordered close as an ordinary
shutdown. No listener, world reconciliation, heap freeze, tick or character
saves. Its status has no content hash. After the swap the normal world path
still handles a latched request. No new signal handlers, partial admissions,
migration policy, copy bypass or change to the shutdown deadline.

The original two-second test passed unmodified (0.32 s call here).
Two new checks interrupt the second file of an upgrade and request stop
after rebuilding the world. Check the old version, local text, secret,
writer close, retry and release of the lease. Lifecycle, review regressions,
S47 live writer and heap checks had 30 passes and one platform skip.
This measures response to cancellation. The three-second start budget
still needs its own measurement.

### Keeping the drawing still

Skip a row when its two neighbours, warnings and sight have nothing
to change there. If only sight changed, draw only the edge. Reuse
the hue and lightness of the xterm cube and skip unchanged runs of
cells during output. These are comparisons of immutable cells and
measured rows. The last corner and wide glyphs stay protected.

Repeating all 18 walks after this work gave the same 858 position,
protocol and terminal comparisons as 324d4c15. Summed drawing time
on the Windows development host went from 14.4 to 12.6 seconds.
The large 256-colour cold crossing in the Plaza went from 180 to
122 ms for the first draw. This is still above a single tick. The
client budget needs independent evaluation. 183 street, stream,
cell, palette, typography, picture and rule checks passed, including
a new case with a wide glyph straddling a skipped span.

### Find a face in the crowd

A ward capture showed the start of the line after the ward
door had gone missing. It was a long single text mark. The server
correctly withheld it until you could see the other end. Use actual
stretches of line and separate arrows east of the door. Keep that
rule for text. The 80 by 24 drawing shows you the first five steps.
The full plan (`=`) shows the bend from the gurney. Screen tests
now read the actual tiles at both widths, including each exit shape.

A patient turned the name of the square into a rebus. Put the city
directions and Complaints above the clinic queue. They are public
wall signs under the existing disclosure rule. A row of arrows now
carries the direction underfoot. Move both arms of the fingerpost
away from the landing in Meridian Plaza.

Give the caller a pair of white feet on clear ground. Don't land
on a person, a painted arrow or a marked cell. Where there is space
under the actions and bearings, take a second look at someone nearby.
Show a moment of their business with a close crop of the face or
object and, where it fits, their position. There is room for a hat
brim on the Row, a pair of shoes on the marble, the red courier bag
and the Sablier counter. The separate `,` view still works for each
individual. Idle civilians with identical public labels can share
one count. Never do this for a caller, news, danger, focus or during
inspection. No change to sight, death or scout rules.

The three sizes here are 80 by 24, 120 by 36 and 132 by 50. Reviewed
the clinic from both ends, plus the Plaza, Halo, Row, Block Street and
Central. 45 ward, signage and adjacent-object checks passed. The S43
replay kept all 20 actor traces, inputs and move counts. Refresh only
the affected view digests in three zones. The connection welcome still
fits the original bound (255,373 bytes with 322 drawings).

### Read the cells before accepting the picture

The old screens lost their value as a default answer when the horizon,
plan, lettering, receipts, turns in conversation and the shape of the
Lattice changed. Keep testing the exact bytes of the cell and style
snapshots. The legacy renderer also sees the same named Lattice nodes,
hall fixture, recruiter instructions and card text. In that tier the
diffs were confined to those shared details.

The first refresh exposed 21 failures in assertions behind the image
check, including the missing line and people on top of the paint. Check
the exact door tile through both map scales, and keep checking that a
target can force the two surnames to stop colliding by filling the extra
panel row with a fourth person. Confirm that at two steps the node stays
in its own cell beyond the new caller mark. Retain the state, cost, danger
and fallback speech checks.

The second screen generation plus the street tests ran 524 checks. It is
a candidate update, not proof of stability. Separately checked all 283
changed style snapshots and their 171 text counterparts where present.
159 style cases at 80 by 24, 124 at 132 by 50. Every row matched its
cell width and colour spans, every text companion agreed and no glyph
occupied the last corner. Inspected selected screens and their original
diffs, including combat, truce, cards, training, travel and the ward.

## What changed after Ink

### Coming back to the same bed

[Ink's walk](walk-four.md) asks what the bed at the beginning is
doing at the end. You can now hold on at the rail before you have
a name. Somewhere behind your head a voice is reminding Bea about
her tea. When you get to the records, there's something there you
might remember doing.

After the fourth job, write that you'll be there for the next one.
Find Bea again and follow the line back up to the bed. The next
hand is on the other side of the picture. This time the band has
your name under HELD BY. You can give her the same answer she gave
when you woke up. She remembers the two little moons.

- A new fixed, passable fixture under the bed supplies the reach
  that E promised. Before signing, only read-only questions work.
  No progress bit or name is smuggled past the registration gate.
  Signing gives you a name and a record. You're still a Wake on
  a ninety-day lease.
- The nurse's reply, your signature, the second contact and your
  print use existing committed records. There's no extra work reward.
  The lesson now says when your health will come back. The two
  drawings are `scene-grip` and `scene-next-hand`.
- The new fixture adds nine places within reach to the interaction
  check at eight combinations each. The 11,528 cases include every
  earlier case. The earlier baseline is intact. In the mechanical
  data the public fixture was the only change. The forty moves
  and their outcomes are the same.

### A person at the end of the bar

One path to Vesper left Ink at a counter offering to open the
building she was standing in. The walk now uses the same public
stopping places as the street signs. They include the side of
the desk within reach of all Vesper's regular posts. E still checks
sight, distance, current occupants and who has priority. The fallback
counter says whose desk it is. The destination remains the Tin Halo.

There was a second problem. On return from a complete evening of
work, Ink was still being sent to meet Vesper. Settling other work
can replace the progress record while the first-steps lesson holds
on to an old one. The meeting now counts on delivery of the talk
page. It survives the next save and is recognised on older characters
with a committed meeting. Failed introductions don't count.

A single item for sale gets the space of a single item. See what
you ordered and what you can afford. Try a sour at the Halo, a bowl
at Central or an apple in the Terraces. There is a little of the
place in each of the nine things you can taste. In particular you
can sit down to a meal when you aren't tired. The answer still
reports what you actually gained. Buy, sell, protection and prices
are unchanged.

At Central the second and third street signs now go to platforms
two and three. The first is for tickets. On a loan connection the
district view marks the entrance. The time and trace quotation for
a release belongs inside, at the control. The manual time is still
shown upstairs.

### Finish the tune

Coming down from the Quarter Tone with the Choir introduction, Ink
couldn't get an answer from the stage. There was no surge in town.
Go to the listener first, then the stage or its public line on the
wire. Come back with two notes. It's your turn to choose a third.
The score and the sound you take away from the bar depend on that
last choice. The city event still has its own sound, its own hours
and its own part in the glasses. There's no fake surge.

### Copies you can keep

The journal has a short index, a large page for the drawing and a
way back to the source you actually saw. A kept print can show up
again after you sign back in. It can't confer a claim on a record.
When matching a file, check the character, source, scope, room and
the actual proof the existing subsystem requires. Unillustrated
and long documents still have their text pages. Nothing changes
the evidence already stored.

### People on the way home

The regulars on Sodium Row used to recite the same line about
puddles. They now have nine things to say between them. The sound
of a tram belongs in the street. What the rings in your drink can
tell you about the tram is a better thing to hear from a regular.

The scheduler shares two recent lines per repertoire per zone when
the authored odds are equal. A line counts once if anyone heard
it. A dozen unsent lines at the same tick won't displace it. Keep
the original weights for biased draws. Let a street sound
skip the last delivered line when there is another choice. Keep
the distance, rate, danger, replay, conversation and zone RNG rules.
The log captures change just the two things heard before the shot.

### Her copy

You can still go directly for payment when the third machine falls.
Try the letting office instead. Ask for the rent in writing and take
one of the two slips back to Stairwell C. Two conversations, two
pieces of paper. Your carbon goes in the journal. Mrs. Oduya cuts
a flower for her copy from the silver paper round the pills you
freed on your first job. You can go back and see it. That is a
memory for the caller who helped. The next visitor doesn't
inherit your exchange, and an open hatch takes precedence.

The approved G1 receipt, the words of the original greetings, all
payments and the independent final choice survive. Either end can
be done before or after being paid. Neither end changes what
another tenant owes or issues a transferable item.

### Same streets, another errand

A loop to Vesper can take you past the same brass sign on each of
four trips. Change what you notice on the way. Take the parcel in
the other hand. Watch the light come through an envelope. After the
Ledger the rings on a wet bar look like two prints. You may want
to go back for the other half of a conversation. The letting office
is an option while your work mark still points home.

Seven streets and rooms use the optional `when` on a local observation.
Apply the rectangle first, then the same restricted personal conditions
that dialogue can ask about. Only your chosen line and drawing cross
the wire. The local jack can still show a real dispatch. The hatch light
still beats a memory. A person you're actually next to still gets the
first word. A short journey fits several long stretches. No new clock,
popup, reward, objective or command.

The extra reads share the per-session facts revision with speech marks.
An action still checks the live game. Test two neighbours by the same
light before, during and after a handover, including a failed save.
Test the busy corner with a change of state and repeated redraws. The
content validator rejects conditions about a stranger, unresolved
replies and items, imaginary stages and combinations with live fixtures.

## What changed after Wick

See [the fifth walk](walk-five.md) for what happened in the ward and
at the pharmacy. These decisions are specific to the experiment.

### How to get back

`64b8defe` gives someone with a name a way to walk back up the ward.
M, W opens the posted stops. The west room lists the rail, the doctor
and the rack. To the east, the jack, nurse and exit are each added only
when their tiles are in the caller's own memory. This is information
about a *place*, never a report of the person being there. No new
public ground. The room still has to be explored. No route round
the first visit or the decant record.

A previously seen door can inform the route as far as its threshold.
The server cuts the planned steps off before a crossing, including a
diagonal across a corner. An actual opening on the caller's view and
the usual collision, sight, stamina and safety checks still have to
allow the next step. A gap in memory still stops the walk.

A directory entry on Clinic Row used to land one diagonal step from
the door. One Up was a wall. It now gets you to the threshold. Only
when the counter is on the view may the walk continue to it. Stand
square, because a diagonal can put the bank and surgery both in reach.
The guide uses no live position outside the actor's sight. You still
have to open the shop page and make the purchase yourself.


### The bedside and the bar

`0a4c0a34` lets the caller see what they are doing with a thing.
Hands on the rail, patterns in glass and squares of cloth in the
quilt are personal observations. Nobody puts a voice in their mouths.
A voice over the line is still someone speaking. You can go back
through the log with Ctrl-P. The doctor introduces the word Wake.
Bea sends you to the rail by the vats. The next step in a promise
gets priority over an idle glance.

The miniature next to a conversation is one of three cuts through the
actual drawings. Keep features like a brow and a mouth together in
eight or ten lines of type. If there is too little space for that, let
the words do it. Study also has a six-row cut. There's no extra trip
over the wire.

`1b52d306` covers two things the rail changed. You start beside it,
with a real action, instead of in the empty part of the ward. You can
still try the old first step there. In a seeded test world the space
left for salvage also changed. A piece fell within reach of the jack
station. An actual harvest gets E and J reaches the terminal. The
test now plays it both with and without a piece. The order of
actions did not change.

### Which verb

`39af9ed2` names the cost of breaking the truce without opening with
an instruction to fire. The next move with a baton is a strike. A
question still in your old papers reads in the past tense when you
have settled it. The pills and the rent are connected by a name on
the street. The timer at the other end of the street no longer needs
a second line. Run the normal clock across ten, nine and one second
and check the service and the actual line on the glass.

Spending a point used to hide a little movement in a skill. Show a
sliver. Format derived values without machine precision and make room
for the result alongside the way back. Keep the deletion key visible
at the other end of the line. No change to skill calculations, costs,
combat timing, protection or deletion checks.

### Renewing the proof

When the ward acquired a way back the apartment fixture still used a
piece of the hall as a bedroom. `43fb6684` keeps those directions
off that test floor. The rest of the real hall and its signs stay
in the validation run. At the end of this stage all 42 checks in the
housing selection passed.

The walk back, the new bedside, a word in the cost of a truce and
the smaller faces change the cells we expect in the tests.
`56c11d7b` records them. I checked the changes in 93 style screens
(49 small and 44 large) and their 83 text partners where present.
I also checked widths, counts, colours, controls and the reserved
corner. In the last six Lattice scenes only the map moved, on 14 or
22 rows. The trace overlay for the historical S43 publishers changes
again for four scenes. The keys, successful moves and actors still
have to match the original evidence.

### Walkers on the wire

The entrance to the Precinct went blue on charcoal in the 16-colour
terminal. The caller mark was gone at any core. I was looking for my
next step just where I lost my bearings. `571f5b93` keeps the bright
letter in the owner's paint. Keep the runner at the door, put the
other runner beside them and make room for the line. Leave even the
first bank a row for its names. Where there's room at the end of the
last bank, give the tier of the core and the key to inspect it.

At 84 by 26 the old screen actually lost the link from Nave Node to
the Core uplink if someone else was at your stop. All three tiers
failed. One more column to the left for that pairing and the line
comes back. Tests replay the same terminal over all eleven sectors,
including the hidden routes discovered by this caller. Test the
door itself with two people side by side. Keep the glyph, link,
style and caption assertions from all four earlier sizes.

### The bar under the bar

One more trip into the Tin Halo core. The first look is a plan of
the place upstairs. Give it the ring, the hanging chits, the keyholes
and that envelope between bottles. Read the jobs backwards. Look
through the wood and see the signatures that accumulated on the other
side of it. The Civic Ledger keeps a different set of things.

`b6aad354` adds nine unlettered cuts to the public plans. Priority
stays with the people in the room, the switches, the file, the alarm
and the music. No private core, descent or false name acquires this
extra information. No hidden file or contents on the drawing. The
four place lines in the Halo change, including the arrival logs.
This revisits #350 and needs approval before adoption.

A file on its own, clear of ICE, can give you a price before you
move a finger. The server quotes the duration and trace cost at
the time you look. A program may run out, so quote again when you
act. Keep the nominal charge and show the difference at inspection.
The lock, trace rule, receipts and clock are unchanged. After the copy
commits, your shelf remembers. Only your own receipt can change that mark.

With these nine prints the old indexed album would have left just
556 bytes of a 256 KiB local connection frame. `ec2dab6a` writes
each drawing name once and groups the version with the common inks.
The new reader still understands plain pictures, individual scans and
the earlier indexed album. Check conflicting names and ink before use.
For these builds use a matching client and server.

In a fresh headless connection all 340 drawings went out in 250,861
bytes including framing (11,283 spare). All decoded exactly. The new
test leaves 8 KiB for variation and keeps the existing limit and
fallback. The 220 focused checks included four sizes of room, first
with the ordinary trace cost of 10, then with Nobody running and a
cost of zero, then with the copy already made.

## Under the chalk line

After [Lilt and Clamp](walk-six.md) I fixed some things I couldn't
see in the short walks.

- `3dd64c94` keeps a visible pharmacy till from taking over the
  walk before you're through the door. Test the trip from one shop
  to another. At the smallest size, say which Row, keep the loss of
  work on the truce warning, and fit both ways out of a receipt.
- `63f963e8` tells you when to try the clerk again if Warden heat
  is the only thing stopping you. It gives the personal line on the
  street priority over a Choir Surge. Both the Surge and the Curfew
  really were happening together.
- `3278c91b` tells the *second* courier what the switch can do for
  them. Both work orders can use one physical hatch. Each runner
  must still do their own work.
- `f7746321` closes a gap between the door and the server. Two keys
  in one tick, E and Enter, could open a room and a chat line at
  once. The door discarded the prompt. The server waited for it.
  The room now owns the keys. The native script also waits for the
  menu itself along with the exact words of the chosen row. The same
  words can occur in the plan behind it. Check full replies across
  portrait blocks as well as borders.
- `ca25486c` restores the two-row budget for the Block Street
  arrival. Of 11,528 approaches in the interaction comparison, one
  landing log changes. Same selection, same effect. The synthetic
  clinic in the safety test gets its own clear counter off the
  approach to the gurney.
- `cd2cfbcb` distinguishes what you told Vesper from what her
  equipment found out. It gives the paper flower its own page and
  stores the print order alongside each caller's saved exchanges.
  Otherwise a restart put Lilt's final receipt between two earlier
  ones. Old unordered entries have a stable fallback.
- `46f2cfb5` keeps a cropped plan in the room. When I signed in on
  a stool I lost the booths to three blank rows. Use what's already
  on the chart, in sight or in memory. Keep the two rows of warning
  and leave a plan that fits alone.

The S48e native acceptance at this point used the smallest size
and basic colour. Both routes passed on the actual NetBBS door.
See [verification](verification.md) for the limits of that evidence.

## Out on the glass

- `1c202053` fits eleven more pictures in the existing welcome. Two
  six-bit digits now identify each colour of the shared palette.
  Keep all the older readers, the framing ceiling, the bound on
  expansion and the 8 KiB reserve. With the new illustrations the
  previous packing left only 5,843 bytes free in the measured case.
- `261cc861` gives the House Lights core a circuit, six miniatures,
  a drawer of letters, an apprentice's first test and a press.
  The control already had a real counterpart upstairs. The three
  short plates go through the ordinary timed action, trace,
  interlock and commit. Each press starts a new minute. The stage
  circuit keeps its own thirty seconds. Neither is free text. The
  guarded room can still lie and loses the identifying drawing.
  The native S48e runs at 132 by 50 passed here.
- `ac08bc84` makes room at a staffed counter. If the caller can see
  a worker and every customary place is taken, try the side. The
  step must still be legal, safe, public and within reach of all
  the places. Both ways to Vesper work under contention. Neither
  talks for you.
- `008f8c36` ties the key on a sign to the same E choice the service
  would make. This matters at the rack and where the record and
  jack overlap. The Unmoored recruiter now says "twenty-four" in
  one word. The recruiter's claim is their own, from
  [the pitch](../world/02-factions.md). The runner's "Was a
  runner once" still belongs to the later shutter conversation.
- [Fuse and Pin](walk-seven.md) found the full counter, the rack
  and another problem. Neither the runner nor the old shop names
  on the map reacted quite convincingly to the new words.
- `a270773a` gives the runner something distinct to say for each
  plate, with an extra question about the work after going in.
  Their greeting and speech mark can see the same lettering as
  the caller. No accusation or identity. A current sign in direct
  sight turns the other public names to chalk. The close view of
  HI MUM has white tubing on the small screen. The bottle line
  lost its extra words to fit the 53-cell minimum composition.

## On the same tram

Lilt and Clamp read different pages at the stop and got on together.
Both saw an empty car. I went back to
[the earlier proposal](../design/proposals/tram-ride.md) on this.

* `d4a2a25e` fills the car from this departure at this stop, after
  applying the hold. A seat can empty and fill again on a disconnect
  and return. Use connected callers actually in transit. Apply private
  and mission tests both ways. Old terminal names, targets and private
  associations have no place here. A public Mark does. The name strip
  shows whole entries and a count for overflow, Marks first. Up to four
  people appear in front of the glass.
* `6ea05317` puts ten seconds of the actual journey behind the seats.
  Two compositions of the carriage. Five strips of city, spooled in
  a different order each way on each line. Look at the kitchen again
  on the way back. The carriage uses only already measured cells from
  the scenery. No clock in the client. A late ride is the same ride.
  I increased the server's one-time zlib packing from six to seven.
  On this tree it saved 544 bytes across the scans at a cost of
  about three milliseconds when making the album. Going to nine
  would have cost about 23 ms to save 1,004 bytes.
* `95cd5507` brings both split flaps within the centre cut. They
  say which gate, then the destination, LAST CALL in the final ten
  seconds, or HELD. The real seconds are on the gate and at the side.
  A 94 by 29 terminal lost the entire right board on the first attempt.
  The revised shed has both, even at 80 by 50.

The shared car takes T2 and T6 from the proposal. We keep the original
90-second UTC timetable and ten-second ride, exactly one destination
and the existing arrival message. No additional riders appear as
flavour text. The car doesn't have a people menu.

## Two wages, two evenings

[Walk eight](walk-eight.md), kept in `65c6807d`, is the reason for
these changes. I played four jobs as two people sharing the work.
The difference between looking at a board and taking part became
painfully clear. Both people had to be able to make a decision.

* `083d91ab` keeps forward selection on a visible threat after
  fire breaks off. One of us nearly shot the woman at the letting
  office. Keep the deliberate reverse cycle through other people.
* `78f0d466` puts names, the brief, personal terms and a way to
  decline on the same paper. C with nobody to invite explains G.
  Two simultaneous offers of the same job bring up the same
  proposal. Seeing it is no signature. The proposer can start only
  once all have agreed. A paid worker looking at the same work at
  the counter gets their own copy. At a distance Q then D opens it.
  The pen is personal. A helper still has no claim on the wages.
* `b9d7ff65` distinguishes the person with the parcel from the one
  without it. You can speak to someone while waiting for the
  carrier. A second worker may take a spare if the terms permit,
  including from the sliding shelf. Recheck access, eligibility, reach
  and the latch. A spent order cannot supply a second wage.
* `cddb54eb` changes the three Wake Hall departure references. The
  floor, route and corner stay the same. The record counter offers
  E to read and J to practise. I checked the text and style changes
  together.
* `57405bc6` gives a crew a place for each member, an invitation
  and an honest reading of a guard's time. One person appeared
  twice on the old small screen. The finished step still determines
  credit. No guard reading through a beacon or across the wire.
* `b3a0fa2e` makes space under the Civic Ledger circuit for the
  print. In smaller windows a line stays with the room. When the
  two public lines are enough, it says so. The job still works in
  a smaller terminal and the journal keeps the copy.
* `4e632a0d` gives the runner a memory of the lesson once the
  street returns to the shop names. `bd473e4f` lets the pupil hold
  the letter up. In one place it fits SPARE. Move a little and
  PARTS comes together. The gap on the plan stays open. I checked
  two sets of eyes on it while someone else operated the press.
* `a8cbf6f1` answers the invitation over the fourth slip. There's
  a chip on your cup and a stain across both signatures. The knock
  goes to the test glass on Vat Row. You can bring the answer
  home. One print at a time, only on settlement. A declined write
  leaves the invitation open, even at 80 columns.
* `00c99182` puts the cup inside the same limits on both Pythons.
  On 3.14.10 with zlib-ng, compression level seven had left 7,994
  bytes in the login frame, below the required 8 KiB reserve.
  Level nine left 8,814 on both runtimes before trimming. In seven
  timed repetitions the median extra one-time packing cost was
  16.4 ms on 3.12.10 and 15.1 ms on 3.14.10. I removed 1,824 bytes
  of solid, empty margin from the two prints at the photographer's.
  I checked 306 pairs including a wide name. Both photographs keep
  all their cells. An odd window between the two widths centres a
  half-cell the other way.
* `e634a442` numbers the buildings at the near and far sides and
  takes the five street fronts down to the doors. On the south side,
  the vents and the plant pots are drawn over the public outline.
  The drawing lifts on sight of any part of the recess. The test
  tries to take the sign down, hide the exit or move it inside the
  rectangle. All three are refused. No change to the floor.
* `916083f2` records the new view bodies with the same moves and
  same underlying traces for two Block Street walks.
* `500071a3` adds the option of keeping a local visit. Gauze tested
  it across an unfinished Wake and a second restart on Clinic Row.
* `90954a6a`, `dff36db2`, `7abbcfd8` cut work from encoding the
  view, tracing the streets and saving a street you've seen before.
  The server compares all remembered tiles including terrain before
  reusing a packed chart. It keeps at most one such copy per caller.
  A door is still an exception to the wall plan and live geometry
  still takes precedence. I checked the actual encoded stream from
  sixteen callers and all 272 focused tests.
* `81defcc2` keeps the timing comparison reproducible. The original
  archive used its own game and harness for both sizes.
* I also repeated the 11,528 dispatches with the current work board.
  The change since the Block Street paragraph is confined to 72
  board openings. Each menu now has two empty fields, `brief` and
  `reading`, for switching between its pitch and a receipt. 36 at
  the Halo, 18 at the precinct and 18 on Clinic Row. With just these
  fields removed the entire output gives the previous digest
  `056549c0f2186b7a`. With them it gives `a58d53ef803455b5`. No
  changes to the verbs, labels, handlers, actions or the original
  reference. The branch continues to check the full result.
* `3ae7b325` lets the doctor use the name you wrote down. I tried
  a 24-cell name in a shared room, a write in progress and a
  refused write. The words of the page stay in the book as authored.
  The name and its added reading time belong to one caller.
  After signing, ask her to say it again.
* `5dcb7c87` includes the work board check above and the same two
  blanks in the exit fixture. 106 tests. `cb32212c` adds the missing
  true and false cases for `sign_reads` to the closed vocabulary
  test. Of 316 script and dialogue tests it had been the sole
  failure. 67 dialogue and sign tests passed with the additional
  cases.
* `f50e7228` gives Vantongeren, the porter, the vat technician and
  the noodle counter a second shift of conversation. I heard one
  line three times while I thought about my name. The same calls
  to the speaker and the same 90-second limit now pick from five
  lines. 159 checks including the full S43 street comparisons.
* I tried three ways of lettering the cables in the Lattice,
  including a plain line and a little offset contact. A strip
  between the links and the log reads like the band on a cable.
  There's a place on it for the sound of the pumps or a clue about
  the switch that operates six signs. Fifty-one contacts on the
  four opening networks. Sixteen name a street drawing. At a core
  there's also the cabinet's own seal. No new drawing in the
  login frame.
* The contents of the old mechanics comparison still match exactly
  when removing just the two new fields, `cable` and
  `cable_picture`. Same rules, movement and inputs. The earlier
  digest starts `20685203986d90fc`, the complete new one
  `de27cbb0f17d14b2`. A test checks what leaves the service when
  you stand on a live contact, a neighbour picks up a different
  line, the cabinet closes and you enter the core. At 80 columns
  both rows of links and the job mark can displace an inscription.
* `082386b3` hangs the mark among the cut ends if the last bank
  is full. A Choir Surge takes that space back. The two P5
  reference screens at all three colour depths gain exactly one
  line in a blank row, "An ear on every line. Try the operator."
  That's row 18 at 80 columns, row 39 at 132, counting from one.
  I compared every glyph and resolved colour outside that row.
  All six are identical elsewhere.
* `cc1d175d` groups large colour changes. I tried borrowing
  the unseen foreground in a space and turning a half block
  over. It saved less and changed the cells. Ordering intact
  runs by colour worked much better. The new tests force
  packet cuts through sequences and wide names, and compare
  the final pen on both full redraws and movements. 213 checks
  including the six P5 references.
* `9fa66255` adds the walking and activity meter. The next step
  was to draw the *same* street more cheaply. A cell is now an
  immutable pair. The door visits changed columns, takes box
  drawing and block strokes as one column each, and mixes coats
  with the light behind them once per pair of inks in the
  silhouette. The first 54 walks matched on every emitted run
  (combined check starts `2521a8616e90bf81`). I also replayed
  11,520 generated edits against the previous buffer, including
  combining marks, cropped wide characters and control codes.
* 465 of 466 targeted tests passed. The P6b profile wrapped
  the two-argument drawing method. Passing the new choice of
  colour order to that method broke the probe. I restored the
  original signature. Colour order belongs to the output buffer.
  The probe, display, cell and street stream rerun passed all 39
  tests. No edits to the probe or its requirements.
* Follow-up on the larger window. The short walking trial showed
  the Halo still spending time in the edges of people's coats.
  A stencil now holds opaque blocks and the positions of the
  transparent halves. Only public art fits in these eight slots.
  Look at the actual light behind the figure again at each step.
  Nothing in the stencil can indicate who is present. The door
  also remembers a bounded set of colour transitions and checks
  the changed columns on a row against sight, memory and chart.
  A second 11,520-edit comparison matched, as did 153 tests of
  drawing, figures, windows and ground.

## The person at the other window

[Ash and Rook](walk-nine.md) found a few places where knowing
what someone had done mattered more than knowing their address.

* `1139f1e8` tells the worker whose partner just cashed the slip
  how to read it. With an empty list, distinguish work on file
  from having no record. Fit receipts by cell width in the shared
  layout, including wide handles.
* `4a891c42` remembers when the caller fired at a visible threat.
  I stopped to read between exchanges. The next Tab after the
  last drone picked Ivey. Now it tells me the fight is over.
  Shift-Tab or leaving the street releases that protection. The
  range in the Hall stays separate.
* `43da7aaf` gives the two public desks a reason to exist. E opens
  the market or the bounty list. J still uses the jack. F9 offers
  services. On a guided arrival favour a named public counter
  over a chance introduction. Five stops opt in. You can still
  look straight at the person and talk. My first version took
  over the end of Vesper's bar too. The test stopped me. Four
  failures in 434 checks. After restricting the behaviour to the
  five signs I ran those cases and the other street checks again.
  225 passed, including every public walk during business.
* I checked the actual E and J dispatches across 11,528 cases.
  Just 36 differ from `a58d53ef803455b5`. Two desks, nine
  positions, two forms of E. Each used to be a second way to
  jack in. The test checks the named new panel at every one and
  still checks the original outcome through J on that square. The
  original comparison still gives `2b79824db98b01b1`. The current
  complete check starts `8bc3705e0dbfc89c`. With just the two new
  desk parameters left out, the mechanics reference still starts
  `de27cbb0f17d14b2`. With them it starts `7d5c7362b4f59112`.
* `133621f3` lets a personal reply wait for a save. Ash tried to
  take a new weight on the gurney while Rook arrived in Vat Row.
  The line didn't go through. I reproduced it at the noodle
  counter. A first visit at one end of the counter used to swallow
  S at the other. The new tests hold that write, change the page,
  walk off, take a hit, fail either write and repeat the key.
  The quilt still waits for a deliberate new key. 50 checks.
* `756d04ce` gives you the station's copy of the duty sheet. Feel
  under the seats. Clip the day passes. Take lost property down to
  the desk. On Clinic Row it's about getting a used sheet into a
  sack and a clean one onto a stretcher. Thirteen stops. The sheet
  states where someone is due. There might be nobody there. Ask
  the cook how to find the punch. When the collector is in sight
  you can pick them out first, even in a crowd.
* I inspected the sheet at 80, 120 and 132 columns. The first
  version printed its title twice. A stop shared a name with
  the ticket office. I added the tram cycle and a warning that
  people run late. At 80 columns I had to shorten the walking
  help so the extra key survived. One test read the buffer before
  its next 100 ms redraw, one read straight across a portrait
  border, and another missed the difference between remembering
  a person and waiting for someone at a stop you chose. Check
  both, even after stepping away. 287 checks, including all S43
  walks with unchanged traces and no changed references.
* Ash's first trip to the counter stopped just past platform two.
  I tried the walk with the commuters 30 times and reached the
  counter every time. I tried it again with a second caller
  walking the other way across the platforms. Ten of 32 pairs
  had to stop. In two cases both exhausted all six detours in lockstep.
  The other problem was trying to take an empty place that someone
  else reached first in the same tick.
* Where the cost is equal, try passing on the right. After losing
  a step, check the next view for a visible obstruction before
  trying a detour. The first five two-caller tests failed on the
  old version. With the change all five passed, as did a separate
  check for an unexplained refusal. Both walkers arrived on all 32
  tries with the residents moving. The timing tests also check for
  double steps and swapping places.

## The distance between two presses

[Sill's walk](walk-ten.md) exposed two moments where I lost the
sense of a person in a place.

* I came in on a second sentence with no first sentence. If only
  the last part of a speech is left in the visible strip, the door
  can set two consecutive lines under the same speaker's name,
  provided they both fit and no other entry gets pushed out. They
  keep their separate places in Ctrl-P.
* I also got a chat prompt with a walking key in it. I used the
  cook's answer at Central to repeat the mistake. I pressed B, M,
  R, 4, Enter and > at five different rhythms. Against `f9469364`
  only the one with a step of the service between each key worked.
  Once I stood still, twice I typed into chat, once I stopped on
  staff rounds. M could be eaten by the old conversation. At the
  other end the number and Enter could refer to different choices.
  In `2cddb396` all five walks started running towards Gate on Three.
  Only those short local routes can wait for the corresponding
  pages. Check origin, row, place and revision. Drop the keys on
  interruption. The service still decides where you can walk.

Losing the body was easier to understand than recovering the kit.
Show the caller precisely which claim the service will accept and
give both clocks if another claim gets first turn. Don't talk about
a crew turn if nobody had one. As in the market, a second ticking
down on its own doesn't invalidate an otherwise identical choice.

## You can put that in the drawer

I wanted the next trip to the Hall to contain something of my own.

* The Quarter Tone has a number on the wire. Knock on its glass.
  Without the Choir's card you can still take two notes off the
  Stage Feed and try a third with the listener upstairs. Sing high
  or come back down. Make a separate decision to send it along the
  wire. Call up the ward in Vatside and stay on until you hear it
  come back. There is a place for the tune in Bea's drawer, and
  under the right circumstances you can give it to the next bed.
* At Complaints I could ask the clerk what was missing. Now I
  can try Lost property on the Core. Take the answer back on foot.
  The most you can do about this sort of memory loss is share a
  cup of tea. Lost property also takes an interest in the fate of
  a single glove. Try it before, during and after a search.
* The calls are personal. Neither conversation writes into another
  player's history. The two lines use existing public addresses,
  fixed views and ordinary dialogue rules. They cost no new pictures
  in the welcome frame. Check each of seven answering lines by
  address and recipient. Remove only the new dialogue and face stamps
  from those two addresses and the mechanics comparison again starts
  `7d5c7362b4f59112`. With them it starts `efb2b5082a71d249`. The
  city and forty moves still match `5e7176d5`. Give the labels in
  the Lattice the same whole-word treatment as street signs.

## At the board

* At the market board E opens the listings, J still takes you to
  the wire and F9 shows the other services. Keep all three within
  reach when you're on an errand. Show the walk to the Plaza for
  the Ledger, but if you are actually at the Halo board let the
  job tell you about the path you're standing on. You still have
  to reach Records.
* Give the lot a face, including in its old owner's history.
  Put the bank and the terms where you can see them and show the
  controls for the caller's side of the transaction. Preserve the
  confirmation and the service's check on the price. Use the actual
  bid, hold and sale. The planned population switch for auctions
  remains outside this experiment.

## What Reed and Tack changed

Reed took a cup from Complaints back to a real place. Tack got as
far as the last point of health in Wake Hall, where the drone
was still telling him how much damage it did. At the same time
I had both sets of keys in my hands. [The walk](walk-eleven.md)
makes a good test for what the house should tell each caller.

* Give the drone its safety stop. Leave the shock and the
  interruption. Report only health actually taken. If you hit a
  quick key with a pure instant heal on it at full health you keep
  the dose. Explicit use from the bag still works.
* Let the clerk remember if they told you about the cup. When two
  callers speak or jack in at once, one personal reply or first
  link can wait up to one second behind the other save. Recheck
  the original request, position, eligibility and hit count.
  Walking away or changing your mind drops the key. Keep sale,
  combat and consent behind their existing checks.
* Keep the actual goods under the glass on the market's last page.
  Show what you have already put down, the rest to pay and what
  you will have left. Bind Y to the terms you saw. If another bid
  comes in or your balance changes, take that offer off the glass.
  Check again on the way through the write queue.
* The audit paid Tack before he had even met Vesper. Thirty timed
  postings now have people who need the work done, an address or
  destination list before you agree, and an answer at the far end.
  The list comes from the same draw used to issue the work. On a
  crew, check the size again at signature. Put the receipt on a
  paid member's copy only once the work has cleared.
* On Clinic Row I found a courier circling a wall. Let the
  escort see when a worker will go with them. Use the existing
  street route around the wall. Let two members take one each.
  Track actual arrival at the doctor's desk. Put the posting
  desk inside the right door and put the address for payment
  where you can see it on the way back.
* Put the walk key on Vesper's card. All five lobby doors on Block
  Street serve the city map. An explicit trip through the streets
  you know can keep an address after crossing, if there is no more
  urgent use of the space. Each crossing still belongs to you.
* Give the wire the last three ticks of a public link to take one
  early direction. Keep the second movement's full cost. Recheck
  after arrival. A gate, hit, interruption or district boundary
  can stop it. E can no longer reach back into the previous room.
  Even on a crossing with no destination on the map, the footer
  keeps the working Esc key.

## The cost of the same view

On six busy streets, avoid relearning the centre of the field
each step. The wall masks are still the inversions of the exact
reciprocal sight lines. The camera, memory, geometry and visible
names are still personal. Check against a fresh view at every step
including the turn, the scout, a new wall and a change of window.

Measure a row as one small piece of JSON. One direct replacement can
be cheaper by inspection. A singleton list ties. The whole list wins
that tie. Keep a failed encoding check when reusing the measurement
in that publication. Previously the size check alone could accept a
premeasured nonfinite number. Final encoding would still refuse it.

The [six-street run](verification.md#six-busy-streets) compares
actual positions, health and all bytes sent. A separate local scratch
check against the project's reference made 12,000 combinations of
escaped keys, lists, trees, edits and unchanged values. 11,755
changes. All matched, as did 1,715 full and delta frame pairs.

## Following ace and Awl

[The walk](walk-twelve.md) exposed two unfinished encounters. The
minute is written on the milk and the ward has the cups. The
doctor can remember someone whose face you wear. Take a sip or
push it away and see where your tastes part company. Letting it
cool keeps the question open. A different character can make a
different decision. A pay slip for the parcel need no longer be
your first.

At Central the platform notice mentions a key and the ticket
counter used to give train times only. E still shows the trains.
L opens the bottom drawer. The story is in the wear on a shoe,
the list on the public wire and the bed it came from. Each gives
you a way to read the other. The matching change to the mechanics
reference is the ticket office's dialogue binding. All other values
matched the previous experimental record. The public routes and
the forty moves still match `5e7176d5`.

| At the keyboard | Response |
| --- | --- |
| The other caller leads both drones by accident | E at a chosen crossing or on the sill takes it before offering a transfer. |
| A sign disappears in the doorway | Keep the door until a worker can see the counter from it or closer. The same walk can follow the same job there. Put away the card when a job has the address line. |
| Someone on the only path | Give a visible neighbour a second to move. A gap can reopen the walk. No collision exception. |
| Both hands at Vesper's | A crew report names the source of the news. Leave a personal answer in place. If the crew has just done what Vesper was still asking for, update that greeting. Keep the pause for reading. |
| A handover behind a personal save | Recheck the whole choice, including the same bound parcel and the same job attempt. Only an instant handover can wait. A named caller at the Hall chair can wait like a public jack. |
| Who said that? | When it fits, keep the question in the close-up as well as the reply. Clear only a fully quoted delivery in the visible log. History keeps the exchange. |

### Which piece of paper?

The cold chain could be running and still announce a fault.
Show the actual state. Include the workers and their decision
when they have one. Put both pairs of keys by the results. Keep
the service at its usual position, but start on a job you can
take when the first row is quiet. Two slips for the same work
have separate numbers. The counts at pickup belong to the
drones. The terminal they are standing by is only an address.

The first check at 100 by 24 lost three lines of the agreement
between pages, including who pays ordinary fees. The service had
correctly sent fifty cells per row. The viewer had only forty-five.
Lend up to five columns of the list to its neighbour at widths
100 to 109. Both terminal renderers keep the whole page and its
original page boundary. Check that relationship at each width
from 80 to 160 and at five heights.

## Following Blue and Gold

[Two callers](walk-thirteen.md) tried to do the same things
together. They got different answers. They also got the same
answer at times when it made no sense.

* The doctor used to guess at milk after serving it. Let her
  remember the order. I can ask what my predecessor put in their
  cup and what they were called. She won't give me their name.
  There is still a cup with my name on it. If space is short, use
  two columns for short replies beside the cup. Enforce the action
  limit on each side of the choice.
* The Hall signs used to encourage more shooting after the exercise.
  Now the pistol punches a paper strip, one mark per resolved shot,
  up to the last twelve. Let go of the grip. See the same pattern
  on the band where you sign. They have a record of what your hand
  does before they've even asked what to call you. A cancelled shot
  has no result. There is no strip for someone who passed the gun.
* Keep both keys to the desk in view on a first visit at 80 columns.
  Follow the slip under a worker's thumb when another caller puts
  a proposal above it. Carry the news when somebody takes the lead
  or picks up the envelope. Don't promise the return trip on a
  handover that hasn't been saved yet.
* Walking to the Ledger starts at the Halo's own jack when you're
  in the room. Keep both lines on the page even when a guard wants
  your attention. Tell the worker whose name is missing on the pay
  sheet. At completion Q can explain. Once the copy has been paid
  and closed they know to take their own. No new credit.

## Listening for the doors

The station had live clocks but from the Plaza I could miss them.
Two rows of ten lights now go out with the last ten seconds.
Follow the same blue or brass on the apron. The Dispatcher has
one voice for the room, even if you're already waiting for Three.
Hold a car and its line breaks. The other announcement still goes
out. No extra clock and no queue of notices to dismiss. Keep a
personal exchange or something you're reading ahead of the grille.

I wanted someone arriving by the Plaza to feel the height of the
shed. The leading edge of its roof is now a second rib seen through
the glass, with the two lines out in front of it. Follow the floor
lights under the clock. Hold is a broken line with its own colour.
A body or a door can interrupt the light. The count survives on
the board. A foot in the last shaft of light is still your foot.

## Waiting for a real second

At the same time I measured a [busy evening](verification.md#through-the-bbs).
Counting how long a step takes missed a second question. When
does the next one start? The service used to wait for the writer
up to half a tick even after work that used most of a tick. On
the real clock, wait only until the next boundary if closer. The
writer can still wake the task early. Keep the existing rules for
a pause and late work.

The first run also put up to eight extra test terminals on the
game loop. Keep the actual traffic and use a switch to draw the
test copies afterwards. I played the same captures through the
test terminal both whole and in small pieces. On the 2.3 MB
session the second reading took about five seconds. The first
took over four minutes copying tails. No change to a caller's
terminal, colour, or input.

## The two sides of the counter

[Plum and Mint](walk-fourteen.md) played together at `1d16df04`.
What I learned from their two screens changed several things.

* Vesper counted the money correctly. Her greeting on a partner's
  already open page still told them to turn the job in. A waiting
  greeting now knows which order it belongs to. After the save,
  a word for the person who earned it, or one for the person with
  no wage. Never talk over an answer in progress.
* Each of the last three statements now fits on the slip. Move
  the pen before signing. See who you can show it to afterwards.
  At the other end of the story the range shows your own strip
  as the pistol goes back, even if you handed it in early.
* On the walk back from the clinic, Mint and Plum took turns
  cutting the corner and used all six detours. The second now
  has a moment to give way on a crossing diagonal in plain sight.
  The count by the address measures the remaining steps on the
  actual path. If you interrupt a walk with E just short of an
  empty doorstep, the door tells you.
* I could put Glass on the wrong key without seeing what it would
  cost me. A binding page now keeps the thing in hand and shows
  what the key does right now. A hymn, a dose or an automatic
  patch can all be the answer.
* I wanted to know what a Cantor sounded like. Open the Choir
  book with V. Each of the ten scores has a shape, a line and
  an answer. One short staff at the minimum size. Two with room.
  If a voice cuts off mid-line, the answer never comes. Someone
  who really receives help can hear the answer too. No report
  back to the singer. No change to combat timing or damage.
* Four dark inks became one flat hole in Vesper's face at the
  minimum size. I tried hard colour, then several printed screens
  across the cast. Keep the half-block edges and use a dot
  pattern only in colliding blacks. The bar slats behind Dolf
  now catch the same red light as the ones behind Vesper.
  Put the name under the face to get both halves of a conversation
  on screen. Even the director's reply about tea can now keep the
  question and all eight choices on an 80 by 24 terminal.

## Following the paper

The first time I took the signed line back to Stairwell C I was
standing at a public jack. The hint offered to take me down the wire.
Mrs. Oduya was two steps away. A paid caller can now fold that line
with G and keep directions across the streets they know. The sign
is a fixed address. At the sign, the comma key can pick her out
only among the people in sight. The jack still works. A reply
clears the directions. A failed rewrite leaves them alone.

Returning to Mint's Ledger job, it took me too long to find what
happened to her pay. On Q the job now looks like the same thing you
signed. The punch marks are the crew's. Read the wage on your own
copy and, if you missed it, learn when to go back. A larger sheet
can repeat the last shared report. The first sixteen-colour trial
printed the title in black on black. I switched to reverse video
and checked the contrast of the actual letters as well as the text.

The signed delivery card uses the same inventory check as the handoff.
I stopped telling a caller holding the package how to replace it.
The S48e test checks the directions with the package absent and the
name and binding with it in hand.

Beside a portrait, try to start the speaker's last sentence on
a fresh line when the same number of rows will do. Mrs. Oduya's
garden and the closed clinic both read better that way.

## Handling something that belongs to somebody else

H on a delivery or its bound item gives you three views. The
first gives a reason to idle by the stairs with the package. Mrs.
Oduya can show you how the second loop takes half the load. The
second gives you a risky moment with a sealed envelope in the
light. You can ask the clerk why the corner is turned down before
you hand it in. What you can learn through your fingers changes
when they answer. You get to keep the promise you made to Vesper.

These drawings live on the items and travel to the person with
custody. Arrow keys, Enter and the way back stay local. A crew
mate with the same destination gets no page of your mail.

## The third beat

The station needed a reason to miss a train. The pair with the
cold box and the punch work opposite platforms. Go to the Plaza
steps just after both lines leave. They can usually steal about
seventeen seconds. Two clicks and a heel. Ask who played the music
the first time. You can volunteer for the third beat.

I tried the steps on the working clocks before drawing them. A
hold on Two kept the porter at the gate. The collector clipped
passes alone. Keep that possibility. Staff rounds can tell you
when to try, but only the people themselves can put the dance on
screen. The first compact drawing bled into the carriage lights.
I gave the outlines a dark edge and opened a gap between the hats.
The wheels, gate labels and walking surface keep their places.

## The back of the room

The cans and bottles made it easy to recognise the bar. I could
still walk the length of the room without wanting a seat. Now each
pool of light holds an object. A watch chained to a bench. Forty
marks on the wood. A plug for one ear. You can try each with E.
Someone in the room knows what to do next. Each has a reason to
keep coming here, even if they never see Vesper.

These pictures belong to places. They stay with you as far as the
divider. I tried switching back to the full bar between every
seat. The repeated changes broke the rhythm of walking across the
room. Now you can go all the way from one end to the other in
three pictures. Another change keeps the name of the person you
want to ask steady in the side column as you leave the booth.

Go back after the regular tells you what to look for. The drawing
and what you can do with your hands change with that conversation.
A child has been at the ticket with a pencil. The cuts in the bench
come away on paper. The wire lets you feel the trains in your
teeth. A particular introduction gets you one more thing to hold
up to the light. You can carry on working without any of this.

## Bring it back with you

[Tallow](walk-fifteen.md) was the first Cantor I took past all three
back booths. I had a lovely question to take to Vesper and a song
for the bedside. I had also been getting by on things I knew from
writing the game.

I went right at a desk because the paint told me to. Now the line
turns the corner. The card tells you what will happen to your own
standing and the Cantor's first kit names both songs. With Pick
running on the wire, B cancels it before you can leave. I made
that explicit. Coming out, I could ask about a gloved finger but
the comma picked out the outfitter first. If you have the
page and can see Bea, you can pick her out.

A listener in the Quarter Tone now asks you to send someone a song.
For one voice it starts with a spoon against the jaw. It can come
back on the public line. You can also find out where in Three to sit
with the hole in your lease. Just outside, the first warning on the
Row makes clear that the bar will turn you away.

When you have a handful of papers, Q then J opens where the last one
went in. Flip straight over to the thumb marks with P. A new page
can arrive while you're reading. The service follows the one you had
open. N still brings up the last print.

If you go all the way home, try the doctor again. Now you have a different
question to ask her after meeting Vesper. You can put a thumb on
something, or take it away, and see what she does the next time.
Look at the cup in the picture as you leave. Hearing somebody else
got paid on a shared job is no proof of a meeting.

I also listened to the words under the pictures. Ilse was telling
the player about her hands as if she were in the third person.
A reply can now be an action in the log. It keeps its place in
history and gives the space back while you're reading those words
on the page. That applies to a listener's hands too.

Vesper has eight other things she can write. She tries a finger
through the loose loop. She notices a tear in the paper. If you
went looking for the man on the late shift she can answer his
question in the words she chooses for you. The fourth slip can tell
you what became of the flower. Test two members of a crew who both
earned the wage. One took a little longer on the stairs. Only one
comes home with a line about the string.

The choice is part of the payment. Vesper can hear your answer
afterwards, but she won't be able to change what you kept. You can
see the proof under Done. Each copy still has the same number of
paragraphs.

## The other side of a street

On Tallow's way to the ration clerk, I let go of the keys.
I was trying to remember which of the boxes was a phone. An empty
strip above the circuit had more room than the labels themselves.
It seemed a good place to hang something from upstairs.

Four paired engravings can hang above and below the switchboard.
Sodium Row gets tin speakers and the long faders from the stage.
Vatside gets glass and a pulse through the pipes. At the Core a
roll of paper feeds the records office. In the Terraces you can
count the bells on a strip of worn metal by the front door.
I drew short versions as well. If the wires need that space, they
get it. An earlier attempt to draw live contacts looked too much
like a row of padlocks. Open contacts, a gold receiver, a split
uplink and the lights on the front of a building read better.

You can find the name behind a phone stamp in the quiet of the
right column. When somebody joins you, look there for their name
instead. Put your hand on a call and you get the key. An unfinished
cabinet now tells you there's no line.

I also tried the trip without remembering the map. The warm wire
is the one you need for the job. At the uplink, read the name.
E makes the crossing. Look at the new bank of wires to see which
way to go next. One arrow goes one link. Stop anywhere. The
direction comes from the same public choices you can actually
take. You can still go looking for that other phone.

## The red stamp

Tallow had a pistol with six metres of reach. Two machines left
the street as far as I could see. I found them together again,
each at ten percent. Had I hit the same one
twice? When it disappeared from the sights, was it dead?

One machine at a time now tips over in the sights. Its foot is
a red rubber stamp. When the machine reaches the edge of its
patrol it turns on you with a hot red eye. Try it on a narrow
terminal too. Look for FLEEING and STANDS FAST, and watch the
bearing. If you see it go, you can get one last impression of
the rubber. The machine is still a threat.

I first had the picture under the name of the gun. It looked
like something you could equip. I moved it above IN HAND and
brought the rounds and weapon down to the next shot. Both sizes
of drawing fit there on a tall enough terminal. The street always
gets the full floor in a fight. The machine makes the same choices
as before. Its decision to pull away can come after the hit.

## A knock in the wire

The paper on the latch says PLEASE KNOCK. The answer used to be
"Release parcel hatch changes. 0 trace." It came after two lines
describing the same bolt.

Now whoever is on the other end of the circuit feels the knock.
Other people on Block Street get the sound of the shelf, even if
the door was open for somebody else's order. Try the stage relay
on Sodium Row with a second caller in the pit. Or raise two brass
rods at the Ledger doors and listen in the Plaza. All three send
one answer down the wire, with the amount of trace really added.
The street doesn't get a name, an order or a trace reading.

## What you just signed

As Tallow I kept getting called Wick. One name was on the band
and the other was the account at the BBS. The number can now
follow you into the record. Type in a name and watch the number
stay put until the body comes back. Next time you see a page in
the Lattice, there's your name, just where you left the number.
A long name can give up its space for a warning. The account
handle still has a place on the character sheet.

## A seat, a window and a place at supper

I wanted to follow three promises I heard as [Flax](walk-sixteen.md).
All three led to places in the game. One took a lucky step. One
gave me the switch for the power. The third ended at a picture.

* There's a mark under a table at the Halo. If someone sat down
  while I was looking, E started a conversation. Pick the table
  at M W, go there and E will now let you run a finger under
  the wood. Pick someone out and you can still sit and talk.
* I went to the letting office for a piece of paper. Ivey had
  sensibly run away from a fight. Even when it was over she'd
  stay away. One step west of her old spot, away from a lift,
  she now has a post to walk back to. If you get there first
  you can still read what's on the window.
* It was possible to find out what the neighbours were having
  for supper without ever meeting them. Now there's someone
  with a pan in the shared lobby. A short set of questions,
  two ways to eat the same plate and a chance to go upstairs
  and find out why there are peas on it. Check the picture
  on the table when you leave. Take a look at the print in
  the journal. Both remember what you did, and so can two
  people. You can go back after work.

The doctor's old pitch still had a pronoun hanging in the air
if I spoke to her before she was through. It came out in the
middle of a reply about someone else. The two short remarks
now make sense separately. The question you can ask on the
Row after taking a Sable card uses the name on the invitation.

## Seven things I went back for

I read the bill, went all the way back and took the seven
things I'd dropped. The map asked me to go back again.

A bill in Q then J now shows the same scan I saw in the vat.
Take a thing back. Look again. One little square punched.
It's a personal record. It can't tell me what's out there.
It can tell me what I got my hands on and how long I have
at most. The bill counts a stack once even when every round
ends up in a box I already have.

On my way up to the office after picking up the gun, Tab put
the superintendent in my sights. I fired three shots at her.
If you have a lethal clearance order for that street, forward
selection now stays with threats there even before you've fired
a shot. Shift-Tab still takes you round the whole company.
Check the name. The order tells you how far the pistol reaches.
There's still a good chance of losing the fight.

Back at the bar Vesper can bring out the pay sheet without
going through the other jobs. T shows the same terms with the
same chance to put the pen down. Other jobs and signing on
behalf of a group still have their place on the board.

## Seven pickups, fourteen lines

At the cache I was in a hurry. I read the history afterwards.
Seven transfers looked like fourteen. The banner had copied
each line. The service now tells the door when it has just
sent a logged reply. Keep the line with the stamp. The next
pickup gets its own stamp, even if it's another packet with
the same name. Two real actions can still look like one reply
with a count on the live strip. Ctrl-P shows both.

At the bar I'd seen words from the last job in the space for
the next key. Keep the confirmation up on the top line while
the paper's out. If you collect the pay, four seconds. If
someone else collects while you're busy, leave time to read.
Keep the warnings and the price of an action in place.

## Walking over to the patient

[Three tries](rivet/chase2.png) in front of the same person. They
could still see me. I could see them. One step towards me was
enough to end the walk. I tried 36 consecutive starts at the
Wake Hall door on Clinic Row with the shipped crowd and alternating
80 by 24 and 132 by 50 terminals. This is the deterministic door
fixture, one seed and overlapping moments on the same street. It
measures the problem at that spot, not a citywide success rate.

Before the change all 36 stopped short. With the new game §5.2
rule, all 36 got to the same patient and E opened the conversation.
Eleven trips saw the patient move twice, 23 three times and two
four times. The patient keeps walking. The approach now allows
four steps by the speaker, each to an adjacent square in the
caller's next direct sighting. Same person and public name, same
movement costs and interrupts, no action on arrival. It can't
change to another patient, use a scout or follow another player.
A refused step still needs the old check. 83 tests of walking,
sight, patrols and the ward passed.

## The answer at the elbow

The words under the roof used to promise the doctor and a
[particular key](rivet/desk.png). The [orderly](rivet/askdoc.png)
was closer. At the desk and by the nurse a new sign can name the
person only when the same person in direct sight has the E key.
When someone else has E you can still pick Ilse out by her
glasses. At the bed the first talk changes the sign, even while
you still have a number. The question you take away is who gets
to name you.

One step at the other end of the Hall takes you from the
[practice chair](rivet/clinic.png) to a view of the street
through the doors. The lamps on the jambs stay on. The sky past
the cross changes colour. Two drawings, composed separately for
six and twelve rows. Look for the cross again on
[Clinic Row](rivet/clinicrow.png). The way to the bar is in the
space the practice directions vacated. The server still checks
the door itself. No view of a live actor or fixture on the other
side until you cross.

I compared the 48 screens from the two sets of ward captures
that failed. Six views at the desk change the directions and
replace a second set of bearings with the wet print on the
counter. E already has the doctor. Eighteen views at the exit
change the picture, caption and address. Checked the affected
area cell by cell, including colours, before replacing the
24 pairs of text and style files. Ran the game clock at 00 and
13 in the door fixture, comparing four approaches at three
sizes in the BBS terminal.

## Before the fourth stop

You can get to [supper](rivet/supper.png) long before you read
the [notice on the tram](rivet/ride.png). The table now has the
ad under the salt. You can turn it over yourself. You don't have
to tell her you saw it on a tram you never took. She's the woman
with the pan from across the room too. Checked her welcome and
the back of the ad at all three sizes. On the fixed street
comparison the 75 idle and 88 walking frames were unchanged.

## The cover of the guide

A further failure at 132 by 50 exposed a gap in Help. It looked
in the login pictures for every illustration, including ones
that come with just one view. That lost the street entirely
beside the exit. It now takes the same drawing from the view
you had when you pressed ?. It can keep your own name on a
card without putting names in the picture cache. Keys and legend
fit as before. On the extra pair of screen references, checked
every change was on the old illustration.

Two more tests were calling a straight stretch of gold line a
window frame. The guide now has that shape too, on the way down
from the desk. Checked that removing just that spur still keeps
every window bar out of the street legend.

## A piece of sky

Rivet walked the Ferrymen's mirror up to the ward, in the middle
of a much bigger job. The receipt put a ceiling lamp in the glass.
I talked to the doctor, who keeps a mirror by each bed. Neither of
us could do anything about the ceiling lamp.

Now a named courier can hold it up. It takes both deliveries if
two of you sign. Ilse knows as soon as the delivery clears, even
before you go back for wages. When you ask her to say your name
again she tells you how it felt to hear hers. Tip the mirror towards
the sky for the people in the beds or say her name twice. You can
walk away before deciding. Come back to the gurney. Further on, if
you take the other side of the rail, see what to offer someone else.

I set a screw in either side of the frame and kept the hinge steady
through three pictures. The light changes as it turns. The red in
the last one needed to be there on the doctor too. There is room
for the second card at the far end of the desk, for the milk at the
near end and for the glass all the way back to the beds.

Uses the existing personal reply, transaction, story and scene
rules. No change to the posted terms, reward, money, equipment or
the room the next caller enters. The Ferrymen don't get to name
anyone. Nothing in the glass can settle where a Wake comes from.

## The one with something to say

At the desk I could read the doctor's name twice. Looking up
from it I could see a different person's face. Two orderlies
had exactly the same label. Which one had the news?

On a quiet street, put the neighbour I'm close enough to talk to
under HERE. Take their speech mark and standing with them. Use
the row they leave behind. It can hold the plan key on a small
terminal, another person, or at the right distance a face. A long
title no longer disqualifies Ilse. Even the six-row cut keeps the
bridge of her glasses now.

When two members of staff on screen share a name, give them
bearings. Use only visible people, names and locations. Keep the
two orderlies separate. Keep the original headings for callers,
jacks, things, threats and targeting. No new instructions to the
service, private names or changes to who answers.

## A question mark before a fight

I'd left the range without trying the pistol. Much later I stood
in Meridian Plaza, with the work order to clear the letting
office. The key that fired was four pages into Help.

Leave the direction of the desk on the first page when you wake.
Once you've signed, let you look up targeting and firing before
anybody has a gun out. Keep the keys in one colour even where
they share a line with page numbers. Give the shirt on the line
its six rows over the street guide at 120 by 36. Turn a page for
the difference between looking at somebody and targeting them.
Keep the quick explanation of how to get a weapon up and how to
know when you can use it again. The training range has a page of
its own. You can still put the pistol down and walk on.

In vi, pressing the key in the sights did nothing. Only a small
f fires. Keep that case through the first lesson, its fallback
and the sight, including in the pause between raising and
firing. Keep the two cases for callers on arrows. The hint and
the grouping of its keys now share the same spelling. Keep
the case of a binding distinct from the existing E alias for
interactions. No change to the keys themselves or to a shot.

Two distractions on the way out of the bar. Keep your name
once on P and Skills. Lose two stray stars on the Tin Halo
card. The table in game design §17 feeds the catalogue builder
literally. I changed the type in that line, its copy in the
catalogue and the item. The message on the card is the same.

## While you wait

Rivet stood in the queue for Clinic Row. With the car nearly
there, Esc on a notice would leave the queue. Esc in Help would
only close Help. Both screens used to say the former.

Keep the actual car and its time on the bottom line of the guide
and log. Stay with the car even if the Dispatcher holds it and
someone coming in now could get a different one. When the doors
close, let the window take the guide's place. If you were reading
the log, keep the page and show how far to go.

I tried the keys in the queue. Work, crew and abilities answered.
The map, papers and kit didn't. Put the ones that work in the
guide. Tell you how to see the rest at the next stop. Back in the
ward the guide has room for a reason to follow the painted line
and a few things you might try first.

## The answer you missed

Ask the Choir listener what they hear. If the answer has gone
by, Ctrl-P should open there. It used to take me back to the
gurney. Fill the newest page first. Keep a short question with
the next voice, keep a name beside its words. Caller names are
gold. Go back with PgUp, right to the start with Home. V takes
the traffic and receipts out. V again puts them back.

The street can get on with it in the bottom pane. Your page
stays where it is. End takes a fresh look at the same five
hundred entries the door already keeps. Nothing new goes to the
service. Close with B or Esc.

I tried a private word and saw the speaker's name twice in
the live pane. A whisper already has both addresses. An emote
already says who waved at whom. Print those lines as they came
in. Show the audience on the other chat channels too. Even the
same words on two channels are two different things to hear.

## Listening at the door

At every step a caller can put two questions to the street.
Who would answer if I spoke now? Where would a jack take me?
Both checks used to make a set of objects that say which services
to ask. At `9d1fd627` those objects live as long as their services.
What I can do with my hands and what I can see still depend on
where I stand at this instant. The choice runs again when I act.
The [new measurements](verification.md#what-each-key-does)
include missed timings and the comparison of the actual messages.

## Before the ink dries

I followed P on an unnamed Wake. It offered me skills and deletion,
a blank archetype and a grade. I was still standing next to the bed.

Now P shows the band on your wrist. You turn it over and see
what the company has taken for granted. The ink on the front
changes with your day of service, your card and the shots
you've fired. Come back after a visit to the jack. Only work you've
done can leave a mark there. The same number, perforations and
card go on the form when you choose a template.

K there, and on the signed record, puts the three colour tables
side by side on your terminal. Compare hostile and neutral, the
health bar and the colours for open ground. The walking keys are
laid out around you. The diagram and the words change with the
server's answer. At the practice drone B is still a way to pass.
Afterwards it's free to be a vi sprint.

The two maps and three sets of colours were already there. I could
find no way to pick them in play. These are private choices
on an existing menu. No extra message type or account setting.
A lost redraw can take the settings page with it. The next view of
your paper or your own body carries the two choices too. Neither
ignored names nor any other preferences ride along with them.

A provisional body keeps the choices in memory. Naming already
copies its settings. On a signed character a real change queues a
save through the existing guard. A fresh call gets the choices with
the player's record or on attachment after a character choice.
Quitting before signing leaves the body behind.

## Following my own keys

I picked vi on the band. At the bedside the floor and the keys
gave me the same four letters in two different orders. Under
Clinic Row I read that I should take the arrows, followed one
and stood still. Vesper's board said J would take me to the
latch. On the street that would have sent me running south.

The [two calls](walk-eighteen.md) keep those screens.
The ward, the street and both kinds of Help now follow the
order on a vi keyboard. The phone, the sign on the public
wire, the inspection prompt and the Silt use the reader's
own keys. A runner on Sodium Row tells you where you can
get off the wire cleanly. The keys come from the terminal.

The contract template uses the same key substitutions as
the job slip. The content check tries each keymap. Vesper
can now hand a crew a single sheet and each person can read
the way in correctly. No change to their rights, their pay
or the time it takes. Before you have a name, the quiet
floor gives you P for your band and M for the map. The
older display keeps its original fallback after the lesson.

## The copper under the stairs

At the loan terminal Finch saw a timer and a still image.
Those three seconds are your hand on somebody else's door.
Now the copper lights up, turn by turn. The light follows
your action. You can let go with B and watch it go cold.
On a tall screen three fine tracks run to the part under
your hand. They stop just short of the contact.

The position of the brass tongue belongs to the city. Even
after the last turn lights, it only moves at commit. A
neighbour can already have opened the hatch. If you have
your own order you can work the same switch while it stays
open. Your neighbour sees the shared result without seeing
your work in progress. No extra clock, tick or round trip.

## At the switchboard

Finch could call up the sprint keys while sitting at a
terminal. The wire controls took several more pages. Twice
the body panel said only Row. Which street should
your crew come to if your body needs help?

Try ? at the practice jack. Pick a target and try it again.
Ask at a phone and at a district entrance. The first page
follows the point under your hand. It reads the same links
as the diagram and gives each a key on your own keyboard.
A call, a survey, a room and an uplink have different uses.
At the foot is the cost of going back to your body. The next
page starts with your own bindings.

While you read, your hands are busy and the city keeps moving.
A hit or a return to the street closes the page. A changed
contact, a guard's warning and the charge on the copper come
through while you read. No saved map, name or warning to
carry over to another caller. The main panel can say Clinic,
Sodium or Block and still fit the whole safety word.

## A Ghost on Clinic Row

At the bar and back in the ward I pressed Z and saw nothing.
The street already knew how close a patrol had to come. Now
a Ghost can see the key above their name, the change in their
own @, the word STEALTH and what a strike costs them. Try it
next to another caller, then across the street. A pursuit still
counts down while you keep low.

The server supplies a key to that caller and a line in their
own log. The door reads the stance on their own actor. Nobody
gets the position of a hidden observer, a roll against a patrol,
or a guarantee of safety. No change to range, skill, aggression,
the time of an attack or who can use the stance.

## Directions underfoot

On the way back from the Halo I saw `← NEON @TAIR`.
The same thing happened to the names of two destinations on
Clinic Row. Each public direction can now take one step out
from under the people crossing it. The paint returns when they
leave. A vertical arrow keeps its column. A horizontal one may
close up to the first letter. People, objects and marked routes
have priority. If there is no space, the original paint stays.
Danger keeps the full tactical field. No data leaves the door
and nobody learns a tile that wasn't already on their map.

## Who is playing

On the last walk back up the Row, NEARBY called two people at
the table “player”. They could have been callers. When two staff
share a public name, the panel now spends its spare space on the
occupation and puts the two arrows closer together if necessary.
You can see both card players and their seats. News keeps its own
mark. A caller never gets a bearing just by sharing a name.

## Keep the street clock

A Warden still answers a provocation or heat, including the last
tick before either expires. Most pairs on the street have neither.
Only read the simulation clock if a timer is involved. If both are
running, compare against the same instant.

For relay benefits check membership first. For the view, look for
terminals here, then check whether the one you see is active.
Keep content order and read current ownership. A broken light
still shortens sight on the same tile and tick. Stop checking as
soon as a light in range proves it. No change to patrols, street
life, refresh rate, visibility, balance or the art.

## The first play build

The local tag [first-play-01](first-play.md) fixes the game at
`92726e9d`. I kept the original Windows file bytes in a small
source archive. A detached checkout can have different line
endings. A second way of starting the same console session
preserves the shifted keys on my Windows terminal and makes
F9 useful at a desk. It lives with these review materials.

In the 34-map authoring tool I retired the slip at the window
when it gets its letting service. In the actual ten maps it is
still there. The [full run](verification.md#checking-the-pinned-game)
also led me to check the whole radio reply beside the drawing,
the public links on the way back and the correct tile for
Ivey's post. The playable files and the normal launcher remain
the ones on the tag.
