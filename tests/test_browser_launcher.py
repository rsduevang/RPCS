import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from desktop import LauncherServer


class BrowserLauncherTests(unittest.TestCase):
    def test_numeric_bind_without_reverse_dns(self):
        with patch("socket.getfqdn", side_effect=AssertionError("unexpected reverse DNS")):
            with LauncherServer(("127.0.0.1", 0), None) as server:
                self.assertEqual(server.server_name, "127.0.0.1")
                self.assertGreater(server.server_port, 0)
                self.assertEqual(server.server_port, server.socket.getsockname()[1])

    def run_child(self, directory, code):
        diagnostic = "import faulthandler; faulthandler.dump_traceback_later(10)\n"
        try:
            return subprocess.run(
                [sys.executable, "-u", "-c", diagnostic + code], capture_output=True,
                text=True, timeout=15, env=dict(os.environ, RPCS_DATA_DIR=str(directory)))
        except subprocess.TimeoutExpired as error:
            self.fail(f"Launcher timed out. stdout={error.stdout!r} stderr={error.stderr!r}")

    def run_launcher(self, directory):
        # Replace only the OS browser. A real HTTP request must succeed before open.
        code = """
import browser_launcher
import urllib.request
def visit(url):
    assert url.startswith('http://127.0.0.1:')
    with urllib.request.urlopen(url, timeout=3) as page:
        assert b'<title>RPCS' in page.read()
    print('Browser ready')
    raise KeyboardInterrupt
browser_launcher.webbrowser.open = visit
try:
    browser_launcher.launch()
except KeyboardInterrupt:
    pass
"""
        return self.run_child(directory, code)

    def test_browser_after_readiness_and_existing_library(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder) / "library"
            for attempt in range(2):
                result = self.run_launcher(data)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("Browser ready", result.stdout)
                songs = data / "songs"
                if not attempt:
                    self.assertTrue(list(songs.glob("*.pro")))
                    (songs / "mine.pro").write_text("{title: Mine}")
            self.assertEqual((songs / "mine.pro").read_text(), "{title: Mine}")

    def test_invalid_library(self):
        with tempfile.TemporaryDirectory() as folder:
            invalid = Path(folder) / "file"
            invalid.touch()
            result = self.run_child(invalid, "import runpy; runpy.run_path('browser_launcher.py', run_name='__main__')")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("RPCS startup failed", result.stderr)
