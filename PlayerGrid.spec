# -*- mode: python ; coding: utf-8 -*-
import os
import shutil
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

ROOT_DIR = Path(SPEC).resolve().parent if 'SPEC' in locals() else Path.cwd()

datas = [(str(ROOT_DIR / 'src' / 'roomcards' / 'web'), 'src/roomcards/web')]
binaries = []

ffmpeg_bin = shutil.which('ffmpeg')
if ffmpeg_bin and Path(ffmpeg_bin).exists():
    binaries.append((str(Path(ffmpeg_bin).resolve()), '.'))

ytdlp_bin = shutil.which('yt-dlp')
if ytdlp_bin and Path(ytdlp_bin).exists():
    binaries.append((str(Path(ytdlp_bin).resolve()), '.'))

hiddenimports = []
for pkg in ['flet', 'flet_video', 'requests', 'flask', 'curl_cffi', 'pystray', 'PIL']:
    tmp_ret = collect_all(pkg)
    datas += tmp_ret[0]
    binaries += tmp_ret[1]
    hiddenimports += tmp_ret[2]


a = Analysis(
    ['src/player/__main__.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='PlayerGrid',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
