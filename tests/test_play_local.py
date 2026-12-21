"""The local host may start only a fresh private service and a regular door."""

import json
from pathlib import Path
import subprocess
from typing import Any
from unittest.mock import Mock

import pytest

from scripts import play_local


def test_play_refuses_to_claim_an_existing_install(tmp_path: Path) -> None:
    with play_local.sandbox(tmp_path) as home:
        keep = home / 'local-note'
        keep.write_bytes(b'other session')
        with pytest.raises(RuntimeError, match='already exists'):
            with play_local.sandbox(tmp_path):
                pytest.fail('A second launcher entered an active world')
        assert keep.read_bytes() == b'other session'
    assert not home.exists()


def test_keep_a_world_when_the_service_has_not_stopped(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match='not stopped'):
        with play_local.sandbox(tmp_path) as home:
            raise RuntimeError('not stopped')
    assert home.is_dir()


def test_use_the_new_listener_and_a_normal_fresh_caller(tmp_path: Path,
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('DOOR_KARST41_INSTALL_DIR', 'elsewhere')
    monkeypatch.setenv('DOOR_KARST41_PRESENTATION', 'off')
    monkeypatch.setenv('NETBBS_DOOR_INFO', 'another-drop')
    monkeypatch.setenv('KARST41_SESSION_LIMIT', '30')
    monkeypatch.setenv('NETBBS_TOKEN', 'never-forward')
    world = tmp_path / 'world'
    service = Mock(spec=subprocess.Popen)
    service.pid = 60
    service.returncode = None
    service.poll.return_value = None
    events: list[str] = []

    def start(args: list[str], **kwargs: Any) -> Mock:
        assert args[-4:] == ['karst41', 'serve', '--install-dir', str(world)]
        assert '--spawn-zone' not in args
        (world / 'run').mkdir(parents=True)
        # Windows venv redirector and listener are two processes.
        (world / 'run' / 'karst41.pid').write_text('61', encoding='ascii')
        events.append('start')
        return service

    def door(args: list[str], **kwargs: Any) -> int:
        assert args[-2:] == ['karst41.door', '--local']
        env = kwargs['env']
        assert env['DOOR_KARST41_INSTALL_DIR'] == str(world)
        assert not {'DOOR_KARST41_PRESENTATION', 'KARST41_SESSION_LIMIT', 'NETBBS_TOKEN'} & env.keys()
        drop = Path(env['NETBBS_DOOR_INFO'])
        assert drop.parent == tmp_path
        assert json.loads(drop.read_text('utf-8')) == {
            'user_id': 1, 'handle': 'Guest', 'node_name': 'Local',
            'terminal_width': 132, 'terminal_height': 50, 'color_depth': 'truecolor',
            'session_limit_seconds': 7200,
        }
        events.append('play')
        return 0

    def stop(args: list[str], **kwargs: Any) -> None:
        assert args[-4:] == ['karst41', '--install-dir', str(world), 'stop']
        events.append('stop')
        service.returncode = 0

    monkeypatch.setattr(subprocess, 'Popen', start)
    monkeypatch.setattr(subprocess, 'call', door)
    monkeypatch.setattr(subprocess, 'run', stop)
    monkeypatch.setattr(play_local.time, 'sleep', lambda delay: pytest.fail('Listener is ready'))
    assert play_local.play(tmp_path, 132, 50, 'truecolor') == 0
    assert events == ['start', 'play', 'stop']
    service.wait.assert_called_once()
