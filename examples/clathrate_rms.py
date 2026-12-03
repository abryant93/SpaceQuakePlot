"""
The RMS part of 'Omitting_Rayleigh_Record_sections___RMS_Jan2022.ipynb'
rewritten with SpaceQuakePlot: RMS velocity of the 10 km and 20 km clathrate runs,
each divided by pure ice, for the radial (dashed) and vertical (*) components.
Edit the paths and run:  python clathrate_rms.py
"""
import spacequakeplot as sg

root = "/Users/bryanas1/Box/Titan Stuf/NOV2021"
runs = {"pureice": "rerun_3kmQ_pureice_100km",
        "10km clath": "rerun_3kmQ_10kmCl_100km",
        "20km clath": "rerun_3kmQ_20kmCl_100km"}


def load(folder, comp):
    st = sg.io.read_sac_glob(f"{root}/{folder}/*MX{comp}*.SAC")
    return sg.io.assign_equator_distances(st, first_deg=1)


radial = {k: load(v, "E") for k, v in runs.items()}
vertical = {k: load(v, "Z") for k, v in runs.items()}

# one figure per component (notebook cells 80 and 81)
sg.rms.rms_comparison(radial, "pureice", kind="velocity",
                      title="Radial -- RMS-velocity- Source Depth = 3km",
                      outfile="rms_radial_3km.pdf")
sg.rms.rms_comparison(vertical, "pureice", kind="velocity",
                      title="Vertical -- RMS-velocity--Source Depth = 3km",
                      outfile="rms_vertical_3km.pdf")

# both components together (notebook cell 82): vertical solid, radial dashed
ref_r = sg.rms.rms(radial["pureice"])
ref_z = sg.rms.rms(vertical["pureice"])
curves = {
    "pureice / pureice": sg.rms.normalise(ref_z, ref_z),
    "10km clath / pureice [vertical]": sg.rms.normalise(sg.rms.rms(vertical["10km clath"]), ref_z),
    "10km clath / pureice": (sg.rms.normalise(sg.rms.rms(radial["10km clath"]), ref_r),
                             {"linestyle": "--", "c": "orange"}),
    "20km clath / pureice [vertical]": sg.rms.normalise(sg.rms.rms(vertical["20km clath"]), ref_z),
    "20km clath / pureice": (sg.rms.normalise(sg.rms.rms(radial["20km clath"]), ref_r),
                             {"linestyle": "--", "c": "g"}),
}
sg.rms.plot_rms(curves, title="Vertical & Radial -- RMS-velocity--Source Depth = 3km",
                ylabel="RMS of Velocity ", outfile="rms_vertical_radial_3km.pdf")

# body waves only: RMS before the Rayleigh pulse, by muting it first
muted = {k: sg.sections.mute_rayleigh(st, radius_km=2574.7, v_s=2.0, before_s=10,
                                      width_samples=206)
         for k, st in vertical.items()}
sg.rms.rms_comparison(muted, "pureice", kind="velocity",
                      title="Vertical -- RMS-velocity, Rayleigh pulse removed",
                      outfile="rms_vertical_3km_noRayleigh.pdf")
