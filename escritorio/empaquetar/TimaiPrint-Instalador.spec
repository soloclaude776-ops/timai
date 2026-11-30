# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['instalador.py'],
    pathex=[],
    binaries=[],
    datas=[('C:/Users/Usuario/TimAI/timai_print/escritorio/empaquetar/build/payload.zip', '.'), ('C:/Users/Usuario/TimAI/timai_print/relay/static/icono-192.png', '.'), ('C:/Users/Usuario/TimAI/timai_print/escritorio/timai_print/web/icono.ico', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['numpy', 'PIL'],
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
    name='TimaiPrint-Instalador',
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
    version='C:/Users/Usuario/TimAI/timai_print/escritorio/empaquetar/version.txt',
    icon=['C:/Users/Usuario/TimAI/timai_print/escritorio/timai_print/web/icono.ico'],
)
