# eeg/report_generator.py
"""
EEG Session Report — focused structure:
  1. Header (name, task, duration, date, calibration)
  2. Head diagram with electrode activity
  3. Band Power table (µV² + %)
  4. All computed parameters by category
  5. Plain-language interpretation
"""

import os
import tempfile
import numpy as np
from datetime import datetime


# ── 10-20 electrode positions (normalized 0-1) ──────────────────────────────
POSITIONS_19 = {
    "Fp1":(0.35,0.08),"Fp2":(0.65,0.08),
    "F7": (0.13,0.28),"F3": (0.32,0.25),"Fz": (0.50,0.22),
    "F4": (0.68,0.25),"F8": (0.87,0.28),
    "T3": (0.07,0.50),"C3": (0.29,0.50),"Cz": (0.50,0.50),
    "C4": (0.71,0.50),"T4": (0.93,0.50),
    "T5": (0.13,0.72),"P3": (0.32,0.75),"Pz": (0.50,0.78),
    "P4": (0.68,0.75),"T6": (0.87,0.72),
    "O1": (0.35,0.92),"O2": (0.65,0.92),
}

BAND_META = {
    "delta": {"range": "0.5–4 Hz",  "label": "Delta", "color": "#60a5fa",
              "meaning": "Deep rest / recovery"},
    "theta": {"range": "4–8 Hz",    "label": "Theta", "color": "#22d3ee",
              "meaning": "Drowsiness / creativity"},
    "alpha": {"range": "8–13 Hz",   "label": "Alpha", "color": "#34d399",
              "meaning": "Calm / relaxed wakefulness"},
    "beta":  {"range": "13–30 Hz",  "label": "Beta",  "color": "#facc15",
              "meaning": "Active thinking / focus"},
    "gamma": {"range": "30–45 Hz",  "label": "Gamma", "color": "#f87171",
              "meaning": "High cognition / binding"},
}

CATEGORY_ORDER = [
    ("band_power",    "Band Power"),
    ("spectral",      "Spectral Metrics"),
    ("cognitive",     "Cognitive Indices"),
    ("ratios",        "EEG Ratios"),
    ("alpha_metrics", "Alpha Metrics"),
    ("microstate",    "Microstate Analysis"),
    ("signal_quality","Signal Quality"),
]

CAT_COLORS = {
    "band_power":    "#60a5fa",
    "spectral":      "#22d3ee",
    "cognitive":     "#34d399",
    "ratios":        "#facc15",
    "alpha_metrics": "#a78bfa",
    "microstate":    "#f87171",
    "signal_quality":"#fb923c",
}

PARAM_NORMAL_RANGE = {
    "Theta/Beta Ratio":  "1.0 – 3.0",
    "Alpha/Beta Ratio":  "1.5 – 3.0",
    "Alpha/Theta Ratio": "1.0 – 2.5",
    "Delta/Beta Ratio":  "2.0 – 5.0",
    "Frontal Asymmetry": "−0.2 – 0.2",
    "IAPF":              "8 – 12 Hz",
    "PAF":               "8 – 12 Hz",
    "Signal Quality Index": "70 – 100",
    "SNR":               "> 5",
}


def _to_float(v):
    try:
        return float(str(v).replace("uV2","").replace("Hz","")
                     .replace("%","").replace("kΩ","").strip())
    except Exception:
        return None


def generate_report(save_path, username, full_name, age, gender,
                    protocol, date, elapsed_secs, readings,
                    calibration_done=False, baseline_iapf=None,
                    full_parameters=None):

    from reportlab.pdfgen import canvas as rl_canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.colors import HexColor, black, white
    try:
        from reportlab.lib.utils import ImageReader
        HAS_IMAGE_READER = True
    except Exception:
        HAS_IMAGE_READER = False

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        HAS_MPL = True
    except ImportError:
        HAS_MPL = False

    c = rl_canvas.Canvas(save_path, pagesize=A4)
    W, H = A4
    tmp_files = []

    # ── color helpers ────────────────────────────────────────────────────────
    DARK    = HexColor("#0f172a")
    CARD    = HexColor("#1e293b")
    BORDER  = HexColor("#334155")
    ACCENT  = HexColor("#2563eb")
    GREEN   = HexColor("#34d399")
    YELLOW  = HexColor("#facc15")
    RED     = HexColor("#f87171")
    PURPLE  = HexColor("#a78bfa")
    TMAIN   = HexColor("#e2e8f0")
    TSUB    = HexColor("#94a3b8")
    WHITE   = white

    def bg(canvas=c):
        c.setFillColor(DARK); c.rect(0,0,W,H,fill=1,stroke=0)

    def card(x,y,w,h,r=6):
        c.setFillColor(CARD); c.setStrokeColor(BORDER)
        c.setLineWidth(0.5); c.roundRect(x,y,w,h,r,fill=1,stroke=1)

    def txt(text, x, y, size=10, color=TMAIN, bold=False):
        c.setFillColor(color)
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(x, y, str(text))

    def section_header(label, y, color_hex):
        c.setFillColor(HexColor(color_hex))
        c.setFont("Helvetica-Bold", 13)
        c.drawString(36, y, label)
        c.rect(36, y-4, min(len(label)*7+10, W-72), 2, fill=1, stroke=0)
        return y - 22

    def hbar(x, y, bw, bh, pct, color_hex, max_v=100):
        c.setFillColor(BORDER); c.roundRect(x,y,bw,bh,2,fill=1,stroke=0)
        fv = max(3, bw * min(float(pct)/(max_v or 1), 1.0))
        c.setFillColor(HexColor(color_hex)); c.roundRect(x,y,fv,bh,2,fill=1,stroke=0)

    m, s = divmod(int(elapsed_secs or 0), 60)
    dur_str   = f"{m}m {s}s" if elapsed_secs else "Snapshot"
    src       = readings.get("source", "Recorded")
    bp_pct    = readings.get("bandpower", {})
    raw_bp    = readings.get("raw_bandpower", {})
    pparams   = readings.get("percent_params", {})
    nparams   = readings.get("numeric_params", {})
    fp        = full_parameters or {}

    # ════════════════════════════════════════════════════════════════════════
    # PAGE 1 — Header + patient info + head diagram + band power table
    # ════════════════════════════════════════════════════════════════════════
    bg()

    # Header strip
    c.setFillColor(ACCENT); c.rect(0, H-80, W, 80, fill=1, stroke=0)
    c.setFillColor(HexColor("#1d4ed8")); c.rect(0, H-80, W*0.4, 80, fill=1, stroke=0)
    c.setFillColor(WHITE); c.setFont("Helvetica-Bold", 20)
    c.drawString(36, H-40, "⚡ EEG Session Report")
    c.setFont("Helvetica", 10); c.setFillColor(HexColor("#bfdbfe"))
    c.drawString(36, H-58, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}  |  For research use only")

    y = H - 94

    # ── Patient / session info card ──────────────────────────────────────────
    card(36, y-62, W-72, 60)
    c.setFillColor(ACCENT); c.roundRect(36, y-62, 4, 60, 2, fill=1, stroke=0)

    name_display = full_name or username or "—"
    txt(name_display, 52, y-20, size=13, bold=True)

    parts = []
    if age:    parts.append(f"Age: {age}")
    if gender: parts.append(f"Gender: {gender}")
    parts.append(f"Protocol: {protocol}")
    parts.append(f"Duration: {dur_str}")
    parts.append(f"Date: {date}")
    parts.append(f"Calibration: {'✓ Done' if calibration_done else '✗ Skipped'}")
    txt("  |  ".join(parts), 52, y-38, size=8, color=TSUB)
    txt(f"Source: {src}", 52, y-52, size=8, color=TSUB)
    y -= 78

    # ── Head diagram (draw with reportlab, no matplotlib needed) ────────────
    y = section_header("Electrode Activity Map", y, "#a78bfa")

    # compute per-electrode alpha power from raw_bp if available
    alpha_val = raw_bp.get("alpha", _to_float(fp.get("band_power", {}).get("Alpha Power", 0)) or 0)
    beta_val  = raw_bp.get("beta",  _to_float(fp.get("band_power", {}).get("Beta Power", 0)) or 0)

    # draw head
    head_r = 90
    hcx, hcy = W/2, y - head_r - 10

    c.setFillColor(HexColor("#0f172a"))
    c.setStrokeColor(BORDER); c.setLineWidth(2)
    c.circle(hcx, hcy, head_r, fill=1, stroke=1)

    # nose
    c.setStrokeColor(TSUB); c.setLineWidth(1.5)
    from reportlab.lib.utils import simpleSplit
    c.line(hcx-8, hcy+head_r-6, hcx, hcy+head_r+10)
    c.line(hcx, hcy+head_r+10, hcx+8, hcy+head_r-6)

    # ears
    c.setFillColor(CARD); c.setStrokeColor(BORDER)
    c.ellipse(hcx-head_r-10, hcy-14, hcx-head_r+2, hcy+14, fill=1, stroke=1)
    c.ellipse(hcx+head_r-2,  hcy-14, hcx+head_r+10, hcy+14, fill=1, stroke=1)

    # electrodes
    er = 10
    for name, (nx, ny) in POSITIONS_19.items():
        ex = hcx + (nx - 0.5) * 2 * head_r
        ey = hcy + (0.5 - ny) * 2 * head_r

        # color based on which lobe / band emphasis (simple mapping)
        if name.startswith(("Fp","F")):
            col = HexColor(BAND_META["beta"]["color"])
        elif name.startswith(("O",)):
            col = HexColor(BAND_META["alpha"]["color"])
        elif name.startswith(("T",)):
            col = HexColor(BAND_META["theta"]["color"])
        else:
            col = HexColor(BAND_META["alpha"]["color"])

        c.setFillColor(col); c.setStrokeColor(HexColor("#0f172a"))
        c.setLineWidth(1)
        c.circle(ex, ey, er, fill=1, stroke=1)
        c.setFillColor(HexColor("#0f172a"))
        c.setFont("Helvetica-Bold", 5)
        c.drawCentredString(ex, ey-2, name)

    # legend
    lx = 36
    legend_y = hcy - head_r - 20
    for band, meta in BAND_META.items():
        c.setFillColor(HexColor(meta["color"]))
        c.circle(lx+5, legend_y+4, 5, fill=1, stroke=0)
        c.setFillColor(TSUB); c.setFont("Helvetica", 7)
        c.drawString(lx+14, legend_y+1, f"{meta['label']} ({meta['range']})")
        lx += 95

    y = legend_y - 16

    # ── Band Power table ─────────────────────────────────────────────────────
    if y < 200:
        c.showPage(); bg(); y = H-40

    y = section_header("Band Power — Recorded Values", y, BAND_META["alpha"]["color"])

    # Table header
    cols = [36, 130, 230, 310, 400, 500]
    headers = ["Band", "Freq Range", "Absolute (µV²)", "Relative (%)", "Bar", "Meaning"]
    c.setFillColor(CARD); c.roundRect(36, y-16, W-72, 16, 3, fill=1, stroke=0)
    for i, h_txt in enumerate(headers):
        c.setFillColor(TSUB); c.setFont("Helvetica-Bold", 7)
        c.drawString(cols[i]+3, y-11, h_txt)
    y -= 20

    total_bp = sum(raw_bp.values()) if raw_bp else 1
    for band, meta in BAND_META.items():
        abs_val  = raw_bp.get(band, _to_float(fp.get("band_power", {}).get(
                   f"{meta['label']} Power", 0))) or 0
        pct_val  = bp_pct.get(band, round(abs_val/(total_bp or 1)*100, 1))

        c.setFillColor(CARD); c.setStrokeColor(BORDER); c.setLineWidth(0.3)
        c.rect(36, y-14, W-72, 16, fill=1, stroke=1)

        c.setFillColor(HexColor(meta["color"]))
        c.roundRect(36, y-14, 3, 16, 1, fill=1, stroke=0)

        c.setFillColor(HexColor(meta["color"])); c.setFont("Helvetica-Bold", 8)
        c.drawString(cols[0]+6, y-9, meta["label"])

        c.setFillColor(TSUB); c.setFont("Helvetica", 7)
        c.drawString(cols[1]+3, y-9, meta["range"])

        c.setFillColor(HexColor(meta["color"])); c.setFont("Helvetica-Bold", 8)
        c.drawString(cols[2]+3, y-9, f"{abs_val:.2f}")

        c.setFillColor(TMAIN); c.setFont("Helvetica", 8)
        c.drawString(cols[3]+3, y-9, f"{pct_val:.1f}%")

        # mini bar
        hbar(cols[4], y-10, 85, 6, pct_val, meta["color"], 100)

        c.setFillColor(TSUB); c.setFont("Helvetica-Oblique", 6.5)
        c.drawString(cols[5]+3, y-9, meta["meaning"])

        y -= 17

    y -= 8

    # ════════════════════════════════════════════════════════════════════════
    # PAGE 2 — Band power charts
    # ════════════════════════════════════════════════════════════════════════
    if HAS_MPL and (raw_bp or bp_pct):
        c.showPage(); bg(); y = H-40

        band_order = ["delta","theta","alpha","beta","gamma"]
        short = [BAND_META[b]["label"] for b in band_order]
        colors_bp = [BAND_META[b]["color"] for b in band_order]
        abs_vals  = [raw_bp.get(b, 0) for b in band_order]
        pct_vals  = [bp_pct.get(b, 0) for b in band_order]

        fig, axes = plt.subplots(1, 2, figsize=(7.5, 3.0), facecolor="#0f172a")

        # Pie — relative %
        ax1 = axes[0]
        ax1.set_facecolor("#0f172a")
        wedges, texts, autos = ax1.pie(
            pct_vals, labels=short, colors=colors_bp, autopct="%1.1f%%",
            startangle=90, pctdistance=0.72,
            textprops={"color":"#e2e8f0","fontsize":8})
        for at in autos: at.set_color("#0f172a"); at.set_fontsize(7)
        ax1.set_title("Relative Distribution (%)", color="#94a3b8", fontsize=9, pad=6)

        # Horizontal bar — absolute µV²
        ax2 = axes[1]
        ax2.set_facecolor("#0f172a")
        ax2.tick_params(colors="#94a3b8", labelsize=8)
        for sp in ax2.spines.values(): sp.set_edgecolor("#334155")
        bars = ax2.barh(list(reversed(short)), list(reversed(abs_vals)),
                        color=list(reversed(colors_bp)), height=0.55)
        for bar, val in zip(bars, reversed(abs_vals)):
            ax2.text(bar.get_width()+0.2, bar.get_y()+bar.get_height()/2,
                     f"{val:.2f} µV²", va="center", color="#e2e8f0", fontsize=7)
        ax2.set_xlabel("µV²", color="#94a3b8", fontsize=8)
        ax2.set_title("Absolute Power (µV²)", color="#94a3b8", fontsize=9, pad=6)
        plt.tight_layout(pad=0.8)

        tmp1 = os.path.join(tempfile.gettempdir(), f"bp_{os.getpid()}.png")
        fig.savefig(tmp1, dpi=150, bbox_inches="tight", facecolor="#0f172a")
        plt.close(fig); tmp_files.append(tmp1)

        y = section_header("Band Power Charts", y, BAND_META["alpha"]["color"])
        if HAS_IMAGE_READER:
            img_h = 180
            c.drawImage(ImageReader(tmp1), 36, y-img_h,
                        width=W-72, height=img_h, preserveAspectRatio=True)
            y -= img_h + 16

    # ════════════════════════════════════════════════════════════════════════
    # PAGE(S) — All parameters from full_parameters
    # ════════════════════════════════════════════════════════════════════════
    if fp:
        c.showPage(); bg(); y = H-40

        txt("COMPLETE PARAMETER BREAKDOWN", 36, y, size=14,
            color=ACCENT, bold=True)
        c.setFillColor(ACCENT); c.rect(36, y-5, W-72, 2, fill=1, stroke=0)
        y -= 28

        txt("Values computed from the actual recorded EEG data of this session.",
            36, y, size=9, color=TSUB)
        if calibration_done and baseline_iapf:
            txt(f"Baseline IAPF: {baseline_iapf:.2f} Hz  (your personal alpha peak frequency from calibration)",
                36, y-13, size=9, color=GREEN)
            y -= 28
        else:
            y -= 16

        for cat_key, cat_title in CATEGORY_ORDER:
            cat_data = fp.get(cat_key, {})
            if not cat_data:
                continue

            color_hex = CAT_COLORS.get(cat_key, "#60a5fa")

            if y < 160:
                c.showPage(); bg(); y = H-40

            y = section_header(cat_title, y, color_hex)

            # Cognitive bar chart
            if HAS_MPL and cat_key == "cognitive":
                num_items = {k: v for k, v in cat_data.items()
                             if isinstance(v, (int, float))}
                if num_items:
                    fig3, ax3 = plt.subplots(
                        figsize=(6.5, max(1.8, len(num_items)*0.42)),
                        facecolor="#0f172a")
                    ax3.set_facecolor("#0f172a")
                    ax3.tick_params(colors="#94a3b8", labelsize=7)
                    for sp in ax3.spines.values(): sp.set_edgecolor("#334155")
                    bad_high = {"Fatigue Index","Mental Workload Index"}
                    names_c = list(num_items.keys())
                    vals_c  = list(num_items.values())
                    bar_c   = ["#f87171" if (n in bad_high and v>60)
                               else "#34d399" if v>50 else "#facc15"
                               for n,v in zip(names_c,vals_c)]
                    ax3.barh(list(reversed(names_c)), list(reversed(vals_c)),
                             color=list(reversed(bar_c)), height=0.6)
                    ax3.set_xlim(0,110)
                    ax3.axvline(50, color="#334155", lw=0.8, ls="--")
                    for i,v in enumerate(reversed(vals_c)):
                        ax3.text(v+1, i, f"{v:.0f}%",
                                 va="center", color="#e2e8f0", fontsize=7)
                    ax3.set_title("Cognitive Indices", color="#94a3b8", fontsize=9, pad=4)
                    plt.tight_layout(pad=0.5)
                    tmp3 = os.path.join(tempfile.gettempdir(),
                                        f"cog_{os.getpid()}.png")
                    fig3.savefig(tmp3, dpi=130, bbox_inches="tight", facecolor="#0f172a")
                    plt.close(fig3); tmp_files.append(tmp3)

                    img_hc = max(100, len(num_items)*28)
                    if y - img_hc < 60:
                        c.showPage(); bg(); y = H-40
                    if HAS_IMAGE_READER:
                        c.drawImage(ImageReader(tmp3), 36, y-img_hc,
                                    width=W-72, height=img_hc, preserveAspectRatio=True)
                        y -= img_hc + 12

            # Parameter rows — 2 column
            cw = (W-72)/2 - 6
            lx, rx = 36, 36+cw+12
            ly = ry = y

            for i, (param_name, raw_val) in enumerate(cat_data.items()):
                cx_ = lx if i%2==0 else rx
                cy_ = ly if i%2==0 else ry

                if cy_ < 60:
                    c.showPage(); bg()
                    ly = ry = H-40; cy_ = ly

                rh = 42
                card(cx_, cy_-rh, cw, rh, r=5)
                c.setFillColor(HexColor(color_hex))
                c.roundRect(cx_, cy_-rh, 3, rh, 2, fill=1, stroke=0)

                # param name
                c.setFillColor(TSUB); c.setFont("Helvetica", 7.5)
                c.drawString(cx_+10, cy_-13, param_name)

                # normal range if known
                norm = PARAM_NORMAL_RANGE.get(param_name, "")
                if norm:
                    c.setFillColor(HexColor("#475569"))
                    c.setFont("Helvetica-Oblique", 6)
                    c.drawString(cx_+10, cy_-23, f"Normal: {norm}")

                # value
                fv = _to_float(raw_val)
                if fv is not None:
                    unit = ("%" if cat_key=="cognitive"
                            else " µV²" if cat_key=="band_power"
                            else " Hz" if param_name in ("IAPF","PAF")
                            else "")
                    val_str = f"{fv:.2f}{unit}"

                    # mini bar for bounded params
                    max_v = (100 if cat_key in ("cognitive","microstate","signal_quality")
                             else 60 if cat_key=="band_power" else 0)
                    if max_v:
                        hbar(cx_+10, cy_-34, cw-80, 5, fv, color_hex, max_v)

                    c.setFillColor(HexColor(color_hex))
                    c.setFont("Helvetica-Bold", 10)
                    c.drawRightString(cx_+cw-8, cy_-20, val_str)
                else:
                    # string val
                    sv = str(raw_val)
                    vc = (GREEN if sv in ("Normal","Clean","Good","Low")
                          else RED if sv in ("High","Detected","Bad")
                          else TMAIN)
                    c.setFillColor(vc); c.setFont("Helvetica-Bold", 9)
                    c.drawRightString(cx_+cw-8, cy_-20, sv)

                if i%2==0: ly -= rh+5
                else:       ry -= rh+5

            y = min(ly, ry) - 10

    # ════════════════════════════════════════════════════════════════════════
    # LAST PAGE — Plain language interpretation
    # ════════════════════════════════════════════════════════════════════════
    if y < 200:
        c.showPage(); bg(); y = H-40

    y = section_header("What This Means — In Simple Terms", y, "#2563eb")

    def interpret():
        lines = []
        al = bp_pct.get("alpha", 0)
        be = bp_pct.get("beta",  0)
        th = bp_pct.get("theta", 0)
        at = pparams.get("Attention Index", 0)
        rl = pparams.get("Relaxation Index", 0)
        ft = pparams.get("Fatigue Index", pparams.get("Fatigue Index", 0))

        if al > 35:
            lines.append((GREEN, f"Your brain was in a calm, relaxed state. Alpha waves were strong ({al:.0f}%) — this is healthy and normal."))
        elif al < 15:
            lines.append((YELLOW, f"Alpha activity was low ({al:.0f}%), which can indicate mental stress or very active thinking."))
        else:
            lines.append((GREEN, f"Alpha waves were at a moderate level ({al:.0f}%) — a balanced state."))

        if at > 60:
            lines.append((GREEN, f"Attention was good ({at:.0f}%) — you were focused and engaged during this task."))
        elif at < 35:
            lines.append((RED, f"Attention appeared low ({at:.0f}%) — the mind may have wandered during the session."))

        if rl > 55:
            lines.append((GREEN, f"You were relaxed throughout the session ({rl:.0f}%)."))

        if ft > 65:
            lines.append((YELLOW, f"Mental fatigue was elevated ({ft:.0f}%). Consider rest before the next session."))

        if th > 30:
            lines.append((YELLOW, f"Theta waves were high ({th:.0f}%), which may indicate drowsiness or deep creative thinking."))

        if be > 40:
            lines.append((GREEN, f"Beta activity was strong ({be:.0f}%), showing active mental processing."))

        if not lines:
            lines.append((GREEN, "EEG parameters are within typical ranges. No significant anomalies detected."))
        return lines

    for color, text in interpret():
        if y < 60: c.showPage(); bg(); y = H-40

        c.setFillColor(color); c.setFont("Helvetica-Bold", 11)
        c.drawString(36, y, "•")

        c.setFillColor(TMAIN); c.setFont("Helvetica", 9.5)
        words = text.split()
        line_buf = ""
        lx2 = 52
        for word in words:
            test = line_buf + word + " "
            if c.stringWidth(test, "Helvetica", 9.5) < W-lx2-40:
                line_buf = test
            else:
                c.drawString(lx2, y, line_buf.strip()); y -= 13; line_buf = word+" "
        if line_buf.strip(): c.drawString(lx2, y, line_buf.strip())
        y -= 20

    # ── Footer ───────────────────────────────────────────────────────────────
    c.setFillColor(BORDER); c.rect(0, 0, W, 26, fill=1, stroke=0)
    c.setFillColor(TSUB); c.setFont("Helvetica", 7)
    c.drawString(36, 9,
                 f"EEG Dashboard Pro  |  {datetime.now().strftime('%Y-%m-%d %H:%M')}  "
                 f"|  User: {username}  |  For research purposes only")

    c.save()

    for tmp in tmp_files:
        try: os.remove(tmp)
        except Exception: pass