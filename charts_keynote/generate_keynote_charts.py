import os
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIM_DIR = os.path.join(BASE_DIR, "simulation")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
os.makedirs(OUT_DIR, exist_ok=True)

# Japanese Minimalist Conference Keynote Palette
INDIGO = "#0B1F3A"
VERMILION = "#C83E2B"
TEAL = "#0F766E"
SLATE = "#64748B"
GRID = "#E2E8F0"
SOFT_BG = "#F8FAFC"
DANGER_BG = "#FEF2F2"
TEAL_BG = "#F0FDFA"
AMBER = "#D97706"

plt.rcParams.update({
    "font.sans-serif": ["PingFang HK", "Hiragino Sans", "Heiti TC", "STHeiti", "Arial Unicode MS"],
    "axes.unicode_minus": False,
    "figure.facecolor": "#FFFFFF",
    "axes.facecolor": "#FFFFFF",
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 1.0,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "grid.alpha": 0.9,
    "font.size": 12,
    "axes.titlesize": 14.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 12.5,
    "axes.labelweight": "bold",
    "xtick.labelsize": 11.5,
    "ytick.labelsize": 11.5,
    "legend.fontsize": 11,
})


def style_clean_axes(ax, grid_axis="y"):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#94A3B8")
    ax.spines["bottom"].set_color("#94A3B8")
    ax.grid(False)
    if grid_axis:
        ax.grid(True, axis=grid_axis, color=GRID, linewidth=0.8)
    ax.tick_params(colors=INDIGO)


def load_dat(filename):
    path = os.path.join(SIM_DIR, filename)
    return np.loadtxt(path, skiprows=1)


# ---------------------------------------------------------------------------
# Chart 1: 3-Level Half-Bridge Topology Schematic & 4-State V_SW Waveform
# ---------------------------------------------------------------------------
def make_chart1():
    fig = plt.figure(figsize=(13.6, 6.1), dpi=300, facecolor="#FFFFFF")
    gs = fig.add_gridspec(1, 2, width_ratios=[1.12, 1.08], wspace=0.18, left=0.02, right=0.98, top=0.88, bottom=0.12)

    # Left: Complete 3-Level Flying Cap Totem-Pole PFC (Fast Leg S1-S4 + Slow Leg S5-S6)
    axL = fig.add_subplot(gs[0, 0])
    axL.set_xlim(0, 12.2)
    axL.set_ylim(0, 10.4)
    axL.axis("off")
    axL.set_title("3-Level Flying Cap 圖騰柱 PFC 完整結構（快臂 S1–S4 ＋ 工頻慢速臂 S5–S6）", color=INDIGO, pad=12, fontsize=12.8, fontweight="bold")

    vx = 4.25   # Fast Leg x
    sx = 10.65  # Slow Leg x

    # Top +V_bus & Bottom GND rails spanning Fast Leg to Slow Leg
    axL.plot([2.2, 11.75], [9.35, 9.35], color=VERMILION, lw=3.0)
    axL.text(7.2, 9.60, "+V_bus（400 V 直流母線 · C_bus = 1800 µF）", ha="center", va="bottom", color=VERMILION, fontsize=11.0, fontweight="bold")
    axL.plot([2.2, 11.75], [0.70, 0.70], color=INDIGO, lw=3.0)
    axL.text(7.2, 0.40, "GND（0 V 母線負端）", ha="center", va="top", color=INDIGO, fontsize=11.0, fontweight="bold")

    # Fast Leg vertical spine
    axL.plot([vx, vx], [0.70, 9.35], color=INDIGO, lw=2.2, zorder=1)
    axL.text(vx, 8.92, "高頻快臂 (70 kHz)", ha="center", va="bottom", color=INDIGO, fontsize=9.4, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.15", facecolor=SOFT_BG, edgecolor=INDIGO, lw=0.9))

    def draw_switch(x, y, label, sub, w=2.05, h=0.76, edge=INDIGO, bg="#FFFFFF"):
        box = FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.04,rounding_size=0.12",
                             facecolor=bg, edgecolor=edge, linewidth=1.9, zorder=3)
        axL.add_patch(box)
        if "\n" in sub:
            axL.text(x, y + 0.25, label, ha="center", va="center", color=edge, fontsize=10.0, fontweight="bold", zorder=4)
            axL.text(x, y - 0.16, sub, ha="center", va="center", color=SLATE, fontsize=8.4, linespacing=1.18, zorder=4)
        else:
            axL.text(x, y + 0.13, label, ha="center", va="center", color=edge, fontsize=10.3, fontweight="bold", zorder=4)
            axL.text(x, y - 0.17, sub, ha="center", va="center", color=SLATE, fontsize=8.8, zorder=4)

    draw_switch(vx, 8.10, "S1 高側外管", "200V · CoolSiC")
    draw_switch(vx, 6.15, "S2 高側內管", "200V · CoolSiC")
    draw_switch(vx, 3.85, "S3 低側內管", "180° 互補")
    draw_switch(vx, 1.90, "S4 低側外管", "180° 互補")

    # Node A & Node B dots
    axL.scatter([vx], [7.12], s=75, color=TEAL, edgecolor="#FFFFFF", linewidth=1.4, zorder=5)
    axL.text(vx + 0.18, 7.12, "Node A", ha="left", va="center", color=TEAL, fontsize=9.0, fontweight="bold")
    axL.scatter([vx], [2.88], s=75, color=TEAL, edgecolor="#FFFFFF", linewidth=1.4, zorder=5)
    axL.text(vx + 0.18, 2.88, "Node B", ha="left", va="center", color=TEAL, fontsize=9.0, fontweight="bold")

    # V_SW midpoint
    axL.scatter([vx], [5.00], s=105, color=VERMILION, edgecolor="#FFFFFF", linewidth=1.4, zorder=5)
    axL.text(vx + 0.14, 5.20, "V_SW", ha="left", va="bottom", color=VERMILION, fontsize=10.0, fontweight="bold")

    # C_fly left parallel branch
    cx = 1.45
    axL.plot([vx, cx, cx], [7.12, 7.12, 5.68], color=VERMILION, lw=2.3, zorder=2)
    axL.plot([cx, cx, vx], [4.32, 2.88, 2.88], color=VERMILION, lw=2.3, zorder=2)
    cfly_box = FancyBboxPatch((0.20, 4.32), 2.50, 1.36, boxstyle="round,pad=0.04,rounding_size=0.14",
                              facecolor=DANGER_BG, edgecolor=VERMILION, linewidth=2.2, zorder=4)
    axL.add_patch(cfly_box)
    axL.text(cx, 5.26, "C_fly 飛跨電容", ha="center", va="center", color=VERMILION, fontsize=10.8, fontweight="bold", zorder=5)
    axL.text(cx, 4.88, "穩態 = V_bus / 2", ha="center", va="center", color=INDIGO, fontsize=9.8, fontweight="bold", zorder=5)
    axL.text(cx, 4.54, "200V · 扛主電流", ha="center", va="center", color=SLATE, fontsize=8.8, zorder=5)

    # Middle AC Branch: V_SW -> Inductor L -> AC Grid V_ac -> AC-N (Slow Leg Midpoint)
    axL.plot([vx, 5.75], [5.00, 5.00], color=TEAL, lw=2.3, zorder=2)
    ind_box = FancyBboxPatch((5.75, 4.46), 1.50, 1.08, boxstyle="round,pad=0.04,rounding_size=0.12",
                             facecolor=TEAL_BG, edgecolor=TEAL, linewidth=2.0, zorder=4)
    axL.add_patch(ind_box)
    axL.text(6.50, 5.18, "電感 L", ha="center", va="center", color=TEAL, fontsize=10.6, fontweight="bold", zorder=5)
    axL.text(6.50, 4.76, "2×f_sw\n伏秒積 1/4", ha="center", va="center", color=INDIGO, fontsize=8.6, zorder=5)

    axL.plot([7.25, 7.95], [5.00, 5.00], color=TEAL, lw=2.3, zorder=2)
    ac_box = FancyBboxPatch((7.95, 4.40), 1.48, 1.20, boxstyle="round,pad=0.04,rounding_size=0.18",
                            facecolor="#FFFBEB", edgecolor=AMBER, linewidth=2.0, zorder=4)
    axL.add_patch(ac_box)
    axL.text(8.69, 5.18, "AC 電網", ha="center", va="center", color=AMBER, fontsize=10.4, fontweight="bold", zorder=5)
    axL.text(8.69, 4.74, "230/277 V\n50/60 Hz", ha="center", va="center", color=INDIGO, fontsize=8.6, zorder=5)
    axL.plot([9.43, sx], [5.00, 5.00], color=AMBER, lw=2.3, zorder=2)
    axL.text(7.60, 5.22, "AC-L", ha="center", va="bottom", color=TEAL, fontsize=8.8, fontweight="bold")
    axL.text(9.78, 5.22, "AC-N", ha="center", va="bottom", color=AMBER, fontsize=8.8, fontweight="bold")

    # Slow Leg vertical spine (S5 / S6, 50/60 Hz Line-Frequency Return Leg)
    axL.plot([sx, sx], [0.70, 9.35], color=AMBER, lw=2.4, zorder=1)
    axL.text(sx, 8.92, "工頻慢速臂 (50/60 Hz)", ha="center", va="bottom", color=AMBER, fontsize=9.2, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.15", facecolor="#FFFBEB", edgecolor=AMBER, lw=1.0))

    draw_switch(sx, 7.15, "S5 慢臂上管", "負半週 ON\nCoolMOS 8.5mΩ", w=2.28, h=1.06, edge=AMBER, bg="#FFFBEB")
    draw_switch(sx, 2.90, "S6 慢臂下管", "正半週 ON\nCoolMOS 8.5mΩ", w=2.28, h=1.06, edge=AMBER, bg="#FFFBEB")
    axL.scatter([sx], [5.00], s=105, color=AMBER, edgecolor="#FFFFFF", linewidth=1.4, zorder=5)
    axL.text(sx, 1.48, "低 Rds(on) 同步迴路\n50% 載損耗僅 1.27 W", ha="center", va="center", color=SLATE, fontsize=8.6, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.2", facecolor="#FFFFFF", edgecolor="#E2E8F0", lw=0.9))

    # Right: 4-State V_SW Staircase vs 2-Level
    axR = fig.add_subplot(gs[0, 1])
    style_clean_axes(axR, grid_axis="y")
    t = np.linspace(0, 1.0, 1000)
    v3 = np.where((t < 0.25) | ((t >= 0.5) & (t < 0.75)), 0.5, 0.0)
    v2 = np.where(t < 0.25, 1.0, 0.0)

    axR.step(t, v2, where="post", color=SLATE, linestyle="--", linewidth=2.0, label="2-Level（單階硬切 0 到 V_bus · 1× f_sw）")
    axR.step(t, v3, where="post", color=INDIGO, linewidth=3.0, label="3-Level PS-PWM（兩階對稱階梯 · 2× f_sw）")
    axR.fill_between(t, 0, v3, step="post", color=TEAL, alpha=0.14)

    # State callouts placed neatly without crossing the vertical dashed line
    axR.text(0.125, 0.55, "State 2\n(S1,S3 ON)\nC_fly 充電 ↑", ha="center", va="bottom", color=VERMILION, fontsize=10.5, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.26", facecolor=DANGER_BG, edgecolor=VERMILION, lw=1.2))
    axR.text(0.375, 0.06, "State 4\n(S3,S4 ON)\nV_SW = 0 V", ha="center", va="bottom", color=SLATE, fontsize=10.2, fontweight="bold")
    axR.text(0.625, 0.55, "State 3\n(S2,S4 ON)\nC_fly 放電 ↓", ha="center", va="bottom", color=TEAL, fontsize=10.5, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.26", facecolor=TEAL_BG, edgecolor=TEAL, lw=1.2))
    axR.text(0.875, 0.06, "State 4\n(S3,S4 ON)\nV_SW = 0 V", ha="center", va="bottom", color=SLATE, fontsize=10.2, fontweight="bold")

    # Halved voltage step callout placed to the right of dashed line (x=0.28..0.46)
    axR.annotate("", xy=(0.30, 0.50), xytext=(0.30, 1.00),
                 arrowprops=dict(arrowstyle="<->", color=VERMILION, lw=2.0))
    axR.text(0.32, 0.78, "跳變幅度減半\nV_bus → V_bus/2", ha="left", va="center", color=VERMILION, fontsize=10.8, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.2", facecolor="#FFFFFF", edgecolor="none", alpha=0.85))

    axR.set_title("180° 相移四態換流波形（D = 0.25：充放電對稱自然均壓）", color=INDIGO, pad=12, fontsize=14.5)
    axR.set_xlabel("歸一化開關週期 t / T_sw（單週期內電感見兩次脈衝 = 2× f_sw）", color=INDIGO)
    axR.set_ylabel("開關節點電壓 V_SW / V_bus", color=INDIGO)
    axR.set_xlim(0, 1.0)
    axR.set_ylim(-0.04, 1.24)
    axR.set_yticks([0.0, 0.5, 1.0])
    axR.set_yticklabels(["0 V", "0.5 V_bus\n(200V)", "1.0 V_bus\n(400V)"])
    axR.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    axR.legend(loc="upper right", frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=10.2)

    fig.savefig(os.path.join(OUT_DIR, "chart1_3L_schematic_and_states.png"), dpi=300, facecolor="#FFFFFF", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Chart 2: N-Level Volt-Second Scaling Law 1/(N-1)^2
# ---------------------------------------------------------------------------
def make_chart2():
    fig, ax = plt.subplots(figsize=(12.8, 5.7), dpi=300, facecolor="#FFFFFF")
    style_clean_axes(ax, grid_axis="y")

    D = np.linspace(0, 1, 1001)

    def norm_lambda(d, N):
        M = N - 1
        d_sub = np.mod(d * M, 1.0)
        return d_sub * (1.0 - d_sub) * (4.0 / (M ** 2))

    y2, y3, y4, y5 = norm_lambda(D, 2), norm_lambda(D, 3), norm_lambda(D, 4), norm_lambda(D, 5)

    ax.plot(D, y2, color=SLATE, linestyle="--", lw=2.3, label="2-Level（基準 Peak = 1.00 · 無飛跨電容）")
    ax.plot(D, y3, color=INDIGO, lw=3.4, label="★ 3-Level（Peak = 0.25 · 砍掉 75% 伏秒積）")
    ax.plot(D, y4, color=TEAL, lw=2.4, label="4-Level（Peak = 0.111 · 縮減 88.9%）")
    ax.plot(D, y5, color=AMBER, lw=2.0, linestyle="-.", label="5-Level（Peak = 0.0625 · 縮減 93.75%）")
    ax.fill_between(D, y3, y2, color=VERMILION, alpha=0.07)

    ax.annotate("", xy=(0.5, 0.25), xytext=(0.5, 1.0),
                arrowprops=dict(arrowstyle="-|>,head_width=0.35,head_length=0.55", color=VERMILION, lw=2.8))
    ax.text(0.515, 0.62, "2L → 3L 工程甜蜜點\n僅 +1 顆 C_fly\n峰值伏秒積直接 −75%\n(1.00 → 0.25)",
            ha="left", va="center", color=VERMILION, fontsize=12.5, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.38", facecolor=DANGER_BG, edgecolor=VERMILION, lw=1.6))

    ax.scatter([0.5], [0.0], s=110, color=INDIGO, zorder=6)
    ax.annotate("3-Level 零漣波工作點\nD = 0.50 (400V→200V)", xy=(0.5, 0.0), xytext=(0.60, 0.11),
                ha="left", va="bottom", color=INDIGO, fontsize=11.5, fontweight="bold",
                arrowprops=dict(arrowstyle="->", color=INDIGO, lw=1.5),
                bbox=dict(boxstyle="round,pad=0.28", facecolor=SOFT_BG, edgecolor=INDIGO, lw=1.2))

    ax.text(0.25, 0.275, "3L 峰值 0.25", ha="center", va="bottom", color=INDIGO, fontsize=11.5, fontweight="bold")
    ax.text(0.167, 0.135, "4L 峰值 0.111", ha="center", va="bottom", color=TEAL, fontsize=11, fontweight="bold")

    ax.set_title("N-Level 飛跨電容電感伏秒積歸一化曲線：1 / (N − 1)² 縮放定律", color=INDIGO, pad=14, fontsize=15.5)
    ax.set_xlabel("佔空比 Duty Cycle D = V_out / V_in（或 PFC 瞬時調變比）", color=INDIGO)
    ax.set_ylabel("歸一化電感漣波伏秒積（以 2L 最大值為 1.00）", color=INDIGO)
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(-0.04, 1.13)
    ax.set_xticks([0, 0.25, 0.333, 0.5, 0.667, 0.75, 1.0])
    ax.set_xticklabels(["0", "0.25", "1/3", "0.50", "2/3", "0.75", "1.0"])
    ax.legend(loc="upper right", frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")

    fig.savefig(os.path.join(OUT_DIR, "chart2_Nlevel_voltsec_scaling.png"), dpi=300, facecolor="#FFFFFF", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Chart 3: ngspice-47 Real SPICE 2L vs 3L vs 4L Comparison
# ---------------------------------------------------------------------------
def make_chart3(metrics):
    d2 = load_dat("sim1a_2level.dat")
    d3 = load_dat("sim1b_3level.dat")
    d4 = load_dat("sim1c_4level.dat")

    t0, t1 = 4.96e-3, 5.00e-3
    fig = plt.figure(figsize=(13.0, 6.0), dpi=300, facecolor="#FFFFFF")
    gs = fig.add_gridspec(2, 2, width_ratios=[1.55, 1.0], hspace=0.45, wspace=0.25, left=0.06, right=0.98, top=0.92, bottom=0.10)

    ax1 = fig.add_subplot(gs[0, 0])
    style_clean_axes(ax1, grid_axis="y")
    for label, d, col, ls, lw in [
        ("2-Level (0–400V, 50kHz)", d2, SLATE, "--", 1.8),
        ("3-Level (0–200V, feff=100kHz)", d3, INDIGO, "-", 2.3),
        ("4-Level (0–133V, feff=150kHz)", d4, TEAL, "-", 2.0),
    ]:
        m = (d[:, 0] >= t0) & (d[:, 0] <= t1)
        ax1.plot((d[m, 0] - t0) * 1e6, d[m, 1], color=col, linestyle=ls, linewidth=lw, label=label)
    ax1.set_title("開關節點電壓實測 V_SW（400V → 98V, D=0.25, f_sw=50kHz）", color=INDIGO, fontsize=13.5)
    ax1.set_ylabel("V_SW (V)", color=INDIGO)
    ax1.set_xlim(0, 40)
    ax1.set_ylim(-25, 470)
    ax1.legend(loc="upper right", fontsize=10.2, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")

    ax2 = fig.add_subplot(gs[1, 0])
    style_clean_axes(ax2, grid_axis="y")
    s2, s3, s4 = metrics["topo_2L"], metrics["topo_3L"], metrics["topo_4L"]
    for label, d, col, ls, lw in [
        (f"2-Level: ΔI_L = {s2['dI_L_pp']:.2f} A", d2, SLATE, "--", 1.8),
        (f"3-Level: ΔI_L = {s3['dI_L_pp']:.2f} A (-65.9%)", d3, INDIGO, "-", 2.5),
        (f"4-Level: ΔI_L = {s4['dI_L_pp']:.2f} A (-87.9%)", d4, TEAL, "-", 2.1),
    ]:
        m = (d[:, 0] >= t0) & (d[:, 0] <= t1)
        ax2.plot((d[m, 0] - t0) * 1e6, d[m, 2], color=col, linestyle=ls, linewidth=lw, label=label)
    ax2.set_title("電感電流漣波實測 I_L（L = 100 µH, 平均電流 ~9.9 A）", color=INDIGO, fontsize=13.5)
    ax2.set_xlabel("穩態時間 (µs)｜兩完整切換週期 (4.96 – 5.00 ms)", color=INDIGO)
    ax2.set_ylabel("I_L (A)", color=INDIGO)
    ax2.set_xlim(0, 40)
    ax2.set_ylim(0, 22.0)
    ax2.legend(loc="upper right", fontsize=10.2, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")

    ax3 = fig.add_subplot(gs[0, 1])
    style_clean_axes(ax3, grid_axis="x")
    labels_y = ["4-Level", "3-Level", "2-Level"]
    vals_v = [s4["V_DS_max"], s3["V_DS_max"], s2["V_DS_max"]]
    cols_b = [TEAL, INDIGO, SLATE]
    bars = ax3.barh(labels_y, vals_v, color=cols_b, height=0.52)
    for b, v, note in zip(bars, vals_v, ["(-66.5%)", "(-50.0% 減半)", "基準"]):
        ax3.text(v + 8, b.get_y() + b.get_height() / 2, f"{v:.2f} V {note}", va="center", ha="left",
                 color=VERMILION if "減半" in note else INDIGO, fontsize=11, fontweight="bold")
    ax3.set_title("開關管最大阻塞耐壓 V_DS,max", color=INDIGO, fontsize=13.5)
    ax3.set_xlim(0, 580)

    ax4 = fig.add_subplot(gs[1, 1])
    style_clean_axes(ax4, grid_axis="x")
    vals_i = [s4["dI_L_pp"], s3["dI_L_pp"], s2["dI_L_pp"]]
    bars2 = ax4.barh(labels_y, vals_i, color=cols_b, height=0.52)
    for b, v, note in zip(bars2, vals_i, ["(-87.9%)", "(-65.9%)", "基準"]):
        ax4.text(v + 0.35, b.get_y() + b.get_height() / 2, f"{v:.2f} A {note}", va="center", ha="left",
                 color=VERMILION if "-65.9%" in note else INDIGO, fontsize=11, fontweight="bold")
    ax4.set_title("電感電流峰對峰漣波 ΔI_L,pp", color=INDIGO, fontsize=13.5)
    ax4.set_xlabel("ngspice-47 實測數值", color=INDIGO)
    ax4.set_xlim(0, 22.0)

    fig.savefig(os.path.join(OUT_DIR, "chart3_spice_2L_3L_4L.png"), dpi=300, facecolor="#FFFFFF", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Chart 4: Un-Precharged 200% Overvoltage Startup vs 8ms Natural Balancing
# ---------------------------------------------------------------------------
def make_chart4(metrics):
    du = load_dat("sim2a_unprecharged.dat")
    db = load_dat("sim2b_balancing.dat")
    sb = metrics["startup_balancing"]

    t_u = np.linspace(0.0, 8e-3, 40001)
    v_u = np.interp(t_u, db[:, 0], db[:, 1])
    v_cyc = v_u[:-1].reshape(200, 200)
    t_cyc_ms = t_u[:-1].reshape(200, 200).mean(axis=1) * 1e3
    vmin, vmax, vavg = v_cyc.min(axis=1), v_cyc.max(axis=1), v_cyc.mean(axis=1)
    kernel = np.ones(5) / 5.0
    v_smooth = np.convolve(np.pad(vavg, (2, 2), mode="edge"), kernel, mode="valid")
    t_line = np.concatenate(([0.0], t_cyc_ms))
    v_line = np.concatenate(([sb["vcf_start"]], v_smooth))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 5.6), dpi=300, facecolor="#FFFFFF")
    plt.subplots_adjust(wspace=0.20)
    style_clean_axes(ax1, grid_axis="y")
    style_clean_axes(ax2, grid_axis="y")

    # Left: Startup Overvoltage — raise ylim to 580 so legend sits completely clear above the 401V trace!
    ax1.axhspan(250, 440, color=VERMILION, alpha=0.07, label="250V 功率管安全紅線以上（擊穿風險區）")
    ax1.axhline(250, color=VERMILION, linestyle=":", lw=1.3)
    ax1.plot(du[:, 0] * 1e6, du[:, 2], color=VERMILION, lw=1.7, label=f"未預充 S1 耐壓（峰值 {sb['peak_vds1_unpre']:.2f} V）")
    ax1.plot(du[:, 0] * 1e6, du[:, 3], color=AMBER, lw=1.2, alpha=0.85, label=f"未預充 S4 耐壓（峰值 {sb['peak_vds4_unpre']:.2f} V）")
    ax1.axhline(sb["peak_vds1_pre"], color=TEAL, linestyle="--", lw=2.0, label=f"完成預充正常應力（{sb['peak_vds1_pre']:.2f} V）")

    # Callout cleanly placed in open gap between 255V and 375V!
    ax1.annotate(f"200% 致命過壓！{sb['peak_vds4_unpre']:.2f} V\n湧浪電流 {sb['peak_il_unpre']:.2f} A",
                 xy=(40, sb["peak_vds4_unpre"]), xytext=(98, 322),
                 ha="left", va="center", color=VERMILION, fontsize=11.2, fontweight="bold",
                 arrowprops=dict(arrowstyle="-|>", color=VERMILION, lw=1.8),
                 bbox=dict(boxstyle="round,pad=0.32", facecolor="#FFFFFF", edgecolor=VERMILION, lw=1.5))

    ax1.set_title("實驗 A：C_fly(0) = 0 V 未預充開機過壓風險", color=INDIGO, pad=10, fontsize=14.2)
    ax1.set_xlabel("開機時間 (µs) [0 – 300 µs]", color=INDIGO)
    ax1.set_ylabel("開關阻塞電壓 V_DS (V)", color=INDIGO)
    ax1.set_xlim(0, 300)
    ax1.set_ylim(0, 585)
    ax1.legend(loc="upper right", fontsize=9.6, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")

    # Right: Natural Balancing 8 ms
    ax2.fill_between(t_cyc_ms, vmin, vmax, color=INDIGO, alpha=0.14, label="開關漣波包絡線 (25 kHz)")
    ax2.plot(t_line, v_line, color=INDIGO, lw=2.8, label=f"飛跨電容平均電壓 V_Cfly（{sb['vcf_start']:.0f}V → {sb['vcf_end_8ms']:.2f}V）")
    ax2.axhline(200.0, color=TEAL, linestyle="--", lw=2.0, label="自然平衡目標 V_bus / 2 = 200.0 V")

    ax2.annotate(f"初始失衡\n{sb['vcf_start']:.0f} V (-40%)", xy=(0.08, sb["vcf_start"]), xytext=(1.35, 146),
                 color=VERMILION, fontsize=11, fontweight="bold",
                 arrowprops=dict(arrowstyle="->", color=VERMILION, lw=1.5))
    ax2.annotate(f"8 ms 自然負回饋收斂\n穩態 = {sb['vcf_end_8ms']:.2f} V", xy=(7.4, sb["vcf_end_8ms"]), xytext=(3.8, 224),
                 color=TEAL, fontsize=11.2, fontweight="bold",
                 arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=1.6),
                 bbox=dict(boxstyle="round,pad=0.3", facecolor=TEAL_BG, edgecolor=TEAL, lw=1.3))

    ax2.set_title("實驗 B：180° PS-PWM 自然均壓自動收斂過程", color=INDIGO, pad=10, fontsize=14.2)
    ax2.set_xlabel("收斂時間 (ms) [0 – 8.0 ms]", color=INDIGO)
    ax2.set_ylabel("飛跨電容電壓 V_Cfly (V)", color=INDIGO)
    ax2.set_xlim(0, 8.0)
    ax2.set_ylim(110, 248)
    ax2.legend(loc="lower right", fontsize=9.6, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")

    fig.savefig(os.path.join(OUT_DIR, "chart4_precharge_and_balancing.png"), dpi=300, facecolor="#FFFFFF", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Chart 5: HERO PFC iTHD Improvement Chart ("iTHD 如何變好" Before vs After)
# ---------------------------------------------------------------------------
def make_chart5(metrics):
    dp = load_dat("sim3_pfc_ithd.dat")
    t, vac, ib, ia = dp[:, 0], dp[:, 1], dp[:, 2], dp[:, 3]
    N = 1024
    t_uni = np.linspace(0.02, 0.04, N, endpoint=False)
    v_u = np.interp(t_uni, t, vac)
    ib_u = np.interp(t_uni, t, ib)
    ia_u = np.interp(t_uni, t, ia)
    t_ms = (t_uni - 0.02) * 1e3

    mb = metrics["pfc_before"]
    ma = metrics["pfc_after"]

    fig = plt.figure(figsize=(13.2, 5.9), dpi=300, facecolor="#FFFFFF")
    gs = fig.add_gridspec(1, 2, width_ratios=[1.18, 1.0], wspace=0.25, left=0.06, right=0.98, top=0.90, bottom=0.12)

    ax1 = fig.add_subplot(gs[0, 0])
    style_clean_axes(ax1, grid_axis="y")
    ax1.axvspan(9.1, 10.9, color=AMBER, alpha=0.14, label="過零交越畸變關鍵窗")
    ax1.plot(t_ms, v_u / 100.0, color="#CBD5E1", linestyle=":", lw=1.6, label="AC 電網電壓 V_ac / 100 (參考相位)")
    ax1.plot(t_ms, ib_u, color=VERMILION, lw=2.0, alpha=0.92,
             label=f"改善前 2L 未補償：iTHD = {mb['iTHD_pct']:.2f}% · PF = {mb['PF']:.4f}")
    ax1.plot(t_ms, ia_u, color=INDIGO, lw=2.7,
             label=f"改善後 3L + 五重對策：iTHD = {ma['iTHD_pct']:.2f}% · PF = {ma['PF']:.5f}")

    # Annotate mechanisms cleanly in upper-right empty pocket & upper-left empty pocket (no legend collision!)
    ax1.annotate("② 抵銷 C_X 超前無功電流\n(3L 減容 6.8→1.2µF + 虛擬前饋\n cos φ₁: 0.9711 → 0.99994)",
                 xy=(3.5, 3.3), xytext=(0.3, 4.15),
                 color=TEAL, fontsize=9.8, fontweight="bold",
                 arrowprops=dict(arrowstyle="-|>", color=TEAL, lw=1.5),
                 bbox=dict(boxstyle="round,pad=0.28", facecolor=TEAL_BG, edgecolor=TEAL, lw=1.2))

    ax1.annotate("① 消除過零尖峰與死區階梯\n(GaN 無 Q_rr + CMPSS 軟換向\n + 自適應死區伏秒補償)",
                 xy=(10.0, -0.05), xytext=(11.0, 2.35),
                 color=INDIGO, fontsize=9.8, fontweight="bold",
                 arrowprops=dict(arrowstyle="-|>", color=INDIGO, lw=1.5),
                 bbox=dict(boxstyle="round,pad=0.28", facecolor=SOFT_BG, edgecolor=INDIGO, lw=1.2))

    ax1.set_title("230VAC / 50Hz 20% 輕載（600W/3kW）網側電流波形對比", color=INDIGO, pad=10, fontsize=14.0)
    ax1.set_xlabel("單工頻週期時間 (ms) [50 Hz = 20 ms]", color=INDIGO)
    ax1.set_ylabel("電網輸入電流 I_ac (A)", color=INDIGO)
    ax1.set_xlim(0, 20)
    ax1.set_ylim(-6.8, 6.2)
    ax1.legend(loc="lower left", fontsize=8.8, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")

    ax2 = fig.add_subplot(gs[0, 1])
    style_clean_axes(ax2, grid_axis="y")
    hs = ["H2", "H3", "H4", "H5", "H6", "H7", "H8", "H9", "H10", "H11"]
    x = np.arange(len(hs))
    wb = 0.38
    yb = [mb["harmonics_pct"][h] for h in hs]
    ya = [ma["harmonics_pct"][h] for h in hs]

    ax2.bar(x - wb / 2, yb, width=wb, color=VERMILION, alpha=0.88, label="改善前 (iTHD 11.80% — 不合格)")
    ax2.bar(x + wb / 2, ya, width=wb, color=TEAL, alpha=0.95, label="改善後 (iTHD 0.39% — 降幅 96.7%)")
    ax2.axhline(7.5, color=INDIGO, linestyle="--", lw=1.6, label="OCP M-CRPS 20% 負載上限 (< 7.5%)")

    for idx in [1, 3, 5]:
        vb, va = yb[idx], ya[idx]
        ax2.text(x[idx] - wb / 2, vb + 0.25, f"{vb:.1f}%", ha="center", va="bottom", color=VERMILION, fontsize=10.5, fontweight="bold")
        ax2.text(x[idx] + wb / 2 + 0.16, va + 0.25, f"→{va:.2f}%", ha="center", va="bottom", color=TEAL, fontsize=9.8, fontweight="bold")

    ax2.set_title("諧波頻譜 H2–H11 壓制實測（3 / 5 / 7 次大幅歸零）", color=INDIGO, pad=10, fontsize=14.0)
    ax2.set_xlabel("諧波次數 Harmonic Order", color=INDIGO)
    ax2.set_ylabel("諧波佔基波百分比 (% of H1)", color=INDIGO)
    ax2.set_xticks(x)
    ax2.set_xticklabels(hs)
    ax2.set_ylim(0, 12.6)
    ax2.legend(loc="upper right", fontsize=9.5, frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1")

    fig.savefig(os.path.join(OUT_DIR, "chart5_pfc_ithd_improvement.png"), dpi=300, facecolor="#FFFFFF", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    with open(os.path.join(SIM_DIR, "spice_results.json"), "r", encoding="utf-8") as f:
        metrics = json.load(f)
    make_chart1()
    make_chart2()
    make_chart3(metrics)
    make_chart4(metrics)
    make_chart5(metrics)
    print("Re-generated 5 keynote charts cleanly in:", OUT_DIR)
