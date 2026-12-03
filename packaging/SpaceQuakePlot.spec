# PyInstaller recipe for the SpaceQuakePlot desktop app.
# Build (from the repository root):   pyinstaller packaging/SpaceQuakePlot.spec
# Result: dist/SpaceQuakePlot.app (macOS), dist/SpaceQuakePlot/SpaceQuakePlot.exe (Windows), dist/SpaceQuakePlot/SpaceQuakePlot (Linux)
import sys
from PyInstaller.utils.hooks import collect_all, collect_submodules

datas, binaries, hiddenimports = [], [], []
for pkg in ("obspy", "netCDF4", "cftime", "spacequakeplot"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h
hiddenimports += collect_submodules("scipy.signal") + ["yaml", "matplotlib.backends.backend_qtagg",
                                                       "matplotlib.backends.backend_pdf"]

a = Analysis(
    ["launch.py"],
    pathex=[".."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["streamlit", "plotly", "pyarrow", "pandas", "cryptography", "tkinter", "IPython",
              "jupyter", "notebook", "pytest", "spacequakeplot.gui",     # browser version not needed here
              "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore",
              "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtMultimedia", "PySide6.QtCharts"],
    # ObsPy finds its data files (colour maps, TauP models) next to its own source
    # files, so keep it as plain .py files instead of inside the archive
    module_collection_mode={"obspy": "py"},
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SpaceQuakePlot",
          console=False, disable_windowed_traceback=False, argv_emulation=sys.platform == "darwin")
coll = COLLECT(exe, a.binaries, a.datas, name="SpaceQuakePlot")
if sys.platform == "darwin":
    app = BUNDLE(coll, name="SpaceQuakePlot.app", bundle_identifier="edu.brown.spacequakeplot",
                 info_plist={"NSHighResolutionCapable": True,
                             "CFBundleShortVersionString": "0.1.0",
                             "CFBundleName": "SpaceQuakePlot"})
