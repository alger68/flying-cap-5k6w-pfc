/*
 * ============================================================================
 *  pfc_ruby_control_core.c
 *
 *  5.6 kW AI-Server M-CRPS PSU -- 80 PLUS Ruby + OCP M-CRPS Sec 5.1.1 iTHD
 *  2-Phase Interleaved 3-Level Flying-Capacitor (3LFC) Bridgeless Totem-Pole PFC
 *  Digital Control Core -- Production Reference Implementation (ISO C11, FP32)
 *
 *  Target MCUs : Infineon PSoC Control C3 (Cortex-M33 FPU + PPCA)
 *                TI C2000 F28P55x / F28P65x (C28x FPU32 + TMU + CLA + HRPWM)
 *  Power stage : f_sw = 70 kHz per switch -> 140 kHz inductor ripple per phase,
 *                400 V regulated bus (adaptive up to 460 V at 305 VAC high line),
 *                L0 = 120 uH Kool-Mu per phase, C_fly = 10 uF per phase,
 *                C_bus = 1800 uF, C_X (incl. Rd-Cd) = 3.16 uF.
 *  Control ISR : 70 kHz (Ts = 14.286 us), CPU budget < 6.5 us (< Ts/2 so the
 *                PWM shadow registers are loaded at CTR = PRD -> 1.0 Ts total
 *                loop delay instead of 1.5 Ts; see 03_*.md Sec. 3).
 *
 *  Algorithm blocks (one-to-one with 03_數位控制韌體演算法與產線ATE校準規範.md):
 *    [1] SogiSpll_*                 Frequency-adaptive SOGI-SPLL (47-63 Hz)
 *    [2] AutoZero_* / DCM_*         ZC quiet-window offset auto-zero +
 *                                   geometric DCM average-current reconstruction
 *    [3] VirtualCx_Comp             i_cx_comp = -omega * C_x_cal * V_pk * cos(theta)
 *    [4] CleanSine_CurrentRef /     Pure SPLL sine reference + instantaneous
 *        InstVac_DutyFF             1 - |v_ac|/v_bus duty feed-forward
 *    [5] MrPr_*                     PI + multi-resonant PR (1f,3f,5f,7f,9f),
 *                                   pre-warped Tustin, delta-coefficient biquads,
 *                                   output clamp + conditional anti-windup
 *    [6] PowderCore_LiRatio         16-pt L(|i_L|)/L0 LUT -> Kp gain scheduling
 *    [7] CossLut_* / ZcSwap_*       2-region Q_oss/|i_L| dead-time & volt-second
 *                                   LUT + asymmetric +/-2.5 deg polarity handover
 *    [8] CflyBalancer_Delta,        Active C_fly balancing + skew trim, 2f bus
 *        Notch2f_*, VLoop_*,        notch, hysteretic phase / SR shedding,
 *        ModeMgr_*, Precharge_*     LLC hybrid-burst flag, pre-charge interlock
 *
 *  Build (host, smoke run)   : clang -std=c11 -Wall -Wextra -Werror -O2 \
 *                                -o /tmp/test_pfc_core pfc_ruby_control_core.c -lm
 *  Build (host, unit tests)  : add -DPFC_CORE_SELFTEST
 *  Build (firmware library)  : add -DPFC_CORE_LIBRARY (no host harness, no main)
 *
 *  Parameter blocks between the @@...@@ markers are parsed by
 *  verify_control_math.py for exact C <-> Python parity. Keep one field per line.
 * ============================================================================
 */
#include <math.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#ifndef PFC_CORE_LIBRARY
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#endif

/* ------------------------------------------------------------------------- */
/*  Constants                                                                */
/* ------------------------------------------------------------------------- */
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif
#define PFC_PI           3.14159265358979323846f
#define PFC_TWO_PI       6.28318530717958647692f
#define PFC_DEG2RAD      0.01745329251994329577f
#define PFC_N_PHASE      2
#define PFC_N_HARM       5
#define PFC_LI_LUT_N     16
#define PFC_COSS_LUT_N   16
#define PFC_CAL_MAGIC    0x52554259u /* 'RUBY' */
#define PFC_CAL_VERSION  0x0103u

/* ------------------------------------------------------------------------- */
/*  Parameter set (Flash constant, identical on PSoC C3 and C2000)           */
/* ------------------------------------------------------------------------- */
typedef struct {
    /* power stage & task timing */
    float f_sw_hz;
    float f_vloop_hz;
    float f_slow_hz;
    float p_rated_w;
    float v_bus_ref_v;
    float v_bus_margin_v;
    float v_bus_max_v;
    float l0_h;
    float c_bus_f;
    float c_fly_f;
    float c_x_nom_f;
    float i_lut_max_a;
    float t_sense_delay_s;
    /* [5][6] current loop */
    float f_ci_cross_hz;
    float kp0;
    float f_pi_zero_hz;
    float ki;
    float pr_wc_rad_s;
    float kr[PFC_N_HARM];
    float u_max;
    float integ_max;
    float res_y_max;
    /* [1] SOGI-SPLL */
    float sogi_k;
    float pll_kp;
    float pll_ki;
    float f_line_nom_hz;
    float f_line_min_hz;
    float f_line_max_hz;
    float vpk_lpf_hz;
    float omega_lpf_hz;
    float pll_lock_tol;
    float v_pk_min_v;
    /* [8] flying capacitor & pre-charge interlock */
    float kb_per_v;
    float cfly_dmax;
    float precharge_tol_v;
    float precharge_debounce;
    float cfly_fault_v;
    float v_bus_min_enable_v;
    /* [8] voltage loop & 2f notch */
    float notch_zeta;
    float kpv_w_per_v;
    float kiv_w_per_vs;
    float p_cmd_max_w;
    float vbus_ff_lpf_hz;
    /* [8] Ruby mode manager */
    float shed_enter_frac;
    float shed_exit_frac;
    float sr_shed_enter_frac;
    float sr_shed_exit_frac;
    float llc_burst_enter_frac;
    float llc_burst_exit_frac;
    float load_lpf_hz;
    float mode_min_dwell_ms;
    float ph2_bias_on_delay_ms;
    float ph2_share_ramp_ms;
    float fast_unshed_frac;
    /* [7] C_oss dead-time / volt-second */
    float q_oss_eff_c;
    float dt_min_s;
    float dt_max_s;
    float dt_zvs_margin;
    float vs_k_cell;
    float coss_lut_i_max_a;
    float dt_fixed_legacy_s;
    /* [7] ZC soft polarity handover (degrees relative to voltage ZC) */
    float zc_ramp_down_deg;
    float zc_blank_pre_deg;
    float zc_blank_post_deg;
    float zc_softstart_end_deg;
    /* [2] auto-zero */
    float az_settle_us;
    float az_alpha;
    float az_min_samples;
    float az_max_offset_a;
} PfcParams_t;

/* @@PFC_PARAMS_BEGIN@@ */
static const PfcParams_t k_pfc_default_params = {
    .f_sw_hz              = 70000.0f,
    .f_vloop_hz           = 10000.0f,
    .f_slow_hz            = 1000.0f,
    .p_rated_w            = 5600.0f,
    .v_bus_ref_v          = 400.0f,
    .v_bus_margin_v       = 15.0f,
    .v_bus_max_v          = 460.0f,
    .l0_h                 = 1.19996e-4f,
    .c_bus_f              = 1800.0e-6f,
    .c_fly_f              = 10.0e-6f,
    .c_x_nom_f            = 3.16e-6f,
    .i_lut_max_a          = 38.0f,
    .t_sense_delay_s      = 1.0e-6f,
    .f_ci_cross_hz        = 4500.0f,
    .kp0                  = 8.4820e-3f,
    .f_pi_zero_hz         = 150.0f,
    .ki                   = 7.9941f,
    .pr_wc_rad_s          = 8.0f,
    .kr                   = { 0.20f, 0.12f, 0.10f, 0.08f, 0.06f },
    .u_max                = 0.30f,
    .integ_max            = 0.10f,
    .res_y_max            = 0.15f,
    .sogi_k               = 1.0f,
    .pll_kp               = 125.66f,
    .pll_ki               = 3947.8f,
    .f_line_nom_hz        = 50.0f,
    .f_line_min_hz        = 45.0f,
    .f_line_max_hz        = 66.0f,
    .vpk_lpf_hz           = 10.0f,
    .omega_lpf_hz         = 5.0f,
    .pll_lock_tol         = 0.02f,
    .v_pk_min_v           = 40.0f,
    .kb_per_v             = 8.0e-4f,
    .cfly_dmax            = 0.03f,
    .precharge_tol_v      = 10.0f,
    .precharge_debounce   = 64.0f,
    .cfly_fault_v         = 40.0f,
    .v_bus_min_enable_v   = 240.0f,
    .notch_zeta           = 0.35f,
    .kpv_w_per_v          = 54.287f,
    .kiv_w_per_vs         = 852.73f,
    .p_cmd_max_w          = 6400.0f,
    .vbus_ff_lpf_hz       = 2000.0f,
    .shed_enter_frac      = 0.22f,
    .shed_exit_frac       = 0.27f,
    .sr_shed_enter_frac   = 0.12f,
    .sr_shed_exit_frac    = 0.15f,
    .llc_burst_enter_frac = 0.12f,
    .llc_burst_exit_frac  = 0.15f,
    .load_lpf_hz          = 5.0f,
    .mode_min_dwell_ms    = 20.0f,
    .ph2_bias_on_delay_ms = 2.0f,
    .ph2_share_ramp_ms    = 2.0f,
    .fast_unshed_frac     = 0.40f,
    .q_oss_eff_c          = 110.0e-9f,
    .dt_min_s             = 25.0e-9f,
    .dt_max_s             = 80.0e-9f,
    .dt_zvs_margin        = 1.3f,
    .vs_k_cell            = 0.5f,
    .coss_lut_i_max_a     = 6.0f,
    .dt_fixed_legacy_s    = 50.0e-9f,
    .zc_ramp_down_deg     = 2.5f,
    .zc_blank_pre_deg     = 1.5f,
    .zc_blank_post_deg    = 1.0f,
    .zc_softstart_end_deg = 2.5f,
    .az_settle_us         = 20.0f,
    .az_alpha             = 0.25f,
    .az_min_samples       = 3.0f,
    .az_max_offset_a      = 1.5f,
};
/* @@PFC_PARAMS_END@@ */

/* Powder-core L(|i_L|)/L0 at i_k = k * 38 A / 15, Magnetics Kool Mu 60u
 * 0077083A7, N = 38 (L0 = AL * N^2 = 83.1 nH * 1444 = 120.0 uH), identical to
 * the BOM model L/L0 = 1 / (1 + (H / 102.4 Oe)^1.24), H = 0.4 pi N i / l_e
 * = 4.4462 Oe/A * i (-42 % at 17.9 A, 35.0 % of L0 at 38 A). */
/* @@PFC_LI_LUT_BEGIN@@ */
static const float k_li_ratio_lut[PFC_LI_LUT_N] = {
    1.0000f, 0.9392f, 0.8673f, 0.7982f, 0.7346f, 0.6773f, 0.6260f, 0.5803f,
    0.5396f, 0.5031f, 0.4705f, 0.4412f, 0.4148f, 0.3909f, 0.3693f, 0.3496f,
};
/* @@PFC_LI_LUT_END@@ */

/* ------------------------------------------------------------------------- */
/*  Flash calibration record (written by factory ATE, CRC32 protected)       */
/* ------------------------------------------------------------------------- */
typedef struct {
    uint32_t magic;
    uint16_t version;
    uint16_t reserved;
    float    c_x_cal_f;                 /* ATE point 1: 230 V / 5 % load     */
    float    i_offset_a[PFC_N_PHASE];   /* ATE point 2: 20 % load seed value  */
    float    d_skew_cal[PFC_N_PHASE];   /* ATE point 2: 20 % load             */
    float    k_l_trim;                  /* ATE point 3: 100 % load H3 trim    */
    uint32_t crc32;
} PfcCal_t;

/* ------------------------------------------------------------------------- */
/*  Small helpers                                                            */
/* ------------------------------------------------------------------------- */
const PfcParams_t *Pfc_DefaultParams(void) { return &k_pfc_default_params; }

static inline float pfc_clampf(float x, float lo, float hi)
{
    return (x < lo) ? lo : ((x > hi) ? hi : x);
}
static inline float pfc_signf(float x) { return (x >= 0.0f) ? 1.0f : -1.0f; }
static inline float pfc_lpf_alpha(float fc_hz, float fs_hz)
{
    return 1.0f - expf(-PFC_TWO_PI * fc_hz / fs_hz);
}

/* ========================================================================= */
/*  [1] Frequency-adaptive SOGI-SPLL                                         */
/* ========================================================================= */
typedef struct {
    float ts, k, kp, ki_ts, w_nom, w_min, w_max, vpk_a, w_a, v_pk_min, lock_tol;
    float u1, u2, al1, al2, be1, be2;          /* SOGI states               */
    float theta, omega, omega_i, omega_filt;    /* PLL states                */
    float sin_theta, cos_theta, v_pk, v_alpha, v_beta, v_q_norm;
    uint32_t lock_cnt, lock_need;
    bool locked;
} SogiSpll_t;

void SogiSpll_Init(SogiSpll_t *s, const PfcParams_t *p)
{
    memset(s, 0, sizeof(*s));
    s->ts       = 1.0f / p->f_sw_hz;
    s->k        = p->sogi_k;
    s->kp       = p->pll_kp;
    s->ki_ts    = p->pll_ki * s->ts;
    s->w_nom    = PFC_TWO_PI * p->f_line_nom_hz;
    s->w_min    = PFC_TWO_PI * p->f_line_min_hz;
    s->w_max    = PFC_TWO_PI * p->f_line_max_hz;
    s->vpk_a    = pfc_lpf_alpha(p->vpk_lpf_hz, p->f_sw_hz);
    s->w_a      = pfc_lpf_alpha(p->omega_lpf_hz, p->f_sw_hz);
    s->v_pk_min = p->v_pk_min_v;
    s->lock_tol = p->pll_lock_tol;
    s->omega = s->omega_filt = s->w_nom;
    s->cos_theta = 1.0f;
    s->lock_need = (uint32_t)(0.05f * p->f_sw_hz); /* 50 ms in-tolerance */
}

void SogiSpll_Step(SogiSpll_t *s, float v_ac)
{
    /* SOGI-QSG, Tustin, coefficients re-evaluated every sample from the 5 Hz
     * low-passed PLL frequency (frequency-adaptive, decoupled from the fast
     * PLL dynamics so the SOGI and PLL poles do not interact). */
    const float wt  = s->omega_filt * s->ts;
    const float x   = 2.0f * s->k * wt;
    const float y   = wt * wt;
    const float inv = 1.0f / (x + y + 4.0f);
    const float b0  = x * inv;
    const float a1  = (8.0f - 2.0f * y) * inv;
    const float a2  = (x - y - 4.0f) * inv;
    const float qb0 = s->k * y * inv;

    const float alpha = b0 * (v_ac - s->u2) + a1 * s->al1 + a2 * s->al2;
    const float beta  = qb0 * (v_ac + 2.0f * s->u1 + s->u2) + a1 * s->be1 + a2 * s->be2;
    s->u2 = s->u1;   s->u1 = v_ac;
    s->al2 = s->al1; s->al1 = alpha;
    s->be2 = s->be1; s->be1 = beta;
    s->v_alpha = alpha;
    s->v_beta  = beta;   /* lags alpha by 90 deg: beta = -V cos(theta_g) */

    const float sn = sinf(s->theta);
    const float cs = cosf(s->theta);
    s->sin_theta = sn;
    s->cos_theta = cs;

    /* Park: v_q = V sin(theta_g - theta) -> amplitude-normalised phase error */
    const float amp = sqrtf(alpha * alpha + beta * beta);
    const float vq  = alpha * cs + beta * sn;
    const float e   = vq / fmaxf(amp, s->v_pk_min);
    s->v_q_norm = e;

    s->omega_i = pfc_clampf(s->omega_i + s->ki_ts * e, s->w_min - s->w_nom, s->w_max - s->w_nom);
    s->omega   = pfc_clampf(s->w_nom + s->kp * e + s->omega_i, s->w_min, s->w_max);
    s->omega_filt += s->w_a * (s->omega - s->omega_filt);
    s->v_pk       += s->vpk_a * (amp - s->v_pk);

    s->theta += s->omega * s->ts;
    if (s->theta >= PFC_TWO_PI) { s->theta -= PFC_TWO_PI; }
    if (s->theta < 0.0f)        { s->theta += PFC_TWO_PI; }

    if ((fabsf(e) < s->lock_tol) && (amp > s->v_pk_min)) {
        if (s->lock_cnt < s->lock_need) { s->lock_cnt++; }
    } else if (fabsf(e) > 4.0f * s->lock_tol) {
        s->lock_cnt = 0u;
    }
    s->locked = (s->lock_cnt >= s->lock_need);
}

/* ========================================================================= */
/*  [2] Zero-crossing auto-zero + DCM geometric current reconstruction       */
/* ========================================================================= */
typedef struct {
    float offset, acc, alpha, max_abs;
    uint32_t n, settle, settle_n, min_n, updates, rejects;
    bool was_quiet;
} AutoZero_t;

void AutoZero_Init(AutoZero_t *a, const PfcParams_t *p, float seed_offset)
{
    memset(a, 0, sizeof(*a));
    a->offset   = seed_offset;
    a->alpha    = p->az_alpha;
    a->max_abs  = p->az_max_offset_a;
    a->settle_n = (uint32_t)ceilf(p->az_settle_us * 1.0e-6f * p->f_sw_hz);
    a->min_n    = (uint32_t)p->az_min_samples;
}

/* quiet == true only while ZcSwap is in BLANK (all gates off, I_L == 0). */
void AutoZero_Step(AutoZero_t *a, float i_raw, bool quiet)
{
    if (quiet) {
        if (a->settle < a->settle_n) { a->settle++; }
        else { a->acc += i_raw; a->n++; }
    } else if (a->was_quiet) {
        if (a->n >= a->min_n) {
            const float mean = a->acc / (float)a->n;
            if (fabsf(mean) <= a->max_abs) {
                a->offset += a->alpha * (mean - a->offset);
                a->updates++;
            } else {
                a->rejects++;   /* sensor fault / not truly quiet: keep last */
            }
        }
        a->acc = 0.0f; a->n = 0u; a->settle = 0u;
    }
    a->was_quiet = quiet;
}

static inline float AutoZero_Correct(const AutoZero_t *a, float i_raw) { return i_raw - a->offset; }

/* m_abs = applied |v_sw| / v_bus. For the 3LFC cell the switch node toggles
 * between {0, Vbus/2} (m < 0.5) or {Vbus/2, Vbus} (m >= 0.5) at f_eff = 2 f_sw.
 * Returns the period-average current; *is_dcm reports the region. */
float DCM_CurrentReconstruct(float i_mid, float v_ac, float v_bus, float m_abs,
                             float l_eff, float t_eff, bool *is_dcm)
{
    const float va = fabsf(v_ac);
    float v_on, v_off, d1;
    *is_dcm = false;
    if (m_abs < 0.5f) {
        v_on = va;                 v_off = 0.5f * v_bus - va; d1 = 1.0f - 2.0f * m_abs;
    } else {
        v_on = va - 0.5f * v_bus;  v_off = v_bus - va;        d1 = 2.0f - 2.0f * m_abs;
    }
    if ((v_on <= 0.0f) || (v_off <= 0.0f) || (d1 <= 0.0f)) { return i_mid; }
    const float i_pk = v_on * d1 * t_eff / l_eff;
    const float d2   = d1 * v_on / v_off;
    if (((d1 + d2) >= 1.0f) || (fabsf(i_mid) >= 0.6f * i_pk)) { return i_mid; }
    *is_dcm = true;
    return pfc_signf(v_ac) * 0.5f * i_pk * (d1 + d2);
}

/* ========================================================================= */
/*  [3] Virtual C_X compensation                                             */
/* ========================================================================= */
static inline float VirtualCx_Comp(float omega, float c_x_cal, float v_pk, float cos_theta)
{
    return -omega * c_x_cal * v_pk * cos_theta;
}

/* ========================================================================= */
/*  [4] Clean-sine current reference + instantaneous v_ac duty feed-forward  */
/* ========================================================================= */
static inline float CleanSine_CurrentRef(float g_eq, float v_pk, float sin_theta, float i_cx_comp)
{
    return g_eq * v_pk * sin_theta + i_cx_comp;
}

static inline float InstVac_DutyFF(float v_ac_inst, float v_bus_filt)
{
    return pfc_clampf(1.0f - fabsf(v_ac_inst) / fmaxf(v_bus_filt, 1.0f), 0.0f, 1.0f);
}

/* ========================================================================= */
/*  [5] PI + multi-resonant PR (1f,3f,5f,7f,9f)                              */
/* ========================================================================= */
/* Delta-coefficient biquad: al1 = a1 + 2, al2 = a2 - 1 are stored instead of
 * a1 ~ -2, a2 ~ +1. FP32 then keeps ~7 significant digits on the pole
 * placement (direct a1 in FP32 mis-tunes a 50 Hz resonator by ~0.3 Hz). */
typedef struct { float b0, al1, al2, x1, x2, y1, y2; } PrRes_t;

typedef struct {
    PrRes_t res[PFC_N_HARM];
    float kr[PFC_N_HARM];
    float wc, ts, ki_ts, u_max, integ_max, res_y_max;
    float integ, u, omega_design;
    bool saturated, harm_enable;
} MrPr_t;

void MrPr_Reset(MrPr_t *c)
{
    for (int h = 0; h < PFC_N_HARM; h++) {
        c->res[h].x1 = c->res[h].x2 = c->res[h].y1 = c->res[h].y2 = 0.0f;
    }
    c->integ = 0.0f; c->u = 0.0f; c->saturated = false;
}

/* Background task: frequency-adaptive pre-warped Tustin design (double). */
void MrPr_Design(MrPr_t *c, float omega_line)
{
    const double ts = (double)c->ts, wc = (double)c->wc;
    for (int h = 0; h < PFC_N_HARM; h++) {
        const double wh = (double)(2 * h + 1) * (double)omega_line;
        const double K  = wh / tan(0.5 * wh * ts);
        const double a0 = K * K + 2.0 * wc * K + wh * wh;
        c->res[h].b0  = (float)((double)c->kr[h] * 2.0 * wc * K / a0);
        c->res[h].al1 = (float)((4.0 * wh * wh + 4.0 * wc * K) / a0);
        c->res[h].al2 = (float)(-4.0 * wc * K / a0);
    }
    c->omega_design = omega_line;
}

void MrPr_Init(MrPr_t *c, const PfcParams_t *p)
{
    memset(c, 0, sizeof(*c));
    c->ts = 1.0f / p->f_sw_hz;
    c->wc = p->pr_wc_rad_s;
    c->ki_ts = p->ki * c->ts;
    c->u_max = p->u_max;
    c->integ_max = p->integ_max;
    c->res_y_max = p->res_y_max;
    for (int h = 0; h < PFC_N_HARM; h++) { c->kr[h] = p->kr[h]; }
    c->harm_enable = true;
    MrPr_Design(c, PFC_TWO_PI * p->f_line_nom_hz);
}

/* err in A, kp_eff in 1/A (already L(i)- and Vbus-scheduled); returns the
 * normalised inductor-voltage command u = v_L / V_bus. */
float MrPr_Step(MrPr_t *c, float err, float kp_eff)
{
    float y_sum = 0.0f;
    for (int h = 0; h < PFC_N_HARM; h++) {
        PrRes_t *r = &c->res[h];
        const float x = (h == 0 || c->harm_enable) ? err : 0.0f;
        float y = r->b0 * (x - r->x2) + (r->y1 - r->y2) + r->y1 - r->al1 * r->y1 - r->al2 * r->y2;
        y = pfc_clampf(y, -c->res_y_max, c->res_y_max);
        r->x2 = r->x1; r->x1 = x;
        r->y2 = r->y1; r->y1 = y;
        y_sum += y;
    }
    const float integ_c = pfc_clampf(c->integ + c->ki_ts * err, -c->integ_max, c->integ_max);
    const float u_unsat = kp_eff * err + integ_c + y_sum;
    const float u = pfc_clampf(u_unsat, -c->u_max, c->u_max);
    c->saturated = (u != u_unsat);
    /* conditional integration: only integrate if it drives out of saturation */
    if ((!c->saturated) || ((u_unsat > u) && (err < 0.0f)) || ((u_unsat < u) && (err > 0.0f))) {
        c->integ = integ_c;
    }
    c->u = u;
    return u;
}

/* ========================================================================= */
/*  [6] Powder-core L(|i_L|) gain scheduler                                  */
/* ========================================================================= */
/* k_trim (ATE point 3) scales the roll-off depth: r' = 1 - k (1 - r_lut). */
float PowderCore_LiRatio(float i_abs, float i_max, float k_trim)
{
    const float step = i_max / (float)(PFC_LI_LUT_N - 1);
    float r;
    if (i_abs >= i_max) {
        r = k_li_ratio_lut[PFC_LI_LUT_N - 1];
    } else {
        const float xf = fmaxf(i_abs, 0.0f) / step;
        const int   ix = (int)xf;
        const float fr = xf - (float)ix;
        r = k_li_ratio_lut[ix] + fr * (k_li_ratio_lut[ix + 1] - k_li_ratio_lut[ix]);
    }
    return pfc_clampf(1.0f - k_trim * (1.0f - r), 0.20f, 1.0f);
}

/* ========================================================================= */
/*  [7] Nonlinear C_oss dead-time & volt-second LUT + ZC soft swap           */
/* ========================================================================= */
typedef struct {
    float di, inv_di, i_max, q, dt_min, dt_max, margin, k_vs;
    float dt_s[PFC_COSS_LUT_N];
    float dm[PFC_COSS_LUT_N];
} CossLut_t;

float Coss_AdaptiveDeadtime(float i_abs, float q, float margin, float dt_min, float dt_max)
{
    return pfc_clampf(margin * q / fmaxf(i_abs, 1.0e-3f), dt_min, dt_max);
}

/* Volt-second time error per switching edge.
 * Region A (t_tr = Q/|i| <= t_dt): node completes -> t_err = t_dt - t_tr/2.
 * Region B (t_tr >  t_dt): partial swing    -> t_err = t_dt^2 / (2 t_tr).
 * Both equal t_dt/2 at t_tr = t_dt (C0-continuous), t_err -> 0 as |i| -> 0. */
float Coss_TimeError(float i_abs, float q, float t_dt)
{
    if (i_abs <= 0.0f) { return 0.0f; }
    const float t_tr = q / i_abs;
    return (t_tr <= t_dt) ? (t_dt - 0.5f * t_tr) : (0.5f * t_dt * t_dt / t_tr);
}

void CossLut_Build(CossLut_t *L, const PfcParams_t *p)
{
    L->i_max  = p->coss_lut_i_max_a;
    L->di     = L->i_max / (float)(PFC_COSS_LUT_N - 1);
    L->inv_di = 1.0f / L->di;
    L->q      = p->q_oss_eff_c;
    L->dt_min = p->dt_min_s;
    L->dt_max = p->dt_max_s;
    L->margin = p->dt_zvs_margin;
    L->k_vs   = p->vs_k_cell * 2.0f * p->f_sw_hz;    /* per-unit of V_bus */
    for (int k = 0; k < PFC_COSS_LUT_N; k++) {
        const float i  = (float)k * L->di;
        const float dt = Coss_AdaptiveDeadtime(i, L->q, L->margin, L->dt_min, L->dt_max);
        L->dt_s[k] = dt;
        L->dm[k]   = L->k_vs * Coss_TimeError(i, L->q, dt);
    }
}

void CossLut_Lookup(const CossLut_t *L, float i_abs, float *dt_s, float *dm_abs)
{
    if (i_abs >= L->i_max) {
        const float dt = Coss_AdaptiveDeadtime(i_abs, L->q, L->margin, L->dt_min, L->dt_max);
        *dt_s = dt;
        *dm_abs = L->k_vs * Coss_TimeError(i_abs, L->q, dt);
        return;
    }
    const float xf = fmaxf(i_abs, 0.0f) * L->inv_di;
    const int   ix = (int)xf;
    const float fr = xf - (float)ix;
    *dt_s   = L->dt_s[ix] + fr * (L->dt_s[ix + 1] - L->dt_s[ix]);
    *dm_abs = L->dm[ix]   + fr * (L->dm[ix + 1]   - L->dm[ix]);
}

typedef enum { ZC_ACTIVE = 0, ZC_RAMP_DOWN = 1, ZC_BLANK = 2, ZC_SOFTSTART = 3 } ZcState_t;

typedef struct {
    ZcState_t state;
    float rd, bpre, bpost, ss, weight;
    bool slow_leg_pos, gates_on, sync_rect_on, quiet;
    uint32_t handovers, safety_blanks;
} ZcSwap_t;

void ZcSwap_Init(ZcSwap_t *z, const PfcParams_t *p)
{
    memset(z, 0, sizeof(*z));
    z->rd    = p->zc_ramp_down_deg * PFC_DEG2RAD;
    z->bpre  = p->zc_blank_pre_deg * PFC_DEG2RAD;
    z->bpost = p->zc_blank_post_deg * PFC_DEG2RAD;
    z->ss    = p->zc_softstart_end_deg * PFC_DEG2RAD;
    z->state = ZC_BLANK;
    z->slow_leg_pos = true;
}

/* theta in [0, 2pi) from the SPLL (voltage phase). */
void ZcSwap_Step(ZcSwap_t *z, float theta, bool pll_locked)
{
    bool pol_after;
    float phi;
    if (theta < 0.5f * PFC_PI)      { phi = theta;              pol_after = true;  }
    else if (theta < 1.5f * PFC_PI) { phi = theta - PFC_PI;     pol_after = false; }
    else                            { phi = theta - PFC_TWO_PI; pol_after = true;  }
    const bool pol_now = (phi >= 0.0f) ? pol_after : !pol_after;

    ZcState_t tgt;
    if ((phi >= -z->rd) && (phi < -z->bpre))       { tgt = ZC_RAMP_DOWN; }
    else if ((phi >= -z->bpre) && (phi < z->bpost)) { tgt = ZC_BLANK; }
    else if ((phi >= z->bpost) && (phi < z->ss))    { tgt = ZC_SOFTSTART; }
    else                                            { tgt = ZC_ACTIVE; }

    ZcState_t nxt = z->state;
    if (!pll_locked) {
        nxt = ZC_BLANK;
    } else {
        switch (z->state) {
        case ZC_ACTIVE:
            if (z->slow_leg_pos != pol_now)  { nxt = ZC_BLANK; z->safety_blanks++; }
            else if (tgt == ZC_RAMP_DOWN)    { nxt = ZC_RAMP_DOWN; }
            else if (tgt == ZC_BLANK)        { nxt = ZC_BLANK; }
            break;
        case ZC_RAMP_DOWN:
            if ((tgt == ZC_BLANK) || (tgt == ZC_SOFTSTART) || (z->slow_leg_pos != pol_now)) { nxt = ZC_BLANK; }
            break;
        case ZC_BLANK:
            /* (re)start only inside the post-ZC soft window: a PWM start or a
             * PLL phase jump never enters ACTIVE mid half-cycle */
            if (tgt == ZC_SOFTSTART) { nxt = ZC_SOFTSTART; }
            break;
        case ZC_SOFTSTART:
        default:
            if (z->slow_leg_pos != pol_now) { nxt = ZC_BLANK; z->safety_blanks++; }
            else if (tgt == ZC_ACTIVE)      { nxt = ZC_ACTIVE; z->handovers++; }
            break;
        }
    }
    /* slow (line-frequency) leg is only ever commutated while fully blanked */
    if (nxt == ZC_BLANK) { z->slow_leg_pos = pol_now; }
    z->state = nxt;

    switch (nxt) {
    case ZC_RAMP_DOWN:
        z->weight = pfc_clampf((-z->bpre - phi) / (z->rd - z->bpre), 0.0f, 1.0f);
        break;
    case ZC_BLANK:
        z->weight = 0.0f;
        break;
    case ZC_SOFTSTART: {
        const float xr = pfc_clampf((phi - z->bpost) / (z->ss - z->bpost), 0.0f, 1.0f);
        z->weight = fmaxf(z->weight, xr * xr);   /* monotonic, quadratic */
        break;
    }
    case ZC_ACTIVE:
    default:
        z->weight = 1.0f;
        break;
    }
    z->gates_on     = pll_locked && (nxt != ZC_BLANK);
    z->sync_rect_on = pll_locked && (nxt != ZC_BLANK);
    z->quiet        = (nxt == ZC_BLANK);
}

/* ========================================================================= */
/*  [8] C_fly balancer, 2f notch, voltage loop, mode manager, interlock      */
/* ========================================================================= */
/* Carrier pair A gets d + delta, pair B gets d - delta (180 deg shifted). */
float CflyBalancer_Delta(float kb, float i_l_sign_src, float v_bus, float v_cfly,
                         float d_skew_cal, float dmax)
{
    const float s = (fabsf(i_l_sign_src) < 0.2f) ? 0.0f : pfc_signf(i_l_sign_src);
    return pfc_clampf(kb * s * (0.5f * v_bus - v_cfly), -dmax, dmax) + d_skew_cal;
}

typedef struct { float b0, b1, b2, a1, a2, z1, z2, zeta, ts, w_design; } Notch2f_t;

/* Pre-warped Tustin notch at 2*omega_line (100 / 120 Hz), executed at 10 kHz. */
void Notch2f_Design(Notch2f_t *n, float omega_line)
{
    const double wn = 2.0 * (double)omega_line;
    const double K  = wn / tan(0.5 * wn * (double)n->ts);
    const double z  = (double)n->zeta;
    const double a0 = K * K + 2.0 * z * wn * K + wn * wn;
    n->b0 = (float)((K * K + wn * wn) / a0);
    n->b1 = (float)(2.0 * (wn * wn - K * K) / a0);
    n->b2 = n->b0;
    n->a1 = n->b1;
    n->a2 = (float)((K * K - 2.0 * z * wn * K + wn * wn) / a0);
    n->w_design = omega_line;
}

void Notch2f_Init(Notch2f_t *n, const PfcParams_t *p)
{
    memset(n, 0, sizeof(*n));
    n->zeta = p->notch_zeta;
    n->ts = 1.0f / p->f_vloop_hz;
    Notch2f_Design(n, PFC_TWO_PI * p->f_line_nom_hz);
}

/* Transposed direct form II. */
float Notch2f_Step(Notch2f_t *n, float x)
{
    const float y = n->b0 * x + n->z1;
    n->z1 = n->b1 * x - n->a1 * y + n->z2;
    n->z2 = n->b2 * x - n->a2 * y;
    return y;
}

void Notch2f_Preload(Notch2f_t *n, float x_dc)
{
    /* steady state for a DC input: y = x */
    n->z2 = (n->b2 - n->a2) * x_dc;
    n->z1 = (n->b1 - n->a1) * x_dc + n->z2;
}

typedef struct { float kp, ki_ts, integ, p_max, p_cmd; } VLoop_t;

void VLoop_Init(VLoop_t *v, const PfcParams_t *p)
{
    memset(v, 0, sizeof(*v));
    v->kp = p->kpv_w_per_v;
    v->ki_ts = p->kiv_w_per_vs / p->f_vloop_hz;
    v->p_max = p->p_cmd_max_w;
}

float VLoop_Step(VLoop_t *v, float v_err, float p_ff)
{
    const float integ_c = pfc_clampf(v->integ + v->ki_ts * v_err, -v->p_max, v->p_max);
    const float p_unsat = v->kp * v_err + integ_c + p_ff;
    const float p = pfc_clampf(p_unsat, 0.0f, v->p_max);
    const bool sat = (p != p_unsat);
    if ((!sat) || ((p_unsat > p) && (v_err < 0.0f)) || ((p_unsat < p) && (v_err > 0.0f))) {
        v->integ = integ_c;
    }
    v->p_cmd = p;
    return p;
}

typedef struct {
    float lpf_a, frac_filt;
    uint32_t dwell_min, bias_delay;
    uint32_t dwell_ph, dwell_sr, dwell_llc, bias_timer;
    uint32_t n_tr_ph, n_tr_sr, n_tr_llc;
    uint8_t n_phase_target;
    bool ph2_bias_en, sr_half_shed, llc_burst_en, pfc_continuous;
} ModeMgr_t;

void ModeMgr_Init(ModeMgr_t *m, const PfcParams_t *p, float initial_load_frac)
{
    memset(m, 0, sizeof(*m));
    m->lpf_a      = pfc_lpf_alpha(p->load_lpf_hz, p->f_slow_hz);
    m->dwell_min  = (uint32_t)(p->mode_min_dwell_ms * 1.0e-3f * p->f_slow_hz + 0.5f);
    m->bias_delay = (uint32_t)(p->ph2_bias_on_delay_ms * 1.0e-3f * p->f_slow_hz + 0.5f);
    m->frac_filt  = initial_load_frac;
    const bool two = (initial_load_frac >= 0.5f * (p->shed_enter_frac + p->shed_exit_frac));
    m->n_phase_target = two ? 2u : 1u;
    m->ph2_bias_en    = two;
    m->sr_half_shed   = (initial_load_frac < 0.5f * (p->sr_shed_enter_frac + p->sr_shed_exit_frac));
    m->llc_burst_en   = (initial_load_frac < 0.5f * (p->llc_burst_enter_frac + p->llc_burst_exit_frac));
    m->pfc_continuous = true;
    m->dwell_ph = m->dwell_sr = m->dwell_llc = m->dwell_min;
}

/* 1 kHz background task. p_load_w: bus load estimate (LLC Vout*Iout / eta). */
void ModeMgr_Step(ModeMgr_t *m, const PfcParams_t *p, float p_load_w)
{
    const float raw = p_load_w / p->p_rated_w;
    m->frac_filt += m->lpf_a * (raw - m->frac_filt);
    const float f = m->frac_filt;
    const bool fast = (raw > p->fast_unshed_frac);   /* load-step bypass */
    if (m->dwell_ph  < 0xFFFFFFF0u) { m->dwell_ph++; }
    if (m->dwell_sr  < 0xFFFFFFF0u) { m->dwell_sr++; }
    if (m->dwell_llc < 0xFFFFFFF0u) { m->dwell_llc++; }

    /* Phase shedding: <22 % -> 1-ph + Phase-2 driver bias OFF, >27 % -> 2-ph */
    if (m->n_phase_target == 2u) {
        if ((f < p->shed_enter_frac) && (m->dwell_ph >= m->dwell_min) && !fast) {
            m->n_phase_target = 1u; m->ph2_bias_en = false;
            m->dwell_ph = 0u; m->n_tr_ph++;
        }
    } else {
        if (!m->ph2_bias_en) {
            if (((f > p->shed_exit_frac) && (m->dwell_ph >= m->dwell_min)) || fast) {
                m->ph2_bias_en = true; m->bias_timer = 0u;   /* bias first */
            }
        } else {
            m->bias_timer++;
            if (m->bias_timer >= m->bias_delay) {
                m->n_phase_target = 2u; m->dwell_ph = 0u; m->n_tr_ph++;
            }
        }
    }
    /* SR gate-drive shedding: <12 % half the SR MOSFETs gated, >15 % all */
    if (!m->sr_half_shed) {
        if ((f < p->sr_shed_enter_frac) && (m->dwell_sr >= m->dwell_min) && !fast) {
            m->sr_half_shed = true; m->dwell_sr = 0u; m->n_tr_sr++;
        }
    } else if (((f > p->sr_shed_exit_frac) && (m->dwell_sr >= m->dwell_min)) || fast) {
        m->sr_half_shed = false; m->dwell_sr = 0u; m->n_tr_sr++;
    }
    /* LLC hybrid burst (rear stage only): <10 % enter, >13 % exit */
    if (!m->llc_burst_en) {
        if ((f < p->llc_burst_enter_frac) && (m->dwell_llc >= m->dwell_min) && !fast) {
            m->llc_burst_en = true; m->dwell_llc = 0u; m->n_tr_llc++;
        }
    } else if (((f > p->llc_burst_exit_frac) && (m->dwell_llc >= m->dwell_min)) || fast) {
        m->llc_burst_en = false; m->dwell_llc = 0u; m->n_tr_llc++;
    }
    m->pfc_continuous = true;   /* invariant: the PFC front end NEVER bursts */
}

typedef struct {
    uint32_t ok_cnt[PFC_N_PHASE], debounce;
    float tol, fault_v, vmin;
    bool permit[PFC_N_PHASE], fault_latched;
} PrechargeIlk_t;

void Precharge_Init(PrechargeIlk_t *k, const PfcParams_t *p)
{
    memset(k, 0, sizeof(*k));
    k->debounce = (uint32_t)p->precharge_debounce;
    k->tol = p->precharge_tol_v;
    k->fault_v = p->cfly_fault_v;
    k->vmin = p->v_bus_min_enable_v;
}

/* Called every ISR. A phase may switch only after |V_cfly - Vbus/2| < 10 V for
 * 'debounce' consecutive samples; a permitted phase that exceeds 40 V latches. */
void Precharge_Step(PrechargeIlk_t *k, float v_bus, const float v_cfly[PFC_N_PHASE],
                    const bool phase_active[PFC_N_PHASE])
{
    for (int ph = 0; ph < PFC_N_PHASE; ph++) {
        const float err = fabsf(v_cfly[ph] - 0.5f * v_bus);
        if (k->permit[ph]) {
            if (phase_active[ph] && (err > k->fault_v)) {
                k->fault_latched = true;
            }
            if (!phase_active[ph]) {   /* shed phase floats: re-qualify later */
                k->permit[ph] = false; k->ok_cnt[ph] = 0u;
            }
        } else if ((err < k->tol) && (v_bus > k->vmin)) {
            if (++k->ok_cnt[ph] >= k->debounce) { k->permit[ph] = true; }
        } else {
            k->ok_cnt[ph] = 0u;
        }
    }
    if (k->fault_latched) {
        for (int ph = 0; ph < PFC_N_PHASE; ph++) { k->permit[ph] = false; }
    }
}

/* ========================================================================= */
/*  Calibration record: CRC32 + range validation                             */
/* ========================================================================= */
uint32_t Pfc_Crc32(const void *data, size_t len)
{
    const uint8_t *b = (const uint8_t *)data;
    uint32_t crc = 0xFFFFFFFFu;
    for (size_t i = 0; i < len; i++) {
        crc ^= b[i];
        for (int k = 0; k < 8; k++) {
            crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
        }
    }
    return ~crc;
}

void PfcCal_Default(PfcCal_t *c, const PfcParams_t *p)
{
    memset(c, 0, sizeof(*c));
    c->magic = PFC_CAL_MAGIC;
    c->version = PFC_CAL_VERSION;
    c->c_x_cal_f = p->c_x_nom_f;
    c->k_l_trim = 1.0f;
}

void PfcCal_Seal(PfcCal_t *c) { c->crc32 = Pfc_Crc32(c, offsetof(PfcCal_t, crc32)); }

/* ATE tolerance windows (03_*.md Sec. 7): reject -> fall back to defaults. */
bool PfcCal_Validate(const PfcCal_t *c, const PfcParams_t *p)
{
    if ((c->magic != PFC_CAL_MAGIC) || (c->version != PFC_CAL_VERSION)) { return false; }
    if (Pfc_Crc32(c, offsetof(PfcCal_t, crc32)) != c->crc32) { return false; }
    if (!(c->c_x_cal_f >= 0.5f * p->c_x_nom_f && c->c_x_cal_f <= 1.5f * p->c_x_nom_f)) { return false; }
    for (int ph = 0; ph < PFC_N_PHASE; ph++) {
        if (!(fabsf(c->i_offset_a[ph]) <= p->az_max_offset_a)) { return false; }
        if (!(fabsf(c->d_skew_cal[ph]) <= 0.01f)) { return false; }
    }
    if (!(c->k_l_trim >= 0.85f && c->k_l_trim <= 1.15f)) { return false; }   /* PM verified to 1.15 */
    return true;
}

/* ATE point 1 (230 V / 5 %): Q1 > 0 = fundamental current LEADS (under-comp). */
float Ate_CxTrim(float c_x_old, float q1_var_leading, float v1_rms, float f_line_hz)
{
    const float w = PFC_TWO_PI * f_line_hz;
    return c_x_old + q1_var_leading / (w * v1_rms * v1_rms);
}

/* ATE point 2 (20 %): dv_half = mean(Vcfly - Vbus/2 | i>0) - mean(... | i<0).
 * Equilibrium of dVc/dt = 2|i| kb e/C + 2 i s/C gives dv_half = 2 s / kb. */
float Ate_SkewTrim(float d_skew_old, float kb, float dv_half_v)
{
    return d_skew_old - 0.5f * kb * dv_half_v;
}

/* ATE point 3 (100 %): least-squares parabola through (k_trim, iTHD) points. */
float Ate_ParabolaMin(const float *k, const float *thd, int n, float k_lo, float k_hi)
{
    double s0 = 0, s1 = 0, s2 = 0, s3 = 0, s4 = 0, t0 = 0, t1 = 0, t2 = 0;
    for (int i = 0; i < n; i++) {
        const double x = (double)k[i], y = (double)thd[i];
        s0 += 1.0; s1 += x; s2 += x * x; s3 += x * x * x; s4 += x * x * x * x;
        t0 += y; t1 += x * y; t2 += x * x * y;
    }
    /* normal equations [s4 s3 s2; s3 s2 s1; s2 s1 s0] [a b c]' = [t2 t1 t0]' */
    const double det = s4 * (s2 * s0 - s1 * s1) - s3 * (s3 * s0 - s1 * s2) + s2 * (s3 * s1 - s2 * s2);
    if (fabs(det) < 1e-30) { return 1.0f; }
    const double a = (t2 * (s2 * s0 - s1 * s1) - s3 * (t1 * s0 - s1 * t0) + s2 * (t1 * s1 - s2 * t0)) / det;
    const double b = (s4 * (t1 * s0 - t0 * s1) - t2 * (s3 * s0 - s1 * s2) + s2 * (s3 * t0 - t1 * s2)) / det;
    if (a <= 0.0) { return 1.0f; }   /* not convex -> keep nominal */
    return pfc_clampf((float)(-b / (2.0 * a)), k_lo, k_hi);
}

/* ========================================================================= */
/*  Top level: 70 kHz ISR + 1 kHz background                                 */
/* ========================================================================= */
typedef struct {
    float v_ac;                     /* line voltage, signed (V)              */
    float v_bus;                    /* bus voltage (V)                       */
    float i_l_raw[PFC_N_PHASE];     /* inductor current incl. offset (A)     */
    float v_cfly[PFC_N_PHASE];      /* flying-cap voltages (V)               */
    float p_load_ff_w;              /* bus load estimate from LLC side (W)   */
} PfcAdc_t;

typedef struct {
    float duty_a[PFC_N_PHASE];      /* boost duty, carrier pair A (0..1)     */
    float duty_b[PFC_N_PHASE];      /* boost duty, carrier pair B (0..1)     */
    float dead_time_s;              /* HRPWM dead-band (shared)              */
    bool  gate_en[PFC_N_PHASE];
    bool  sync_rect_on;             /* false -> diode emulation (ZC ramps)   */
    bool  slow_leg_pos;             /* slow leg state = line polarity        */
    bool  ph2_driver_bias_en;       /* Phase-2 isolated driver supply        */
    bool  sr_half_shed;             /* to LLC/SR controller                  */
    bool  llc_burst_en;             /* to LLC controller (decoupled)         */
    bool  pfc_running;
} PfcPwmCmd_t;

typedef struct {
    bool virtual_cx, harm_pr, autozero, li_sched, coss_lut, inst_vac_ff, notch;
} PfcFeatures_t;

typedef struct {
    const PfcParams_t *p;
    PfcCal_t cal;
    PfcFeatures_t feat;
    SogiSpll_t spll;
    AutoZero_t az[PFC_N_PHASE];
    MrPr_t pr[PFC_N_PHASE];
    CossLut_t coss;
    ZcSwap_t zc;
    Notch2f_t notch;
    VLoop_t vloop;
    ModeMgr_t mode;
    PrechargeIlk_t ilk;
    float ts, vbus_ff_a, v_bus_ff, v_bus_ref, vacc, p_cmd, g_eq;
    float i_ref_total, i_cx, kp_eff, dt_s, dm, ph2_share, share_step;
    float i_meas[PFC_N_PHASE], u[PFC_N_PHASE], m_signed[PFC_N_PHASE];
    uint32_t isr_count, vdiv, vcnt, bias_ready_cnt;
    bool running, ph2_was_on;
} PfcCore_t;

void PfcCore_Init(PfcCore_t *c, const PfcParams_t *p, const PfcCal_t *cal_flash, float initial_load_frac)
{
    memset(c, 0, sizeof(*c));
    c->p = p;
    if ((cal_flash != NULL) && PfcCal_Validate(cal_flash, p)) { c->cal = *cal_flash; }
    else { PfcCal_Default(&c->cal, p); PfcCal_Seal(&c->cal); }
    c->feat = (PfcFeatures_t){ true, true, true, true, true, true, true };
    c->ts = 1.0f / p->f_sw_hz;
    SogiSpll_Init(&c->spll, p);
    for (int ph = 0; ph < PFC_N_PHASE; ph++) {
        AutoZero_Init(&c->az[ph], p, c->cal.i_offset_a[ph]);
        MrPr_Init(&c->pr[ph], p);
    }
    CossLut_Build(&c->coss, p);
    ZcSwap_Init(&c->zc, p);
    Notch2f_Init(&c->notch, p);
    VLoop_Init(&c->vloop, p);
    ModeMgr_Init(&c->mode, p, initial_load_frac);
    Precharge_Init(&c->ilk, p);
    c->vbus_ff_a  = pfc_lpf_alpha(p->vbus_ff_lpf_hz, p->f_sw_hz);
    c->v_bus_ref  = p->v_bus_ref_v;
    c->v_bus_ff   = p->v_bus_ref_v;
    c->vdiv       = (uint32_t)(p->f_sw_hz / p->f_vloop_hz + 0.5f);
    c->share_step = 0.5f / (p->ph2_share_ramp_ms * 1.0e-3f * p->f_sw_hz);
    c->ph2_share  = (c->mode.n_phase_target == 2u) ? 0.5f : 0.0f;
    Notch2f_Preload(&c->notch, p->v_bus_ref_v);
}

/* 1 kHz background: frequency-adaptive redesigns + Ruby mode manager. */
void PfcCore_Background(PfcCore_t *c, float p_load_w)
{
    const float w = c->spll.omega_filt;
    for (int ph = 0; ph < PFC_N_PHASE; ph++) {
        c->pr[ph].harm_enable = c->feat.harm_pr;
        if (fabsf(w - c->pr[ph].omega_design) > 0.1f) { MrPr_Design(&c->pr[ph], w); }
    }
    if (fabsf(w - c->notch.w_design) > 0.1f) { Notch2f_Design(&c->notch, w); }
    ModeMgr_Step(&c->mode, c->p, p_load_w);
    /* adaptive bus reference: 400 V nominal; above ~265 VAC the 2f-ripple
     * valley must stay above the line peak: Vpk + Vripple(P) + margin */
    const float v_rip = c->p_cmd / (2.0f * fmaxf(w, 1.0f) * c->p->c_bus_f * fmaxf(c->v_bus_ref, 1.0f));
    c->v_bus_ref = pfc_clampf(c->spll.v_pk + v_rip + c->p->v_bus_margin_v, c->p->v_bus_ref_v, c->p->v_bus_max_v);
}

void PfcCore_Isr(PfcCore_t *c, const PfcAdc_t *adc, PfcPwmCmd_t *out)
{
    const PfcParams_t *p = c->p;
    c->isr_count++;

    /* [1] SPLL + [7b] ZC handover state machine */
    SogiSpll_Step(&c->spll, adc->v_ac);
    ZcSwap_Step(&c->zc, c->spll.theta, c->spll.locked);
    c->v_bus_ff += c->vbus_ff_a * (adc->v_bus - c->v_bus_ff);

    /* [2] auto-zero (only inside the blanked ZC quiet window) */
    for (int ph = 0; ph < PFC_N_PHASE; ph++) {
        if (c->feat.autozero) { AutoZero_Step(&c->az[ph], adc->i_l_raw[ph], c->zc.quiet); }
        c->i_meas[ph] = AutoZero_Correct(&c->az[ph], adc->i_l_raw[ph]);
    }

    /* [8] voltage loop, decimated to 10 kHz, 2f notch */
    c->vacc += adc->v_bus;
    if (++c->vcnt >= c->vdiv) {
        const float vavg = c->vacc / (float)c->vcnt;
        const float vf = c->feat.notch ? Notch2f_Step(&c->notch, vavg) : vavg;
        c->vacc = 0.0f; c->vcnt = 0u;
        c->p_cmd = c->running ? VLoop_Step(&c->vloop, c->v_bus_ref - vf, adc->p_load_ff_w) : 0.0f;
    }

    /* [3][4] clean-sine reference with virtual C_X */
    const float vpk = fmaxf(c->spll.v_pk, p->v_pk_min_v);
    c->g_eq = 2.0f * c->p_cmd / (vpk * vpk);
    c->i_cx = c->feat.virtual_cx ? VirtualCx_Comp(c->spll.omega, c->cal.c_x_cal_f, vpk, c->spll.cos_theta) : 0.0f;
    c->i_ref_total = c->running ? CleanSine_CurrentRef(c->g_eq, vpk, c->spll.sin_theta, c->i_cx) : 0.0f;

    /* interlock & phase-2 share ramp (bias settle -> pre-charge check -> ramp) */
    const bool ph2_req = (c->mode.n_phase_target == 2u);
    const bool active[PFC_N_PHASE] = { true, c->mode.ph2_bias_en || (c->ph2_share > 0.0f) };
    Precharge_Step(&c->ilk, adc->v_bus, adc->v_cfly, active);
    c->running = c->spll.locked && c->ilk.permit[0] && !c->ilk.fault_latched;
    const float share_tgt = (ph2_req && c->ilk.permit[1]) ? 0.5f : 0.0f;
    if (c->ph2_share < share_tgt) { c->ph2_share = fminf(c->ph2_share + c->share_step, share_tgt); }
    else if (c->ph2_share > share_tgt) { c->ph2_share = fmaxf(c->ph2_share - c->share_step, share_tgt); }
    const bool ph2_on = (c->ph2_share > 0.0f) && c->ilk.permit[1];
    if (ph2_on && !c->ph2_was_on) { MrPr_Reset(&c->pr[1]); }
    c->ph2_was_on = ph2_on;
    const float share[PFC_N_PHASE] = { 1.0f - c->ph2_share, c->ph2_share };

    /* [6] L(i) gain schedule and [7a] C_oss LUT (on the noise-free reference) */
    const float i_ph_ref_abs = fabsf(c->i_ref_total * share[0]);
    const float lr = c->feat.li_sched ? PowderCore_LiRatio(i_ph_ref_abs, p->i_lut_max_a, c->cal.k_l_trim) : 1.0f;
    c->kp_eff = p->kp0 * lr;
    /* bus-voltage normalisation of the WHOLE controller output (P, I and R
     * paths) keeps the loop gain invariant from 400 V to 460 V */
    const float vnorm = p->v_bus_ref_v / fmaxf(c->v_bus_ff, 100.0f);
    if (c->feat.coss_lut) {
        CossLut_Lookup(&c->coss, i_ph_ref_abs, &c->dt_s, &c->dm);
    } else {   /* legacy: fixed dead time, fixed full compensation */
        c->dt_s = p->dt_fixed_legacy_s;
        c->dm = c->coss.k_vs * p->dt_fixed_legacy_s;
    }

    /* [4] duty feed-forward */
    const float d_ff = c->feat.inst_vac_ff ? InstVac_DutyFF(adc->v_ac, c->v_bus_ff)
                                           : InstVac_DutyFF(vpk * c->spll.sin_theta, c->v_bus_ff);
    const float sgn_v = c->feat.inst_vac_ff ? pfc_signf(adc->v_ac) : pfc_signf(c->spll.sin_theta);
    const float pol = c->zc.slow_leg_pos ? 1.0f : -1.0f;

    for (int ph = 0; ph < PFC_N_PHASE; ph++) {
        const bool en = c->running && c->zc.gates_on && ((ph == 0) || ph2_on);
        const float i_ref = c->i_ref_total * share[ph] * c->zc.weight;
        /* [5] current loop. ZC handover is applied to the REFERENCE (w * i*):
         * RAMP_DOWN fades i* to 0, SOFTSTART restarts from 0 with the duty
         * already FF-matched (v_sw = v_ac, no volt-second step) and the
         * synchronous rectifier on, so the post-ZC reverse (C_X) current is
         * tracked. Inside BLANK the error is 0: resonators free-run instead of
         * freezing (no phase-memory loss) and never chase the blank deficit. */
        const float err = en ? (i_ref - c->i_meas[ph]) : 0.0f;
        c->u[ph] = vnorm * MrPr_Step(&c->pr[ph], err, c->kp_eff);
        /* AC-frame normalised switch-node command */
        const float m = sgn_v * (1.0f - d_ff) - c->u[ph] - pfc_signf(i_ref) * ((fabsf(i_ref) > 0.0f) ? c->dm : 0.0f);
        c->m_signed[ph] = m;
        const float d = pfc_clampf(1.0f - pol * m, 0.0f, 1.0f);
        /* [8] flying-cap balancing + driver-skew trim */
        const float dl = CflyBalancer_Delta(p->kb_per_v, i_ref, adc->v_bus, adc->v_cfly[ph],
                                            c->cal.d_skew_cal[ph], p->cfly_dmax);
        out->duty_a[ph]  = en ? pfc_clampf(d + dl, 0.0f, 1.0f) : 0.0f;
        out->duty_b[ph]  = en ? pfc_clampf(d - dl, 0.0f, 1.0f) : 0.0f;
        out->gate_en[ph] = en;
    }
    out->dead_time_s        = c->dt_s;
    out->sync_rect_on       = c->zc.sync_rect_on;
    out->slow_leg_pos       = c->zc.slow_leg_pos;
    out->ph2_driver_bias_en = c->mode.ph2_bias_en || (c->ph2_share > 0.0f);
    out->sr_half_shed       = c->mode.sr_half_shed;
    out->llc_burst_en       = c->mode.llc_burst_en;
    out->pfc_running        = c->running;
}

/* ========================================================================= */
/*  Host harness: averaged 3LFC totem-pole plant + grid + C_X + bus          */
/* ========================================================================= */
#ifndef PFC_CORE_LIBRARY

typedef struct {
    double vrms, f_line, load_frac;
    double a3, a5;                 /* grid harmonics (flat-top: +a3, -a5)   */
    double cx_true;                /* physical X-capacitance (F)            */
    double off_true[PFC_N_PHASE];  /* Hall offsets (A)                      */
    double rolloff_true;           /* plant L(i) roll-off scale             */
    double qoss_scale;             /* true/LUT Q_oss                        */
    double t_sim, meas_cycles;
    PfcFeatures_t feat;
} SimCase_t;

typedef struct {
    double ithd, pf, disp, p_in, vbus_min, vbus_max, h[41];
    double az_err[PFC_N_PHASE];
    int n_phase;
    bool ran;
} SimResult_t;

/* BOM inductor model (loss_budget_5k6w.py L_of_i), roll-off scaled by k. */
static double sim_ratio_true(double i_abs, double k)
{
    const double h = 0.4 * M_PI * 38.0 * i_abs / (0.1074 * 100.0);
    return 1.0 / (1.0 + k * pow(h / 102.4, 1.24));
}

static void pfc_sim_run(const SimCase_t *sc, SimResult_t *res)
{
    const PfcParams_t *p = &k_pfc_default_params;
    static PfcCore_t core;
    PfcCal_t cal;
    PfcCal_Default(&cal, p);
    PfcCal_Seal(&cal);
    PfcCore_Init(&core, p, &cal, (float)sc->load_frac);
    core.feat = sc->feat;

    const double ts = 1.0 / (double)p->f_sw_hz;
    const double vpk = sc->vrms * sqrt(2.0);
    const double w = 2.0 * M_PI * sc->f_line;
    const double p_bus = sc->load_frac * (double)p->p_rated_w / 0.975;
    const long n_tot = (long)(sc->t_sim / ts);
    const long n_win = (long)floor(sc->meas_cycles * (double)p->f_sw_hz / sc->f_line + 0.5);
    const long k0 = n_tot - n_win;
    double vb = fmax(400.0, fmin(vpk + 15.0 + p_bus / (2.0 * w * (double)p->c_bus_f * 400.0), 460.0));
    double il[PFC_N_PHASE] = { 0.0, 0.0 }, il_prev[PFC_N_PHASE] = { 0.0, 0.0 };
    double m_old[PFC_N_PHASE] = { 0.0, 0.0 };
    bool gate_old[PFC_N_PHASE] = { false, false }, sr_old = false, pol_old = true;
    double dt_old = 50e-9;
    double re[41], im[41], vre = 0, vim = 0, psum = 0, i2 = 0, v2 = 0;
    memset(re, 0, sizeof(re)); memset(im, 0, sizeof(im));
    memset(res, 0, sizeof(*res));
    res->vbus_min = 1e9; res->vbus_max = -1e9;
    const double lsb = 100.0 / 4096.0;   /* 12-bit ADC, +/-50 A */
    const double q_true = sc->qoss_scale * (double)p->q_oss_eff_c;

    for (long k = 0; k < n_tot; k++) {
        const double t = (double)k * ts;
        const double th = w * t;
        const double vg = vpk * (sin(th) + sc->a3 * sin(3 * th) - sc->a5 * sin(5 * th));
        const double dvg = vpk * w * (cos(th) + 3 * sc->a3 * cos(3 * th) - 5 * sc->a5 * cos(5 * th));
        const bool running = core.running;

        /* measurement (grid-side current = PFC + X-cap) */
        if (k >= k0) {
            const double ig = il[0] + il[1] + sc->cx_true * dvg;
            for (int h = 1; h <= 40; h++) {
                re[h] += ig * cos(h * th); im[h] += ig * sin(h * th);
            }
            vre += vg * cos(th); vim += vg * sin(th);
            psum += vg * ig; i2 += ig * ig; v2 += vg * vg;
            res->vbus_min = fmin(res->vbus_min, vb); res->vbus_max = fmax(res->vbus_max, vb);
        }

        PfcAdc_t adc;
        adc.v_ac = (float)vg;
        adc.v_bus = (float)vb;
        for (int ph = 0; ph < PFC_N_PHASE; ph++) {
            const double i_del = il[ph] - (il[ph] - il_prev[ph]) * ((double)p->t_sense_delay_s / ts);
            adc.i_l_raw[ph] = (float)(lsb * floor((i_del + sc->off_true[ph]) / lsb + 0.5));
            adc.v_cfly[ph] = (float)(0.5 * vb);
        }
        adc.p_load_ff_w = (float)(0.97 * p_bus);
        PfcPwmCmd_t cmd;
        PfcCore_Isr(&core, &adc, &cmd);
        if ((k % 70) == 0) { PfcCore_Background(&core, (float)(running ? p_bus : 0.0)); }

        double m_new[PFC_N_PHASE];
        for (int ph = 0; ph < PFC_N_PHASE; ph++) {
            const double davg = 0.5 * ((double)cmd.duty_a[ph] + (double)cmd.duty_b[ph]);
            m_new[ph] = (cmd.slow_leg_pos ? 1.0 : -1.0) * (1.0 - davg);
            il_prev[ph] = il[ph];
        }
        /* plant: first half-period with previous command (PWM shadow load at
         * CTR=PRD), second half with the new command */
        const int nsub = 8;
        const double h_dt = ts / nsub;
        for (int s = 0; s < nsub; s++) {
            const bool second = (s >= nsub / 2);
            const double ts_ = t + (s + 0.5) * h_dt;
            const double ths = w * ts_;
            const double vgs = vpk * (sin(ths) + sc->a3 * sin(3 * ths) - sc->a5 * sin(5 * ths));
            double ibus = 0.0;
            for (int ph = 0; ph < PFC_N_PHASE; ph++) {
                const bool g  = second ? cmd.gate_en[ph] : gate_old[ph];
                const bool sr = second ? cmd.sync_rect_on : sr_old;
                const bool pol = second ? cmd.slow_leg_pos : pol_old;
                const double m = second ? m_new[ph] : m_old[ph];
                const double dts = second ? (double)cmd.dead_time_s : dt_old;
                double vsw;
                const double ia = fabs(il[ph]);
                if (!g) {
                    vsw = (il[ph] > 0.0) ? vb : ((il[ph] < 0.0) ? -vb : vgs);
                } else {
                    const double terr = (double)Coss_TimeError((float)ia, (float)q_true, (float)dts);
                    const double dm_true = (double)p->vs_k_cell * 2.0 * (double)p->f_sw_hz * terr;
                    vsw = (m + ((il[ph] >= 0.0) ? 1.0 : -1.0) * ((ia > 0.0) ? dm_true : 0.0)) * vb;
                }
                const double lval = (double)p->l0_h * sim_ratio_true(ia, sc->rolloff_true);
                double inew = il[ph] + (vgs - vsw) * h_dt / lval;
                if (!g) {
                    if ((il[ph] > 0.0 && inew < 0.0) || (il[ph] < 0.0 && inew > 0.0) || il[ph] == 0.0) { inew = 0.0; }
                } else if (!sr) {
                    const double pd = pol ? 1.0 : -1.0;
                    if (inew * pd < 0.0) { inew = 0.0; }
                }
                ibus += 0.5 * (il[ph] + inew) * (vsw / vb);
                il[ph] = inew;
            }
            const double pl = running ? p_bus : 0.0;
            vb += h_dt * (ibus - pl / vb) / (double)p->c_bus_f;
        }
        for (int ph = 0; ph < PFC_N_PHASE; ph++) { m_old[ph] = m_new[ph]; gate_old[ph] = cmd.gate_en[ph]; }
        sr_old = cmd.sync_rect_on; pol_old = cmd.slow_leg_pos; dt_old = (double)cmd.dead_time_s;
    }
    double hs = 0.0;
    for (int h = 1; h <= 40; h++) {
        res->h[h] = 2.0 / (double)n_win * sqrt(re[h] * re[h] + im[h] * im[h]);
        if (h >= 2) { hs += res->h[h] * res->h[h]; }
    }
    res->ithd = 100.0 * sqrt(hs) / res->h[1];
    const double ang_i = atan2(re[1], im[1]);
    const double ang_v = atan2(vre, vim);
    res->disp = cos(ang_i - ang_v);
    res->p_in = psum / (double)n_win;
    res->pf = res->p_in / (sqrt(v2 / (double)n_win) * sqrt(i2 / (double)n_win));
    res->n_phase = (core.ph2_share > 0.0f) ? 2 : 1;
    for (int ph = 0; ph < PFC_N_PHASE; ph++) { res->az_err[ph] = (double)core.az[ph].offset - sc->off_true[ph]; }
    res->ran = core.running;
}

static SimCase_t sim_default_case(double vrms, double f, double load)
{
    SimCase_t sc;
    memset(&sc, 0, sizeof(sc));
    sc.vrms = vrms; sc.f_line = f; sc.load_frac = load;
    sc.a3 = 0.020; sc.a5 = 0.015;            /* THDv = 2.50 %, flat-topped */
    sc.cx_true = 3.16e-6;                    /* C_X1+C_X2+C_d1+C_d2 (BOM) */
    sc.off_true[0] = 0.20; sc.off_true[1] = -0.15;
    sc.rolloff_true = 1.0;
    sc.qoss_scale = 1.10;
    sc.t_sim = 0.60; sc.meas_cycles = 10.0;
    sc.feat = (PfcFeatures_t){ true, true, true, true, true, true, true };
    return sc;
}

/* M-CRPS Sec 5.1.1 band limits (%), and PF floors (Ruby / M-CRPS, stricter). */
static double mcrps_ithd_limit(double load)
{
    if (load < 0.10) { return 8.5; }
    if (load < 0.20) { return 7.5; }
    if (load < 0.50) { return 5.0; }
    return 3.5;
}
static double pf_floor(double load)
{
    if (load < 0.10) { return 0.90; }
    if (load < 0.20) { return 0.92; }
    if (load < 0.50) { return 0.96; }
    if (load < 1.00) { return 0.98; }
    return 0.99;
}

/* Deterministic LCG shared with verify_control_math.py for trace parity. */
static uint32_t g_lcg = 12345u;
static float lcg_noise(float amp)
{
    g_lcg = g_lcg * 1664525u + 1013904223u;
    return ((float)(g_lcg >> 8) / 16777216.0f - 0.5f) * 2.0f * amp;
}

/* 5 % -> 100 % -> 5 % ramp (5 s up, 5 s down) at 1 kHz, +/-3 % load noise. */
static float ramp_load_frac(int k)
{
    const int n_half = 5000;
    const float x = (k < n_half) ? (float)k / (float)n_half : (float)(2 * n_half - k) / (float)n_half;
    return 0.05f + 0.95f * x;
}

static void mode_trace(FILE *fo, uint32_t *n_ph, uint32_t *n_sr, uint32_t *n_llc)
{
    const PfcParams_t *p = &k_pfc_default_params;
    ModeMgr_t m;
    ModeMgr_Init(&m, p, 0.05f);
    g_lcg = 12345u;
    uint8_t last_ph = m.n_phase_target;
    bool last_sr = m.sr_half_shed, last_llc = m.llc_burst_en;
    for (int k = 0; k <= 10000; k++) {
        const float frac = ramp_load_frac(k) + lcg_noise(0.03f);
        ModeMgr_Step(&m, p, frac * p->p_rated_w);
        if ((m.n_phase_target != last_ph) || (m.sr_half_shed != last_sr) || (m.llc_burst_en != last_llc)) {
            if (fo != NULL) {
                fprintf(fo, "T %d %u %d %d\n", k, (unsigned)m.n_phase_target, m.sr_half_shed ? 1 : 0, m.llc_burst_en ? 1 : 0);
            }
            last_ph = m.n_phase_target; last_sr = m.sr_half_shed; last_llc = m.llc_burst_en;
        }
    }
    *n_ph = m.n_tr_ph; *n_sr = m.n_tr_sr; *n_llc = m.n_tr_llc;
}

static void print_sim_row(const SimCase_t *sc, const SimResult_t *r)
{
    printf("   %5.0f V %4.0f Hz %5.1f %%  iTHD=%5.2f %% (lim %.1f)  PF=%.4f  cos(phi1)=%.5f  ph=%d  Vbus=[%.1f,%.1f]\n",
           sc->vrms, sc->f_line, 100.0 * sc->load_frac, r->ithd, mcrps_ithd_limit(sc->load_frac),
           r->pf, r->disp, r->n_phase, r->vbus_min, r->vbus_max);
}

#endif /* !PFC_CORE_LIBRARY */

/* ========================================================================= */
/*  Unit tests (-DPFC_CORE_SELFTEST)                                         */
/* ========================================================================= */
#ifdef PFC_CORE_SELFTEST

static int g_fail = 0, g_pass = 0;
#define CHECK(cond, ...) do { if (cond) { g_pass++; } else { g_fail++; printf("  FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static double wrap_pi(double a)
{
    while (a > M_PI) { a -= 2.0 * M_PI; }
    while (a < -M_PI) { a += 2.0 * M_PI; }
    return a;
}

static void test_spll(void)
{
    printf("[1] SOGI-SPLL (2.5 %% flat-top THDv, 47/50/63 Hz, +0.5 Hz step)\n");
    const PfcParams_t *p = &k_pfc_default_params;
    const double fset[3] = { 47.0, 50.0, 63.0 };
    for (int fi = 0; fi < 3; fi++) {
        SogiSpll_t s;
        SogiSpll_Init(&s, p);
        const double f = fset[fi], vpk = 325.27, ts = 1.0 / 70000.0;
        double th = 0.3, max_dth = 0.0, f_err = 0.0, vpk_err = 0.0, max_qerr = 0.0;
        double sre[10] = { 0 }, sim[10] = { 0 };
        const long n = 49000;
        const long nm0 = n - (long)floor(10.0 * 70000.0 / (f + 0.5) + 0.5);  /* 10 whole cycles */
        double fcur = f;
        long nm = 0;
        for (long k = 0; k < n; k++) {
            if (k == 21000) { fcur = f + 0.5; }   /* +0.5 Hz grid step at 0.3 s */
            const double vg = vpk * (sin(th) + 0.02 * sin(3 * th) - 0.015 * sin(5 * th));
            SogiSpll_Step(&s, (float)vg);
            if (k >= nm0) {
                max_dth = fmax(max_dth, fabs(wrap_pi((double)atan2f(s.sin_theta, s.cos_theta) - th)));
                f_err = fmax(f_err, fabs((double)s.omega_filt / (2 * M_PI) - fcur));
                vpk_err = fmax(vpk_err, fabs((double)s.v_pk - vpk) / vpk);
                max_qerr = fmax(max_qerr, fabs((double)s.sin_theta - sin(th)));
                for (int h = 1; h < 10; h++) { sre[h] += (double)s.sin_theta * cos(h * th); sim[h] += (double)s.sin_theta * sin(h * th); }
                nm++;
            }
            th += 2.0 * M_PI * fcur * ts;
        }
        double h1 = hypot(sre[1], sim[1]), hs = 0.0;
        for (int h = 2; h < 10; h++) { hs += sre[h] * sre[h] + sim[h] * sim[h]; }
        const double thd = 100.0 * sqrt(hs) / h1;
        printf("    f=%.1f->%.1f Hz: |dtheta|max=%.3f deg  f_err=%.4f Hz  Vpk_err=%.3f %%  THD(sin_theta)=%.3f %%  locked=%d\n",
               f, f + 0.5, max_dth * 180.0 / M_PI, f_err, 100.0 * vpk_err, thd, s.locked ? 1 : 0);
        CHECK(s.locked, "SPLL not locked at %.1f Hz", f);
        CHECK(max_dth * 180.0 / M_PI < 1.0, "phase error %.3f deg", max_dth * 180.0 / M_PI);
        CHECK(f_err < 0.10, "frequency error %.4f Hz", f_err);
        CHECK(vpk_err < 0.01, "Vpk error %.3f %%", 100.0 * vpk_err);
        CHECK(thd < 0.30, "sin_theta THD %.3f %%", thd);
        (void)max_qerr; (void)nm;
    }
}

static void test_autozero_dcm(void)
{
    printf("[2] Auto-zero + DCM geometric reconstruction\n");
    const PfcParams_t *p = &k_pfc_default_params;
    AutoZero_t a;
    AutoZero_Init(&a, p, 0.0f);
    g_lcg = 777u;
    for (int ev = 0; ev < 40; ev++) {          /* 40 ZC events = 20 cycles */
        for (int k = 0; k < 9; k++) { AutoZero_Step(&a, 0.37f + lcg_noise(0.03f), true); }
        for (int k = 0; k < 600; k++) { AutoZero_Step(&a, 10.0f, false); }
    }
    printf("    offset 0.370 A -> estimate %.4f A after 40 ZC windows (%u updates)\n", (double)a.offset, (unsigned)a.updates);
    CHECK(fabsf(a.offset - 0.37f) < 0.005f, "auto-zero residual %.4f", (double)(a.offset - 0.37f));
    const float before = a.offset;
    for (int k = 0; k < 9; k++) { AutoZero_Step(&a, 3.0f, true); }
    AutoZero_Step(&a, 0.0f, false);
    CHECK(a.offset == before && a.rejects == 1u, "outlier window not rejected");

    /* DCM: integrate the true 3LFC waveform over one T_eff and compare. */
    const float vbus = 400.0f, l = 1.0e-4f, teff = 1.0f / 140000.0f;
    const float cases[4][2] = { { 60.0f, 0.40f }, { 120.0f, 0.45f }, { 250.0f, 0.70f }, { 300.0f, 0.85f } };
    for (int c = 0; c < 4; c++) {
        const float va = cases[c][0], m = cases[c][1];
        const double v_on  = (m < 0.5f) ? va : va - 0.5 * vbus;
        const double v_off = (m < 0.5f) ? 0.5 * vbus - va : vbus - va;
        const double d1 = (m < 0.5f) ? 1.0 - 2.0 * m : 2.0 - 2.0 * m;
        /* numerical waveform over one T_eff; ADC samples the charging centre */
        const int N = 20000;
        double i = 0.0, isum = 0.0, i_mid = 0.0;
        for (int n = 0; n < N; n++) {
            const double x = (n + 0.5) / N;
            double di;
            if (x < d1) { di = v_on; } else { di = (i > 0.0) ? -v_off : 0.0; }
            i += di * (double)teff / N / (double)l;
            if (i < 0.0) { i = 0.0; }
            if (n == (int)(0.5 * d1 * N)) { i_mid = i; }
            isum += i;
        }
        const double i_true = isum / N;
        bool dcm = false;
        const float i_rec = DCM_CurrentReconstruct((float)i_mid, va, vbus, m, l, teff, &dcm);
        printf("    |v|=%5.1f V m=%.2f: true avg=%.4f A  mid-sample=%.4f A  reconstructed=%.4f A  dcm=%d\n",
               (double)va, (double)m, i_true, i_mid, (double)i_rec, dcm ? 1 : 0);
        CHECK(dcm, "DCM not detected");
        CHECK(fabs((double)i_rec - i_true) / i_true < 0.02, "DCM reconstruction error %.2f %%", 100.0 * fabs((double)i_rec - i_true) / i_true);
        CHECK(fabs(i_mid - i_true) / i_true > 0.15, "test case not discriminating");
    }
    bool dcm = true;
    const float iccm = DCM_CurrentReconstruct(12.0f, 150.0f, 400.0f, 0.375f, l, teff, &dcm);
    CHECK(!dcm && iccm == 12.0f, "CCM sample altered");
}

static void dft1(const double *x, int n, double *re, double *im)
{
    *re = 0; *im = 0;
    for (int k = 0; k < n; k++) { const double th = 2 * M_PI * k / n; *re += x[k] * cos(th); *im += x[k] * sin(th); }
}

static void test_virtual_cx_and_ff(void)
{
    printf("[3] Virtual C_X compensation  [4] clean-sine ref + instantaneous duty FF\n");
    const double vpk = 305.0 * sqrt(2.0), w = 2 * M_PI * 63.0, cx = 3.16e-6;   /* worst case: 305 V / 63 Hz */
    const double ipk = 2.0 * (0.05 * 5600.0 / 0.90) / vpk;   /* 5 % load */
    enum { N = 1400 };
    double ig_on[N], ig_off[N], ig_cal[N];
    for (int k = 0; k < N; k++) {
        const double th = 2 * M_PI * k / N;
        const double icx_grid = w * cx * vpk * cos(th);
        const double comp_ok  = (double)VirtualCx_Comp((float)w, (float)cx, (float)vpk, (float)cos(th));
        const double comp_95  = (double)VirtualCx_Comp((float)w, (float)(0.95 * cx), (float)vpk, (float)cos(th));
        ig_on[k]  = (double)CleanSine_CurrentRef((float)(ipk / vpk), (float)vpk, (float)sin(th), (float)comp_ok) + icx_grid;
        ig_cal[k] = (double)CleanSine_CurrentRef((float)(ipk / vpk), (float)vpk, (float)sin(th), (float)comp_95) + icx_grid;
        ig_off[k] = ipk * sin(th) + icx_grid;
    }
    double re, im;
    dft1(ig_on, N, &re, &im);  const double d_on  = cos(atan2(re, im));
    dft1(ig_cal, N, &re, &im); const double d_cal = cos(atan2(re, im));
    dft1(ig_off, N, &re, &im); const double d_off = cos(atan2(re, im));
    printf("    5 %% load 305 V/63 Hz, C_X=3.16 uF: cos(phi1) no comp=%.4f  comp(C_x exact)=%.6f  comp(C_x -5 %% ATE tol)=%.6f\n", d_off, d_on, d_cal);
    CHECK(d_on > 0.999 && d_cal > 0.999, "virtual Cx displacement");
    CHECK(d_off < 0.995, "uncompensated case should be poor");

    /* FF identity: v_sw = sgn(v)*(1-d_ff)*Vbus reproduces the distorted v_ac */
    double emax = 0.0;
    for (int k = 0; k < N; k++) {
        const double th = 2 * M_PI * k / N;
        const double vg = vpk * (sin(th) + 0.02 * sin(3 * th) - 0.015 * sin(5 * th));
        const float vbus = 460.0f + 15.0f * (float)sin(2 * th);
        const float d = InstVac_DutyFF((float)vg, vbus);
        const double vsw = ((vg >= 0) ? 1.0 : -1.0) * (1.0 - (double)d) * (double)vbus;
        emax = fmax(emax, fabs(vsw - vg));
    }
    printf("    duty-FF back-EMF cancellation error (2.5 %% THDv, 15 V 2f bus ripple): %.4f V max\n", emax);
    CHECK(emax < 0.01, "duty FF identity error %.4f V", emax);
}

static void test_pr(void)
{
    printf("[5] Multi-resonant PR (pre-warped Tustin, delta-coefficient biquads, anti-windup)\n");
    const PfcParams_t *p = &k_pfc_default_params;
    const double fls[2] = { 50.0, 60.0 };
    for (int fi = 0; fi < 2; fi++) {
        for (int h = 0; h < PFC_N_HARM; h++) {
            for (int det = 0; det < 2; det++) {
                MrPr_t c;
                MrPr_Init(&c, p);
                MrPr_Design(&c, (float)(2 * M_PI * fls[fi]));
                /* isolate one resonator: zero all other gains, kp = ki = 0 */
                for (int j = 0; j < PFC_N_HARM; j++) { if (j != h) { c.res[j].b0 = 0.0f; } }
                c.ki_ts = 0.0f; c.u_max = 1e9f; c.integ_max = 0.0f; c.res_y_max = 1e9f;
                const double fh = (2 * h + 1) * fls[fi] + (det ? 0.5 : 0.0);
                const double ts = 1.0 / 70000.0;
                double sre = 0, sim = 0;
                const long n = 140000, n0 = 70000;
                for (long k = 0; k < n; k++) {
                    const double th = 2 * M_PI * fh * k * ts;
                    const float y = MrPr_Step(&c, (float)sin(th), 0.0f);
                    if (k >= n0) { sre += (double)y * sin(th); sim += (double)y * cos(th); }
                }
                const double g = 2.0 * hypot(sre, sim) / (double)(n - n0);
                const double ratio = g / (double)p->kr[h];
                if (!det) {
                    CHECK(fabs(ratio - 1.0) < 0.03, "R%d gain at %.1f Hz = %.4f x Kr", 2 * h + 1, fh, ratio);
                } else {
                    CHECK(ratio > 0.80, "R%d gain at +0.5 Hz detune = %.3f x Kr", 2 * h + 1, ratio);
                }
                if (fi == 0 && (h == 0 || h == 4)) {
                    printf("    f_line=%.0f Hz  R%d @ %.1f Hz : |R|/Kr = %.4f\n", fls[fi], 2 * h + 1, fh, ratio);
                }
            }
        }
    }
    /* anti-windup */
    MrPr_t c;
    MrPr_Init(&c, p);
    for (int k = 0; k < 7000; k++) { (void)MrPr_Step(&c, 50.0f, p->kp0); }
    CHECK(c.saturated && fabsf(c.u - p->u_max) < 1e-6f, "output clamp");
    CHECK(fabsf(c.integ) <= p->integ_max + 1e-6f, "integrator bound");
    int k_rec = 0;
    for (k_rec = 1; k_rec < 200; k_rec++) { (void)MrPr_Step(&c, -1.0f, p->kp0); if (c.u < p->u_max) { break; } }
    printf("    anti-windup: |integ|=%.4f <= %.2f, leaves saturation %d samples after error reversal\n", (double)fabsf(c.integ), (double)p->integ_max, k_rec);
    CHECK(k_rec <= 3, "windup recovery %d samples", k_rec);

    /* FP32 coefficient sensitivity: direct a1 vs delta al1 (50 Hz resonator) */
    const double wh = 2 * M_PI * 50.0, ts = 1.0 / 70000.0, K = wh / tan(0.5 * wh * ts), wc = 8.0;
    const double a0 = K * K + 2 * wc * K + wh * wh;
    const double a1 = 2 * (wh * wh - K * K) / a0, a2 = (K * K - 2 * wc * K + wh * wh) / a0;
    const float a1f = (float)a1, a2f = (float)a2;
    const float al1f = (float)((4 * wh * wh + 4 * wc * K) / a0), al2f = (float)(-4 * wc * K / a0);
    const double r_d = sqrt((double)a2f), r_x = sqrt(1.0 + (double)al2f);
    const double f_direct = acos(-(double)a1f / (2 * r_d)) / (2 * M_PI * ts);
    const double f_delta  = acos(-((double)al1f - 2.0) / (2 * r_x)) / (2 * M_PI * ts);
    const double f_exact  = acos(-a1 / (2 * sqrt(a2))) / (2 * M_PI * ts);
    printf("    FP32 pole frequency: exact %.4f Hz, direct-form %.4f Hz, delta-form %.4f Hz\n", f_exact, f_direct, f_delta);
    CHECK(fabs(f_delta - f_exact) < 0.02, "delta-form pole error");
}

static void test_li(void)
{
    printf("[6] Powder-core L(i) gain scheduler (constant crossover)\n");
    const PfcParams_t *p = &k_pfc_default_params;
    double fc_min = 1e9, fc_max = 0, fc_raw_max = 0;
    for (int k = 0; k <= 76; k++) {
        const double i = 0.5 * k;
        const double r_true = sim_ratio_true(i, 1.0);
        const float r = PowderCore_LiRatio((float)i, p->i_lut_max_a, 1.0f);
        const double fc = (double)p->kp0 * (double)r * 400.0 / (2 * M_PI * (double)p->l0_h * r_true);
        const double fc_raw = (double)p->kp0 * 400.0 / (2 * M_PI * (double)p->l0_h * r_true);
        fc_min = fmin(fc_min, fc); fc_max = fmax(fc_max, fc); fc_raw_max = fmax(fc_raw_max, fc_raw);
    }
    printf("    P-path crossover 0..38 A: scheduled %.0f..%.0f Hz, unscheduled up to %.0f Hz\n", fc_min, fc_max, fc_raw_max);
    CHECK(fc_min > 4350 && fc_max < 4650, "scheduled crossover spread");
    CHECK(fc_raw_max > 12000, "unscheduled reference");
    CHECK(fabsf(PowderCore_LiRatio(0.0f, 38.0f, 1.0f) - 1.0f) < 1e-6f && fabsf(PowderCore_LiRatio(38.0f, 38.0f, 1.0f) - 0.3496f) < 1e-6f, "LUT endpoints");
    CHECK(fabsf(PowderCore_LiRatio(38.0f, 38.0f, 1.1f) - (1.0f - 1.1f * (1.0f - 0.3496f))) < 1e-5f, "k_l_trim scaling");
    double emax = 0.0;
    for (int k = 0; k < PFC_LI_LUT_N; k++) { emax = fmax(emax, fabs((double)k_li_ratio_lut[k] - sim_ratio_true(38.0 * k / 15.0, 1.0))); }
    CHECK(emax < 6e-5, "LUT vs BOM L(i) model %.2e", emax);
}

static void test_coss_zc(void)
{
    printf("[7] C_oss 2-region dead-time / volt-second LUT + ZC soft swap\n");
    const PfcParams_t *p = &k_pfc_default_params;
    CossLut_t L;
    CossLut_Build(&L, p);
    const float q = p->q_oss_eff_c;
    const float icrit = q / p->dt_max_s;
    const float ea = Coss_TimeError(icrit * 1.0001f, q, p->dt_max_s), eb = Coss_TimeError(icrit * 0.9999f, q, p->dt_max_s);
    CHECK(fabsf(ea - eb) < 0.05e-9f, "region boundary continuity");
    double max_lut_err = 0.0;
    for (int k = 1; k < 1600; k++) {
        const float i = 0.025f * (float)k;
        float dt, dm;
        CossLut_Lookup(&L, i, &dt, &dm);
        const float dta = Coss_AdaptiveDeadtime(i, q, p->dt_zvs_margin, p->dt_min_s, p->dt_max_s);
        const float dma = L.k_vs * Coss_TimeError(i, q, dta);
        max_lut_err = fmax(max_lut_err, fabs((double)(dm - dma)) / (double)L.k_vs);
    }
    float dt0, dm0, dt3, dm3, dt20, dm20;
    CossLut_Lookup(&L, 0.3f, &dt0, &dm0);
    CossLut_Lookup(&L, 3.0f, &dt3, &dm3);
    CossLut_Lookup(&L, 20.0f, &dt20, &dm20);
    const float dm_fixed = L.k_vs * p->dt_fixed_legacy_s;
    printf("    I_crit=%.2f A; t_err LUT max interp error=%.2f ns; dm(0.3A)=%.5f (fixed legacy %.5f -> %.1fx over-comp), dm(3A)=%.5f, dm(20A)=%.5f\n",
           (double)icrit, 1e9 * max_lut_err, (double)dm0, (double)dm_fixed, (double)(dm_fixed / dm0), (double)dm3, (double)dm20);
    printf("    dead time: %.1f ns @0.3 A, %.1f ns @3 A, %.1f ns @20 A\n", 1e9 * (double)dt0, 1e9 * (double)dt3, 1e9 * (double)dt20);
    CHECK(max_lut_err < 5.0e-9, "LUT interpolation error %.2f ns", 1e9 * max_lut_err);
    CHECK(dm0 < 0.35f * dm_fixed, "low-current region must decay");
    CHECK(dt0 == p->dt_max_s && dt20 == p->dt_min_s, "adaptive dead-time clamps");

    /* ZC state machine sweep over 4 line cycles at 50 Hz and 63 Hz */
    const double fz[2] = { 50.0, 63.0 };
    for (int fi = 0; fi < 2; fi++) {
        ZcSwap_t z;
        ZcSwap_Init(&z, p);
        const double dth = 2 * M_PI * fz[fi] / 70000.0;
        double th = 1.0;
        int commut = 0, blanks = 0, bad_order = 0, blank_samples = 0, ss_samples = 0;
        const long k_skip = 2000;
        bool last_pol = z.slow_leg_pos;
        ZcState_t last = z.state;
        float wprev = 0.0f, max_wjump_ss = 0.0f;
        const long n = (long)(4.0 * 70000.0 / fz[fi]);
        for (long k = 0; k < n; k++) {
            ZcSwap_Step(&z, (float)th, true);
            if (z.slow_leg_pos != last_pol) {
                commut++;
                if (z.state != ZC_BLANK) { bad_order++; }
                last_pol = z.slow_leg_pos;
            }
            if (z.state != last) {
                const bool ok = (last == ZC_ACTIVE && z.state == ZC_RAMP_DOWN) || (last == ZC_RAMP_DOWN && z.state == ZC_BLANK) ||
                                (last == ZC_BLANK && z.state == ZC_SOFTSTART) || (last == ZC_SOFTSTART && z.state == ZC_ACTIVE);
                if (!ok && k > k_skip) { bad_order++; }
                if (z.state == ZC_BLANK && k > k_skip) { blanks++; }
                last = z.state;
            }
            if (z.state == ZC_BLANK && k > k_skip && blanks > 0) { blank_samples++; }
            if (z.state == ZC_SOFTSTART) { ss_samples++; max_wjump_ss = fmaxf(max_wjump_ss, z.weight - wprev); }
            wprev = z.weight;
            th += dth;
            if (th >= 2 * M_PI) { th -= 2 * M_PI; }
        }
        /* the last window may be cut by the end of the sweep: use whole ones */
        const double blank_deg = (double)blank_samples / (double)(blanks > 0 ? blanks : 1) * dth * 180.0 / M_PI;
        (void)ss_samples;
        printf("    f=%.0f Hz: %d slow-leg commutations (all inside BLANK), %d blank windows, blank width %.2f deg (%.0f us), illegal transitions=%d\n",
               fz[fi], commut, blanks, blank_deg, blank_deg / 360.0 / fz[fi] * 1e6, bad_order);
        CHECK(bad_order == 0, "ZC state order");
        CHECK(commut >= 7 && commut <= 9, "commutation count %d", commut);
        CHECK(fabs(blank_deg - 2.5) < 0.2, "blank width %.2f deg", blank_deg);
        const double ss_step = dth / (double)(z.ss - z.bpost);   /* one-sample phase step / ramp width */
        CHECK(max_wjump_ss <= (float)(2.0 * ss_step + 0.02), "soft-start weight jump %.3f", (double)max_wjump_ss);
    }
}

static void test_cfly_notch_mode_ilk(void)
{
    printf("[8] C_fly balancer + skew trim, 2f notch, mode manager, pre-charge interlock\n");
    const PfcParams_t *p = &k_pfc_default_params;
    /* averaged flying-cap model dVc/dt = 2 i delta_total / C_fly */
    const double ts = 1.0 / 70000.0, vbus = 400.0, cf = (double)p->c_fly_f;
    double vc = 160.0, t_conv = -1.0;
    for (long k = 0; k < 7000; k++) {
        const double i = 10.0;
        const double d = (double)CflyBalancer_Delta(p->kb_per_v, (float)i, (float)vbus, (float)vc, 0.0f, p->cfly_dmax);
        vc += ts * 2.0 * i * d / cf;
        if (t_conv < 0 && fabs(vc - 200.0) < 2.0) { t_conv = k * ts; }
    }
    printf("    pre-charged 160 V -> |Vcfly-200|<2 V in %.2f ms at 10 A\n", 1e3 * t_conv);
    CHECK(t_conv > 0 && t_conv < 5e-3, "Cfly convergence");

    /* skew: line-frequency current with fixed driver skew s, then ATE trim */
    const double skew = 0.004;
    float dsk = 0.0f;
    double dv_half_before = 0.0, dv_half_after = 0.0;
    for (int pass = 0; pass < 3; pass++) {   /* ATE SOP: measure, trim, re-measure, trim, verify */
        vc = 200.0;
        double sp = 0, sn = 0; long np = 0, nn = 0;
        for (long k = 0; k < 70000; k++) {
            const double i = 20.0 * sin(2 * M_PI * 50.0 * k * ts);
            const double d = (double)CflyBalancer_Delta(p->kb_per_v, (float)i, (float)vbus, (float)vc, dsk, p->cfly_dmax) + skew;
            vc += ts * 2.0 * i * d / cf;
            if (k > 35000) {
                if (i > 5.0) { sp += vc - 200.0; np++; }
                if (i < -5.0) { sn += vc - 200.0; nn++; }
            }
        }
        const double dvh = sp / np - sn / nn;
        if (pass == 0) { dv_half_before = dvh; }
        if (pass < 2) { dsk = Ate_SkewTrim(dsk, p->kb_per_v, (float)dvh); }
        else { dv_half_after = dvh; }
    }
    printf("    driver skew 0.4 %% duty: dV_half = %.2f V -> ATE d_skew_cal=%.5f -> %.3f V\n", dv_half_before, (double)dsk, dv_half_after);
    CHECK(fabs(dv_half_before) > 5.0 && fabs(dv_half_after) < 0.5, "skew trim");

    /* notch */
    const double fl[2] = { 50.0, 60.0 };
    for (int fi = 0; fi < 2; fi++) {
        Notch2f_t n;
        Notch2f_Init(&n, p);
        Notch2f_Design(&n, (float)(2 * M_PI * fl[fi]));
        double g[3];
        const double ftest[3] = { 2 * fl[fi], 2 * fl[fi] + 1.0, 0.5 };
        for (int t = 0; t < 3; t++) {
            Notch2f_t m = n;
            double sre = 0, sim = 0;
            const long N = 40000, N0 = 20000;
            for (long k = 0; k < N; k++) {
                const double th = 2 * M_PI * ftest[t] * k / 10000.0;
                const float y = Notch2f_Step(&m, (float)sin(th));
                if (k >= N0) { sre += (double)y * sin(th); sim += (double)y * cos(th); }
            }
            g[t] = 2.0 * hypot(sre, sim) / (double)(N - N0);
        }
        printf("    notch (line %.0f Hz): %.0f Hz %.1f dB, %.0f Hz %.1f dB, 0.5 Hz %.2f dB\n", fl[fi], ftest[0], 20 * log10(g[0] + 1e-12), ftest[1], 20 * log10(g[1]), 20 * log10(g[2]));
        CHECK(20 * log10(g[0] + 1e-12) < -40.0 && 20 * log10(g[1]) < -25.0 && fabs(20 * log10(g[2])) < 0.1, "notch response");
    }

    /* mode manager: 5 -> 100 -> 5 % ramp with +/-3 % noise: zero chattering */
    uint32_t nph, nsr, nllc;
    mode_trace(NULL, &nph, &nsr, &nllc);
    printf("    ramp 5->100->5 %% (+/-3 %% noise): transitions phase=%u SR=%u LLC=%u (expected 2/2/2)\n", (unsigned)nph, (unsigned)nsr, (unsigned)nllc);
    CHECK(nph == 2u && nsr == 2u && nllc == 2u, "mode chattering");
    /* dither exactly at the shedding threshold for 3 s */
    ModeMgr_t m;
    ModeMgr_Init(&m, p, 0.30f);
    g_lcg = 99u;
    for (int k = 0; k < 3000; k++) { ModeMgr_Step(&m, p, (0.245f + lcg_noise(0.03f)) * p->p_rated_w); }
    printf("    3 s dwell at 24.5 %%+/-3 %%: phase transitions=%u\n", (unsigned)m.n_tr_ph);
    CHECK(m.n_tr_ph <= 1u, "threshold dither chattering");
    CHECK(m.pfc_continuous, "PFC continuous invariant");
    /* fast unshed: 5 % -> 60 % step must bring phase 2 within bias delay + 1 */
    ModeMgr_Init(&m, p, 0.05f);
    int k_up = -1;
    for (int k = 0; k < 50; k++) { ModeMgr_Step(&m, p, 0.60f * p->p_rated_w); if (m.n_phase_target == 2u) { k_up = k; break; } }
    printf("    load step 5->60 %%: phase 2 on after %d ms (bias pre-enable %.0f ms), LLC burst=%d\n", k_up + 1, (double)p->ph2_bias_on_delay_ms, m.llc_burst_en ? 1 : 0);
    CHECK(k_up >= 0 && k_up <= 3 && !m.llc_burst_en, "fast unshed");

    /* pre-charge interlock */
    PrechargeIlk_t ilk;
    Precharge_Init(&ilk, p);
    const bool act[2] = { true, true };
    float vcf[2] = { 150.0f, 150.0f };
    for (int k = 0; k < 500; k++) { Precharge_Step(&ilk, 400.0f, vcf, act); }
    CHECK(!ilk.permit[0] && !ilk.permit[1], "PWM must be blocked at 50 V Cfly error");
    vcf[0] = 195.0f; vcf[1] = 206.0f;
    int k_ok = -1;
    for (int k = 0; k < 500; k++) { Precharge_Step(&ilk, 400.0f, vcf, act); if (ilk.permit[0] && ilk.permit[1]) { k_ok = k + 1; break; } }
    CHECK(k_ok == (int)p->precharge_debounce, "permit after debounce (%d)", k_ok);
    vcf[1] = 245.0f;
    Precharge_Step(&ilk, 400.0f, vcf, act);
    CHECK(ilk.fault_latched && !ilk.permit[0], "runtime Cfly fault latch");
    printf("    interlock: blocked @50 V error, permitted after %d samples (%.2f us) within 10 V, latched at 45 V\n", k_ok, k_ok * 1e6 / 70000.0);
}

static void test_cal_ate(void)
{
    printf("[9] Flash calibration record + ATE math\n");
    const PfcParams_t *p = &k_pfc_default_params;
    PfcCal_t c;
    PfcCal_Default(&c, p);
    c.c_x_cal_f = 3.30e-6f; c.i_offset_a[0] = 0.12f; c.d_skew_cal[1] = -0.0021f; c.k_l_trim = 1.04f;
    PfcCal_Seal(&c);
    CHECK(PfcCal_Validate(&c, p), "sealed record must validate");
    PfcCal_t bad = c; bad.k_l_trim = 1.05f;
    CHECK(!PfcCal_Validate(&bad, p), "CRC must catch corruption");
    bad = c; bad.c_x_cal_f = 9.9e-6f; PfcCal_Seal(&bad);
    CHECK(!PfcCal_Validate(&bad, p), "range check");
    CHECK(Pfc_Crc32("123456789", 9) == 0xCBF43926u, "CRC32 check value");

    /* C_X trim: physical Cx=3.40 uF, firmware nominal 3.16 uF -> residual leading Q1 */
    const double w = 2 * M_PI * 50.0, v1 = 230.0;
    float cx_fw = 3.16e-6f;
    for (int it = 0; it < 2; it++) {
        const double q1 = (3.40e-6 - (double)cx_fw) * w * v1 * v1;
        cx_fw = Ate_CxTrim(cx_fw, (float)q1, (float)v1, 50.0f);
    }
    printf("    C_X trim: 3.160 uF -> %.4f uF (true 3.400 uF)\n", 1e6 * (double)cx_fw);
    CHECK(fabs((double)cx_fw - 3.40e-6) < 0.005e-6, "Cx trim");
    const float kk[5] = { 0.90f, 0.95f, 1.00f, 1.05f, 1.10f };
    float th[5];
    for (int i = 0; i < 5; i++) { th[i] = 1.2f + 30.0f * (kk[i] - 1.035f) * (kk[i] - 1.035f); }
    const float kopt = Ate_ParabolaMin(kk, th, 5, 0.85f, 1.15f);
    printf("    L(i) H3 trim parabola: k_opt=%.4f (true 1.035)\n", (double)kopt);
    CHECK(fabsf(kopt - 1.035f) < 0.002f, "parabola min");
}

static void test_closed_loop(void)
{
    printf("[10] Closed-loop averaged-plant integration (C_X=3.16 uF, Hall offsets +0.20/-0.15 A, Q_oss +10 %%, 2.5 %% THDv)\n");
    const double lines[4][2] = { { 230.0, 50.0 }, { 180.0, 47.0 }, { 277.0, 60.0 }, { 305.0, 63.0 } };
    const double loads[5] = { 0.05, 0.10, 0.20, 0.50, 1.00 };
    double worst_margin = 1e9;
    for (int li = 0; li < 4; li++) {
        for (int ld = 0; ld < 5; ld++) {
            SimCase_t sc = sim_default_case(lines[li][0], lines[li][1], loads[ld]);
            SimResult_t r;
            pfc_sim_run(&sc, &r);
            print_sim_row(&sc, &r);
            const double lim = mcrps_ithd_limit(loads[ld]);
            worst_margin = fmin(worst_margin, lim - r.ithd);
            CHECK(r.ran, "PFC not running");
            CHECK(r.ithd < lim, "iTHD %.2f %% >= %.1f %% (%.0f V, %.0f %%)", r.ithd, lim, lines[li][0], 100 * loads[ld]);
            CHECK(r.pf >= pf_floor(loads[ld]), "PF %.4f < %.2f (%.0f V, %.0f %%)", r.pf, pf_floor(loads[ld]), lines[li][0], 100 * loads[ld]);
            CHECK(r.disp > 0.999, "cos(phi1) %.5f", r.disp);
            CHECK(fabs(r.az_err[0]) < 0.02, "auto-zero residual %.4f A", r.az_err[0]);
        }
    }
    printf("    worst iTHD margin to M-CRPS limit: %.2f %%-points\n", worst_margin);
    printf("    A/B legacy firmware (no virtual C_X, 1f-only PR, fixed dead time, no auto-zero, no L(i), SPLL-sine FF):\n");
    const double ab[3] = { 0.05, 0.20, 1.00 };
    for (int i = 0; i < 3; i++) {
        SimCase_t sc = sim_default_case(230.0, 50.0, ab[i]);
        sc.feat = (PfcFeatures_t){ false, false, false, false, false, false, true };
        SimResult_t r;
        pfc_sim_run(&sc, &r);
        print_sim_row(&sc, &r);
        CHECK(r.ithd > 3.5 || r.pf < pf_floor(ab[i]), "legacy A/B should be visibly worse");
    }
    printf("    Ablation @230 V/50 Hz (one feature OFF at a time) -> iTHD %% at 5 / 20 / 100 %% load:\n");
    const char *names[7] = { "virtual_cx ", "harm_pr    ", "autozero   ", "li_sched   ", "coss_lut   ", "inst_vac_ff", "notch_2f   " };
    for (int f = 0; f < 7; f++) {
        double th3[3], pf3[3];
        for (int i = 0; i < 3; i++) {
            SimCase_t sc = sim_default_case(230.0, 50.0, ab[i]);
            bool *fl = (bool *)&sc.feat;
            fl[f] = false;
            SimResult_t r;
            pfc_sim_run(&sc, &r);
            th3[i] = r.ithd; pf3[i] = r.pf;
        }
        printf("      -%s : %6.2f / %6.2f / %6.2f   (PF %.4f / %.4f / %.4f)\n", names[f], th3[0], th3[1], th3[2], pf3[0], pf3[1], pf3[2]);
    }
}

static void test_isr_timing(void)
{
    printf("[11] ISR execution (host reference; target budget in 03_*.md Sec. 3)\n");
    static PfcCore_t c;
    PfcCal_t cal;
    PfcCal_Default(&cal, &k_pfc_default_params);
    PfcCal_Seal(&cal);
    PfcCore_Init(&c, &k_pfc_default_params, &cal, 0.5f);
    PfcAdc_t adc = { 0 };
    PfcPwmCmd_t out;
    const long n = 2000000;
    volatile float sink = 0.0f;
    const clock_t t0 = clock();
    for (long k = 0; k < n; k++) {
        const float th = PFC_TWO_PI * 50.0f * (float)(k % 1400) / 70000.0f;
        adc.v_ac = 325.0f * sinf(th); adc.v_bus = 400.0f; adc.i_l_raw[0] = adc.i_l_raw[1] = 5.0f * sinf(th);
        adc.v_cfly[0] = adc.v_cfly[1] = 200.0f; adc.p_load_ff_w = 2800.0f;
        PfcCore_Isr(&c, &adc, &out);
        sink += out.duty_a[0];
    }
    const double ns = 1e9 * (double)(clock() - t0) / CLOCKS_PER_SEC / (double)n;
    printf("    host: %.1f ns per full ISR (incl. stimulus generation)\n", ns);
    CHECK(ns < 6500.0, "host ISR time");
    (void)sink;
}

int main(int argc, char **argv)
{
    if (argc > 1 && strcmp(argv[1], "--mode-trace") == 0) {
        uint32_t a, b, c;
        mode_trace(stdout, &a, &b, &c);
        printf("N %u %u %u\n", (unsigned)a, (unsigned)b, (unsigned)c);
        return 0;
    }
    printf("=== pfc_ruby_control_core self-test (5.6 kW 3LFC TP-PFC, 70 kHz ISR) ===\n");
    test_spll();
    test_autozero_dcm();
    test_virtual_cx_and_ff();
    test_pr();
    test_li();
    test_coss_zc();
    test_cfly_notch_mode_ilk();
    test_cal_ate();
    test_closed_loop();
    test_isr_timing();
    printf("=== RESULT: %d checks passed, %d failed ===\n", g_pass, g_fail);
    return (g_fail == 0) ? 0 : 1;
}

#elif !defined(PFC_CORE_LIBRARY)

/* Smoke run without unit tests: one closed-loop operating point per band. */
int main(void)
{
    printf("pfc_ruby_control_core smoke run (build with -DPFC_CORE_SELFTEST for full unit tests)\n");
    uint32_t nph, nsr, nllc;
    mode_trace(NULL, &nph, &nsr, &nllc);
    printf("   mode manager 5->100->5 %% ramp: transitions phase=%u SR=%u LLC=%u\n", (unsigned)nph, (unsigned)nsr, (unsigned)nllc);
    const double loads[3] = { 0.05, 0.20, 1.00 };
    int bad = 0;
    for (int i = 0; i < 3; i++) {
        SimCase_t sc = sim_default_case(230.0, 50.0, loads[i]);
        SimResult_t r;
        pfc_sim_run(&sc, &r);
        print_sim_row(&sc, &r);
        if (!(r.ithd < mcrps_ithd_limit(loads[i])) || !(r.pf >= pf_floor(loads[i]))) { bad++; }
    }
    if (nph != 2u || nsr != 2u || nllc != 2u) { bad++; }
    printf("%s\n", bad ? "SMOKE FAIL" : "SMOKE PASS");
    return bad ? 1 : 0;
}

#endif
