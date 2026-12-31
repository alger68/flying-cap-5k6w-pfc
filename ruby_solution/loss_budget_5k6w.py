#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
loss_budget_5k6w.py
===================
5.6 kW OCP M-CRPS AI-Server PSU -- physics-based, stage-by-stage loss budget
(80 PLUS Ruby 230 V / 277 V redundant  +  OCP M-CRPS Sec 5.1.1 PF/iTHD).

Architecture (shared swarm contract):
  AC 180-305 VAC -> [S1] fuse + dual inrush relays + 2-stage CM/DM EMI + Rd-Cd damping
                 -> [S2] 2-phase interleaved 3-Level Flying-Cap bridgeless totem-pole PFC
                        (f_sw = 70 kHz per switch, f_eff = 140 kHz per phase), 400 V DC bus
                 -> [S3] parallel active hold-up energy buffer (aux boost, 12 ms @ 5.6 kW)
                 -> [S4] 2-phase 350 kHz CoolGaN full-bridge matrix-planar LLC (DCX, f_sw = f_r,
                        Ln = 10) + direct-soldered OptiMOS SR (full-bridge rectifier)
                 -> [S5] 54 V output busbar + ideal-diode ORing      -> 54 V / 103.7 A
                 -> [S6] GaN QR aux flyback + dual MCU / isolators + smart fan

NOTHING in this file is a hard-coded efficiency.  Every loss term is computed from a
component parameter (R_DS(on)(Tj), E_on/E_off/Q_oss, Steinmetz core-loss fits, DCR/R_ac,
ESR/tan-delta, Q_g*V*f, quiescent currents) and the operating currents that result from
an exact fixed-point power-flow solution (output -> input).  Efficiency is then
eta = P_out / (P_out + sum(stage losses)).

Run:  python3 ruby_solution/loss_budget_5k6w.py      (writes loss_budget_5k6w.json)
"""
import cmath
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
JSON_PATH = os.path.join(HERE, "loss_budget_5k6w.json")

# =============================================================================
# 0. System contract
# =============================================================================
P_RATED = 5600.0                       # W, main 54 V output
V_OUT = 54.0                           # V
I_OUT_RATED = P_RATED / V_OUT          # 103.7 A
LOAD_PCT = [5, 10, 20, 50, 100]
LINES = [
    {"name": "230VAC_50Hz", "V_ac": 230.0, "f_line": 50.0},
    {"name": "277VAC_60Hz", "V_ac": 277.0, "f_line": 60.0},
]
V_BUS = 400.0                          # V, regulated DC bus (+-1 % DC set-point band)

RUBY_EFF = {5: 90.0, 10: 91.0, 20: 95.0, 50: 96.5, 100: 92.0}          # %
RUBY_PF = {5: 0.90, 10: 0.90, 20: 0.96, 50: 0.96, 100: 0.96}
MCRPS_ITHD_SPEC = {5: 8.5, 10: 8.5, 20: 7.5, 50: 5.0, 100: 3.5}        # % OCP M-CRPS specification ceiling
MCRPS_ITHD_LIMIT = {5: 8.5, 10: 7.5, 20: 5.0, 50: 3.5, 100: 3.5}       # % stricter internal design margin band (10-50 % shifted one band tighter)
MCRPS_PF = {10: 0.92, 20: 0.96, 50: 0.98, 100: 0.99}
ETA50_PRODUCTION_TARGET = (96.85, 97.05)                                 # % production-margin window @ 230 V

# Load-management thresholds (identical to the firmware ModeManager contract, #18)
PFC_SHED_ENTER, PFC_SHED_EXIT = 0.22, 0.27     # 1-phase below 22 %, 2-phase above 27 % (25 % centre)
SR_SHED_ENTER, SR_SHED_EXIT = 0.12, 0.15       # SR gate-drive shedding + LLC hybrid burst below 12 %


def pfc_phases(x):
    """Steady-state phase count at load fraction x (ramp-up hysteresis branch irrelevant at test points)."""
    return 1 if x < 0.25 else 2


def llc_burst(x):
    return x < SR_SHED_ENTER


# =============================================================================
# 1. Component parameters (datasheet-class values; production-corner where noted)
# =============================================================================
T_REF = 25.0
CU_ALPHA = 0.00393


def r_cu(r20, t):
    return r20 * (1.0 + CU_ALPHA * (t - 20.0)) * K["r_cu"]


# -----------------------------------------------------------------------------
# Process / production corners.  "typ" = datasheet typical values below.
# "wc"  = production worst-case corner used as the CERTIFICATION BASIS:
#         R_DS(on) max/typ (ISC022N10NM6 2.24/1.8 = 1.24), core-loss lot spread +30 %,
#         Q_g max/typ 1.25, electrolytic end-of-life ESR = 2x initial, E_sw +15 %, +10 C inlet.
# -----------------------------------------------------------------------------
CORNERS = {
    "typ": {"r_semi": 1.00, "r_cu": 1.00, "core": 1.00, "esw": 1.00, "qg": 1.00, "esr": 1.00,
            "fan": 1.00, "house": 1.00, "dT": 0.0},
    "wc": {"r_semi": 1.24, "r_cu": 1.08, "core": 1.30, "esw": 1.15, "qg": 1.25, "esr": 2.00,
           "fan": 1.10, "house": 1.15, "dT": 10.0},
}
K = dict(CORNERS["wc"])


def set_corner(name):
    K.clear()
    K.update(CORNERS[name])


def tj(base, rise_full, x):
    """Simple thermal model: junction/hot-spot temperature rises linearly with load fraction
    (fan curve keeps the heatsink-to-air rise roughly proportional to dissipated power),
    plus the corner inlet-temperature offset."""
    return base + rise_full * x + K["dT"]


P = {
    # ---------------- Stage 1 : input + EMI ----------------
    "S1": {
        "fuse": {"pn": "Littelfuse 505-series class 6.3x32 mm ceramic, 40 A / 500 VAC (UL 248-14)",
                 "R_cold_mohm": 1.8, "tc_per_C": 0.0040},
        "relay": {"pn": "Panasonic LF-G ALFG2PF12 class (33 A, 12 V coil) x2 parallel (NTC bypass)",
                  "n_parallel": 2, "R_contact_mohm": 3.0, "P_coil_hold_W": 0.17},
        "connector_pcb": {"R_inlet_roundtrip_mohm": 1.2, "R_pcb_LN_mohm": 1.6},
        "cm_choke": {"pn": "VAC VITROPERM 500F nanocrystalline toroid (T60006-L20xx-W4xx) / Proterial FINEMET FT-3KM",
                     "n_stages": 2, "DCR_per_winding_mohm_20C": 2.4, "P_core_W": 0.05},
        "dm_choke": {"pn": "Magnetics High Flux 60u toroid DM choke, split L/N",
                     "n_stages": 2, "L_stage_uH_3LFC": 35.0, "L_stage_uH_2L_ref": 70.0,
                     "DCR_per_piece_mohm_20C_2L_ref": 1.8, "P_core_W_per_piece": 0.02},
        "xcap": {"pn": "TDK/EPCOS B32923C3684 class (0.68 uF X2 305 VAC MKP) x2; C_d2 = 1.8 uF X2 MKP + R_d2 = 5.6 Ohm 3 W (2x 11 Ohm 2512 parallel)",
                 "C_X1_uF": 0.68, "C_X2_uF": 0.68, "C_d1_uF": 0.0, "C_d2_uF": 1.8,
                 "R_d1_ohm": 0.0, "R_d2_ohm": 5.6, "ESR_mohm": 15.0},
        "xcap_discharge": {"pn": "Power Integrations CAPZero-2 CAP200DG", "P_W": 0.003},
        "input_metering": {"pn": "TI TMCS1133 Hall (0.67 mOhm) in AC line for PMBus P_in metering (+-1 %)", "R_mohm": 0.67},
        "residual_reactive_after_virtual_Cx_fraction": 0.15,    # ATE-trimmed virtual-Cx residual
    },
    # ---------------- Stage 2 : 3LFC TP PFC ----------------
    "S2": {
        "f_sw_Hz": 70e3,
        "fast_switch": {"pn": "Infineon CoolSiC 400 V G2 IMT40R011M2H (TOLL, 11 mOhm typ)",
                        "alt": "TI LMG3522R030 (650 V GaN, integrated driver)",
                        "R25_mohm": 11.0,                 # typ; corner multiplier applied separately
                        "tc_lin_per_C": 0.0028,           # CoolSiC G2 flat R(T)
                        "Eoss_200V_uJ": 4.6, "Qoss_200V_nC": 55.0,   # hard turn-on capacitive loss = Qoss*V (own Eoss + complementary Q*V-E)
                        "Eon_lin_uJ_per_A": 0.35, "Eon_quad_uJ_per_A2": 0.006,
                        "Eoff_lin_uJ_per_A": 0.07,
                        "Qg_nC": 60.0, "Vgs_swing_V": 18.0, "t_dead_ns": 50.0},
        "slow_leg": {"pn": "Infineon CoolMOS S7 IPQC60R010S7 (600 V, 10 mOhm max, QDPAK TSC)",
                     "n_parallel": 2, "R25_mohm": 8.5, "temp_exp": 2.4,
                     "Qg_nC": 318.0, "Vgs_V": 12.0},
        "driver": {"pn": "Infineon EiceDRIVER 1EDB8275F (isolated, 1-ch) / TI UCC21330",
                   "P_quiescent_W_per_ch": 0.05, "eta_iso_bias": 0.80},
        "inductor": {"pn": "Magnetics Kool Mu 60u toroid 0077083A7 (OD 46.7 mm, A_L 81 nH/T^2 +-8 %, binned), 38 T Litz",
                     "AL_nH": 83.1, "N": 38, "Ae_m2": 1.99e-4, "le_m": 0.1074, "Ve_cm3": 21.3,
                     "H50_Oe": 102.4, "roll_exp": 1.24,          # fitted: L0=120 uH, -24 % @8.9 A, -42 % @17.9 A (02 bench L(i))
                     "steinmetz_k": 120.5, "steinmetz_alpha": 1.46, "steinmetz_beta": 2.0,  # mW/cm3, f[kHz], B[T]
                     "core_tolerance": 1.10,
                     "k_dc_bias_loss": 1.0,     # powder-core loss rises under DC bias: x(1 + k*(1 - L/L0))
                     "Rdc20_mohm": 21.0, "Rac_over_Rdc_140k": 1.30},
        "cfly": {"pn": "TDK CeraLink LP B58031U5105M062 (1 uF/500 V) x10 per phase (C_eff ~10 uF @200 V); "
                       "alt Murata KC3/U2J 630 V MLCC array or TDK B32674 film",
                 "C_uF": 10.0, "ESR_array_mohm": 1.2,
                 "precharge": "2x 1 MOhm balancing/pre-charge network per phase + PWM-blocking interlock abs(Vcfly - Vbus/2) < 10 V",
                 "R_balance_total_Mohm": 2.0},
        "bus_cap": {"pn": "450 V 560 uF snap-in x3 (Nippon Chemi-Con KMR / Rubycon USR class) + 6x 20 uF/450 V film (TDK B32776 class)",
                    "C_uF": 1800.0, "tan_delta_2f": 0.08, "ESR_hf_mohm": 6.0},
        "pcb": {"R_phase_loop_mohm": 1.0, "R_bus_plane_mohm": 0.5},
        "sense": {"pn": "TI TMCS1133 Hall (0.67 mOhm primary) per phase; AMC1306M25 bus/Cfly sigma-delta",
                  "R_hall_mohm": 0.67, "R_div_total_Mohm": 4.0},
        "interleave_hf_cancel": 0.35,
    },
    # ---------------- Stage 3 : active hold-up buffer ----------------
    "S3": {
        "pn_caps": "Nichicon/Rubycon 450 V 560 uF snap-in x2 (C_buf = 1.12 mF)",
        "pn_switch": "Infineon CoolMOS 600 V CFD7 + CoolSiC 650 V diode aux boost (normally off)",
        "C_buf_uF": 1120.0, "V_max": 380.0, "V_min": 100.0, "eta_buf": 0.97,
        "t_hold_s": 0.012, "cap_tolerance": -0.10,
        "V_bus_holdup_min": 370.0,              # main bus may sag to 370 V before buffer engages fully
        "I_leak_mA_per_cap": 0.12, "n_caps": 2,
        "eta_trickle_charger": 0.70, "P_charger_quiescent_W": 0.25,
        "R_sense_divider_Mohm": 8.0, "P_boost_ctrl_standby_W": 0.15,
    },
    # ---------------- Stage 4 : LLC + SR ----------------
    "S4": {
        "f_r_Hz": 350e3, "Ln": 10.0, "Q_full_per_phase": 0.25, "n_phases": 2,
        "Np_per_element": 11, "Ns_per_element": 3, "elements_per_phase": 2,
        "primary": {"pn": "Infineon CoolGaN 650 V G5 IGLT65R025D2 (TOLT, 30 mOhm max) - full bridge x2 phases",
                    "alt": "TI LMG3522R030 / LMG3526R030",
                    "R25_mohm": 27.5, "temp_exp": 2.2, "Qoss_400V_nC": 82.0, "Eoss_400V_uJ": 17.0,
                    "Qg_nC": 11.0, "Vg_swing_V": 9.0, "k_off_uJ_per_A2": 0.035, "t_dead_ns": 40.0,
                    # soft-switching C_oss hysteresis loss (Zulauf/Rivas et al., IEEE TPEL 2018: 600 V GaN, ~5-10 % of E_oss)
                    "Eoss_hys_uJ": 1.5},
        "gan_driver": {"pn": "Infineon EiceDRIVER 1EDF5673K (CoolGaN isolated driver)",
                       "P_quiescent_W_per_ch": 0.06, "eta_iso_bias": 0.80},
        "transformer": {"pn": "Custom matrix planar, 2 elements/phase on shared 4-leg core, Ferroxcube 3F46 / TDK PC200",
                        "Ae_m2": 220e-6, "Ve_cm3_per_element": 9.5,
                        "Pv_ref_kW_m3": 90.0, "B_ref_T": 0.050, "f_ref_Hz": 350e3,
                        "alpha": 1.8, "beta": 2.5,
                        "R_pri_ac_mohm_per_element": 52.0, "R_sec_ac_mohm_per_element": 1.40,
                        "R_sec_pcb_mohm_per_element": 0.20, "R_pri_pcb_mohm_per_phase": 10.0},
        "Lr": {"pn": "Discrete planar E32/6/20 3F46, gapped", "Ve_cm3": 5.38, "B_full_T": 0.060,
               "R_ac_mohm": 16.0},
        "Cr": {"pn": "Murata KCM/GRM C0G 630 V MLCC array", "ESR_mohm": 4.0},
        "sr": {"pn": "Infineon OptiMOS 6 ISC022N10NM6 (100 V, 1.8 mOhm typ / 2.24 max, SuperSO8)",
               "alt": "TI CSD19536KTT (100 V)",
               "n_per_element": 4, "R25_mohm": 1.8, "temp_exp": 2.1,
               "Qg_nC": 73.0, "V_drv": 10.0, "Vf_body_V": 0.80,
               "t_bd_ns": 8.0,                    # adaptive V_DS turn-off: body-diode window per edge (<10 ns)
               "Qrr_ds_nC": 60.0, "Qrr_IF_A": 50.0, "Qrr_didt_A_per_us": 1000.0},
        "sr_driver": {"pn": "Infineon 2EDN7524F dual low-side driver", "P_quiescent_W_per_element": 0.012,
                      "eta_bias": 0.85},
        "out_cap": {"ESR_eq_mohm": 0.5, "interleave_cancel": 0.30},
        "burst": {"P_on_W_phaseA": 1400.0, "f_burst_Hz": 3000.0, "tank_loss_fraction": 0.05},
        # legacy (no active buffer) wide-gain LLC for comparison: 280-400 V -> Ln ~3.5, Q 0.35
        "legacy": {"Ln": 3.5, "Q": 0.35},
    },
    # ---------------- Stage 5 : output ----------------
    "S5": {
        "oring": {"pn": "Infineon OptiMOS 5 IPT015N10N5 (100 V, 1.5 mOhm max, TOLL) x4 parallel + TI LM5050-1",
                  "n_parallel": 4, "R25_mohm": 1.2, "temp_exp": 2.1, "P_ctrl_W": 0.02},
        "R_busbar_mohm": 0.30, "R_connector_roundtrip_mohm": 0.40, "R_shunt_mohm": 0.10,
        "R_output_filter_mohm": 0.15,
    },
    # ---------------- Stage 6 : aux / housekeeping ----------------
    "S6": {
        "flyback": {"pn": "Power Integrations InnoSwitch3-EP PowiGaN INN3679C (QR, 750 V GaN) from 400 V bus",
                    "P_fixed_W": 0.25, "k_prop": 0.10},
        "mcu": {"pn": "Infineon PSoC Control C3 (PSC3M5) primary + secondary; alt TI TMS320F28P550 / F28P650",
                "P_W": 0.50},
        "isolators": {"pn": "TI ISO7741 x3 + AMC1306M25 x3 (alt Infineon ISOFACE / 2DIB)", "P_W": 0.27},
        "misc": {"pn": "PMBus/EEPROM/temp sensors/LED/fault logic", "P_W": 0.25},
        "bias_rails": {"pn": "secondary 5 V / 3.3 V buck + LDO rails for MCU/isolators", "P_W": 0.30},
        "fan": {"pn": "Delta GFC0412DS-class 40x40x56 dual-rotor 12 V", "P_floor_W": 0.60, "P_span_W": 17.4,
                "s_min": 0.25, "s_exp": 1.0},
        "sb12_rated_W": 36.0,
    },
}


# =============================================================================
# 2. Stage 1 -- EMI filter: damping design (frequency-domain, exact complex math)
# =============================================================================
def emi_filter_analysis():
    s1 = P["S1"]
    x = s1["xcap"]
    L1 = s1["dm_choke"]["L_stage_uH_3LFC"] * 1e-6
    L2 = L1
    C1, C2 = x["C_X1_uF"] * 1e-6, x["C_X2_uF"] * 1e-6
    Cd1, Cd2 = x["C_d1_uF"] * 1e-6, x["C_d2_uF"] * 1e-6
    Rd1, Rd2 = x["R_d1_ohm"], x["R_d2_ohm"]

    def zc(C, s):
        return 1.0 / (s * C)

    def z_damped(C, Cd, Rd, s):
        a = zc(C, s)
        if Cd <= 0:
            return a
        b = Rd + zc(Cd, s)
        return a * b / (a + b)

    def section_q(L, C, Cd, Rd):
        """Middlebrook/Erickson parallel R-C damped section: Q_eff = max|Z_out| / R0."""
        R0 = math.sqrt(L / C)
        zmax, fpk = 0.0, 0.0
        n = 6000
        for k in range(n):
            f = 10 ** (3.0 + 3.0 * k / (n - 1))
            s = 2j * math.pi * f
            zl = s * L
            zcd = z_damped(C, Cd, Rd, s)
            zo = zl * zcd / (zl + zcd)
            if abs(zo) > zmax:
                zmax, fpk = abs(zo), f
        nratio = Cd / C
        if nratio <= 0:
            return {"R0_ohm": R0, "f_res_undamped_Hz": 1 / (2 * math.pi * math.sqrt(L * C)),
                    "damping": "none (grid-side section; damped through coupling with section 2)"}
        r_opt = R0 * math.sqrt((2 + nratio) * (4 + 3 * nratio) / (2 * nratio ** 2 * (4 + nratio)))
        q_opt = math.sqrt(2 * (2 + nratio)) / nratio
        return {"R0_ohm": R0, "f_res_undamped_Hz": 1 / (2 * math.pi * math.sqrt(L * C)),
                "f_res_with_Cd_Hz": 1 / (2 * math.pi * math.sqrt(L * (C + Cd))),
                "n_Cd_over_C": nratio, "Rd_opt_ohm": r_opt, "Rd_used_ohm": Rd,
                "Q_opt_theory": q_opt, "Q_numeric": zmax / R0, "f_peak_Hz": fpk}

    sec1 = section_q(L1, C1, Cd1, Rd1)
    sec2 = section_q(L2, C2, Cd2, Rd2)

    # coupled 2-stage network: grid(short) -L1- node1(C1||Rd1Cd1) -L2- node2(C2||Rd2Cd2) - PFC
    zmax, fz, hmax, fh = 0.0, 0.0, 0.0, 0.0
    att280 = None
    n = 6000
    for k in range(n):
        f = 10 ** (3.0 + 3.0 * k / (n - 1))
        s = 2j * math.pi * f
        zn1 = z_damped(C1, Cd1, Rd1, s)
        zn2 = z_damped(C2, Cd2, Rd2, s)
        zl1, zl2 = s * L1, s * L2
        z_left1 = zl1 * zn1 / (zl1 + zn1)
        zb = zl2 + z_left1
        zout = zb * zn2 / (zb + zn2)
        # voltage transfer grid -> PFC terminals (PFC open)
        zb2 = zl2 + zn2
        zn1p = zn1 * zb2 / (zn1 + zb2)
        h = (zn1p / (zl1 + zn1p)) * (zn2 / zb2)
        if abs(zout) > zmax:
            zmax, fz = abs(zout), f
        if abs(h) > hmax:
            hmax, fh = abs(h), f
    # DM current attenuation PFC-ripple -> grid at 280 kHz (2nd effective harmonic after interleave)
    f = 280e3
    s = 2j * math.pi * f
    zn1 = z_damped(C1, Cd1, Rd1, s)
    zn2 = z_damped(C2, Cd2, Rd2, s)
    zl1, zl2 = s * L1, s * L2
    z_left1 = zl1 * zn1 / (zl1 + zn1)
    i_l2 = zn2 / (zn2 + zl2 + z_left1)          # fraction of injected current into L2
    i_grid = i_l2 * zn1 / (zn1 + zl1)
    att280 = -20 * math.log10(abs(i_grid))
    return {
        "C_X1_uF": x["C_X1_uF"], "C_X2_uF": x["C_X2_uF"], "C_d1_uF": x["C_d1_uF"], "C_d2_uF": x["C_d2_uF"],
        "C_X1_plus_C_X2_uF": x["C_X1_uF"] + x["C_X2_uF"],
        "C_total_incl_Cd_uF": x["C_X1_uF"] + x["C_X2_uF"] + x["C_d1_uF"] + x["C_d2_uF"],
        "L_DM_stage_uH": L1 * 1e6,
        "section1": sec1, "section2": sec2,
        "coupled_Zout_peak_ohm": zmax, "coupled_Zout_peak_Hz": fz,
        "coupled_Zout_peak_over_R0_sec2": zmax / sec2["R0_ohm"],
        "coupled_Hv_peak": hmax, "coupled_Hv_peak_Hz": fh,
        "DM_current_attenuation_280kHz_dB": att280,
    }


# =============================================================================
# 3. Stage loss models
# =============================================================================
def stage1_losses(I_ac, V_ac, f_line, x, i_hf_rms, f_hf=280e3):
    s1 = P["S1"]
    T = tj(45.0, 35.0, x)           # EMI-board hot-spot
    fuse = I_ac ** 2 * s1["fuse"]["R_cold_mohm"] * 1e-3 * (1 + s1["fuse"]["tc_per_C"] * (T - 25.0)) * K["r_cu"]
    r_rel = s1["relay"]["R_contact_mohm"] * 1e-3 / s1["relay"]["n_parallel"] * K["r_cu"]
    relay_contact = I_ac ** 2 * r_rel
    relay_coil = s1["relay"]["n_parallel"] * s1["relay"]["P_coil_hold_W"]
    cp = s1["connector_pcb"]
    conn_pcb = I_ac ** 2 * r_cu((cp["R_inlet_roundtrip_mohm"] + cp["R_pcb_LN_mohm"]) * 1e-3, T)
    cm = s1["cm_choke"]
    cm_cu = I_ac ** 2 * r_cu(2 * cm["DCR_per_winding_mohm_20C"] * 1e-3, T) * cm["n_stages"]
    cm_core = cm["P_core_W"] * cm["n_stages"] * K["core"]
    dm = s1["dm_choke"]
    # 3LFC: -75 % volt-second -> L halved for equal 2-stage attenuation -> N/sqrt(2) -> DCR x0.5
    dcr_ratio = dm["L_stage_uH_3LFC"] / dm["L_stage_uH_2L_ref"]
    dcr_piece = dm["DCR_per_piece_mohm_20C_2L_ref"] * dcr_ratio * 1e-3
    dm_cu = I_ac ** 2 * r_cu(2 * dcr_piece, T) * dm["n_stages"]
    dm_core = dm["P_core_W_per_piece"] * 2 * dm["n_stages"] * K["core"]
    dm_cu_2L_ref = I_ac ** 2 * r_cu(2 * dm["DCR_per_piece_mohm_20C_2L_ref"] * 1e-3, T) * dm["n_stages"]
    xc = s1["xcap"]
    w = 2 * math.pi * f_line
    # Rd-Cd branches at line frequency (exact complex divider; nodes ~ V_ac)
    rd_lf = 0.0
    for Cd, Rd in ((xc["C_d1_uF"], xc["R_d1_ohm"]), (xc["C_d2_uF"], xc["R_d2_ohm"])):
        if Cd <= 0:
            continue
        z = Rd + 1 / (1j * w * Cd * 1e-6)
        rd_lf += abs(V_ac / z) ** 2 * Rd
    # HF ripple share into Rd2 at the dominant input-ripple frequency (140 kHz 1-ph / 280 kHz 2-ph interleaved)
    s = 2j * math.pi * f_hf
    zc2 = 1 / (s * xc["C_X2_uF"] * 1e-6)
    zd2 = xc["R_d2_ohm"] + 1 / (s * xc["C_d2_uF"] * 1e-6)
    frac_rd = abs(zc2 / (zc2 + zd2))
    rd_hf = (i_hf_rms * frac_rd) ** 2 * xc["R_d2_ohm"]
    i_cx = V_ac * w * (xc["C_X1_uF"] + xc["C_X2_uF"]) * 1e-6
    xcap_esr = i_cx ** 2 * xc["ESR_mohm"] * 1e-3 * K["esr"]
    disch = s1["xcap_discharge"]["P_W"]
    meter = I_ac ** 2 * s1["input_metering"]["R_mohm"] * 1e-3
    comp = {
        "fuse": fuse, "relay_contacts": relay_contact, "relay_coils_hold": relay_coil,
        "connector_pcb": conn_pcb, "cm_chokes_copper": cm_cu, "cm_chokes_core": cm_core,
        "dm_chokes_copper": dm_cu, "dm_chokes_core": dm_core,
        "RdCd_damping_LF": rd_lf, "RdCd_damping_HF": rd_hf, "xcap_esr": xcap_esr,
        "xcap_discharge_ic": disch, "input_power_metering_hall": meter,
    }
    info = {"dm_copper_saving_vs_2L_W": dm_cu_2L_ref - dm_cu, "T_hotspot_C": T}
    return comp, info


def L_of_i(i_abs):
    ind = P["S2"]["inductor"]
    L0 = ind["AL_nH"] * 1e-9 * ind["N"] ** 2
    H = 0.4 * math.pi * ind["N"] * i_abs / (ind["le_m"] * 100.0)      # Oe
    return L0 / (1.0 + (H / ind["H50_Oe"]) ** ind["roll_exp"])


def pfc_phase_integrate(I_ph_pk, V_pk, x):
    """Numerically integrate one PFC phase over a half line cycle.
    Returns averaged quantities for loss calculation."""
    s2 = P["S2"]
    fs = s2["f_sw_Hz"]
    feff = 2 * fs
    sw = s2["fast_switch"]
    ind = s2["inductor"]
    vb2 = V_BUS / 2.0
    I_crit = 2 * sw["Qoss_200V_nC"] * 1e-9 / (sw["t_dead_ns"] * 1e-9)
    N = 1440
    acc = {"i2": 0.0, "rip2": 0.0, "lf2": 0.0, "Esw": 0.0, "core": 0.0, "cfly2": 0.0,
           "dI_max": 0.0, "dVcfly_max": 0.0, "zvs_frac": 0.0, "L_min_uH": 1e9}
    for k in range(N):
        th = math.pi * (k + 0.5) / N
        v = V_pk * math.sin(th)
        i = I_ph_pk * math.sin(th)
        L = L_of_i(abs(i))
        if v < vb2:
            m = v / vb2
            frac_cf = m
        else:
            m = (v - vb2) / vb2
            frac_cf = 1.0 - m
        m = min(max(m, 0.0), 1.0)
        dI = vb2 * m * (1 - m) / (feff * L)
        iv = i - dI / 2
        ip = i + dI / 2
        # hard / partial / full ZVS turn-on
        e_cap = sw["Qoss_200V_nC"] * 1e-3 * vb2          # uJ: Qoss*V (own Eoss + complementary Q*V - Eoss)
        if iv >= 0:
            eon = e_cap + sw["Eon_lin_uJ_per_A"] * iv + sw["Eon_quad_uJ_per_A2"] * iv ** 2
        elif -iv < I_crit:
            eon = e_cap * (1 - (iv / I_crit) ** 2)
        else:
            eon = 0.0
            acc["zvs_frac"] += 1.0 / N
        eoff = sw["Eoff_lin_uJ_per_A"] * max(ip, 0.0)
        acc["Esw"] += (eon + eoff) * K["esw"] / N
        acc["i2"] += (i * i + dI * dI / 12.0) / N
        acc["lf2"] += i * i / N
        acc["rip2"] += dI * dI / 12.0 / N
        acc["cfly2"] += (i * i + dI * dI / 12.0) * frac_cf / N
        Bpk = L * dI / (2 * ind["N"] * ind["Ae_m2"])
        bias_f = 1.0 + ind["k_dc_bias_loss"] * (1.0 - L / L_of_i(0.0))
        acc["core"] += K["core"] * bias_f * ind["steinmetz_k"] * Bpk ** ind["steinmetz_beta"] * (feff / 1e3) ** ind["steinmetz_alpha"] / N
        acc["dI_max"] = max(acc["dI_max"], dI)
        acc["L_min_uH"] = min(acc["L_min_uH"], L * 1e6)
        dvc = abs(i) * (m if v < vb2 else (1 - m)) / (feff * s2["cfly"]["C_uF"] * 1e-6)
        acc["dVcfly_max"] = max(acc["dVcfly_max"], dvc)
    acc["I_crit_ZVS_A"] = I_crit
    return acc


def stage2_losses(P_pfc_in, I_ac, V_ac, f_line, x):
    s2 = P["S2"]
    nph = pfc_phases(x)
    V_pk = math.sqrt(2) * V_ac
    I_pk = math.sqrt(2) * I_ac
    I_ph_pk = I_pk / nph
    acc = pfc_phase_integrate(I_ph_pk, V_pk, x)
    sw = s2["fast_switch"]
    T_sic = tj(55.0, 55.0, x)
    R_sic = sw["R25_mohm"] * 1e-3 * (1 + sw["tc_lin_per_C"] * (T_sic - T_REF)) * K["r_semi"]
    cond_fast = nph * 2 * acc["i2"] * R_sic                       # 2 devices always in path
    sw_loss = nph * (2 * s2["f_sw_Hz"]) * acc["Esw"] * 1e-6       # one commutation pair per f_eff period
    sl = s2["slow_leg"]
    T_sl = tj(50.0, 45.0, x)
    R_sl = sl["R25_mohm"] * 1e-3 * ((T_sl + 273.15) / 298.15) ** sl["temp_exp"] / sl["n_parallel"] * K["r_semi"]
    cond_slow = I_ac ** 2 * R_sl
    ind = s2["inductor"]
    T_w = tj(60.0, 50.0, x)
    cu_lf = nph * acc["lf2"] * r_cu(ind["Rdc20_mohm"] * 1e-3, T_w)
    cu_hf = nph * acc["rip2"] * r_cu(ind["Rdc20_mohm"] * 1e-3, T_w) * ind["Rac_over_Rdc_140k"]
    core = nph * acc["core"] * ind["Ve_cm3"] * 1e-3 * ind["core_tolerance"]
    cfly = nph * acc["cfly2"] * s2["cfly"]["ESR_array_mohm"] * 1e-3 * K["esr"]
    cfly_bal = nph * (V_BUS / 2) ** 2 / (s2["cfly"]["R_balance_total_Mohm"] * 1e6)
    # DC-link: 2f ripple current + HF current
    P_bus = P_pfc_in   # (~) power into bus for ripple-current calc
    I_dc = P_bus / V_BUS
    I_2f = I_dc / math.sqrt(2)
    bc = s2["bus_cap"]
    esr_2f = bc["tan_delta_2f"] / (2 * math.pi * 2 * f_line * bc["C_uF"] * 1e-6)
    hf_factor = max(16 * V_BUS / (3 * math.pi * V_pk) - 1.0, 0.0)
    canc = s2["interleave_hf_cancel"] if nph == 2 else 1.0
    I_hf2 = I_dc ** 2 * hf_factor * canc + 0.2337 * I_dc ** 2 * 0.30
    buscap = (I_2f ** 2 * esr_2f + I_hf2 * bc["ESR_hf_mohm"] * 1e-3) * K["esr"]
    pcb = nph * (I_ac / nph) ** 2 * r_cu(s2["pcb"]["R_phase_loop_mohm"] * 1e-3, T_w) \
        + I_ac ** 2 * r_cu(s2["pcb"]["R_bus_plane_mohm"] * 1e-3, T_w)
    sense = nph * (I_ac / nph) ** 2 * s2["sense"]["R_hall_mohm"] * 1e-3 \
        + V_BUS ** 2 / (s2["sense"]["R_div_total_Mohm"] * 1e6)
    drv = s2["driver"]
    n_fast = 4 * nph
    gate_fast = n_fast * (K["qg"] * sw["Qg_nC"] * 1e-9 * sw["Vgs_swing_V"] * s2["f_sw_Hz"] / drv["eta_iso_bias"]
                          + drv["P_quiescent_W_per_ch"])
    gate_slow = 2 * sl["n_parallel"] * K["qg"] * sl["Qg_nC"] * 1e-9 * sl["Vgs_V"] * f_line / drv["eta_iso_bias"] \
        + 2 * drv["P_quiescent_W_per_ch"]
    comp = {
        "fast_leg_conduction": cond_fast, "fast_leg_switching_Eon_Eoff_Eoss": sw_loss,
        "slow_leg_conduction": cond_slow,
        "inductor_core_steinmetz": core, "inductor_copper_LF": cu_lf, "inductor_copper_HF": cu_hf,
        "cfly_esr": cfly, "cfly_balance_precharge_network": cfly_bal,
        "dc_link_cap_esr": buscap, "pcb_traces": pcb, "current_voltage_sense": sense,
        "gate_drive_fast": gate_fast, "gate_drive_slow": gate_slow,
    }
    gate_total = gate_fast + gate_slow
    i_rip_rms_input = math.sqrt(acc["rip2"]) * (canc if nph == 2 else 1.0)
    info = {
        "phases_active": nph, "I_phase_pk_A": I_ph_pk, "L_min_uH": acc["L_min_uH"],
        "L0_uH": L_of_i(0.0) * 1e6, "dI_pp_max_A": acc["dI_max"],
        "dVcfly_pp_max_V": acc["dVcfly_max"], "ZVS_fraction_of_line_cycle": acc["zvs_frac"],
        "I_crit_ZVS_A": acc["I_crit_ZVS_A"], "Tj_SiC_C": T_sic, "Tj_S7_C": T_sl,
        "gate_drive_total_W": gate_total, "i_hf_rms_into_filter_A": i_rip_rms_input,
    }
    return comp, info


def stage3_buffer():
    b = P["S3"]
    C = b["C_buf_uF"] * 1e-6
    E_buf = 0.5 * C * (b["V_max"] ** 2 - b["V_min"] ** 2)
    E_buf_min_tol = E_buf * (1 + b["cap_tolerance"])
    E_req_contract = P_RATED * b["t_hold_s"] / b["eta_buf"]
    C_bus = P["S2"]["bus_cap"]["C_uF"] * 1e-6
    E_bus = 0.5 * C_bus * (V_BUS ** 2 - b["V_bus_holdup_min"] ** 2)
    leak = b["n_caps"] * b["I_leak_mA_per_cap"] * 1e-3 * b["V_max"] * K["house"]
    comp = {
        "cap_leakage_makeup": leak / b["eta_trickle_charger"],
        "trickle_charger_quiescent": b["P_charger_quiescent_W"] * K["house"],
        "buffer_voltage_sense": b["V_max"] ** 2 / (b["R_sense_divider_Mohm"] * 1e6),
        "aux_boost_controller_standby": b["P_boost_ctrl_standby_W"] * K["house"],
    }
    info = {
        "E_buffer_J": E_buf, "E_buffer_at_minus10pct_C_J": E_buf_min_tol,
        "E_required_contract_J": E_req_contract,
        "E_bus_cap_370_400V_J": E_bus,
        "C_buf_min_uF_contract": 2 * E_req_contract / (b["V_max"] ** 2 - b["V_min"] ** 2) * 1e6,
        "margin_pct": (E_buf / E_req_contract - 1) * 100,
        "standby_trickle_W": sum(comp.values()),
    }
    return comp, info


def llc_design():
    s4 = P["S4"]
    n = s4["elements_per_phase"] * s4["Np_per_element"] / s4["Ns_per_element"]   # 22:3 = 7.333
    Io_ph = I_OUT_RATED / s4["n_phases"]
    Rac = 8 * n ** 2 * V_OUT / (math.pi ** 2 * Io_ph)
    w = 2 * math.pi * s4["f_r_Hz"]
    Zr = s4["Q_full_per_phase"] * Rac
    Lr = Zr / w
    Cr = 1 / (w * Zr)
    Lm = s4["Ln"] * Lr
    Im_pk = V_BUS / (4 * Lm * s4["f_r_Hz"])
    pr = s4["primary"]
    t_zvs = 2 * pr["Qoss_400V_nC"] * 1e-9 / Im_pk
    leg = s4["legacy"]
    Zr_l = leg["Q"] * Rac
    Lr_l = Zr_l / w
    Lm_l = leg["Ln"] * Lr_l
    Im_pk_l = V_BUS / (4 * Lm_l * s4["f_r_Hz"])
    tr = s4["transformer"]
    V_el = V_BUS / s4["elements_per_phase"]
    Bpk = V_el / (4 * s4["Np_per_element"] * s4["f_r_Hz"] * tr["Ae_m2"])
    V_sec_ideal = V_el * s4["Ns_per_element"] / s4["Np_per_element"]
    return {"n_eff": n, "Rac_ohm": Rac, "Zr_ohm": Zr, "Lr_uH": Lr * 1e6, "Cr_nF": Cr * 1e9, "Lm_uH": Lm * 1e6,
            "Im_pk_A": Im_pk, "Im_rms_A": Im_pk / math.sqrt(3), "t_ZVS_ns": t_zvs * 1e9,
            "t_dead_ns": pr["t_dead_ns"], "ZVS_margin": pr["t_dead_ns"] * 1e-9 / t_zvs,
            "B_pk_T": Bpk, "V_sec_ideal_V": V_sec_ideal,
            "legacy_Lm_uH": Lm_l * 1e6, "legacy_Im_pk_A": Im_pk_l, "legacy_Im_rms_A": Im_pk_l / math.sqrt(3)}


def fha_gain(fn, Ln, Q):
    return 1.0 / math.sqrt((1 + (1 - 1 / fn ** 2) / Ln) ** 2 + (Q * (fn - 1 / fn)) ** 2)


def fn_for_gain(G, Ln, Q):
    """Below-resonance fn giving FHA gain G (>1).  Bisection on [0.55, 1]."""
    lo, hi = 0.55, 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if fha_gain(mid, Ln, Q) > G:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def llc_phase_losses(P_ph, x_temp, D=None):
    """Losses of ONE LLC phase delivering P_ph (W) to the 54 V node, continuous switching."""
    s4 = P["S4"]
    d = llc_design()
    n = d["n_eff"]
    Io = P_ph / V_OUT
    pr = s4["primary"]
    tr = s4["transformer"]
    sr = s4["sr"]
    f = s4["f_r_Hz"]
    T_g = tj(55.0, 50.0, x_temp)
    T_sr = tj(55.0, 50.0, x_temp)
    T_w = tj(60.0, 50.0, x_temp)
    I_load_res = math.pi / (2 * math.sqrt(2)) * Io / n
    I_pri = math.sqrt(I_load_res ** 2 + d["Im_rms_A"] ** 2)
    R_g = pr["R25_mohm"] * 1e-3 * ((T_g + 273.15) / 298.15) ** pr["temp_exp"] * K["r_semi"]
    gan_cond = 4 * (I_pri / math.sqrt(2)) ** 2 * R_g
    gan_off = 4 * f * pr["k_off_uJ_per_A2"] * 1e-6 * d["Im_pk_A"] ** 2 * K["esw"]
    gan_hys = 4 * f * pr["Eoss_hys_uJ"] * 1e-6 * K["esw"]
    gd = s4["gan_driver"]
    gan_gate = 4 * (K["qg"] * pr["Qg_nC"] * 1e-9 * pr["Vg_swing_V"] * f / gd["eta_iso_bias"] + gd["P_quiescent_W_per_ch"])
    ne = s4["elements_per_phase"]
    Pv = tr["Pv_ref_kW_m3"] * 1e3 * (f / tr["f_ref_Hz"]) ** tr["alpha"] * (d["B_pk_T"] / tr["B_ref_T"]) ** tr["beta"]
    xf_core = ne * Pv * tr["Ve_cm3_per_element"] * 1e-6 * K["core"]
    xf_pri = I_pri ** 2 * r_cu(ne * tr["R_pri_ac_mohm_per_element"] * 1e-3, T_w)
    pri_pcb = I_pri ** 2 * r_cu(tr["R_pri_pcb_mohm_per_phase"] * 1e-3, T_w)
    I_el_dc = Io / ne
    I_sec_rms = math.pi / (2 * math.sqrt(2)) * I_el_dc
    xf_sec = ne * I_sec_rms ** 2 * r_cu((tr["R_sec_ac_mohm_per_element"] + tr["R_sec_pcb_mohm_per_element"]) * 1e-3, T_w)
    lr = s4["Lr"]
    I_res_pk = math.sqrt(2) * I_pri
    I_res_pk_full = math.sqrt(2) * math.sqrt((math.pi / (2 * math.sqrt(2)) * (I_OUT_RATED / 2) / n) ** 2 + d["Im_rms_A"] ** 2)
    B_lr = lr["B_full_T"] * I_res_pk / I_res_pk_full
    Pv_lr = tr["Pv_ref_kW_m3"] * 1e3 * (B_lr / tr["B_ref_T"]) ** tr["beta"]
    lr_core = Pv_lr * lr["Ve_cm3"] * 1e-6 * K["core"]
    lr_cu = I_pri ** 2 * r_cu(lr["R_ac_mohm"] * 1e-3, T_w)
    cr = I_pri ** 2 * s4["Cr"]["ESR_mohm"] * 1e-3 * K["esr"]
    # SR (full-bridge rectifier: each device conducts one half-cycle; 2 in series per path)
    n_sr = ne * sr["n_per_element"]
    I_sr_rms = I_sec_rms / math.sqrt(2)
    R_sr = sr["R25_mohm"] * 1e-3 * ((T_sr + 273.15) / 298.15) ** sr["temp_exp"] * K["r_semi"]
    sr_cond = n_sr * I_sr_rms ** 2 * R_sr
    srd = s4["sr_driver"]
    sr_gate = n_sr * K["qg"] * sr["Qg_nC"] * 1e-9 * sr["V_drv"] * f / srd["eta_bias"] + ne * srd["P_quiescent_W_per_element"]
    # body-diode window (< 10 ns) near natural ZCS at f_sw = f_r
    I_pk_sec = math.pi / 2 * I_el_dc
    half_T = 0.5 / f
    I_edge = I_pk_sec * math.pi * sr["t_bd_ns"] * 1e-9 / half_T
    didt = I_pk_sec * math.pi / half_T * 1e-6        # A/us
    Qrr_eff = K["esw"] * sr["Qrr_ds_nC"] * 1e-9 * math.sqrt(I_edge / sr["Qrr_IF_A"]) * math.sqrt(didt / sr["Qrr_didt_A_per_us"])
    sr_body = n_sr * f * (2 * sr["Vf_body_V"] * 0.5 * I_edge * sr["t_bd_ns"] * 1e-9 + Qrr_eff * V_OUT)
    oc = s4["out_cap"]
    outcap = (0.483 * Io) ** 2 * oc["interleave_cancel"] * oc["ESR_eq_mohm"] * 1e-3 * K["esr"]
    comp = {
        "gan_primary_conduction": gan_cond, "gan_zvs_turnoff": gan_off, "gan_coss_hysteresis": gan_hys,
        "gan_gate_drive": gan_gate,
        "transformer_core": xf_core, "transformer_primary_cu": xf_pri, "transformer_secondary_cu_pcb": xf_sec,
        "primary_pcb_bus_switchnode": pri_pcb, "Lr_core": lr_core, "Lr_copper": lr_cu, "Cr_esr": cr,
        "sr_conduction": sr_cond, "sr_gate_drive": sr_gate, "sr_body_diode_deadtime_qrr": sr_body,
        "output_cap_esr": outcap,
    }
    gate = gan_gate + sr_gate
    info = {"I_pri_rms_A": I_pri, "I_sr_rms_A": I_sr_rms, "I_edge_A": I_edge, "Qrr_eff_nC": Qrr_eff * 1e9,
            "R_gan_hot_mohm": R_g * 1e3, "R_sr_hot_mohm": R_sr * 1e3, "gate_W": gate,
            "R_pri_path_ohm": 2 * R_g + (ne * tr["R_pri_ac_mohm_per_element"] + tr["R_pri_pcb_mohm_per_phase"]
                                         + lr["R_ac_mohm"]) * 1e-3}
    return comp, info


def llc_ripple_tracking(P_llc_in, f_line, x):
    """Extra magnetizing-current loss while tracking 2f bus ripple (FHA, below-resonance half;
    buck half is handled by full-bridge phase-shift at f_r with equal penalty assumed)."""
    s4 = P["S4"]
    d = llc_design()
    C_bus = P["S2"]["bus_cap"]["C_uF"] * 1e-6
    dV_pk = P_llc_in / (2 * 2 * math.pi * f_line * C_bus * V_BUS)
    delta = dV_pk / V_BUS
    Q_op = s4["Q_full_per_phase"] * max(x, 0.05)
    _, inf = llc_phase_losses(P_RATED / 2 * max(x, 0.05), x)
    Rpath = inf["R_pri_path_ohm"]
    N = 64
    extra = 0.0
    fn_min = 1.0
    for k in range(N):
        ph = math.pi * (k + 0.5) / N
        G = 1 + delta * abs(math.sin(ph))
        fn = fn_for_gain(G, s4["Ln"], Q_op) if G > 1.0 + 1e-9 else 1.0
        fn_min = min(fn_min, fn)
        extra += (d["Im_rms_A"] ** 2) * (1 / fn ** 2 - 1) / N
    loss = s4["n_phases"] * extra * Rpath      # both phases, symmetric buck half equal penalty already in average
    return loss, {"bus_ripple_pk_V": dV_pk, "bus_ripple_pct": delta * 100, "fn_min": fn_min,
                  "gain_capability_at_0p75fr_full_load": fha_gain(0.75, s4["Ln"], s4["Q_full_per_phase"])}


def stage4_losses(P_llc_out, f_line, x, P_llc_in_guess):
    s4 = P["S4"]
    burst = llc_burst(x)
    comp_total = {}
    if not burst:
        comp, inf = llc_phase_losses(P_llc_out / 2, x)
        for k, v in comp.items():
            comp_total[k] = 2 * v
        gate = 2 * inf["gate_W"]
        rt, rinfo = llc_ripple_tracking(P_llc_in_guess, f_line, x)
        comp_total["bus_ripple_tracking"] = rt
        comp_total["burst_transitions"] = 0.0
        comp_total["phaseB_idle_quiescent"] = 0.0
        mode = "2-phase continuous, f_sw = f_r"
        D = 1.0
    else:
        b = s4["burst"]
        D = P_llc_out / b["P_on_W_phaseA"]
        x_on = b["P_on_W_phaseA"] / P_RATED
        comp, inf = llc_phase_losses(b["P_on_W_phaseA"], x_on)
        # quiescent parts of drivers stay on in burst-off
        q_gan = 4 * s4["gan_driver"]["P_quiescent_W_per_ch"]
        q_sr = s4["elements_per_phase"] * s4["sr_driver"]["P_quiescent_W_per_element"]
        for k, v in comp.items():
            comp_total[k] = D * v
        comp_total["gan_gate_drive"] += (1 - D) * q_gan
        comp_total["sr_gate_drive"] += (1 - D) * q_sr
        gate = comp_total["gan_gate_drive"] + comp_total["sr_gate_drive"]
        pr = s4["primary"]
        d = llc_design()
        E_tank = 0.5 * d["Cr_nF"] * 1e-9 * (V_BUS / 2) ** 2 + 0.5 * d["Lm_uH"] * 1e-6 * d["Im_pk_A"] ** 2
        E_tr = 2 * pr["Eoss_400V_uJ"] * 1e-6 + b["tank_loss_fraction"] * E_tank
        comp_total["burst_transitions"] = b["f_burst_Hz"] * E_tr
        comp_total["bus_ripple_tracking"] = 0.0
        comp_total["phaseB_idle_quiescent"] = 0.0     # phase B drivers + SR bias fully gated off (SR gate-drive shedding)
        rinfo = {"bus_ripple_pk_V": P_llc_in_guess / (2 * 2 * math.pi * f_line * P["S2"]["bus_cap"]["C_uF"] * 1e-6 * V_BUS)}
        mode = "SR gate-drive shedding (phase B off) + phase-A hybrid burst"
    info = {"mode": mode, "burst_duty": D, "gate_drive_total_W": gate, "phase_info": inf, "ripple": rinfo}
    return comp_total, info


def stage5_losses(P_out, x):
    s5 = P["S5"]
    I = P_out / V_OUT
    o = s5["oring"]
    T = tj(50.0, 45.0, x)
    R_or = o["R25_mohm"] * 1e-3 * ((T + 273.15) / 298.15) ** o["temp_exp"] / o["n_parallel"] * K["r_semi"]
    comp = {
        "oring_mosfets": I ** 2 * R_or,
        "oring_controller": o["P_ctrl_W"],
        "busbar": I ** 2 * r_cu(s5["R_busbar_mohm"] * 1e-3, T),
        "output_connector": I ** 2 * r_cu(s5["R_connector_roundtrip_mohm"] * 1e-3, T),
        "current_shunt": I ** 2 * s5["R_shunt_mohm"] * 1e-3,
        "output_filter": I ** 2 * r_cu(s5["R_output_filter_mohm"] * 1e-3, T),
    }
    return comp, {"I_out_A": I, "V_drop_V": I * (R_or + (s5["R_busbar_mohm"] + s5["R_connector_roundtrip_mohm"] + s5["R_shunt_mohm"] + s5["R_output_filter_mohm"]) * 1e-3)}


def fan_power(x):
    fn = P["S6"]["fan"]
    s = fn["s_min"] + (1 - fn["s_min"]) * x ** fn["s_exp"]
    return (fn["P_floor_W"] + fn["P_span_W"] * s ** 3) * K["fan"], s


def flyback_loss(P_load):
    fb = P["S6"]["flyback"]
    return fb["P_fixed_W"] + fb["k_prop"] * P_load


def stage6_losses(x, P_gate_and_coils):
    s6 = P["S6"]
    fan, s = fan_power(x)
    kh = K["house"]
    house = (s6["mcu"]["P_W"] + s6["isolators"]["P_W"] + s6["misc"]["P_W"] + s6["bias_rails"]["P_W"]) * kh + fan
    aux_load = house + P_gate_and_coils
    fb = flyback_loss(aux_load)
    comp = {"dual_mcu": s6["mcu"]["P_W"] * kh, "isolators_sigma_delta": s6["isolators"]["P_W"] * kh,
            "pmbus_sensors_misc": s6["misc"]["P_W"] * kh, "secondary_bias_rails": s6["bias_rails"]["P_W"] * kh,
            "fan": fan, "aux_flyback_conversion": fb}
    return comp, {"fan_speed_frac": s, "aux_load_W": aux_load, "eta_flyback": aux_load / (aux_load + fb)}


# =============================================================================
# 4. PF / iTHD bookkeeping (input-current model for I_rms)
# =============================================================================
# iTHD ceilings used ONLY to convert P_in -> I_rms (conservative design allocations; the
# measured-bench verification of these values lives in 02_* / spice_bench).
# Values = "After" iTHD (H2..H40) from ruby_solution/spice_bench/bench_spice_results.json (230 VAC,
# flat-topped THDv 2.01 %); applied to 277 VAC as well.
ITHD_ALLOC = {5: 5.0099, 10: 2.8724, 20: 1.6264, 50: 0.9461, 100: 0.5917}


def input_pf(P_in, V_ac, f_line, load):
    s1 = P["S1"]
    xc = s1["xcap"]
    w = 2 * math.pi * f_line
    C_line = (xc["C_X1_uF"] + xc["C_X2_uF"] + xc["C_d1_uF"] + xc["C_d2_uF"]) * 1e-6
    Q_cx = V_ac ** 2 * w * C_line
    Q_res = Q_cx * s1["residual_reactive_after_virtual_Cx_fraction"]
    cos_phi1 = P_in / math.sqrt(P_in ** 2 + Q_res ** 2)
    thd = ITHD_ALLOC[load] / 100.0
    pf = cos_phi1 / math.sqrt(1 + thd ** 2)
    return pf, cos_phi1


# =============================================================================
# 5. Fixed-point power-flow solver (output -> input)
# =============================================================================
def solve_point(line, load):
    V_ac, f_line = line["V_ac"], line["f_line"]
    x = load / 100.0
    P_out = P_RATED * x
    s5c, s5i = stage5_losses(P_out, x)
    L5 = sum(s5c.values())
    P_llc_out = P_out + L5
    P_in = P_out * 1.04
    P_llc_in = P_llc_out * 1.02
    for it in range(200):
        s4c, s4i = stage4_losses(P_llc_out, f_line, x, P_llc_in)
        L4 = sum(s4c.values())
        P_llc_in_new = P_llc_out + L4
        s3c, s3i = stage3_buffer()
        L3 = sum(s3c.values())
        # PFC currents depend on P_in (via I_ac); first get gate power (independent of current)
        pf, cphi = input_pf(P_in, V_ac, f_line, load)
        I_ac = P_in / (V_ac * pf)
        # stage 2 (needs P_pfc_in; use current P_in estimate minus S1 estimate)
        s1c_prev, _ = stage1_losses(I_ac, V_ac, f_line, x, 0.0)
        P_pfc_in_est = P_in - (sum(s1c_prev.values()) - s1c_prev["relay_coils_hold"])
        s2c, s2i = stage2_losses(P_pfc_in_est, I_ac, V_ac, f_line, x)
        f_hf = 2 * P["S2"]["f_sw_Hz"] * (2 if s2i["phases_active"] == 2 else 1)
        s1c, s1i = stage1_losses(I_ac, V_ac, f_line, x, s2i["i_hf_rms_into_filter_A"], f_hf)
        P_gate_coils = s2i["gate_drive_total_W"] + s4i["gate_drive_total_W"] + s1c["relay_coils_hold"]
        s6c, s6i = stage6_losses(x, P_gate_coils)
        L6 = sum(s6c.values())
        L2 = sum(s2c.values())
        L1 = sum(s1c.values())
        P_in_new = P_out + L1 + L2 + L3 + L4 + L5 + L6
        conv = abs(P_in_new - P_in) + abs(P_llc_in_new - P_llc_in)
        P_in, P_llc_in = P_in_new, P_llc_in_new
        if conv < 1e-11:
            break
    stages = {
        "S1_input_EMI_relays": s1c, "S2_3LFC_TP_PFC": s2c, "S3_active_holdup_buffer": s3c,
        "S4_LLC_matrix_SR": s4c, "S5_output_ORing": s5c, "S6_aux_mcu_fan": s6c,
    }
    stage_tot = {k: sum(v.values()) for k, v in stages.items()}
    L_total = sum(stage_tot.values())
    P_in_final = P_out + L_total
    pf, cphi = input_pf(P_in_final, V_ac, f_line, load)
    eta = P_out / (P_out + L_total) * 100.0
    return {
        "load_pct": load, "P_out_W": P_out, "P_in_W": P_in_final, "I_ac_rms_A": P_in_final / (V_ac * pf),
        "efficiency_pct": eta, "ruby_eff_limit_pct": RUBY_EFF[load], "eff_margin_pct": eta - RUBY_EFF[load],
        "P_loss_total_W": L_total, "ruby_max_loss_W": P_out * (100.0 / RUBY_EFF[load] - 1.0),
        "PF": pf, "cos_phi1": cphi, "iTHD_alloc_pct": ITHD_ALLOC[load],
        "stage_loss_W": stage_tot, "stage_components_W": stages,
        "iterations": it + 1, "convergence_W": conv,
        "info": {"S1": s1i, "S2": s2i, "S3": s3i, "S4": s4i, "S5": s5i, "S6": s6i},
    }


# =============================================================================
# 6. Comparisons: legacy wide-gain LLC savings, 12.2 V delta
# =============================================================================
def legacy_llc_savings(x, f_line):
    """Circulating-loss penalty a legacy 280-400 V wide-gain LLC (Ln=3.5) would pay at the same point."""
    if llc_burst(x):
        D = (P_RATED * x) / P["S4"]["burst"]["P_on_W_phaseA"]
        nph, x_eval = 1, P["S4"]["burst"]["P_on_W_phaseA"] / P_RATED
    else:
        D, nph, x_eval = 1.0, 2, x
    d = llc_design()
    _, inf = llc_phase_losses(P_RATED * x_eval / 2 if nph == 2 else P["S4"]["burst"]["P_on_W_phaseA"], x_eval)
    pr = P["S4"]["primary"]
    f = P["S4"]["f_r_Hz"]
    dI2 = d["legacy_Im_rms_A"] ** 2 - d["Im_rms_A"] ** 2
    cond = dI2 * inf["R_pri_path_ohm"]
    toff = 4 * f * pr["k_off_uJ_per_A2"] * 1e-6 * (d["legacy_Im_pk_A"] ** 2 - d["Im_pk_A"] ** 2) * K["esw"]
    return D * nph * (cond + toff)


def delta_12v2(res54, x):
    """Secondary-side + output-path loss for a 12.2 V / 459 A variant (same primary/PFC), vs 54 V."""
    P_out = P_RATED * x
    I = P_out / 12.2
    f = P["S4"]["f_r_Hz"]
    ne_tot = 4
    T = tj(55.0, 50.0, x)
    kT = ((T + 273.15) / 298.15) ** 2.1
    # centre-tapped, 40 V OptiMOS 6 ~0.75 mOhm class, 6 parallel per position, 2 positions/element
    n_par, R25, Qg7, Vd = 6, 0.75e-3, 62e-9, 7.0
    I_el = I / ne_tot
    I_pos = math.pi / (2 * math.sqrt(2)) * I_el / math.sqrt(2)
    burst = llc_burst(x)
    D = (P_out / P["S4"]["burst"]["P_on_W_phaseA"]) if burst else 1.0
    n_dev = (ne_tot // (2 if burst else 1)) * 2 * n_par
    if burst:
        I_el = (P["S4"]["burst"]["P_on_W_phaseA"] / 12.2) / 2
        I_pos = math.pi / (2 * math.sqrt(2)) * I_el / math.sqrt(2)
    sr_c = n_dev * (I_pos / n_par) ** 2 * R25 * kT * D
    sr_g = n_dev * Qg7 * Vd * f / 0.85 * D
    sec_w = (n_dev // n_par) * I_pos ** 2 * r_cu(0.12e-3, T) * D
    out = I ** 2 * (0.6e-3 / 12 * kT + r_cu(0.16e-3, T))
    loss12 = sr_c + sr_g + sec_w + out
    c4 = res54["stage_components_W"]["S4_LLC_matrix_SR"]
    loss54 = c4["sr_conduction"] + c4["sr_gate_drive"] + c4["transformer_secondary_cu_pcb"] + \
        c4["output_cap_esr"] + c4["sr_body_diode_deadtime_qrr"] + res54["stage_loss_W"]["S5_output_ORing"]
    delta = loss12 - loss54
    L12 = res54["P_loss_total_W"] + delta
    return {"I_out_12V2_A": I, "secondary_plus_output_loss_12V2_W": loss12,
            "secondary_plus_output_loss_54V_W": loss54, "delta_loss_W": delta,
            "efficiency_12V2_pct": P_out / (P_out + L12) * 100.0,
            "efficiency_54V_pct": res54["efficiency_pct"]}


# =============================================================================
# 7. Main
# =============================================================================
def main():
    # nominal (datasheet-typical) corner -- reference only
    set_corner("typ")
    typ_summary = {}
    for line in LINES:
        typ_summary[line["name"]] = {}
        for load in LOAD_PCT:
            r = solve_point(line, load)
            typ_summary[line["name"]][str(load)] = {"eff_pct": r["efficiency_pct"], "loss_W": r["P_loss_total_W"],
                                                    "stages_W": r["stage_loss_W"]}
    # production worst-case corner -- CERTIFICATION BASIS (all tables/assertions)
    set_corner("wc")
    filt = emi_filter_analysis()
    llc = llc_design()
    _, buf = stage3_buffer()
    results = {}
    for line in LINES:
        pts = []
        for load in LOAD_PCT:
            r = solve_point(line, load)
            r["legacy_wide_gain_LLC_extra_loss_W"] = legacy_llc_savings(load / 100.0, line["f_line"])
            pts.append(r)
        results[line["name"]] = pts

    d12 = [delta_12v2(r, r["load_pct"] / 100.0) for r in results["230VAC_50Hz"]]
    for r, d in zip(results["230VAC_50Hz"], d12):
        d["load_pct"] = r["load_pct"]

    # ---------------------------------------------------------------- assertions
    checks = []

    def check(name, cond, detail=""):
        checks.append({"check": name, "pass": bool(cond), "detail": detail})
        assert cond, "ASSERTION FAILED: %s %s" % (name, detail)

    for ln, pts in results.items():
        for r in pts:
            L = r["load_pct"]
            comps_sum = sum(sum(v.values()) for v in r["stage_components_W"].values())
            check("%s %d%% eff >= Ruby %.1f%%" % (ln, L, RUBY_EFF[L]), r["efficiency_pct"] >= RUBY_EFF[L],
                  "eta=%.3f%%" % r["efficiency_pct"])
            check("%s %d%% sum(stage)==total (1e-6 W)" % (ln, L),
                  abs(sum(r["stage_loss_W"].values()) - r["P_loss_total_W"]) < 1e-6 and abs(comps_sum - r["P_loss_total_W"]) < 1e-6)
            check("%s %d%% P_in == P_out + losses" % (ln, L), abs(r["P_in_W"] - r["P_out_W"] - r["P_loss_total_W"]) < 1e-6)
            check("%s %d%% eta == Pout/(Pout+Ploss)" % (ln, L),
                  abs(r["efficiency_pct"] - 100 * r["P_out_W"] / (r["P_out_W"] + r["P_loss_total_W"])) < 1e-9)
            check("%s %d%% no negative loss" % (ln, L),
                  all(v >= 0 for st in r["stage_components_W"].values() for v in st.values()))
            check("%s %d%% fixed-point converged" % (ln, L), r["convergence_W"] < 1e-9)
            check("%s %d%% Ruby PF >= %.2f" % (ln, L, RUBY_PF[L]), r["PF"] >= RUBY_PF[L], "PF=%.4f" % r["PF"])
            if L in MCRPS_PF:
                check("%s %d%% M-CRPS PF > %.2f" % (ln, L, MCRPS_PF[L]), r["PF"] > MCRPS_PF[L])
            check("%s %d%% iTHD alloc within M-CRPS" % (ln, L), r["iTHD_alloc_pct"] < MCRPS_ITHD_LIMIT[L] or
                  (L == 5 and r["iTHD_alloc_pct"] <= MCRPS_ITHD_LIMIT[L]))
        eta50 = [r for r in pts if r["load_pct"] == 50][0]["efficiency_pct"]
        check("%s 50%% eta >= production floor %.2f%%" % (ln, ETA50_PRODUCTION_TARGET[0]),
              eta50 >= ETA50_PRODUCTION_TARGET[0], "eta50=%.3f%%" % eta50)
    eta50_230 = [r for r in results["230VAC_50Hz"] if r["load_pct"] == 50][0]["efficiency_pct"]
    check("230V 50%% eta inside production window %.2f-%.2f%%" % ETA50_PRODUCTION_TARGET,
          ETA50_PRODUCTION_TARGET[0] <= eta50_230 <= ETA50_PRODUCTION_TARGET[1], "eta50=%.3f%%" % eta50_230)
    check("C_X1 + C_X2 <= 1.5 uF", filt["C_X1_plus_C_X2_uF"] <= 1.5)
    check("EMI PFC-side section (L_DM2, C_X2 || R_d2-C_d2) damping Q < 1.2", filt["section2"]["Q_numeric"] < 1.2,
          "%.3f" % filt["section2"]["Q_numeric"])
    check("Hold-up 0.5*C*(Vmax^2-Vmin^2) >= 5600*0.012/eta_buf", buf["E_buffer_J"] >= buf["E_required_contract_J"],
          "%.2f J >= %.2f J" % (buf["E_buffer_J"], buf["E_required_contract_J"]))
    check("Hold-up incl. bus cap at -10% C_buf >= requirement",
          buf["E_buffer_at_minus10pct_C_J"] + buf["E_bus_cap_370_400V_J"] >= buf["E_required_contract_J"])
    check("Buffer standby trickle < 1.2 W", buf["standby_trickle_W"] < 1.2, "%.3f W" % buf["standby_trickle_W"])
    check("LLC Ln = Lm/Lr = 10", abs(llc["Lm_uH"] / llc["Lr_uH"] - 10.0) < 1e-9)
    check("LLC primary ZVS margin >= 1.2", llc["ZVS_margin"] >= 1.2, "%.2f" % llc["ZVS_margin"])
    check("SR body-diode window < 10 ns", P["S4"]["sr"]["t_bd_ns"] < 10.0)
    for ln, pts in results.items():
        fnm = min(r["info"]["S4"]["ripple"].get("fn_min", 1.0) for r in pts)
        check("%s LLC 2f-ripple tracking stays within 0.75*f_r (FHA)" % ln, fnm >= 0.75, "fn_min=%.3f" % fnm)
        for r in pts:
            check("%s %d%% legacy wide-gain LLC penalty >= 0" % (ln, r["load_pct"]),
                  r["legacy_wide_gain_LLC_extra_loss_W"] >= 0)

    out = {
        "meta": {
            "title": "5.6 kW OCP M-CRPS 80 PLUS Ruby physics-based loss budget",
            "generator": "ruby_solution/loss_budget_5k6w.py",
            "method": "component-level physics, fixed-point power flow; eta = P_out/(P_out+sum losses)",
            "P_rated_W": P_RATED, "V_out_V": V_OUT, "I_out_rated_A": I_OUT_RATED, "V_bus_V": V_BUS,
            "load_points_W": [P_RATED * l / 100 for l in LOAD_PCT],
            "12VSB_note": "80 PLUS points evaluated on the 54 V main output; 12 V aux (36 W rated) housekeeping "
                          "consumption is a loss (Stage 6); external 12VSB not credited (conservative).",
            "thresholds": {"ruby_eff_pct": RUBY_EFF, "ruby_pf": RUBY_PF,
                           "mcrps_ithd_spec_pct": MCRPS_ITHD_SPEC,
                           "mcrps_ithd_pct": MCRPS_ITHD_LIMIT,
                           "mcrps_ithd_note": "mcrps_ithd_spec_pct is the OCP M-CRPS specification ceiling; mcrps_ithd_pct is the stricter internal design margin band (both passed by all 5 bench points).",
                           "mcrps_pf": MCRPS_PF, "eta50_production_window_pct": ETA50_PRODUCTION_TARGET},
            "load_management": {"pfc_phase_shed_enter_exit": [PFC_SHED_ENTER, PFC_SHED_EXIT],
                                "sr_shed_and_llc_burst_enter_exit": [SR_SHED_ENTER, SR_SHED_EXIT]},
        },
        "corner_basis": "wc (production worst-case: R_DS(on) x1.24, core x1.30, E_sw x1.15, Q_g x1.25, "
                        "ESR x2.0 EOL, Cu x1.08, fan x1.10, housekeeping x1.15, +10 C inlet)",
        "corners": CORNERS,
        "typical_corner_summary": typ_summary,
        "parameters": P,
        "emi_filter": filt,
        "llc_design": llc,
        "holdup_buffer": buf,
        "results": results,
        "summary": {ln: {str(r["load_pct"]): {"eff_pct": round(r["efficiency_pct"], 3),
                                              "loss_W": round(r["P_loss_total_W"], 2),
                                              "PF": round(r["PF"], 4),
                                              "stages_W": {k: round(v, 2) for k, v in r["stage_loss_W"].items()}}
                         for r in pts} for ln, pts in results.items()},
        "delta_12V2_vs_54V_230VAC": d12,
        "assertions": checks,
        "all_assertions_pass": all(c["pass"] for c in checks),
    }
    with open(JSON_PATH, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)

    # ---------------------------------------------------------------- console report
    print("=" * 100)
    print("5.6 kW M-CRPS 80 PLUS Ruby loss budget  (physics model, fixed-point power flow)")
    print("=" * 100)
    for ln, pts in results.items():
        print("\n[%s]" % ln)
        print("%5s %8s %8s %7s %7s %7s %7s %7s %7s %8s %8s %6s" %
              ("load", "Pout", "Pin", "S1", "S2", "S3", "S4", "S5", "S6", "Ploss", "eta%", "PF"))
        for r in pts:
            s = r["stage_loss_W"]
            print("%4d%% %8.1f %8.2f %7.2f %7.2f %7.2f %7.2f %7.2f %7.2f %8.2f %8.3f %6.4f" %
                  (r["load_pct"], r["P_out_W"], r["P_in_W"], s["S1_input_EMI_relays"], s["S2_3LFC_TP_PFC"],
                   s["S3_active_holdup_buffer"], s["S4_LLC_matrix_SR"], s["S5_output_ORing"], s["S6_aux_mcu_fan"],
                   r["P_loss_total_W"], r["efficiency_pct"], r["PF"]))
    print("\nEMI: CX1+CX2=%.2f uF (+Cd2 %.2f uF), f_res1=%.1f kHz (undamped, grid side), f_res2=%.1f kHz Q2=%.3f "
          "(Rd2=%.1f Ohm), coupled |Zout|pk/R0=%.2f, att@280k=%.1f dB" %
          (filt["C_X1_plus_C_X2_uF"], filt["C_d2_uF"], filt["section1"]["f_res_undamped_Hz"] / 1e3,
           filt["section2"]["f_res_undamped_Hz"] / 1e3, filt["section2"]["Q_numeric"], filt["section2"]["Rd_used_ohm"],
           filt["coupled_Zout_peak_over_R0_sec2"], filt["DM_current_attenuation_280kHz_dB"]))
    print("LLC: n=%.3f Lr=%.2f uH Cr=%.2f nF Lm=%.1f uH Im_pk=%.2f A ZVS margin=%.2f B=%.1f mT" %
          (llc["n_eff"], llc["Lr_uH"], llc["Cr_nF"], llc["Lm_uH"], llc["Im_pk_A"], llc["ZVS_margin"], llc["B_pk_T"] * 1e3))
    print("Hold-up: E_buf=%.2f J >= %.2f J (margin %.1f %%), standby %.3f W" %
          (buf["E_buffer_J"], buf["E_required_contract_J"], buf["margin_pct"], buf["standby_trickle_W"]))
    print("Typical-corner eta (230V): " + ", ".join("%s%%=%.3f" % (k, v["eff_pct"]) for k, v in typ_summary["230VAC_50Hz"].items()))
    print("12.2 V delta (230V): " + ", ".join("%d%%:+%.1fW(%.2f%%)" % (d["load_pct"], d["delta_loss_W"], d["efficiency_12V2_pct"]) for d in d12))
    print("Assertions: %d / %d PASS" % (sum(c["pass"] for c in checks), len(checks)))
    print("JSON -> %s" % JSON_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
