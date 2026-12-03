"""
1D model file conversions.

deck_fixed_format, deck_to_axisem and deck_to_nd are the scripts by
Martin van Driel (2017), wrapped as functions with the same output.
read_bm / bm_to_nd handle AxiSEM/Salvus .bm files directly, which lets you
build a TauP model from the exact file a mesh was made from.

Mineos deck layout (as these converters expect it):
    line 1: model name
    line 2: ifanis  tref  ifdeck
    line 3: N  nic  noc  nmoho          (layer counts / indices from the centre)
    line 4+: radius rho vpv vsv qkappa qmu vph vsh eta   (centre -> surface, SI)
"""
import numpy as np

DECK_ROW_FMT = "%7.0f.%9.2f%9.2f%9.2f%9.1f%9.1f%9.2f%9.2f%9.5f\n"


# --------------------------------------------------------------------------- #
# Mineos deck (Martin van Driel's converters)
# --------------------------------------------------------------------------- #
def deck_fixed_format(infile, outfile):
    """Rewrite a deck model in the fixed-width format the Mineos docs require."""
    with open(infile) as fin:
        lines = fin.readlines()
    with open(outfile, "w") as fout:
        fout.writelines(lines[:3])
        fout.writelines([DECK_ROW_FMT % tuple(map(float, l.split())) for l in lines[3:] if l.strip()])
    return outfile


def deck_to_axisem(infile, outfile):
    """Convert a deck model to AxiSEM .bm format (anisotropic, anelastic columns)."""
    with open(infile) as fin:
        lines = fin.readlines()
    name = lines[0].rstrip()
    fref = float(lines[1].split()[1])
    if fref != 1.0:
        raise ValueError(f"reference period on line 2 is {fref}, expected 1.0")
    with open(outfile, "w") as fout:
        fout.writelines([f"NAME {name}\n", "ANELASTIC T\n", "ANISOTROPIC T\n", "UNITS m\n",
                         "COLUMNS radius rho vpv vsv qka qmu vph vsh eta\n"])
        fout.writelines(["  " + DECK_ROW_FMT % tuple(map(float, l.split())) for l in lines[3:] if l.strip()])
    return outfile


def deck_to_nd(infile, outfile):
    """Convert a deck model to TauP .nd format (depth km, vp, vs km/s, rho g/cc).

    Writes 'mantle', 'outer-core' and 'inner-core' labels at the indices given
    on line 3. If there is no inner core, a one-line dummy inner core is added
    at the centre (TauP needs one), with vs raised by 0.1 km/s.

    Change from the original script: the dummy inner-core line now takes its
    values from the centre row (lines[3]) as the comment intended; the original
    accidentally reused the last row of the previous loop for rho/vp/vs.
    The original's anisotropy check (bool of a string, always True) is dropped,
    so isotropic decks convert exactly as before.
    """
    with open(infile) as fin:
        lines = [l for l in fin.readlines()]
    nlay = int(lines[2].split()[0])
    idxinner = int(lines[2].split()[1])
    idxouter = int(lines[2].split()[2])
    idxcrust = int(lines[2].split()[3])
    radius = float(lines[nlay + 2].split()[0])
    fref = float(lines[1].split()[1])
    if fref != 1.0:
        raise ValueError(f"reference period on line 2 is {fref}, expected 1.0")

    def row(line, vs_add=0.0):
        depth = radius - float(line.split()[0])
        rho, vp, vs = map(float, line.split()[1:4])
        return "%.2f %.2f %.2f %.2f\n" % (depth * 1e-3, vp * 1e-3, vs * 1e-3 + vs_add, rho * 1e-3)

    with open(outfile, "w") as fout:
        for line in lines[-1:idxcrust + 2:-1]:
            fout.write(row(line))
        fout.write("mantle\n")
        for line in lines[idxcrust + 2:idxouter + 2:-1]:
            fout.write(row(line))
        fout.write("outer-core\n")
        for line in lines[idxouter + 2:idxinner + 2:-1]:
            fout.write(row(line))
        fout.write("inner-core\n")
        if idxinner > 0:
            for line in lines[idxinner + 2:2:-1]:
                fout.write(row(line))
        else:
            fout.write(row(lines[3], vs_add=0.1))
    return outfile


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
