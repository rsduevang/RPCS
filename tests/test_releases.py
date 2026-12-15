import io
import json
import unittest
import urllib.request
from unittest.mock import patch

import app


class ReleaseTest(unittest.TestCase):
    def test_entire_history_is_available_in_danish(self):
        english = app.changelog()["entries"]
        danish = app.changelog("da")["entries"]
        self.assertTrue(danish)
        self.assertEqual(["Under udvikling" if x["heading"] == "Unreleased" else x["heading"] for x in english],
                         [x["heading"] for x in danish])
        labels = {"Added": "Nyt", "Changed": "Ændret", "Fixed": "Rettet"}
        for original, translated in zip(english, danish):
            self.assertEqual([labels[s["heading"]] for s in original["sections"]],
                             [s["heading"] for s in translated["sections"]])
            self.assertEqual([len(s["changes"]) for s in original["sections"]],
                             [len(s["changes"]) for s in translated["sections"]])

    @patch.dict(app.os.environ, {"RPCS_DESKTOP": "1"})
    @patch("app.platform.machine", return_value="AMD64")
    @patch("app.sys.platform", "win32")
    @patch("app.urllib.request.urlopen")
    def test_authenticated_desktop_check_selects_published_installer(self, urlopen, _machine):
        installer = f"{app.RELEASES_URL}/download/v0.5.1/RPCS-Windows-x64-Setup.exe"
        release = {
            "tag_name": "v0.5.1",
            "zipball_url": "https://api.github.com/repos/rsduevang/RPCS/zipball/v0.5.1",
            "assets": [{"name": "RPCS-Windows-x64-Setup.exe", "browser_download_url": installer}],
        }
        urlopen.return_value = io.BytesIO(json.dumps(release).encode())
        token = "github_pat_test_for_rpcsonly"
        with patch.object(app, "app_version", return_value="0.5.0"):
            result = app.latest_github_release(token)
        self.assertTrue(result["update_available"])
        self.assertEqual(result["installer_url"], installer)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.unredirected_hdrs.get("Authorization"), f"Bearer {token}")
        redirected = urllib.request.HTTPRedirectHandler().redirect_request(
            request, None, 302, "Found", {}, "https://codeload.github.com/rsduevang/RPCS/zip/v0.5.1"
        )
        self.assertIsNone(redirected.get_header("Authorization"))
