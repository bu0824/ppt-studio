# -*- mode: python ; coding: utf-8 -*-
a = Analysis(
    ['core/native_app.py'],
    pathex=[],
    binaries=[],
    datas=[
        # 扩展模板数据（frontend 34 套 / 风格 7 套 / 宝玉 17 套），
        # templates.py 运行时读取；不打包则 EXE 只剩 26 套内置模板。
        ('core/_extra_templates.json', 'core'),
    ],
    hiddenimports=[
        'pptx', 'pptx.dml.color', 'pptx.enum.text',
        'clr', 'pythonnet', 'studio', 'capabilities', 'adapters',
        'engine', 'templates', 'recipe', 'dna', 'audit', 'theme',
        'queue', 'threading', 'subprocess',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['webview', 'PySide6', 'PyQt5', 'PyQt6', 'cefpython3'],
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
    name='PPT工坊',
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
