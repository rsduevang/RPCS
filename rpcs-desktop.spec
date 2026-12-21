# PyInstaller build recipe for RPCS Desktop. Build on each target operating system.
import sys
from PyInstaller.utils.hooks import collect_all, collect_data_files

webview_datas, webview_binaries, webview_hiddenimports = collect_all("webview")
bleak_datas, bleak_binaries, bleak_hiddenimports = collect_all("bleak")
desktop_datas = [
    ("web", "web"),
    ("examples/the-last-bus-home.pro", "examples"),
    ("VERSION", "."),
    ("CHANGELOG.md", "."),
    ("CHANGELOG.da.md", "."),
    *webview_datas,
    *bleak_datas,
    *collect_data_files("certifi"),
    *collect_data_files("pdfminer"),
]
desktop_binaries = list(webview_binaries) + list(bleak_binaries)
desktop_hiddenimports = list(webview_hiddenimports) + list(bleak_hiddenimports) + ["app", "rtmidi"]

if sys.platform.startswith("linux"):
    qt_datas, qt_binaries, qt_hiddenimports = collect_all("PyQt6")
    desktop_datas += qt_datas
    desktop_binaries += qt_binaries
    desktop_hiddenimports += qt_hiddenimports

app_icon = "assets/rpcs.ico" if sys.platform == "win32" else "assets/rpcs.icns" if sys.platform == "darwin" else None

analysis = Analysis(
    ["desktop.py"],
    pathex=[],
    binaries=desktop_binaries,
    datas=desktop_datas,
    hiddenimports=desktop_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(analysis.pure)
executable = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="RPCS",
    icon=app_icon,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
)
collection = COLLECT(
    executable,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="RPCS",
)

if sys.platform == "darwin":
    app = BUNDLE(
        collection,
        name="RPCS.app",
        bundle_identifier="dk.sulau.rpcs",
        icon="assets/rpcs.icns",
        info_plist={"NSBluetoothAlwaysUsageDescription": "RPCS connects to your selected Bluetooth MIDI adapter to control BeatBuddy."},
    )
