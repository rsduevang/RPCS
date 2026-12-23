"""Native desktop launcher for the RPCS local master."""

from __future__ import annotations

import json
import logging
import os
import shutil
import socketserver
from http.server import ThreadingHTTPServer
import sys
import threading
import tempfile
from pathlib import Path


class LauncherServer(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer normally resolves the hostname synchronously. The launchers
        # use numeric addresses and only need the port assigned by the OS.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def default_data_dir() -> Path:
    if sys.platform == "win32":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return root / "RPCS"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "RPCS"
    root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return root / "rpcs"


def prepare_data_dir() -> Path:
    data_dir = Path(os.environ.get("RPCS_DATA_DIR", default_data_dir())).expanduser()
    legacy_data_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    # Migrate an existing source-checkout data folder once, without merging over
    # an existing desktop library or overwriting any of its settings.
    try:
        same_path = legacy_data_dir.resolve() == data_dir.resolve()
        destination_has_data = any(data_dir.iterdir())
        if legacy_data_dir.is_dir() and not same_path and not destination_has_data:
            shutil.copytree(legacy_data_dir, data_dir, dirs_exist_ok=True)
    except OSError as error:
        raise RuntimeError(f"Could not prepare RPCS data folder {data_dir}: {error}") from error

    os.environ["RPCS_DATA_DIR"] = str(data_dir)
    return data_dir


def window_options(path, screens):
    options = dict(width=1440, height=940, maximized=True)
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        if type(saved["maximized"]) is not bool:
            raise ValueError
        x, y, w, h = (saved[k] for k in ("x", "y", "width", "height"))
        if not all(type(v) is int for v in (x, y, w, h)) or min(w, h) <= 0:
            raise ValueError
        options.update(maximized=saved["maximized"])
    except (OSError, ValueError, KeyError, TypeError):
        x = y = None
        w, h = options["width"], options["height"]
    if screens:
        # A projector or secondary monitor may have been disconnected since the gig.
        screen = next((s for s in screens if x is not None and
                       s.x <= x + w // 2 < s.x + s.width and
                       s.y <= y + h // 2 < s.y + s.height), screens[0])
        w, h = min(max(900, w), screen.width), min(max(620, h), screen.height)
        if x is not None:
            options.update(x=max(screen.x, min(x, screen.x + screen.width - w)),
                           y=max(screen.y, min(y, screen.y + screen.height - h)))
    options.update(width=w, height=h, min_size=(min(900, w), min(620, h)))
    return options


def window_snapshot(native, initial):
    # Read the native frame synchronously on the GUI thread during closing.
    # Restore bounds avoid saving a minimized position or a maximized window.
    if sys.platform == "win32":
        maximized = str(native.WindowState) == "Maximized"
        rect = native.Bounds if str(native.WindowState) == "Normal" else native.RestoreBounds
        scale = getattr(native, "_scale", 1) or 1
        frame = [v / scale for v in (rect.X, rect.Y, rect.Width, rect.Height)]
    elif sys.platform == "darwin":
        import AppKit
        maximized = bool(native.isZoomed())
        rect = native.frame()
        content = native.contentRectForFrameRect_(rect)
        top = AppKit.NSScreen.screens()[0].frame().size.height
        frame = [rect.origin.x, top - rect.origin.y - rect.size.height, content.size.width, content.size.height]
        if maximized:
            frame[2:] = [initial["width"], initial["height"]]
    else:
        maximized = native.isMaximized()
        rect = native.normalGeometry()
        frame = [rect.x(), rect.y(), rect.width(), rect.height()]
        if not (maximized or native.isMinimized()):
            frame = [native.x(), native.y(), native.width(), native.height()]
    x, y, width, height = map(round, frame)
    return dict(x=x, y=y, width=width, height=height, maximized=maximized)


def remember_window(window, path, initial):
    before_fullscreen = None
    lock = threading.Lock()

    def toggle_rpc_fullscreen(exit_only=False):
        nonlocal before_fullscreen
        with lock:
            if before_fullscreen is None:
                if exit_only:
                    return
                before_fullscreen = window_snapshot(window.native, initial)
                if before_fullscreen["maximized"] and sys.platform == "win32":
                    window.restore()
                window.toggle_fullscreen()
            else:
                window.toggle_fullscreen()
                if before_fullscreen["maximized"] and sys.platform != "darwin":
                    window.maximize()
                before_fullscreen = None

    def save():
        try:
            state = before_fullscreen or window_snapshot(window.native, initial)
            with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
                json.dump(state, tmp)
            os.replace(tmp.name, path)
        except Exception:
            logging.exception("Could not save desktop window position")

    window.events.closing += save
    window.expose(toggle_rpc_fullscreen)


def save_transfer_archive(window, archive, validate_song):
    import band_transfer
    import webview

    try:
        band_transfer.open_archive(archive, validate_song)
        filename = f"rpcs-{archive['kind']}-{archive['created'].replace(':', '-').replace('+', '-')}.rpcs"
        selected = window.create_file_dialog(
            webview.FileDialog.SAVE if hasattr(webview, "FileDialog") else webview.SAVE_DIALOG,
            save_filename=filename,
            file_types=("RPCS archives (*.rpcs)",),
        )
        if not selected:
            return {"saved": False}
        destination = Path(selected if isinstance(selected, str) else selected[0])
        with destination.open("wb") as file:
            file.write(band_transfer.canonical(archive))
        return {"saved": True, "name": destination.name}
    except (OSError, ValueError, TypeError) as error:
        logging.warning("Could not save RPCS archive: %s", error)
        return {"saved": False, "error": "Could not save the archive. Choose a writable location."}


def main() -> None:
    if sys.platform == "darwin":
        # Capture failures before the library and its log directory exist.
        logs = Path.home() / "Library" / "Logs" / "RPCS"
        try:
            logs.mkdir(parents=True, exist_ok=True)
            logging.basicConfig(filename=logs / "startup.log", level=logging.INFO,
                                format="%(asctime)s %(levelname)s %(message)s")
            logging.info("Preparing RPCS data directory")
        except OSError:
            pass
    try:
        data_dir = prepare_data_dir()
    except Exception:
        logging.exception("Could not prepare RPCS data directory")
        raise
    logging.basicConfig(
        filename=data_dir / "desktop.log", force=True,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    logging.info("RPCS data directory ready: %s", data_dir)
    try:
        run_desktop(data_dir)
    except Exception:
        logging.exception("RPCS desktop startup failed")
        raise


def run_desktop(data_dir):
    os.environ.setdefault("RPCS_HOST", "0.0.0.0")
    os.environ["RPCS_DESKTOP"] = "1"
    preferred_port = int(os.environ.get("RPCS_PORT", "8000"))

    if sys.platform.startswith("linux"):
        os.environ.setdefault("PYWEBVIEW_GUI", "qt")

    logging.info("Importing webview")
    import webview
    logging.info("Importing RPCS server")
    import app as rpcs

    logging.info("Initializing library")
    rpcs.initialize_library()
    logging.info("Binding server on preferred port %s", preferred_port)
    try:
        server = LauncherServer((os.environ["RPCS_HOST"], preferred_port), rpcs.RPCSHandler)
    except OSError:
        # A second RPCS instance should still be usable; its join URL is built
        # with this actual port, so phones and tablets can still connect.
        server = LauncherServer((os.environ["RPCS_HOST"], 0), rpcs.RPCSHandler)
    os.environ["RPCS_PORT"] = str(server.server_address[1])
    rpcs.connections.discover(server)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    logging.info("RPCS desktop server listening on port %s; data folder %s", server.server_address[1], data_dir)

    try:
        state_path = data_dir / "window.json"
        logging.info("Reading display geometry")
        initial = window_options(state_path, webview.screens)
        logging.info("Creating desktop window")
        window = webview.create_window(
            "RPCS - Rehearsal, Performance & Chord System",
            f"http://127.0.0.1:{server.server_address[1]}",
            **initial,
        )
        def save_archive(archive):
            return save_transfer_archive(window, archive, rpcs.validate_song)

        window.expose(save_archive)
        from native_update import NativeUpdater
        updater = NativeUpdater(data_dir, window, rpcs.latest_github_release, rpcs.github_update_context)
        window.expose(updater.update_support, updater.update_progress, updater.cancel_update,
                      updater.prepare_update, updater.launch_update)
        window.events.closed += updater.cancel_update
        remember_window(window, state_path, initial)
        def shown():
            logging.info("RPCS window shown")

        def loaded():
            logging.info("RPCS page loaded")

        window.events.shown += shown
        window.events.loaded += loaded
        webview.start(debug=False)
    except Exception:
        logging.exception("RPCS desktop window failed to start")
        raise
    finally:
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=5)


if __name__ == "__main__":
    main()
