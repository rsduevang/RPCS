"""Run RPCS locally without the native desktop runtime."""

import http.client
import os
import sys
import threading
import webbrowser
from pathlib import Path

from desktop import LauncherServer, default_data_dir


def launch():
    directory = Path(os.environ.get("RPCS_DATA_DIR", default_data_dir())).expanduser()
    os.environ["RPCS_DATA_DIR"] = str(directory)
    os.environ["RPCS_HOST"] = "127.0.0.1"
    os.environ.pop("RPCS_DESKTOP", None)
    print(f"RPCS library: {directory}", flush=True)
    import app

    # Ask the OS for an unused port so we never open another local service.
    with LauncherServer(("127.0.0.1", 0), app.RPCSHandler) as server:
        port = server.server_port
        os.environ["RPCS_PORT"] = str(port)
        app.initialize_library()
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            probe = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            try:
                probe.request("GET", "/")
                response = probe.getresponse()
                if response.status != 200 or b"<title>RPCS" not in response.read():
                    raise RuntimeError(f"RPCS home page unavailable (HTTP {response.status})")
            finally:
                probe.close()
            url = f"http://127.0.0.1:{port}/"
            print(f"Open {url} on this computer. Press Ctrl+C to stop.", flush=True)
            try:
                if not webbrowser.open(url):
                    print("Open the address above manually.", flush=True)
            except (OSError, webbrowser.Error) as error:
                print(f"Browser failed ({error}). Open the address above manually.", flush=True)
            worker.join()
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    try:
        launch()
    except KeyboardInterrupt:
        pass
    except Exception as error:
        sys.exit(f"RPCS startup failed: {error}. Check requirements.txt and library permissions.")
