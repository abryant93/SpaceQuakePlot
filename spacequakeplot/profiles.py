"""
Model profile plots in the format of R_vs_Qseismic.py:
plot_q_top (Q_kappa, Q_mu) and plot_velocity_profile (Vp, Vs / sound speed).
"""
import numpy as np
import matplotlib.pyplot as plt

from .models import read_bm
from .style import Q_FIGSIZE, save_pdf


def _as_list(x):
    return [x] if isinstance(x, str) else list(x)


def _labels_for(files, labels):
    if labels is not None:
        if len(labels) != len(files):
            raise ValueError("give one label per model file")
        return list(labels)
    import os
    return [os.path.splitext(os.path.basename(f))[0] for f in files]


def _span_text(depth_m):
    if depth_m is None:
        return "Whole Model"
    return "Top " + (f"{depth_m/1000:g} km" if depth_m >= 1000 else f"{depth_m:g} m")


def plot_q_top(bm_files, depth_m=1000.0, outfile=None, body="Titan", title=None,
               y_axis="depth", labels=None):
    """Q_kappa and Q_mu for the top `depth_m` metres of one or more .bm files.

    One model: the R_vs_Qseismic.py format -- figsize (7, 9), semilog x,
    Q_kappa blue 'o-', Q_mu red 's--', line width 2, dotted grid, legend 'best'.

    Several models: each model gets one of matplotlib's default colours;
    Q_kappa is solid with 'o' markers and Q_mu dashed with 's' markers, so
    line style still tells you which Q it is.

    bm_files  a path or a list of paths
    labels    names for the legend (default: file names without extension)
    y_axis    'depth' (default, km, increasing downward) or 'radius' (km,
              as in the original script)
    """
    files = _as_list(bm_files)
    names = _labels_for(files, labels)
    single = len(files) == 1
    cycle = plt.rcParams["axes.prop_cycle"].by_key()["color"]

    fig = plt.figure(figsize=Q_FIGSIZE)
    ylim = None
    for k, (f, name) in enumerate(zip(files, names)):
        _, d = read_bm(f)
        r = d["radius"]
        r_max = r.max()
        keep = r >= r_max - depth_m
        if y_axis == "radius":
            y = r[keep] / 1000.0
            lim = ((r_max - depth_m) / 1000.0, (r_max / 1000.0) + 0.05)
        else:
            y = (r_max - r[keep]) / 1000.0
            lim = (depth_m / 1000.0, -0.05 * depth_m / 1000.0 if depth_m < 5000 else 0)
        ylim = lim if ylim is None else (min(ylim[0], lim[0]) if y_axis == "radius" else max(ylim[0], lim[0]),
                                         max(ylim[1], lim[1]) if y_axis == "radius" else min(ylim[1], lim[1]))
        if single:
            plt.semilogx(d["qka"][keep], y, "o-", label=r"$Q_{\kappa}$ (Bulk)", color="blue", lw=2)
            plt.semilogx(d["qmu"][keep], y, "s--", label=r"$Q_{\mu}$ (Shear)", color="red", lw=2)
        else:
            c = cycle[k % len(cycle)]
            plt.semilogx(d["qka"][keep], y, "o-", label=name + r" $Q_{\kappa}$", color=c, lw=2)
            plt.semilogx(d["qmu"][keep], y, "s--", label=name + r" $Q_{\mu}$", color=c, lw=2)
    plt.ylim(*ylim)
    plt.xlabel(r"Seismic Quality Factor ($Q_{seismic}$)", fontsize=12)
    plt.ylabel(r"Radius $R$ (km)" if y_axis == "radius" else "Depth (km)", fontsize=12)
    if title is None:
        title = f"{body} Seismic $Q$: {_span_text(depth_m)}"
    plt.title(title, fontsize=13)
    plt.grid(True, which="both", linestyle=":", alpha=0.6)
    plt.legend(loc="best")
    plt.tight_layout()
    path = save_pdf(fig, outfile) if outfile else None
    return fig, path


def plot_velocity_profile(bm_files, depth_m=None, outfile=None, body="Titan", title=None,
                          markers=True, shade_fluid=True, labels=None):
    """Vp and Vs (km/s) against depth (km) from one or more .bm files.

    One model: the qtop format -- figsize (7, 9), Vp blue 'o-', Vs red 's--',
    line width 2, dotted grid, legend 'best'.
    Several models: each model gets one of matplotlib's default colours;
    Vp solid ('o'), Vs dashed ('s').

    depth_m      plot only the top depth_m metres (None = whole model)
    markers      a marker at every model point; turn off for dense models
    shade_fluid  shade layers with Vs = 0 (oceans, fluid cores) in light grey;
                 there Vp is the sound speed. With several models, the shading
                 is drawn as a thin bar per model along the right edge, in the
                 model's colour, so overlapping layers stay readable.
    labels       names for the legend (default: file names without extension)
    """
    files = _as_list(bm_files)
    names = _labels_for(files, labels)
    single = len(files) == 1
    cycle = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    mk_p, mk_s = ("o-", "s--") if markers else ("-", "--")

    fig = plt.figure(figsize=Q_FIGSIZE)
    ax = plt.gca()
    zmax = 0.0
    fluid_spans = []
    for k, (f, name) in enumerate(zip(files, names)):
        _, d = read_bm(f)
        r = d["radius"]
        depth_km = (r.max() - r) / 1000.0
        keep = np.ones_like(depth_km, bool) if depth_m is None else depth_km <= depth_m / 1000.0
        z, vp, vs = depth_km[keep], d["vp"][keep] / 1000.0, d["vs"][keep] / 1000.0
        zmax = max(zmax, z.max())
        c = "blue" if single else cycle[k % len(cycle)]
        c_s = "red" if single else c
        lab_p = r"$V_P$" if single else name + r" $V_P$"
        lab_s = r"$V_S$" if single else name + r" $V_S$"
        plt.plot(vp, z, mk_p, label=lab_p, color=c, lw=2)
        plt.plot(vs, z, mk_s, label=lab_s, color=c_s, lw=2)
        # fluid layers (Vs = 0) as (top, bottom) depth pairs
        fluid = vs == 0
        i = 0
        while i < len(z):
            if fluid[i]:
                j = i
                while j + 1 < len(z) and fluid[j + 1]:
                    j += 1
                fluid_spans.append((k, z[i], z[j], c))
                i = j + 1
            else:
                i += 1
    if shade_fluid and fluid_spans:
        if single:
            for n, (_, top, bot, _) in enumerate(fluid_spans):
                ax.axhspan(top, bot, color="0.85", zorder=0,
                           label=r"fluid ($V_S$ = 0; $V_P$ = sound speed)" if n == 0 else None)
        else:
            from matplotlib.transforms import blended_transform_factory
            tr = blended_transform_factory(ax.transAxes, ax.transData)
            width = 0.02
            for n, (k, top, bot, c) in enumerate(fluid_spans):
                x0 = 1 - width * (k + 1)
                ax.fill_between([x0, x0 + width], top, bot, color=c, alpha=0.35,
                                transform=tr, zorder=0, lw=0)
            ax.text(0.99, 0.01, r"bars at right: fluid layers ($V_S$ = 0)", transform=ax.transAxes,
                    ha="right", va="bottom", fontsize=8)
    plt.ylim(zmax if depth_m is None else depth_m / 1000.0, 0)
    plt.xlabel("Seismic Velocity (km/s)", fontsize=12)
    plt.ylabel("Depth (km)", fontsize=12)
    if title is None:
        title = f"{body} Seismic Velocities: {_span_text(depth_m)}"
    plt.title(title, fontsize=13)
    plt.grid(True, which="both", linestyle=":", alpha=0.6)
    plt.legend(loc="best")
    plt.tight_layout()
    path = save_pdf(fig, outfile) if outfile else None
    return fig, path
