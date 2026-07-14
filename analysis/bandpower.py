# analysis/bandpower.py

import numpy as np
from scipy.signal import welch


# -----------------------------
# EEG FREQUENCY BANDS
# -----------------------------
BANDS = {
    "delta": (0.5, 4),
    "theta": (4, 8),
    "alpha": (8, 13),
    "beta": (13, 30),
    "gamma": (30, 45)
}


# -----------------------------
# PSD CALCULATION
# -----------------------------
def compute_psd(signal, fs=250):
    """
    Returns frequency and power spectral density
    """
    freqs, psd = welch(signal, fs=fs, nperseg=len(signal))
    return freqs, psd


# -----------------------------
# BAND POWER EXTRACTION
# -----------------------------
def bandpower(freqs, psd, band):
    low, high = BANDS[band]

    idx = np.logical_and(freqs >= low, freqs <= high)

    power = np.trapz(psd[idx], freqs[idx])
    return power


# -----------------------------
# FULL EEG FEATURE PIPELINE
# -----------------------------
def extract_all_bandpowers(signal, fs=250):
    """
    Returns dictionary of all band powers
    """

    freqs, psd = compute_psd(signal, fs)

    results = {}

    total_power = np.trapz(psd, freqs)

    for band in BANDS:
        power = bandpower(freqs, psd, band)

        # relative power (%)
        results[band] = {
            "absolute": float(power),
            "relative": float(power / total_power * 100) if total_power != 0 else 0
        }

    return results