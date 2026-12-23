import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class BrowserLauncherTests(unittest.TestCase):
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
        return subprocess.run([sys.executable, "-c", code], capture_output=True,
                              text=True, timeout=15, env=dict(os.environ, RPCS_DATA_DIR=str(directory)))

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
            result = subprocess.run([sys.executable, "browser_launcher.py"], capture_output=True,
                                    text=True, timeout=15, env=dict(os.environ, RPCS_DATA_DIR=str(invalid)))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("RPCS startup failed", result.stderr)
