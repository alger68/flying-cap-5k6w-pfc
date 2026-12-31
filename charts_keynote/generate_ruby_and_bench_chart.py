import os
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
os.makedirs(OUT_DIR, exist_ok=True)

INDIGO = "#0B1F3A"
VERMILION = "#C83E2B"
TEAL = "#0F766E"
AMBER = "#D97706"
SLATE = "#64748B"
GRID = "#E2E8F0"
SOFT_BG = "#F8FAFC"
DANGER_BG = "#FEF2F2"
TEAL_BG = "#F0FDFA"

plt.rcParams.update({
    "font.sans-serif": ["PingFang HK", "Hiragino Sans", "Heiti TC", "STHeiti", "Arial Unicode MS"],
    "axes.unicode_minus": False,
    "figure.facecolor": "#FFFFFF",
    "axes.facecolor": "#FFFFFF",
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 1.0,
    "font.size": 11.5,
    "axes.titlesize": 14.0,
    "axes.titleweight": "bold",
    "axes.labelsize": 12.0,
    "axes.labelweight": "bold",
    "xtick.labelsize": 11.0,
    "ytick.labelsize": 11.0,
    "legend.fontsize": 9.8,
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


def compute_system_model():
    # Pull 100% canonical numbers directly from loss_budget_5k6w.json & bench_spice_results.json
    lb_path = os.path.join(BASE_DIR, "ruby_solution", "loss_budget_5k6w.json")
    sp_path = os.path.join(BASE_DIR, "ruby_solution", "spice_bench", "bench_spice_results.json")
    with open(lb_path, encoding="utf-8") as f:
        lb_json = json.load(f)
    with open(sp_path, encoding="utf-8") as f:
        sp_json = json.load(f)

    loads_pct = [5, 10, 20, 50, 100]
    P_out = [5600.0 * l / 100.0 for l in loads_pct]
    ruby_eff = [90.0, 91.0, 95.0, 96.5, 92.0]
    titanium_eff = [None, 90.0, 94.0, 96.0, 91.0]

    raw_wc = lb_json["results"]["230VAC_50Hz"]
    c230_wc = {str(int(r["load_pct"])): r for r in raw_wc} if isinstance(raw_wc, list) else raw_wc
    raw_typ = lb_json["typical_corner_summary"]["230VAC_50Hz"]
    c230_typ = {str(int(r["load_pct"])): r for r in raw_typ} if isinstance(raw_typ, list) else raw_typ
    eff_wc = [round(float(c230_wc[str(l)]["efficiency_pct"]), 3) for l in loads_pct]
    eff_typ = [round(float(c230_typ[str(l)]["eff_pct"]), 3) for l in loads_pct]

    p50 = c230_wc["50"]
    st50 = p50["stage_loss_W"]
    pin50 = float(p50["P_in_W"])

    lp = sp_json["load_points"]
    mcrps_ithd_limit = [float(lp[f"{l}pct"]["mcrps_iTHD_limit_pct"]) for l in loads_pct]
    ithd_before = [round(float(lp[f"{l}pct"]["before"]["iTHD_H2_H40_pct"]), 2) for l in loads_pct]
    ithd_after = [round(float(lp[f"{l}pct"]["after"]["iTHD_H2_H40_pct"]), 2) for l in loads_pct]

    return {
        "source": "loss_budget_5k6w.json (wc & typ, 230VAC/50Hz) + bench_spice_results.json (ngspice-47)",
        "loads_pct": loads_pct,
        "P_out_W": P_out,
        "ruby_min_eff": ruby_eff,
        "achieved_eff": eff_wc,
        "typical_eff": eff_typ,
        "loss_50pct_W": {
            "EMI_Inrush": round(float(st50["S1_input_EMI_relays"]), 2),
            "PFC_3LFC": round(float(st50["S2_3LFC_TP_PFC"]), 2),
            "Active_Buffer": round(float(st50["S3_active_holdup_buffer"]), 2),
            "LLC_Matrix_SR": round(float(st50["S4_LLC_matrix_SR"]), 2),
            "ORing_Busbar": round(float(st50["S5_output_ORing"]), 2),
            "Aux_MCU_Fan": round(float(st50["S6_aux_mcu_fan"]), 2),
            "Total_Loss_W": round(float(p50["P_loss_total_W"]), 2),
            "Total_Loss_pct_of_Pin": round(float(p50["P_loss_total_W"]) / pin50 * 100.0, 2),
            "P_in_W": round(pin50, 2),
        },
        "loss_5pct_total_W": round(float(c230_wc["5"]["P_loss_total_W"]), 2),
        "mcrps_ithd_limit": mcrps_ithd_limit,
        "ithd_bench_naive": ithd_before,
        "ithd_bench_fixed": ithd_after,
        "titanium_eff": titanium_eff,
    }


def plot_chart6(res):
    fig = plt.figure(figsize=(13.4, 6.1), dpi=300, facecolor="#FFFFFF")
    gs = fig.add_gridspec(1, 2, width_ratios=[1.05, 1.12], wspace=0.24, left=0.06, right=0.98, top=0.88, bottom=0.13)

    loads = np.array(res["loads_pct"])
    x_idx = np.arange(len(loads))
    x_labels = ["5%\n(280W)", "10%\n(560W)", "20%\n(1.12kW)", "50%\n(2.8kW)", "100%\n(5.6kW)"]

    # Left: ngspice-47 Non-Ideal iTHD vs OCP M-CRPS Limits (cap 5% 94.41% visual bar at 15.6% with break slash)
    ax1 = fig.add_subplot(gs[0, 0])
    style_ax(ax1, grid_axis="y")
    wb = 0.34
    y_naive = res["ithd_bench_naive"]
    y_naive_plot = [min(v, 15.6) for v in y_naive]
    y_fixed = res["ithd_bench_fixed"]
    y_lim = res["mcrps_ithd_limit"]

    ax1.bar(x_idx - wb / 2, y_naive_plot, width=wb, color=VERMILION, alpha=0.86,
            label="Before：未補償 / 5% PFC 打嗝（全段 FAIL）")
    ax1.bar(x_idx + wb / 2, y_fixed, width=wb, color=TEAL, alpha=0.95,
            label="After：3LFC 全鏈路補償 ＋ 前後級脫鉤（全段 PASS）")

    # Visual break slash on 5% bar (94.41%)
    bx = x_idx[0] - wb / 2
    ax1.plot([bx - 0.19, bx + 0.19], [13.2, 13.8], color="#FFFFFF", lw=4.5, zorder=6)
    ax1.plot([bx - 0.19, bx + 0.19], [13.2, 13.8], color=INDIGO, lw=1.4, zorder=7)
    ax1.plot([bx - 0.19, bx + 0.19], [13.65, 14.25], color=INDIGO, lw=1.4, zorder=7)

    # Draw M-CRPS staircase limit line
    ax1.step(x_idx, y_lim, where="mid", color=INDIGO, linestyle="--", lw=2.2,
             label="OCP M-CRPS 規範上限 (8.5→8.5→7.5→5.0→3.5%)")
    ax1.scatter(x_idx, y_lim, color=INDIGO, s=42, zorder=5)

    for i in range(len(loads)):
        lbl_b = f"{y_naive[i]:.2f}%\n(Burst)" if i == 0 else f"{y_naive[i]:.2f}%"
        ax1.text(x_idx[i] - wb / 2, y_naive_plot[i] + 0.32, lbl_b,
                 ha="center", va="bottom", color=VERMILION, fontsize=9.0, fontweight="bold")
        ax1.text(x_idx[i] + wb / 2, y_fixed[i] + 0.32, f"{y_fixed[i]:.2f}%",
                 ha="center", va="bottom", color=TEAL, fontsize=9.4, fontweight="bold")

    ax1.annotate("5% 載禁止 PFC 打嗝！\n改由後級 LLC 跳週期\n＋ 前級 70 kHz 連續抽電脫鉤",
                 xy=(0 + wb / 2, 5.4), xytext=(1.55, 14.0),
                 color=VERMILION, fontsize=9.3, fontweight="bold",
                 arrowprops=dict(arrowstyle="-|>", color=VERMILION, lw=1.5),
                 bbox=dict(boxstyle="round,pad=0.3", facecolor=DANGER_BG, edgecolor=VERMILION, lw=1.2))

    ax1.set_title("ngspice-47 非理想模擬：五點 iTHD 對標 OCP M-CRPS", color=INDIGO, pad=12)
    ax1.set_xlabel("負載百分比（5.6 kW M-CRPS @ 230 VAC / 50 Hz）", color=INDIGO)
    ax1.set_ylabel("輸入電流總諧波失真 iTHD (H2–H40, %)", color=INDIGO)
    ax1.set_xticks(x_idx)
    ax1.set_xticklabels(x_labels)
    ax1.set_ylim(0, 18.8)
    ax1.legend(loc="upper right", frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=8.8)

    # Right: 80 PLUS Ruby vs Titanium Curve + Canonical 50% Load 85.48 W Loss Budget
    ax2 = fig.add_subplot(gs[0, 1])
    style_ax(ax2, grid_axis="y")

    tit_x = x_idx[1:]
    tit_y = [res["titanium_eff"][i] for i in range(1, 5)]
    ax2.plot(tit_x, tit_y, color=SLATE, linestyle=":", marker="s", markersize=5.5, lw=1.9,
             label="80 PLUS Titanium 舊頂規 (50% ≥ 96.0%)")
    ax2.plot(x_idx, res["ruby_min_eff"], color=VERMILION, linestyle="--", marker="D", markersize=6.2, lw=2.1,
             label="80 PLUS Ruby 紅寶石門檻 (5% ≥ 90% · 50% ≥ 96.5%)")
    ax2.plot(x_idx, res["typical_eff"], color=TEAL, linestyle="-.", marker="^", markersize=6.0, lw=2.0,
             label="物理模型常溫典型 (Typ: 50% 97.56%)")
    ax2.plot(x_idx, res["achieved_eff"], color=INDIGO, linestyle="-", marker="o", markersize=7.2, lw=2.8,
             label="物理模型量產最壞角 (WC: 50% 97.04%)")

    for i, (yr, yw, yt) in enumerate(zip(res["ruby_min_eff"], res["achieved_eff"], res["typical_eff"])):
        ax2.text(x_idx[i], yt + 0.28, f"{yt:.2f}%", ha="center", va="bottom", color=TEAL, fontsize=8.8, fontweight="bold")
        dy_w = -0.34 if i != 0 else -0.38
        ax2.text(x_idx[i], yw + dy_w, f"{yw:.2f}%", ha="center", va="top", color=INDIGO, fontsize=9.2, fontweight="bold")
        if i in (0, 2, 3, 4):
            ax2.text(x_idx[i], yr - 0.42, f"Ruby {yr:.1f}%", ha="center", va="top", color=VERMILION, fontsize=8.3, fontweight="bold")

    lb = res["loss_50pct_W"]
    pin = lb["P_in_W"]
    budget_txt = (
        f"50% 負載 (2800W) 量產最壞角六級損耗帳本（總損耗 {lb['Total_Loss_W']:.2f} W = {lb['Total_Loss_pct_of_Pin']:.2f}%）\n"
        f" • S1 EMI + 繼電器：{lb['EMI_Inrush']:.2f} W ({lb['EMI_Inrush']/pin*100:.2f}%)   • S2 3LFC 混合 PFC：{lb['PFC_3LFC']:.2f} W ({lb['PFC_3LFC']/pin*100:.2f}%)\n"
        f" • S3 並聯主動緩衝：{lb['Active_Buffer']:.2f} W ({lb['Active_Buffer']/pin*100:.2f}%)   • S4 GaN 矩陣 LLC+SR：{lb['LLC_Matrix_SR']:.2f} W ({lb['LLC_Matrix_SR']/pin*100:.2f}%)\n"
        f" • S5 54V ORing/排：{lb['ORing_Busbar']:.2f} W ({lb['ORing_Busbar']/pin*100:.2f}%)   • S6 雙MCU/風扇/輔源：{lb['Aux_MCU_Fan']:.2f} W ({lb['Aux_MCU_Fan']/pin*100:.2f}%)"
    )
    ax2.text(0.82, 88.45, budget_txt, ha="left", va="bottom", color=INDIGO, fontsize=8.5, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.36", facecolor=TEAL_BG, edgecolor=TEAL, lw=1.3))

    ax2.set_title("5.6 kW 80 PLUS Ruby 物理損耗模型效率曲線與六級配額", color=INDIGO, pad=12)
    ax2.set_xlabel("負載百分比（5% 極輕載至 100% 滿載 · 230 VAC）", color=INDIGO)
    ax2.set_ylabel("整機 AC-DC 轉換效率 (%)", color=INDIGO)
    ax2.set_xticks(x_idx)
    ax2.set_xticklabels(x_labels)
    ax2.set_ylim(88.1, 99.1)
    ax2.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=8.5)

    out_png = os.path.join(OUT_DIR, "chart6_ruby_loss_budget_and_bench_ithd.png")
    fig.savefig(out_png, dpi=300, facecolor="#FFFFFF", bbox_inches="tight")
    plt.close(fig)
    return out_png


if __name__ == "__main__":
    res = compute_system_model()
    png_path = plot_chart6(res)
    with open(os.path.join(OUT_DIR, "ruby_and_bench_model.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    print("Generated:", png_path)
    print(json.dumps(res, indent=2, ensure_ascii=False))
