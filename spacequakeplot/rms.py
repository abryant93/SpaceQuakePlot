"""
RMS amplitude analysis from the Rayleigh/RMS notebook, plus its single-trace
plots, in the notebook's format.
"""
import numpy as np
import matplotlib.pyplot as plt

from .style import (COMPONENTS_FIGSIZE, RMS_FIGSIZE, RMS_XLABEL, RMS_XLIM,
                    TRACE_FIGSIZE, save_pdf)

_KIND_ORDER = {"displacement": 0, "velocity": 1, "acceleration": 2}


def rms(st, kind="velocity", window=None):
    """RMS of each trace: sqrt(mean(x**2)).

    kind     'displacement', 'velocity' or 'acceleration'. Velocity and
             acceleration use ObsPy's differentiate(method='gradient') once or
             twice, as in the notebook -- but on a copy, so the Stream you pass
             in is never changed.
    window   optional (t_start, t_end) in seconds from the trace start, e.g. to
             use only the body waves before the Rayleigh pulse.

    Why the copy matters: tr.differentiate() works in place. In the notebook,
    running the RMS cell twice differentiated the same traces twice, giving
    acceleration while the label said velocity.
    """
    n = _KIND_ORDER[kind]
    out = []
    for tr in st:
        tr = tr.copy()
        for _ in range(n):
            tr.differentiate(method="gradient")
        x = tr.data
        if window is not None:
            t = tr.times()
            x = x[(t >= window[0]) & (t <= window[1])]
        out.append(np.sqrt(np.mean(np.asarray(x, dtype=float) ** 2)))
    return np.array(out)


def normalise(values, reference):
    """values / reference, element by element (the notebook's np.divide)."""
    return np.divide(values, reference)


def plot_rms(curves, title="", ylabel="RMS of velocity ", outfile=None,
             distances=None, xlim=RMS_XLIM, xlabel=RMS_XLABEL):
    """The notebook's RMS figure: figsize (14, 10), one axis, legend.

    curves     {label: array} or {label: (array, dict of plot kwargs)}.
               Use kwargs for the notebook's conventions, e.g.
               {'linestyle': '--', 'c': 'orange'} for radial curves or
               {'marker': '*'} for vertical ones.
    distances  x values; default is the trace index (as in the notebook).
    Returns (fig, path or None).
    """
    fig = plt.figure(figsize=RMS_FIGSIZE)
    plt.subplots_adjust(hspace=1)
    ax = fig.add_subplot(1, 1, 1)
    for label, val in curves.items():
        y, kw = (val if isinstance(val, tuple) else (val, {}))
        if distances is None:
            ax.plot(y, label=label, **kw)
        else:
            ax.plot(distances, y, label=label, **kw)
    if xlim is not None:
        ax.set_xlim(list(xlim))
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.set_xlabel(xlabel)
    ax.legend()
    path = save_pdf(fig, outfile) if outfile else None
    return fig, path


def rms_comparison(runs, reference, kind="velocity", window=None, title="",
                   outfile=None, styles=None, xlim=RMS_XLIM, distances=None):
    """RMS of several runs, each divided by a reference run, in one figure.

    runs       {label: Stream}; reference is one of the labels.
    styles     optional {label: dict of plot kwargs}.
    Labels in the plot read '<label> / <reference>' as in the notebook.
    Returns (fig, path, {label: normalised array}).
    """
    ref = rms(runs[reference], kind, window)
    curves, values = {}, {}
    for label, st in runs.items():
        v = normalise(rms(st, kind, window), ref)
        values[label] = v
        curves[f"{label} / {reference}"] = (v, (styles or {}).get(label, {}))
    ylabel = {"displacement": "RMS of displacement ", "velocity": "RMS of velocity ",
              "acceleration": "RMS of acceleration"}[kind]
    fig, path = plot_rms(curves, title=title, ylabel=ylabel, outfile=outfile,
                         xlim=xlim, distances=distances)
    return fig, path, values


def plot_trace(tr, outfile=None, xlim=(0, 2000), label="", ylabel="Displacement",
               title=""):
    """One long trace: figsize (30, 5), black, linewidth 2 (notebook format)."""
    fig = plt.figure(figsize=TRACE_FIGSIZE)
    ax = fig.add_subplot(1, 1, 1)
    ax.plot(tr.times("timestamp") - tr.stats.starttime.timestamp, tr.data, "black",
            label=label, linewidth=2)
    if xlim is not None:
        ax.set_xlim(list(xlim))
    plt.title(title)
    plt.ylabel(ylabel)
    path = save_pdf(fig, outfile) if outfile else None
    return fig, path


def plot_components(radial=None, vertical=None, transverse=None, outfile=None,
                    xlim=(0, 3550), ylabel="Displacement Amplitudes (m)",
                    xlabel="Time (seconds)", title=None, arrivals=None):
    """Stacked components (notebook format): figsize (20, 10), one row per
    component given, radial 'b-', vertical 'g-', transverse 'm-', legend in
    each, y label on the middle row.

    arrivals   optional {phase: time_s}; drawn as vertical lines in default
               colours on every panel, with a legend on the top panel.
    """
    fig = plt.figure(figsize=COMPONENTS_FIGSIZE)
    panels = [(tr, style, lab) for tr, style, lab in
              zip((radial, vertical, transverse), ("b-", "g-", "m-"),
                  ("radial", "vertical", "transverse")) if tr is not None]
    # the notebook always made three rows; here a missing component is left out
    axs = [fig.add_subplot(len(panels), 1, i + 1) for i in range(len(panels))]
    cycle = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    for ax, (tr, style, lab) in zip(axs, panels):
        t0 = getattr(tr.stats, "t_origin_offset", 0.0)
        ax.plot(tr.times() + t0, tr.data, style, label=lab)
        if xlim is not None:
            ax.set_xlim(list(xlim))
        if arrivals:
            for k, (ph, t) in enumerate(arrivals.items()):
                ax.axvline(t, color=cycle[k % len(cycle)], linestyle="--",
                           label=ph if ax is axs[0] else None)
        ax.legend()
    axs[len(axs) // 2].set_ylabel(ylabel, size=12)
    axs[-1].set_xlabel(xlabel)
    if title:
        axs[0].set_title(title)
    path = save_pdf(fig, outfile) if outfile else None
    return fig, path


_STYLES = {"radial": "b-", "vertical": "g-", "transverse": "m-"}
_GUESS = {"U1": "radial", "U3": "vertical", "U2": "transverse", "R": "radial", "Z": "vertical",
          "T": "transverse", "E": "radial", "N": "transverse"}


def plot_channels(traces, outfile=None, xlim=None, ylabel="Displacement Amplitudes (m)",
                  xlabel="Time (seconds)", title=None, arrivals=None):
    """Stacked panels for any set of channels, in the notebook component format.

    traces   {label: Trace}, e.g. {"U1": tr1, "U3": tr3} or {"BHZ": tr}.
    Known component names get the notebook colours (radial 'b-', vertical 'g-',
    transverse 'm-'); others use matplotlib's default colours. Figure (20, 10)
    for up to three panels, taller for more.
    """
    labels = list(traces)
    n = len(labels)
    fig = plt.figure(figsize=(COMPONENTS_FIGSIZE[0], max(COMPONENTS_FIGSIZE[1], 3.3 * n)))
    cycle = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    axs = [fig.add_subplot(n, 1, i + 1) for i in range(n)]
    for k, (ax, lab) in enumerate(zip(axs, labels)):
        tr = traces[lab]
        comp = _GUESS.get(lab, _GUESS.get(lab[-1:].upper(), None))
        style = _STYLES.get(comp)
        t0 = getattr(tr.stats, "t_origin_offset", 0.0)
        if style:
            ax.plot(tr.times() + t0, tr.data, style, label=lab)
        else:
            ax.plot(tr.times() + t0, tr.data, color=cycle[k % len(cycle)], label=lab)
        if xlim is not None:
            ax.set_xlim(list(xlim))
        if arrivals:
            for j, (ph, t) in enumerate(arrivals.items()):
                ax.axvline(t, color=cycle[j % len(cycle)], linestyle="--", label=ph if ax is axs[0] else None)
        ax.legend()
    axs[n // 2].set_ylabel(ylabel, size=12)
    axs[-1].set_xlabel(xlabel)
    if title:
        axs[0].set_title(title)
    path = save_pdf(fig, outfile) if outfile else None
    return fig, path
