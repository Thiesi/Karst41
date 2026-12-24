"""Architecture §6.1: manual ticks, ordered effects, no I/O in hooks."""

from types import SimpleNamespace

import pytest

from karst41.server import clock
from karst41.server.app import _wake_delay
from karst41.server.bus import Event
from karst41.server.loop import TickContext
from karst41.server.protocol import Frame
from tests.harness import HeadlessServer


def test_6_1_busy_tick_leaves_only_the_time_to_the_next_boundary(
        monkeypatch: pytest.MonkeyPatch) -> None:
    # The writer can also wake us earlier than this upper bound. Patch
    # only the game clock module. The event loop has its own clocks.
    now = 120.0
    monkeypatch.setattr(clock, 'time', SimpleNamespace(monotonic=lambda: now))
    real = clock.RealClock()
    assert _wake_delay(real, 0) == 0.05
    now += 0.16
    tick = real.now_tick()
    assert tick == 1
    assert _wake_delay(real, tick) == pytest.approx(0.04)
    now += 0.035
    assert _wake_delay(real, tick) == pytest.approx(0.005)
    now += 0.04
    assert _wake_delay(real, tick) == 0
    # A paused writer does not advance the last simulated tick.
    assert _wake_delay(real, real.now_tick()) == 0.05
    assert _wake_delay(clock.ManualClock(), 1) == 0.05


def test_ten_ticks_per_second_manual_clock() -> None:
    server = HeadlessServer()
    start = server.clock.now_utc()
    server.step(10)
    assert (server.clock.now_utc() - start).total_seconds() == 1
    assert server.core.loop.last_tick == 10


def test_subsystem_order() -> None:
    server = HeadlessServer()
    client = server.connect()
    calls = []

    class Hook:
        def __init__(self, name: str) -> None:
            self.name = name

        def tick(self, ctx: TickContext) -> None:
            calls.append(self.name)
            ctx.bus.publish(Event("test"))

    server.core.loop.subsystems = [Hook("one"), Hook("two")]
    server.core.bus.subscribe("input", lambda event: calls.append("input"))
    server.core.bus.subscribe("test", lambda event: calls.append("event"))
    server.core.loop.publishers.append(lambda ctx: calls.append("views"))
    client.send(Frame("key", {"k": "up", "t": 0}))
    server.step()
    assert calls == ["input", "one", "event", "two", "event", "views"]


def test_tick_timing_recorded() -> None:
    server = HeadlessServer()
    for value in range(1, 101):
        server.core.loop.record_timing(value / 1000)
    assert server.core.loop.timing() == {"p50_ms": 50.0, "p99_ms": 99.0}
