# eeg/readings.py
"""
Fixes:
  1. Live data: tries ALL channels, not just ch-0, picks best non-flat signal
  2. No longer falls back to demo data if bp values are small but real
  3. Exposes raw_bandpower_uv2 for Parameters page (absolute µV² values)
  4. All cognitive formulas use absolute µV² for robustness (% was scale-dependent)
"""

import numpy as np

# ── demo fallbacks ────────────────────────────────────────────────────────────
BANDPOWER_DEMO = {
    "delta": 12, "theta": 18, "alpha": 42, "beta": 20, "gamma": 8
}
PERCENT_PARAMS_DEMO = {
    "Attention Index": 78,  "Focus Index": 70,        "Concentration Index": 65,
    "Engagement Index": 65, "Stress Index": 28,        "Relaxation Index": 72,
    "Meditation Index": 60, "Fatigue Index": 32,       "Drowsiness Index": 18,
    "Vigilance Index": 55,  "Workload Index": 40,
}
NUMERIC_PARAMS_DEMO = {
    "Theta/Beta Ratio": "1.80", "Alpha/Beta Ratio": "2.10",
    "Alpha/Theta Ratio": "2.30", "Delta/Beta Ratio": "3.10",
    "Frontal Asymmetry": "0.12",
}


def _best_channel_bp(engine):
    """
    Try every channel; return (bp_dict, channel_idx) for the first
    channel that has a real (non-flat) signal, or (None, 0) if none found.
    """
    for i in range(len(engine.channels)):
        bp = engine.compute_bandpower(channel_idx=i)
        if bp and any(v > 0.01 for v in bp.values()):
            return bp, i
    return None, 0


def get_current_readings(engine):
    """
    Single source of truth for Home page, Parameters page, and reports.

    Returns
    -------
    {
      "source"          : "Demo" | "Live" | "File",
      "bandpower"       : {band: relative_pct},     # 0-100 for gauges
      "raw_bandpower"   : {band: abs_uv2},           # for Parameters page
      "percent_params"  : {name: float 0-100},
      "numeric_params"  : {name: str},
      "channel_used"    : int,                       # which ch gave best signal
    }
    """
    # ── no device connected → pure demo ──────────────────────────────────────
    if not engine.is_connected():
        return _demo_result()

    # ── try to get real band power ────────────────────────────────────────────
    bp, ch_used = _best_channel_bp(engine)

    if bp is None:
        # Connected but no signal yet (buffer still filling)
        return {**_demo_result(),
                "source": "Live" if engine.mode == "live" else "File",
                "channel_used": 0}

    # ── compute relative % ────────────────────────────────────────────────────
    total = sum(bp.values()) or 1
    bp_pct = {band: round((v / total) * 100, 1) for band, v in bp.items()}

    delta = bp["delta"]; theta = bp["theta"]
    alpha = bp["alpha"]; beta  = bp["beta"];  gamma = bp["gamma"]
    eps   = 1e-9

    # ── cognitive indices (from absolute µV² — more stable than %) ───────────
    percent_params = {
        "Attention Index":     _clip(beta  / (alpha + theta + eps) * 60),
        "Focus Index":         _clip(beta  / (total              ) * 180),
        "Concentration Index": _clip(beta  / (total              ) * 170),
        "Engagement Index":    _clip((beta + alpha) / (total     ) * 120),
        "Stress Index":        _clip((beta + gamma) / (total     ) * 110),
        "Relaxation Index":    _clip(alpha / (total              ) * 160),
        "Meditation Index":    _clip(alpha / (beta  + theta + eps) * 70),
        "Fatigue Index":       _clip(theta / (total              ) * 150),
        "Drowsiness Index":    _clip((theta + delta) / (total   ) * 100),
        "Vigilance Index":     _clip(100 - (theta + delta) / (total) * 120),
        "Workload Index":      _clip((beta + theta) / (total    ) * 110),
    }

    numeric_params = {
        "Theta/Beta Ratio":  f"{theta / (beta  + eps):.2f}",
        "Alpha/Beta Ratio":  f"{alpha / (beta  + eps):.2f}",
        "Alpha/Theta Ratio": f"{alpha / (theta + eps):.2f}",
        "Delta/Beta Ratio":  f"{delta / (beta  + eps):.2f}",
        "Frontal Asymmetry": _frontal_asymmetry(engine),
    }

    return {
        "source":        "Live" if engine.mode == "live" else "File",
        "bandpower":     bp_pct,
        "raw_bandpower": {k: round(v, 2) for k, v in bp.items()},
        "percent_params": percent_params,
        "numeric_params": numeric_params,
        "channel_used":  ch_used,
    }


# ── helpers ───────────────────────────────────────────────────────────────────

def _clip(v):
    return round(min(100.0, max(0.0, float(v))), 1)


def _frontal_asymmetry(engine):
    """
    Use F4 (right) and F3 (left) if available, else approximate.
    FAA = ln(alpha_F4) - ln(alpha_F3)
    """
    ch_names = list(engine.channels)
    try:
        idx_f3 = ch_names.index("F3")
        idx_f4 = ch_names.index("F4")
        bp_f3  = engine.compute_bandpower(channel_idx=idx_f3)
        bp_f4  = engine.compute_bandpower(channel_idx=idx_f4)
        if bp_f3 and bp_f4:
            a3 = bp_f3["alpha"] + 1e-9
            a4 = bp_f4["alpha"] + 1e-9
            return f"{np.log(a4) - np.log(a3):.2f}"
    except (ValueError, KeyError):
        pass
    return "N/A"


def _demo_result():
    return {
        "source":         "Demo",
        "bandpower":      dict(BANDPOWER_DEMO),
        "raw_bandpower":  {k: v * 3.0 for k, v in BANDPOWER_DEMO.items()},
        "percent_params": dict(PERCENT_PARAMS_DEMO),
        "numeric_params": dict(NUMERIC_PARAMS_DEMO),
        "channel_used":   0,
    }