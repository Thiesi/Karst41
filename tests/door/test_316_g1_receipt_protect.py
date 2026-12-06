"""Terminal UI 2.5, receipts (presentation lead's sentence for the owner,
#379 7448642347): a job's receipt is protected for its reading time and
keeps its rows ahead of older danger and combat lines; only the newest line
can take them, and only when it needs them. The legacy renderer protects
nothing (P12).

The drones case: the receipt lands, the fight's combat lines keep coming,
and "Contract complete." is newest. The log is the 80x24 presentation log
(three rows, 78 columns of text).
"""

from karst41.door.fit import default_log_rows
from karst41.door.present.chrome import visible_rows
from karst41.pace import pace_seconds

WIDTH, HEIGHT = 80, 3
RECEIPT = 'The last drone stops mid-notice. The paper says FINAL in three places.'
LONG = "The Halo's line has one ration keyed twice, a minute apart. A clerk's thumb, not a plot."  # Two rows.
COMPLETED = 'Contract complete. Turn it in to get paid.'


def line(text, kind, at, receipt=False):
    out = {'text': text, 'kind': kind, 'channel': 'zone', 'role': 'chan_zone',
           'at': f'2026-12-06T00:00:{at:06.3f}+00:00', '_arrived': float(at)}
    return {**out, 'receipt': True} if receipt else out


def shown(lines, now):
    return [entry.text for entry, _, first in visible_rows(lines, WIDTH, HEIGHT, now) if first]


def drones(receipt=True):
    return [line('Hit: Maintenance drone.', 'combat', 10.0),
            line(RECEIPT, 'place', 10.1, receipt),
            line('Maintenance drone: 0 integrity.', 'combat', 10.2),
            line('Hit: Maintenance drone.', 'combat', 10.3),
            line(COMPLETED, 'system', 10.4)]


def test_g1_a_receipt_keeps_its_rows_ahead_of_newer_combat_lines():
    assert RECEIPT in shown(drones(), 11.0)
    assert RECEIPT not in shown(drones(receipt=False), 11.0)  # Before: the combat lines took its row.


def test_g1_a_receipt_is_protected_for_its_reading_time_only():
    end = 10.1 + pace_seconds(RECEIPT)
    assert RECEIPT in shown(drones(), end - 0.05)
    assert RECEIPT not in shown(drones(), end + 0.05)


def test_g1_a_two_row_receipt_fills_the_rows_beside_one_danger_line():
    lines = [line('Tripwire: alarm, 2s warning.', 'danger', 5.0),
             line(LONG, 'place', 5.0, receipt=True),
             line(COMPLETED, 'system', 5.0)]
    rows = [text for _, text, _ in visible_rows(lines, WIDTH, HEIGHT, 6.0)]
    assert len(rows) == 3 and ' '.join(rows[:2]) == LONG, rows  # Ahead of the older danger line.


def test_g1_a_newest_receipt_takes_its_full_height():
    lines = [line('Tripwire: 8 integrity, 0 body damage.', 'combat', 5.0),
             line('Tripwire: 8 integrity, 0 body damage.', 'combat', 5.5),
             line(LONG, 'place', 6.0, receipt=True)]
    rows = [text for _, text, _ in visible_rows(lines, WIDTH, HEIGHT, 6.5)]
    assert ' '.join(rows[-2:]) == LONG, rows


def test_g1_the_newest_danger_line_can_take_a_receipts_rows():
    lines = [line(LONG, 'place', 5.0, receipt=True),
             line('Wardens are on their way to your body. Jack out, or meet them there.', 'danger', 6.0),
             line('A second Warden unit is dispatched to the Core Plaza. ' * 2, 'danger', 6.5)]
    assert LONG not in shown(lines, 7.0)  # Only the newest, when it needs the rows.


def test_g1_the_legacy_log_protects_nothing():
    plain = [{k: v for k, v in entry.items() if k != 'receipt'} for entry in drones()]
    assert default_log_rows(drones(), WIDTH, HEIGHT) == default_log_rows(plain, WIDTH, HEIGHT)
