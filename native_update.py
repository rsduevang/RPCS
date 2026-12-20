"""Download a published installer, verify its digest and hand off to the OS."""
from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request


WINDOWS_HANDOFF = r"""
$ErrorActionPreference = 'Stop'
$result = 'failed'
try {
    $previous = Get-Process -Id ([int]$env:RPCS_UPDATE_PID) -ErrorAction SilentlyContinue
    if ($previous) { $previous | Wait-Process -Timeout 60 }
    if ((Get-FileHash -LiteralPath $env:RPCS_UPDATE_ASSET -Algorithm SHA256).Hash -ne $env:RPCS_UPDATE_HASH) {
        throw 'Installer checksum mismatch'
    }
    $setup = Start-Process -FilePath $env:RPCS_UPDATE_ASSET -Verb RunAs -ArgumentList @('/SP-', '/SILENT', '/NORESTART', '/NOCLOSEAPPLICATIONS') -PassThru -Wait
    if ($setup.ExitCode -eq 0) { $result = 'success' }
} catch { }
Set-Content -LiteralPath $env:RPCS_UPDATE_RESULT -Value $result -Encoding ascii
if (-not (Get-Process -Id ([int]$env:RPCS_UPDATE_PID) -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath $env:RPCS_UPDATE_EXECUTABLE
}
"""

UNIX_WAIT = """
remaining=60
while kill -0 "$1" 2>/dev/null; do
    [ "$remaining" -gt 0 ] || { printf 'failed' > "$2"; exit 1; }
    sleep 1
    remaining=$((remaining - 1))
done
"""

LINUX_HANDOFF = UNIX_WAIT + """
result=failed
if [ "$(sha256sum "$3" | cut -d ' ' -f 1)" = "$4" ]; then
    if /usr/bin/pkexec /usr/bin/dpkg -i "$3"; then result=success; fi
fi
printf '%s' "$result" > "$2"
exec "$5"
"""

MAC_HANDOFF = UNIX_WAIT + """
result=failed
if mv "$3" "$4"; then
    if mv "$5" "$3"; then
        result=success
    else
        mv "$4" "$3"
    fi
fi
printf '%s' "$result" > "$2"
/usr/bin/open "$3"
"""


class UpdateError(ValueError):
    pass


def installer_checksum(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def download_installer(release, directory, cancel, progress, context):
    digest = release.get("installer_digest", "")
    size = release.get("installer_size", 0)
    url = release.get("installer_url", "")
    tag = release.get("latest_version", "")
    filename = url.rsplit("/", 1)[-1]
    allowed = {"RPCS-Windows-x64-Setup.exe", "RPCS-macOS-ARM64.dmg",
               f"rpcs_{tag.removeprefix('v')}_amd64.deb"}
    if (not re.fullmatch(r"v?\d+(?:\.\d+){0,2}", tag) or filename not in allowed or
            url != f"https://github.com/rsduevang/RPCS/releases/download/{tag}/{filename}" or
            not re.fullmatch(r"sha256:[a-f0-9]{64}", digest) or type(size) is not int or not 0 < size <= 1024**3):
        raise UpdateError("A verified installer is not available. Use the manual download.")
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / filename
    if destination.is_file() and destination.stat().st_size == size and installer_checksum(destination) == digest[7:]:
        progress(100)
        return destination
    temp = None
    try:
        received = 0
        checksum = hashlib.sha256()
        request = urllib.request.Request(url, headers={"User-Agent": "RPCS-local-updater"})
        with urllib.request.urlopen(request, timeout=30, context=context) as response:
            with tempfile.NamedTemporaryFile(dir=directory, suffix=".partial", delete=False) as file:
                temp = Path(file.name)
                while True:
                    if cancel.is_set():
                        raise UpdateError("Update cancelled.")
                    chunk = response.read(64 * 1024)
                    if not chunk:
                        break
                    received += len(chunk)
                    if received > size:
                        raise UpdateError("Installer size mismatch.")
                    checksum.update(chunk)
                    file.write(chunk)
                    progress(min(99, received * 100 // size))
        if received != size or checksum.hexdigest() != digest[7:]:
            raise UpdateError("Installer checksum mismatch. Try downloading again.")
        if cancel.is_set():
            raise UpdateError("Update cancelled.")
        os.replace(temp, destination)
        progress(100)
        return destination
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def automatic_install_supported():
    if not getattr(sys, "frozen", False):
        return False
    if sys.platform == "win32":
        return bool(shutil.which("powershell.exe"))
    if sys.platform == "darwin":
        bundle = next((p for p in Path(sys.executable).parents if p.suffix == ".app"), None)
        return bool(bundle and bundle.name == "RPCS.app" and os.access(bundle.parent, os.W_OK))
    if sys.platform.startswith("linux"):
        return Path(sys.executable) == Path("/usr/lib/rpcs/RPCS") and Path("/usr/bin/pkexec").is_file()
    return False


def external_environment():
    """Keep bundled runtime libraries away from operating-system installers."""
    env = os.environ.copy()
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env.pop("LD_LIBRARY_PATH_ORIG")
    elif getattr(sys, "frozen", False):
        env.pop("LD_LIBRARY_PATH", None)
    return env


def prepare_macos_bundle(asset):
    bundle = next(p for p in Path(sys.executable).parents if p.name == "RPCS.app")
    staging = Path(tempfile.mkdtemp(prefix=".rpcs-update-", dir=bundle.parent))
    staged = staging / "RPCS.app"
    backup = staging / "previous.app"
    with tempfile.TemporaryDirectory(prefix="rpcs-dmg-") as directory:
        mounted = Path(directory)
        subprocess.run(["/usr/bin/hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", str(mounted), str(asset)],
                       check=True, capture_output=True, timeout=120)
        try:
            source = mounted / "RPCS.app"
            if not (source / "Contents" / "MacOS" / "RPCS").is_file():
                raise UpdateError("The downloaded Mac app is incomplete.")
            subprocess.run(["/usr/bin/ditto", str(source), str(staged)], check=True, capture_output=True, timeout=180)
        finally:
            subprocess.run(["/usr/bin/hdiutil", "detach", str(mounted)], check=True, capture_output=True, timeout=60)
    return bundle, backup, staged


def start_handoff(asset, digest, result_path):
    if installer_checksum(asset) != digest:
        raise UpdateError("Installer checksum mismatch. Try downloading again.")
    if sys.platform == "win32":
        env = external_environment()
        env.update(RPCS_UPDATE_PID=str(os.getpid()), RPCS_UPDATE_ASSET=str(asset), RPCS_UPDATE_HASH=digest,
                   RPCS_UPDATE_RESULT=str(result_path), RPCS_UPDATE_EXECUTABLE=sys.executable)
        command = [shutil.which("powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", WINDOWS_HANDOFF]
        options = {"env": env, "creationflags": subprocess.CREATE_NO_WINDOW}
    elif sys.platform == "darwin":
        target, backup, staged = prepare_macos_bundle(asset)
        command = ["/bin/sh", "-c", MAC_HANDOFF, "rpcs-update", str(os.getpid()), str(result_path),
                   str(target), str(backup), str(staged)]
        options = {"start_new_session": True, "env": external_environment()}
    elif sys.platform.startswith("linux"):
        command = ["/bin/sh", "-c", LINUX_HANDOFF, "rpcs-update", str(os.getpid()), str(result_path),
                   str(asset), digest, sys.executable]
        options = {"start_new_session": True, "env": external_environment()}
    else:
        raise UpdateError("Automatic installation is not supported on this computer.")
    result_path.write_text("pending", encoding="ascii")
    try:
        subprocess.Popen(command, **options)
    except OSError:
        result_path.write_text("failed", encoding="ascii")
        raise


class NativeUpdater:
    def __init__(self, data_dir, window, release_check, context):
        self.data_dir = data_dir
        self.window = window
        self.release_check = release_check
        self.context = context
        self.cancel = threading.Event()
        self.lock = threading.Lock()
        self.percent = 0
        self.prepared = None

    def update_support(self):
        result_path = self.data_dir / "update-result.txt"
        result = ""
        try:
            result = result_path.read_text(encoding="ascii").strip()
            if result in ("success", "failed"):
                result_path.unlink()
        except OSError:
            pass
        return {"automatic_install": automatic_install_supported(), "result": result}

    def update_progress(self):
        return self.percent

    def cancel_update(self):
        self.cancel.set()
        return True

    def prepare_update(self, tag):
        if not automatic_install_supported():
            return {"error": "Automatic installation is not supported on this computer."}
        if not self.lock.acquire(blocking=False):
            return {"error": "An update is already in progress."}
        try:
            self.prepared = None
            self.cancel.clear()
            self.percent = 0
            release = self.release_check()
            if not release.get("update_available") or tag != release.get("latest_version"):
                raise UpdateError("The latest release changed. Check for updates again.")
            directory = self.data_dir / "updates" / tag
            asset = download_installer(release, directory, self.cancel, lambda value: setattr(self, "percent", value), self.context())
            self.prepared = asset, release["installer_digest"][7:]
            return {"ready": True}
        except UpdateError as error:
            return {"error": str(error)}
        except (OSError, ValueError):
            logging.exception("RPCS update download failed")
            return {"error": "Could not download the update. Try again or use the manual installer."}
        finally:
            self.lock.release()

    def launch_update(self):
        with self.lock:
            if self.cancel.is_set() or not self.prepared:
                return {"error": "Update cancelled."}
            asset, digest = self.prepared
            self.prepared = None
            try:
                start_handoff(asset, digest, self.data_dir / "update-result.txt")
            except (OSError, ValueError, TypeError, subprocess.SubprocessError):
                logging.exception("RPCS installer could not be started")
                return {"error": "Could not start the installer. Use the manual installer."}
            threading.Timer(0.35, self.window.destroy).start()
            return {"started": True}
