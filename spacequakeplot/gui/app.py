"""
spacequakeplot GUI -- inputs on the left, plots on the right.

Start it with:   spacequakeplot gui
(or:             streamlit run <path to this file>)

Everything here calls the same SpaceQuakePlot functions as the command line, so the
PDFs you download are identical to what `spacequakeplot section`, `spacequakeplot rms`, ...
would write. The seismogram viewer is interactive (zoom with the mouse,
double-click to reset); its PDF export uses your component-plot format.
"""
import glob
import io
import os
import tempfile

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import streamlit as st

import spacequakeplot as sg
from spacequakeplot.style import pdf_bytes

st.set_page_config(page_title="SpaceQuakePlot", page_icon="〰️", layout="wide",
                   menu_items={"Get help": None, "Report a bug": None, "About": "SpaceQuakePlot: seismic analysis tools"})
# hide Streamlit's own branding (top-bar menu, Deploy button, footer)
st.markdown("""<style>
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stAppDeployButton"],
.stDeployButton, [data-testid="stDecoration"] {visibility: hidden; height: 0;}
</style>""", unsafe_allow_html=True)

TOOLS = ["Seismograms", "Record section", "RMS comparison",
         "Travel times", "Model profiles", "Model conversion"]
PHASES_DEFAULT = "P S PP SS PcP ScS"
from matplotlib.colors import to_hex
CYCLE = [to_hex(c) for c in plt.rcParams["axes.prop_cycle"].by_key()["color"]]


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _tmpdir():
    if "tmpdir" not in st.session_state:
        st.session_state.tmpdir = tempfile.mkdtemp(prefix="spacequakeplot_")
    return st.session_state.tmpdir


def _save_upload(up):
    """Write an uploaded file to the session's temp folder and return its path."""
    path = os.path.join(_tmpdir(), up.name)
    with open(path, "wb") as f:
        f.write(up.getbuffer())
    return path


def _expand(p):
    return os.path.expanduser(p.strip()) if p else p


def _mtime_key(pattern):
    """Cache key that changes when matching files change."""
    files = sorted(glob.glob(_expand(pattern)))
    return tuple((f, os.path.getmtime(f)) for f in files)


@st.cache_resource(show_spinner="Reading SAC files...")
def _load_sac(pattern, first_deg, step_deg, natural, _key):
    st_ = sg.io.read_sac_glob(_expand(pattern), natural=natural)
    return sg.io.assign_equator_distances(st_, first_deg, step_deg)


@st.cache_resource(show_spinner="Reading AxiSEM3D output...")
def _load_axisem(pattern, stations, source, _key):
    return sg.io.read_axisem3d(_expand(pattern), _expand(stations), _expand(source))


@st.cache_resource(show_spinner="Building TauP model...")
def _load_model(path, _mtime):
    return sg.taup_tools.load_model(path)


def model_input(label="TauP model", key="model", optional=True):
    """Path or upload for one .bm/.nd/.tvel/.npz model. Returns a path or None."""
    paths = models_input(label, key, optional, multi=False)
    return paths[0][1] if paths else None


def models_input(label="TauP models", key="models", optional=True, multi=True):
    """One or more models (paths, one per line, and/or uploads).

    Returns [(label, path), ...]; label is the file name without extension.
    """
    st.markdown(f"**{label}**" + (" (optional)" if optional else ""))
    txt = st.text_area("Paths, one per line" if multi else "Path", key=key + "_paths", height=68 if multi else 40,
                       placeholder="~/models/M01_baseline.bm\n~/models/M02_crust30.bm" if multi
                       else "~/models/M02_crust30.bm", label_visibility="collapsed")
    ups = st.file_uploader("or upload", type=["bm", "nd", "tvel", "npz"], key=key + "_up",
                           accept_multiple_files=multi)
    ups = ups if isinstance(ups, list) else ([ups] if ups is not None else [])
    out = []
    for p in [_expand(x) for x in txt.splitlines() if x.strip()]:
        if not os.path.exists(p):
            st.error(f"Not found: {p}")
            continue
        out.append((os.path.splitext(os.path.basename(p))[0], p))
    for u in ups:
        p = _save_upload(u)
        out.append((os.path.splitext(u.name)[0], p))
    return out if multi else out[:1]


def get_model(path):
    return _load_model(path, os.path.getmtime(path)) if path else None


def output_buttons(figs, name, key):
    """Download PDF + save into a folder (default: figures/)."""
    data = pdf_bytes(figs)
    c1, c2 = st.columns([1, 2])
    c1.download_button("Download PDF", data, file_name=f"{name}.pdf",
                       mime="application/pdf", key=key + "_dl")
    folder = _expand(st.session_state.get("save_folder", "figures"))
    if c2.button(f"Save to {folder}/{name}.pdf", key=key + "_save"):
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, f"{name}.pdf"), "wb") as f:
            f.write(data)
        st.success(f"Saved {os.path.join(folder, name)}.pdf")


def show_fig(fig):
    st.pyplot(fig, clear_figure=False, use_container_width=False)


def filter_stream(stream, filt):
    kind, fmin, fmax, corners, zerophase = filt
    return sg.sections.apply_filter(stream, kind, fmin, fmax, corners, zerophase)


def filter_panel(where):
    where.subheader("Filter")
    kind = where.radio("Filter", ["None", "Lowpass", "Highpass", "Bandpass"], horizontal=True,
                       label_visibility="collapsed", key="filt_kind")
    fmin = fmax = None
    if kind in ("Highpass", "Bandpass"):
        fmin = where.number_input("Low corner (Hz)", value=0.05, min_value=0.0001, format="%.4f", key="filt_fmin")
    if kind in ("Lowpass", "Bandpass"):
        fmax = where.number_input("High corner (Hz)", value=0.5, min_value=0.0001, format="%.4f", key="filt_fmax")
    corners, zerophase = 4, True
    if kind != "None":
        c1, c2 = where.columns(2)
        corners = c1.selectbox("Poles", [2, 4, 6, 8], index=1, key="filt_corners")
        zerophase = c2.checkbox("Zero-phase", value=True, key="filt_zp")
    return (kind, fmin, fmax, corners, zerophase)


# --------------------------------------------------------------------------- #
# shared data panel (seismograms + record section)
# --------------------------------------------------------------------------- #
def _parse_runs(txt):
    """Lines 'label | files [| station file | source file]' -> list of dicts.

    A bare glob gets the label 'run N'. Station/source files are only needed for
    AxiSEM3D NetCDF output; when left out, the shared ones below are used.
    """
    runs = []
    for i, line in enumerate(l for l in txt.splitlines() if l.strip() and not l.strip().startswith("#")):
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 1:
            parts = [f"run {i + 1}"] + parts
        runs.append(dict(label=parts[0], pattern=parts[1],
                         stations=parts[2] if len(parts) > 2 and parts[2] else None,
                         source=parts[3] if len(parts) > 3 and parts[3] else None))
    return runs


def _is_axisem(pattern):
    files = glob.glob(_expand(pattern))
    return bool(files) and all(".nc" in os.path.basename(f) for f in files)


@st.cache_resource(show_spinner="Reading waveform files...")
def _load_waveforms(pattern, positions, first_deg, step_deg, natural, _key):
    st_ = sg.io.read_waveforms(_expand(pattern), natural=natural)
    ev = None
    if positions == "headers":
        ev = sg.io.assign_header_distances(st_)
    else:
        sg.io.assign_equator_distances(st_, first_deg, step_deg)
    sg.io.make_station_names_unique(st_)
    return st_, ev


def data_panel():
    """Sidebar data inputs. Returns ({label: Stream}, info).

    Any number of runs; each can be AxiSEM3D NetCDF output or any waveform
    files ObsPy reads (SAC, miniSEED, ...), detected from the files.
    """
    sb = st.sidebar
    sb.subheader("Data")
    txt = sb.text_area("Runs, one per line:  `label | files`", height=110, key="runs_txt",
                       help="Add as many runs as you like. `files` is a path or wildcard pattern.\n\n"
                            "AxiSEM3D: `M02 | ~/M02/output/stations/lunar_sites/axisem3d_synthetics.nc.rank*`\n\n"
                            "SAC / miniSEED: `pureice | ~/runs/pureice/*MXZ*.SAC`\n\n"
                            "A run with its own AxiSEM3D station and source files: "
                            "`M03 | <files> | <station file> | <inparam.source.yaml>`",
                       placeholder="M02 | ~/M02/output/stations/lunar_sites/axisem3d_synthetics.nc.rank*\n"
                                   "pureice | ~/runs/pureice/*.SAC")
    with sb.expander("AxiSEM3D: shared station and source files", expanded=True):
        stations = st.text_input("Station file", placeholder="~/run/input/lunar_sites.txt")
        source = st.text_input("inparam.source.yaml", placeholder="~/run/input/inparam.source.yaml")
    with sb.expander("SAC / miniSEED: station positions"):
        pos = st.radio("Positions", ["From SAC headers (stla/stlo, evla/evlo)", "Along the equator, fixed spacing"],
                       index=1, label_visibility="collapsed")
        c1, c2 = st.columns(2)
        first = c1.number_input("First distance (°)", value=0.0)
        step = c2.number_input("Spacing (°)", value=1.0)
        natural = not st.checkbox("Plain alphabetical sort (original scripts)")
        c1, c2 = st.columns(2)
        ev_default = (c1.number_input("Source lat", value=0.5), c2.number_input("Source lon", value=0.0))
        sac_depth = st.number_input("Source depth (km, for TauP)", value=0.0)
    filt = filter_panel(sb)
    info = {"filter": filt, "ev": ev_default, "depth_km": sac_depth}

    runs = {}
    for r in _parse_runs(txt):
        lab, pat = r["label"], r["pattern"]
        if not glob.glob(_expand(pat)):
            sb.error(f"No files match for '{lab}': {pat}")
            continue
        try:
            if _is_axisem(pat):
                stf, srcf = r["stations"] or stations, r["source"] or source
                if not (stf and srcf):
                    sb.warning(f"'{lab}' is AxiSEM3D output: add its station file and source file.")
                    continue
                missing = [p for p in (stf, srcf) if not os.path.exists(_expand(p))]
                if missing:
                    sb.error(f"'{lab}': not found: {', '.join(missing)}")
                    continue
                runs[lab] = _load_axisem(pat, stf, srcf, _mtime_key(pat))
                lat, lon, dep = sg.io.read_axisem3d_source(_expand(srcf))
                info.setdefault("run_ev", {})[lab] = ((lat, lon), dep / 1e3)
                info["axisem"] = True
            else:
                stream, ev = _load_waveforms(pat, "headers" if pos.startswith("From") else "equator",
                                             first, step, natural, _mtime_key(pat))
                runs[lab] = stream
                info.setdefault("run_ev", {})[lab] = ((ev or ev_default), sac_depth)
        except Exception as e:                  # show read errors in the app
            sb.error(f"Could not read '{lab}': {e}")
    if runs:
        first_lab = next(iter(runs))
        info["ev"], info["depth_km"] = info["run_ev"][first_lab]
    return runs, info


# --------------------------------------------------------------------------- #
# tools
# --------------------------------------------------------------------------- #
DASHES = ["dash", "dot", "dashdot", "longdash", "longdashdot"]
MPL_DASHES = ["--", ":", "-.", (0, (8, 3)), (0, (8, 3, 2, 3))]


def _stations(runs):
    """[(NET.STA, distance)] across all runs, sorted by distance."""
    seen = {}
    for stream in runs.values():
        for tr in stream:
            seen.setdefault(f"{tr.stats.network}.{tr.stats.station}", tr.stats.distance)
    return sorted(seen.items(), key=lambda x: x[1])


def _get(stream, key, chan):
    net, sta = key.split(".", 1)
    sel = stream.select(network=net, station=sta, channel=chan)
    return sel[0] if len(sel) else None


def _arrivals(models, phases, depth_km, dist):
    """{model label: {phase: first time}} (minor-arc rays only)."""
    out = {}
    for lab, m in models:
        out[lab] = {}
        for a in m.get_travel_times(source_depth_in_km=depth_km, distance_in_degree=dist, phase_list=phases):
            if abs(a.purist_distance - dist) < 0.05:
                out[lab].setdefault(a.name, a.time)
    return out


def tool_seismograms():
    runs, info = data_panel()
    if not runs:
        st.info("Point the sidebar at your data: one or more runs (`label | glob`, one per line). "
                "Several runs are overlaid on the same station so you can compare models.")
        return
    keys = _stations(runs)
    dist_of = dict(keys)
    labels = {k: f"{k}  ({d:.1f}°)" for k, d in keys}
    chans = sorted({tr.stats.channel for s_ in runs.values() for tr in s_})
    sb = st.sidebar
    sb.subheader("View")
    sel = sb.multiselect("Stations", [k for k, _ in keys], default=[k for k, _ in keys][:3],
                         format_func=lambda k: labels[k])
    comps = sb.multiselect("Components", chans, default=chans)
    run_sel = sb.multiselect("Runs", list(runs), default=list(runs))
    tmax_all = float(max(tr.times()[-1] for s_ in runs.values() for tr in s_))
    t0, t1 = sb.slider("Time window (s)", 0.0, tmax_all, (0.0, min(tmax_all, 3600.0)))
    norm = sb.selectbox("Amplitude", ["Each trace to its own peak", "Shared per row (compare runs)", "True amplitude"])
    sb.subheader("TauP arrivals")
    with sb:
        mpaths = models_input(key="seis_models")
    phases = sb.text_input("Phases", PHASES_DEFAULT, key="seis_phases").split()
    if mpaths:
        sb.caption("Line colour = phase; line style = model (" +
                   ", ".join(f"{lab}: {d}" for (lab, _), d in zip(mpaths, DASHES)) + ")")

    if not sel or not comps or not run_sel:
        st.info("Pick at least one station, component and run.")
        return
    data = {lab: filter_stream(runs[lab], info["filter"]) for lab in run_sel}
    models = [(lab, get_model(p)) for lab, p in mpaths]
    arr = {k: _arrivals(models, phases, info.get("depth_km", 0.0), dist_of[k]) for k in sel} if models else {}
    phase_color = {ph: CYCLE[i % len(CYCLE)] for i, ph in enumerate(phases)}
    run_color = {lab: ("black" if len(run_sel) == 1 else CYCLE[i % len(CYCLE)]) for i, lab in enumerate(run_sel)}

    tab_w, tab_sg, tab_sp = st.tabs(["Waveforms", "Spectrogram", "Spectra"])

    # ---------------- waveforms (interactive) ----------------
    with tab_w:
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
        rows = [(k, c) for k in sel for c in comps
                if any(_get(data[r], k, c) is not None for r in run_sel)]
        fig = make_subplots(rows=len(rows), cols=1, shared_xaxes=True, vertical_spacing=0.02,
                            subplot_titles=[f"{labels[k]}  {c}" for k, c in rows])
        shown = set()
        for i, (k, c) in enumerate(rows, start=1):
            traces = {r: _get(data[r], k, c) for r in run_sel}
            traces = {r: tr for r, tr in traces.items() if tr is not None}
            row_peak = max((np.abs(tr.data).max() for tr in traces.values()), default=1.0) or 1.0
            for r, tr in traces.items():
                t = tr.times() + getattr(tr.stats, "t_origin_offset", 0.0)
                m = (t >= t0) & (t <= t1)
                y = tr.data[m].astype(float)
                if norm.startswith("Each") and np.abs(y).max() > 0:
                    y = y / np.abs(y).max()
                elif norm.startswith("Shared"):
                    y = y / row_peak
                fig.add_trace(go.Scattergl(x=t[m], y=y, mode="lines", name=r, legendgroup=r,
                                           line=dict(color=run_color[r], width=1),
                                           showlegend=(r not in shown and len(run_sel) > 1)), row=i, col=1)
                shown.add(r)
            for j, (mlab, times) in enumerate(arr.get(k, {}).items()):
                for ph, ta in times.items():
                    if not t0 <= ta <= t1:
                        continue
                    kw = {}
                    if i == 1 and j == 0:       # name each phase once, on the top trace, staggered
                        kw = dict(annotation_text=ph, annotation_position="top",
                                  annotation_font=dict(size=11, color=phase_color.get(ph, "grey")),
                                  annotation_yshift=-14 * (phases.index(ph) % 3) if ph in phases else 0)
                    fig.add_vline(x=ta, row=i, col=1,
                                  line=dict(color=phase_color.get(ph, "grey"), dash=DASHES[j % 5], width=1.2), **kw)
        fig.update_layout(height=max(340, 210 * len(rows)), template="simple_white",
                          margin=dict(l=60, r=20, t=70, b=40), legend=dict(orientation="h", y=1.02, x=1, xanchor="right"))
        fig.update_xaxes(showgrid=True)
        fig.update_xaxes(title_text="Time (seconds)", row=len(rows), col=1)
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Drag to zoom in (time or a box), double-click to zoom back out; the toolbar at the "
                   "top right also has zoom, pan and save. Every sample is plotted.")

        if st.button("Make PDF of these stations (your component format)"):
            figs = []
            for k in sel:
                for r in run_sel:
                    traces = {c: _get(data[r], k, c) for c in comps}
                    traces = {c: tr for c, tr in traces.items() if tr is not None}
                    if not traces:
                        continue
                    arrivals = None
                    if arr.get(k):
                        arrivals = {}
                        for mlab, times in arr[k].items():
                            for ph, ta in times.items():
                                arrivals[ph if len(models) == 1 else f"{ph} ({mlab})"] = ta
                    f, _ = sg.rms.plot_channels(traces, xlim=(t0, t1), arrivals=arrivals,
                                                title=f"{k}   {dist_of[k]:.2f} deg   {r}")
                    figs.append(f)
            st.session_state.seis_pdf = pdf_bytes(figs)
            for f in figs:
                plt.close(f)
        if "seis_pdf" in st.session_state:
            st.download_button("Download stations PDF", st.session_state.seis_pdf,
                               file_name="stations.pdf", mime="application/pdf")

    # ---------------- spectrograms (ObsPy) ----------------
    with tab_sg:
        c1, c2, c3, c4 = st.columns(4)
        sg_run = c1.selectbox("Run", run_sel, key="sg_run")
        wlen = c2.number_input("Window (s, 0 = ObsPy default)", value=0.0, min_value=0.0)
        per_lap = c3.slider("Overlap", 0.0, 0.99, 0.9)
        fmax = c4.number_input("Max frequency (Hz, 0 = Nyquist)", value=0.0, min_value=0.0)
        c1, c2 = st.columns(2)
        logf = c1.checkbox("Log frequency axis", value=True)
        db = c2.checkbox("Colour in dB", value=True)
        figs = []
        for k in sel:
            for c in comps:
                tr = _get(data[sg_run], k, c)
                if tr is None:
                    continue
                f, _ = sg.spectra.plot_spectrogram(tr, wlen=wlen or None, per_lap=per_lap, log=logf,
                                                   dbscale=db, fmax=fmax or None, xlim=(t0, t1),
                                                   title=f"{labels[k]}  {c}  ({sg_run})")
                for mlab_i, (mlab, times) in enumerate(arr.get(k, {}).items()):
                    for ph, ta in times.items():
                        if t0 <= ta <= t1:
                            f.axes[0].axvline(ta, color=phase_color.get(ph, "w"), ls=MPL_DASHES[mlab_i % 5], lw=1)
                st.pyplot(f, clear_figure=False)
                figs.append(f)
        if figs:
            if st.button("Make PDF of these spectrograms"):
                st.session_state.sg_pdf = pdf_bytes(figs, dpi=300)
            if "sg_pdf" in st.session_state:
                st.download_button("Download spectrograms PDF", st.session_state.sg_pdf,
                                   file_name="spectrograms.pdf", mime="application/pdf")
            for f in figs:
                plt.close(f)

    # ---------------- amplitude spectra ----------------
    with tab_sp:
        import plotly.graph_objects as go
        st.caption(f"Amplitude spectra of the time window {t0:.0f}-{t1:.0f} s (Hann taper). "
                   "Compare runs and stations; zoom like the waveforms.")
        fig = go.Figure()
        trs, labs = [], []
        for k in sel:
            for c in comps:
                for r in run_sel:
                    tr = _get(data[r], k, c)
                    if tr is None:
                        continue
                    f_, a_ = sg.spectra.amplitude_spectrum(tr, (t0, t1))
                    lab = f"{k} {c}" + (f" ({r})" if len(run_sel) > 1 else "")
                    fig.add_trace(go.Scattergl(x=f_[1:], y=a_[1:], mode="lines", name=lab, line=dict(width=1)))
                    trs.append(tr)
                    labs.append(lab)
        fig.update_layout(template="simple_white", height=520, xaxis_type="log", yaxis_type="log",
                          xaxis_title="Frequency (Hz)", yaxis_title="Amplitude")
        fig.update_xaxes(showgrid=True)
        fig.update_yaxes(showgrid=True)
        st.plotly_chart(fig, use_container_width=True)
        if trs and st.button("Make PDF of these spectra"):
            f, _ = sg.spectra.plot_spectra(trs, labels=labs, window=(t0, t1))
            st.session_state.sp_pdf = pdf_bytes(f)
            plt.close(f)
        if "sp_pdf" in st.session_state:
            st.download_button("Download spectra PDF", st.session_state.sp_pdf, file_name="spectra.pdf",
                               mime="application/pdf")


def tool_section():
    runs, info = data_panel()
    if not runs:
        st.info("Point the sidebar at your data to make a record section.")
        return
    chans = sorted({tr.stats.channel for s_ in runs.values() for tr in s_})
    with st.sidebar.form("section_form"):
        st.subheader("Record section")
        run_list = st.multiselect("Runs (several = overlaid in colour)", list(runs), default=list(runs)[:1])
        chan = st.selectbox("Component", chans, index=len(chans) - 1)
        title = st.text_input("Title", "")
        c1, c2 = st.columns(2)
        tmax = c1.number_input("Time axis top (s)", value=3500.0)
        rec = c2.number_input("Record length (s)", value=3600.0)
        c1, c2 = st.columns(2)
        x0 = c1.number_input("Distance from (°)", value=0.0)
        x1 = c2.number_input("Distance to (°)", value=180.0)
        scale = st.slider("Trace width (scale)", 0.05, 3.0, 1.0)
        labels = st.checkbox("Station labels", value=bool(info.get("axisem")))
        rot = st.slider("Label rotation", 0, 90, 90 if info.get("axisem") else 0)
        st.markdown("**Rayleigh mute**")
        mute = st.checkbox("Remove the Rayleigh pulse")
        c1, c2 = st.columns(2)
        radius = c1.number_input("Radius (km)", value=2574.7)
        vs = c2.number_input("v_s (km/s)", value=2.0)
        c1, c2 = st.columns(2)
        before = c1.number_input("Start before (s)", value=10.0)
        width = c2.number_input("Width (samples)", value=150, step=10)
        mpaths = models_input("TauP curves", key="sec_models")
        phases = st.text_input("Phases", "P S PcP ScS").split()
        go_ = st.form_submit_button("Make record section", type="primary")
    if not go_ and "sec_fig" not in st.session_state:
        st.info("Set the options on the left and press **Make record section**.")
        return
    if go_:
        if not run_list:
            st.error("Pick at least one run.")
            return
        streams = {}
        for r in run_list:
            d = filter_stream(runs[r].select(channel=chan), info["filter"])
            if len(d) == 0:
                st.warning(f"Run '{r}' has no component {chan}; skipped.")
                continue
            if mute:
                d = sg.sections.mute_rayleigh(d, radius, vs, before_s=before, width_samples=int(width))
            streams[r] = d
        if not streams:
            return
        ev = info.get("run_ev", {}).get(next(iter(streams)), (info["ev"], 0))[0]
        with st.spinner("Plotting..."):
            fig, _ = sg.sections.record_section_overlay(
                streams, title=title or None, ev_coord=ev, recordlength=rec, tmax=tmax,
                xlim=(x0, x1), station_labels=labels, label_rotation=rot,
                reftime=sg.sections.axisem3d_reftime() if info.get("axisem") else None, scale=scale)
            ax = fig.axes[0]
            markers = [".", "+", "x", "1", "2"]
            for j, (mlab, p) in enumerate(mpaths):
                curves = sg.taup_tools.travel_time_curves(get_model(p), info.get("depth_km", 0.0), phases,
                                                          np.arange(max(x0, 0.5), min(x1, 180) + 0.01, 0.5))
                for i, ph in enumerate(phases):
                    d, t = curves[ph]
                    if d:
                        ax.plot(d, t, markers[j % 5], ms=2 if j == 0 else 3, color=CYCLE[i % len(CYCLE)],
                                label=ph if len(mpaths) == 1 else f"{ph} ({mlab})")
            if mpaths:
                ax.legend(loc="upper right", markerscale=4, fontsize=7)
        st.session_state.sec_fig = fig
    show_fig(st.session_state.sec_fig)
    output_buttons(st.session_state.sec_fig, "record_section", "sec")


def tool_rms():
    with st.sidebar.form("rms_form"):
        st.subheader("Runs")
        src = st.radio("Source", ["SAC files", "AxiSEM3D output"], horizontal=True)
        runs_txt = st.text_area("One run per line:  label | glob", height=120,
                                placeholder="pureice | ~/NOV2021/rerun_3kmQ_pureice_100km/*MXZ*.SAC\n"
                                            "10km clath | ~/NOV2021/rerun_3kmQ_10kmCl_100km/*MXZ*.SAC")
        c1, c2 = st.columns(2)
        first = c1.number_input("SAC: first distance (°)", value=1.0)
        step = c2.number_input("SAC: spacing (°)", value=1.0)
        stations = st.text_input("AxiSEM3D: station file")
        source = st.text_input("AxiSEM3D: source yaml")
        channel = st.text_input("AxiSEM3D: channel", "U3")
        st.subheader("RMS")
        reference = st.text_input("Reference run label (blank = first run)")
        kind = st.radio("RMS of", ["displacement", "velocity", "acceleration"], index=1, horizontal=True)
        use_win = st.checkbox("Use a time window only")
        c1, c2 = st.columns(2)
        w0 = c1.number_input("Window start (s)", value=0.0)
        w1 = c2.number_input("Window end (s)", value=1000.0)
        filt = filter_panel(st)
        title = st.text_input("Title", "Vertical -- RMS-velocity--Source Depth = 3km")
        c1, c2 = st.columns(2)
        x0 = c1.number_input("x from", value=0.0)
        x1 = c2.number_input("x to", value=150.0)
        dashed = st.text_input("Dashed runs (labels, comma separated)")
        star = st.text_input("'*' marker runs (labels, comma separated)")
        go_ = st.form_submit_button("Compute RMS", type="primary")
    if not go_ and "rms_fig" not in st.session_state:
        st.info("List your runs on the left (label | glob) and press **Compute RMS**.")
        return
    if go_:
        runs = {}
        for line in runs_txt.strip().splitlines():
            if "|" not in line:
                continue
            label, pat = (s.strip() for s in line.split("|", 1))
            if not glob.glob(_expand(pat)):
                st.error(f"No files match for '{label}': {pat}")
                return
            if src == "SAC files":
                runs[label] = _load_sac(pat, first, step, True, _mtime_key(pat))
            else:
                runs[label] = _load_axisem(pat, stations, source, _mtime_key(pat)).select(channel=channel)
            runs[label] = filter_stream(runs[label], filt)
        if not runs:
            st.error("No runs given.")
            return
        ref = reference.strip() or list(runs)[0]
        if ref not in runs:
            st.error(f"Reference '{ref}' is not one of the run labels.")
            return
        styles = {}
        for lab in [s.strip() for s in dashed.split(",") if s.strip()]:
            styles.setdefault(lab, {})["linestyle"] = "--"
        for lab in [s.strip() for s in star.split(",") if s.strip()]:
            styles.setdefault(lab, {})["marker"] = "*"
        fig, _, values = sg.rms.rms_comparison(runs, ref, kind=kind, window=(w0, w1) if use_win else None,
                                               title=title, styles=styles, xlim=(x0, x1))
        st.session_state.rms_fig = fig
        rows = ["trace_index," + ",".join(values)]
        n = len(next(iter(values.values())))
        rows += [f"{i}," + ",".join(f"{values[k][i]:.6g}" for k in values) for i in range(n)]
        st.session_state.rms_csv = "\n".join(rows)
    show_fig(st.session_state.rms_fig)
    output_buttons(st.session_state.rms_fig, "rms_comparison", "rms")
    st.download_button("Download values (CSV)", st.session_state.rms_csv, file_name="rms.csv")


def tool_traveltimes():
    with st.sidebar:
        st.subheader("Model")
        mpaths = models_input("TauP models", key="tt_models", optional=False)
        mpath = mpaths[0][1] if mpaths else None
        mode = st.radio("Show", ["Travel-time curves", "Arrival table", "Ray paths"])
        depth = st.number_input("Source depth (km)", value=0.0)
        phases = st.text_input("Phases", "P S" if mode == "Travel-time curves" else PHASES_DEFAULT).split()
        if mode == "Travel-time curves":
            c1, c2, c3 = st.columns(3)
            d0 = c1.number_input("From (°)", value=1.0)
            d1 = c2.number_input("To (°)", value=110.0)
            dd = c3.number_input("Step (°)", value=1.0)
            major = st.checkbox("Include long-way-round branches")
        elif mode == "Arrival table":
            dists = st.text_input("Distances (°, space separated)", "20 40 60")
        else:
            view = st.radio("View", ["Global (whole body)", "Wedge section", "Cartesian (depth vs distance)"])
            dists_txt = st.text_input("Distances (°): list or from:to:step", "20 40 60 90",
                                      help="e.g. `60`, `20 40 60 90`, or `10:170:20` for a ray fan")
            wedge = st.number_input("Wedge angle (°, 0 = automatic)", value=0.0, min_value=0.0,
                                    disabled=not view.startswith("Wedge"))
            maxdep = st.number_input("Max depth shown (km, 0 = to the centre)", value=0.0, min_value=0.0,
                                     disabled=view.startswith("Global"))
            if len(mpaths) > 1:
                ray_model = st.selectbox("Model for ray paths", [lab for lab, _ in mpaths])
    if not mpath:
        st.info("Give a model on the left (.bm, .nd, .tvel or .npz).")
        return
    model = get_model(mpath)
    if mode == "Travel-time curves":
        if len(mpaths) == 1:
            fig, _ = sg.taup_tools.plot_travel_times(model, os.path.join(_tmpdir(), "tt.pdf"), phases=phases,
                                                     depth_km=depth, distances=np.arange(d0, d1 + 1e-9, dd),
                                                     minor_arc_only=not major)
        else:
            # several models: colour = model, marker = phase
            fig = plt.figure()
            mk = ["o", "s", "^", "v", "D", "x"]
            for j, (lab, p) in enumerate(mpaths):
                curves = sg.taup_tools.travel_time_curves(get_model(p), depth, phases,
                                                          np.arange(d0, d1 + 1e-9, dd), not major)
                for i, ph in enumerate(phases):
                    d, t = curves[ph]
                    if d:
                        plt.plot(d, t, mk[i % len(mk)], ms=3, color=CYCLE[j % len(CYCLE)], label=f"{ph} ({lab})")
            plt.legend(fontsize=7)
        show_fig(fig)
        output_buttons(fig, "travel_times", "tt")
        if len(mpaths) > 1:
            import pandas as pd
            st.markdown("**Differences from the first model at the table distances**")
            rows = []
            base = mpaths[0]
            for d in np.arange(d0, d1 + 1e-9, max(dd, 10.0)):
                ref = {}
                for r in sg.taup_tools.travel_time_table(get_model(base[1]), depth, d, phases, print_table=False):
                    if abs(r["purist_distance_deg"] - d) < 0.05:
                        ref.setdefault(r["phase"], r["time_s"])
                for lab, p in mpaths[1:]:
                    todo = dict(ref)
                    for r in sg.taup_tools.travel_time_table(get_model(p), depth, d, phases, print_table=False):
                        if r["phase"] in todo and abs(r["purist_distance_deg"] - d) < 0.05:
                            rows.append({"distance_deg": d, "phase": r["phase"], "model": lab,
                                         f"time - {base[0]} (s)": round(r["time_s"] - todo[r["phase"]], 2)})
                            todo.pop(r["phase"])  # first branch only
            st.dataframe(pd.DataFrame(rows), use_container_width=True)
    elif mode == "Arrival table":
        import pandas as pd
        rows = []
        for d in [float(x) for x in dists.split()]:
            for r in sg.taup_tools.travel_time_table(model, depth, d, phases, print_table=False):
                rows.append({"distance_deg": d, **r})
        df = pd.DataFrame(rows)
        st.dataframe(df, use_container_width=True)
        st.download_button("Download table (CSV)", df.to_csv(index=False), file_name="arrivals.csv")
    else:
        def _parse_dists(txt):
            if ":" in txt:
                a, b, c = (float(x) for x in txt.split(":"))
                return list(np.arange(a, b + 1e-9, c))
            return [float(x) for x in txt.replace(",", " ").split()]
        try:
            dists = _parse_dists(dists_txt)
        except ValueError:
            st.error("Distances: give numbers (`20 40 60`) or from:to:step (`10:170:20`).")
            return
        lab, p = mpaths[0] if len(mpaths) == 1 else next(x for x in mpaths if x[0] == ray_model)
        v = "globe" if view.startswith("Global") else ("wedge" if view.startswith("Wedge") else "cartesian")
        fig, _ = sg.taup_tools.plot_ray_view(get_model(p), depth, dists, phases, view=v,
                                             wedge_deg=wedge or None, max_depth_km=maxdep or None,
                                             title=f"{lab}, source depth {depth:g} km")
        show_fig(fig)
        output_buttons(fig, "ray_paths", "rays")


def tool_profiles():
    with st.sidebar:
        st.subheader("Models")
        paths_txt = st.text_area("Model files (one path per line)", height=100,
                                 placeholder="examples/models/M01_baseline.bm\nexamples/models/M02_crust30.bm")
        ups = st.file_uploader("or upload .bm files", type=["bm"], accept_multiple_files=True)
        labels_txt = st.text_input("Legend names (comma separated, optional)")
        kind = st.radio("Plot", ["Vp and Vs (velocity)", "Q_kappa and Q_mu (qtop)"])
        body = st.text_input("Body", "Titan")
        depth_km = st.number_input("Depth range (km, 0 = whole model)", value=0.0 if kind.startswith("Vp") else 1.0,
                                   min_value=0.0)
        markers = st.checkbox("Marker at every model point", value=False)
        shade = st.checkbox("Mark fluid layers", value=True) if kind.startswith("Vp") else False
        radius_axis = st.checkbox("Radius on y axis (original qtop)") if not kind.startswith("Vp") else False
    files = [_expand(p) for p in paths_txt.splitlines() if p.strip()]
    files += [_save_upload(u) for u in (ups or [])]
    missing = [f for f in files if not os.path.exists(f)]
    if missing:
        st.error("Not found: " + ", ".join(missing))
        return
    if not files:
        st.info("Add one or more .bm files on the left. Several files are drawn together for comparison.")
        return
    labels = [s.strip() for s in labels_txt.split(",") if s.strip()] or None
    if labels and len(labels) != len(files):
        st.error(f"{len(labels)} names for {len(files)} models.")
        return
    depth_m = depth_km * 1000 if depth_km > 0 else None
    if kind.startswith("Vp"):
        fig, _ = sg.profiles.plot_velocity_profile(files, depth_m=depth_m, body=body, labels=labels,
                                                   markers=markers, shade_fluid=shade)
        name = "vpvs_profile"
    else:
        fig, _ = sg.profiles.plot_q_top(files, depth_m=depth_m or 1000.0, body=body, labels=labels,
                                        y_axis="radius" if radius_axis else "depth")
        name = "q_profile"
    c1, _ = st.columns([3, 2])
    with c1:
        show_fig(fig)
    output_buttons(fig, name, "prof")


def tool_convert():
    with st.sidebar:
        st.subheader("Convert a model")
        conv = st.radio("Conversion", ["deck -> fixed-format deck", "deck -> AxiSEM .bm",
                                       "deck -> TauP .nd", ".bm -> TauP .nd"])
        up = st.file_uploader("Model file")
        path = st.text_input("or path")
    src = _save_upload(up) if up is not None else _expand(path)
    if not src:
        st.info("Upload or give the path of the model to convert.")
        return
    if not os.path.exists(src):
        st.error(f"Not found: {src}")
        return
    base = os.path.splitext(os.path.basename(src))[0]
    ext = {"deck -> fixed-format deck": "_fixed.deck", "deck -> AxiSEM .bm": ".bm",
           "deck -> TauP .nd": ".nd", ".bm -> TauP .nd": ".nd"}[conv]
    out = os.path.join(_tmpdir(), base + ext)
    try:
        if conv == "deck -> fixed-format deck":
            sg.models.deck_fixed_format(src, out)
        elif conv == "deck -> AxiSEM .bm":
            sg.models.deck_to_axisem(src, out)
        elif conv == "deck -> TauP .nd":
            sg.models.deck_to_nd(src, out)
        else:
            _, _, labels = sg.models.bm_to_nd(src, out)
            st.write("Discontinuities: " + ", ".join(f"{k} at {v:.1f} km" for k, v in labels.items()))
    except Exception as e:
        st.error(f"Conversion failed: {e}")
        return
    text = open(out).read()
    st.download_button(f"Download {os.path.basename(out)}", text, file_name=os.path.basename(out))
    st.code("\n".join(text.splitlines()[:40]) + ("\n..." if text.count("\n") > 40 else ""), language=None)


# --------------------------------------------------------------------------- #
with st.sidebar:
    st.title("SpaceQuakePlot")
    tool = st.radio("Tool", TOOLS, label_visibility="collapsed")
    st.text_input("Save PDFs to folder", "figures", key="save_folder")
    st.divider()

st.header(tool)
{"Seismograms": tool_seismograms, "Record section": tool_section,
 "RMS comparison": tool_rms, "Travel times": tool_traveltimes,
 "Model profiles": tool_profiles, "Model conversion": tool_convert}[tool]()

