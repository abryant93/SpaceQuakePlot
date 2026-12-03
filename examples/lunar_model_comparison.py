"""
Compare the LunaSCOPE 1D lunar models M01, M02 and M03 (Vp and Vs vs depth).
Saves two PDFs in SpaceQuakePlot/figures/: the whole model and the top 100 km.

Run from anywhere:  python examples/lunar_model_comparison.py

Same plots from the command line (run in the SpaceQuakePlot folder):
    spacequakeplot velocity examples/models/M01_baseline.bm examples/models/M02_crust30.bm examples/models/M03_crust50.bm \
        --labels "M01 (Moho 40 km)" "M02 (Moho 30 km)" "M03 (Moho 50 km)" \
        --body Moon --no-markers -o figures/vpvs_M01_M02_M03.pdf

    spacequakeplot velocity examples/models/M01_baseline.bm examples/models/M02_crust30.bm examples/models/M03_crust50.bm \
        --labels "M01 (Moho 40 km)" "M02 (Moho 30 km)" "M03 (Moho 50 km)" \
        --body Moon --no-markers --depth-m 100000 -o figures/vpvs_M01_M02_M03_top100km.pdf
"""
import os

import spacequakeplot as sg

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "models")
FIGURES = os.path.normpath(os.path.join(HERE, "..", "figures"))   # final plots live here

files = [os.path.join(MODELS, f) for f in ("M01_baseline.bm", "M02_crust30.bm", "M03_crust50.bm")]
labels = ["M01 (Moho 40 km)", "M02 (Moho 30 km)", "M03 (Moho 50 km)"]

# whole model
_, path = sg.profiles.plot_velocity_profile(files, labels=labels, body="Moon", markers=False,
                                            outfile=os.path.join(FIGURES, "vpvs_M01_M02_M03.pdf"))
print("wrote", path)

# top 100 km, where the three models differ (Moho at 30, 40, 50 km)
_, path = sg.profiles.plot_velocity_profile(files, labels=labels, body="Moon", markers=False, depth_m=100e3,
                                            outfile=os.path.join(FIGURES, "vpvs_M01_M02_M03_top100km.pdf"))
print("wrote", path)
