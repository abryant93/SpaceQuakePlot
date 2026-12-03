# SpaceQuakePlot — seismic analysis tools (Andrea Bryant)

Record sections, Rayleigh-pulse muting, RMS amplitude comparisons, TauP travel
times and ray paths, and 1D model conversions, in one package you can call from
Python or the command line. Every figure is saved as a **PDF**.

Figures use the format from your own scripts: matplotlib's defaults with the
figure sizes, line widths, markers and labels written in `record_sections.py`,
the Rayleigh/RMS notebook, `plot_travel_times.py` and `R_vs_Qseismic.py`.
Those settings are collected in `spacequakeplot/style.py` if you want to change them.

## Names

The project is **SpaceQuakePlot**. In code and in the terminal it is lowercase,
because Python imports are case-sensitive: `import spacequakeplot as sg` and the
`spacequakeplot` command.

## Install

```bash
cd SpaceQuakePlot
pip install -e .          # editable: changes to the code take effect immediately
```

Needs numpy, scipy, matplotlib, obspy, netCDF4, pyyaml (installed automatically).
Java TauP and GMT are **not** needed; TauP runs through ObsPy.

## Desktop app

A self-contained app: double-click it, no Python or conda needed.

- **Get it:** download `SpaceQuakePlot-macOS-AppleSilicon.zip` (M1/M2/M3 Macs) or
  `SpaceQuakePlot-macOS-Intel.zip` from the repository's **Releases** page, unzip, and
  drag `SpaceQuakePlot.app` to Applications. The first time, right-click it → **Open**
  (macOS warns about apps from unidentified developers; this is normal for
  unsigned apps). Windows and Linux builds are there too.
- **Or run it from this folder** (with Python):
  `pip install -e ".[app]"` then `spacequakeplot app`.
- **Or build the app yourself on a Mac:**
  `pip install ".[app]" pyinstaller` then `pyinstaller packaging/SpaceQuakePlot.spec`
  → `dist/SpaceQuakePlot.app`.

How to use it:

1. **Runs → Add run folder…** and pick a run folder (or a folder holding several
   runs). SpaceQuakePlot finds the AxiSEM3D synthetics in `output/stations/<group>/`,
   the station file (from `input/inparam.output.yaml`) and
   `input/inparam.source.yaml` by itself; SAC/miniSEED folders are found too.
   You can also drag folders onto the window. Rename a run by double-clicking
   its name. If a station or source file wasn't found (shown in red), select the
   run and use **Browse…**. **File → Recent folders** remembers where you were.
2. **Velocity models → Add model…** for TauP (`.bm`, `.nd`, `.tvel`, `.npz`).
   Models can also be dropped on the window.
3. Pick a tool along the top, set its options on the left, press **Plot**. Use
   the toolbar above the plot to zoom (magnifier, then drag) and pan; the house
   button resets. **Export PDF…** or **Save to figures folder** (set the folder
   with **File → Set figures folder…**).

Tools: Seismograms (waveforms with TauP arrivals, ObsPy spectrograms, amplitude
spectra; any runs, stations and components; per-station PDF pages in your
component format), Record section (several runs overlaid), RMS comparison,
Travel times, Ray paths (whole globe, wedge, depth vs distance), Model profiles,
Model conversion. A filter (lowpass / highpass / bandpass) applies to all of them.

### New app versions

On GitHub, publishing a **Release** builds the apps automatically
(`.github/workflows/build-app.yml`) and attaches them to the release. You can
also run the build by hand: **Actions → Build desktop app → Run workflow**.

## Browser version (optional)

```bash
pip install -e ".[gui]"     # once: adds streamlit and plotly
spacequakeplot gui                  # opens in your browser; runs on your own computer
```

Inputs and switches are on the left, plots on the right, with a **Download PDF**
and **Save to figures/** button under each plot. Tools:

| Tool | What you can do |
|---|---|
| Seismograms | Any number of runs, stations and components; zoomable waveforms at full resolution (drag to zoom, double-click to reset); overlay several runs (e.g. M01/M02/M03 synthetics) on the same station; TauP arrivals from one or more models drawn on the traces (colour = phase, line style = model); lowpass / highpass / bandpass filters (poles, zero-phase); **Spectrogram** tab (ObsPy) and **Spectra** tab (amplitude spectra, log-log, comparable across runs). PDF export uses your component-plot format. |
| Record section | Your ObsPy section format; one run, or several overlaid in colour; any component; filters, Rayleigh mute, TauP curves from several models. |
| RMS comparison | Runs as `label | glob` lines, divided by a reference run; CSV of the values. |
| Travel times | Curves, arrival tables and ray paths (whole globe, wedge section, or depth vs distance; one distance or a ray fan); several models at once, with a table of time differences from the first model. |
| Model profiles | V_P/V_S or Q against depth for one or more `.bm` models. |
| Model conversion | deck ↔ `.bm` ↔ `.nd`. |

Runs are entered one per line as `label | glob`, for example

```
M02 | ~/LunaSCOPE/M02/output/stations/lunar_sites/axisem3d_synthetics.nc.rank*
M03 | ~/LunaSCOPE/M03/output/stations/lunar_sites/axisem3d_synthetics.nc.rank*
```

with the station file and `inparam.source.yaml` given once below. A run that
needs its own files adds them on its line:

```
M03 | ~/M03/output/.../axisem3d_synthetics.nc.rank* | ~/M03/input/stations.txt | ~/M03/input/inparam.source.yaml
```

Runs can be AxiSEM3D NetCDF output or any waveform files ObsPy reads (SAC,
miniSEED, ...); the type is detected from the files, so you can mix them. For
SAC/miniSEED, station positions come either from the SAC headers
(stla/stlo/evla/evlo) or from a fixed spacing along the equator, as in the
original scripts. Stations and components are listed from whatever is in the
files. Data are read from your disk directly (nothing is uploaded); models can
be given as paths or uploaded.

## Command line

```bash
spacequakeplot -h                 # list commands
spacequakeplot section -h         # options for one command
```

| Command | What it does | Came from |
|---|---|---|
| `section` | Record section (ObsPy section plot), optional Rayleigh mute, filter, TauP curves | `record_sections.py`, notebook |
| `rms` | RMS (displacement / velocity / acceleration) of several runs ÷ a reference run | notebook |
| `stations` | AxiSEM3D: one figure per station, radial + vertical, TauP arrivals marked | new, notebook component plot format |
| `tt` | Travel-time curves, P `or`, S `ob` | `plot_travel_times.py` (Mark Panning) |
| `ttable` | Arrival table, like `taup time` | How_to_run_TauP.docx |
| `raypaths` | Ray-path figure, the readable version of `taup path --gmt` | How_to_run_TauP.docx |
| `deck-fix`, `deck2bm`, `deck2nd` | Mineos deck conversions | Martin van Driel's scripts |
| `bm2nd` | `.bm` → TauP `.nd` | new |
| `qtop` | Q_κ and Q_μ against depth in the top of one or more `.bm` models (`--radius` for the original radius axis) |
| `gui` | Opens the point-and-click interface | `R_vs_Qseismic.py` |
| `velocity` | V_P and V_S against depth for one or more `.bm` models; fluid layers marked (V_P = sound speed there) | new, qtop format |

### Examples

```bash
# Record section from SAC files, one per degree along the equator
spacequakeplot section --sac "SAC_files_D470km_tb251.12K/*MXZ*.SAC" \
    --title "Depth = 470km, T_b=251.12K, Shell_thickness = 161km, orientation=Z " \
    -o RECORD_SECTIONS/470km/161km_251.12K_470km_Z.pdf

# Same, with the Rayleigh pulse removed (Titan radius, v_s = 2 km/s)
spacequakeplot section --sac "SAC_files_P3s_tb251.12K/*MXZ*.SAC" \
    --mute-rayleigh 2574.7 2.0 --mute-before 13 --mute-width 70 -o no_rayleigh.pdf

# Record section from AxiSEM3D output, lowpassed, with TauP curves from the mesh model
spacequakeplot section --axisem3d "output/stations/lunar_sites/axisem3d_synthetics.nc.rank*" \
    --stations input/lunar_sites.txt --source input/inparam.source.yaml \
    --channel U3 --lowpass 0.5 --scale 0.3 --labels --label-rotation 90 \
    --taup input/M02_crust30.bm --phases P S PcP ScS -o M02_U3.pdf

# RMS velocity of clathrate runs relative to pure ice
spacequakeplot rms --run pureice "rerun_3kmQ_pureice_100km/*MXZ*.SAC" \
           --run "10km clath" "rerun_3kmQ_10kmCl_100km/*MXZ*.SAC" \
           --run "20km clath" "rerun_3kmQ_20kmCl_100km/*MXZ*.SAC" \
           --first-deg 1 --title "Vertical -- RMS-velocity--Source Depth = 3km" \
           --csv rms_vertical.csv -o rms_vertical.pdf

# Per-station figures for an AxiSEM3D run
spacequakeplot stations --axisem3d "output/stations/lunar_sites/axisem3d_synthetics.nc.rank*" \
    --stations input/lunar_sites.txt --source input/inparam.source.yaml \
    --taup input/M02_crust30.bm --lowpass 0.5 --tmax 2000 -o M02_stations

# TauP
spacequakeplot tt TitanProfile_MgSO4_10WtPct_Zb99km.tvel -o tt.pdf
spacequakeplot ttable pureice_test_aug30.nd --depth 3 --deg 20 --phases P S PKIKP PKiKP pP sP
spacequakeplot raypaths pureice_test_aug30.nd --depth 3 --deg 20 --phases P S ScS sS PKIKP -o rays.pdf
spacequakeplot raypaths M02_crust30.bm --deg 20 40 60 90 --phases P S PcP ScS --view wedge -o rays_wedge.pdf

# Models
spacequakeplot deck2bm model.deck model.bm
spacequakeplot deck2nd model.deck model.nd
spacequakeplot bm2nd M02_crust30.bm M02_crust30.nd
spacequakeplot qtop TitanProfile_..._anelastic.bm --depth-m 1000 -o q_top_1km.pdf
spacequakeplot velocity TitanProfile_..._anelastic.bm --no-markers -o vpvs_soundspeeds.pdf          # whole model
spacequakeplot velocity Titan_A.bm Titan_B.bm Titan_C.bm --labels "pure ice" "10 km clath" "20 km clath" \
    --no-markers -o vpvs_compare.pdf                                                       # compare models
spacequakeplot qtop Titan_A.bm Titan_B.bm --labels A B --depth-m 1000 -o q_compare.pdf
spacequakeplot velocity TitanProfile_..._anelastic.bm --depth-m 150000 -o vpvs_soundspeeds_top150km.pdf
```

TauP models can be `.npz`, `.nd`, `.tvel` or `.bm`. Anything but `.npz` is built
once and the `.npz` is saved next to the model file for next time. `.bm` files
are thinned to the points where the gradients change before building (a
1-km-sampled lunar model builds in under a second instead of ~2.5 minutes;
first arrivals agree with the full model to within 0.005 s).

## Python

```python
import spacequakeplot as sg

st = sg.io.read_sac_glob("SAC_files_tb251.12K/*MXZ*.SAC")
sg.io.assign_equator_distances(st, first_deg=0)
st = sg.sections.mute_rayleigh(st, radius_km=2574.7, v_s=2.0, before_s=13, width_samples=70)
fig, path = sg.sections.record_section(st, title="3km_Tb=251.12K", outfile="section.pdf")

sg.rms.rms_comparison({"pureice": st_pure, "10km clath": st_10}, "pureice",
                      kind="velocity", outfile="rms.pdf")

model = sg.taup_tools.load_model("M02_crust30.bm")
sg.taup_tools.travel_time_table(model, depth_km=0, distance_deg=20, phases=["P", "S"])

sg.profiles.plot_velocity_profile("TitanProfile.bm", depth_m=150e3, outfile="vpvs_soundspeeds.pdf")
```

Every plotting function returns `(fig, path)`, so you can keep editing the
figure (`fig.axes[0].axvline(...)`) and save it again with
`sg.style.save_pdf(fig, "name.pdf")`.

`examples/` has your workflows rewritten with the package:

- `lunar_model_comparison.py` compares the M01, M02 and M03 lunar models
  (V_P and V_S against depth, whole model and top 100 km). The three `.bm` files
  are in `examples/models/`, so it runs as is: `python examples/lunar_model_comparison.py`.
  The equivalent `spacequakeplot velocity` commands are at the top of the file.
- `titan_hpi_record_sections.py` is the loop in `record_sections.py`.
- `clathrate_rms.py` is the RMS cells of the notebook.

For the last two, edit the data paths at the top.

## Final figures

Finished plots go in `figures/`. It currently holds `vpvs_M01_M02_M03.pdf` and
`vpvs_M01_M02_M03_top100km.pdf`; `lunar_model_comparison.py` writes there, and
you can point any command's `-o` at `figures/...` to keep results together.

## Things that behave differently from the originals (on purpose)

1. **File order.** SAC files are sorted by number value (`S2` before `S10`).
   The originals used plain `.sort()`, which puts `S10` before `S2` unless the
   numbers are zero-padded, and then every trace gets the wrong distance.
   `--plain-sort` / `natural=False` restores the old order.
2. **RMS never changes your data.** `tr.differentiate()` works in place, so in
   the notebook re-running an RMS cell differentiated twice (acceleration
   labelled as velocity). `sg.rms.rms` works on copies.
3. **Rayleigh mute position.** The notebook placed the mute using the loop
   counter `n` (starting at 1) but plotted the trace at `nums[n-1]`, one degree
   closer. `mute_rayleigh` uses each trace's own distance and sample interval.
4. **Station labels** on sections use the trace distance; the original
   `tr.stats.distance**-1e3` put every label near 0°.
5. **`deck2nd` dummy inner core** takes its values from the centre row as
   intended; the original reused the last row of the previous loop.
6. **PDF layout.** Saved with `bbox_inches="tight"` so the y-axis label isn't cut
   off, and text is stored as editable fonts (Illustrator/Inkscape).
7. **Source position on SAC sections.** The originals pass `ev_coord=(0.5, 0)`
   to ObsPy, which reads it as latitude 0.5°, longitude 0°, while the comment
   says `eq_lat = 0, eq_lon = 0.5`. That shifts distances by at most 0.5° (only
   noticeable near 0°). It is kept as the default so your figures match; pass
   `--ev 0 0.5` (or `ev_coord=(0, 0.5)`) if 0°N 0.5°E was intended.

## Licence and credits

SpaceQuakePlot is released under the MIT licence (see `LICENSE`).
`spacequakeplot/models.py` contains Mineos deck converters by Martin van Driel (2017)
and `spacequakeplot/taup_tools.plot_travel_times` is based on a script by Mark
Panning (2017); both are credited in the code.

## Originals

`extras/original_scripts/` has your original files for reference.
