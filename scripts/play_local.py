"""Play Karst 41 locally. Start fresh unless you ask to keep a visitor.

This development host replaces NetBBS's drop file and launch only.
The foreground service and the unprivileged door are separate processes.
No deployed install, package install or special game command.
"""

import argparse
from collections.abc import Iterator
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def sandbox(root: Path) -> Iterator[Path]:
    """Only remove a directory we made ourselves, after both children exited."""
    scratch = root / '.test-tmp'
    scratch.mkdir(mode=0o700, exist_ok=True)
    home = scratch / 'play-local'
    if scratch.is_symlink() or scratch.is_junction() or scratch.resolve() != scratch:
        raise RuntimeError(f'Use a private, local scratch directory at {scratch}.')
    try:
        home.mkdir(mode=0o700)
    except FileExistsError:
        raise RuntimeError(f'{home} already exists. Check for an active session. '
                           'Move any abandoned folder aside before relaunching.') from None
    original = home.stat()
    # Keep diagnostic evidence on abnormal exit. In particular, never
    # clean a world while its listener or writer could still own it.
    yield home
    if (home.is_dir() and not home.is_symlink() and not home.is_junction()
            and home.resolve() == home and os.path.samestat(home.stat(), original)):
        shutil.rmtree(home)


def visit_build(root: Path) -> str:
    """The installer keeps local content on a same-version restart (#394)."""
    src = root / 'src' / 'karst41'
    files = sorted(path for path in src.rglob('*') if path.suffix in
                   ('.py', '.json', '.map', '.txt', '.md') and path.is_file())
    if not files:
        raise RuntimeError(f'Missing local game under {src}.')
    build = hashlib.sha256()
    for path in files:
        build.update(path.relative_to(src).as_posix().encode('utf-8') + b'\0')
        build.update(hashlib.sha256(path.read_bytes()).digest())
    return 'Karst 41 local visitor 1\n' + build.hexdigest() + '\n'


def saved_city(root: Path) -> Path:
    """One explicitly kept installation, never a path supplied on the command line."""
    folder = root / '.karst41-visit'
    world = folder / 'world'
    note = folder / 'visit.txt'
    stamp = visit_build(root)
    try:
        folder.mkdir(mode=0o700)
    except FileExistsError:
        for path in (folder, note, world, world / 'run'):
            if path.is_symlink() or path.is_junction() or path.resolve() != path:
                raise RuntimeError(f'The private visit cannot use a link at {path}.')
        if not note.is_file() or note.stat().st_size != len(stamp) or note.read_bytes() != stamp.encode('ascii'):
            raise RuntimeError(f'{folder} is not a visit for this build. Use the original build '
                               'or move the stopped visit to a safe place before starting another.')
        run = world / 'run'
        if any(os.path.lexists(run / item) for item in ('karst41.pid', 'port', 'karst41.sock')):
            raise RuntimeError(f'Check for a running local service at {world} before returning.')
    else:
        with note.open('xb') as marker:
            marker.write(stamp.encode('ascii'))
    return world


@contextmanager
def console() -> Iterator[None]:
    """Windows os.write needs both UTF-8 output and VT processing."""
    if os.name != 'nt':
        yield
        return
    import ctypes
    from ctypes import wintypes
    import msvcrt

    api = ctypes.WinDLL('kernel32', use_last_error=True)
    output = wintypes.HANDLE(msvcrt.get_osfhandle(sys.stdout.fileno()))
    mode = wintypes.DWORD()
    page = api.GetConsoleOutputCP()
    if not page or not api.GetConsoleMode(output, ctypes.byref(mode)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if not api.SetConsoleMode(output, mode.value | 5) or not api.SetConsoleOutputCP(65001):
            raise ctypes.WinError(ctypes.get_last_error())
        yield
    finally:
        api.SetConsoleOutputCP(page)
        api.SetConsoleMode(output, mode.value)


def host_environment(home: Path, width: int, height: int, colour: str, world: Path) -> dict[str, str]:
    drop = home / 'door_info.json'
    drop.write_text(json.dumps({
        'user_id': 1, 'handle': 'Guest', 'node_name': 'Local',
        'terminal_width': width, 'terminal_height': height, 'color_depth': colour,
        'session_limit_seconds': 7200,
    }), encoding='utf-8')
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(('KARST41_', 'DOOR_', 'NETBBS_', 'PYTHON'))}
    return dict(env, NETBBS_DOOR_INFO=str(drop), DOOR_KARST41_INSTALL_DIR=str(world),
                PYTHONPATH=str(ROOT / 'src'), PYTHONNOUSERSITE='1')


def play(home: Path, width: int, height: int, colour: str, *, saved: Path | None = None) -> int:
    world = saved if saved is not None else home / 'world'
    env = host_environment(home, width, height, colour, world)
    python = [sys.executable, '-B', '-X', 'utf8', '-m']
    install = ['--install-dir', str(world)]
    options = dict(cwd=ROOT, env=env)
    server = subprocess.Popen(
        [*python, 'karst41', 'serve', *install], stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, start_new_session=os.name != 'nt',
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0,
        **options)
    pid = world / 'run' / 'karst41.pid'
    try:
        deadline = time.monotonic() + 90
        # A Windows venv starts the interpreter through a redirector.
        # Its PID differs from the listener's. We start without a PID
        # or endpoint and hold the exclusive launcher directory.
        while not (pid.is_file() and pid.read_text('ascii').isdecimal()):
            if server.poll() is not None:
                raise RuntimeError('The local service failed to start.')
            if time.monotonic() >= deadline:
                raise RuntimeError('The local service did not open within 90 seconds.')
            time.sleep(.1)
        return subprocess.call([*python, 'karst41.door', '--local'], **options)
    finally:
        if server.poll() is None:
            # Use the normal authenticated, draining stop. A Ctrl-C or
            # lost listener can leave only the service's OS stop handler.
            requested = False
            if pid.is_file():
                try:
                    subprocess.run([*python, 'karst41', *install, 'stop'], **options,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=8, check=True)
                    requested = True
                except (OSError, subprocess.SubprocessError):
                    pass
            if not requested and server.poll() is None:
                if os.name == 'nt':
                    server.send_signal(signal.CTRL_BREAK_EVENT)
                else:
                    server.terminate()
            try:
                server.wait(timeout=15)
            except subprocess.TimeoutExpired:
                raise RuntimeError(f'Check the service at {world} before cleanup.') from None
        if server.returncode:
            raise RuntimeError(f'The service exited with code {server.returncode}. See {world / "logs"}.')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--colour', choices=('16', '256', 'truecolor'), default='256')
    parser.add_argument('--keep', action='store_true',
                        help='Keep or resume one private visit in .karst41-visit in this checkout.')
    args = parser.parse_args()
    if sys.version_info < (3, 12):
        parser.error('Use Python 3.12 or newer.')
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        parser.error('Open an interactive UTF-8 terminal, e.g. Windows Terminal.')
    width, height = os.get_terminal_size()
    if width < 80 or height < 24:
        parser.error(f'This window is {width}x{height}. Enlarge it to at least 80x24.')
    world = saved_city(ROOT) if args.keep else None
    if args.keep:
        print('Opening your private city. Ctrl-X then Y leaves. Use --keep again to return.', flush=True)
    else:
        print('Opening a fresh city. Ctrl-X then Y leaves and discards this session.', flush=True)
    with console(), sandbox(ROOT) as home:
        code = play(home, width, height, args.colour, saved=world)
    if args.keep:
        print('Local service stopped. Use --keep again in this checkout to return.')
    else:
        print('Local play ended. This temporary session has no save. The next run starts fresh.')
    return code


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, RuntimeError) as error:
        sys.exit(f'Local play failed. {error}')
