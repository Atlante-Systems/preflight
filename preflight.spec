# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build definition for the standalone Preflight executable."""

import os
import sys

block_cipher = None

# Icon and version resources are Windows-only.
windows_options = {}
if sys.platform == "win32":
    windows_options = {
        "icon": ["assets/icon.ico"],
        "version": "assets/version_info.txt",
    }

a = Analysis(
    ["preflight_launcher.py"],
    pathex=[os.getcwd()],
    binaries=[],
    datas=[("assets/icon.png", "assets")],
    hiddenimports=["tkinter", "tkinter.ttk", "tkinter.filedialog"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="preflight",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    **windows_options,
)
