# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for building MediaCompress Studio desktop executable."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules

project_root = Path(SPECPATH).parent

datas = [
    (str(project_root / "web" / "dist"), "web/dist"),
]
binaries = []
hiddenimports = [
    *collect_submodules("uvicorn"),
    *collect_submodules("core"),
    *collect_submodules("api"),
    "pillow_heif",
]

for pkg in ("webview", "imageio_ffmpeg"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas.extend(pkg_datas)
    binaries.extend(pkg_binaries)
    hiddenimports.extend(pkg_hidden)

a = Analysis(
    [str(project_root / "desktop" / "app.py")],
    pathex=[str(project_root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MediaCompress",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="MediaCompress",
)
