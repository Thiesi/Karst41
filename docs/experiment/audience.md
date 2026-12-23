# One evening with company

**I would use [first play 01](first-play.md) for a private visit.
I would wait before opening a regular game for five to eight
people.** The problem I can measure is uneven response. There is
also a fault during arrival that I can reproduce with a delayed
arrow. I don't yet know why it happened in ordinary local traffic.

These are [the readings](first-play-field.json) from the annotated
tag `92726e9d` on this Windows development machine. Each test starts
from its own empty city and private NetBBS node. It uses Telnet, the
real picker and a native stdio process per caller. I used the three
terminal sizes and colour tiers together. These rehearsals share
an event loop between the BBS, the service and the test controller.
A separate host may give different results. The readings include scheduling
delays on this host. I could not control other use of it.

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
