"""Local transport integration only; multiplayer rules use the harness."""

import asyncio
import json
import os
from pathlib import Path

import pytest

from tests import storage_reader
from karst41.server.app import Server
from karst41.content.loader import ContentTree, content_hash
from karst41.server.auth import load_secret
from karst41.server.protocol import Frame, encode, read_frame
from karst41.server.transport import connect
from karst41.version import PACKAGE_VERSION
from tests.harness import hello


async def login(root: Path, admin: bool = False) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
    secret = load_secret(root / "secrets" / ("admin.secret" if admin else "door.secret"))
    reader, writer = await connect(root)
    writer.write(encode(hello(secret=secret)))
    await writer.drain()
    assert (await asyncio.wait_for(read_frame(reader, "server"), 2)).type == "welcome"
    return reader, writer


def test_second_server_refused_by_lease(scratch_dir: Path) -> None:
    async def scenario() -> None:
        first = Server(scratch_dir, tcp=True, characters=False)
        await first.start()
        try:
            with pytest.raises(RuntimeError, match="lease"):
                await Server(scratch_dir, tcp=True, characters=False).start()
            assert (scratch_dir / "run" / "port").exists()
        finally:
            await first.stop()
    asyncio.run(scenario())


def test_stop_sends_bye_and_removes_run_files(scratch_dir: Path) -> None:
    async def scenario() -> None:
        server = Server(scratch_dir, tcp=True, characters=False)
        await server.start()
        reader, writer = await login(scratch_dir)
        try:
            writer.write(encode(Frame("ping", {"t": 123})))
            await writer.drain()
            assert (await read_frame(reader)).data["t"] == 123
            await server.stop()
            assert (await read_frame(reader)).data["reason"] == "maintenance"
            assert list((scratch_dir / "run").iterdir()) == []
            assert not server.connections and not server.tasks
        finally:
            await server.stop()
            writer.close()
            await writer.wait_closed()
    asyncio.run(scenario())


def test_content_copied_on_first_start(scratch_dir: Path) -> None:
    async def scenario() -> None:
        server = Server(scratch_dir, tcp=True, characters=False)
        await server.start()
        try:
            assert (scratch_dir / "content" / "tiles.json").is_file()
            assert not list((scratch_dir / "content").rglob("*.py"))
            assert storage_reader.meta(scratch_dir / "world.db", "content_package_version") == PACKAGE_VERSION
            content = server.core.loop.content
            assert content.root == scratch_dir / 'content' and content.root.is_dir()
            assert content.hash == content_hash(content.root)
            assert content.source('zones', 'vatside-wake-hall').startswith('content/')
            rows = [json.loads(row) for row in (scratch_dir / "logs" / "server.log").read_text(encoding="utf-8").splitlines()]
            assert rows[0]["message"] == "world open"
            assert len(rows[0]["content_hash"]) == 64
        finally:
            await server.stop()
    asyncio.run(scenario())


def test_stop_during_content_refresh_preserves_the_published_world_and_retries(
    scratch_dir: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from karst41.server import app

    async def scenario() -> None:
        first = Server(scratch_dir, tcp=True)
        await first.start()
        await first.stop()
        old = scratch_dir/'content'/'tiles.json'
        original = old.read_bytes()
        local = scratch_dir/'content.local'/'text'/'motd.txt'
        local.parent.mkdir()
        local.write_text("A rain check.\n", encoding="utf-8")
        secret = load_secret(scratch_dir/'secrets'/'door.secret')
        refresh = Server(scratch_dir, tcp=True)
        copy = app.shutil.copyfile
        copies = 0

        def interrupt(source: Path, destination: Path) -> None:
            nonlocal copies
            copy(source, destination)
            copies += 1
            if copies == 2:
                refresh.request_stop()

        monkeypatch.setattr(app, 'PACKAGE_VERSION', 'test-update')
        with monkeypatch.context() as during:
            during.setattr(app.shutil, 'copyfile', interrupt)
            await refresh.run()
        assert copies == 2
        assert refresh.core.stop_requested and refresh.stopped.is_set()
        assert refresh.io.writer.closed and refresh.exit_code == 0
        assert refresh.world is None and refresh.status()['content_hash'] is None
        assert not refresh.connections and not refresh.tasks and not list((scratch_dir/'run').iterdir())
        assert not (scratch_dir/'content.next').exists() and not (scratch_dir/'content.previous').exists()
        assert old.read_bytes() == original and local.read_text(encoding="utf-8") == "A rain check.\n"
        assert storage_reader.meta(scratch_dir/'world.db', 'content_package_version') == PACKAGE_VERSION
        assert load_secret(scratch_dir/'secrets'/'door.secret') == secret

        retry = Server(scratch_dir, tcp=True)
        await retry.start()
        try:
            assert retry.core.motd == "A rain check."
            assert retry.world is not None
        finally:
            await retry.stop()
        assert storage_reader.meta(scratch_dir/'world.db', 'content_package_version') == 'test-update'
    asyncio.run(scenario())


def test_stop_after_publishing_content_closes_the_real_world_before_admission(
    scratch_dir: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def scenario() -> None:
        server = Server(scratch_dir, tcp=True)
        rebuild = server.rebuild

        def stop_after_rebuild(content: ContentTree) -> None:
            rebuild(content)
            server.request_stop()

        monkeypatch.setattr(server, "rebuild", stop_after_rebuild)
        await server.run()
        assert server.core.stop_requested and server.stopped.is_set()
        assert server.core.characters is not None and server.world is not None
        assert server.io.writer.closed and not server.tasks
        assert not list((scratch_dir/'run').iterdir())
        assert storage_reader.meta(scratch_dir/'world.db', 'content_package_version') == PACKAGE_VERSION
    asyncio.run(scenario())


def test_local_content_untouched(scratch_dir: Path) -> None:
    local = scratch_dir / "content.local"
    local.mkdir()
    marker = local / "text" / "motd.txt"
    marker.parent.mkdir()
    marker.write_text("You wait by the door.\n", encoding="utf-8")

    async def scenario() -> None:
        for _ in range(2):
            server = Server(scratch_dir, tcp=True, characters=False)
            await server.start()
            try:
                assert server.core.motd == "You wait by the door."
            finally:
                await server.stop()
        assert marker.read_text(encoding="utf-8") == "You wait by the door.\n"
    asyncio.run(scenario())


def test_operator_stop_and_audit(scratch_dir: Path) -> None:
    async def scenario() -> None:
        server = Server(scratch_dir, tcp=True, characters=False)
        await server.start()
        reader, writer = await login(scratch_dir, admin=True)
        try:
            writer.write(encode(Frame("admin.stop")))
            await writer.drain()
            assert (await asyncio.wait_for(read_frame(reader), 2)).type == "view"
            assert server.core.stop_requested
            # S47: the reply came after the audit's commit; the stop drains the log line.
            assert storage_reader.count(scratch_dir / "world.db", "SELECT count(*) FROM audit") == 1
        finally:
            await server.stop()
            writer.close()
            await writer.wait_closed()
        rows = (scratch_dir / "logs" / "audit.log").read_text(encoding="utf-8").splitlines()
        assert json.loads(rows[0])["command"] == "admin.stop"
    asyncio.run(scenario())


PARTIAL_HELLOS = 20


def test_failed_start_releases_lease_and_partial_hello_stops(scratch_dir: Path) -> None:
    async def scenario() -> None:
        local = scratch_dir / "content.local"
        local.mkdir()
        bad = local / "tiles.json"
        bad.write_text("not JSON", encoding="utf-8")
        with pytest.raises(ValueError, match="invalid content"):
            await Server(scratch_dir, tcp=True, characters=False).start()
        bad.unlink()
        # Bootstrap's failed temporary tree must not prevent a corrected retry.
        server = Server(scratch_dir, tcp=True, characters=False)
        await server.start()
        # A server holding partial hellos stops cleanly (#257). Wait until the
        # server has accepted every connection: a connection still in the
        # listen backlog, or admitted after the stop began, is reset by design.
        clients = []
        for _ in range(PARTIAL_HELLOS):
            reader, writer = await connect(scratch_dir)
            writer.write(b"\x00")
            await writer.drain()
            clients.append(writer)
        async with asyncio.timeout(5):
            while len(server.connections) < PARTIAL_HELLOS:
                await asyncio.sleep(0.01)
        await server.stop()
        for writer in clients:
            writer.close()
            await writer.wait_closed()  # A clean close, never ConnectionResetError.
        assert list((scratch_dir / "run").iterdir()) == []
    asyncio.run(scenario())


@pytest.mark.skipif(os.name == "nt", reason="asyncio Unix sockets unavailable on Windows")
def test_unix_socket_permissions_and_stale_probe(scratch_dir: Path) -> None:
    import socket

    async def scenario() -> None:
        run = scratch_dir / "run"
        run.mkdir()
        stale = socket.socket(socket.AF_UNIX)
        stale.bind(str(run / "karst41.sock"))
        stale.close()
        server = Server(scratch_dir)
        await server.start()
        try:
            assert (run / "karst41.sock").stat().st_mode & 0o777 == 0o600
            reader, writer = await login(scratch_dir)
            writer.close()
            await writer.wait_closed()
        finally:
            await server.stop()
    asyncio.run(scenario())
