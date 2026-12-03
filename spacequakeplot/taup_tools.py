"""
TauP through ObsPy -- no Java TauP or GMT needed.

* load_model:          .npz / .nd / .tvel / .bm -> TauPyModel (builds and caches the .npz)
* travel_time_table:   the same information as `taup time -mod ... -h ... -deg ... -ph ...`
* plot_travel_times:   Mark Panning's travel-time plot (P red circles, S blue circles)
* plot_ray_paths:      replacement for `taup path ... --gmt`, drawn with matplotlib
"""
import os

import numpy as np
import matplotlib.pyplot as plt
from obspy.taup import TauPyModel
from obspy.taup.taup_create import build_taup_model

from .models import bm_to_nd
from .style import TT_MARKERS, save_pdf


def load_model(model_file, cache_dir=None, rebuild=False):
    """Return a TauPyModel for a model file.

    .npz is loaded directly. .nd and .tvel are built with taup_create.
    .bm is first converted to .nd (see models.bm_to_nd). The built .npz is
    kept in cache_dir (default: next to the model file) and reused next time.
    """
    base, ext = os.path.splitext(os.path.basename(model_file))
    ext = ext.lower()
    if ext == ".npz":
        return TauPyModel(model=os.path.abspath(model_file))
    cache_dir = cache_dir or os.path.dirname(os.path.abspath(model_file))
    os.makedirs(cache_dir, exist_ok=True)
    npz = os.path.join(cache_dir, base + ".npz")
    if os.path.exists(npz) and not rebuild:
        return TauPyModel(model=npz)
    src = model_file
    if ext == ".bm":
        src = os.path.join(cache_dir, base + ".nd")
        _, _, labels = bm_to_nd(model_file, src)
        print(f"{base}: " + ", ".join(f"{k} at {v:.1f} km" for k, v in labels.items()))
    elif ext not in (".nd", ".tvel"):
        raise ValueError(f"don't know how to build a TauP model from {ext}")
    build_taup_model(src, output_folder=cache_dir, verbose=False)
    return TauPyModel(model=npz)


def _model(model):
    return model if isinstance(model, TauPyModel) else load_model(model)


def travel_time_table(model, depth_km, distance_deg, phases, print_table=True):
    """Arrivals for one source depth and distance, like `taup time`.

    Returns a list of dicts (phase, time_s, ray_param_s_deg, takeoff_deg,
    incident_deg, purist_distance_deg). purist_distance shows rays that went
    the long way round (e.g. 340 instead of 20).
    """
    arr = _model(model).get_travel_times(source_depth_in_km=depth_km,
                                         distance_in_degree=distance_deg, phase_list=phases)
    rows = [dict(phase=a.name, time_s=a.time, ray_param_s_deg=a.ray_param_sec_degree,
                 takeoff_deg=a.takeoff_angle, incident_deg=a.incident_angle,
                 purist_distance_deg=a.purist_distance) for a in arr]
    if print_table:
        print(f"Distance {distance_deg} deg, source depth {depth_km} km")
        print(f"{'Phase':<12}{'Time (s)':>10}{'p (s/deg)':>11}{'Takeoff':>9}{'Incident':>10}{'Purist dist':>13}")
        for r in rows:
            print(f"{r['phase']:<12}{r['time_s']:>10.2f}{r['ray_param_s_deg']:>11.3f}"
                  f"{r['takeoff_deg']:>9.2f}{r['incident_deg']:>10.2f}{r['purist_distance_deg']:>13.2f}")
    return rows


def travel_time_curves(model, depth_km, phases, distances=np.arange(1.0, 111.0, 1.0),
                       minor_arc_only=True):
    """{phase: (distances, times)} for every branch found at each distance.

    minor_arc_only drops arrivals that travel the long way round (purist
    distance 360 - D, 360 + D, ...), which otherwise show up as stray curves.
    """
    m = _model(model)
    out = {p: ([], []) for p in phases}
    for dist in distances:
        try:
            arr = m.get_travel_times(source_depth_in_km=depth_km, distance_in_degree=dist,
                                     phase_list=phases)
        except Exception:      # as in the original: skip distances where TauP fails
            continue
        for a in arr:
            if minor_arc_only and abs(a.purist_distance - dist) > 0.05:
                continue
            out[a.name][0].append(dist)
            out[a.name][1].append(a.time)
    return out


def plot_travel_times(model, outfile="tt.pdf", phases=("P", "S"), depth_km=0.0,
                      distances=np.arange(1.0, 111.0, 1.0), minor_arc_only=True):
    """Mark Panning's travel-time plot: distance on x, time on y, P 'or', S 'ob'.

    Extra phases are drawn as circles in default colours other than blue and red.
    Returns (fig, path).
    """
    curves = travel_time_curves(model, depth_km, list(phases), distances, minor_arc_only)
    fig = plt.figure()
    extra = any(p not in TT_MARKERS for p in phases)   # original: P and S only, no legend
    # extra phases: default colours, skipping blue (C0) and red (C3) so they
    # can't be mistaken for P ('or') and S ('ob')
    cycle = [c for i, c in enumerate(plt.rcParams["axes.prop_cycle"].by_key()["color"]) if i not in (0, 3)]
    k = 0
    for p in phases:
        d, t = curves[p]
        if not d:
            continue
        if p in TT_MARKERS:
            plt.plot(d, t, TT_MARKERS[p], label=p)
        else:
            plt.plot(d, t, "o", color=cycle[k % len(cycle)], label=p)
            k += 1
    if extra:
        plt.legend()
    return fig, save_pdf(fig, outfile)


def plot_ray_paths(model, depth_km, distance_deg, phases, outfile="ray_paths.pdf",
                   plot_type="spherical", legend=True, minor_arc_only=True):
    """Draw ray paths (the readable version of `taup path ... --gmt`).

    plot_type='spherical' draws the whole body; 'cartesian' plots depth vs
    distance. Returns (fig, path).
    """
    arr = _model(model).get_ray_paths(source_depth_in_km=depth_km,
                                      distance_in_degree=distance_deg, phase_list=phases)
    if minor_arc_only:
        for a in list(arr):
            if abs(a.purist_distance - distance_deg) > 0.05:
                arr.remove(a)
    if len(arr) == 0:
        raise ValueError(f"no rays for {phases} at {distance_deg} deg")
    ax = arr.plot_rays(plot_type=plot_type, legend=legend, show=False)
    fig = ax.figure
    return fig, save_pdf(fig, outfile)


def _discontinuities(model):
    """Depths (km) of the model's discontinuities, without the surface and centre."""
    vm = model.model.s_mod.v_mod
    R = vm.radius_of_planet
    return R, [d for d in vm.get_discontinuity_depths() if 0 < d < R]


def plot_ray_view(model, depth_km, distances, phases, view="globe", outfile=None,
                  wedge_deg=None, max_depth_km=None, minor_arc_only=True, title=None,
                  show_discontinuities=True):
    """Ray paths for one or more distances in a chosen view.

    view   'globe'     : the whole body, polar plot (source at the top)
           'wedge'     : a pie-slice section from 0 to `wedge_deg` degrees
                         (default: largest distance + 10%), down to
                         `max_depth_km` (default: the centre)
           'cartesian' : depth (down) against distance (degrees)
    distances  one value or a list (a ray fan)
    Colour = phase (matplotlib's default colours); discontinuities from the
    model are drawn as thin grey circles/lines. Returns (fig, path or None).
    """
    m = _model(model)
    R, discs = _discontinuities(m)
    distances = [distances] if np.isscalar(distances) else list(distances)
    cycle = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    color = {p: cycle[i % len(cycle)] for i, p in enumerate(phases)}
    polar = view in ("globe", "wedge")
    if polar:
        fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(polar=True))
        ax.set_theta_zero_location("N")
        ax.set_theta_direction(-1)
    else:
        fig, ax = plt.subplots(figsize=(12, 6))
    drawn = set()
    for dist in distances:
        try:     # resample=True adds points along each ray so curves are smooth
            arr = m.get_ray_paths(source_depth_in_km=depth_km, distance_in_degree=dist,
                                  phase_list=phases, resample=True)
        except TypeError:   # older ObsPy
            arr = m.get_ray_paths(source_depth_in_km=depth_km, distance_in_degree=dist, phase_list=phases)
        for a in arr:
            if minor_arc_only and abs(a.purist_distance - dist) > 0.05:
                continue
            x = a.path["dist"]                       # radians
            z = a.path["depth"]
            lab = a.name if a.name not in drawn else None
            drawn.add(a.name)
            if polar:
                # densify in angle too, so matplotlib's polar axes draw arcs, not chords
                xi = np.linspace(x[0], x[-1], max(len(x), 400)) if x[-1] > x[0] else x
                zi = np.interp(xi, x, z) if x[-1] > x[0] and np.all(np.diff(x) >= 0) else z
                xi = xi if len(zi) == len(xi) else x
                ax.plot(xi, R - zi, color=color.get(a.name, "k"), lw=1, label=lab)
            else:
                ax.plot(np.degrees(x), z, color=color.get(a.name, "k"), lw=1, label=lab)
        # receiver
        if polar:
            ax.plot(np.radians(dist), R, "v", color="k", ms=9, clip_on=False, zorder=5)
        else:
            ax.plot(dist, 0, "v", color="k", ms=9, clip_on=False, zorder=5)
    # source
    if polar:
        ax.plot(0, R - depth_km, "*", color="k", ms=14, clip_on=False, zorder=6)
        th = np.linspace(0, 2 * np.pi, 721)
        if show_discontinuities:
            for d in discs:
                ax.plot(th, np.full_like(th, R - d), color="0.6", lw=0.6, zorder=0)
        ax.plot(th, np.full_like(th, R), color="k", lw=1, zorder=0)
        ax.set_ylim(0 if not max_depth_km else R - max_depth_km, R * 1.0)
        ax.set_yticks([])
        if view == "wedge":
            ax.set_thetamin(0)
            ax.set_thetamax(wedge_deg or min(360.0, max(distances) * 1.1 + 2))
            if max_depth_km:
                ax.set_rorigin(-(R - max_depth_km) * 0.0)
        ax.grid(False)
    else:
        ax.plot(0, depth_km, "*", color="k", ms=14, clip_on=False, zorder=6)
        if show_discontinuities:
            for d in discs:
                ax.axhline(d, color="0.6", lw=0.6, zorder=0)
        ax.set_ylim(max_depth_km or R, 0)
        ax.set_xlim(0, max(distances) * 1.05 + 1)
        ax.set_xlabel("Distance (degrees)")
        ax.set_ylabel("Depth (km)")
    if polar:
        ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1.0), frameon=False)
    else:
        ax.legend(loc="upper right")
    if title:
        ax.set_title(title)
    path = save_pdf(fig, outfile) if outfile else None
    return fig, path
