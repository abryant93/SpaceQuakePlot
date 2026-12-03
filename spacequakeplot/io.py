"""
Reading waveforms into ObsPy Streams.

Two sources are supported:

* SAC files, one per station, with stations placed along the equator at
  1-degree steps (the convention in record_sections.py and the notebook).
* AxiSEM3D station output (axisem3d_synthetics.nc.rank*), with real station
  coordinates from the station file and the source from inparam.source.yaml.
"""
import glob
import os
import re

import numpy as np
from obspy import Stream, Trace, UTCDateTime, read
from obspy.core import AttribDict
from obspy.geodetics import locations2degrees


def natural_sort(paths):
    """Sort so that 'sta2' comes before 'sta10' (plain sort puts 10 first)."""
    def key(s):
        return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]
    return sorted(paths, key=key)


def read_sac_glob(pattern, natural=True):
    """Read every SAC file matching `pattern` into one Stream, in sorted order.

    natural=True sorts numbers by value. The original scripts used plain
    .sort(), which is only the same if the station numbers in the file names
    are zero-padded (001, 002, ...). Pass natural=False for the old behaviour.
    """
    files = glob.glob(pattern)
    if not files:
        raise FileNotFoundError(f"no files match {pattern}")
    files = natural_sort(files) if natural else sorted(files)
    st = Stream()
    for f in files:
        st += read(f)
    return st


def read_waveforms(pattern, natural=True):
    """Read any ObsPy-readable files (SAC, miniSEED, GSE2, ...) matching `pattern`."""
    return read_sac_glob(pattern, natural)


def assign_header_distances(st):
    """Positions from SAC headers: station stla/stlo, event evla/evlo.

    Sets tr.stats.coordinates and tr.stats.distance (degrees, sphere).
    Returns (evla, evlo) of the first trace. Raises ValueError if any trace
    lacks the headers (use assign_equator_distances instead).
    """
    ev = None
    for tr in st:
        sac = getattr(tr.stats, "sac", {})
        try:
            stla, stlo, evla, evlo = (float(sac[k]) for k in ("stla", "stlo", "evla", "evlo"))
        except (KeyError, TypeError):
            raise ValueError(f"{tr.id}: no stla/stlo/evla/evlo in the SAC header")
        if -12345.0 in (stla, stlo, evla, evlo):          # SAC 'undefined'
            raise ValueError(f"{tr.id}: stla/stlo/evla/evlo not set in the SAC header")
        tr.stats.coordinates = AttribDict({"latitude": stla, "longitude": stlo})
        tr.stats.distance = locations2degrees(evla, evlo, stla, stlo)
        ev = ev or (evla, evlo)
    return ev


def make_station_names_unique(st):
    """If one NET.STA name is used at several distances (e.g. every file has the
    same station name), rename them NAME_<distance> so each position is its own
    station. Traces at the same distance (components) keep a shared name."""
    by_name = {}
    for tr in st:
        by_name.setdefault((tr.stats.network, tr.stats.station), set()).add(round(tr.stats.distance, 4))
    for tr in st:
        if len(by_name[(tr.stats.network, tr.stats.station)]) > 1:
            tr.stats.station = f"{tr.stats.station}_{tr.stats.distance:g}"
    return st


def assign_equator_distances(st, first_deg=0, step_deg=1, network=None, station=None):
    """Give trace i the position latitude 0, longitude first_deg + i*step_deg.

    This is what the original loops did (stla = 0, stlo = nums[n]). It relies
    on the files being in distance order, so check the sort first.
    Note: the notebook used first_deg=1 in some cells and 0 in others.
    """
    for i, tr in enumerate(st):
        lon = first_deg + i * step_deg
        if not hasattr(tr.stats, "sac"):
            tr.stats.sac = AttribDict()
        tr.stats.sac["stla"] = 0
        tr.stats.sac["stlo"] = lon
        tr.stats.coordinates = AttribDict({"latitude": 0, "longitude": lon})
        tr.stats.distance = lon
        if network is not None:
            tr.stats.network = str(network)
        if station is not None:
            tr.stats.station = str(station)
    return st


# --------------------------------------------------------------------------- #
# AxiSEM3D
# --------------------------------------------------------------------------- #
def read_station_file(path):
    """AxiSEM3D station file -> {'NET.STA': (lat, lon)}."""
    out = {}
    for line in open(path):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        name, net, lat, lon = line.split()[:4]
        out[f"{net}.{name}"] = (float(lat), float(lon))
    return out


def read_axisem3d_source(path):
    """inparam.source.yaml -> (lat, lon, depth_m) of the first source."""
    import yaml
    p = yaml.safe_load(open(path))
    src = list(p["list_of_sources"][0].values())[0]
    loc = src["location"]
    if "latitude_longitude" not in loc:
        raise ValueError("source must be given as latitude_longitude")
    lat, lon = loc["latitude_longitude"]
    return float(lat), float(lon), float(loc.get("depth", 0.0))


def read_axisem3d(nc_pattern, station_file, source):
    """Read AxiSEM3D NetCDF station output into a Stream.

    source: path to inparam.source.yaml, or a (lat, lon) tuple.
    Each trace gets network/station from the station key, channel = U1/U2/U3
    (or whatever channels were saved), coordinates, and distance in degrees
    (great circle on a sphere). starttime is set so that trace time 0 is the
    event origin; tr.stats.t_origin_offset holds the first sample's time.
    """
    import netCDF4
    if isinstance(source, str):
        slat, slon, _ = read_axisem3d_source(source)
    else:
        slat, slon = source[:2]
    coords = read_station_file(station_file)
    files = natural_sort(glob.glob(nc_pattern))
    if not files:
        raise FileNotFoundError(f"no files match {nc_pattern}")
    st = Stream()
    origin = UTCDateTime(0)
    for f in files:
        with netCDF4.Dataset(f) as d:
            t = np.asarray(d["data_time"][:], dtype=float)
            w = np.asarray(d["data_wave"][:], dtype=float)
            chans = [b"".join(c).decode().strip("\x00") for c in d["list_channel"][:].data]
            names = [b"".join(s).decode().strip("\x00") for s in d["list_station"][:].data]
        delta = float(np.mean(np.diff(t)))
        for i, key in enumerate(names):
            net, sta = key.split(".", 1)
            lat, lon = coords[key]
            dist = locations2degrees(slat, slon, lat, lon)
            for j, ch in enumerate(chans):
                tr = Trace(data=w[i, j].copy())
                tr.stats.network, tr.stats.station, tr.stats.channel = net, sta, ch
                tr.stats.delta = delta
                tr.stats.starttime = origin + t[0]
                tr.stats.t_origin_offset = t[0]
                tr.stats.coordinates = AttribDict({"latitude": lat, "longitude": lon})
                tr.stats.distance = dist
                st += tr
    st.sort(keys=["distance", "network", "station", "channel"])
    return st


def section_ev_coord_for(st, source=None):
    """ev_coord (lat, lon) for obspy's section plot."""
    if source is None:
        return None
    if isinstance(source, str):
        lat, lon, _ = read_axisem3d_source(source)
        return (lat, lon)
    return tuple(source[:2])


# --------------------------------------------------------------------------- #
# finding the files of a run from its folder
# --------------------------------------------------------------------------- #
WAVEFORM_EXTS = (".sac", ".mseed", ".miniseed", ".msd", ".gse2", ".seed")


def _walk(folder, max_depth=6):
    folder = os.path.abspath(os.path.expanduser(folder))
    base = folder.rstrip(os.sep).count(os.sep)
    for root, dirs, files in os.walk(folder):
        if root.count(os.sep) - base >= max_depth:
            dirs[:] = []
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        yield root, files


def _find_key(obj, key):
    """All values of `key` anywhere in a nested YAML structure."""
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                out.append(v)
            out += _find_key(v, key)
    elif isinstance(obj, list):
        for v in obj:
            out += _find_key(v, key)
    return out


def _looks_like_station_file(path):
    try:
        n = 0
        for line in open(path):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            parts = line.split()
            float(parts[2]); float(parts[3])          # lat, lon
            n += 1
            if n >= 2:
                return True
        return n > 0
    except Exception:
        return False


def find_runs(folder):
    """Look inside a folder and return the runs it contains.

    Each run is a dict: label, kind ('axisem3d' or 'waveforms'), pattern
    (wildcard for the data files), stations and source (AxiSEM3D only; None
    if not found), n_files. Works when given the run folder itself, its
    output/ folder, or the folder that holds the .nc / .SAC files.

    AxiSEM3D: one run per station group (output/stations/<group>/). The station
    file is taken from input/inparam.output.yaml when possible, otherwise any
    file in input/ that looks like a station list; the source is
    input/inparam.source.yaml. The run folder is found by walking up from the
    data to the first folder that has an input/ subfolder.
    """
    folder = os.path.abspath(os.path.expanduser(folder))
    runs = []
    # --- AxiSEM3D station output
    groups = {}
    for root, files in _walk(folder):
        if any("synthetics.nc" in f for f in files):
            groups[root] = sum("synthetics.nc" in f for f in files)
    for gdir, n in sorted(groups.items()):
        names = sorted(f for f in os.listdir(gdir) if "synthetics.nc" in f)
        stem = names[0].split(".nc")[0] + ".nc"
        pattern = os.path.join(gdir, stem + "*")
        # run folder: walk up to the first folder with an input/ subfolder
        run_dir, d = None, gdir
        for _ in range(6):
            if os.path.isdir(os.path.join(d, "input")):
                run_dir = d
                break
            parent = os.path.dirname(d)
            if parent == d:
                break
            d = parent
        stations = source = None
        group = os.path.basename(gdir)
        if run_dir:
            inp = os.path.join(run_dir, "input")
            src = os.path.join(inp, "inparam.source.yaml")
            source = src if os.path.exists(src) else None
            out_yaml = os.path.join(inp, "inparam.output.yaml")
            if os.path.exists(out_yaml):
                try:
                    import yaml
                    y = yaml.safe_load(open(out_yaml))
                    for groups_list in _find_key(y, "list_of_station_groups") or [[]]:
                        for g in groups_list or []:
                            gname = list(g)[0] if isinstance(g, dict) else None
                            if gname == group or len(groups) == 1:
                                for sf in _find_key(g, "station_file"):
                                    cand = os.path.join(run_dir, sf) if not os.path.isabs(sf) else sf
                                    for c in (cand, os.path.join(inp, os.path.basename(sf))):
                                        if os.path.exists(c):
                                            stations = c
                                            break
                except Exception:
                    pass
            if stations is None:
                cands = [os.path.join(inp, f) for f in sorted(os.listdir(inp))
                         if not f.startswith("inparam") and os.path.isfile(os.path.join(inp, f))
                         and _looks_like_station_file(os.path.join(inp, f))]
                prefer = [c for c in cands if group.lower() in os.path.basename(c).lower()]
                stations = (prefer or cands or [None])[0]
        label = os.path.basename(run_dir) if run_dir else os.path.basename(gdir)
        if len(groups) > 1:
            label += f" ({group})"
        runs.append(dict(label=label, kind="axisem3d", pattern=pattern, stations=stations,
                         source=source, n_files=n, folder=run_dir or gdir))
    # --- SAC / miniSEED files (one run per folder that has them)
    for root, files in _walk(folder):
        if root in groups:
            continue
        wf = [f for f in files if os.path.splitext(f)[1].lower() in WAVEFORM_EXTS]
        if wf:
            exts = sorted({os.path.splitext(f)[1] for f in wf})
            pattern = os.path.join(root, "*" + exts[0]) if len(exts) == 1 else os.path.join(root, "*")
            name = os.path.basename(root)
            if re.search(r"sac|mseed|files|data|waveform", name, re.I):   # generic folder name
                name = os.path.basename(os.path.dirname(root)) + "/" + name
            runs.append(dict(label=name, kind="waveforms", pattern=pattern,
                             stations=None, source=None, n_files=len(wf), folder=root))
    return runs
