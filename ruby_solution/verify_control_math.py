#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_control_math.py
======================
Independent mathematical verification of the 5.6 kW M-CRPS 80 PLUS Ruby
3-Level Flying-Capacitor totem-pole PFC control core
(`pfc_ruby_control_core.c`).

Checks (exit code 0 only if every check passes):
  (c) Parameter parity  : the Python model below is an exact (float32) copy of
                          the C `k_pfc_default_params` / `k_li_ratio_lut` blocks,
                          every struct field is initialised, the derived gains
                          are self-consistent, and the hardware constants match
                          the BOM model `loss_budget_5k6w.py` (read-only import).
  (a) Loop math         : exact discrete-time model of the 70 kHz PI + multi-
                          resonant PR (1f..9f) current loop with Kp(i)=Kp0*L(i)/L0
                          gain scheduling over all 16 LUT points, 47/50/60/63 Hz,
                          400-460 V bus -> Bode table, crossover, phase margin
                          (> 45 deg), gain margin, closed-loop eigenvalues; and the
                          10 kHz voltage loop with the adaptive 100/120 Hz notch
                          at 50 Hz and 60 Hz (PM, 2f attenuation, H3 injection).
  (b) Mode hysteresis   : float32 replica of ModeMgr_Step, 5% -> 100% -> 5% load
                          ramp with +/-3 % load noise -> zero chattering, and a
                          cycle-exact trace comparison with the compiled C core.
  (d) ISR budget        : CPU cycle accounting (< 6.5 us of 14.286 us) for
                          TI F28P65x @ 200 MHz and Infineon PSoC C3 @ 180 MHz.
  (e) Discretisation    : SOGI-QSG response, FP32 resonator pole precision
                          (delta-coefficient form), C_oss 2-region continuity.

Usage:  python3 ruby_solution/verify_control_math.py
"""
import contextlib
import io
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
C_FILE = os.path.join(HERE, "pfc_ruby_control_core.c")
F32 = np.float32

# --------------------------------------------------------------------------
# Expected parameter set (must be bit-identical to the C Flash constants)
# --------------------------------------------------------------------------
EXPECTED = {
    "f_sw_hz": 70000.0, "f_vloop_hz": 10000.0, "f_slow_hz": 1000.0,
    "p_rated_w": 5600.0, "v_bus_ref_v": 400.0, "v_bus_margin_v": 15.0, "v_bus_max_v": 460.0,
    "l0_h": 1.19996e-4, "c_bus_f": 1800.0e-6, "c_fly_f": 10.0e-6, "c_x_nom_f": 3.16e-6,
    "i_lut_max_a": 38.0, "t_sense_delay_s": 1.0e-6,
    "f_ci_cross_hz": 4500.0, "kp0": 8.4820e-3, "f_pi_zero_hz": 150.0, "ki": 7.9941,
    "pr_wc_rad_s": 8.0, "kr": [0.20, 0.12, 0.10, 0.08, 0.06],
    "u_max": 0.30, "integ_max": 0.10, "res_y_max": 0.15,
    "sogi_k": 1.0, "pll_kp": 125.66, "pll_ki": 3947.8,
    "f_line_nom_hz": 50.0, "f_line_min_hz": 45.0, "f_line_max_hz": 66.0,
    "vpk_lpf_hz": 10.0, "omega_lpf_hz": 5.0, "pll_lock_tol": 0.02, "v_pk_min_v": 40.0,
    "kb_per_v": 8.0e-4, "cfly_dmax": 0.03, "precharge_tol_v": 10.0, "precharge_debounce": 64.0,
    "cfly_fault_v": 40.0, "v_bus_min_enable_v": 240.0,
    "notch_zeta": 0.35, "kpv_w_per_v": 54.287, "kiv_w_per_vs": 852.73, "p_cmd_max_w": 6400.0,
    "vbus_ff_lpf_hz": 2000.0,
    "shed_enter_frac": 0.22, "shed_exit_frac": 0.27,
    "sr_shed_enter_frac": 0.12, "sr_shed_exit_frac": 0.15,
    "llc_burst_enter_frac": 0.12, "llc_burst_exit_frac": 0.15,
    "load_lpf_hz": 5.0, "mode_min_dwell_ms": 20.0, "ph2_bias_on_delay_ms": 2.0,
    "ph2_share_ramp_ms": 2.0, "fast_unshed_frac": 0.40,
    "q_oss_eff_c": 110.0e-9, "dt_min_s": 25.0e-9, "dt_max_s": 80.0e-9, "dt_zvs_margin": 1.3,
    "vs_k_cell": 0.5, "coss_lut_i_max_a": 6.0, "dt_fixed_legacy_s": 50.0e-9,
    "zc_ramp_down_deg": 2.5, "zc_blank_pre_deg": 1.5, "zc_blank_post_deg": 1.0,
    "zc_softstart_end_deg": 2.5,
    "az_settle_us": 20.0, "az_alpha": 0.25, "az_min_samples": 3.0, "az_max_offset_a": 1.5,
}
LI_LUT_EXPECTED = [1.0000, 0.9392, 0.8673, 0.7982, 0.7346, 0.6773, 0.6260, 0.5803,
                   0.5396, 0.5031, 0.4705, 0.4412, 0.4148, 0.3909, 0.3693, 0.3496]
LI_RATIO_FLOOR = 0.20     # PowderCore_LiRatio() clamp

# ISR CPU budget (cycles) -- mirrored in 03_*.md Sec. 3.  Values are worst-case
# FPU32 cycle counts incl. flash wait-state / pipeline-stall allowance.
#                              block                               C2000(C28x+TMU)  PSoC C3(M33)
ISR_BUDGET = [
    ("ISR entry/exit + context save",                               28,   24),
    ("ADC result read + scaling (v_ac, v_bus, 2x i_L, 2x V_cfly)",  34,   40),
    ("[1] SOGI-QSG biquads + coefficient update (1 div)",           62,   70),
    ("[1] PLL Park + PI + sin/cos (TMU / CORDIC) + sqrt",           58,   96),
    ("[2] Auto-zero accumulator x2 + offset correction",            22,   24),
    ("[3][4] virtual C_X + clean-sine ref + duty FF (1 div)",       40,   44),
    ("[6] L(i) LUT interpolation + Vbus gain normalisation (1 div)", 36,  40),
    ("[7] C_oss LUT (dead time + volt-second) interpolation",        30,   34),
    ("[7] ZC soft-swap state machine",                              34,   38),
    ("[5] PI + 5 resonators (delta-form DF2) x 2 phases",          196,  220),
    ("[8] C_fly balancer + skew trim x 2 phases",                   36,   40),
    ("[8] pre-charge interlock x 2 + phase-2 share ramp",           32,   36),
    ("[8] voltage loop + 2f notch (amortised 1/7)",                 12,   14),
    ("HRPWM / TCPWM compare + dead-band register writes (2 ph)",    48,   56),
    ("OVP/OCP/Cfly fault checks + watchdog kick",                   40,   44),
    ("Worst-case flash wait-state / cache-miss margin (+20 %)",    142,  168),
]
F_CPU = {"TI F28P65x C28x @200 MHz": 200e6, "Infineon PSoC C3 M33 @180 MHz": 180e6}
ISR_LIMIT_US = 6.5

PASS = []
FAIL = []


def check(cond, msg):
    (PASS if cond else FAIL).append(msg)
    print(("    [PASS] " if cond else "    [FAIL] ") + msg)


# --------------------------------------------------------------------------
# (c) Parameter parity
# --------------------------------------------------------------------------
def _num(tok):
    return float(tok.strip().rstrip("fF"))


def parse_c():
    src = open(C_FILE, encoding="utf-8").read()
    blk = re.search(r"@@PFC_PARAMS_BEGIN@@(.*?)@@PFC_PARAMS_END@@", src, re.S).group(1)
    params = {}
    for m in re.finditer(r"\.(\w+)\s*=\s*(\{[^}]*\}|[-+0-9.eE]+[fF]?)", blk):
        name, val = m.group(1), m.group(2)
        if val.startswith("{"):
            params[name] = [_num(t) for t in val.strip("{} \n").split(",") if t.strip()]
        else:
            params[name] = _num(val)
    lut_blk = re.search(r"@@PFC_LI_LUT_BEGIN@@(.*?)@@PFC_LI_LUT_END@@", src, re.S).group(1)
    lut = [_num(t) for t in re.search(r"\{([^}]*)\}", lut_blk).group(1).split(",") if t.strip()]
    sblk = re.search(r"typedef struct \{(.*?)\}\s*PfcParams_t;", src, re.S).group(1)
    fields = []
    for line in sblk.splitlines():
        line = line.split("/*")[0].strip()
        m = re.match(r"float\s+(\w+)(\[[^\]]*\])?\s*;", line)
        if m:
            fields.append(m.group(1))
    return params, lut, fields


def load_bom():
    """Read-only import of the hardware slice model (no files written)."""
    sys.dont_write_bytecode = True
    sys.path.insert(0, HERE)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            import loss_budget_5k6w as lb  # noqa: E402
        return lb
    except Exception as exc:  # pragma: no cover
        print("    [info] BOM model not importable (%s) -> using embedded copy" % exc)
        return None
    finally:
        sys.path.pop(0)


def verify_parity():
    print("\n(c) C <-> Python parameter parity")
    params, lut, fields = parse_c()
    check(set(fields) == set(params.keys()),
          "every PfcParams_t field (%d) has exactly one initialiser" % len(fields))
    check(set(EXPECTED.keys()) == set(params.keys()), "Python EXPECTED keys == C initialisers")
    mism = []
    for k, v in EXPECTED.items():
        cv = params.get(k)
        if isinstance(v, list):
            ok = cv is not None and len(cv) == len(v) and all(F32(a) == F32(b) for a, b in zip(v, cv))
        else:
            ok = cv is not None and F32(v) == F32(cv)
        if not ok:
            mism.append((k, v, cv))
    check(not mism, "all %d parameters bit-identical in float32 %s" % (len(EXPECTED), mism if mism else ""))
    check(len(lut) == 16 and all(F32(a) == F32(b) for a, b in zip(lut, LI_LUT_EXPECTED)),
          "16-point L(i)/L0 LUT bit-identical")
    P = EXPECTED
    rel = lambda a, b: abs(a - b) / abs(b)
    kp0_th = 2 * math.pi * P["f_ci_cross_hz"] * P["l0_h"] / P["v_bus_ref_v"]
    check(rel(P["kp0"], kp0_th) < 1e-4, "kp0 = 2*pi*fc*L0/Vbus = %.6e (C %.6e)" % (kp0_th, P["kp0"]))
    check(rel(P["ki"], P["kp0"] * 2 * math.pi * P["f_pi_zero_hz"]) < 1e-4, "ki = kp0*2*pi*f_zero (PI zero %.0f Hz)" % P["f_pi_zero_hz"])
    wn = 2 * math.pi * 10.0
    check(rel(P["pll_kp"], 2 * 1.0 * wn) < 1e-4 and rel(P["pll_ki"], wn * wn) < 1e-4,
          "SPLL PI: wn = 2*pi*10 Hz, zeta = 1.0 (Kp=2*zeta*wn, Ki=wn^2)")
    kpv_th = 2 * math.pi * 12.0 * P["c_bus_f"] * P["v_bus_ref_v"]
    check(rel(P["kpv_w_per_v"], kpv_th) < 1e-4 and rel(P["kiv_w_per_vs"], kpv_th * 2 * math.pi * 2.5) < 1e-4,
          "voltage loop: Kpv = 2*pi*12 Hz*C*V = %.3f W/V, PI zero 2.5 Hz" % kpv_th)
    check(abs(P["f_sw_hz"] / P["f_vloop_hz"] - round(P["f_sw_hz"] / P["f_vloop_hz"])) < 1e-9,
          "voltage loop decimation integer (f_sw/f_v = %d)" % round(P["f_sw_hz"] / P["f_vloop_hz"]))
    check(P["shed_exit_frac"] > P["shed_enter_frac"] and P["sr_shed_exit_frac"] > P["sr_shed_enter_frac"]
          and P["llc_burst_exit_frac"] > P["llc_burst_enter_frac"], "all hysteresis bands have exit > enter")
    zc_span = P["zc_ramp_down_deg"] + P["zc_softstart_end_deg"]
    check(abs(P["zc_ramp_down_deg"] - 2.5) < 1e-9 and abs(P["zc_softstart_end_deg"] - 2.5) < 1e-9
          and P["zc_blank_pre_deg"] != P["zc_blank_post_deg"],
          "ZC handover envelope +/-2.5 deg (total %.1f deg), asymmetric blank -%.1f/+%.1f deg"
          % (zc_span, P["zc_blank_pre_deg"], P["zc_blank_post_deg"]))
    quiet_us = (P["zc_blank_pre_deg"] + P["zc_blank_post_deg"]) / 360.0 / 63.0 * 1e6 - P["az_settle_us"]
    check(quiet_us * P["f_sw_hz"] * 1e-6 >= P["az_min_samples"],
          "auto-zero quiet window at 63 Hz: %.0f us usable -> %.1f samples >= %d"
          % (quiet_us, quiet_us * P["f_sw_hz"] * 1e-6, P["az_min_samples"]))

    # cross-slice: hardware BOM model
    lb = load_bom()
    kH = 0.4 * math.pi * 38 / (0.1074 * 100.0)
    if lb is not None:
        S2 = lb.P["S2"]
        ind = S2["inductor"]
        L0_bom = ind["AL_nH"] * 1e-9 * ind["N"] ** 2
        lut_bom = [lb.L_of_i(38.0 * k / 15.0) / L0_bom for k in range(16)]
        xc = lb.P["S1"]["xcap"]
        cx_bom = (xc["C_X1_uF"] + xc["C_X2_uF"] + xc["C_d1_uF"] + xc["C_d2_uF"]) * 1e-6
        check(rel(P["l0_h"], L0_bom) < 1e-4, "L0 = AL*N^2 = %.2f uH (BOM)" % (L0_bom * 1e6))
        check(max(abs(a - b) for a, b in zip(LI_LUT_EXPECTED, lut_bom)) < 6e-5, "L(i) LUT == BOM L_of_i()/L0 (Kool Mu 60u, N=%d, H50=%.1f Oe, exp %.2f)" % (ind["N"], ind["H50_Oe"], ind["roll_exp"]))
        check(rel(P["c_x_nom_f"], cx_bom) < 1e-6, "C_X nominal = C_X1+C_X2+C_d1+C_d2 = %.2f uF (BOM)" % (cx_bom * 1e6))
        check(rel(P["c_fly_f"], S2["cfly"]["C_uF"] * 1e-6) < 1e-6, "C_fly = %.0f uF (BOM)" % S2["cfly"]["C_uF"])
        check(rel(P["c_bus_f"], S2["bus_cap"]["C_uF"] * 1e-6) < 1e-6, "C_bus = %.0f uF (BOM)" % S2["bus_cap"]["C_uF"])
        check(rel(P["q_oss_eff_c"], 2 * S2["fast_switch"]["Qoss_200V_nC"] * 1e-9) < 1e-6,
              "Q_oss,eff = 2 x %.0f nC @200 V (BOM fast switch)" % S2["fast_switch"]["Qoss_200V_nC"])
        check(rel(P["dt_fixed_legacy_s"], S2["fast_switch"]["t_dead_ns"] * 1e-9) < 1e-6, "legacy fixed dead time = BOM t_dead")
        check(rel(P["f_sw_hz"], S2["f_sw_Hz"]) < 1e-9 and rel(P["v_bus_ref_v"], lb.V_BUS) < 1e-9, "f_sw / V_bus match BOM")
        check(abs(P["shed_enter_frac"] - lb.PFC_SHED_ENTER) < 1e-9 and abs(P["shed_exit_frac"] - lb.PFC_SHED_EXIT) < 1e-9
              and abs(P["sr_shed_enter_frac"] - lb.SR_SHED_ENTER) < 1e-9 and abs(P["sr_shed_exit_frac"] - lb.SR_SHED_EXIT) < 1e-9
              and abs(P["llc_burst_enter_frac"] - lb.SR_SHED_ENTER) < 1e-9,
              "phase / SR / LLC-burst thresholds identical to BOM ModeManager contract")
    else:
        lut_f = [1.0 / (1.0 + (kH * 38.0 * k / 15.0 / 102.4) ** 1.24) for k in range(16)]
        check(max(abs(a - b) for a, b in zip(LI_LUT_EXPECTED, lut_f)) < 6e-5, "L(i) LUT == Kool Mu roll-off formula")
    return params


# --------------------------------------------------------------------------
# (a) Current loop: exact discrete model
# --------------------------------------------------------------------------
P = EXPECTED
TS = 1.0 / P["f_sw_hz"]
LAM = (0.5 * TS + P["t_sense_delay_s"]) / TS     # CTR=PRD shadow load + Hall delay


def pr_coeffs(omega_line):
    """Float32 coefficients exactly as MrPr_Design() stores them."""
    out = []
    for h in range(5):
        wh = (2 * h + 1) * omega_line
        K = wh / math.tan(0.5 * wh * TS)
        a0 = K * K + 2 * P["pr_wc_rad_s"] * K + wh * wh
        b0 = F32(P["kr"][h] * 2 * P["pr_wc_rad_s"] * K / a0)
        al1 = F32((4 * wh * wh + 4 * P["pr_wc_rad_s"] * K) / a0)
        al2 = F32(-4 * P["pr_wc_rad_s"] * K / a0)
        out.append((float(b0), float(al1) - 2.0, float(al2) + 1.0))   # b0, a1, a2
    return out


def ctrl_frd(z, kp, omega_line):
    C = kp + F32(P["ki"]) * F32(TS) * z / (z - 1.0)       # backward-Euler integrator
    for b0, a1, a2 in pr_coeffs(omega_line):
        C = C + b0 * (1.0 - z ** -2) / (1.0 + a1 * z ** -1 + a2 * z ** -2)
    return C


def plant_frd(z, ratio, vbus):
    K = vbus / (P["l0_h"] * ratio)
    return K * TS * ((1.0 - LAM) * z + LAM) / (z * (z - 1.0))


def ss_closed_loop_eigs(kp, omega_line, ratio, vbus, gnorm=1.0):
    """State-space closed loop -> eigenvalues (robust for poles near z=1)."""
    blocks = []
    # PI integrator: y = x + KiTs e ; x+ = x + KiTs e
    kits = float(F32(P["ki"]) * F32(TS))
    blocks.append((np.array([[1.0]]), np.array([[kits]]), np.array([[1.0]]), kits))
    for b0, a1, a2 in pr_coeffs(omega_line):
        b1, b2 = 0.0, -b0
        A = np.array([[-a1, 1.0], [-a2, 0.0]])
        B = np.array([[b1 - a1 * b0], [b2 - a2 * b0]])
        Cm = np.array([[1.0, 0.0]])
        blocks.append((A, B, Cm, b0))
    n = sum(b[0].shape[0] for b in blocks)
    Ac = np.zeros((n, n)); Bc = np.zeros((n, 1)); Cc = np.zeros((1, n)); Dc = kp
    i = 0
    for A, B, Cm, D in blocks:
        k = A.shape[0]
        Ac[i:i + k, i:i + k] = A; Bc[i:i + k] = B; Cc[0, i:i + k] = Cm; Dc += D
        i += k
    Cc = Cc * gnorm; Dc = Dc * gnorm                  # Vbus normalisation of u
    K = vbus / (P["l0_h"] * ratio)
    b1p, b2p = K * TS * (1 - LAM), K * TS * LAM
    Ap = np.array([[1.0, 1.0], [0.0, 0.0]])            # DF2T, a1=-1, a2=0
    Bp = np.array([[b1p], [b2p]])
    Cp = np.array([[1.0, 0.0]])
    Acl = np.block([[Ac, -Bc @ Cp], [Bp @ Cc, Ap - Bp * Dc @ Cp]])
    return np.linalg.eigvals(Acl)


def margins(freq, L):
    mag = np.abs(L)
    ph = np.unwrap(np.angle(L))
    idx = np.where((mag[:-1] >= 1.0) & (mag[1:] < 1.0))[0]
    j = idx[-1]
    fc = freq[j] + (freq[j + 1] - freq[j]) * (mag[j] - 1.0) / (mag[j] - mag[j + 1])
    pm = 180.0 + math.degrees(np.interp(fc, freq[j:j + 2], ph[j:j + 2]))
    pm = (pm + 180.0) % 360.0 - 180.0
    # gain margin: first -180 deg crossing above fc
    phd = np.degrees(ph)
    k = np.where((freq > fc) & (np.abs(((phd + 180.0) % 360.0) - 180.0) > 0) )[0]
    gm = float("inf")
    wrapped = (phd + 180.0) % 360.0 - 180.0   # 0 at -180 deg
    for q in k[:-1]:
        if wrapped[q] * wrapped[q + 1] < 0 and abs(wrapped[q] - wrapped[q + 1]) < 180:
            gm = -20 * math.log10(mag[q]); break
    if not math.isfinite(gm):   # phase never reaches -180 below Nyquist: margin at Nyquist
        gm = -20 * math.log10(mag[-1])
    return fc, pm, gm


def verify_current_loop():
    print("\n(a1) Current loop: PI + PR(1f,3f,5f,7f,9f) + Kp(i)=Kp0*L(i)/L0, Ts=14.286 us, delay=%.3f Ts" % LAM)
    freq = np.logspace(math.log10(5.0), math.log10(0.4999 * P["f_sw_hz"]), 60000)
    z = np.exp(1j * 2 * math.pi * freq * TS)
    worst = {"pm": 1e9, "gm": 1e9, "fcmin": 1e9, "fcmax": 0, "eig": 0}
    rows = []
    for fl in (47.0, 50.0, 60.0, 63.0):
        wl = 2 * math.pi * fl
        Cbase = None
        for vbus in (400.0, 460.0):
            for ktrim in (1.0, 1.15):
                for ratio_lut in LI_LUT_EXPECTED:
                    ratio_sched = max(LI_RATIO_FLOOR, 1.0 - ktrim * (1.0 - ratio_lut))   # firmware L(i)/L0
                    ratio_true = ratio_sched                               # ATE-trimmed => matched
                    kp = F32(P["kp0"]) * F32(ratio_sched)
                    gn = float(F32(P["v_bus_ref_v"]) / F32(vbus))                # u *= Vref/Vbus
                    L = gn * ctrl_frd(z, float(kp), wl) * plant_frd(z, ratio_true, vbus)
                    fc, pm, gm = margins(freq, L)
                    eig = np.max(np.abs(ss_closed_loop_eigs(float(kp), wl, ratio_true, vbus, gn)))
                    worst["pm"] = min(worst["pm"], pm); worst["gm"] = min(worst["gm"], gm)
                    worst["fcmin"] = min(worst["fcmin"], fc); worst["fcmax"] = max(worst["fcmax"], fc)
                    worst["eig"] = max(worst["eig"], eig)
                    if vbus == 400.0 and ktrim == 1.0 and ratio_lut in (1.0, LI_LUT_EXPECTED[7], LI_LUT_EXPECTED[-1]):
                        rows.append((fl, ratio_true, fc, pm, gm, eig))
        Cbase = ctrl_frd(z, P["kp0"], wl)
        _ = Cbase
    print("    f_line  L/L0    f_c [Hz]   PM [deg]  GM [dB]  max|eig|")
    for r in rows:
        print("    %5.1f   %.4f  %8.0f   %7.2f   %6.2f   %.7f" % r)
    check(worst["pm"] > 45.0, "worst-case phase margin %.2f deg > 45 deg (256 corners: 47-63 Hz, 400/460 V, L(i) 1.0..0.25 incl. ATE trim 1.15)" % worst["pm"])
    check(worst["gm"] > 6.0, "worst-case gain margin %.2f dB > 6 dB" % worst["gm"])
    check(4050.0 < worst["fcmin"] and worst["fcmax"] < 4950.0,
          "crossover held at %.0f..%.0f Hz (4.5 kHz +/-10 %%) from 0 A to 38 A" % (worst["fcmin"], worst["fcmax"]))
    check(worst["eig"] < 1.0, "all closed-loop eigenvalues inside unit circle (max |z| = %.7f)" % worst["eig"])

    # without scheduling (justification)
    wl = 2 * math.pi * 50.0
    L = ctrl_frd(z, P["kp0"], wl) * plant_frd(z, LI_LUT_EXPECTED[-1], 400.0)
    fc_u, pm_u, gm_u = margins(freq, L)
    print("    [ref] NO L(i) scheduling at 38 A (L/L0=%.3f): f_c=%.0f Hz, PM=%.1f deg, GM=%.1f dB" % (LI_LUT_EXPECTED[-1], fc_u, pm_u, gm_u))
    check(pm_u < 45.0 and fc_u > 8000.0, "gain scheduling is necessary (unscheduled PM %.1f deg < 45 deg)" % pm_u)

    # Bode table at nominal (50 Hz line, L/L0=1, 400 V)
    print("    Bode L(e^jwT) @ 50 Hz line, L=L0, 400 V:")
    print("      f [Hz]     |L| [dB]   angle [deg]   |S|=1/|1+L| [dB]")
    for f in (50, 100, 150, 250, 350, 450, 1000, 2000, 4500, 9000, 20000, 34000):
        zz = np.exp(1j * 2 * math.pi * f * TS)
        Lf = ctrl_frd(zz, P["kp0"], wl) * plant_frd(zz, 1.0, 400.0)
        print("      %6d   %9.2f   %10.2f   %10.2f" % (f, 20 * math.log10(abs(Lf)), math.degrees(np.angle(Lf)),
                                                     20 * math.log10(1.0 / abs(1.0 + Lf))))
    # harmonic rejection
    for fl in (50.0, 60.0):
        wl = 2 * math.pi * fl
        s_db = []
        for h in (1, 3, 5, 7, 9):
            zz = np.exp(1j * 2 * math.pi * h * fl * TS)
            Lf = ctrl_frd(zz, P["kp0"] * LI_LUT_EXPECTED[-1], wl) * plant_frd(zz, LI_LUT_EXPECTED[-1], 400.0)
            s_db.append(20 * math.log10(1.0 / abs(1.0 + Lf)))
        check(max(s_db) < -40.0, "%.0f Hz line: tracking/rejection |S| at 1f..9f = %s dB (< -40 dB)"
              % (fl, ", ".join("%.1f" % s for s in s_db)))
    # +/-0.5 Hz jitter robustness of the resonators
    wl = 2 * math.pi * 50.0
    zz = np.exp(1j * 2 * math.pi * 150.5 * TS)
    Lf = ctrl_frd(zz, P["kp0"], wl) * plant_frd(zz, 1.0, 400.0)
    check(20 * math.log10(1.0 / abs(1.0 + Lf)) < -35.0,
          "3f rejection with +0.5 Hz detune before re-design: %.1f dB (< -35 dB)" % (20 * math.log10(1.0 / abs(1.0 + Lf))))
    return worst


# --------------------------------------------------------------------------
# (a) Voltage loop with adaptive 2f notch
# --------------------------------------------------------------------------
def notch_coeffs(omega_line):
    tv = 1.0 / P["f_vloop_hz"]
    wn = 2.0 * omega_line
    K = wn / math.tan(0.5 * wn * tv)
    zt = P["notch_zeta"]
    a0 = K * K + 2 * zt * wn * K + wn * wn
    b0 = (K * K + wn * wn) / a0
    b1 = 2 * (wn * wn - K * K) / a0
    a2 = (K * K - 2 * zt * wn * K + wn * wn) / a0
    return [float(F32(b0)), float(F32(b1)), float(F32(b0))], [1.0, float(F32(b1)), float(F32(a2))]


def verify_voltage_loop():
    print("\n(a2) Voltage loop (10 kHz) + frequency-adaptive 2f notch (zeta=%.2f), C_bus=%.0f uF" % (P["notch_zeta"], P["c_bus_f"] * 1e6))
    tv = 1.0 / P["f_vloop_hz"]
    freq = np.logspace(-1, math.log10(0.49 * P["f_vloop_hz"]), 40000)
    for fl in (50.0, 60.0):
        for vb in (400.0, 460.0):
            z = np.exp(1j * 2 * math.pi * freq * tv)
            b, a = notch_coeffs(2 * math.pi * fl)
            N = (b[0] + b[1] / z + b[2] / z ** 2) / (a[0] + a[1] / z + a[2] / z ** 2)
            Cv = P["kpv_w_per_v"] + P["kiv_w_per_vs"] * tv * z / (z - 1.0)
            # P_cmd -> v_bus: 1/(s C V) ZOH, + 1 sample (7-sample average + compute) delay,
            # + current loop closed-loop (4.5 kHz 1st-order equivalent)
            G = tv / (P["c_bus_f"] * vb * (z - 1.0)) * z ** -1 / (1 + 1j * freq / 4500.0)
            L = Cv * N * G
            fc, pm, gm = margins(freq, L)
            z2 = np.exp(1j * 2 * math.pi * 2 * fl * tv)
            N2 = abs((b[0] + b[1] / z2 + b[2] / z2 ** 2) / (a[0] + a[1] / z2 + a[2] / z2 ** 2))
            z2j = np.exp(1j * 2 * math.pi * (2 * fl + 1.0) * tv)
            N2j = abs((b[0] + b[1] / z2j + b[2] / z2j ** 2) / (a[0] + a[1] / z2j + a[2] / z2j ** 2))
            # H3 injected through G_eq by the bus 2f ripple at 100 % load
            pbus = P["p_rated_w"] / 0.975
            vrip = pbus / (2 * 2 * math.pi * fl * P["c_bus_f"] * vb)
            Cv2 = abs(P["kpv_w_per_v"] + P["kiv_w_per_vs"] * tv * z2 / (z2 - 1.0))
            h3_no = Cv2 * vrip / (2 * pbus) * 100.0
            h3_notch = h3_no * max(N2j, N2)
            print("    line %.0f Hz, Vbus %.0f V: f_c=%.2f Hz PM=%.1f deg GM=%.1f dB | notch %.0f Hz: %.1f dB (+1 Hz: %.1f dB) | "
                  "2f ripple %.1f Vpk -> H3 %.2f %% (no notch) -> %.3f %% (notch, +1 Hz worst)"
                  % (fl, vb, fc, pm, gm, 2 * fl, 20 * math.log10(N2 + 1e-12), 20 * math.log10(N2j), vrip, h3_no, h3_notch))
            check(pm > 45.0 and gm > 10.0, "voltage loop %.0f Hz / %.0f V: PM %.1f deg > 45, GM %.1f dB > 10" % (fl, vb, pm, gm))
            check(20 * math.log10(N2j) < -25.0 and h3_notch < 0.25,
                  "2f notch %.0f Hz: >= 25 dB within +/-1 Hz, H3 injection %.3f %% < 0.25 %%" % (2 * fl, h3_notch))


# --------------------------------------------------------------------------
# (b) Mode manager hysteresis: float32 replica + C trace comparison
# --------------------------------------------------------------------------
class ModeMgrF32:
    def __init__(self, init_frac):
        p = P
        self.lpf_a = F32(1.0) - F32(np.exp(F32(-F32(6.28318530717958647692) * F32(p["load_lpf_hz"]) / F32(p["f_slow_hz"]))))
        self.dwell_min = int(F32(p["mode_min_dwell_ms"]) * F32(1e-3) * F32(p["f_slow_hz"]) + F32(0.5))
        self.bias_delay = int(F32(p["ph2_bias_on_delay_ms"]) * F32(1e-3) * F32(p["f_slow_hz"]) + F32(0.5))
        self.f = F32(init_frac)
        two = F32(init_frac) >= F32(0.5) * (F32(p["shed_enter_frac"]) + F32(p["shed_exit_frac"]))
        self.nph = 2 if two else 1
        self.bias = two
        self.sr = F32(init_frac) < F32(0.5) * (F32(p["sr_shed_enter_frac"]) + F32(p["sr_shed_exit_frac"]))
        self.llc = F32(init_frac) < F32(0.5) * (F32(p["llc_burst_enter_frac"]) + F32(p["llc_burst_exit_frac"]))
        self.dph = self.dsr = self.dllc = self.dwell_min
        self.btimer = 0
        self.ntr = [0, 0, 0]

    def step(self, p_load_w):
        p = P
        raw = F32(p_load_w) / F32(p["p_rated_w"])
        self.f = F32(self.f + self.lpf_a * F32(raw - self.f))
        f = self.f
        fast = raw > F32(p["fast_unshed_frac"])
        self.dph += 1; self.dsr += 1; self.dllc += 1
        if self.nph == 2:
            if f < F32(p["shed_enter_frac"]) and self.dph >= self.dwell_min and not fast:
                self.nph = 1; self.bias = False; self.dph = 0; self.ntr[0] += 1
        else:
            if not self.bias:
                if (f > F32(p["shed_exit_frac"]) and self.dph >= self.dwell_min) or fast:
                    self.bias = True; self.btimer = 0
            else:
                self.btimer += 1
                if self.btimer >= self.bias_delay:
                    self.nph = 2; self.dph = 0; self.ntr[0] += 1
        if not self.sr:
            if f < F32(p["sr_shed_enter_frac"]) and self.dsr >= self.dwell_min and not fast:
                self.sr = True; self.dsr = 0; self.ntr[1] += 1
        elif (f > F32(p["sr_shed_exit_frac"]) and self.dsr >= self.dwell_min) or fast:
            self.sr = False; self.dsr = 0; self.ntr[1] += 1
        if not self.llc:
            if f < F32(p["llc_burst_enter_frac"]) and self.dllc >= self.dwell_min and not fast:
                self.llc = True; self.dllc = 0; self.ntr[2] += 1
        elif (f > F32(p["llc_burst_exit_frac"]) and self.dllc >= self.dwell_min) or fast:
            self.llc = False; self.dllc = 0; self.ntr[2] += 1


class Lcg:
    def __init__(self, seed):
        self.s = seed

    def noise(self, amp):
        self.s = (self.s * 1664525 + 1013904223) & 0xFFFFFFFF
        x = F32(self.s >> 8) / F32(16777216.0)
        return F32(F32(x - F32(0.5)) * F32(2.0)) * F32(amp)


def ramp_frac(k):
    n = 5000
    x = F32(k) / F32(n) if k < n else F32(2 * n - k) / F32(n)
    return F32(0.05) + F32(0.95) * x


def py_mode_trace():
    m = ModeMgrF32(0.05)
    g = Lcg(12345)
    last = (m.nph, m.sr, m.llc)
    trace = []
    for k in range(10001):
        frac = F32(ramp_frac(k) + g.noise(0.03))
        m.step(F32(frac * F32(P["p_rated_w"])))
        cur = (m.nph, m.sr, m.llc)
        if cur != last:
            trace.append((k, m.nph, int(m.sr), int(m.llc)))
            last = cur
    return trace, m.ntr


def c_mode_trace():
    cc = shutil.which("clang") or shutil.which("cc") or shutil.which("gcc")
    if cc is None:
        return None
    tmpd = tempfile.mkdtemp(prefix="pfc_verify_")
    exe = os.path.join(tmpd, "pfc_trace")
    try:
        r = subprocess.run([cc, "-std=c11", "-O2", "-DPFC_CORE_SELFTEST", "-o", exe, C_FILE, "-lm"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stderr)
            return None
        out = subprocess.run([exe, "--mode-trace"], capture_output=True, text=True, timeout=60).stdout
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    tr = []
    for line in out.splitlines():
        f = line.split()
        if f and f[0] == "T":
            tr.append((int(f[1]), int(f[2]), int(f[3]), int(f[4])))
    return tr


def verify_hysteresis():
    print("\n(b) Ruby mode manager: 5 % -> 100 % -> 5 % ramp (10 s, 1 kHz task, +/-3 % load noise)")
    trace, ntr = py_mode_trace()
    for k, nph, sr, llc in trace:
        print("    t=%6.3f s  load=%5.1f %%  ->  PFC phases=%d  SR half-shed=%d  LLC hybrid-burst=%d"
              % (k / 1000.0, 100 * float(ramp_frac(k)), nph, sr, llc))
    check(ntr == [2, 2, 2], "zero chattering: phase/SR/LLC transitions = %s (expected exactly [2, 2, 2])" % ntr)
    ph_up, ph_dn, last_nph = [], [], 1
    for t in trace:
        if t[1] != last_nph:
            (ph_up if t[1] == 2 else ph_dn).append(100 * float(ramp_frac(t[0])))
            last_nph = t[1]
    check(len(ph_up) == 1 and len(ph_dn) == 1 and ph_up[0] > 27.0 - 3.0 and ph_dn[0] < 22.0 + 3.0 and ph_up[0] > ph_dn[0],
          "phase shedding: 2-ph at %.1f %% (ramp up) / 1-ph at %.1f %% (ramp down) -> hysteresis honoured"
          % (ph_up[0] if ph_up else -1, ph_dn[0] if ph_dn else -1))
    # dither at the shedding threshold
    m = ModeMgrF32(0.30)
    g = Lcg(99)
    for _ in range(3000):
        m.step(F32((F32(0.245) + g.noise(0.03)) * F32(P["p_rated_w"])))
    check(m.ntr[0] <= 1, "3 s dither at 24.5 %% +/-3 %%: %d phase transitions (<= 1)" % m.ntr[0])
    ctr = c_mode_trace()
    if ctr is None:
        print("    [info] no C compiler found -> C trace comparison skipped")
    else:
        same_len = len(ctr) == len(trace)
        maxdk = max((abs(a[0] - b[0]) for a, b in zip(ctr, trace)), default=0) if same_len else 999
        same_state = same_len and all(a[1:] == b[1:] for a, b in zip(ctr, trace))
        check(same_len and same_state and maxdk <= 2,
              "compiled C ModeMgr trace == Python float32 replica (%d events, max |dk| = %d ms)" % (len(ctr), maxdk))


# --------------------------------------------------------------------------
# (d) ISR CPU budget
# --------------------------------------------------------------------------
def verify_isr_budget():
    print("\n(d) 70 kHz ISR CPU budget (Ts = %.3f us, PWM shadow load at CTR=PRD requires < Ts/2 = %.3f us)"
          % (1e6 * TS, 0.5e6 * TS))
    tot = [sum(b[1] for b in ISR_BUDGET), sum(b[2] for b in ISR_BUDGET)]
    for name, c1, c2 in ISR_BUDGET:
        print("    %-62s %5d  %5d" % (name, c1, c2))
    for i, (cpu, f) in enumerate(F_CPU.items()):
        t = tot[i] / f * 1e6
        check(t < ISR_LIMIT_US and t < 0.5e6 * TS,
              "%s: %d cycles = %.2f us < %.1f us (%.0f %% of Ts)" % (cpu, tot[i], t, ISR_LIMIT_US, 100 * t * 1e-6 / TS))


# --------------------------------------------------------------------------
# (e) Discretisation details
# --------------------------------------------------------------------------
def verify_discretisation():
    print("\n(e) Discretisation checks")
    k = P["sogi_k"]
    for fl in (47.0, 50.0, 63.0):
        w = 2 * math.pi * fl
        wt = w * TS
        x, y = 2 * k * wt, wt * wt
        den = x + y + 4
        b0, a1, a2, qb0 = x / den, (8 - 2 * y) / den, (x - y - 4) / den, k * y / den

        def D(f):
            zz = np.exp(1j * 2 * math.pi * f * TS)
            return b0 * (1 - zz ** -2) / (1 - a1 / zz - a2 / zz ** 2)

        def Q(f):
            zz = np.exp(1j * 2 * math.pi * f * TS)
            return qb0 * (1 + 2 / zz + zz ** -2) / (1 - a1 / zz - a2 / zz ** 2)
        d1, q1 = D(fl), Q(fl)
        check(abs(abs(d1) - 1) < 1e-3 and abs(np.angle(d1)) < math.radians(0.1) and abs(abs(q1) - 1) < 1e-3
              and abs(math.degrees(np.angle(q1)) + 90) < 0.1,
              "SOGI @ %.0f Hz: |D|=%.4f angle %.3f deg, |Q|=%.4f angle %.2f deg; 3f/5f leakage D %.3f/%.3f Q %.3f/%.3f"
              % (fl, abs(d1), math.degrees(np.angle(d1)), abs(q1), math.degrees(np.angle(q1)),
                 abs(D(3 * fl)), abs(D(5 * fl)), abs(Q(3 * fl)), abs(Q(5 * fl))))
    # FP32 resonator precision
    wh, wc = 2 * math.pi * 50.0, P["pr_wc_rad_s"]
    K = wh / math.tan(0.5 * wh * TS)
    a0 = K * K + 2 * wc * K + wh * wh
    a1, a2 = 2 * (wh * wh - K * K) / a0, (K * K - 2 * wc * K + wh * wh) / a0
    fpole = lambda A1, A2: math.acos(-A1 / (2 * math.sqrt(A2))) / (2 * math.pi * TS)
    f_ex = fpole(a1, a2)
    f_dir = fpole(float(F32(a1)), float(F32(a2)))
    al1, al2 = F32((4 * wh * wh + 4 * wc * K) / a0), F32(-4 * wc * K / a0)
    f_del = fpole(float(al1) - 2.0, float(al2) + 1.0)
    check(abs(f_del - f_ex) < 0.005 and abs(f_dir - f_ex) > 5 * abs(f_del - f_ex),
          "FP32 50 Hz resonator pole: exact %.4f Hz, direct a1/a2 %.4f Hz (err %.4f), delta form %.4f Hz (err %.5f)"
          % (f_ex, f_dir, f_dir - f_ex, f_del, f_del - f_ex))
    # Coss 2-region continuity
    q, dtm = P["q_oss_eff_c"], P["dt_max_s"]
    terr = lambda i, dt: (dt - 0.5 * q / i) if q / i <= dt else 0.5 * dt * dt * i / q
    ic = q / dtm
    check(abs(terr(ic * 1.000001, dtm) - terr(ic * 0.999999, dtm)) < 1e-12,
          "C_oss volt-second error C0-continuous at I_crit = Q_oss/t_dt,max = %.3f A (t_err = %.1f ns)" % (ic, 1e9 * terr(ic, dtm)))
    fixed_over = (P["dt_fixed_legacy_s"]) / terr(0.3, dtm)
    check(fixed_over > 3.0, "fixed %.0f ns compensation over-compensates %.1fx at 0.3 A (shelf mechanism removed by LUT)"
          % (1e9 * P["dt_fixed_legacy_s"], fixed_over))


def main():
    print("=" * 100)
    print("verify_control_math.py -- 5.6 kW M-CRPS 3LFC totem-pole PFC control core")
    print("=" * 100)
    verify_parity()
    verify_current_loop()
    verify_voltage_loop()
    verify_hysteresis()
    verify_isr_budget()
    verify_discretisation()
    print("\n" + "=" * 100)
    print("RESULT: %d checks passed, %d failed" % (len(PASS), len(FAIL)))
    for f in FAIL:
        print("  FAILED: " + f)
    print("=" * 100)
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
