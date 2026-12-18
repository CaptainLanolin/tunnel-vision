# PyInstaller spec for Tunnel Vision. Build with: pyinstaller TunnelVision.spec --noconfirm --clean
# onedir, windowed, asInvoker manifest (the app elevates itself through UAC when needed), no UPX.
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

datas = [("ui/*", "ui"), ("assets/*", "assets")]
datas += collect_data_files("webview")
binaries = collect_dynamic_libs("webview")

hiddenimports = [
    "webview.platforms.edgechromium",
    "webview.platforms.winforms",
    "clr_loader",
    "pythonnet",
]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TunnelVision",
    icon="assets/icon.ico",
    version="version_info.txt",
    console=False,
    upx=False,
    uac_admin=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="TunnelVision",
)
