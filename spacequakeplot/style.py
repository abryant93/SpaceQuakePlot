"""
Plot format for SpaceQuakePlot -- taken from Andrea's own scripts, not a new house style.

Everything here reproduces the settings already used in record_sections.py,
the Rayleigh/RMS notebook, plot_travel_times.py and R_vs_Qseismic.py:
matplotlib's default look, plus the figure sizes, line widths and markers
written in those scripts. The only addition is that every figure is saved
as a PDF.
"""
import os

import matplotlib as mpl

# --- record sections (record_sections.py / notebook) -----------------------
SECTION_KW = dict(dist_degree=True, recordlength=3600, time_down=True,
                  linewidth=0.50, grid_linewidth=0.25)
SECTION_EV_COORD = (0.5, 0)        # as passed to obspy in the original scripts
SECTION_DPI = 200.0
SECTION_TMAX = 3500                # plt.ylim(3500, 0) then invert_yaxis()
SECTION_XLIM = (0, 180)

# --- RMS curves (notebook) --------------------------------------------------
RMS_FIGSIZE = (14, 10)
RMS_XLIM = (0, 150)
RMS_XLABEL = "distance degree from source"

# --- single traces (notebook) ----------------------------------------------
TRACE_FIGSIZE = (30, 5)            # one long trace, black, linewidth 2
COMPONENTS_FIGSIZE = (20, 10)      # radial 'b-', vertical 'g-', transverse 'm-'

# --- travel-time curves (plot_travel_times.py) -----------------------------
TT_MARKERS = {"P": "or", "S": "ob"}

# --- Q profile (R_vs_Qseismic.py) -------------------------------------------
Q_FIGSIZE = (7, 9)


def use_style():
    """Reset matplotlib to its defaults (what the original scripts relied on).

    Also stores PDF text as editable TrueType (fonttype 42) so labels can be
    edited in Illustrator/Inkscape. This does not change how anything looks.
    """
    mpl.rcdefaults()
    mpl.rcParams["pdf.fonttype"] = 42
    mpl.rcParams["ps.fonttype"] = 42


def save_pdf(fig, path, **kwargs):
    """Save a figure as PDF. Any other extension in `path` is replaced by .pdf.

    Folders are created if needed. Returns the path written.
    """
    root, _ = os.path.splitext(path)
    path = root + ".pdf"
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    kwargs.setdefault("bbox_inches", "tight")   # keeps the y label inside the page
    fig.savefig(path, format="pdf", **kwargs)
    return path


def pdf_bytes(figs, **kwargs):
    """PDF of one figure (or several, one per page) as bytes, e.g. for a download button."""
    import io
    from matplotlib.backends.backend_pdf import PdfPages
    if not isinstance(figs, (list, tuple)):
        figs = [figs]
    kwargs.setdefault("bbox_inches", "tight")
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        for f in figs:
            pdf.savefig(f, **kwargs)
    return buf.getvalue()


use_style()
