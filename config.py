# config.py

APP_NAME = "EEG Dashboard Pro"

# -------------------------
# USER ROLES
# -------------------------
ROLES = {
    "RESEARCHER": "researcher",
    "STUDENT": "student"
}

# -------------------------
# CHANNEL CONFIGURATION
# -------------------------
CHANNEL_SETS = {
    "19": [
        "Fp1", "Fp2", "F7", "F3", "Fz", "F4", "F8",
        "T3", "C3", "Cz", "C4", "T4",
        "T5", "P3", "Pz", "P4", "T6", "O1", "O2"
    ],
    "32": [
        "Fp1", "Fp2", "F7", "F3", "Fz", "F4", "F8",
        "FC5", "FC1", "FC2", "FC6",
        "T7", "C3", "Cz", "C4", "T8",
        "CP5", "CP1", "CP2", "CP6",
        "P7", "P3", "Pz", "P4", "P8",
        "O1", "O2",
        "F9", "F10",
        "AF3", "AF4", "POz"
    ]
}

# -------------------------
# LSL CONFIGURATION
# -------------------------
LSL_STREAM_NAME = "EEG"
LSL_STREAM_TYPE = "EEG"

# -------------------------
# SIGNAL PROCESSING
# -------------------------
SAMPLE_RATE = 250  # default EEG sampling rate

BANDS = {
    "delta": (0.5, 4),
    "theta": (4, 8),
    "alpha": (8, 13),
    "beta": (13, 30),
    "gamma": (30, 45)
}

# -------------------------
# EXPORT FORMATS
# -------------------------
EXPORT_FORMATS = ["csv", "xlsx", "fdt", "set", "edf"]

# -------------------------
# ACCESS CONTROL
# -------------------------
ACCESS_RIGHTS = {
    "researcher": {
        "raw_eeg": True,
        "export": True,
        "cognitive": True,
        "reports": True,
        "upload": True
    },
    "student": {
        "raw_eeg": False,
        "export": False,
        "cognitive": True,
        "reports": True,
        "upload": True
    }
}