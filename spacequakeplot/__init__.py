"""
spacequakeplot -- Andrea Bryant's seismic analysis tools.

    import spacequakeplot as sg
    st = sg.io.read_sac_glob("SAC_files_tb251.12K/*MXZ*.SAC")
    sg.io.assign_equator_distances(st)
    sg.sections.record_section(st, title="...", outfile="section.pdf")

Modules
    io           read SAC globs or AxiSEM3D NetCDF into ObsPy Streams
    sections     record sections, Rayleigh muting, filtering, TauP overlays
    rms          RMS amplitudes, normalised comparisons, single-trace plots
    taup_tools   build TauP models (.nd/.tvel/.bm), tables, curves, ray paths
    models       deck <-> .bm <-> .nd conversions
    profiles     Vp/Vs and Q profiles, one or several models
    spectra      ObsPy spectrograms and amplitude spectra
    style        figure settings from your original scripts; save_pdf()
"""
from . import style  # noqa: F401  (sets matplotlib defaults + PDF font embedding)
from . import io, models, profiles, rms, sections, spectra, taup_tools  # noqa: F401

__version__ = "0.1.0"
