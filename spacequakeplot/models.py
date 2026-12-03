"""
1D model file conversions.

read_bm / bm_to_nd handle AxiSEM/Salvus .bm files directly, which lets you
build a TauP model from the exact file a mesh was made from.
"""
import numpy as np


# --------------------------------------------------------------------------- #
# AxiSEM / Salvus .bm
# --------------------------------------------------------------------------- #
def read_bm(path):
    """Read a .bm file. Returns (name, dict of columns in SI units).

    Handles any number of header lines, '#' comments, UNITS m or km, and
    isotropic (vp, vs) or anisotropic (vpv, vph, vsv, vsh) columns. For
    anisotropic files, 'vp' and 'vs' are added as Voigt averages.
    """
    name, units, cols, rows = "model", "m", None, []
    for line in open(path):
        s = line.split("#")[0].strip()
        if not s:
            continue
        key = s.split()[0].upper()
        if key == "NAME":
            name = s.split()[1]
        elif key == "UNITS":
            units = s.split()[1].lower()
        elif key == "COLUMNS":
            cols = [c.lower() for c in s.split()[1:]]
        elif key in ("ANELASTIC", "ANISOTROPIC", "REFERENCE_FREQUENCY"):
            continue
        else:
            rows.append([float(v) for v in s.split()])
    if cols is None:
        raise ValueError(f"{path}: no COLUMNS line")
    a = np.array(rows)
    d = {c: a[:, i] for i, c in enumerate(cols)}
    if units == "km":
        for c in ("radius", "rho", "vp", "vs", "vpv", "vph", "vsv", "vsh"):
            if c in d:
                d[c] = d[c] * 1e3
    if "vp" not in d and "vpv" in d:
        d["vp"] = np.sqrt((d["vpv"] ** 2 + 4 * d["vph"] ** 2) / 5)
        d["vs"] = np.sqrt((2 * d["vsv"] ** 2 + d["vsh"] ** 2) / 3)
    return name, d


def _keep_kinks(depth, cols, disc_rows, tol=1e-7):
    """Indices of rows to keep: ends, both sides of every discontinuity, and any
    point where a column's gradient changes by more than `tol` (relative).
    Rows in between lie on straight lines, which TauP interpolates exactly."""
    n = len(depth)
    keep = np.zeros(n, bool)
    keep[[0, -1]] = True
    for i in disc_rows:
        keep[i] = keep[i + 1] = True
    for c in cols:
        scale = max(np.abs(c).max(), 1e-12)
        for i in range(1, n - 1):
            if keep[i] or depth[i] == depth[i - 1] or depth[i] == depth[i + 1]:
                continue
            g1 = (c[i] - c[i - 1]) / (depth[i] - depth[i - 1])
            g2 = (c[i + 1] - c[i]) / (depth[i + 1] - depth[i])
            if abs(g2 - g1) * (depth[i + 1] - depth[i - 1]) > tol * scale:
                keep[i] = True
    return np.where(keep)[0]


def bm_to_nd(bm_path, nd_path, simplify=True):
    """Write a TauP .nd file from a .bm file.

    Labels: the top of the first fluid layer below a solid is 'outer-core';
    a solid layer below that fluid is 'inner-core'; the shallowest remaining
    discontinuity is 'mantle' (the Moho, or the base of an ice shell).
    Discontinuities are rows that repeat a radius.

    Icy bodies: if the shallowest fluid layer is an ocean rather than a core,
    TauP will still call it 'outer-core'. Phase names then follow TauP's
    convention (e.g. K legs are ocean legs). Check the printed labels.

    simplify=True drops rows that lie on a straight line between their
    neighbours (in vp, vs and rho). Finely sampled models (e.g. a row every
    1 km) then build in seconds instead of minutes, with the same travel times.

    Returns (name, surface_radius_m, {label: depth_km}).
    """
    name, d = read_bm(bm_path)
    r, vp, vs, rho = d["radius"], d["vp"], d["vs"], d["rho"]
    R = r.max()
    depth = (R - r) / 1e3
    disc = np.where(np.diff(r) == 0)[0]
    fluid = vs == 0
    labels = {}
    for i in disc:
        if not fluid[i] and fluid[i + 1] and "outer-core" not in labels.values():
            labels[i] = "outer-core"
        elif fluid[i] and not fluid[i + 1] and "outer-core" in labels.values():
            labels[i] = "inner-core"
    for i in disc:
        if i not in labels and (not labels or i < min(labels)):
            labels[i] = "mantle"
            break
    rows = _keep_kinks(depth, (vp, vs, rho), disc) if simplify else range(len(r))
    with open(nd_path, "w") as f:
        for i in rows:
            f.write(f"{depth[i]:10.4f} {vp[i]/1e3:8.4f} {vs[i]/1e3:8.4f} {rho[i]/1e3:8.4f}\n")
            if i in labels:
                f.write(labels[i] + "\n")
    return name, R, {lab: float(depth[i]) for i, lab in labels.items()}
