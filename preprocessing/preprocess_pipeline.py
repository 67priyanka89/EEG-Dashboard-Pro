# preprocessing/preprocess_pipeline.py

import numpy as np
from scipy.signal import butter, filtfilt


# -----------------------------
# BASIC FILTERS
# -----------------------------

def bandpass_filter(data, low=1, high=45, fs=250, order=4):
    nyq = 0.5 * fs
    low = low / nyq
    high = high / nyq

    b, a = butter(order, [low, high], btype='band')

    return filtfilt(b, a, data)


def notch_filter(data, fs=250, freq=50):
    # simple notch using band-stop approximation
    nyq = 0.5 * fs
    low = (freq - 1) / nyq
    high = (freq + 1) / nyq

    b, a = butter(2, [low, high], btype='bandstop')

    return filtfilt(b, a, data)


# -----------------------------
# ARTIFACT REMOVAL (BASIC VERSION)
# -----------------------------

def remove_artifacts(data):
    """
    Simple artifact clipping (future: ICA upgrade)
    """
    data = np.clip(data, -100, 100)
    return data


# -----------------------------
# FULL PIPELINE
# -----------------------------

def preprocess_eeg(raw_signal, fs=250):
    """
    Input: raw EEG signal
    Output: clean EEG signal
    """

    # Step 1: remove spikes
    signal = remove_artifacts(raw_signal)

    # Step 2: bandpass filter
    signal = bandpass_filter(signal, fs=fs)

    # Step 3: notch filter (50Hz noise removal)
    signal = notch_filter(signal, fs=fs)

    return signal


# -----------------------------
# QUALITY SCORE (IMPORTANT)
# -----------------------------

def signal_quality(raw, clean):
    noise = np.mean(np.abs(raw - clean))
    score = max(0, 100 - noise)

    return float(score)