# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_dynamic_libs

# Collect pyzbar native DLLs (libiconv.dll, libzbar-64.dll)
pyzbar_binaries = collect_dynamic_libs("pyzbar")

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=pyzbar_binaries,
    datas=[],
    hiddenimports=[
        "pyzbar",
        "pyzbar.pyzbar",
        "pyzbar.wrapper",
        "pyzbar.zbar_library",
    ],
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
    a.zipfiles,
    a.datas,
    [],
    name='EzStoreManage',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    icon='assets/app.ico',
    version='version.txt'
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='main',
)
