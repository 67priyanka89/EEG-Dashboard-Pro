# eeg/file_loader.py

import numpy as np
import os


def load_eeg_file(filepath):
    ext = os.path.splitext(filepath)[1].lower()

    if ext == ".set":
        import mne
        raw = mne.io.read_raw_eeglab(filepath, preload=True, verbose=False)
        return raw.get_data(), raw.ch_names, raw.info["sfreq"]

    elif ext == ".edf":
        import mne
        raw = mne.io.read_raw_edf(filepath, preload=True, verbose=False)
        return raw.get_data(), raw.ch_names, raw.info["sfreq"]

    elif ext == ".csv":
        import csv
        with open(filepath, "r") as f:
            reader = csv.reader(f)
            header = next(reader)
            rows = list(reader)
        data = np.array(rows, dtype=float).T
        return data, header, 250

    else:
        raise ValueError(f"Unsupported: {ext}")


def get_file_info(filepath):
    data, channels, sfreq = load_eeg_file(filepath)
    return {
        "channels": len(channels),
        "channel_names": channels,
        "samples": data.shape[1],
        "sample_rate": sfreq,
        "duration_sec": round(data.shape[1] / sfreq, 2)
    }