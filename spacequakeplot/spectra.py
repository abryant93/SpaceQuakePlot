"""
Frequency-domain views: ObsPy spectrograms and amplitude spectra.
"""
import numpy as np
import matplotlib.pyplot as plt
from obspy.imaging.spectrogram import spectrogram as _obspy_spectrogram

from .style import save_pdf


def amplitude_spectrum(tr, window=None):
    """|FFT| of a trace (optionally only a time window, seconds from the origin).

    Returns (frequency Hz, amplitude). A Hann taper is applied first.
    """
    t = tr.times() + getattr(tr.stats, "t_origin_offset", 0.0)
    x = np.asarray(tr.data, dtype=float)
    if window is not None:
        m = (t >= window[0]) & (t <= window[1])
        x = x[m]
    x = (x - x.mean()) * np.hanning(len(x))
    f = np.fft.rfftfreq(len(x), tr.stats.delta)
    return f, np.abs(np.fft.rfft(x)) * tr.stats.delta


def plot_spectrogram(tr, outfile=None, wlen=None, per_lap=0.9, log=True, dbscale=True,
                     fmax=None, cmap="viridis", title=None, xlim=None, ax=None):
    """ObsPy spectrogram of one trace: time (s) on x, frequency (Hz) on y.

    wlen     window length in seconds (default: ObsPy's choice, 128 samples)
    per_lap  window overlap fraction (ObsPy default 0.9)
    log      log frequency axis; dbscale: colour in dB
    fmax     top of the frequency axis (Hz); default Nyquist
    Returns (fig, path or None).
    """
    if ax is None:
        fig, ax = plt.subplots(figsize=(14, 4))
    else:
        fig = ax.figure
    data = np.asarray(tr.data, dtype=float)
    _obspy_spectrogram(data, 1.0 / tr.stats.delta, wlen=wlen, per_lap=per_lap, log=log,
                       dbscale=dbscale, cmap=cmap, axes=ax, show=False)
    # the time-frequency mesh is stored as an image in PDFs (axes/labels stay vector);
    # as vectors it can be tens of thousands of cells and very slow to write
    for c in ax.collections + ax.images:
        c.set_rasterized(True)
    t0 = getattr(tr.stats, "t_origin_offset", 0.0)
    if t0:      # shift so x = time after origin
        for im in ax.images + ax.collections:
            if hasattr(im, "get_extent"):
                e = im.get_extent()
                im.set_extent((e[0] + t0, e[1] + t0, e[2], e[3]))
    ax.set_xlabel("Time (seconds)")
    ax.set_ylabel("Frequency (Hz)")
    if fmax:
        ax.set_ylim(top=fmax)
    if xlim:
        ax.set_xlim(*xlim)
    ax.set_title(title if title is not None else f"{tr.stats.network}.{tr.stats.station} {tr.stats.channel}")
    path = save_pdf(fig, outfile) if outfile else None
    return fig, path


def plot_spectra(traces, labels=None, outfile=None, window=None, fmin=None, fmax=None,
                 title="", ylabel="Amplitude"):
    """Amplitude spectra of several traces on one log-log plot (default colours)."""
    fig = plt.figure(figsize=(10, 6))
    ax = fig.add_subplot(1, 1, 1)
    for i, tr in enumerate(traces):
        f, a = amplitude_spectrum(tr, window)
        lab = labels[i] if labels else f"{tr.stats.network}.{tr.stats.station} {tr.stats.channel}"
        ax.loglog(f[1:], a[1:], label=lab)
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel(ylabel)
    if fmin or fmax:
        ax.set_xlim(left=fmin, right=fmax)
    ax.set_title(title)
    ax.grid(True, which="both", linestyle=":", alpha=0.6)
    ax.legend()
    path = save_pdf(fig, outfile) if outfile else None
    return fig, path
