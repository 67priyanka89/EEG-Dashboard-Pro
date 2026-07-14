# -*- mode: python ; coding: utf-8 -*-

import os

base_dir = os.getcwd()

a = Analysis(
    ['main.py'],
    pathex=[base_dir],
    binaries=[],
    datas=[
        (os.path.join(base_dir, 'database'), 'database'),
        (os.path.join(base_dir, 'eeg'), 'eeg'),
        (os.path.join(base_dir, 'ui'), 'ui'),
        (os.path.join(base_dir, 'config.py'), '.'),
        (os.path.join(base_dir, 'version.py'), '.'),
        (os.path.join(base_dir, 'updater.py'), '.'),
    ],
    hiddenimports=[
        'PyQt6', 'PyQt6.QtWidgets', 'PyQt6.QtCore', 'PyQt6.QtGui',
        'pyqtgraph', 'numpy', 'scipy.signal', 'mne', 'pylsl',
        'database', 'eeg', 'ui',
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
    a.datas,
    [],
    name='EEG Dashboard Pro',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['icon.ico'],
    onefile=True,
)
