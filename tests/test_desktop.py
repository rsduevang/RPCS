import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import desktop


class WindowTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "window.json"
        self.primary = SimpleNamespace(x=0, y=0, width=1920, height=1080)
        self.left = SimpleNamespace(x=-1280, y=0, width=1280, height=800)

    def test_first_start_and_bad_file(self):
        for value in (None, "invalid", "{}", '{"maximized":"false"}'):
            if value:
                self.path.write_text(value)
            settings = desktop.window_options(self.path, [self.primary])
            self.assertTrue(settings["maximized"])
            self.assertFalse(settings.get("fullscreen"))

    def test_restore_and_unplugged_monitor(self):
        self.path.write_text(json.dumps(dict(x=-1200, y=48, width=1000, height=700, maximized=False)))
        options = desktop.window_options(self.path, [self.primary, self.left])
        self.assertEqual((options["x"], options["y"]), (-1200, 48))
        self.assertFalse(options["maximized"])
        self.assertEqual(desktop.window_options(self.path, [self.primary])["x"], 0)

    @patch("desktop.sys.platform", "win32")
    def test_restore_bounds_at_high_dpi(self):
        rect = SimpleNamespace(X=90, Y=75, Width=1500, Height=1050)
        native = SimpleNamespace(WindowState="Maximized", RestoreBounds=rect, _scale=1.5)
        self.assertEqual(desktop.window_snapshot(native, {}),
                         dict(x=60, y=50, width=1000, height=700, maximized=True))
