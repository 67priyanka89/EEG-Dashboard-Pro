# eeg/file_exporter.py

import numpy as np
import csv


def export_to_csv(data, channel_names, filepath):
    """
    data shape: (n_channels, n_samples)
    Saves as CSV with channels as columns.
    """
    with open(filepath, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(channel_names)
        writer.writerows(data.T)  # transpose: rows = samples, cols = channels
    return filepath


def export_to_edf(data, channel_names, sfreq, filepath):
    """
    data shape: (n_channels, n_samples), values in volts (MNE convention).
    """
    import mne
    info = mne.create_info(ch_names=channel_names, sfreq=sfreq, ch_types="eeg")
    raw = mne.io.RawArray(data, info, verbose=False)
    mne.export.export_raw(filepath, raw, fmt="edf", overwrite=True)
    return filepath


def export_to_set(data, channel_names, sfreq, filepath):
    """
    Saves as EEGLAB .set/.fdt pair.
    filepath should end in .set — MNE creates the matching .fdt automatically.
    """
    import mne
    info = mne.create_info(ch_names=channel_names, sfreq=sfreq, ch_types="eeg")
    raw = mne.io.RawArray(data, info, verbose=False)
    mne.export.export_raw(filepath, raw, fmt="eeglab", overwrite=True)
    return filepath
