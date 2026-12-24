# One evening with company

**I would use [first play 01](first-play.md) for a private visit.
I would wait before opening a regular game for five to eight
people.** I measured uneven response. I also saw two callers
end up in chat walking with the arrow keys. This happened
[even with existing accounts](#while-people-are-joining).

The [first readings](first-play-field.json) come from the tagged
game `92726e9d` on this Windows development machine. I used
private NetBBS nodes, Telnet, the real picker, native stdio and
three terminal sizes and colour tiers together. In the first
rehearsals the BBS, service and test controller shared a Python
event loop. I later ran [the service in its own
process](#a-service-of-its-own). All the readings include
scheduling delays here. I could not control other use of the
machine.

## A step on a caller's screen

The [earlier rehearsals](verification.md#through-the-bbs) measured
server work. I also wanted to measure waiting for a key to do
something. So I sent one person back and forth along four squares in
Central while the others visited different places. They walked or
used the controls at their destination. Some stayed on the same
tile throughout. All signed their records and reached their starting
positions with ordinary keys. The driver looks at the service to
pick a path. No funds, positions or clock changes supplied here.

| Callers | Time | Steps | Over 40 ms | p50 | p95 | p99 | Longest |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 | 360.38 s | 3,578 | 294 | 23.7 | 46.0 | 66.6 | 606.4 |
| 8 | 360.81 s | 3,544 | 1,961 | 42.2 | 79.7 | 105.3 | 254.7 |

Step durations are in milliseconds. There were 21 gaps in the first
run and 60 in the second, skipping 26 and 65 clock boundaries.
At ten steps per second, the worst gap took the clock ahead six
ticks. No writer pauses. Everybody returned to the BBS. The records
matched on restart in both cases.

For the next table I timed from the write of the arrow to receipt
of the last byte of a complete frame showing **@** in the new
position at 80 by 24. I decoded the recorded frames afterwards,
including reads containing more than one frame or just part of
one. I required a matching starting position, a move in the game
and the right picture before the next key. This excludes the time
a person's own terminal needs to paint, and any remote link.

| Callers | Arrows | Visible moves | No step | p50 ms | p95 ms | p99 ms | Longest ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5 | 571 | 546 | 25 | 140.4 | 256.3 | 359.6 | 546.2 |
| 8 | 554 | 263 | 291 | 158.0 | 297.2 | 526.6 | 571.2 |

All the moves showed up. At five I hadn't recorded why a key
might leave a player on the same square. At eight I also observed
the result of the server's movement check. It received all 554
directions in order. **All 291 holds had a person in the way.**
The driver keeps trying the same lane. A human can go round.
Neither run produced a chat prompt in the measured walk. These
are scripted patterns and different workloads. Comparing the
numbers cannot isolate the cost of adding three callers.

## One item, seven hands

I tried a live counterpart of the [market
race](verification.md#a-last-item-on-the-shelf). The driver used
the existing S23 test setup for grade five, full pools and banked
chits. The visitors signed wide names, walked to real terminals,
removed a starter weapon from its owner's belt and listed it.
One bidder put 60 chits in escrow. I checked each buyer's
projected balance on their confirmation slip. Only the bidder
saw a credit for money already held.

* **Five people.** Four buyers each pressed Y once. The writes
  spanned 0.745 ms and all four confirmations reached the service
  in one tick interval. The seller's screen showed 95 chits and
  the 5 chit fee. One buyer paid 100 and got the delivery. The
  others saw the change of terms. The unsuccessful bidder saw
  the refund. Only the winner could see the item in collection.
  I checked the receipts individually and the records on restart.
* **Eight people, first attempt.** During admission the server
  had a chat prompt pending for a walking visitor. The movement
  guard stopped before a sale. The three captured screens were
  still showing the street or ward. There was no visible chat
  entry and the driver sent no message. This is the second
  occurrence of [an unexpected prompt](verification.md#right-arrow-at-central).
* **Eight people, fresh attempt.** The seven Y writes took
  1.365 ms. Three and four confirmations reached the service
  in two tick intervals. The same receipt, ownership, balance
  and refund checks passed. This time I closed the winning Telnet
  connection as soon as the server received the collection
  confirmation. After shutdown and restart the buyer still had
  the one item waiting in personal impound. I brought up the
  same private node and returned on the same account. At the
  terminal the game offered free collection. I took the item,
  saw the receipt and checked the empty collection list. After
  another restart it was in the buyer's inventory once, in
  the same condition. No second charge. One fee. All eight
  balances matched.
* In that repeat I also timed the BBS writes in memory as in
  the earlier input check. Of 1,485 ordinary arrow sequences
  none reached the 200 ms deadline. The longest interval from
  Esc to the bracket was 3.795 ms. The first attempt has no
  recording of the intervals. The timer only watches the BBS
  side of the pipe.

## Where the arrow split

I replayed the committed sale check on `d6704225`. The game,
launcher and door still match `92726e9d`. The [five
replays](first-play-pipe.json) include the failed arrivals.
Each starts on an empty private node.

* **Five.** Four buyers pressed Y over 0.691 ms. One tick interval.
  Exactly one item, one debit, one fee, the unsuccessful bidder's
  escrow returned and the right receipts. All checked on restart.
* **Eight.** Three walks stopped before a sale. The first stopped
  in the Hall. In the next, two callers on Clinic Row got a chat
  prompt. I watched the BBS queue. It put every arrow together
  within 3.606 ms. That left the behaviour of the pipe to check.
* **The third stop.** A right arrow opened Say in the Hall at
  (7, 5). It was the seventh caller's second arrow. The BBS
  queued the three bytes in 0.146 ms. At the Windows pipe,
  **222.504 ms** elapsed between submitting Esc and submitting
  the bracket. During that gap the proof spent 220.741 ms
  creating account eight on the same event loop. Just one of
  221 arrows crossed the 200 ms threshold. The seat, key and
  time all agree with the empty prompt on screen. The driver
  stopped without submitting text.

The BBS queues a byte at a time. Windows can still have the first
write in progress when the next two bytes go into the buffer.
The loop has to run again to submit them. Karst is a separate
process and its timer keeps running. After 200 ms it can treat
Esc as a key on its own. The remaining C opens chat. That's why
timing only the queue missed this. The earlier unmeasured
stalls could have other causes.

For this check I timed the calls to the BBS input endpoint and
the Windows asyncio pipe submissions in the private proof
process. I matched only arrows on the test door pipes. The
timers forwarded each call. I added no sleeps. This measures
submission. I couldn't observe a read inside a running door.
The NetBBS source, game service and doors stayed unchanged.

### With BBS accounts already in place

On a fresh node I created all eight synthetic accounts before
opening the first door. I used the same registration function,
roles and order. The walkers still arrived while the other
callers were moving. All eight had to sign new Karst records.
The longest gap over 1,494 arrows was 135.386 ms. No chat stops.

Seven buyers pressed Y within 1.063 ms. All confirmations reached
the service within one tick interval. The losing bidder got the
escrow back. I disconnected the winner during collection and
verified personal impound on restart. The buyer returned, claimed
the item once for free and saw an empty collection list. After
the next restart the item was in that buyer's inventory. The
eight balances, one fee and item condition matched.

This identifies a problem in how the test creates users while
other people play. It doesn't tell us how a particular live node
handles new arrivals or a slow connection. I would test ordinary
sign-ins and new registrations on the intended platform. Watch
both the visible result and the pipe timings. Keep the existing
Esc behaviour. The [separate key check](verification.md#right-arrow-at-central)
shows what happens when the same delay occurs upstream.

## While people are joining

The [next check](first-play-returns.json) changed my assessment
of the fault. The queue is too early to measure it. **Setting
up all the accounts first is insufficient.**

I timed both stages again on the same game with all the BBS
accounts ready before opening the first door. Five people made it
through. I then tried eight on a new node. As before, I started
each walk after its own door opened. Five of 721 arrows reached
the pipe in parts about 211 ms apart. None overlapped account
creation. Callers one and six both ended up looking at an empty
Say line. The first caller timed out at (22, 3) on Clinic Row,
well before the timed sample. At the BBS queue the longest gap
to a bracket was only 2.617 ms. I can't attribute this stall
to a particular task on the loop.

To measure settled play at eight I then opened **all** the doors
before sending the first in-game key. I started one walk every
three seconds. I left the 200 ms deadline, the movement rules,
the street population and the artwork alone.

| Six minutes | Server steps | Over 40 ms | p50 ms | p99 ms | Visible p50 ms | Visible p99 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 3,603 | 20 | 17.5 | 36.3 | 133 | 252 |
| Eight, staggered | 3,605 | 137 | 26.6 | 46.9 | 137 | 303 |

The observer compared every arrow on the four tiles at Central
with the service's decisions. All arrived in order. At five,
559 of 575 moved. At eight, 564 of 574 moved. All 26 holds had
another person in the way. Every move appeared before the next
key. No chat on that walk. One missed clock boundary at five,
none at eight. No reported writer pauses. I checked the records
again after shutdown and restart. These two samples used the
same shared loop as the [earlier ones](#a-step-on-a-callers-screen).
They show how much results can vary on this machine.

## A service of its own

I brought the same test users back on their own BBS accounts
and the game back under `karst41 serve` in a separate process.
Same host and native doors. I used the operator's status and
roster to check the running service. No test hooks in the game.
I still timed submissions to the door pipes in the test node.

My first eight-person return stopped at the third person.
I expected Block Street. I saw Residence Lobby. Under [game
design §2](../design/00-game-design.md) an exposed sleeper moves
to shelter after 60 seconds. That can happen during a restart.
I had checked too early. When I tried again on the same node,
the Block Street visitor was in the lobby and the visitor from
Sodium Row was in Meridian Plaza. Both followed the shelter rule.

| Twelve minutes | Starting areas | First minute p99 | Final p99 | Arrows | Visible | Visible p50 | Visible p99 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 5 | 49.1 | 35.5 | 1,151 | 1,122 | 131 | 250 |
| Eight | 7 | 48.2 | 42.4 | 1,150 | 1,109 | 133 | 255 |

All times in milliseconds. The two server columns come from the
service at 60 and 720 seconds. Each reading covers the latest
6,000 steps or all steps since startup if fewer. The first
minute includes admissions. Consecutive minute samples in
the data overlap. The age of the oldest pending write includes
ordinary scheduled saves. Neither run reported a writer pause.

I turned back at an obstruction if there was room. I measured
the first changed picture across complete frames. The screen
stayed in place on 29 and 41 attempts respectively. No wrong
turns or chat on the measured lane. Here I could see **@** but no longer
tell from the outside what prevented a step. Across
the doors the longest interval between Esc and the bracket was
15.005 ms over 1,810 arrows at five and 21.696 ms over 3,883
arrows at eight. The other callers used the same key patterns
as before. What the keys did depended on where they had woken.

All stayed connected. Every caller returned through the picker.
I restarted each test service and compared accounts, balances
and inventories. All matched. These are local loopback returns.
They tell us more about a second visit than an evening with
people joining in the middle of other people's walks.

## Two more visits

I made [the separate service check](play.md#return-with-the-service-running-separately)
repeatable. It builds and drains its own private city, uses the
same node for the return and lets sleepers reach shelter before
testing where they wake. It uses the
service's own status and the pictures received. I ran it on
the same Windows machine. The [full readings](first-play-service.json)
include the initial stop.

**A queue at the record.** The first attempt at eight stopped
in the Hall before a sample. One visitor stood on the exact
square the script wanted for the next signature. Another stood
in the single doorway that the first needed to get back into
the ward. The driver waits if it can't reach its exact spot.
Neither walked aside. The approach timed out after 120 seconds.
No Say line. Waiting longer isn't an answer to that situation.

There's a real bottleneck there. A human can step aside and
read the record with Bea or the outfitter. One screen already
offered that very action. Whether two new callers recognise
what's going on needs a check. For the timing test I let the
outbound walkers pass before one doubled back to the counter.
I kept the same deadlines, crowd, collisions and routes.
No actor was moved by the test.

| Twelve minutes | First minute p99 | Final p99 | Arrows | Visible | Visible p50 | Visible p99 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Five | 34.9 | 30.6 | 1,151 | 1,100 | 126 | 246 |
| Eight | 45.9 | 41.3 | 1,151 | 1,109 | 134 | 252 |

Timings in ms. Both visits completed. Every other seat
sent keys and received frames. The steps at Central all went
in the expected direction when the person moved. No chat on
the lane. All identities, balances and inventories matched
after restart.

In the two pairs of returns, five met the target on both
final readings. Eight was close and missed both times. On
this machine it took about a quarter second for the slowest
one percent of visible steps at Central, sometimes longer.
This doesn't include a remote connection.

## Before opening to regulars

Run the [same checks](play.md#checking-the-response-and-the-sale)
on representative hardware and try real caller connections. Include
simultaneous arrivals, several people at the same counter, changes
of game state while somebody reads and an interrupted purchase.
I would want sustained 40 ms p99 or better at five and eight.
Arrows must keep their meaning and a lone Esc must still work.
Check that each transfer settles once, receipts stay private and
every account still matches after restart.
At sixteen and above, watch how response slows and keep checking
the integrity of time, money, goods and private information.

This is evidence from a small number of local trials. It cannot
certify live service, crash recovery after a power failure, or
the experience on a remote caller's connection.
