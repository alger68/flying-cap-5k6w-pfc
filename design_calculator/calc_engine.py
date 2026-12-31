#!/usr/bin/env python3
"""
5.6 kW 3-Level Flying Cap Server PSU — 10-Step Linked Engineering Calculation Engine.
Single source of truth matching design_calculator/index.html formulas.
Zero external dependencies (Python standard library only).
"""
import json
import math
import sys

DEFAULT_PARAMS = {
    # Step 01: System Specs
    "P_out_W": 5600.0,
    "V_out_V": 54.0,
    "V_ac_V": 230.0,
    "V_ac_max_V": 277.0,
    "f_line_Hz": 50.0,
    "f_line_max_Hz": 60.0,
    "V_bus_V": 400.0,
    "n_phases": 2,
    "eta_est_pct": 96.1,
    # Step 02: Fast / Slow Leg MOS
    "N_level": 3,
    "f_sw_kHz": 70.0,
    "R25_fast_mohm": 11.0,
    "Tj_fast_C": 95.0,
    "Qoss_fast_nC": 55.0,
    "Qg_fast_nC": 60.0,
    "R25_slow_mohm": 8.5,
    "n_slow_par": 2,
    "Tj_slow_C": 82.5,
    "k_wc": 1.24,
    # Step 03: 3L PFC Inductor
    "ripple_target_pct": 30.0,
    "L_rolloff_pct": 42.3,
    "AL_nH": 83.1,
    "Ae_cm2": 1.99,
    "le_cm": 10.74,
    "H50_Oe": 102.4,
    "Rdc_ind_mohm": 21.0,
    # Step 04: Flying Cap C_fly
    "dV_cfly_pct": 4.0,
    "mlcc_derate_pct": 50.0,
    "cfly_esr_mohm": 1.2,
    "R_pre_Mohm": 2.0,
    # Step 05: DC Bus & Active Hold-up
    "C_bus_uF": 1800.0,
    "t_hold_ms": 12.0,
    "C_buf_uF": 1120.0,
    "V_buf_hi_V": 380.0,
    "V_buf_lo_V": 100.0,
    "buf_cap_tol_pct": 10.0,
    "P_buf_idle_W": 0.63,
    # Step 06: DM EMI Middlebrook Rd-Cd
    "L_dm2_uH": 35.0,
    "C_x1_uF": 0.68,
    "C_x2_uF": 0.68,
    "C_d2_uF": 1.80,
    # Step 07: CM EMI & IEC 62368-1 Leakage
    "I_leak_target_mA": 2.5,
    "C_y_each_nF": 4.7,
    "n_cy_total": 4,
    "L_cm_mH": 2.2,
    "n_cm_stages": 2,
    # Step 08: 350 kHz Matrix LLC & SR
    "f_r_kHz": 350.0,
    "Ln_ratio": 10.0,
    "L_r_uH": 5.16,
    "t_dead_llc_ns": 40.0,
    "Coss_llc_pF": 205.0,
    "R_sr_mohm": 1.8,
    "n_sr_par": 8,
    # Step 09: 70 kHz Digital Control
    "t_isr_us": 4.25,
    "t_dt_max_ns": 80.0,
    "t_dt_fixed_ns": 50.0,
    "I_zc_test_A": 0.30,
    "fc_nom_kHz": 4.5,
}


def run_all_steps(p: dict) -> dict:
    # Step 01: System Power Flow
    P_out = p["P_out_W"]
    V_out = p["V_out_V"]
    V_ac = p["V_ac_V"]
    V_bus = p["V_bus_V"]
    n_ph = max(1, int(p["n_phases"]))
    eta_est = p["eta_est_pct"] / 100.0
    I_out_max = P_out / V_out
    P_in_100 = P_out / eta_est
    I_ac_rms_100 = P_in_100 / V_ac
    I_ac_pk_100 = I_ac_rms_100 * math.sqrt(2.0)
    I_pk_ph = I_ac_pk_100 / n_ph
    P_in_50 = (P_out * 0.5) / 0.9704
    I_ac_rms_50 = P_in_50 / V_ac
    boost_ratio = V_bus / (V_ac * math.sqrt(2.0))

    s1 = {
        "I_out_max_A": round(I_out_max, 2),
        "P_in_100_W": round(P_in_100, 1),
        "I_ac_rms_100_A": round(I_ac_rms_100, 2),
        "I_ac_pk_100_A": round(I_ac_pk_100, 2),
        "I_pk_ph_A": round(I_pk_ph, 2),
        "I_ac_rms_50_A": round(I_ac_rms_50, 2),
        "boost_ratio": round(boost_ratio, 3),
        "pass": I_ac_rms_100 <= 32.0 and boost_ratio >= 1.10,
    }

    # Step 02: Fast / Slow Leg MOS Rating & Loss
    N = max(2, int(p["N_level"]))
    M = N - 1
    V_ds_fast = V_bus / M
    V_rate_fast_min = V_ds_fast * 1.5
    V_ds_slow = V_bus
    V_rate_slow_min = V_ds_slow * 1.5
    sw_per_phase = 2 * M + 2
    drv_per_phase = (2 * N - 3) + 2
    # Slow-leg loss at 50% load (worst-case)
    R_sl_wc = (p["R25_slow_mohm"] * 1e-3 / p["n_slow_par"]) * (((p["Tj_slow_C"] + 273.15) / 298.15) ** 2.4) * p["k_wc"]
    P_slow_50 = (I_ac_rms_50 ** 2) * R_sl_wc
    P_slow_100 = (I_ac_rms_100 ** 2) * R_sl_wc
    # Fast-leg conduction + switching estimate at 50% load (2 phases)
    R_fast_wc = (p["R25_fast_mohm"] * 1e-3) * (((p["Tj_fast_C"] + 273.15) / 298.15) ** 1.35) * p["k_wc"]
    I_ph_rms_50 = I_ac_rms_50 / n_ph
    P_fast_cond_50 = n_ph * M * (I_ph_rms_50 ** 2) * R_fast_wc
    P_fast_sw_50 = n_ph * (2 * M) * (0.5 * (p["Qoss_fast_nC"] * 1e-9) * V_ds_fast + p["Qg_fast_nC"] * 1e-9 * 15.0) * (p["f_sw_kHz"] * 1e3)

    s2 = {
        "M_scale": M,
        "voltsec_pct": round(100.0 / (M * M), 2),
        "V_ds_fast_V": round(V_ds_fast, 1),
        "V_rate_fast_min_V": round(V_rate_fast_min, 0),
        "V_ds_slow_V": round(V_ds_slow, 1),
        "V_rate_slow_min_V": round(V_rate_slow_min, 0),
        "sw_per_phase": sw_per_phase,
        "drv_per_phase": drv_per_phase,
        "R_sl_wc_mohm": round(R_sl_wc * 1e3, 2),
        "P_slow_50_W": round(P_slow_50, 2),
        "P_slow_100_W": round(P_slow_100, 2),
        "P_fast_est_50_W": round(P_fast_cond_50 + P_fast_sw_50, 2),
        "pass": P_slow_50 <= 2.0 and V_rate_slow_min <= 650.0,
    }

    # Step 03: 3-Level / N-Level PFC Inductor 6-Step Design
    f_sw = p["f_sw_kHz"] * 1e3
    f_eff = M * f_sw
    dI_target = I_pk_ph * (p["ripple_target_pct"] / 100.0)
    # General N-level max volt-sec ripple: V_bus / (4 * M^2 * f_sw * L_eff)
    L_eff_min_uH = (V_bus / (4.0 * (M * M) * f_sw * dI_target)) * 1e6
    roll_keep = max(0.25, 1.0 - p["L_rolloff_pct"] / 100.0)
    L0_target_uH = L_eff_min_uH / roll_keep
    N_turns = max(1, round(math.sqrt((L0_target_uH * 1e3) / p["AL_nH"])))
    L0_actual_uH = (p["AL_nH"] * (N_turns ** 2)) / 1e3
    H_pk_Oe = (0.4 * math.pi * N_turns * I_pk_ph) / p["le_cm"]
    perm_keep = 1.0 / (1.0 + (H_pk_Oe / p["H50_Oe"]) ** 1.24)
    L_sat_uH = L0_actual_uH * perm_keep
    dI_actual_A = V_bus / (4.0 * (M * M) * f_sw * (L_sat_uH * 1e-6))
    dI_actual_pct = (dI_actual_A / I_pk_ph) * 100.0
    B_ac_mT = ((L_sat_uH * 1e-6) * (dI_actual_A / 2.0)) / (N_turns * (p["Ae_cm2"] * 1e-4)) * 1e3
    P_cu_ind_50 = n_ph * (I_ph_rms_50 ** 2) * (p["Rdc_ind_mohm"] * 1e-3) * 1.18

    s3 = {
        "f_eff_kHz": round(f_eff / 1e3, 1),
        "dI_target_A": round(dI_target, 2),
        "L_eff_min_uH": round(L_eff_min_uH, 1),
        "L0_target_uH": round(L0_target_uH, 1),
        "N_turns": N_turns,
        "L0_actual_uH": round(L0_actual_uH, 1),
        "H_pk_Oe": round(H_pk_Oe, 1),
        "perm_keep_pct": round(perm_keep * 100.0, 1),
        "L_sat_uH": round(L_sat_uH, 1),
        "dI_actual_A": round(dI_actual_A, 2),
        "dI_actual_pct": round(dI_actual_pct, 1),
        "B_ac_mT": round(B_ac_mT, 1),
        "P_cu_ind_50_W": round(P_cu_ind_50, 2),
        "pass": L_sat_uH >= L_eff_min_uH * 0.95 and B_ac_mT <= 35.0,
    }

    # Step 04: Flying Cap C_fly & Pre-charge
    V_cfly = V_bus / M if M > 1 else 0.0
    dV_cfly_V = V_cfly * (p["dV_cfly_pct"] / 100.0) if M > 1 else 0.0
    C_eff_min_uF = (I_pk_ph / (M * f_sw * dV_cfly_V)) * 1e6 if (M > 1 and dV_cfly_V > 0) else 0.0
    C_nom_uF = C_eff_min_uF / max(0.2, 1.0 - p["mlcc_derate_pct"] / 100.0) if M > 1 else 0.0
    I_cfly_rms = I_ac_rms_100 / n_ph * 0.707 if M > 1 else 0.0
    P_cfly_esr_W = n_ph * max(0, M - 1) * (I_cfly_rms ** 2) * (p["cfly_esr_mohm"] * 1e-3)
    tau_pre_s = (p["R_pre_Mohm"] * 1e6) * (max(1.0, C_eff_min_uF) * 1e-6)
    s4 = {
        "V_cfly_V": round(V_cfly, 1),
        "dV_cfly_V": round(dV_cfly_V, 2),
        "C_eff_min_uF": round(C_eff_min_uF, 2),
        "C_nom_uF": round(C_nom_uF, 2),
        "I_cfly_rms_A": round(I_cfly_rms, 2),
        "P_cfly_esr_W": round(P_cfly_esr_W, 3),
        "tau_pre_s": round(tau_pre_s, 1),
        "interlock_V": 10.0,
        "pass": True if M == 1 else (dV_cfly_V <= V_cfly * 0.06 and P_cfly_esr_W < 1.0),
    }

    # Step 05: DC Bus & 12 ms Active Hold-up
    C_bus = p["C_bus_uF"] * 1e-6
    dV_2f_100 = P_in_100 / (2.0 * math.pi * p["f_line_Hz"] * V_bus * C_bus)
    # 5% decoupled burst ripple (200 Hz LLC burst, ~1.2 ms pulse @ 280 W avg -> delta_E ~ 1.68 J)
    dV_5pct_burst = (P_out * 0.05 / 200.0) / (C_bus * V_bus) * 1.2
    E_req_J = (P_out / 0.97) * (p["t_hold_ms"] * 1e-3)
    E_buf_nom_J = 0.5 * (p["C_buf_uF"] * 1e-6) * (p["V_buf_hi_V"] ** 2 - p["V_buf_lo_V"] ** 2)
    E_buf_min_J = E_buf_nom_J * (1.0 - p["buf_cap_tol_pct"] / 100.0)
    margin_nom_pct = ((E_buf_nom_J / E_req_J) - 1.0) * 100.0
    margin_min_pct = ((E_buf_min_J / E_req_J) - 1.0) * 100.0
    s5 = {
        "dV_2f_100_Vpp": round(dV_2f_100, 2),
        "dV_5pct_burst_Vpp": round(dV_5pct_burst, 2),
        "E_req_J": round(E_req_J, 2),
        "E_buf_nom_J": round(E_buf_nom_J, 2),
        "E_buf_min_J": round(E_buf_min_J, 2),
        "margin_nom_pct": round(margin_nom_pct, 1),
        "margin_min_pct": round(margin_min_pct, 1),
        "P_buf_idle_W": p["P_buf_idle_W"],
        "pass": E_buf_nom_J >= E_req_J and p["P_buf_idle_W"] <= 1.2,
    }

    # Step 06: DM EMI Middlebrook Rd-Cd
    L_dm2 = p["L_dm2_uH"] * 1e-6
    C_x2 = p["C_x2_uF"] * 1e-6
    C_d2 = p["C_d2_uF"] * 1e-6
    f_res_dm_kHz = 1.0 / (2.0 * math.pi * math.sqrt(L_dm2 * C_x2)) / 1e3
    R0 = math.sqrt(L_dm2 / C_x2)
    n_damp = C_d2 / C_x2
    Rd_opt = R0 * math.sqrt(((2.0 + n_damp) * (4.0 + 3.0 * n_damp)) / (2.0 * (n_damp ** 2) * (4.0 + n_damp)))
    Q_opt = math.sqrt((2.0 * (2.0 + n_damp)) / (n_damp ** 2))
    X_cd_50 = 1.0 / (2.0 * math.pi * p["f_line_Hz"] * C_d2)
    I_cd_50 = V_ac / math.sqrt(X_cd_50 ** 2 + Rd_opt ** 2)
    P_rd_50 = (I_cd_50 ** 2) * Rd_opt
    C_x_main = p["C_x1_uF"] + p["C_x2_uF"]
    C_x_tot = C_x_main + p["C_d2_uF"]
    I_c_ac = 2.0 * math.pi * p["f_line_Hz"] * V_ac * (C_x_tot * 1e-6)
    I_real_5 = ((P_out * 0.05) / 0.94) / V_ac
    pf_5pct = I_real_5 / math.sqrt(I_real_5 ** 2 + I_c_ac ** 2)
    s6 = {
        "f_res_dm_kHz": round(f_res_dm_kHz, 1),
        "R0_ohm": round(R0, 3),
        "n_damp": round(n_damp, 2),
        "Rd_opt_ohm": round(Rd_opt, 2),
        "Q_opt": round(Q_opt, 3),
        "X_cd_50_ohm": round(X_cd_50, 1),
        "P_rd_50_W": round(P_rd_50, 3),
        "C_x_main_uF": round(C_x_main, 2),
        "C_x_tot_uF": round(C_x_tot, 2),
        "I_c_ac_A": round(I_c_ac, 3),
        "pf_5pct": round(pf_5pct, 3),
        "pass": Q_opt < 1.2 and C_x_main <= 1.5 and C_x_tot <= 3.2 and P_rd_50 < 0.25,
    }

    # Step 07: CM EMI & IEC 62368-1 Leakage
    C_y_max_nF = (p["I_leak_target_mA"] * 1e-3) / (2.0 * math.pi * p["f_line_max_Hz"] * p["V_ac_max_V"]) * 1e9
    C_y_tot_nF = p["C_y_each_nF"] * p["n_cy_total"]
    I_leak_actual_mA = 2.0 * math.pi * p["f_line_max_Hz"] * p["V_ac_max_V"] * (C_y_tot_nF * 1e-9) * 1e3
    C_y_per_stage_F = (C_y_tot_nF / max(1, p["n_cm_stages"])) * 1e-9
    f_c_cm_kHz = 1.0 / (2.0 * math.pi * math.sqrt((p["L_cm_mH"] * 1e-3) * C_y_per_stage_F)) / 1e3
    att_150k_dB = p["n_cm_stages"] * max(0.0, 40.0 * math.log10(150.0 / f_c_cm_kHz))
    cm_dvdt_bonus_dB = round(20.0 * math.log10(M), 1)
    s7 = {
        "C_y_max_nF": round(C_y_max_nF, 1),
        "C_y_tot_nF": round(C_y_tot_nF, 1),
        "I_leak_actual_mA": round(I_leak_actual_mA, 2),
        "f_c_cm_kHz": round(f_c_cm_kHz, 1),
        "att_150k_dB": round(att_150k_dB, 1),
        "cm_dvdt_bonus_dB": cm_dvdt_bonus_dB,
        "pass": I_leak_actual_mA < 3.5 and att_150k_dB >= 45.0,
    }

    # Step 08: 350 kHz Matrix LLC & SR
    n_turns_ratio = V_bus / V_out
    L_r = p["L_r_uH"] * 1e-6
    L_m = L_r * p["Ln_ratio"]
    f_r = p["f_r_kHz"] * 1e3
    C_r_nF = 1.0 / (((2.0 * math.pi * f_r) ** 2) * L_r) * 1e9
    I_m_pk = (V_bus / (4.0 * L_m * f_r))
    Q_zvs_avail_nC = I_m_pk * (p["t_dead_llc_ns"] * 1e-9) * 1e9
    Q_zvs_req_nC = 2.0 * (p["Coss_llc_pF"] * 1e-12) * V_bus * 1e9
    zvs_margin = Q_zvs_avail_nC / max(1.0, Q_zvs_req_nC)
    # SR conduction loss at 50% load (I_out = 51.85 A)
    I_out_50 = (P_out * 0.5) / V_out
    P_sr_50_W = ((I_out_50 * 1.11) ** 2) * (p["R_sr_mohm"] * 1e-3 / (p["n_sr_par"] / 2.0)) * 1.25
    s8 = {
        "n_ratio": round(n_turns_ratio, 3),
        "L_m_uH": round(L_m * 1e6, 2),
        "C_r_nF": round(C_r_nF, 2),
        "I_m_pk_A": round(I_m_pk, 2),
        "zvs_margin": round(zvs_margin, 2),
        "P_sr_50_W": round(P_sr_50_W, 2),
        "pass": zvs_margin >= 1.20,
    }

    # Step 09: 70 kHz Digital Control, L(i) & Zero-Crossing
    T_isr_us = 1e6 / f_sw
    isr_load_pct = (p["t_isr_us"] / T_isr_us) * 100.0
    Q_oss_eff_nC = 2.0 * p["Qoss_fast_nC"]
    I_crit_A = Q_oss_eff_nC / p["t_dt_max_ns"]
    I_t = p["I_zc_test_A"]
    if I_t >= I_crit_A:
        t_err_ns = p["t_dt_max_ns"] - Q_oss_eff_nC / (2.0 * I_t)
    else:
        t_err_ns = (I_t * (p["t_dt_max_ns"] ** 2)) / (2.0 * Q_oss_eff_nC)
    overcomp_x = p["t_dt_fixed_ns"] / max(0.1, t_err_ns)
    fc_uncomp_kHz = p["fc_nom_kHz"] / max(0.25, perm_keep)
    s9 = {
        "T_isr_us": round(T_isr_us, 3),
        "isr_load_pct": round(isr_load_pct, 1),
        "Q_oss_eff_nC": round(Q_oss_eff_nC, 1),
        "I_crit_A": round(I_crit_A, 3),
        "t_err_ns": round(t_err_ns, 2),
        "overcomp_x": round(overcomp_x, 2),
        "fc_uncomp_kHz": round(fc_uncomp_kHz, 2),
        "kp_scale_100": round(perm_keep, 3),
        "pass": p["t_isr_us"] < 6.5 and isr_load_pct < 46.0,
    }

    # Step 10: 5-Point Ruby Summary (anchored on computed 50% stage breakdown + physical load scaling)
    # Fixed (I^0): P_buf_idle_W, P_rd_50; Conduction (I^2R): P_slow_50, P_sr_50; Topology: delta_N_50
    ruby_lim = {5: 90.0, 10: 91.0, 20: 95.0, 50: 96.5, 100: 92.0}
    scale_loss_ref = {5: 14.60, 10: 20.18, 20: 45.98, 50: 85.48, 100: 227.78}
    # Exact 5.6 kW baseline references (no rounding drift)
    base_I_ac_50 = ((5600.0 * 0.5) / 0.9704) / 230.0
    base_R_sl_wc = (8.5e-3 / 2.0) * (((82.5 + 273.15) / 298.15) ** 2.4) * 1.24
    base_50_slow = (base_I_ac_50 ** 2) * base_R_sl_wc
    base_50_buf = 0.63
    base_n_d = 1.80 / 0.68
    base_R0 = math.sqrt(35e-6 / 0.68e-6)
    base_Rd = base_R0 * math.sqrt(((2.0 + base_n_d) * (4.0 + 3.0 * base_n_d)) / (2.0 * (base_n_d ** 2) * (4.0 + base_n_d)))
    base_X_cd = 1.0 / (2.0 * math.pi * 50.0 * 1.80e-6)
    base_50_rd = ((230.0 / math.sqrt(base_X_cd ** 2 + base_Rd ** 2)) ** 2) * base_Rd
    base_50_sr = ((((5600.0 * 0.5) / 54.0) * 1.11) ** 2) * (1.8e-3 / 4.0) * 1.25
    delta_N_50 = 14.8 if N == 2 else (0.0 if N == 3 else (3.2 if N == 4 else 7.5))
    delta_fixed = (p["P_buf_idle_W"] - base_50_buf) + (P_rd_50 - base_50_rd)
    delta_cond_50 = (P_slow_50 - base_50_slow) + (P_sr_50_W - base_50_sr)
    pwr_scale = P_out / 5600.0
    rows_5pt = []
    all_ruby_pass = True
    for lp in (5, 10, 20, 50, 100):
        po = P_out * lp / 100.0
        pl = max(2.0, scale_loss_ref[lp] * pwr_scale + delta_fixed + delta_cond_50 * ((lp / 50.0) ** 2) + delta_N_50 * (lp / 50.0))
        eff = (po / (po + pl)) * 100.0
        ok = eff >= ruby_lim[lp]
        if not ok:
            all_ruby_pass = False
        rows_5pt.append({
            "load_pct": lp, "P_out_W": round(po, 1), "P_loss_W": round(pl, 2),
            "eff_pct": round(eff, 3), "ruby_lim_pct": ruby_lim[lp],
            "margin_pct": round(eff - ruby_lim[lp], 3), "pass": ok,
        })

    s10 = {"rows": rows_5pt, "delta_N_50_W": delta_N_50, "all_ruby_pass": all_ruby_pass, "pass": all_ruby_pass}
    return {
        "params": p, "s1": s1, "s2": s2, "s3": s3, "s4": s4, "s5": s5,
        "s6": s6, "s7": s7, "s8": s8, "s9": s9, "s10": s10,
    }


def main():
    res = run_all_steps(DEFAULT_PARAMS)
    if "--json" in sys.argv:
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return
    print("=== 5.6 kW 3LFC 10-Step Engineering Calculation Engine Self-Test ===")
    for k in ("s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10"):
        st = "PASS" if res[k]["pass"] else "FAIL"
        print(f"[{st}] {k.upper()}: {res[k]}")
    assert all(res[k]["pass"] for k in ("s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10"))
    print("ALL 10 STEPS PASSED!")


if __name__ == "__main__":
    main()
