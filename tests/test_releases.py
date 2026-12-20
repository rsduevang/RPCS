import io
import hashlib
import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.request
from types import SimpleNamespace
from unittest.mock import patch

import app
import https_trust
import native_update


class ReleaseTest(unittest.TestCase):
    def test_entire_history_is_available_in_danish(self):
        english = app.changelog()["entries"]
        danish = app.changelog("da")["entries"]
        self.assertTrue(danish)
        self.assertEqual([x["heading"] for x in english], [x["heading"] for x in danish])
        labels = {"Added": "Nyt", "Changed": "Ændret", "Fixed": "Rettet"}
        for original, translated in zip(english, danish):
            self.assertEqual([labels[s["heading"]] for s in original["sections"]],
                             [s["heading"] for s in translated["sections"]])
            self.assertEqual([len(s["changes"]) for s in original["sections"]],
                             [len(s["changes"]) for s in translated["sections"]])

    @patch.dict(app.os.environ, {"RPCS_DESKTOP": "1"})
    @patch("app.platform.machine", return_value="AMD64")
    @patch("app.sys", SimpleNamespace(platform="win32"))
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

    @patch("https_trust.sys", SimpleNamespace(platform="win32"))
    @patch("app.ssl.create_default_context")
    def test_windows_updater_loads_only_server_auth_trusted_roots(self, default_context):
        roots = [
            (b"trusted-all", "x509_asn", True),
            (b"trusted-server", "x509_asn", {app.ssl.Purpose.SERVER_AUTH.oid}),
            (b"untrusted-server", "x509_asn", {"1.2.3.4"}),
            (b"other-encoding", "pkcs_7_asn", True),
        ]
        with patch.object(app.ssl, "enum_certificates", return_value=roots, create=True):
            context = app.github_update_context()
        self.assertIs(context, default_context.return_value)
        pem = context.load_verify_locations.call_args.kwargs["cadata"]
        self.assertIn(app.ssl.DER_cert_to_PEM_cert(b"trusted-all"), pem)
        self.assertIn(app.ssl.DER_cert_to_PEM_cert(b"trusted-server"), pem)
        self.assertNotIn(app.ssl.DER_cert_to_PEM_cert(b"untrusted-server"), pem)
        self.assertNotIn(app.ssl.DER_cert_to_PEM_cert(b"other-encoding"), pem)

    @patch.dict(app.os.environ, {"RPCS_DESKTOP": "1"})
    @patch("app.platform.machine", return_value="AMD64")
    @patch("app.sys", SimpleNamespace(platform="win32"))
    @patch("app.urllib.request.urlopen")
    def test_public_release_requires_no_token(self, urlopen, _machine):
        installer = f"{app.RELEASES_URL}/download/v0.5.5/RPCS-Windows-x64-Setup.exe"
        release = {"tag_name": "v0.5.5", "zipball_url": "https://api.github.com/repos/rsduevang/RPCS/zipball/v0.5.5",
                   "assets": [{"name": "RPCS-Windows-x64-Setup.exe", "browser_download_url": installer}]}
        urlopen.return_value = io.BytesIO(json.dumps(release).encode())
        with patch.object(app, "app_version", return_value="0.5.2"):
            result = app.latest_github_release()
        self.assertTrue(result["update_available"])
        self.assertEqual(result["installer_url"], installer)
        self.assertIsNone(urlopen.call_args.args[0].get_header("Authorization"))
        context = urlopen.call_args.kwargs["context"]
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, app.ssl.CERT_REQUIRED)

    @patch("https_trust.certifi", SimpleNamespace(where=lambda: "public-ca.pem"))
    @patch("https_trust.sys", SimpleNamespace(platform="linux"))
    @patch("https_trust.ssl.create_default_context")
    def test_bundled_public_roots_are_explicitly_loaded(self, default_context):
        context = app.github_update_context()
        default_context.assert_called_once_with()
        context.load_verify_locations.assert_called_once_with(cafile="public-ca.pem")

    @patch.dict(app.os.environ, {"RPCS_DESKTOP": "1"})
    @patch("app.platform.machine", return_value="AMD64")
    @patch("app.sys", SimpleNamespace(platform="win32"))
    @patch("app.urllib.request.urlopen")
    def test_release_order_and_digest(self, urlopen, _machine):
        digest = "sha256:" + "a" * 64
        url = f"{app.RELEASES_URL}/download/v0.10.0/RPCS-Windows-x64-Setup.exe"
        release = {"tag_name": "v0.10.0", "zipball_url": "https://api.github.com/repos/rsduevang/RPCS/zipball/v0.10.0",
                   "body": "English\n## Versionshistorik (Dansk)\nDansk",
                   "assets": [{"name": "RPCS-Windows-x64-Setup.exe", "browser_download_url": url, "digest": digest, "size": 20}]}
        with patch.object(app, "app_version", return_value="0.9.0"):
            urlopen.return_value = io.BytesIO(json.dumps(release).encode())
            result = app.latest_github_release()
            self.assertTrue(result["update_available"])
            self.assertEqual(result["installer_digest"], digest)
            self.assertEqual(result["release_notes_da"], "Dansk")
            release["prerelease"] = True
            urlopen.return_value = io.BytesIO(json.dumps(release).encode())
            self.assertFalse(app.latest_github_release()["update_available"])
        release["prerelease"] = False
        urlopen.return_value = io.BytesIO(json.dumps(release).encode())
        with patch.object(app, "app_version", return_value="0.10.0"):
            self.assertFalse(app.latest_github_release()["update_available"])

    def test_update_preference_persistence(self):
        with tempfile.TemporaryDirectory() as root, patch.object(app, "DATA_DIR", Path(root)):
            self.assertTrue(app.update_preferences()["automatic"])
            app.save_update_preferences(False)
            self.assertFalse(app.update_preferences()["automatic"])
            app.save_update_preferences(True)
            self.assertTrue(app.update_preferences()["automatic"])

    def test_installer_verification_and_cancellation(self):
        content = b"RPCS test installer bytes"
        release = {"latest_version": "v0.10.0",
                   "installer_url": f"{app.RELEASES_URL}/download/v0.10.0/RPCS-Windows-x64-Setup.exe",
                   "installer_digest": "sha256:" + hashlib.sha256(content).hexdigest(),
                   "installer_size": len(content)}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            cancel = threading.Event()
            progress = []
            with patch.object(native_update.urllib.request, "urlopen", return_value=io.BytesIO(content)):
                downloaded = native_update.download_installer(release, path, cancel, progress.append, None)
            self.assertEqual(downloaded.read_bytes(), content)
            self.assertEqual(progress[-1], 100)
            downloaded.unlink()
            with patch.object(native_update.urllib.request, "urlopen", return_value=io.BytesIO(b"x" * len(content))):
                with self.assertRaisesRegex(native_update.UpdateError, "checksum mismatch"):
                    native_update.download_installer(release, path, cancel, progress.append, None)
            self.assertEqual(list(path.iterdir()), [])
            cancel.set()
            with patch.object(native_update.urllib.request, "urlopen", return_value=io.BytesIO(content)):
                with self.assertRaisesRegex(native_update.UpdateError, "cancelled"):
                    native_update.download_installer(release, path, cancel, progress.append, None)
            self.assertEqual(list(path.iterdir()), [])

    def test_native_install_handoff_uses_platform_installer(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            asset = path / "installer"
            asset.write_bytes(b"test")
            digest = native_update.installer_checksum(asset)
            result = path / "result.txt"
            for platform in ("win32", "darwin", "linux"):
                with self.subTest(platform=platform), \
                        patch.object(native_update.sys, "platform", platform), \
                        patch.object(native_update.subprocess, "Popen") as start, \
                        patch.object(native_update.subprocess, "CREATE_NO_WINDOW", 0, create=True), \
                        patch.object(native_update.shutil, "which", return_value="powershell.exe"), \
                        patch.object(native_update, "prepare_macos_bundle", return_value=(path / "RPCS.app", path / "previous.app", path / "new.app")):
                    native_update.start_handoff(asset, digest, result)
                    command = start.call_args.args[0]
                    self.assertEqual(result.read_text(), "pending")
                    if platform == "win32":
                        self.assertEqual(command[0], "powershell.exe")
                        self.assertIn("-Verb RunAs", command[-1])
                    elif platform == "darwin":
                        self.assertIn("/usr/bin/open", command[2])
                    else:
                        self.assertIn("/usr/bin/pkexec /usr/bin/dpkg", command[2])
            with patch.object(native_update.subprocess, "Popen") as start:
                with self.assertRaisesRegex(native_update.UpdateError, "checksum mismatch"):
                    native_update.start_handoff(asset, "a" * 64, result)
                start.assert_not_called()
