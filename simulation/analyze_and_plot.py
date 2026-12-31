import os
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SIM_DIR = os.path.dirname(os.path.abspath(__file__))


def load_dat(filename):
    path = os.path.join(SIM_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        header = f.readline().strip().split()
    data = np.loadtxt(path, skiprows=1)
    return header, data


def analyze_2l_3l_4l():
    _, d2 = load_dat("sim1a_2level.dat")
    _, d3 = load_dat("sim1b_3level.dat")
    _, d4 = load_dat("sim1c_4level.dat")

    # Steady-state window: last 2 full switching cycles (4.96ms to 5.00ms)
    t_start = 4.96e-3
    t_end = 5.00e-3

    # Columns for sim1a: time, v(sw), i(VLsense), v(vbus,sw), v(out)
    # Columns for sim1b: time, v(sw), i(VLsense), v(n1,n3), v(vbus,n1), v(n1,sw), v(out)
    # Columns for sim1c: time, v(sw), i(VLsense), v(n1,n5), v(n2,n4), v(vbus,n1), v(out)
    def stats(d, i_col, vds_col, vout_col):
        mask = (d[:, 0] >= t_start) & (d[:, 0] <= t_end)
        il = d[mask, i_col]
        vds = d[mask, vds_col]
        vout = d[mask, vout_col]
        return {
            "V_out_avg": float(np.mean(vout)),
            "I_L_avg": float(np.mean(il)),
            "dI_L_pp": float(np.max(il) - np.min(il)),
            "V_DS_max": float(np.max(vds)),
            "V_SW_max": float(np.max(d[mask, 1])),
        }

    s2 = stats(d2, 2, 3, 4)
    s3 = stats(d3, 2, 4, 6)
    m3 = (d3[:, 0] >= t_start) & (d3[:, 0] <= t_end)
    s3["V_Cfly_avg"] = float(np.mean(d3[m3, 3]))
    s3["V_Cfly_pp"] = float(np.max(d3[m3, 3]) - np.min(d3[m3, 3]))

    s4 = stats(d4, 2, 5, 6)
    m4 = (d4[:, 0] >= t_start) & (d4[:, 0] <= t_end)
    s4["V_Cfly2_avg"] = float(np.mean(d4[m4, 3]))
    s4["V_Cfly1_avg"] = float(np.mean(d4[m4, 4]))

    # Plot Fig 1
    plt.rcParams.update({"font.size": 9.5, "axes.grid": True, "grid.alpha": 0.3})
    fig = plt.figure(figsize=(12.6, 8.8), dpi=180)
    gs = fig.add_gridspec(3, 2, width_ratios=[2.15, 1.0], hspace=0.45, wspace=0.26)

    # Row 1: V_SW
    ax1 = fig.add_subplot(gs[0, 0])
    for label, d, col_sw, color, ls in [
        ("2-Level (50 kHz)", d2, 1, "#64748b", "--"),
        ("3-Level (feff = 100 kHz)", d3, 1, "#2563eb", "-"),
        ("4-Level (feff = 150 kHz)", d4, 1, "#16a34a", "-"),
    ]:
        m = (d[:, 0] >= t_start) & (d[:, 0] <= t_end)
        ax1.plot((d[m, 0] - t_start) * 1e6, d[m, col_sw], label=label, color=color, linestyle=ls, linewidth=1.6)
    ax1.set_title("Switch-Node Voltage V_SW (400V -> ~98V, D=0.25, fsw=50kHz)")
    ax1.set_ylabel("V_SW (V)")
    ax1.set_xlim(0, 40)
    ax1.set_ylim(-25, 445)
    ax1.legend(loc="upper right", fontsize=8.5, framealpha=0.92)

    # Row 2: I_L
    ax2 = fig.add_subplot(gs[1, 0])
    for label, d, color, ls in [
        (f"2L: dI_L = {s2['dI_L_pp']:.2f} A", d2, "#64748b", "--"),
        (f"3L: dI_L = {s3['dI_L_pp']:.2f} A", d3, "#2563eb", "-"),
        (f"4L: dI_L = {s4['dI_L_pp']:.2f} A", d4, "#16a34a", "-"),
    ]:
        m = (d[:, 0] >= t_start) & (d[:, 0] <= t_end)
        ax2.plot((d[m, 0] - t_start) * 1e6, d[m, 2], label=label, color=color, linestyle=ls, linewidth=1.8)
    ax2.set_title("Inductor Current Waveform I_L (L = 100 uH, I_avg ~ 9.9 A)")
    ax2.set_ylabel("I_L (A)")
    ax2.set_xlim(0, 40)
    ax2.set_ylim(0, 21)
    ax2.legend(loc="upper right", fontsize=8.5, framealpha=0.92)

    # Row 3: V_DS1 switch voltage stress
    ax3 = fig.add_subplot(gs[2, 0])
    for label, d, vcol, color, ls in [
        (f"2L S1 Stress (max {s2['V_DS_max']:.1f} V)", d2, 3, "#64748b", "--"),
        (f"3L S1 Stress (max {s3['V_DS_max']:.1f} V)", d3, 4, "#2563eb", "-"),
        (f"4L S1 Stress (max {s4['V_DS_max']:.1f} V)", d4, 5, "#16a34a", "-"),
    ]:
        m = (d[:, 0] >= t_start) & (d[:, 0] <= t_end)
        ax3.plot((d[m, 0] - t_start) * 1e6, d[m, vcol], label=label, color=color, linestyle=ls, linewidth=1.6)
    ax3.set_title("Top Switch Blocking Voltage Stress V_DS1")
    ax3.set_xlabel("Time (us) [Steady-State 2 Switching Cycles: 4.96 - 5.00 ms]")
    ax3.set_ylabel("V_DS1 (V)")
    ax3.set_xlim(0, 40)
    ax3.set_ylim(-25, 445)
    ax3.legend(loc="upper right", fontsize=8.5, framealpha=0.92)

    # Right column: Bar comparisons
    tops = ["2-Level", "3-Level", "4-Level"]
    colors = ["#64748b", "#2563eb", "#16a34a"]

    ax_b1 = fig.add_subplot(gs[0, 1])
    vals_i = [s2["dI_L_pp"], s3["dI_L_pp"], s4["dI_L_pp"]]
    bars = ax_b1.bar(tops, vals_i, color=colors, width=0.52)
    ax_b1.set_title("SPICE Inductor Ripple dI_L,pp (A)")
    ax_b1.set_ylim(0, max(vals_i) * 1.24)
    for b, v in zip(bars, vals_i):
        ax_b1.text(b.get_x() + b.get_width() / 2, v + max(vals_i) * 0.03, f"{v:.2f} A", ha="center", va="bottom", fontsize=9, fontweight="bold")

    ax_b2 = fig.add_subplot(gs[1, 1])
    vals_v = [s2["V_DS_max"], s3["V_DS_max"], s4["V_DS_max"]]
    bars2 = ax_b2.bar(tops, vals_v, color=colors, width=0.52)
    ax_b2.set_title("SPICE Switch Stress V_DS,max (V)")
    ax_b2.set_ylim(0, max(vals_v) * 1.24)
    for b, v in zip(bars2, vals_v):
        ax_b2.text(b.get_x() + b.get_width() / 2, v + max(vals_v) * 0.03, f"{v:.1f} V", ha="center", va="bottom", fontsize=9, fontweight="bold")

    ax_b3 = fig.add_subplot(gs[2, 1])
    feff = [50, 100, 150]
    bars3 = ax_b3.bar(tops, feff, color=colors, width=0.52)
    ax_b3.set_title("Effective Inductor Freq f_eff (kHz)")
    ax_b3.set_ylim(0, 185)
    for b, v in zip(bars3, feff):
        ax_b3.text(b.get_x() + b.get_width() / 2, v + 5, f"{v} kHz", ha="center", va="bottom", fontsize=9, fontweight="bold")

    fig.suptitle("ngspice-47 Real SPICE Comparison: 2-Level vs 3-Level vs 4-Level (400V -> 100V, D=0.25)", fontsize=12.5, fontweight="bold", y=0.97)
    fig.savefig(os.path.join(SIM_DIR, "fig1_2L_3L_4L_spice_comparison.png"), bbox_inches="tight")
    plt.close(fig)
    return s2, s3, s4


def analyze_precharge_balancing():
    _, du = load_dat("sim2a_unprecharged.dat")
    _, db = load_dat("sim2b_balancing.dat")
    _, d3 = load_dat("sim1b_3level.dat")

    # sim2a: time, v(n1,n3)=V_Cfly, v(vbus,n1)=V_DS1, v(n3)=V_DS4, i(VLsense)
    peak_vds1_unpre = float(np.max(du[:, 2]))
    peak_vds4_unpre = float(np.max(du[:, 3]))
    peak_il_unpre = float(np.max(du[:, 4]))
    m3 = d3[:, 0] >= 4.96e-3
    peak_vds1_pre = float(np.max(d3[m3, 4]))

    # sim2b: time, v(n1,n3), v(vbus,n1), v(n3), v(out)
    vcf_start = float(db[0, 1])
    vcf_end = float(np.mean(db[db[:, 0] >= 7.8e-3, 1]))

    # Compute cycle-by-cycle ripple envelope + smooth moving-average centerline for sim2b (fsw=25kHz, Tsw=40us)
    t_u = np.linspace(0.0, 8e-3, 40001)
    v_u = np.interp(t_u, db[:, 0], db[:, 1])
    n_cycles = 200
    pts_per_cyc = 200
    v_cyc = v_u[:-1].reshape(n_cycles, pts_per_cyc)
    t_cyc_ms = t_u[:-1].reshape(n_cycles, pts_per_cyc).mean(axis=1) * 1e3
    vmin = v_cyc.min(axis=1)
    vmax = v_cyc.max(axis=1)
    vavg = v_cyc.mean(axis=1)

    # Smooth 3-cycle moving average after initial startup step, anchored at t=0 (120V)
    kernel = np.ones(5) / 5.0
    v_smooth = np.convolve(np.pad(vavg, (2, 2), mode="edge"), kernel, mode="valid")
    t_line_ms = np.concatenate(([0.0], t_cyc_ms))
    v_line = np.concatenate(([vcf_start], v_smooth))

    plt.rcParams.update({"font.size": 9.5, "axes.grid": True, "grid.alpha": 0.3})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 4.6), dpi=180)

    # Left: Full 300 us un-precharged startup vs 200V nominal
    ax1.plot(du[:, 0] * 1e6, du[:, 2], color="#dc2626", linewidth=1.45, label=f"Un-precharged S1 V_DS (Peak {peak_vds1_unpre:.1f} V)")
    ax1.plot(du[:, 0] * 1e6, du[:, 3], color="#f59e0b", linewidth=1.15, alpha=0.80, label=f"Un-precharged S4 V_DS (Peak {peak_vds4_unpre:.1f} V)")
    ax1.axhline(200, color="#16a34a", linestyle="--", linewidth=1.6, label=f"Pre-charged Nominal ({peak_vds1_pre:.1f} V max)")
    ax1.set_title("3-Level Un-Precharged Startup (0 - 300 us, C_fly(0) = 0 V)")
    ax1.set_xlabel("Time (us)")
    ax1.set_ylabel("Switch Voltage V_DS (V)")
    ax1.set_xlim(0, 300)
    ax1.set_ylim(-20, 540)
    ax1.legend(loc="upper right", fontsize=8.3, framealpha=0.94)

    # Right: Translucent ripple envelope + smooth moving-average centerline
    ax2.fill_between(t_cyc_ms, vmin, vmax, color="#3b82f6", alpha=0.22, label="Switching Ripple Envelope (25 kHz)")
    ax2.plot(t_line_ms, v_line, color="#1d4ed8", linewidth=2.2, label=f"Moving-Avg V_Cfly(t): {vcf_start:.1f} V -> {vcf_end:.1f} V")
    ax2.axhline(200, color="#16a34a", linestyle="--", linewidth=1.5, label="Target V_bus/2 = 200.0 V")
    ax2.set_title(f"3-Level Natural Balancing (8 ms: {vcf_start:.1f} V -> {vcf_end:.1f} V)")
    ax2.set_xlabel("Time (ms)")
    ax2.set_ylabel("Flying Cap Voltage V_Cfly (V)")
    ax2.set_xlim(0, 8.0)
    ax2.set_ylim(110, 240)
    ax2.legend(loc="lower right", fontsize=8.3, framealpha=0.92)

    fig.suptitle("ngspice-47 3-Level Flying Cap Startup Pre-Charge & Natural Balancing Verification", fontsize=12, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(os.path.join(SIM_DIR, "fig2_3L_precharge_and_balancing.png"), bbox_inches="tight")
    plt.close(fig)
    return {
        "peak_vds1_unpre": peak_vds1_unpre,
        "peak_vds4_unpre": peak_vds4_unpre,
        "peak_vds1_pre": peak_vds1_pre,
        "peak_il_unpre": peak_il_unpre,
        "vcf_start": vcf_start,
        "vcf_end_8ms": vcf_end,
    }


def pfc_metrics(t, vac, ig):
    # Steady state 2nd cycle: [20ms, 40ms)
    N = 1024
    t_uni = np.linspace(0.02, 0.04, N, endpoint=False)
    v_u = np.interp(t_uni, t, vac)
    i_u = np.interp(t_uni, t, ig)

    V_fft = np.fft.rfft(v_u) * (2.0 / N)
    I_fft = np.fft.rfft(i_u) * (2.0 / N)
    v1 = V_fft[1]
    i1 = I_fft[1]
    i1_mag = float(np.abs(i1))
    phi1 = float(np.angle(i1) - np.angle(v1))
    cos_phi1 = float(np.cos(phi1))

    harm_pct = {}
    sum_sq = 0.0
    for h in range(2, 26):
        mag = float(np.abs(I_fft[h]))
        sum_sq += mag * mag
        if h <= 13:
            harm_pct[f"H{h}"] = (mag / i1_mag) * 100.0
    thd_ratio = np.sqrt(sum_sq) / i1_mag
    ithd_pct = float(thd_ratio * 100.0)
    pf = float(cos_phi1 / np.sqrt(1.0 + thd_ratio * thd_ratio))
    irms = float(np.sqrt(np.mean(i_u * i_u)))
    return {
        "I_rms": irms,
        "I1_pk": i1_mag,
        "iTHD_pct": ithd_pct,
        "cos_phi1": cos_phi1,
        "PF": pf,
        "harmonics_pct": harm_pct,
        "t_ms": (t_uni - 0.02) * 1e3,
        "v_u": v_u,
        "i_u": i_u,
    }


def analyze_pfc():
    _, dp = load_dat("sim3_pfc_ithd.dat")
    t = dp[:, 0]
    vac = dp[:, 1]
    ib = dp[:, 2]
    ia = dp[:, 3]

    mb = pfc_metrics(t, vac, ib)
    ma = pfc_metrics(t, vac, ia)

    plt.rcParams.update({"font.size": 9.5, "axes.grid": True, "grid.alpha": 0.3})
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11.4, 7.4), dpi=180)

    # Top: Waveforms
    ax1_v = ax1.twinx()
    l_vac = ax1_v.plot(mb["t_ms"], mb["v_u"], color="#94a3b8", linestyle=":", linewidth=1.3, label="Vac (230 Vrms, 50 Hz)")
    ax1_v.set_ylabel("AC Voltage (V)", color="#64748b")
    ax1_v.set_ylim(-420, 420)
    ax1_v.grid(False)

    l_ib = ax1.plot(mb["t_ms"], mb["i_u"], color="#dc2626", linewidth=1.6, label=f"Before (2L Baseline): iTHD={mb['iTHD_pct']:.2f}%, PF={mb['PF']:.4f}")
    l_ia = ax1.plot(ma["t_ms"], ma["i_u"], color="#16a34a", linewidth=1.9, label=f"After (3L + Mitigation): iTHD={ma['iTHD_pct']:.2f}%, PF={ma['PF']:.4f}")
    zc = ax1.axvspan(9.2, 10.8, color="#f59e0b", alpha=0.16, label="Zero-Crossing Window")
    ax1.set_title("230VAC / 50Hz Server PFC at 20% Light Load (600W / 3kW M-CRPS): Grid Current Waveform")
    ax1.set_xlabel("Time in 1 Line Cycle (ms)")
    ax1.set_ylabel("Grid Current I_ac (A)")
    ax1.set_xlim(0, 20)
    ax1.set_ylim(-5.2, 5.2)

    lines = l_ib + l_ia + l_vac + [zc]
    labels = [l.get_label() for l in lines]
    ax1.legend(lines, labels, loc="upper right", fontsize=8.3, framealpha=0.92)

    # Bottom: H2-H13 Spectrum
    hs = [f"H{h}" for h in range(2, 14)]
    x = np.arange(len(hs))
    wb = 0.38
    yb = [mb["harmonics_pct"][h] for h in hs]
    ya = [ma["harmonics_pct"][h] for h in hs]
    b1 = ax2.bar(x - wb / 2, yb, width=wb, color="#dc2626", alpha=0.86, label="Before (2L Uncompensated)")
    b2 = ax2.bar(x + wb / 2, ya, width=wb, color="#16a34a", alpha=0.90, label="After (3L + Virtual Cx + Adaptive DT + ZC Comp)")
    for rect, val in zip(b1, yb):
        if val > 0.5:
            ax2.text(rect.get_x() + rect.get_width() / 2, val + 0.18, f"{val:.1f}%", ha="center", va="bottom", fontsize=7.5, color="#991b1b", fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(hs)
    ax2.set_ylim(0, max(yb) * 1.18)
    ax2.set_ylabel("Harmonic / H1 (%)")
    ax2.set_title("Input Current Harmonic Spectrum (H2 - H13) | M-CRPS 20% Load Limit: iTHD < 7.5%, PF >= 0.96")
    ax2.legend(loc="upper right", fontsize=8.5, framealpha=0.92)

    fig.tight_layout()
    fig.savefig(os.path.join(SIM_DIR, "fig3_pfc_ithd_before_after.png"), bbox_inches="tight")
    plt.close(fig)

    for k in ["t_ms", "v_u", "i_u"]:
        mb.pop(k)
        ma.pop(k)
    return mb, ma


def verify_bounds(s2, s3, s4, p2, mb, ma):
    checks = []
    for name, s in [("2L", s2), ("3L", s3), ("4L", s4)]:
        vds = s["V_DS_max"]
        vout = s["V_out_avg"]
        if not np.isfinite(vds) or vds <= 0 or vds > 500.0:
            checks.append(f"{name} V_DS_max out of physical bounds (0, 500V]: {vds}")
        if not np.isfinite(vout) or abs(vout - 100.0) > 5.0:
            checks.append(f"{name} V_out_avg deviates >5% from 100V: {vout}")

    if not (395.0 <= s2["V_DS_max"] <= 410.0 and 14.2 <= s2["dI_L_pp"] <= 15.6):
        checks.append(f"2L metrics outside expected range: {s2}")
    if not (195.0 <= s3["V_DS_max"] <= 210.0 and 4.6 <= s3["dI_L_pp"] <= 5.4 and 196.0 <= s3["V_Cfly_avg"] <= 204.0):
        checks.append(f"3L metrics outside expected range: {s3}")
    if not (128.0 <= s4["V_DS_max"] <= 142.0 and 1.45 <= s4["dI_L_pp"] <= 1.95 and 262.0 <= s4["V_Cfly2_avg"] <= 272.0 and 129.0 <= s4["V_Cfly1_avg"] <= 138.0):
        checks.append(f"4L metrics outside expected range: {s4}")

    if not (380.0 <= p2["peak_vds1_unpre"] <= 500.0 and 195.0 <= p2["peak_vds1_pre"] <= 210.0):
        checks.append(f"sim2a startup stress outside expected range: {p2}")
    if not (abs(p2["vcf_end_8ms"] - 200.0) <= 2.0):
        checks.append(f"sim2b balancing did not converge to ~200V: {p2['vcf_end_8ms']}")

    if not (mb["iTHD_pct"] > 10.0 and ma["iTHD_pct"] < 1.0 and ma["PF"] > 0.995):
        checks.append(f"sim3 PFC metrics failed target: before={mb['iTHD_pct']}, after={ma['iTHD_pct']}, PF={ma['PF']}")

    if checks:
        raise RuntimeError("SPICE physical verification FAILED:\n  - " + "\n  - ".join(checks))


if __name__ == "__main__":
    s2, s3, s4 = analyze_2l_3l_4l()
    p2 = analyze_precharge_balancing()
    mb, ma = analyze_pfc()
    verify_bounds(s2, s3, s4, p2, mb, ma)

    summary = {
        "topo_2L": s2,
        "topo_3L": s3,
        "topo_4L": s4,
        "startup_balancing": p2,
        "pfc_before": mb,
        "pfc_after": ma,
    }
    print(json.dumps(summary, indent=2))
    with open(os.path.join(SIM_DIR, "spice_results.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
