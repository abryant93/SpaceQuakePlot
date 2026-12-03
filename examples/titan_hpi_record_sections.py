"""
record_sections.py (Spring 2023, high-pressure ice study) rewritten with SpaceQuakePlot.

Same loop over ice-shell cases, same title and file naming, PDF output.
Edit the settings block and run:  python titan_hpi_record_sections.py
"""
import matplotlib.pyplot as plt

import spacequakeplot as sg

# ---- settings (as in the original) -----------------------------------------
base = "/Users/andreabryant/Library/CloudStorage/Box-Box/Baptiste_HPI_data/D470km_quakes"
src_dep = "470km"
tbs = [251.12, 261.2, 265.35, 266.5, 266.7, 267.8]
shell_deps = ["161km", "100km", "70km", "61km", "59.3km", "50.3km"]
orientation = "Z"          # Z = vertical, E = radial, N = transverse
outdir = f"./RECORD_SECTIONS/{src_dep}"
# Optional extras (off by default, matching the original):
mute = None                # e.g. dict(radius_km=2574.7, v_s=2.0, before_s=13, width_samples=70)
taup = None                # e.g. dict(model="TitanProfile.tvel", phases=["P", "S"], depth_km=470)
# -----------------------------------------------------------------------------

for tb, shell_dep in zip(tbs, shell_deps):
    st = sg.io.read_sac_glob(f"{base}/SAC_files_D470km_tb{tb}K/*MX{orientation}*.SAC")
    sg.io.assign_equator_distances(st, first_deg=0, network=src_dep, station=f"{tb}")
    if mute:
        st = sg.sections.mute_rayleigh(st, **mute)
    fig, path = sg.sections.record_section(
        st,
        title=f"Depth = {src_dep}, T_b={tb}K, Shell_thickness = {shell_dep}, orientation={orientation} ",
        outfile=f"{outdir}/{shell_dep}_{tb}K_{src_dep}_{orientation}.pdf",
        taup=taup)
    plt.close(fig)
    print("wrote", path)
