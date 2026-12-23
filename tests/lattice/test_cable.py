"""Game 6.1 and terminal UI 3. One public line on the way down."""

from dataclasses import replace
from typing import Any

import pytest

from karst41.content.validate import validate
from karst41.server.protocol import Frame
from tests.fake_terminal import FakeTerminal
from tests.lattice.test_circuit_prints import drawn, view
from tests.lattice.test_engine import intent, jack, runners
from tests.presentation.test_client_foundations import display


def test_the_contact_is_only_at_your_feet_and_offline_is_dark(
        runners: tuple[Any, ...], monkeypatch: pytest.MonkeyPatch) -> None:
    game, one, two, _ = runners
    me, other = jack(game, one), jack(game, two)
    lat = game.core.lattice
    me.cell = "lat-core-c14"
    here = view(game, one, me)
    line = here['body']['cable']
    assert 'food on a counter' in line
    assert here['body']['cable_picture'] == 'wire-slip'
    there = view(game, two, other)
    assert 'operator' in there['body']['cable'] and line not in str(there)
    assert all('cable' not in cell and 'cable_picture' not in cell for cell in here['body']['cells'])
    with monkeypatch.context() as m:
        m.setattr(lat.interlock, "offline", lambda cid: cid == "lat-civic-ledger")
        dark = view(game, one, me)['body']
        assert 'cable' not in dark and 'cable_picture' not in dark
    intent(game, one, "lat.enter", core="lat-civic-ledger")
    inside = view(game, one, me)['body']
    assert inside['room'] and 'cable' not in inside and 'cable_picture' not in inside


def test_the_sign_does_not_cost_an_exit_or_a_job_mark(runners: tuple[Any, ...]) -> None:
    game, caller, *_ = runners
    me = jack(game, caller)
    me.sector, me.cell = "lat-sodium-row", "lat-sodium-row-c04"
    document = view(game, caller, me)
    body = document['body']
    content = game.core.world.content
    assert body['cable_picture'] == 'wire-voltage'
    exits = ('Tin Halo Back Bar', 'Upstairs Line', "Solenne's Tabs")
    drawn(content, document, ('House Lights', body['cable'], 'Inspect entrance', *exits))
    body['objective'] = {'next_action': 'Find the bar', 'target_mark': {
        'core': 'lat-tin-halo', 'core_label': 'Tin Halo'}}
    model = display(content, 80, 24, tier='16')
    model.paint.pictures.sources = content.pictures
    term = FakeTerminal(80, 24)
    def show(rev: int) -> str:
        model.receive(Frame('view', {**document, 'rev': rev}), rev)
        term.write(model.render(rev)[0])
        assert term.cell(79, 23) == ' '
        return term.screen_text()
    stopped = show(1)
    assert all(s in stopped for s in (*exits, 'marked'))
    assert body['cable'] not in stopped  # Both link lines and the legend are needed.
    body['me'].update(move_ticks=2, move_total=8, move_to='lat-sodium-row-c03')
    moving = show(2)
    assert 'Esc cancels' in moving and 'marked' in moving
    assert body['cable'] not in moving and 'Inspect entrance' not in moving


def test_the_seal_hangs_below_a_full_bank_and_yields_to_the_song(runners: tuple[Any, ...]) -> None:
    game, caller, *_ = runners
    me = jack(game, caller)
    me.sector, me.cell = "lat-terraces", "lat-terraces-c11"
    document = view(game, caller, me)
    body = document['body']
    content = game.core.world.content
    model = display(content, 132, 50, tier='truecolor')
    model.paint.pictures.sources = content.pictures
    term = FakeTerminal(132, 50)
    picture = body['cable_picture']

    def show(rev: int, seal: bool) -> list[str]:
        body['cable_picture'] = picture if seal else ''
        model.receive(Frame('view', {**document, 'rev': rev}), rev)
        term.write(model.render(rev)[0])
        assert term.cell(131, 49) == ' '
        return term.screen_text().splitlines()

    visible, plain = show(1, True), show(2, False)
    last = next(i for i, row in enumerate(plain) if 'Meters' in row)
    exits = next(i for i, row in enumerate(plain) if 'Parcel relay' in row)
    changed = [i for i, (a, b) in enumerate(zip(visible, plain)) if a != b]
    assert changed and last+2 < min(changed) and max(changed) < exits
    body['event'] = {'song': {'beat': 1, 'line': 'The wires sing.'}}
    assert show(3, True) == show(4, False)


def test_the_sleeve_is_a_short_public_mark(runners: tuple[Any, ...]) -> None:
    game, *_ = runners
    tree = game.core.world.content
    sector = tree.sectors['lat-core']
    first, second, third, *rest = sector.cells
    tree.sectors[sector.id] = replace(sector, cells=(
        replace(first, cable='w'*49, cable_picture='no-such-sign'),
        replace(second, cable='Do not\nwrap'),
        replace(third, cable='', cable_picture='plaza-exchange'),
        *(replace(c, cable="Keep this out") if c.access_kind == 'hidden' else c for c in rest),
    ))
    errors = [problem.message for problem in validate(tree)]
    assert sum('a public cable' in e for e in errors) == 3 + sum(c.access_kind == 'hidden' for c in rest)
    assert any('no-such-sign' in e for e in errors)


def test_only_the_local_circuit_carries_a_public_pair_of_views(
        runners: tuple[Any, ...]) -> None:
    from karst41.picture import from_wire

    game, one, two, _ = runners
    me, other = jack(game, one), jack(game, two)
    me.cell = "lat-core-c14"
    other.sector, other.cell = 'lat-vatside', 'lat-vatside-c02'
    for runner, caller in ((me, one), (other, two)):
        record = game.core.lattice.sectors.records[runner.sector]
        assert record.gallery and record.gallery.id not in game.core.pictures
        document = view(game, caller, runner)['body']
        assert from_wire(document['gallery']) == {record.gallery.id: record.gallery}
    intent(game, one, "lat.enter", core="lat-civic-ledger")
    inside = view(game, one, me)['body']
    assert inside['room'] and 'gallery' not in inside


def test_a_misprinted_stamp_and_an_unpaired_gallery_fail_validation(runners: tuple[Any, ...]) -> None:
    game, *_ = runners
    tree = game.core.world.content
    for name in ('lat-vatside', 'lat-core', 'lat-terraces', 'lat-sodium-row'):
        sector = tree.sectors[name]
        assert sector.gallery
        plate = sector.gallery
        if name == 'lat-core':
            invalid = replace(plate, id='gallery-lat-vatside')
        elif name == 'lat-terraces':
            invalid = replace(plate, small=plate.small[:-2])
        elif name == 'lat-sodium-row':
            invalid = replace(plate, rows=plate.rows[1:])
        else:
            ink = next(iter(plate.inks))
            invalid = replace(plate, lettering=((0, 0, 'E', ink, ink),))
        tree.sectors[name] = replace(sector, gallery=invalid)
    assert sum('unlettered strips' in p.message for p in validate(tree)) == 4
