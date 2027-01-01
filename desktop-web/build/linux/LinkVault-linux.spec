from pathlib import Path
import sys

from PyInstaller.utils.hooks import collect_submodules


SPEC_DIR = Path(SPECPATH).resolve()
if SPEC_DIR.is_file():
    SPEC_DIR = SPEC_DIR.parent
DESKTOP_WEB = SPEC_DIR.parents[1]
REPOSITORY_ROOT = DESKTOP_WEB.parent
sys.path.insert(0, str(DESKTOP_WEB / "src"))

datas = [
    (str(DESKTOP_WEB / "src/linkvault/desktop/styles.qss"), "linkvault/desktop"),
    (str(DESKTOP_WEB / "src/linkvault/web/templates"), "linkvault/web/templates"),
    (str(DESKTOP_WEB / "src/linkvault/web/static"), "linkvault/web/static"),
    (str(REPOSITORY_ROOT / "EULA.md"), "."),
    (str(REPOSITORY_ROOT / "LICENSE"), "."),
    (str(SPEC_DIR / "linkvault.png"), "."),
]
hiddenimports = collect_submodules("linkvault") + collect_submodules("uvicorn")

a = Analysis(
    [str(DESKTOP_WEB / "src/linkvault/main.py")],
    pathex=[str(DESKTOP_WEB / "src")],
    binaries=[],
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
    [],
    exclude_binaries=True,
    name="linkvault",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="linkvault",
)