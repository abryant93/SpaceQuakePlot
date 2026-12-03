"""
Command line for SpaceQuakePlot. Run `spacequakeplot -h` or `spacequakeplot <command> -h`.
"""
import argparse
import os
import sys

import numpy as np


# --------------------------------------------------------------------------- #
# shared helpers
# --------------------------------------------------------------------------- #
def _add_input(p, channel_default="U3"):
    g = p.add_argument_group("input (SAC or AxiSEM3D)")
    g.add_argument("--sac", help='SAC glob, e.g. "SAC_files_tb251.12K/*MXZ*.SAC"')
    g.add_argument("--first-deg", type=float, default=0,
                   help="SAC only: distance of the first file in sorted order (default 0)")
    g.add_argument("--step-deg", type=float, default=1, help="SAC only: spacing (default 1)")
    g.add_argument("--plain-sort", action="store_true",
                   help="SAC only: plain alphabetical sort like the original scripts "
                        "(default sorts numbers by value)")
    g.add_argument("--axisem3d", help='AxiSEM3D glob, e.g. "output/stations/*/axisem3d_synthetics.nc.rank*"')
    g.add_argument("--stations", help="AxiSEM3D station file")
    g.add_argument("--source", help="AxiSEM3D inparam.source.yaml")
    g.add_argument("--channel", default=channel_default,
                   help=f"AxiSEM3D channel to use (default {channel_default})")
    f = p.add_argument_group("filtering")
    f.add_argument("--lowpass", type=float, help="lowpass corner (Hz)")
    f.add_argument("--bandpass", type=float, nargs=2, metavar=("FMIN", "FMAX"))


def _load(a, channel=None):
    from . import io
    from .sections import bandpass, lowpass
    if a.sac:
        st = io.read_sac_glob(a.sac, natural=not a.plain_sort)
        io.assign_equator_distances(st, a.first_deg, a.step_deg)
    elif a.axisem3d:
        if not (a.stations and a.source):
            sys.exit("--axisem3d needs --stations and --source")
        st = io.read_axisem3d(a.axisem3d, a.stations, a.source)
        ch = channel or a.channel
        if ch:
            st = st.select(channel=ch)
    else:
        sys.exit("give --sac or --axisem3d")
    if a.lowpass:
        st = lowpass(st, a.lowpass)
    if a.bandpass:
        st = bandpass(st, *a.bandpass)
    return st


# --------------------------------------------------------------------------- #
# commands
# --------------------------------------------------------------------------- #
def cmd_section(a):
    from . import io
    from .sections import axisem3d_reftime, mute_rayleigh, record_section
    st = _load(a)
    if a.mute_rayleigh:
        radius, vs = a.mute_rayleigh
        st = mute_rayleigh(st, radius, vs, before_s=a.mute_before, width_samples=a.mute_width)
    if a.ev:
        ev = tuple(a.ev)
    elif a.axisem3d:
        ev = io.section_ev_coord_for(st, a.source)
    else:
        ev = (0.5, 0)
    taup = None
    if a.taup:
        taup = dict(model=a.taup, phases=a.phases, depth_km=a.depth)
    reftime = axisem3d_reftime() if a.axisem3d else None
    _, path = record_section(st, title=a.title, outfile=a.output, ev_coord=ev,
                             recordlength=a.record_length, tmax=a.tmax,
                             xlim=tuple(a.xlim) if a.xlim else None,
                             station_labels=a.labels, label_rotation=a.label_rotation,
                             reftime=reftime, taup=taup, scale=a.scale)
    print("wrote", path)


def cmd_rms(a):
    from .rms import rms_comparison
    runs = {}
    for label, pattern in a.run:
        a2 = argparse.Namespace(**vars(a))
        if a.axisem3d:
            a2.axisem3d = pattern
        else:
            a2.sac = pattern
        runs[label] = _load(a2)
    ref = a.reference or list(runs)[0]
    styles = {}
    for label, *_ in a.run:
        if a.dashed and label in a.dashed:
            styles[label] = {"linestyle": "--"}
        if a.star and label in a.star:
            styles.setdefault(label, {})["marker"] = "*"
    _, path, values = rms_comparison(runs, ref, kind=a.kind,
                                     window=tuple(a.window) if a.window else None,
                                     title=a.title or "", outfile=a.output, styles=styles,
                                     xlim=tuple(a.xlim) if a.xlim else None)
    if a.csv:
        import csv
        with open(a.csv, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["trace_index"] + list(values))
            for i in range(len(next(iter(values.values())))):
                w.writerow([i] + [f"{values[k][i]:.6g}" for k in values])
        print("wrote", a.csv)
    print("wrote", path)


def cmd_stations(a):
    """One components figure per AxiSEM3D station, with TauP arrivals."""
    from . import io
    from .rms import plot_components
    from .sections import bandpass, lowpass
    st = io.read_axisem3d(a.axisem3d, a.stations, a.source)
    if a.lowpass:
        st = lowpass(st, a.lowpass)
    if a.bandpass:
        st = bandpass(st, *a.bandpass)
    _, _, sdep = io.read_axisem3d_source(a.source)
    model = None
    if a.taup:
        from .taup_tools import load_model
        model = load_model(a.taup)
    keys = sorted({(tr.stats.distance, f"{tr.stats.network}.{tr.stats.station}") for tr in st})
    os.makedirs(a.outdir, exist_ok=True)
    for dist, key in keys:
        if a.only and key not in a.only:
            continue
        net, sta = key.split(".", 1)
        sub = st.select(network=net, station=sta)
        get = lambda ch: (sub.select(channel=ch)[0] if sub.select(channel=ch) else None)
        arrivals = None
        if model is not None:
            arrivals = {}
            for x in model.get_travel_times(source_depth_in_km=sdep / 1e3,
                                            distance_in_degree=dist, phase_list=a.phases):
                if abs(x.purist_distance - dist) < 0.05:
                    arrivals.setdefault(x.name, x.time)
        tmax = a.tmax or sub[0].times()[-1]
        _, path = plot_components(radial=get("U1"), vertical=get("U3"), transverse=get("U2"),
                                  outfile=os.path.join(a.outdir, f"{key}.pdf"),
                                  xlim=(0, tmax), arrivals=arrivals,
                                  title=f"{key}   {dist:.2f} deg")
        import matplotlib.pyplot as plt
        plt.close("all")
        print("wrote", path)


def cmd_tt(a):
    from .taup_tools import plot_travel_times
    _, path = plot_travel_times(a.model, a.output, phases=a.phases, depth_km=a.depth,
                                distances=np.arange(a.dmin, a.dmax + 1e-9, a.dstep),
                                minor_arc_only=not a.major_arc)
    print("wrote", path)


def cmd_ttable(a):
    from .taup_tools import travel_time_table
    for deg in a.deg:
        travel_time_table(a.model, a.depth, deg, a.phases)
        print()


def cmd_raypaths(a):
    from .taup_tools import plot_ray_view
    view = "cartesian" if a.cartesian else a.view
    _, path = plot_ray_view(a.model, a.depth, a.deg, a.phases, view=view, outfile=a.output,
                            wedge_deg=a.wedge, max_depth_km=a.max_depth)
    print("wrote", path)


def cmd_convert(a):
    from . import models
    fn = {"deck-fix": models.deck_fixed_format, "deck2bm": models.deck_to_axisem,
          "deck2nd": models.deck_to_nd}[a.cmd]
    fn(a.input, a.output)
    print("wrote", a.output)


def cmd_bm2nd(a):
    from .models import bm_to_nd
    name, R, labels = bm_to_nd(a.input, a.output)
    print(f"{name}: radius {R/1e3:.1f} km; " + ", ".join(f"{k} at {v:.1f} km" for k, v in labels.items()))
    print("wrote", a.output)


def cmd_qtop(a):
    from .profiles import plot_q_top
    _, path = plot_q_top(a.bm, a.depth_m, a.output, body=a.body, labels=a.labels,
                         y_axis="radius" if a.radius else "depth")
    print("wrote", path)


def cmd_velocity(a):
    from .profiles import plot_velocity_profile
    _, path = plot_velocity_profile(a.bm, a.depth_m, a.output, body=a.body, labels=a.labels,
                                    markers=not a.no_markers, shade_fluid=not a.no_shade)
    print("wrote", path)


def cmd_app(a):
    """Start the desktop app (needs: pip install PySide6)."""
    from .desktop.app import main as app_main
    sys.exit(app_main([sys.argv[0]]))


def cmd_gui(a):
    """Start the GUI in the browser (needs: pip install streamlit plotly)."""
    import subprocess
    app = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gui", "app.py")
    cmd = [sys.executable, "-m", "streamlit", "run", app, "--server.port", str(a.port),
           # no "enter your email" prompt, no usage statistics sent to Streamlit,
           # and no Deploy button / Streamlit menu in the top bar
           "--server.showEmailPrompt", "false",
           "--browser.gatherUsageStats", "false",
           "--client.toolbarMode", "minimal"]
    if a.no_browser:
        cmd += ["--server.headless", "true"]
    sys.exit(subprocess.call(cmd))


# --------------------------------------------------------------------------- #
def main(argv=None):
    ap = argparse.ArgumentParser(prog="spacequakeplot",
                                 description="Andrea Bryant's seismic analysis tools. All figures are PDF.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("section", help="record section (ObsPy section plot, your format)")
    _add_input(p)
    p.add_argument("-o", "--output", required=True, help="output PDF")
    p.add_argument("--title")
    p.add_argument("--ev", type=float, nargs=2, metavar=("LAT", "LON"),
                   help="source for distances; SAC default (0.5, 0) as in the original scripts")
    p.add_argument("--record-length", type=float, default=3600)
    p.add_argument("--tmax", type=float, default=3500, help="top of time axis (default 3500)")
    p.add_argument("--xlim", type=float, nargs=2, default=[0, 180])
    p.add_argument("--labels", action="store_true", help="station names along the top")
    p.add_argument("--scale", type=float, default=1.0, help="trace width (obspy section 'scale', default 1)")
    p.add_argument("--label-rotation", type=float, default=0)
    p.add_argument("--mute-rayleigh", type=float, nargs=2, metavar=("RADIUS_KM", "VS_KMS"),
                   help="zero a window at the Rayleigh pulse (v_R = 0.9194 v_s)")
    p.add_argument("--mute-before", type=float, default=10.0, help="seconds before the pulse (default 10)")
    p.add_argument("--mute-width", type=int, default=150, help="window length in samples (default 150)")
    p.add_argument("--taup", help="model (.npz/.nd/.tvel/.bm) to draw travel-time curves")
    p.add_argument("--phases", nargs="+", default=["P", "S"])
    p.add_argument("--depth", type=float, default=0.0, help="source depth km for TauP")
    p.set_defaults(func=cmd_section)

    p = sub.add_parser("rms", help="RMS amplitude of several runs, normalised to one")
    _add_input(p)
    p.add_argument("--run", nargs=2, action="append", required=True, metavar=("LABEL", "GLOB"),
                   help="repeat for each run; the glob replaces --sac/--axisem3d")
    p.add_argument("--reference", help="label to divide by (default: first --run)")
    p.add_argument("--kind", choices=["displacement", "velocity", "acceleration"], default="velocity")
    p.add_argument("--window", type=float, nargs=2, metavar=("T0", "T1"),
                   help="use only this time window (s from trace start)")
    p.add_argument("--dashed", nargs="+", help="labels to draw dashed (radial convention)")
    p.add_argument("--star", nargs="+", help="labels to draw with '*' markers (vertical convention)")
    p.add_argument("--xlim", type=float, nargs=2, default=[0, 150])
    p.add_argument("--title")
    p.add_argument("--csv", help="also write the normalised values to CSV")
    p.add_argument("-o", "--output", required=True)
    p.set_defaults(func=cmd_rms)

    p = sub.add_parser("stations", help="AxiSEM3D: one components figure per station, TauP arrivals marked")
    p.add_argument("--axisem3d", required=True)
    p.add_argument("--stations", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--taup", help="model for arrivals (.bm works directly)")
    p.add_argument("--phases", nargs="+", default=["P", "PP", "PcP", "S", "SS", "ScS"])
    p.add_argument("--lowpass", type=float)
    p.add_argument("--bandpass", type=float, nargs=2)
    p.add_argument("--tmax", type=float)
    p.add_argument("--only", nargs="+", help="only these NET.STA")
    p.add_argument("-o", "--outdir", default="station_figures")
    p.set_defaults(func=cmd_stations)

    p = sub.add_parser("tt", help="travel-time curves (Panning's plot)")
    p.add_argument("model")
    p.add_argument("-o", "--output", default="tt.pdf")
    p.add_argument("--phases", nargs="+", default=["P", "S"])
    p.add_argument("--depth", type=float, default=0.0)
    p.add_argument("--dmin", type=float, default=1.0)
    p.add_argument("--dmax", type=float, default=110.0)
    p.add_argument("--dstep", type=float, default=1.0)
    p.add_argument("--major-arc", action="store_true", help="also keep long-way-round branches")
    p.set_defaults(func=cmd_tt)

    p = sub.add_parser("ttable", help="arrival table, like `taup time`")
    p.add_argument("model")
    p.add_argument("--depth", type=float, default=0.0)
    p.add_argument("--deg", type=float, nargs="+", required=True)
    p.add_argument("--phases", nargs="+", default=["P", "S"])
    p.set_defaults(func=cmd_ttable)

    p = sub.add_parser("raypaths", help="ray paths: whole globe, wedge section or depth-distance")
    p.add_argument("model")
    p.add_argument("--depth", type=float, default=0.0)
    p.add_argument("--deg", type=float, nargs="+", required=True, help="one or more distances (a ray fan)")
    p.add_argument("--phases", nargs="+", default=["P", "S"])
    p.add_argument("--view", choices=["globe", "wedge", "cartesian"], default="globe")
    p.add_argument("--wedge", type=float, help="wedge angle in degrees (default: automatic)")
    p.add_argument("--max-depth", type=float, help="deepest point shown, km (wedge/cartesian)")
    p.add_argument("--cartesian", action="store_true", help="same as --view cartesian")
    p.add_argument("-o", "--output", default="ray_paths.pdf")
    p.set_defaults(func=cmd_raypaths)

    for name, hlp in [("deck-fix", "deck model -> Mineos fixed format"),
                      ("deck2bm", "deck model -> AxiSEM .bm"),
                      ("deck2nd", "deck model -> TauP .nd")]:
        p = sub.add_parser(name, help=hlp)
        p.add_argument("input")
        p.add_argument("output")
        p.set_defaults(func=cmd_convert)

    p = sub.add_parser("bm2nd", help=".bm -> TauP .nd")
    p.add_argument("input")
    p.add_argument("output")
    p.set_defaults(func=cmd_bm2nd)

    p = sub.add_parser("qtop", help="Q_kappa and Q_mu vs depth, one or more .bm models")
    p.add_argument("bm", nargs="+", help="one or more .bm files to compare")
    p.add_argument("--labels", nargs="+", help="legend names, one per model (default: file names)")
    p.add_argument("--depth-m", type=float, default=1000.0)
    p.add_argument("--body", default="Titan")
    p.add_argument("--radius", action="store_true", help="radius on the y axis (original) instead of depth")
    p.add_argument("-o", "--output", default="q_top.pdf")
    p.set_defaults(func=cmd_qtop)

    p = sub.add_parser("velocity", help="Vp and Vs (sound speed in fluids) vs depth, one or more .bm models")
    p.add_argument("bm", nargs="+", help="one or more .bm files to compare")
    p.add_argument("--labels", nargs="+", help="legend names, one per model (default: file names)")
    p.add_argument("--depth-m", type=float, help="only the top N metres (default: whole model)")
    p.add_argument("--body", default="Titan")
    p.add_argument("--no-markers", action="store_true", help="lines only (for dense models)")
    p.add_argument("--no-shade", action="store_true", help="don't shade fluid layers")
    p.add_argument("-o", "--output", default="vpvs_soundspeeds.pdf")
    p.set_defaults(func=cmd_velocity)

    p = sub.add_parser("app", help="open the desktop app")
    p.set_defaults(func=cmd_app)

    p = sub.add_parser("gui", help="open the point-and-click interface in your browser")
    p.add_argument("--port", type=int, default=8501)
    p.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    p.set_defaults(func=cmd_gui)

    a = ap.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main()
