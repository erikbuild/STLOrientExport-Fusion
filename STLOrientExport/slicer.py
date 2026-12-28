# ABOUTME: Sends an already turned file to PrusaSlicer, launching the app if needed. All waiting
# ABOUTME: and network activity happen outside Fusion's main thread.
import http.client
import os
from pathlib import Path
import plistlib
import re
import subprocess
import sys
import time

from .messages import ExportError, message
from .prusa_mcp import DEFAULT_PORT, MIN_VERSION, KeyRequired, PrusaSlicer, version_number
from .slicer_key import saved_key

STARTUP_SECONDS = 30


def installed_apps():
    """Yield version and path for standard installations, excluding older slicers."""
    if sys.platform == 'darwin':
        for root in (Path('/Applications'), Path.home() / 'Applications'):
            for app in root.glob('PrusaSlicer*.app'):
                try:
                    with (app / 'Contents/Info.plist').open('rb') as file:
                        info = plistlib.load(file)
                    version = version_number(info['CFBundleVersion'].removeprefix('PrusaSlicer-'))
                    if info['CFBundleExecutable'] == 'PrusaSlicer' and version and version >= MIN_VERSION:
                        yield version, app
                except (KeyError, OSError, ValueError, plistlib.InvalidFileException):
                    continue
    elif sys.platform == 'win32':
        # PrusaSlicer's Windows beta is a portable zip with a versioned folder.
        for directory in ('ProgramFiles', 'LOCALAPPDATA'):
            if directory not in os.environ:
                continue
            root = Path(os.environ[directory])
            for parent in (root, root / 'Prusa3D', root / 'Programs'):
                for app in parent.glob('PrusaSlicer-*/PrusaSlicer.exe'):
                    version = version_number(app.parent.name.removeprefix('PrusaSlicer-'))
                    if version and version >= MIN_VERSION:
                        yield version, app


def launch(configured_path):
    """Launch without a document. A filename at startup can be lost or opened as a project."""
    try:
        if configured_path:
            app = Path(configured_path).expanduser()
        else:
            _, app = max(installed_apps(), default=(None, None))
        if app and app.is_absolute():
            if sys.platform == 'darwin' and app.suffix.lower() == '.app' and app.is_dir():
                subprocess.run(['/usr/bin/open', '-a', str(app)], check=True, timeout=10)
                return
            if sys.platform == 'win32' and app.suffix.lower() == '.exe' and app.is_file():
                os.startfile(str(app), arguments='--single-instance')
                return
    except (OSError, TypeError, ValueError, RuntimeError, subprocess.SubprocessError):
        pass
    raise ExportError(message('slicer_start'))


def connect(client, app_path, supplied_key, stopped):
    """Only retry startup. A failed import may already have added the part to the bed."""
    deadline = time.monotonic() + STARTUP_SECONDS
    launched = False
    while not stopped.is_set():
        try:
            client.initialize()
            return
        except KeyRequired:
            if stopped.is_set():
                return
            try:
                client.key = supplied_key or saved_key(client.port)
            except (OSError, ValueError):
                raise ExportError(message('key_read_failed')) from None
            if not client.key or not re.fullmatch(r'[A-Za-z0-9._~+/=-]+', client.key):
                raise KeyRequired()
            client.initialize()
            return
        except ConnectionRefusedError:
            if stopped.is_set():
                return
            if not launched:
                launch(app_path)
                launched = True
            if time.monotonic() >= deadline:
                raise ExportError(message('slicer_offline', port=client.port))
            stopped.wait(0.3)


def send_model(path, config, supplied_key, stopped):
    """Send one model. A returned warning means the part has already arrived."""
    port = config.get('prusaslicer_port', DEFAULT_PORT)
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ExportError(message('slicer_port'))
    client = PrusaSlicer(port)
    sent = False
    try:
        connect(client, config.get('prusaslicer_path'), supplied_key, stopped)
        deadline = time.monotonic() + STARTUP_SECONDS
        while not stopped.is_set() and not client.bed_ready():
            if time.monotonic() >= deadline:
                raise ExportError(message('slicer_loading'))
            stopped.wait(0.3)
        if stopped.is_set():
            return
        sent = True
        warning = client.import_model(path)
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError,
            TypeError, AttributeError, StopIteration):
        raise ExportError(message('slicer_unconfirmed' if sent else 'slicer_protocol')) from None

    if supplied_key and client.key and not stopped.is_set():
        try:
            saved_key(port, supplied_key)
        except (OSError, ValueError):
            return '\n\n'.join(filter(None, (warning, message('key_save_failed'))))
    return warning
