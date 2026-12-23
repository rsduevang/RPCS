"""Exercise the unpackaged and DMG-installed Mac apps on a GUI runner."""

import http.client
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time


def check_page(port):
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
    try:
        client.request("GET", "/")
        page = client.getresponse()
        if page.status != 200 or b"<title>RPCS" not in page.read():
            raise RuntimeError(f"Unexpected RPCS page (HTTP {page.status})")
    finally:
        client.close()


def launch(bundle, data, report):
    from AppKit import NSRunningApplication

    log = data / "desktop.log"
    log.unlink(missing_ok=True)
    env = dict(os.environ, RPCS_DATA_DIR=str(data), RPCS_HOST="127.0.0.1", RPCS_PORT="0")
    with report.with_suffix(".out").open("w") as console:
        process = subprocess.Popen([bundle / "Contents/MacOS/RPCS"], env=env,
                                   stdout=console, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError(f"{bundle} exited early ({process.returncode})")
                messages = log.read_text(errors="replace") if log.exists() else ""
                port = re.search(r"server listening on port (\d+)", messages)
                if port and "RPCS window shown" in messages and "RPCS page loaded" in messages:
                    check_page(int(port[1]))
                    break
                time.sleep(0.25)
            else:
                subprocess.run(["sample", str(process.pid), "3", "-file",
                                str(report.with_suffix(".sample"))], timeout=15, check=False)
                raise TimeoutError(f"{bundle} failed to show the RPCS window within 60 seconds")
            app = NSRunningApplication.runningApplicationWithProcessIdentifier_(process.pid)
            if not app or not app.terminate() or process.wait(timeout=15) != 0:
                raise RuntimeError(f"{bundle} failed to quit cleanly")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
            if log.exists():
                report.write_bytes(log.read_bytes())


def exercise(bundle, folder, reports):
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(bundle)], check=True)
    data = folder / "library"
    launch(bundle, data, reports / "fresh.log")
    songs = sorted((data / "songs").glob("*.pro"))
    if not songs:
        raise RuntimeError("Fresh launch did not create the demo song")
    fixture = data / "songs" / "smoke-test.pro"
    contents = b"{title: Smoke Test}\n[C]Hello\n"
    fixture.write_bytes(contents)
    launch(bundle, data, reports / "existing.log")
    if fixture.read_bytes() != contents:
        raise RuntimeError("Relaunch changed the test song")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        reports = Path(sys.argv[2])
        reports.mkdir(parents=True, exist_ok=True)
        exercise(Path(sys.argv[1]).resolve(), Path(tmp), reports)
