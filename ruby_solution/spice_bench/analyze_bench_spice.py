import os
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

BENCH_DIR = os.path.dirname(os.path.abspath(__file__))

# Japanese-minimalist pure-white palette matching project keynote theme
INDIGO = "#0B1F3A"
VERMILION = "#C83E2B"
TEAL = "#0F766E"
AMBER = "#D97706"
SLATE = "#64748B"
GRID = "#E2E8F0"
SOFT_BG = "#F8FAFC"
TEAL_BG = "#F0FDFA"
DANGER_BG = "#FEF2F2"

plt.rcParams.update({
    "font.sans-serif": ["PingFang HK", "Hiragino Sans", "Heiti TC", "STHeiti", "Arial Unicode MS"],
    "axes.unicode_minus": False,
    "figure.facecolor": "#FFFFFF",
    "axes.facecolor": "#FFFFFF",
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 1.0,
    "font.size": 10.5,
    "axes.titlesize": 12.2,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.8,
    "axes.labelweight": "bold",
    "xtick.labelsize": 9.8,
    "ytick.labelsize": 9.8,
    "legend.fontsize": 8.9,
})


def style_ax(ax, grid_axis="y"):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#94A3B8")
    ax.spines["bottom"].set_color("#94A3B8")
    ax.grid(False)
    if grid_axis:
        ax.grid(True, axis=grid_axis, color=GRID, linewidth=0.8)
    ax.tick_params(colors=INDIGO)


def load_dat(filename):
    path = os.path.join(BENCH_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        header = f.readline().strip().split()
    data = np.loadtxt(path, skiprows=1)
    return header, data


def compute_cycle_fft(t, vac, ig, n_pts=1024):
    """Analyze steady-state 2nd 50 Hz line cycle [20 ms, 40 ms) via 1024-pt rfft across H2..H40."""
    t_uni = np.linspace(0.02, 0.04, n_pts, endpoint=False)
    v_u = np.interp(t_uni, t, vac)
    i_u = np.interp(t_uni, t, ig)

    V_fft = np.fft.rfft(v_u) * (2.0 / n_pts)
    I_fft = np.fft.rfft(i_u) * (2.0 / n_pts)

    v1 = V_fft[1]
    v1_mag = float(np.abs(v1))
    thdv_ratio = float(np.sqrt(np.sum(np.abs(V_fft[2:41]) ** 2)) / v1_mag)

    i1 = I_fft[1]
    i1_mag = float(np.abs(i1))
    phi1_rad = float(np.angle(i1) - np.angle(v1))
    # Wrap to (-pi, pi]
    phi1_rad = float((phi1_rad + np.pi) % (2.0 * np.pi) - np.pi)
    cos_phi1 = float(np.cos(phi1_rad))

    harm_h2_h15 = {}
    for h in range(2, 16):
        harm_h2_h15[f"H{h}"] = round(float(np.abs(I_fft[h]) / i1_mag * 100.0), 4)

    thd40_ratio = float(np.sqrt(np.sum(np.abs(I_fft[2:41]) ** 2)) / i1_mag)
    thd_wide_ratio = float(np.sqrt(np.sum(np.abs(I_fft[2:]) ** 2)) / i1_mag)
    pf = float(cos_phi1 / np.sqrt(1.0 + thd40_ratio * thd40_ratio))

    i_rms = float(np.sqrt(np.mean(i_u * i_u)))
    i_pk = float(np.max(np.abs(i_u)))
    p_ac = float(np.mean(v_u * i_u))

    return {
        "metrics": {
            "I_rms_A": round(i_rms, 4),
            "I_peak_A": round(i_pk, 4),
            "I1_pk_A": round(i1_mag, 4),
            "P_ac_W": round(p_ac, 2),
            "THDv_pct": round(thdv_ratio * 100.0, 4),
            "iTHD_H2_H40_pct": round(thd40_ratio * 100.0, 4),
            "iTHD_wideband_pct": round(thd_wide_ratio * 100.0, 4),
            "phi1_deg": round(float(np.degrees(phi1_rad)), 4),
            "cos_phi1": round(cos_phi1, 6),
            "PF": round(pf, 6),
            "harmonics_H2_H15_pct": harm_h2_h15,
        },
        "raw": {
            "t_ms": (t_uni - 0.02) * 1e3,
            "v_u": v_u,
            "i_u": i_u,
            "I_fft": I_fft,
            "V_fft": V_fft,
            "i1_mag": i1_mag,
            "thd40_ratio": thd40_ratio,
            "cos_phi1": cos_phi1,
            "pf": pf,
        },
    }


def analyze_all():
    specs = [
        {
            "load_pct": 5,
            "P_out_W": 280.0,
            "file": "bench2_5pct_burst_vs_decoupled.dat",
            "case": "5% Ultra-Light Load (Burst Mode vs Decoupled Architecture)",
            "ithd_limit_pct": 8.5,
            "pf_limit": 0.90,
            "pf_limit_label": ">= 0.90 (Ruby)",
        },
        {
            "load_pct": 10,
            "P_out_W": 560.0,
            "file": "bench4_10pct_lightload.dat",
            "case": "10% Light Load (Uncompensated vs 1-Ph 3LFC + Virtual Cx + ZC Comp)",
            "ithd_limit_pct": 8.5,
            "pf_limit": 0.92,
            "pf_limit_label": "> 0.92 (M-CRPS)",
        },
        {
            "load_pct": 20,
            "P_out_W": 1120.0,
            "file": "bench1_flatgrid_emires.dat",
            "case": "20% Load (Flat-Topped Grid THDv=2.01% + 2-Stage DM EMI Filter Resonance)",
            "ithd_limit_pct": 7.5,
            "pf_limit": 0.96,
            "pf_limit_label": ">= 0.96 (M-CRPS)",
        },
        {
            "load_pct": 50,
            "P_out_W": 2800.0,
            "file": "bench5_50pct_midload.dat",
            "case": "50% Mid Load (Partial Powder-Core Sat + 2f Ripple + Flat Grid)",
            "ithd_limit_pct": 5.0,
            "pf_limit": 0.98,
            "pf_limit_label": "> 0.98 (M-CRPS)",
        },
        {
            "load_pct": 100,
            "P_out_W": 5600.0,
            "file": "bench3_100pct_sat_inductor.dat",
            "case": "100% Full Load (Saturating Powder-Core L(i) -42% + 14 Vpp 100 Hz Bus Ripple)",
            "ithd_limit_pct": 3.5,
            "pf_limit": 0.99,
            "pf_limit_label": "> 0.99 (M-CRPS)",
        },
    ]

    load_results = {}
    raw_cache = {}

    for sp in specs:
        _, dat = load_dat(sp["file"])
        t, vac, ib, ia = dat[:, 0], dat[:, 1], dat[:, 2], dat[:, 3]
        rb = compute_cycle_fft(t, vac, ib)
        ra = compute_cycle_fft(t, vac, ia)

        lp = sp["load_pct"]
        entry = {
            "load_pct": lp,
            "P_out_W": sp["P_out_W"],
            "netlist_dat": sp["file"],
            "case": sp["case"],
            "mcrps_iTHD_limit_pct": sp["ithd_limit_pct"],
            "PF_limit": sp["pf_limit"],
            "before": rb["metrics"],
            "after": ra["metrics"],
            "before_pass_iTHD": bool(rb["metrics"]["iTHD_H2_H40_pct"] <= sp["ithd_limit_pct"]),
            "after_pass_iTHD": bool(ra["metrics"]["iTHD_H2_H40_pct"] <= sp["ithd_limit_pct"]),
            "after_pass_PF": bool(ra["metrics"]["PF"] >= sp["pf_limit"]),
        }

        m_cyc = (t >= 0.02) & (t < 0.04)
        if lp == 5:
            vbus_a = dat[m_cyc, 4]
            illc = dat[m_cyc, 5]
            entry["decoupling_bus_metrics"] = {
                "C_bus_uF": 1800.0,
                "V_bus_a_min_V": round(float(np.min(vbus_a)), 2),
                "V_bus_a_max_V": round(float(np.max(vbus_a)), 2),
                "V_bus_a_avg_V": round(float(np.mean(vbus_a)), 2),
                "V_bus_a_pp_V": round(float(np.max(vbus_a) - np.min(vbus_a)), 2),
                "I_llc_burst_peak_A": round(float(np.max(illc)), 3),
                "I_llc_burst_avg_A": round(float(np.mean(illc)), 3),
            }
        elif lp == 20:
            # Extract EMI resonance suppression across 9.5 - 12.5 kHz
            tones_hz = [9800, 10500, 11000, 11350, 11700, 12400]
            Ib_fft = rb["raw"]["I_fft"]
            Ia_fft = ra["raw"]["I_fft"]
            i1b = rb["raw"]["i1_mag"]
            i1a = ra["raw"]["i1_mag"]
            tone_table = {}
            for fhz in tones_hz:
                k = fhz // 50
                mb = float(np.abs(Ib_fft[k]) / i1b * 100.0)
                ma = float(np.abs(Ia_fft[k]) / i1a * 100.0)
                tone_table[f"{fhz/1e3:.2f}kHz"] = {
                    "before_pct": round(mb, 4),
                    "after_pct": round(ma, 4),
                    "suppression_dB": round(float(20.0 * np.log10(max(mb, 1e-6) / max(ma, 1e-6))), 2),
                }
            # Peak in 8 kHz .. 14 kHz (bins 160..280)
            emi_b = np.abs(Ib_fft[160:281]) / i1b * 100.0
            pk_idx = 160 + int(np.argmax(emi_b))
            pk_freq_khz = pk_idx * 50.0 / 1e3
            pk_b = float(np.abs(Ib_fft[pk_idx]) / i1b * 100.0)
            pk_a = float(np.abs(Ia_fft[pk_idx]) / i1a * 100.0)
            supp_db = float(20.0 * np.log10(max(pk_b, 1e-6) / max(pk_a, 1e-6)))
            entry["emi_resonance_metrics"] = {
                "filter_params": "C_X1=0.68uF, L_DM1=35uH, C_X2=0.68uF, L_DM2=35uH, LISN=0.12Ohm+100uH",
                "damping_network": "Rd=15 Ohm, Cd=1.8 uF across C_X2 + Active Virtual Damping",
                "peak_freq_kHz": round(pk_freq_khz, 2),
                "before_peak_pct_of_H1": round(pk_b, 4),
                "after_at_peak_pct_of_H1": round(pk_a, 4),
                "peak_suppression_dB": round(supp_db, 2),
                "tones": tone_table,
            }
        elif lp in (50, 100):
            vb_b = dat[m_cyc, 4]
            vb_a = dat[m_cyc, 5]
            lb_b = dat[m_cyc, 6]
            lb_a = dat[m_cyc, 7]
            entry["saturation_bus_metrics"] = {
                "L0_uH": 120.0,
                "L_min_before_uH": round(float(np.min(lb_b)), 2),
                "L_min_after_uH": round(float(np.min(lb_a)), 2),
                "L_drop_before_pct": round(float((1.0 - np.min(lb_b) / 120.0) * 100.0), 2),
                "L_drop_after_pct": round(float((1.0 - np.min(lb_a) / 120.0) * 100.0), 2),
                "V_bus_before_avg_V": round(float(np.mean(vb_b)), 2),
                "V_bus_before_pp_V": round(float(np.max(vb_b) - np.min(vb_b)), 2),
                "V_bus_after_avg_V": round(float(np.mean(vb_a)), 2),
                "V_bus_after_pp_V": round(float(np.max(vb_a) - np.min(vb_a)), 2),
            }

        load_results[f"{lp}pct"] = entry
        raw_cache[lp] = {"dat": dat, "rb": rb["raw"], "ra": ra["raw"]}

    return load_results, raw_cache


def verify_physical_and_spec_bounds(res):
    errs = []
    for key, r in res.items():
        pout = r["P_out_W"]
        for side in ("before", "after"):
            m = r[side]
            for k in ("I_rms_A", "P_ac_W", "THDv_pct", "iTHD_H2_H40_pct", "cos_phi1", "PF"):
                if not np.isfinite(m[k]):
                    errs.append(f"{key}.{side}.{k} is non-finite: {m[k]}")
            if not (1.95 <= m["THDv_pct"] <= 2.08):
                errs.append(f"{key}.{side} THDv out of ~2.01% range: {m['THDv_pct']}")
            if m["P_ac_W"] <= pout:
                errs.append(f"{key}.{side} violates energy conservation P_ac({m['P_ac_W']}) <= P_out({pout})")
            # Verify PF identity exactness
            thd = m["iTHD_H2_H40_pct"] / 100.0
            pf_calc = m["cos_phi1"] / np.sqrt(1.0 + thd * thd)
            if abs(m["PF"] - pf_calc) > 1e-4:
                errs.append(f"{key}.{side} PF identity mismatch: {m['PF']} vs {pf_calc}")

    # Specific stress-test assertions matching brief
    r5 = res["5pct"]
    if not (r5["before"]["iTHD_H2_H40_pct"] > 20.0):
        errs.append(f"5% Before Burst must exceed 20% iTHD: {r5['before']['iTHD_H2_H40_pct']}")
    if not (r5["after"]["iTHD_H2_H40_pct"] <= 6.5 and r5["after"]["PF"] >= 0.92):
        errs.append(f"5% After Decoupled failed <=6.5% / PF>=0.92: {r5['after']}")
    if not (r5["decoupling_bus_metrics"]["V_bus_a_pp_V"] < 5.0):
        errs.append(f"5% C_bus ripple too high: {r5['decoupling_bus_metrics']}")

    r10 = res["10pct"]
    if not (r10["before"]["iTHD_H2_H40_pct"] > 8.5 and r10["after"]["iTHD_H2_H40_pct"] <= 8.5 and r10["after"]["PF"] > 0.92):
        errs.append(f"10% Before/After check failed: B={r10['before']['iTHD_H2_H40_pct']}, A={r10['after']['iTHD_H2_H40_pct']}")

    r20 = res["20pct"]
    if not (r20["before"]["iTHD_H2_H40_pct"] > 8.5):
        errs.append(f"20% Before must exceed 8.5% iTHD: {r20['before']['iTHD_H2_H40_pct']}")
    if not (r20["after"]["iTHD_H2_H40_pct"] < 3.5 and r20["after"]["PF"] > 0.995):
        errs.append(f"20% After must be <3.5% iTHD & PF>0.995: {r20['after']}")
    if not (r20["emi_resonance_metrics"]["peak_suppression_dB"] >= 18.0):
        errs.append(f"20% EMI resonance suppression < 18 dB: {r20['emi_resonance_metrics']}")

    r50 = res["50pct"]
    if not (r50["before"]["iTHD_H2_H40_pct"] > 5.0 and r50["after"]["iTHD_H2_H40_pct"] < 5.0 and r50["after"]["PF"] > 0.98):
        errs.append(f"50% Before/After check failed: B={r50['before']['iTHD_H2_H40_pct']}, A={r50['after']['iTHD_H2_H40_pct']}")

    r100 = res["100pct"]
    h3_b = r100["before"]["harmonics_H2_H15_pct"]["H3"]
    if not (h3_b > 3.8 and r100["before"]["iTHD_H2_H40_pct"] > 4.2):
        errs.append(f"100% Before must have H3>3.8% & iTHD>4.2%: H3={h3_b}, iTHD={r100['before']['iTHD_H2_H40_pct']}")
    if not (r100["after"]["iTHD_H2_H40_pct"] < 2.2 and r100["after"]["PF"] > 0.998):
        errs.append(f"100% After must have iTHD<2.2% & PF>0.998: {r100['after']}")
    sat = r100["saturation_bus_metrics"]
    if not (38.0 <= sat["L_drop_after_pct"] <= 46.0 and 12.0 <= sat["V_bus_after_pp_V"] <= 16.0):
        errs.append(f"100% saturation/bus ripple out of target range: {sat}")

    if errs:
        raise RuntimeError("SPICE Bench Verification FAILED:\n  - " + "\n  - ".join(errs))


def plot_fig1_lightload_and_flatgrid(res, raw_cache):
    """bench_fig1_lightload_and_flatgrid.png: 5% Burst vs Decoupled + 20% Flat-Grid & EMI Resonance."""
    fig = plt.figure(figsize=(14.4, 8.9), dpi=300, facecolor="#FFFFFF")
    gs = fig.add_gridspec(
        2, 2,
        height_ratios=[1.12, 1.0],
        width_ratios=[1.05, 1.05],
        hspace=0.42,
        wspace=0.28,
        left=0.065, right=0.955, top=0.855, bottom=0.085,
    )

    r5 = res["5pct"]
    c5 = raw_cache[5]
    t5 = c5["rb"]["t_ms"]
    ib5 = c5["rb"]["i_u"]
    ia5 = c5["ra"]["i_u"]
    v5 = c5["rb"]["v_u"]

    # ---- Panel A (Top-Left): 5% Ultra-Light Load AC Grid Current Waveforms ----
    ax1 = fig.add_subplot(gs[0, 0])
    style_ax(ax1, grid_axis="y")
    ax1.plot(t5, v5 / 100.0, color="#CBD5E1", linestyle=":", linewidth=1.3, label="電網電壓 Vac / 100 (THDv=2.01%)")
    ax1.plot(
        t5, ib5, color=VERMILION, linewidth=1.55, alpha=0.92,
        label=f"Before (PFC 打嗝 Burst): iTHD={r5['before']['iTHD_H2_H40_pct']:.1f}%, PF={r5['before']['PF']:.3f} [FAIL]"
    )
    ax1.plot(
        t5, ia5, color=TEAL, linewidth=2.1,
        label=f"After (前後級脫鉤 3LFC): iTHD={r5['after']['iTHD_H2_H40_pct']:.2f}%, PF={r5['after']['PF']:.4f} [PASS]"
    )
    ax1.set_title("5% 極輕載 (280 W)｜PFC 間歇打嗝 vs. 前後級脫鉤連續調變", color=INDIGO, pad=10)
    ax1.set_xlabel("工頻單週期時間 (ms)", color=INDIGO)
    ax1.set_ylabel("電網輸入電流 I_ac (A)", color=INDIGO)
    ax1.set_xlim(0, 20)
    ax1.set_ylim(-4.8, 5.4)
    ax1.legend(loc="upper right", frameon=True, facecolor="#FFFFFF", edgecolor=GRID, framealpha=0.95)

    # ---- Panel B (Bottom-Left): 5% Decoupled Firewall Proof (LLC Burst on 400V C_bus=1800uF) ----
    ax2 = fig.add_subplot(gs[1, 0])
    style_ax(ax2, grid_axis="y")
    dat5 = c5["dat"]
    m5 = (dat5[:, 0] >= 0.02) & (dat5[:, 0] <= 0.04)
    t5_raw = (dat5[m5, 0] - 0.02) * 1e3
    vbus5 = dat5[m5, 4]
    illc5 = dat5[m5, 5]
    l_llc = ax2.fill_between(t5_raw, 0, illc5, color=AMBER, alpha=0.26, label="後級 LLC 間歇取電脈衝 I_LLC (峰值 2.74 A)")
    l_llc2, = ax2.plot(t5_raw, illc5, color=AMBER, linewidth=1.35)
    ax2.set_ylabel("後級 LLC 脈衝電流 (A)", color=AMBER)
    ax2.tick_params(axis="y", colors=AMBER)
    ax2.set_ylim(0, 3.85)
    ax2.set_xlim(0, 20)
    ax2.set_xlabel("工頻單週期時間 (ms)", color=INDIGO)

    ax2_r = ax2.twinx()
    ax2_r.spines["top"].set_visible(False)
    ax2_r.spines["left"].set_visible(False)
    ax2_r.spines["right"].set_color(INDIGO)
    l_vbus, = ax2_r.plot(
        t5_raw, vbus5, color=INDIGO, linewidth=2.0,
        label=f"400 V 母線電容電壓 V_bus (1800 μF, ΔV={r5['decoupling_bus_metrics']['V_bus_a_pp_V']:.2f} Vpp)"
    )
    ax2_r.set_ylabel("400 V 直流母線電壓 V_bus (V)", color=INDIGO)
    ax2_r.tick_params(axis="y", colors=INDIGO)
    ax2_r.set_ylim(394.5, 405.5)
    ax2_r.grid(False)
    ax2.set_title("5% 脫鉤防火牆實證｜後級 LLC 脈衝省電，母線穩壓、AC 電流不中斷", color=INDIGO, pad=10)
    ax2.legend([l_llc, l_vbus], [l_llc.get_label(), l_vbus.get_label()],
               loc="upper right", frameon=True, facecolor="#FFFFFF", edgecolor=GRID, framealpha=0.95)

    # ---- Panel C (Top-Right): 20% Load Flat-Topped Grid Harmonic Spectrum H2..H15 ----
    r20 = res["20pct"]
    ax3 = fig.add_subplot(gs[0, 1])
    style_ax(ax3, grid_axis="y")
    hs = [f"H{h}" for h in range(2, 16)]
    x = np.arange(len(hs))
    wb = 0.38
    yb = [r20["before"]["harmonics_H2_H15_pct"][h] for h in hs]
    ya = [r20["after"]["harmonics_H2_H15_pct"][h] for h in hs]

    b1 = ax3.bar(x - wb / 2, yb, width=wb, color=VERMILION, alpha=0.88,
                 label=f"Before (未補償): iTHD={r20['before']['iTHD_H2_H40_pct']:.2f}% [FAIL <7.5%]")
    b2 = ax3.bar(x + wb / 2, ya, width=wb, color=TEAL, alpha=0.92,
                 label=f"After (SPLL+Vac前饋+PR): iTHD={r20['after']['iTHD_H2_H40_pct']:.2f}%, PF={r20['after']['PF']:.4f} [PASS]")
    for rect, val in zip(b1, yb):
        if val >= 1.2:
            ax3.text(rect.get_x() + rect.get_width() / 2, val + 0.22, f"{val:.1f}%",
                     ha="center", va="bottom", fontsize=8.0, color=VERMILION, fontweight="bold")
    for rect, val in zip(b2, ya):
        if val >= 0.7:
            ax3.text(rect.get_x() + rect.get_width() * 0.58, val + 0.20, f"{val:.1f}%",
                     ha="left", va="bottom", fontsize=7.6, color=TEAL, fontweight="bold")
    ax3.set_xticks(x)
    ax3.set_xticklabels(hs, fontsize=8.8)
    ax3.set_ylim(0, max(yb) * 1.26)
    ax3.set_ylabel("諧波佔基波比例 (% of H1)", color=INDIGO)
    ax3.set_xlabel("低次諧波次數 (H2 – H15, 100 Hz – 750 Hz)", color=INDIGO)
    ax3.set_title("20% 負載 (1.12 kW)｜削頂電網 (THDv=2.01%) 低次諧波頻譜對比", color=INDIGO, pad=10)
    ax3.legend(loc="upper right", frameon=True, facecolor="#FFFFFF", edgecolor=GRID, framealpha=0.95)

    # ---- Panel D (Bottom-Right): 20% 2-Stage DM EMI LC Resonance Spectrum (9.5 - 12.5 kHz) ----
    ax4 = fig.add_subplot(gs[1, 1])
    style_ax(ax4, grid_axis="y")
    emi_m = r20["emi_resonance_metrics"]
    tone_keys = list(emi_m["tones"].keys())
    freqs_khz = [float(k.replace("kHz", "")) for k in tone_keys]
    vals_b = [emi_m["tones"][k]["before_pct"] for k in tone_keys]
    vals_a = [emi_m["tones"][k]["after_pct"] for k in tone_keys]

    ax4.plot(freqs_khz, vals_b, color=VERMILION, marker="o", linewidth=2.2, markersize=6.2,
             label="Before (無阻尼 2-Stage DM EMI 濾波器)")
    ax4.fill_between(freqs_khz, vals_a, vals_b, color=VERMILION, alpha=0.12)
    ax4.plot(freqs_khz, vals_a, color=TEAL, marker="s", linewidth=2.2, markersize=5.8,
             label="After (並聯 Rd-Cd 阻尼 + 主動虛擬阻尼)")

    pk_f = emi_m["peak_freq_kHz"]
    pk_b = emi_m["before_peak_pct_of_H1"]
    pk_a = emi_m["after_at_peak_pct_of_H1"]
    supp = emi_m["peak_suppression_dB"]
    ax4.annotate(
        f"LC 諧振峰 {pk_f:.2f} kHz\n抑振 -{supp:.1f} dB\n({pk_b:.2f}% → {pk_a:.2f}%)",
        xy=(pk_f, pk_b), xytext=(9.88, pk_b * 0.72),
        fontsize=8.8, fontweight="bold", color=INDIGO,
        bbox=dict(boxstyle="round,pad=0.35", facecolor=SOFT_BG, edgecolor=VERMILION, linewidth=1.0),
        arrowprops=dict(arrowstyle="->", color=VERMILION, lw=1.4, connectionstyle="arc3,rad=-0.12"),
    )
    ax4.set_xlim(9.55, 12.65)
    ax4.set_ylim(0, pk_b * 1.28)
    ax4.set_xlabel("差模 EMI 諧振頻段 (kHz) [C_X1=C_X2=0.68 μF, L_DM=35 μH×2 + 100 μH LISN]", color=INDIGO)
    ax4.set_ylabel("高頻電流成分 (% of H1)", color=INDIGO)
    ax4.set_title("20% 負載｜兩級差模 EMI 濾波器 ~11.7 kHz LC 諧振與 Rd-Cd 阻尼實證", color=INDIGO, pad=10)
    ax4.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor=GRID, framealpha=0.95)

    fig.suptitle(
        "ngspice-47 非理想實機壓力測試 (一)：5% 極輕載打嗝脫鉤與 20% 削頂電網 / EMI LC 諧振抑制",
        fontsize=14.5, fontweight="bold", color=INDIGO, y=0.962,
    )
    fig.text(
        0.5, 0.922,
        "平台：5.6 kW M-CRPS 3-Level Flying Cap PFC (230 VAC / 50 Hz, THDv = 2.01% 平頂電網 + 0.12 Ω / 100 μH LISN)｜穩態 [20, 40) ms 1024-pt FFT",
        ha="center", fontsize=10.0, color=SLATE,
    )
    out_path = os.path.join(BENCH_DIR, "bench_fig1_lightload_and_flatgrid.png")
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)
    return out_path


def plot_fig2_saturation_and_5pt_curve(res, raw_cache):
    """bench_fig2_full_load_saturation_and_5pt_curve.png: 100% saturating inductor + 5-pt M-CRPS curve."""
    fig = plt.figure(figsize=(14.6, 8.8), dpi=300, facecolor="#FFFFFF")
    gs = fig.add_gridspec(
        2, 2,
        height_ratios=[1.15, 0.95],
        width_ratios=[1.04, 1.16],
        hspace=0.42,
        wspace=0.27,
        left=0.062, right=0.965, top=0.852, bottom=0.125,
    )

    r100 = res["100pct"]
    c100 = raw_cache[100]
    t100 = c100["rb"]["t_ms"]
    ib100 = c100["rb"]["i_u"]
    ia100 = c100["ra"]["i_u"]

    # ---- Panel A (Top-Left): 100% Full-Load Saturating-Inductor Waveforms ----
    ax1 = fig.add_subplot(gs[0, 0])
    style_ax(ax1, grid_axis="y")
    ax1.plot(
        t100, ib100, color=VERMILION, linewidth=1.85, linestyle="--",
        label=f"Before (固定增益+無陷波): H3={r100['before']['harmonics_H2_H15_pct']['H3']:.2f}%, iTHD={r100['before']['iTHD_H2_H40_pct']:.2f}% [FAIL]"
    )
    ax1.plot(
        t100, ia100, color=TEAL, linewidth=2.15,
        label=f"After (L(i)增益排程+100Hz陷波+PR): H3={r100['after']['harmonics_H2_H15_pct']['H3']:.2f}%, iTHD={r100['after']['iTHD_H2_H40_pct']:.2f}% [PASS]"
    )
    # Highlight saturation peak distortion region
    ax1.axvspan(3.6, 6.4, color=VERMILION, alpha=0.08)
    ax1.annotate(
        f"飽和尖頂失真\nI_pk={r100['before']['I_peak_A']:.1f} A (H3={r100['before']['harmonics_H2_H15_pct']['H3']:.2f}%)",
        xy=(5.0, 37.3), xytext=(8.8, 34.0),
        fontsize=8.6, fontweight="bold", color=VERMILION,
        bbox=dict(boxstyle="round,pad=0.3", facecolor=DANGER_BG, edgecolor=VERMILION, linewidth=0.9),
        arrowprops=dict(arrowstyle="->", color=VERMILION, lw=1.3),
    )
    ax1.set_title("100% 滿載 (5.6 kW)｜粉芯電感飽和尖頂失真 vs. 自適應排程補償", color=INDIGO, pad=10)
    ax1.set_xlabel("工頻單週期時間 (ms)", color=INDIGO)
    ax1.set_ylabel("電網輸入電流 I_ac (A)", color=INDIGO)
    ax1.set_xlim(0, 20)
    ax1.set_ylim(-56, 48)
    ax1.legend(loc="lower left", frameon=True, facecolor="#FFFFFF", edgecolor=GRID, framealpha=0.96, fontsize=8.4)

    # ---- Panel B (Bottom-Left): Instantaneous Powder-Core L(i) Drop (-42.3%) & 100 Hz V_bus Ripple ----
    ax2 = fig.add_subplot(gs[1, 0])
    style_ax(ax2, grid_axis="y")
    dat100 = c100["dat"]
    m100 = (dat100[:, 0] >= 0.02) & (dat100[:, 0] <= 0.04)
    t100_raw = (dat100[m100, 0] - 0.02) * 1e3
    lmon_a = dat100[m100, 7]
    vbus_a = dat100[m100, 5]
    sat = r100["saturation_bus_metrics"]

    l1, = ax2.plot(t100_raw, lmon_a, color=INDIGO, linewidth=2.1,
                   label=f"粉芯瞬時感值 L(i): 120.0 → {sat['L_min_after_uH']:.1f} μH (-{sat['L_drop_after_pct']:.1f}%)")
    ax2.fill_between(t100_raw, sat["L_min_after_uH"], lmon_a, color=INDIGO, alpha=0.09)
    ax2.set_ylabel("等效電感值 L(i) (μH)", color=INDIGO)
    ax2.set_xlabel("工頻單週期時間 (ms)", color=INDIGO)
    ax2.set_xlim(0, 20)
    ax2.set_ylim(55, 134)

    ax2_r = ax2.twinx()
    ax2_r.spines["top"].set_visible(False)
    ax2_r.spines["left"].set_visible(False)
    ax2_r.spines["right"].set_color(AMBER)
    l2, = ax2_r.plot(t100_raw, vbus_a, color=AMBER, linewidth=1.8, linestyle="-.",
                     label=f"100 Hz 母線漣波 V_bus (C_bus=3300 μF, ΔV={sat['V_bus_after_pp_V']:.1f} Vpp)")
    ax2_r.set_ylabel("400 V 母線電壓 V_bus (V)", color=AMBER)
    ax2_r.tick_params(axis="y", colors=AMBER)
    ax2_r.set_ylim(387, 415)
    ax2_r.grid(False)
    ax2.set_title("100% 實機非線性工況｜粉芯軟飽和 L(i) 衰減 42.3% 與 14 Vpp 2f 漣波", color=INDIGO, pad=10)
    ax2.legend([l1, l2], [l1.get_label(), l2.get_label()],
               loc="lower right", frameon=True, facecolor="#FFFFFF", edgecolor=GRID, framealpha=0.95)

    # ---- Panel C (Right Full-Height): 5-Point 5%-100% ngspice-47 Before/After vs OCP M-CRPS Limit ----
    ax3 = fig.add_subplot(gs[:, 1])
    style_ax(ax3, grid_axis="y")

    keys = ["5pct", "10pct", "20pct", "50pct", "100pct"]
    x_labels = ["5%\n(280 W)", "10%\n(560 W)", "20%\n(1.12 kW)", "50%\n(2.8 kW)", "100%\n(5.6 kW)"]
    x = np.arange(len(keys))
    wb = 0.35

    y_before = [res[k]["before"]["iTHD_H2_H40_pct"] for k in keys]
    y_after = [res[k]["after"]["iTHD_H2_H40_pct"] for k in keys]
    y_lim = [res[k]["mcrps_iTHD_limit_pct"] for k in keys]
    pf_after = [res[k]["after"]["PF"] for k in keys]

    # Visual Y-axis cap at 16.5% so 10%-100% and M-CRPS staircase (3.5%-8.5%) are crystal clear;
    # 5% Before (94.41% Burst FAIL) gets a clean broken-bar indicator at y=15.6%!
    y_cap = 15.4
    y_before_plot = [min(v, y_cap) for v in y_before]

    bars_b = ax3.bar(x - wb / 2, y_before_plot, width=wb, color=VERMILION, alpha=0.88,
                     label="Before：未補償實機 / 5% PFC 打嗝 (全段 FAIL)")
    bars_a = ax3.bar(x + wb / 2, y_after, width=wb, color=TEAL, alpha=0.94,
                     label="After：3LFC 全鏈路補償 + 前後級脫鉤 (全段 PASS)")

    # Draw OCP M-CRPS Sec 5.1.1 Staircase Limit
    for i, lim in enumerate(y_lim):
        ax3.hlines(lim, i - 0.45, i + 0.45, colors=INDIGO, linestyles="--", linewidth=2.2,
                   label="OCP M-CRPS Sec 5.1.1 iTHD 上限" if i == 0 else None)
        if i < len(y_lim) - 1 and y_lim[i] != y_lim[i + 1]:
            ax3.vlines(i + 0.45, min(lim, y_lim[i + 1]), max(lim, y_lim[i + 1]),
                       colors=INDIGO, linestyles="--", linewidth=1.6)
        ax3.text(i + 0.05, lim + 0.26, f"限值 {lim:.1f}%", ha="left", va="bottom",
                 fontsize=8.1, color=INDIGO, fontweight="bold")

    # Clean diagonal break mark on the 5% Before burst bar (94.41%!)
    bx0 = x[0] - wb / 2
    for dy in (-0.30, 0.08):
        ax3.plot([bx0 - wb * 0.56, bx0 + wb * 0.56], [13.5 + dy, 14.0 + dy],
                 color="#FFFFFF", linewidth=3.2, zorder=5)
        ax3.plot([bx0 - wb * 0.56, bx0 + wb * 0.56], [13.5 + dy, 14.0 + dy],
                 color=INDIGO, linewidth=1.1, zorder=6)

    # Bar data labels
    for i, (rb_bar, ra_bar, vb, va, pfa) in enumerate(zip(bars_b, bars_a, y_before, y_after, pf_after)):
        if i == 0:
            ax3.text(rb_bar.get_x() + rb_bar.get_width() / 2, y_cap + 0.28,
                     f"{vb:.1f}%\n(Burst 爆表)", ha="center", va="bottom",
                     fontsize=8.6, color=VERMILION, fontweight="bold")
        else:
            ax3.text(rb_bar.get_x() + rb_bar.get_width() / 2, vb + 0.24,
                     f"{vb:.2f}%", ha="center", va="bottom",
                     fontsize=8.8, color=VERMILION, fontweight="bold")

        ax3.text(ra_bar.get_x() + ra_bar.get_width() / 2, va + 0.24,
                 f"{va:.2f}%", ha="center", va="bottom",
                 fontsize=9.0, color=TEAL, fontweight="bold")

        # Put crisp After PF pill cleanly below the x-tick labels inside the bottom margin
        ax3.annotate(
            f"PF {pfa:.4f}",
            xy=(i, 0), xycoords=("data", "axes fraction"),
            xytext=(0, -40), textcoords="offset points",
            ha="center", va="top", fontsize=8.3, color=TEAL, fontweight="bold",
            annotation_clip=False,
            bbox=dict(boxstyle="round,pad=0.24", facecolor=TEAL_BG, edgecolor=TEAL, linewidth=0.85),
        )

    # Summary callout box in clean upper-right whitespace
    summary_txt = (
        "5 點全負載 ngspice-47 實測結論\n"
        "• Before：5/5 負載點全數 FAIL M-CRPS\n"
        "• After ：5/5 負載點全數 PASS (餘裕 ≥ 2.9%)\n"
        "• 5% 極輕載：94.41% → 5.01% (PF 0.9987)\n"
        "• 100% 滿載：6.41% → 0.59% (PF 0.9998)"
    )
    ax3.text(
        0.97, 0.81, summary_txt, transform=ax3.transAxes,
        ha="right", va="top", fontsize=8.9, color=INDIGO, linespacing=1.48,
        bbox=dict(boxstyle="round,pad=0.55", facecolor=SOFT_BG, edgecolor="#CBD5E1", linewidth=1.0),
    )

    ax3.set_xticks(x)
    ax3.set_xticklabels(x_labels, fontsize=9.8, fontweight="bold")
    ax3.set_xlim(-0.62, 4.62)
    ax3.set_ylim(0, 17.6)
    ax3.set_ylabel("輸入電流總諧波失真 iTHD (H2–H40, %)", color=INDIGO)
    ax3.set_title("5% – 100% 全負載段 ngspice-47 實測 iTHD vs. OCP M-CRPS 階梯門檻", color=INDIGO, pad=12)
    ax3.legend(loc="upper right", bbox_to_anchor=(0.99, 0.99), frameon=True,
               facecolor="#FFFFFF", edgecolor=GRID, framealpha=0.96)

    fig.suptitle(
        "ngspice-47 非理想實機壓力測試 (二)：100% 粉芯電感飽和補償與 5%–100% 全負載段 M-CRPS 過關曲線",
        fontsize=14.4, fontweight="bold", color=INDIGO, y=0.962,
    )
    fig.text(
        0.5, 0.922,
        "統一非理想實機環境：230 VAC / 50 Hz 削頂電網 (THDv = 2.01%) + 2-Stage DM EMI 濾波器 + 粉芯 L(i) 軟飽和 (-42.3%) + 100 Hz 母線漣波",
        ha="center", fontsize=10.0, color=SLATE,
    )
    out_path = os.path.join(BENCH_DIR, "bench_fig2_full_load_saturation_and_5pt_curve.png")
    fig.savefig(out_path, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)
    return out_path


if __name__ == "__main__":
    results, raw_cache = analyze_all()
    verify_physical_and_spec_bounds(results)

    fig1_path = plot_fig1_lightload_and_flatgrid(results, raw_cache)
    fig2_path = plot_fig2_saturation_and_5pt_curve(results, raw_cache)

    payload = {
        "simulator": "ngspice-47",
        "platform": "5.6 kW M-CRPS 3-Level Flying Cap PFC (230 VAC / 50 Hz -> 400 V DC)",
        "fft_window": "[20 ms, 40 ms), 1024-pt rfft, IEC/M-CRPS H2..H40",
        "grid_condition": "Flat-topped 230 Vrms 50 Hz (+1.8% H3, -0.9% H5 -> THDv = 2.0125%) + 0.12 Ohm / 100 uH LISN",
        "emi_filter": "2-Stage DM EMI (C_X1=0.68uF, L_DM1=35uH, C_X2=0.68uF, L_DM2=35uH); After adds Rd=15 Ohm + Cd=1.8 uF across C_X2 + Active Virtual Damping",
        "load_points": results,
        "charts": {
            "fig1": os.path.basename(fig1_path),
            "fig2": os.path.basename(fig2_path),
        },
        "verification_status": "ALL_ASSERTIONS_PASSED",
    }

    json_path = os.path.join(BENCH_DIR, "bench_spice_results.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    print("ALL ASSERTIONS PASSED!")
    print(f"Saved JSON: {json_path}")
    print(f"Saved Fig1: {fig1_path}")
    print(f"Saved Fig2: {fig2_path}")
    for k in ["5pct", "10pct", "20pct", "50pct", "100pct"]:
        r = results[k]
        print(
            f"  {r['load_pct']:3d}% ({r['P_out_W']:6.0f}W) | Lim<={r['mcrps_iTHD_limit_pct']:.1f}% | "
            f"Before: iTHD={r['before']['iTHD_H2_H40_pct']:6.2f}%, PF={r['before']['PF']:.4f} | "
            f"After:  iTHD={r['after']['iTHD_H2_H40_pct']:5.2f}%, PF={r['after']['PF']:.4f}"
        )
