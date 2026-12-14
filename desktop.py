"""Native desktop launcher for the RPCS local master."""

from __future__ import annotations

import logging
import os
import shutil
import sys
import threading
from pathlib import Path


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


def main() -> None:
    data_dir = prepare_data_dir()
    logging.basicConfig(
        filename=data_dir / "desktop.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    os.environ.setdefault("RPCS_HOST", "0.0.0.0")
    preferred_port = int(os.environ.get("RPCS_PORT", "8000"))

    if sys.platform.startswith("linux"):
        os.environ.setdefault("PYWEBVIEW_GUI", "qt")

    import webview
    import app as rpcs

    rpcs.initialize_library()
    try:
        server = rpcs.ThreadingHTTPServer((os.environ["RPCS_HOST"], preferred_port), rpcs.RPCSHandler)
    except OSError:
        # A second RPCS instance should still be usable; its join URL is built
        # with this actual port, so phones and tablets can still connect.
        server = rpcs.ThreadingHTTPServer((os.environ["RPCS_HOST"], 0), rpcs.RPCSHandler)
    os.environ["RPCS_PORT"] = str(server.server_address[1])
    rpcs.connections.discover(server)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    logging.info("RPCS desktop server listening on port %s; data folder %s", server.server_address[1], data_dir)

    try:
        webview.create_window(
            "RPCS - Rehearsal, Performance & Chord System",
            f"http://127.0.0.1:{server.server_address[1]}",
            width=1440,
            height=940,
            min_size=(900, 620),
        )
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
