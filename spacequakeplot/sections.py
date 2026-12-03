"""
Record sections, in the format of record_sections.py and the notebook:
ObsPy's section plot (dist_degree=True, recordlength=3600, time_down=True,
linewidth 0.5, grid 0.25, dpi 200), y limits (3500, 0) then inverted so time
0 is at the bottom, x from 0 to 180 degrees, title on top.

Also: muting the Rayleigh pulse, the notebook's moving-window damping, and
optional TauP curves on top of the section.
"""
import numpy as np
import matplotlib.pyplot as plt
from obspy import UTCDateTime

from .style import (SECTION_DPI, SECTION_EV_COORD, SECTION_KW, SECTION_TMAX,
                    SECTION_XLIM, save_pdf)


def record_section(st, title=None, outfile=None, ev_coord=SECTION_EV_COORD,
                   recordlength=SECTION_KW["recordlength"], tmax=SECTION_TMAX,
                   xlim=SECTION_XLIM, ylabel="time/seconds", station_labels=False,
                   label_rotation=0, reftime=None, taup=None, fig=None, **section_kw):
    """Plot a record section and (optionally) save it as PDF.

    st            ObsPy Stream with tr.stats.coordinates on every trace
                  (io.assign_equator_distances or io.read_axisem3d set them).
    ev_coord      (lat, lon) of the source, as passed to ObsPy. The original
                  scripts passed (0.5, 0); see the README note on this.
    tmax, xlim    plt.ylim(tmax, 0) then invert, plt.xlim(*xlim). None skips.
    station_labels  write each station name along the top at its distance
                  (notebook option; label_rotation=90 helps when they crowd).
    reftime       time zero; defaults to the earliest trace start.
    taup          optional dict: model, phases, depth_km[, distances] ->
                  travel-time curves drawn on top in default colours.
    section_kw    anything else for obspy's section plot (scale, norm_method...).
    Returns (fig, path or None).
    """
    kw = dict(SECTION_KW)
    kw["recordlength"] = recordlength
    kw.update(section_kw)
    if reftime is not None:
        kw["reftime"] = reftime
    fig = fig or plt.figure()
    st.plot(type="section", ev_coord=ev_coord, show=False, fig=fig, **kw)
    ax = fig.axes[0]
    if station_labels:
        from matplotlib.transforms import blended_transform_factory
        transform = blended_transform_factory(ax.transData, ax.transAxes)
        for tr in st:
            ax.text(tr.stats.distance, 1.0, tr.stats.station, rotation=label_rotation,
                    va="bottom", ha="center", transform=transform, zorder=10)
    if taup is not None:
        add_taup_curves(ax, **taup)
    fig.set_dpi(SECTION_DPI)
    if title is not None:
        ax.set_title(title, pad=40 if station_labels else None)
    if ylabel:
        ax.set_ylabel(ylabel)
    if tmax is not None:
        ax.set_ylim(tmax, 0)
    if xlim is not None:
        ax.set_xlim(*xlim)
    ax.invert_yaxis()
    path = save_pdf(fig, outfile) if outfile else None
    return fig, path


def record_section_overlay(streams, title=None, outfile=None, ev_coord=SECTION_EV_COORD,
                           recordlength=SECTION_KW["recordlength"], tmax=SECTION_TMAX,
                           xlim=SECTION_XLIM, ylabel="time/seconds", station_labels=False,
                           label_rotation=0, reftime=None, colors=None, **section_kw):
    """Record section with several runs drawn on the same axes.

    streams  {label: Stream}. One run -> black traces, exactly like
             record_section; several -> one default colour per run plus a legend.
    Other arguments as in record_section. Returns (fig, path or None).
    """
    from matplotlib.lines import Line2D
    kw = dict(SECTION_KW)
    kw["recordlength"] = recordlength
    kw.update(section_kw)
    if reftime is not None:
        kw["reftime"] = reftime
    cycle = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    labels = list(streams)
    if colors is None:
        colors = ["black"] if len(labels) == 1 else [cycle[i % len(cycle)] for i in range(len(labels))]
    fig = plt.figure()
    for lab, c in zip(labels, colors):
        streams[lab].plot(type="section", ev_coord=ev_coord, show=False, fig=fig, color=c, **kw)
    ax = fig.axes[0]
    if station_labels:
        from matplotlib.transforms import blended_transform_factory
        transform = blended_transform_factory(ax.transData, ax.transAxes)
        seen = set()
        for tr in streams[labels[0]]:
            if tr.stats.station in seen:
                continue
            seen.add(tr.stats.station)
            ax.text(tr.stats.distance, 1.0, tr.stats.station, rotation=label_rotation,
                    va="bottom", ha="center", transform=transform, zorder=10)
    if len(labels) > 1:
        handles = [Line2D([], [], color=c, lw=1.5, label=l) for l, c in zip(labels, colors)]
        ax.add_artist(ax.legend(handles=handles, loc="upper left", fontsize=8))
    fig.set_dpi(SECTION_DPI)
    if title:
        ax.set_title(title, pad=40 if station_labels else None)
    if ylabel:
        ax.set_ylabel(ylabel)
    if tmax is not None:
        ax.set_ylim(tmax, 0)
    if xlim is not None:
        ax.set_xlim(*xlim)
    ax.invert_yaxis()
    path = save_pdf(fig, outfile) if outfile else None
    return fig, path


def add_taup_curves(ax, model, phases, depth_km=0.0, distances=None, **plot_kw):
    """Draw TauP travel-time curves on a record section (x = degrees, y = s)."""
    from .taup_tools import travel_time_curves
    if distances is None:
        lo, hi = ax.get_xlim()
        distances = np.arange(max(lo, 0.5), min(hi, 180.0) + 0.01, 0.5)
    curves = travel_time_curves(model, depth_km, list(phases), distances)
    # matplotlib's default colours, in order (C0, C1, ...); the section plot
    # itself uses up part of the colour cycle, so name them explicitly
    cycle = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    for k, p in enumerate(phases):
        d, t = curves[p]
        if d:
            kw = dict(color=cycle[k % len(cycle)])
            kw.update(plot_kw)
            ax.plot(d, t, ".", ms=2, label=p, **kw)
    ax.legend(loc="upper right", markerscale=5)


def rayleigh_arrival(distance_deg, radius_km, v_s, rayleigh_ratio=0.9194):
    """Rayleigh arrival time (s) at distance_deg on a sphere of radius_km.

    v_R = rayleigh_ratio * v_s, as in the notebook (0.9194 * v_S).
    """
    km_per_deg = np.pi * radius_km / 180.0
    return distance_deg * km_per_deg / (rayleigh_ratio * v_s)


def mute_rayleigh(st, radius_km, v_s, before_s=10.0, width_samples=150,
                  rayleigh_ratio=0.9194, factor=0.0, copy=True):
    """Zero (or scale by `factor`) a window around the predicted Rayleigh pulse.

    Window start = predicted arrival - before_s; length = width_samples, as in
    the notebook's `tr.data[start:end] = 0.0`. Uses each trace's own distance
    and sample interval.

    Differences from the notebook, on purpose:
    * The notebook used the loop counter n (starting at 1) for the distance
      but nums[n-1] for the plot position, so the mute was placed one degree
      further out than the trace. Here both use tr.stats.distance.
    * The notebook used 3600/len(data) as the sample interval; this uses
      tr.stats.delta (the true one).
    The notebook's values: Titan radius 2574.7 km, v_s = 2 km/s, before_s 10-13,
    width 70 / 150 / 206 samples.
    """
    out = st.copy() if copy else st
    for tr in out:
        t_r = rayleigh_arrival(tr.stats.distance, radius_km, v_s, rayleigh_ratio)
        t0 = getattr(tr.stats, "t_origin_offset", 0.0)
        start = int(round((t_r - before_s - t0) / tr.stats.delta))
        start = max(start, 0)
        end = min(start + int(width_samples), tr.stats.npts)
        if start < tr.stats.npts:
            tr.data = tr.data.astype(float)
            tr.data[start:end] *= factor
    return out


def damp_moving_window(st, start=20, end=200, start_step=10, end_step=10,
                       factor=0.01, copy=True):
    """The notebook's 'flatten the Rayleigh pulse' method.

    Trace 0 has samples start:end multiplied by `factor`; for each following
    trace the window moves by start_step (start) and end_step (end) samples.
    Notebook settings: (20, 200, 10, 10) for pure-ice vertical,
    (20, 120, 20, 80) for the clathrate runs.
    """
    out = st.copy() if copy else st
    for tr in out:
        tr.data = tr.data.astype(float)
        tr.data[start:end] = tr.data[start:end] * factor
        start += start_step
        end += end_step
    return out


def lowpass(st, freq, corners=4, zerophase=True, copy=True):
    """Butterworth lowpass (ObsPy), zero-phase by default."""
    out = st.copy() if copy else st
    out.filter("lowpass", freq=freq, corners=corners, zerophase=zerophase)
    return out


def bandpass(st, freqmin, freqmax, corners=4, zerophase=True, copy=True):
    """Butterworth bandpass (ObsPy), as in the commented-out line of the scripts."""
    out = st.copy() if copy else st
    out.filter("bandpass", freqmin=freqmin, freqmax=freqmax, corners=corners, zerophase=zerophase)
    return out


def highpass(st, freq, corners=4, zerophase=True, copy=True):
    """Butterworth highpass (ObsPy), zero-phase by default."""
    out = st.copy() if copy else st
    out.filter("highpass", freq=freq, corners=corners, zerophase=zerophase)
    return out


def apply_filter(st, kind, fmin=None, fmax=None, corners=4, zerophase=True):
    """kind: 'none', 'lowpass' (fmax), 'highpass' (fmin) or 'bandpass' (fmin, fmax)."""
    kind = (kind or "none").lower()
    if kind == "lowpass":
        return lowpass(st, fmax, corners, zerophase)
    if kind == "highpass":
        return highpass(st, fmin, corners, zerophase)
    if kind == "bandpass":
        return bandpass(st, fmin, fmax, corners, zerophase)
    return st


def axisem3d_reftime():
    """Time zero for streams from io.read_axisem3d (the event origin)."""
    return UTCDateTime(0)
