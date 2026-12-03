"""
SpaceQuakePlot desktop app.

Left: your runs, TauP models, filter and the options of the current tool.
Right: the plot, with zoom/pan (toolbar), Export PDF and Save to figures folder.

Start it with:   spacequakeplot app        (or: python -m spacequakeplot.desktop)
"""
import os
import sys

os.environ.setdefault("MPLBACKEND", "Agg")      # spacequakeplot's own figures; embedded below
import numpy as np
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.colors import to_hex

from PySide6.QtCore import Qt, QSettings, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMainWindow, QMessageBox, QPushButton, QScrollArea, QSizePolicy,
    QSpinBox, QSplitter, QStackedWidget, QStatusBar, QTableWidget, QTableWidgetItem,
    QTabBar, QVBoxLayout, QWidget,
)

import spacequakeplot as sg
from spacequakeplot.style import pdf_bytes

APP_NAME = "SpaceQuakePlot"
CYCLE = [to_hex(c) for c in plt.rcParams["axes.prop_cycle"].by_key()["color"]]
MPL_DASHES = ["--", ":", "-.", (0, (8, 3)), (0, (8, 3, 2, 3))]
TOOLS = ["Seismograms", "Record section", "RMS comparison", "Travel times",
         "Ray paths", "Model profiles", "Model conversion"]


# --------------------------------------------------------------------------- #
# small widget helpers
# --------------------------------------------------------------------------- #
def dspin(value, lo=-1e9, hi=1e9, decimals=3, step=1.0, suffix=""):
    w = QDoubleSpinBox()
    w.setRange(lo, hi)
    w.setDecimals(decimals)
    w.setSingleStep(step)
    w.setValue(value)
    if suffix:
        w.setSuffix(suffix)
    return w


def checklist(items=(), checked=True, height=110):
    w = QListWidget()
    w.setMaximumHeight(height)
    set_checklist(w, items, checked)
    return w


def set_checklist(w, items, checked=True, keep=True):
    old = {w.item(i).text(): w.item(i).checkState() for i in range(w.count())} if keep else {}
    w.clear()
    for it in items:
        li = QListWidgetItem(it)
        li.setFlags(li.flags() | Qt.ItemIsUserCheckable)
        state = old.get(it, Qt.Checked if (checked if not callable(checked) else checked(it)) else Qt.Unchecked)
        li.setCheckState(state)
        w.addItem(li)


def checked_items(w):
    return [w.item(i).text() for i in range(w.count()) if w.item(i).checkState() == Qt.Checked]


def group(title, layout):
    g = QGroupBox(title)
    g.setLayout(layout)
    return g


class PlotPanel(QWidget):
    """A matplotlib figure with the zoom/pan toolbar and export buttons."""

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.figs = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.toolbar_holder = QVBoxLayout()
        lay.addLayout(self.toolbar_holder)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.inner = QWidget()
        self.inner_lay = QVBoxLayout(self.inner)
        self.scroll.setWidget(self.inner)
        lay.addWidget(self.scroll, 1)
        self.placeholder = QLabel("Choose your options on the left and press Plot.")
        self.placeholder.setAlignment(Qt.AlignCenter)
        self.placeholder.setStyleSheet("color: #666; font-size: 14px;")
        self.inner_lay.addWidget(self.placeholder)
        row = QHBoxLayout()
        self.export_btn = QPushButton("Export PDF…")
        self.save_btn = QPushButton("Save to figures folder")
        self.export_btn.clicked.connect(self.export_pdf)
        self.save_btn.clicked.connect(self.save_to_folder)
        self.name_edit = QLineEdit("figure")
        self.name_edit.setMaximumWidth(260)
        row.addWidget(QLabel("File name:"))
        row.addWidget(self.name_edit)
        row.addWidget(self.export_btn)
        row.addWidget(self.save_btn)
        row.addStretch(1)
        lay.addLayout(row)
        self._set_enabled(False)

    def _set_enabled(self, on):
        self.export_btn.setEnabled(on)
        self.save_btn.setEnabled(on)

    def clear(self):
        while self.inner_lay.count():
            w = self.inner_lay.takeAt(0).widget()
            if w is not None:
                w.setParent(None)
        while self.toolbar_holder.count():
            w = self.toolbar_holder.takeAt(0).widget()
            if w is not None:
                w.setParent(None)
        for f in self.figs:
            plt.close(f)
        self.figs = []

    def show_figs(self, figs, name, height=None):
        """Show one or more figures (stacked). The first gets the zoom toolbar."""
        self.clear()
        figs = figs if isinstance(figs, (list, tuple)) else [figs]
        self.figs = list(figs)
        for i, f in enumerate(self.figs):
            f.set_dpi(100)          # screen view only; exported PDFs are vector / 300 dpi
            canvas = FigureCanvasQTAgg(f)
            w, h = f.get_size_inches()
            px = int((height or h * f.dpi) if len(self.figs) == 1 else h * 100)
            canvas.setMinimumHeight(min(max(px, 300), 4000))
            canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            if i == 0:
                self.toolbar_holder.addWidget(NavigationToolbar2QT(canvas, self))
            self.inner_lay.addWidget(canvas)
            canvas.draw()
        self.name_edit.setText(name)
        self._set_enabled(True)

    def show_widget(self, widget):
        self.clear()
        self.inner_lay.addWidget(widget)
        self._set_enabled(False)

    def _bytes(self):
        return pdf_bytes(self.figs, dpi=300)

    def export_pdf(self):
        folder = self.main.figures_folder()
        path, _ = QFileDialog.getSaveFileName(self, "Export PDF",
                                              os.path.join(folder, self.name_edit.text() + ".pdf"),
                                              "PDF (*.pdf)")
        if path:
            if not path.lower().endswith(".pdf"):
                path += ".pdf"
            with open(path, "wb") as fh:
                fh.write(self._bytes())
            self.main.status(f"Saved {path}")

    def save_to_folder(self):
        folder = self.main.figures_folder()
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, self.name_edit.text() + ".pdf")
        with open(path, "wb") as fh:
            fh.write(self._bytes())
        self.main.status(f"Saved {path}")


# --------------------------------------------------------------------------- #
# main window
# --------------------------------------------------------------------------- #
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1500, 950)
        self.settings = QSettings("SpaceQuakePlot", "SpaceQuakePlot")
        self.runs = []            # dicts from find_runs (+ editable label)
        self.models = []          # [label, path]
        self._data_cache = {}
        self._model_cache = {}
        self.setAcceptDrops(True)

        # ---------- left: data + tool options ----------
        left = QWidget()
        llay = QVBoxLayout(left)
        llay.addWidget(self._runs_box())
        llay.addWidget(self._models_box())
        llay.addWidget(self._filter_box())
        self.options = QStackedWidget()
        self.tool_builders = [self._opt_seismograms, self._opt_section, self._opt_rms,
                              self._opt_traveltimes, self._opt_rays, self._opt_profiles, self._opt_convert]
        for b in self.tool_builders:
            self.options.addWidget(b())
        llay.addWidget(self.options)
        llay.addStretch(1)
        lscroll = QScrollArea()
        lscroll.setWidgetResizable(True)
        lscroll.setWidget(left)
        lscroll.setMinimumWidth(430)

        # ---------- right: tool tabs + plot ----------
        right = QWidget()
        rlay = QVBoxLayout(right)
        self.tabs = QTabBar()
        for t in TOOLS:
            self.tabs.addTab(t)
        self.tabs.currentChanged.connect(self.options.setCurrentIndex)
        rlay.addWidget(self.tabs)
        self.panels = QStackedWidget()
        self.plot_panels = [PlotPanel(self) for _ in TOOLS]
        for p in self.plot_panels:
            self.panels.addWidget(p)
        self.tabs.currentChanged.connect(self.panels.setCurrentIndex)
        rlay.addWidget(self.panels, 1)

        split = QSplitter()
        split.addWidget(lscroll)
        split.addWidget(right)
        split.setSizes([450, 1050])
        self.setCentralWidget(split)
        self.setStatusBar(QStatusBar())
        self._menus()
        self.status("Add a run folder to start (Runs → Add run folder…), or drop a folder on the window.")

    # ---------------- menus / settings ----------------
    def _menus(self):
        m = self.menuBar().addMenu("&File")
        a = QAction("Add run folder…", self)
        a.setShortcut(QKeySequence("Ctrl+O"))
        a.triggered.connect(self.add_run_folder)
        m.addAction(a)
        a = QAction("Add model…", self)
        a.triggered.connect(self.add_model)
        m.addAction(a)
        self.recent_menu = m.addMenu("Recent folders")
        self._refresh_recent()
        m.addSeparator()
        a = QAction("Set figures folder…", self)
        a.triggered.connect(self.choose_figures_folder)
        m.addAction(a)
        m.addSeparator()
        a = QAction("Quit", self)
        a.setShortcut(QKeySequence.Quit)
        a.triggered.connect(self.close)
        m.addAction(a)

    def _refresh_recent(self):
        self.recent_menu.clear()
        for f in self.settings.value("recent", []) or []:
            a = QAction(f, self)
            a.triggered.connect(lambda _=False, f=f: self.add_runs_from(f))
            self.recent_menu.addAction(a)

    def _remember(self, folder):
        rec = [f for f in (self.settings.value("recent", []) or []) if f != folder]
        self.settings.setValue("recent", [folder] + rec[:9])
        self._refresh_recent()

    def figures_folder(self):
        return self.settings.value("figures_folder",
                                   os.path.join(os.path.expanduser("~"), "Documents", "SpaceQuakePlot figures"))

    def choose_figures_folder(self):
        f = QFileDialog.getExistingDirectory(self, "Folder for saved figures", self.figures_folder())
        if f:
            self.settings.setValue("figures_folder", f)
            self.status(f"Figures will be saved in {f}")

    def status(self, msg):
        self.statusBar().showMessage(msg, 15000)

    def error(self, msg):
        QMessageBox.warning(self, APP_NAME, msg)

    # ---------------- drag and drop ----------------
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if os.path.isdir(p):
                self.add_runs_from(p)
            elif os.path.splitext(p)[1].lower() in (".bm", ".nd", ".tvel", ".npz"):
                self._add_model_path(p)

    # ---------------- runs ----------------
    def _runs_box(self):
        lay = QVBoxLayout()
        self.runs_table = QTableWidget(0, 4)
        self.runs_table.setHorizontalHeaderLabels(["Name", "Type", "Files", "Folder"])
        self.runs_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.runs_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.runs_table.setMinimumHeight(120)
        self.runs_table.itemChanged.connect(self._run_renamed)
        self.runs_table.itemSelectionChanged.connect(self._show_run_details)
        lay.addWidget(self.runs_table)
        row = QHBoxLayout()
        b = QPushButton("Add run folder…")
        b.setToolTip("Choose a run folder (or a folder containing several runs). "
                     "SpaceQuakePlot finds the synthetics, station file and source file.")
        b.clicked.connect(self.add_run_folder)
        b.setStyleSheet("font-weight: bold;")
        row.addWidget(b)
        b = QPushButton("Remove")
        b.clicked.connect(self.remove_run)
        row.addWidget(b)
        lay.addLayout(row)
        # details of the selected run (AxiSEM3D files)
        self.run_details = QWidget()
        f = QFormLayout(self.run_details)
        self.st_edit, self.src_edit = QLineEdit(), QLineEdit()
        for edit, label, filt in [(self.st_edit, "Station file", "All files (*)"),
                                  (self.src_edit, "Source file", "YAML (*.yaml *.yml);;All files (*)")]:
            edit.setReadOnly(True)
            r = QHBoxLayout()
            r.addWidget(edit)
            bb = QPushButton("Browse…")
            bb.clicked.connect(lambda _=False, e=edit, l=label, fl=filt: self._browse_run_file(e, l, fl))
            r.addWidget(bb)
            f.addRow(label, r)
        self.pos_combo = QComboBox()
        self.pos_combo.addItems(["Along the equator, fixed spacing", "From SAC headers (stla/stlo, evla/evlo)"])
        self.first_deg, self.step_deg = dspin(0.0, decimals=2, suffix=" °"), dspin(1.0, decimals=2, suffix=" °")
        self.sac_ev_lat, self.sac_ev_lon = dspin(0.5, decimals=3, suffix=" °"), dspin(0.0, decimals=3, suffix=" °")
        self.sac_depth = dspin(0.0, 0, 7000, decimals=1, suffix=" km")
        self.sac_box = QWidget()
        sf = QFormLayout(self.sac_box)
        sf.addRow("Station positions", self.pos_combo)
        r = QHBoxLayout(); r.addWidget(QLabel("first")); r.addWidget(self.first_deg); r.addWidget(QLabel("step")); r.addWidget(self.step_deg)
        sf.addRow("Distances", r)
        r = QHBoxLayout(); r.addWidget(self.sac_ev_lat); r.addWidget(self.sac_ev_lon)
        sf.addRow("Source lat / lon", r)
        sf.addRow("Source depth", self.sac_depth)
        for w in (self.pos_combo, self.first_deg, self.step_deg):
            (w.currentIndexChanged if isinstance(w, QComboBox) else w.valueChanged).connect(self._sac_settings_changed)
        f.addRow(self.sac_box)
        self.run_details.setVisible(False)
        lay.addWidget(self.run_details)
        return group("Runs", lay)

    def add_run_folder(self):
        start = (self.settings.value("recent", []) or [os.path.expanduser("~")])[0]
        f = QFileDialog.getExistingDirectory(self, "Choose a run folder (or a folder with several runs)", start)
        if f:
            self.add_runs_from(f)

    def add_runs_from(self, folder):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            found = sg.io.find_runs(folder)
        finally:
            QApplication.restoreOverrideCursor()
        if not found:
            self.error(f"No AxiSEM3D synthetics or SAC/miniSEED files found in\n{folder}")
            return
        self._remember(folder)
        have = {r["pattern"] for r in self.runs}
        added = 0
        for r in found:
            if r["pattern"] in have:
                continue
            names = {x["label"] for x in self.runs}
            base, k = r["label"], 2
            while r["label"] in names:
                r["label"] = f"{base} {k}"
                k += 1
            self.runs.append(r)
            added += 1
        self._refresh_runs_table()
        missing = [r["label"] for r in found if r["kind"] == "axisem3d" and not (r["stations"] and r["source"])]
        msg = f"Added {added} run(s) from {folder}."
        if missing:
            msg += f"  Station/source file not found for: {', '.join(missing)} — select the run and use Browse…"
        self.status(msg)

    def remove_run(self):
        rows = sorted({i.row() for i in self.runs_table.selectedIndexes()}, reverse=True)
        for r in rows:
            del self.runs[r]
        self._refresh_runs_table()

    def _refresh_runs_table(self):
        self.runs_table.blockSignals(True)
        self.runs_table.setRowCount(len(self.runs))
        for i, r in enumerate(self.runs):
            items = [r["label"], "AxiSEM3D" if r["kind"] == "axisem3d" else "SAC/miniSEED",
                     str(r["n_files"]), r["folder"]]
            for j, t in enumerate(items):
                it = QTableWidgetItem(t)
                if j != 0:
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if r["kind"] == "axisem3d" and not (r["stations"] and r["source"]):
                    it.setForeground(Qt.red)
                self.runs_table.setItem(i, j, it)
        self.runs_table.resizeColumnsToContents()
        self.runs_table.blockSignals(False)
        self._runs_changed()

    def _run_renamed(self, item):
        if item.column() == 0 and item.row() < len(self.runs):
            self.runs[item.row()]["label"] = item.text().strip() or self.runs[item.row()]["label"]
            self._runs_changed()

    def _selected_run(self):
        rows = sorted({i.row() for i in self.runs_table.selectedIndexes()})
        return self.runs[rows[0]] if rows else None

    def _show_run_details(self):
        r = self._selected_run()
        self.run_details.setVisible(r is not None)
        if r is None:
            return
        ax = r["kind"] == "axisem3d"
        for w in (self.st_edit, self.src_edit):
            w.parentWidget()
        self.st_edit.setText(r.get("stations") or "")
        self.src_edit.setText(r.get("source") or "")
        self.st_edit.setEnabled(ax)
        self.src_edit.setEnabled(ax)
        self.sac_box.setVisible(not ax)

    def _browse_run_file(self, edit, label, filt):
        r = self._selected_run()
        if r is None:
            return
        f, _ = QFileDialog.getOpenFileName(self, label, r["folder"], filt)
        if f:
            r["stations" if label == "Station file" else "source"] = f
            edit.setText(f)
            self._refresh_runs_table()

    def _sac_settings_changed(self):
        self._data_cache = {k: v for k, v in self._data_cache.items() if k[0] != "waveforms"}
        self._runs_changed()

    def _runs_changed(self):
        labels = [r["label"] for r in self.runs]
        for w in (self.seis_runs, self.sec_runs, self.rms_runs):
            set_checklist(w, labels, checked=True)
        self.rms_ref.clear()
        self.rms_ref.addItems(labels)
        self._refresh_station_lists()

    # ---------------- data loading ----------------
    def load_run(self, r):
        """ObsPy Stream for a run (cached until files or settings change)."""
        files = sorted(__import__("glob").glob(r["pattern"]))
        mt = tuple(os.path.getmtime(f) for f in files)
        if r["kind"] == "axisem3d":
            if not (r["stations"] and r["source"]):
                raise ValueError(f"Run '{r['label']}': choose its station file and source file (select the run → Browse…).")
            key = ("axisem3d", r["pattern"], r["stations"], r["source"], mt)
            if key not in self._data_cache:
                self._data_cache[key] = sg.io.read_axisem3d(r["pattern"], r["stations"], r["source"])
        else:
            headers = self.pos_combo.currentIndex() == 1
            key = ("waveforms", r["pattern"], headers, self.first_deg.value(), self.step_deg.value(), mt)
            if key not in self._data_cache:
                s = sg.io.read_waveforms(r["pattern"])
                if headers:
                    sg.io.assign_header_distances(s)
                else:
                    sg.io.assign_equator_distances(s, self.first_deg.value(), self.step_deg.value())
                sg.io.make_station_names_unique(s)
                self._data_cache[key] = s
        return self._data_cache[key]

    def run_source(self, r):
        """(ev lat/lon, depth km) of a run."""
        if r["kind"] == "axisem3d" and r.get("source"):
            lat, lon, dep = sg.io.read_axisem3d_source(r["source"])
            return (lat, lon), dep / 1e3
        if r["kind"] != "axisem3d" and self.pos_combo.currentIndex() == 1:
            s = self.load_run(r)
            sac = s[0].stats.sac
            return (float(sac["evla"]), float(sac["evlo"])), self.sac_depth.value()
        return (self.sac_ev_lat.value(), self.sac_ev_lon.value()), self.sac_depth.value()

    def runs_by_label(self, labels):
        return [r for r in self.runs if r["label"] in labels]

    def filtered(self, stream):
        kind = self.filt_kind.currentText()
        return sg.sections.apply_filter(stream, kind, self.filt_fmin.value(), self.filt_fmax.value(),
                                        int(self.filt_poles.currentText()), self.filt_zp.isChecked())

    # ---------------- models ----------------
    def _models_box(self):
        lay = QVBoxLayout()
        self.models_table = QTableWidget(0, 2)
        self.models_table.setHorizontalHeaderLabels(["Name", "File"])
        self.models_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.models_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.models_table.setMaximumHeight(130)
        self.models_table.itemChanged.connect(self._model_renamed)
        lay.addWidget(self.models_table)
        row = QHBoxLayout()
        b = QPushButton("Add model…")
        b.setToolTip(".bm (AxiSEM), .nd or .tvel (TauP), .npz (built TauP model)")
        b.clicked.connect(self.add_model)
        row.addWidget(b)
        b = QPushButton("Remove")
        b.clicked.connect(self.remove_model)
        row.addWidget(b)
        lay.addLayout(row)
        return group("Velocity models (for TauP and profiles)", lay)

    def add_model(self):
        start = self.settings.value("model_dir", os.path.expanduser("~"))
        files, _ = QFileDialog.getOpenFileNames(self, "Add velocity model(s)", start,
                                                "Models (*.bm *.nd *.tvel *.npz);;All files (*)")
        for f in files:
            self._add_model_path(f)
        if files:
            self.settings.setValue("model_dir", os.path.dirname(files[0]))

    def _add_model_path(self, f):
        if any(p == f for _, p in self.models):
            return
        self.models.append([os.path.splitext(os.path.basename(f))[0], f])
        self._refresh_models_table()

    def remove_model(self):
        rows = sorted({i.row() for i in self.models_table.selectedIndexes()}, reverse=True)
        for r in rows:
            del self.models[r]
        self._refresh_models_table()

    def _refresh_models_table(self):
        self.models_table.blockSignals(True)
        self.models_table.setRowCount(len(self.models))
        for i, (lab, p) in enumerate(self.models):
            self.models_table.setItem(i, 0, QTableWidgetItem(lab))
            it = QTableWidgetItem(p)
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            self.models_table.setItem(i, 1, it)
        self.models_table.resizeColumnToContents(0)
        self.models_table.blockSignals(False)
        self._models_changed()

    def _model_renamed(self, item):
        if item.column() == 0 and item.row() < len(self.models):
            self.models[item.row()][0] = item.text().strip() or self.models[item.row()][0]
            self._models_changed()

    def _models_changed(self):
        labels = [m[0] for m in self.models]
        for w in (self.seis_models, self.sec_models, self.tt_models, self.prof_models):
            set_checklist(w, labels, checked=True)
        cur = self.ray_model.currentText()
        self.ray_model.clear()
        self.ray_model.addItems(labels)
        if cur in labels:
            self.ray_model.setCurrentText(cur)

    def taup(self, label):
        path = dict(self.models)[label]
        key = (path, os.path.getmtime(path))
        if key not in self._model_cache:
            self.status(f"Building TauP model {label}…")
            QApplication.processEvents()
            self._model_cache[key] = sg.taup_tools.load_model(path)
        return self._model_cache[key]

    # ---------------- filter ----------------
    def _filter_box(self):
        f = QFormLayout()
        self.filt_kind = QComboBox()
        self.filt_kind.addItems(["None", "Lowpass", "Highpass", "Bandpass"])
        self.filt_fmin = dspin(0.05, 1e-5, 1e3, decimals=4, step=0.01, suffix=" Hz")
        self.filt_fmax = dspin(0.5, 1e-5, 1e3, decimals=4, step=0.05, suffix=" Hz")
        self.filt_poles = QComboBox()
        self.filt_poles.addItems(["2", "4", "6", "8"])
        self.filt_poles.setCurrentText("4")
        self.filt_zp = QCheckBox("Zero-phase")
        self.filt_zp.setChecked(True)
        f.addRow("Type", self.filt_kind)
        f.addRow("Low corner", self.filt_fmin)
        f.addRow("High corner", self.filt_fmax)
        r = QHBoxLayout(); r.addWidget(QLabel("Poles")); r.addWidget(self.filt_poles); r.addWidget(self.filt_zp)
        f.addRow(r)

        def upd():
            k = self.filt_kind.currentText()
            self.filt_fmin.setEnabled(k in ("Highpass", "Bandpass"))
            self.filt_fmax.setEnabled(k in ("Lowpass", "Bandpass"))
        self.filt_kind.currentIndexChanged.connect(upd)
        upd()
        return group("Filter (applies to all waveform tools)", f)

    # ---------------- per-tool options ----------------
    def _plot_button(self, fn, text="Plot"):
        b = QPushButton(text)
        b.setStyleSheet("font-weight: bold; padding: 6px;")
        b.clicked.connect(lambda: self._run(fn))
        return b

    def _run(self, fn):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            fn()
        except Exception as e:      # show problems in the app instead of crashing
            import traceback
            traceback.print_exc()
            self.error(str(e))
        finally:
            QApplication.restoreOverrideCursor()

    def _opt_seismograms(self):
        w = QWidget()
        f = QFormLayout(w)
        self.seis_view = QComboBox()
        self.seis_view.addItems(["Waveforms", "Spectrogram (ObsPy)", "Amplitude spectra"])
        f.addRow("View", self.seis_view)
        self.seis_runs = checklist(height=80)
        self.seis_runs.itemChanged.connect(lambda _: QTimer.singleShot(0, self._refresh_station_lists))
        f.addRow("Runs", self.seis_runs)
        self.seis_stations = QListWidget()
        self.seis_stations.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.seis_stations.setMinimumHeight(150)
        f.addRow("Stations\n(Ctrl/⌘-click\nfor several)", self.seis_stations)
        self.seis_comps = checklist(height=80)
        f.addRow("Components", self.seis_comps)
        self.seis_t0, self.seis_t1 = dspin(0, 0, 1e7, 1, 10, " s"), dspin(3600, 0, 1e7, 1, 10, " s")
        r = QHBoxLayout(); r.addWidget(self.seis_t0); r.addWidget(QLabel("to")); r.addWidget(self.seis_t1)
        f.addRow("Time window", r)
        self.seis_norm = QComboBox()
        self.seis_norm.addItems(["Each trace to its own peak", "Shared per panel (compare runs)", "True amplitude"])
        f.addRow("Amplitude", self.seis_norm)
        self.seis_models = checklist(height=70)
        f.addRow("TauP models", self.seis_models)
        self.seis_phases = QLineEdit("P S PP SS PcP ScS")
        f.addRow("Phases", self.seis_phases)
        self.sg_wlen = dspin(0, 0, 1e5, 1, 10, " s")
        self.sg_wlen.setToolTip("0 = ObsPy default")
        self.sg_overlap = dspin(0.9, 0, 0.99, 2, 0.05)
        self.sg_fmax = dspin(0, 0, 1e4, 3, 0.1, " Hz")
        self.sg_fmax.setToolTip("0 = Nyquist")
        self.sg_log, self.sg_db = QCheckBox("log frequency"), QCheckBox("dB")
        self.sg_log.setChecked(True)
        self.sg_db.setChecked(True)
        r = QHBoxLayout(); r.addWidget(QLabel("window")); r.addWidget(self.sg_wlen); r.addWidget(QLabel("overlap")); r.addWidget(self.sg_overlap)
        f.addRow("Spectrogram", r)
        r = QHBoxLayout(); r.addWidget(QLabel("max f")); r.addWidget(self.sg_fmax); r.addWidget(self.sg_log); r.addWidget(self.sg_db)
        f.addRow("", r)
        f.addRow(self._plot_button(self.plot_seismograms))
        b = QPushButton("Export station pages (your component format)…")
        b.clicked.connect(lambda: self._run(self.export_station_pages))
        f.addRow(b)
        return group("Seismograms", f)

    def _refresh_station_lists(self):
        """Fill station/component lists from the runs (cheap: reads headers via cache)."""
        stations, comps = {}, set()
        ticked = set(checked_items(self.seis_runs)) if self.seis_runs.count() else {r["label"] for r in self.runs}
        for r in self.runs:
            if r["label"] not in ticked:
                continue
            try:
                s = self.load_run(r)
            except Exception:
                continue
            for tr in s:
                stations.setdefault(f"{tr.stats.network}.{tr.stats.station}", tr.stats.distance)
                comps.add(tr.stats.channel)
        sel = {i.text().split("  ")[0] for i in self.seis_stations.selectedItems()}
        self.seis_stations.clear()
        self._station_dist = stations
        kept = 0
        for k, d in sorted(stations.items(), key=lambda x: x[1]):
            it = QListWidgetItem(f"{k}  ({d:.1f}°)")
            self.seis_stations.addItem(it)
            if k in sel:
                it.setSelected(True)
                kept += 1
        if not kept:            # nothing from the old selection: select the first three
            for i in range(min(3, self.seis_stations.count())):
                self.seis_stations.item(i).setSelected(True)
        comps = sorted(comps)
        set_checklist(self.seis_comps, comps, checked=True, keep=False)
        all_comps = set()
        for r in self.runs:
            try:
                all_comps |= {tr.stats.channel for tr in self.load_run(r)}
            except Exception:
                pass
        cur = self.sec_comp.currentText()
        self.sec_comp.clear()
        self.sec_comp.addItems(sorted(all_comps))
        if cur in all_comps:
            self.sec_comp.setCurrentText(cur)
        elif all_comps:
            self.sec_comp.setCurrentIndex(len(all_comps) - 1)

    def _seis_selection(self):
        runs = self.runs_by_label(checked_items(self.seis_runs))
        stations = [i.text().split("  ")[0] for i in self.seis_stations.selectedItems()]
        stations = [k for k in stations if k in getattr(self, "_station_dist", {})]
        comps = checked_items(self.seis_comps)
        if not (runs and stations and comps):
            raise ValueError("Tick at least one run and component, and select at least one station.")
        stations.sort(key=lambda k: self._station_dist.get(k, 0))
        return runs, stations, comps

    @staticmethod
    def _get(stream, key, chan):
        net, sta = key.split(".", 1)
        s = stream.select(network=net, station=sta, channel=chan)
        return s[0] if len(s) else None

    def _arrivals(self, stations, src_depth):
        phases = self.seis_phases.text().split()
        out = {}
        for mlab in checked_items(self.seis_models):
            m = self.taup(mlab)
            for k in stations:
                d = self._station_dist[k]
                times = {}
                for a in m.get_travel_times(source_depth_in_km=src_depth, distance_in_degree=d, phase_list=phases):
                    if abs(a.purist_distance - d) < 0.05:
                        times.setdefault(a.name, a.time)
                out.setdefault(k, {})[mlab] = times
        return out, phases

    def plot_seismograms(self):
        runs, stations, comps = self._seis_selection()
        view = self.seis_view.currentIndex()
        t0, t1 = self.seis_t0.value(), self.seis_t1.value()
        data = {r["label"]: self.filtered(self.load_run(r)) for r in runs}
        depth = self.run_source(runs[0])[1]
        arr, phases = self._arrivals(stations, depth)
        pcol = {p: CYCLE[i % len(CYCLE)] for i, p in enumerate(phases)}
        rcol = {r["label"]: ("black" if len(runs) == 1 else CYCLE[i % len(CYCLE)]) for i, r in enumerate(runs)}
        panel = self.plot_panels[0]
        if view == 0:
            rows = [(k, c) for k in stations for c in comps
                    if any(self._get(data[r["label"]], k, c) is not None for r in runs)]
            if not rows:
                raise ValueError("The selected stations have none of the ticked components in the ticked runs.")
            fig, axs = plt.subplots(len(rows), 1, figsize=(14, max(4, 2.2 * len(rows))), sharex=True,
                                    squeeze=False, layout="constrained")
            axs = axs[:, 0]
            for ax, (k, c) in zip(axs, rows):
                trs = {r["label"]: self._get(data[r["label"]], k, c) for r in runs}
                trs = {l: t for l, t in trs.items() if t is not None}
                peak = max((np.abs(t.data).max() for t in trs.values()), default=1) or 1
                for lab, tr in trs.items():
                    t = tr.times() + getattr(tr.stats, "t_origin_offset", 0.0)
                    m = (t >= t0) & (t <= t1)
                    y = tr.data[m].astype(float)
                    if self.seis_norm.currentIndex() == 0 and np.abs(y).max() > 0:
                        y = y / np.abs(y).max()
                    elif self.seis_norm.currentIndex() == 1:
                        y = y / peak
                    ax.plot(t[m], y, color=rcol[lab], lw=0.6, label=lab if ax is axs[0] and len(runs) > 1 else None)
                for j, (mlab, times) in enumerate(arr.get(k, {}).items()):
                    for ph, ta in times.items():
                        if t0 <= ta <= t1:
                            ax.axvline(ta, color=pcol.get(ph, "grey"), ls=MPL_DASHES[j % 5], lw=1,
                                       label=(ph if len(arr[k]) == 1 else f"{ph} ({mlab})") if ax is axs[0] else None)
                ax.set_ylabel(f"{k}\n{c}", fontsize=8)
            axs[-1].set_xlabel("Time (seconds)")
            axs[0].set_xlim(t0, t1)
            if axs[0].get_legend_handles_labels()[0]:
                fig.legend(*axs[0].get_legend_handles_labels(), fontsize=8, ncol=6, loc="outside upper center",
                           frameon=False)
            panel.show_figs(fig, "seismograms")
        elif view == 1:
            figs = []
            for k in stations:
                for c in comps:
                    for r in runs:
                        tr = self._get(data[r["label"]], k, c)
                        if tr is None:
                            continue
                        f, _ = sg.spectra.plot_spectrogram(
                            tr, wlen=self.sg_wlen.value() or None, per_lap=self.sg_overlap.value(),
                            log=self.sg_log.isChecked(), dbscale=self.sg_db.isChecked(),
                            fmax=self.sg_fmax.value() or None, xlim=(t0, t1),
                            title=f"{k}  ({self._station_dist[k]:.1f}°)  {c}  ({r['label']})")
                        for j, (mlab, times) in enumerate(arr.get(k, {}).items()):
                            for ph, ta in times.items():
                                if t0 <= ta <= t1:
                                    f.axes[0].axvline(ta, color=pcol.get(ph, "w"), ls=MPL_DASHES[j % 5], lw=1)
                        figs.append(f)
            panel.show_figs(figs, "spectrograms")
        else:
            trs, labs = [], []
            for k in stations:
                for c in comps:
                    for r in runs:
                        tr = self._get(data[r["label"]], k, c)
                        if tr is not None:
                            trs.append(tr)
                            labs.append(f"{k} {c}" + (f" ({r['label']})" if len(runs) > 1 else ""))
            f, _ = sg.spectra.plot_spectra(trs, labels=labs, window=(t0, t1),
                                           title=f"Amplitude spectra, {t0:g}-{t1:g} s")
            panel.show_figs(f, "spectra")
        self.status("Zoom: magnifier in the toolbar, then drag. Home button resets.")

    def export_station_pages(self):
        runs, stations, comps = self._seis_selection()
        t0, t1 = self.seis_t0.value(), self.seis_t1.value()
        arr, _ = self._arrivals(stations, self.run_source(runs[0])[1])
        figs = []
        for k in stations:
            for r in runs:
                s = self.filtered(self.load_run(r))
                traces = {c: self._get(s, k, c) for c in comps}
                traces = {c: t for c, t in traces.items() if t is not None}
                if not traces:
                    continue
                arrivals = {}
                for mlab, times in arr.get(k, {}).items():
                    for ph, ta in times.items():
                        arrivals[ph if len(arr[k]) == 1 else f"{ph} ({mlab})"] = ta
                f, _ = sg.rms.plot_channels(traces, xlim=(t0, t1), arrivals=arrivals or None,
                                            title=f"{k}   {self._station_dist[k]:.2f} deg   {r['label']}")
                figs.append(f)
        path, _ = QFileDialog.getSaveFileName(self, "Export station pages",
                                              os.path.join(self.figures_folder(), "stations.pdf"), "PDF (*.pdf)")
        if path:
            with open(path, "wb") as fh:
                fh.write(pdf_bytes(figs))
            self.status(f"Saved {len(figs)} page(s) to {path}")
        for f in figs:
            plt.close(f)

    def _opt_section(self):
        w = QWidget()
        f = QFormLayout(w)
        self.sec_runs = checklist(height=80)
        f.addRow("Runs\n(several = overlaid)", self.sec_runs)
        self.sec_comp = QComboBox()
        f.addRow("Component", self.sec_comp)
        self.sec_title = QLineEdit()
        f.addRow("Title", self.sec_title)
        self.sec_tmax, self.sec_rec = dspin(3500, 0, 1e7, 0, 100, " s"), dspin(3600, 0, 1e7, 0, 100, " s")
        f.addRow("Time axis top", self.sec_tmax)
        f.addRow("Record length", self.sec_rec)
        self.sec_x0, self.sec_x1 = dspin(0, 0, 180, 1, 5, " °"), dspin(180, 0, 180, 1, 5, " °")
        r = QHBoxLayout(); r.addWidget(self.sec_x0); r.addWidget(QLabel("to")); r.addWidget(self.sec_x1)
        f.addRow("Distance", r)
        self.sec_scale = dspin(1.0, 0.01, 10, 2, 0.1)
        f.addRow("Trace width (scale)", self.sec_scale)
        self.sec_labels = QCheckBox("Station labels")
        self.sec_rot = QSpinBox()
        self.sec_rot.setRange(0, 90)
        self.sec_rot.setValue(90)
        r = QHBoxLayout(); r.addWidget(self.sec_labels); r.addWidget(QLabel("rotation")); r.addWidget(self.sec_rot)
        f.addRow(r)
        self.sec_mute = QCheckBox("Remove the Rayleigh pulse")
        f.addRow(self.sec_mute)
        self.sec_radius, self.sec_vs = dspin(2574.7, 1, 1e5, 1, 10, " km"), dspin(2.0, 0.01, 20, 3, 0.1, " km/s")
        self.sec_before, self.sec_width = dspin(10, 0, 1e4, 1, 1, " s"), QSpinBox()
        self.sec_width.setRange(1, 100000)
        self.sec_width.setValue(150)
        r = QHBoxLayout(); r.addWidget(QLabel("radius")); r.addWidget(self.sec_radius); r.addWidget(QLabel("v_s")); r.addWidget(self.sec_vs)
        f.addRow(r)
        r = QHBoxLayout(); r.addWidget(QLabel("start before")); r.addWidget(self.sec_before); r.addWidget(QLabel("width (samples)")); r.addWidget(self.sec_width)
        f.addRow(r)
        self.sec_models = checklist(height=70)
        f.addRow("TauP curves", self.sec_models)
        self.sec_phases = QLineEdit("P S PcP ScS")
        f.addRow("Phases", self.sec_phases)
        f.addRow(self._plot_button(self.plot_section, "Make record section"))
        return group("Record section", f)

    def plot_section(self):
        runs = self.runs_by_label(checked_items(self.sec_runs))
        if not runs:
            raise ValueError("Tick at least one run.")
        chan = self.sec_comp.currentText()
        streams = {}
        for r in runs:
            d = self.filtered(self.load_run(r).select(channel=chan))
            if len(d) == 0:
                continue
            if self.sec_mute.isChecked():
                d = sg.sections.mute_rayleigh(d, self.sec_radius.value(), self.sec_vs.value(),
                                              before_s=self.sec_before.value(), width_samples=self.sec_width.value())
            streams[r["label"]] = d
        if not streams:
            raise ValueError(f"No ticked run has component {chan}.")
        ev, depth = self.run_source(runs[0])
        axisem = runs[0]["kind"] == "axisem3d"
        x0, x1 = self.sec_x0.value(), self.sec_x1.value()
        fig, _ = sg.sections.record_section_overlay(
            streams, title=self.sec_title.text() or None, ev_coord=ev, recordlength=self.sec_rec.value(),
            tmax=self.sec_tmax.value(), xlim=(x0, x1), station_labels=self.sec_labels.isChecked(),
            label_rotation=self.sec_rot.value(),
            reftime=sg.sections.axisem3d_reftime() if axisem else None, scale=self.sec_scale.value())
        ax = fig.axes[0]
        phases = self.sec_phases.text().split()
        mlabs = checked_items(self.sec_models)
        for j, mlab in enumerate(mlabs):
            curves = sg.taup_tools.travel_time_curves(self.taup(mlab), depth, phases,
                                                      np.arange(max(x0, 0.5), min(x1, 180) + 0.01, 0.5))
            for i, ph in enumerate(phases):
                d, t = curves[ph]
                if d:
                    ax.plot(d, t, [".", "+", "x", "1", "2"][j % 5], ms=2 if j == 0 else 3, color=CYCLE[i % len(CYCLE)],
                            label=ph if len(mlabs) == 1 else f"{ph} ({mlab})")
        if mlabs:
            ax.legend(loc="upper right", markerscale=4, fontsize=7)
        fig.set_size_inches(10, 8)
        self.plot_panels[1].show_figs(fig, "record_section", height=800)

    def _opt_rms(self):
        w = QWidget()
        f = QFormLayout(w)
        self.rms_runs = checklist(height=90)
        f.addRow("Runs", self.rms_runs)
        self.rms_ref = QComboBox()
        f.addRow("Divide by", self.rms_ref)
        self.rms_comp = QLineEdit("")
        self.rms_comp.setPlaceholderText("component, e.g. U3 or MXZ (blank = all)")
        f.addRow("Component", self.rms_comp)
        self.rms_kind = QComboBox()
        self.rms_kind.addItems(["displacement", "velocity", "acceleration"])
        self.rms_kind.setCurrentIndex(1)
        f.addRow("RMS of", self.rms_kind)
        self.rms_win = QCheckBox("Only a time window")
        self.rms_w0, self.rms_w1 = dspin(0, 0, 1e7, 1, 10, " s"), dspin(1000, 0, 1e7, 1, 10, " s")
        r = QHBoxLayout(); r.addWidget(self.rms_win); r.addWidget(self.rms_w0); r.addWidget(self.rms_w1)
        f.addRow(r)
        self.rms_title = QLineEdit("Vertical -- RMS-velocity--Source Depth = 3km")
        f.addRow("Title", self.rms_title)
        self.rms_x0, self.rms_x1 = dspin(0, 0, 1e5, 0, 10), dspin(150, 0, 1e5, 0, 10)
        r = QHBoxLayout(); r.addWidget(self.rms_x0); r.addWidget(QLabel("to")); r.addWidget(self.rms_x1)
        f.addRow("x range", r)
        self.rms_dashed = QLineEdit()
        self.rms_dashed.setPlaceholderText("run names, comma separated")
        f.addRow("Dashed runs", self.rms_dashed)
        self.rms_star = QLineEdit()
        self.rms_star.setPlaceholderText("run names, comma separated")
        f.addRow("'*' marker runs", self.rms_star)
        f.addRow(self._plot_button(self.plot_rms, "Compute RMS"))
        b = QPushButton("Export values (CSV)…")
        b.clicked.connect(lambda: self._run(self.export_rms_csv))
        f.addRow(b)
        return group("RMS comparison", f)

    def plot_rms(self):
        labels = checked_items(self.rms_runs)
        ref = self.rms_ref.currentText()
        if ref not in labels:
            labels = [ref] + labels
        comp = self.rms_comp.text().strip()
        runs = {}
        for r in self.runs_by_label(labels):
            s = self.load_run(r)
            if comp:
                s = s.select(channel=comp)
            runs[r["label"]] = self.filtered(s)
        styles = {}
        for lab in [x.strip() for x in self.rms_dashed.text().split(",") if x.strip()]:
            styles.setdefault(lab, {})["linestyle"] = "--"
        for lab in [x.strip() for x in self.rms_star.text().split(",") if x.strip()]:
            styles.setdefault(lab, {})["marker"] = "*"
        fig, _, values = sg.rms.rms_comparison(
            runs, ref, kind=self.rms_kind.currentText(),
            window=(self.rms_w0.value(), self.rms_w1.value()) if self.rms_win.isChecked() else None,
            title=self.rms_title.text(), styles=styles, xlim=(self.rms_x0.value(), self.rms_x1.value()))
        self._rms_values = values
        self.plot_panels[2].show_figs(fig, "rms_comparison")

    def export_rms_csv(self):
        if not getattr(self, "_rms_values", None):
            raise ValueError("Compute the RMS first.")
        path, _ = QFileDialog.getSaveFileName(self, "Export RMS values",
                                              os.path.join(self.figures_folder(), "rms.csv"), "CSV (*.csv)")
        if path:
            v = self._rms_values
            n = len(next(iter(v.values())))
            with open(path, "w") as fh:
                fh.write("trace_index," + ",".join(v) + "\n")
                for i in range(n):
                    fh.write(f"{i}," + ",".join(f"{v[k][i]:.6g}" for k in v) + "\n")
            self.status(f"Saved {path}")

    def _opt_traveltimes(self):
        w = QWidget()
        f = QFormLayout(w)
        self.tt_models = checklist(height=80)
        f.addRow("Models", self.tt_models)
        self.tt_mode = QComboBox()
        self.tt_mode.addItems(["Travel-time curves", "Arrival table"])
        f.addRow("Show", self.tt_mode)
        self.tt_depth = dspin(0, 0, 7000, 1, 1, " km")
        f.addRow("Source depth", self.tt_depth)
        self.tt_phases = QLineEdit("P S")
        f.addRow("Phases", self.tt_phases)
        self.tt_d0, self.tt_d1, self.tt_dd = dspin(1, 0, 180, 1, 1), dspin(110, 0, 180, 1, 1), dspin(1, 0.01, 90, 2, 0.5)
        r = QHBoxLayout(); r.addWidget(self.tt_d0); r.addWidget(QLabel("to")); r.addWidget(self.tt_d1); r.addWidget(QLabel("step")); r.addWidget(self.tt_dd)
        f.addRow("Distances (°)", r)
        self.tt_table_d = QLineEdit("20 40 60")
        f.addRow("Table distances (°)", self.tt_table_d)
        self.tt_major = QCheckBox("Include long-way-round branches")
        f.addRow(self.tt_major)
        f.addRow(self._plot_button(self.plot_traveltimes, "Show"))
        return group("Travel times", f)

    def plot_traveltimes(self):
        mlabs = checked_items(self.tt_models)
        if not mlabs:
            raise ValueError("Add a model (Velocity models → Add model…) and tick it.")
        phases = self.tt_phases.text().split()
        depth = self.tt_depth.value()
        panel = self.plot_panels[3]
        if self.tt_mode.currentIndex() == 0:
            dists = np.arange(self.tt_d0.value(), self.tt_d1.value() + 1e-9, self.tt_dd.value())
            if len(mlabs) == 1:
                fig, _ = sg.taup_tools.plot_travel_times(self.taup(mlabs[0]), os.path.join(_tmp(), "tt.pdf"),
                                                         phases=phases, depth_km=depth, distances=dists,
                                                         minor_arc_only=not self.tt_major.isChecked())
            else:
                fig = plt.figure()
                mk = ["o", "s", "^", "v", "D", "x"]
                for j, lab in enumerate(mlabs):
                    curves = sg.taup_tools.travel_time_curves(self.taup(lab), depth, phases, dists,
                                                              not self.tt_major.isChecked())
                    for i, ph in enumerate(phases):
                        d, t = curves[ph]
                        if d:
                            plt.plot(d, t, mk[i % len(mk)], ms=3, color=CYCLE[j % len(CYCLE)], label=f"{ph} ({lab})")
                plt.legend(fontsize=7)
            panel.show_figs(fig, "travel_times")
        else:
            rows = []
            for lab in mlabs:
                for d in [float(x) for x in self.tt_table_d.text().replace(",", " ").split()]:
                    for r in sg.taup_tools.travel_time_table(self.taup(lab), depth, d, phases, print_table=False):
                        rows.append([lab, d, r["phase"], r["time_s"], r["ray_param_s_deg"], r["takeoff_deg"],
                                     r["incident_deg"], r["purist_distance_deg"]])
            t = QTableWidget(len(rows), 8)
            t.setHorizontalHeaderLabels(["Model", "Distance (°)", "Phase", "Time (s)", "p (s/°)",
                                         "Takeoff (°)", "Incident (°)", "Purist dist (°)"])
            for i, row in enumerate(rows):
                for j, v in enumerate(row):
                    t.setItem(i, j, QTableWidgetItem(f"{v:.3f}" if isinstance(v, float) else str(v)))
            t.resizeColumnsToContents()
            self._tt_rows = rows
            panel.show_widget(t)

    def _opt_rays(self):
        w = QWidget()
        f = QFormLayout(w)
        self.ray_model = QComboBox()
        f.addRow("Model", self.ray_model)
        self.ray_view = QComboBox()
        self.ray_view.addItems(["Global (whole body)", "Wedge section", "Depth vs distance"])
        f.addRow("View", self.ray_view)
        self.ray_depth = dspin(0, 0, 7000, 1, 1, " km")
        f.addRow("Source depth", self.ray_depth)
        self.ray_dists = QLineEdit("20 40 60 90")
        self.ray_dists.setToolTip("e.g. 60, or 20 40 60 90, or 10:170:20 for a ray fan")
        f.addRow("Distances (°)", self.ray_dists)
        self.ray_phases = QLineEdit("P S PcP ScS PP")
        f.addRow("Phases", self.ray_phases)
        self.ray_wedge = dspin(0, 0, 360, 1, 5, " °")
        self.ray_wedge.setToolTip("0 = automatic")
        f.addRow("Wedge angle", self.ray_wedge)
        self.ray_maxdep = dspin(0, 0, 7000, 0, 50, " km")
        self.ray_maxdep.setToolTip("0 = down to the centre")
        f.addRow("Max depth shown", self.ray_maxdep)
        f.addRow(self._plot_button(self.plot_rays, "Draw rays"))
        return group("Ray paths", f)

    def plot_rays(self):
        lab = self.ray_model.currentText()
        if not lab:
            raise ValueError("Add a model first (Velocity models → Add model…).")
        txt = self.ray_dists.text()
        if ":" in txt:
            a, b, c = (float(x) for x in txt.split(":"))
            dists = list(np.arange(a, b + 1e-9, c))
        else:
            dists = [float(x) for x in txt.replace(",", " ").split()]
        view = ["globe", "wedge", "cartesian"][self.ray_view.currentIndex()]
        fig, _ = sg.taup_tools.plot_ray_view(self.taup(lab), self.ray_depth.value(), dists,
                                             self.ray_phases.text().split(), view=view,
                                             wedge_deg=self.ray_wedge.value() or None,
                                             max_depth_km=self.ray_maxdep.value() or None,
                                             title=f"{lab}, source depth {self.ray_depth.value():g} km")
        self.plot_panels[4].show_figs(fig, f"ray_paths_{view}", height=800)

    def _opt_profiles(self):
        w = QWidget()
        f = QFormLayout(w)
        self.prof_models = checklist(height=90)
        f.addRow("Models (.bm)", self.prof_models)
        self.prof_kind = QComboBox()
        self.prof_kind.addItems(["Vp and Vs", "Q_kappa and Q_mu"])
        f.addRow("Plot", self.prof_kind)
        self.prof_body = QLineEdit("Moon")
        f.addRow("Body", self.prof_body)
        self.prof_depth = dspin(0, 0, 7000, 1, 10, " km")
        self.prof_depth.setToolTip("0 = whole model (Vp/Vs) or 1 km (Q)")
        f.addRow("Depth range", self.prof_depth)
        self.prof_markers = QCheckBox("Marker at every model point")
        self.prof_shade = QCheckBox("Mark fluid layers")
        self.prof_shade.setChecked(True)
        self.prof_radius = QCheckBox("Radius on the y axis (Q, original)")
        for c in (self.prof_markers, self.prof_shade, self.prof_radius):
            f.addRow(c)
        f.addRow(self._plot_button(self.plot_profiles))
        return group("Model profiles", f)

    def plot_profiles(self):
        labs = checked_items(self.prof_models)
        sel = [(l, p) for l, p in self.models if l in labs and p.lower().endswith(".bm")]
        if not sel:
            raise ValueError("Tick one or more .bm models.")
        files, labels = [p for _, p in sel], [l for l, _ in sel]
        depth = self.prof_depth.value()
        if self.prof_kind.currentIndex() == 0:
            fig, _ = sg.profiles.plot_velocity_profile(files, depth_m=depth * 1000 or None, body=self.prof_body.text(),
                                                       labels=labels, markers=self.prof_markers.isChecked(),
                                                       shade_fluid=self.prof_shade.isChecked())
            name = "vpvs_profile"
        else:
            fig, _ = sg.profiles.plot_q_top(files, depth_m=depth * 1000 or 1000.0, body=self.prof_body.text(),
                                            labels=labels, y_axis="radius" if self.prof_radius.isChecked() else "depth")
            name = "q_profile"
        self.plot_panels[5].show_figs(fig, name)

    def _opt_convert(self):
        w = QWidget()
        f = QFormLayout(w)
        self.conv_kind = QComboBox()
        self.conv_kind.addItems(["deck → fixed-format deck", "deck → AxiSEM .bm", "deck → TauP .nd", ".bm → TauP .nd"])
        f.addRow("Conversion", self.conv_kind)
        f.addRow(self._plot_button(self.do_convert, "Choose file and convert…"))
        return group("Model conversion", f)

    def do_convert(self):
        src, _ = QFileDialog.getOpenFileName(self, "Model to convert",
                                             self.settings.value("model_dir", os.path.expanduser("~")))
        if not src:
            return
        k = self.conv_kind.currentIndex()
        ext = ["_fixed.deck", ".bm", ".nd", ".nd"][k]
        out, _ = QFileDialog.getSaveFileName(self, "Save converted model",
                                             os.path.splitext(src)[0] + ext)
        if not out:
            return
        fn = [sg.models.deck_fixed_format, sg.models.deck_to_axisem, sg.models.deck_to_nd,
              lambda a, b: sg.models.bm_to_nd(a, b)][k]
        fn(src, out)
        t = QLabel(open(out).read()[:6000])
        t.setTextInteractionFlags(Qt.TextSelectableByMouse)
        t.setStyleSheet("font-family: monospace;")
        t.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.plot_panels[6].show_widget(t)
        self.status(f"Wrote {out}")


def _tmp():
    import tempfile
    d = os.path.join(tempfile.gettempdir(), "spacequakeplot")
    os.makedirs(d, exist_ok=True)
    return d


def selftest(folder, model):
    """Headless check used by the build: load runs and a model, make each kind of plot."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([sys.argv[0]])
    w = MainWindow()
    w.add_runs_from(folder)
    w._add_model_path(model)
    app.processEvents()
    for name, fn in [("seismograms", w.plot_seismograms), ("record section", w.plot_section),
                     ("ray paths", w.plot_rays), ("profiles", w.plot_profiles)]:
        fn()
        print("selftest OK:", name, flush=True)
    print("selftest passed", flush=True)
    return 0


def main(argv=None):
    argv = sys.argv if argv is None else argv
    if len(argv) >= 4 and argv[1] == "--selftest":
        return selftest(argv[2], argv[3])
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName(APP_NAME)
    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
