# 5.6 kW M-CRPS AI 伺服器電源：硬體架構、磁性元件與關鍵 BOM 損耗帳本（80 PLUS Ruby + OCP M-CRPS iTHD）

> **文件定位**：本文件是 swarm 專案 `ruby_solution/` 的硬體切片（`hw-bom-architect`）。所有數字 **100% 取自** [loss_budget_5k6w.json](./loss_budget_5k6w.json)，由 [loss_budget_5k6w.py](./loss_budget_5k6w.py) 以**元件級物理模型 + 定點功率流 (fixed-point power flow)** 計算，**沒有任何寫死的效率百分比**。
>
> 執行：`python3 ruby_solution/loss_budget_5k6w.py` → exit 0，**111 / 111 項 assertion 全數 PASS**（含：兩種電壓 × 5 負載點 Ruby 效率/PF、`Σ stage = total` 至 `1e-6 W`、`P_in = P_out + ΣP_loss`、無負損耗、Hold-up 能量、待機涓流 `< 1.2 W`、EMI 阻尼 `Q < 1.2`、LLC `L_n = 10` 與 ZVS 裕度）。

> [!IMPORTANT]
> **認證基準 = 量產最壞角 (production worst-case corner, `wc`)**：R_DS(on) x1.24, core x1.30, E_sw x1.15, Q_g x1.25, ESR x2.0 EOL, Cu x1.08, fan x1.10, housekeeping x1.15, +10 C inlet。表中所有主數字皆為 `wc`；datasheet 典型角 (`typ`) 只列於 §3.3 作參考。以 `wc` 為準，230 VAC 50% 負載效率 **97.038%** 落在協調者指定的量產裕度窗口 `96.85%–97.05%` 內，對 Ruby `96.5%` 門檻仍有 **+0.538%** 裕度。

---

## 1. 系統規格契約（全 swarm 共用）

| 項目 | 規格 |
| :--- | :--- |
| 外形 / 額定 | OCP M-CRPS，長 `185 mm`，`>170 W/in³`；**`5.6 kW`** 主輸出 |
| AC 輸入 | `180–305 VAC`, `47–63 Hz`；基準點 `230 VAC / 50 Hz` 與 `277 VAC / 60 Hz` |
| 內部母線 | `400 V DC`（DC 設定帶 `±1%`），母線電容 `C_bus = 1800 µF` |
| 主輸出 | **`54 V DC / 103.7 A`**（AI Rack / ORv3 M-CRPS）；另 `12 V Aux 36 W`（housekeeping 耗電計入 S6；外部 12VSB 不計入輸出 → 保守） |
| 負載點 | `5/10/20/50/100% = 280 / 560 / 1120 / 2800 / 5600 W` |
| 80 PLUS Ruby | 效率 `≥ 90.0 / 91.0 / 95.0 / 96.5 / 92.0 %`；PF `≥ 0.90 @5%`、`≥ 0.96 @20/50/100%` |
| OCP M-CRPS §5.1.1 | iTHD `5–10% ≤ 8.5%`、`10–20% < 7.5%`、`20–50% < 5.0%`、`50–100% < 3.5%`；PF `10% > 0.92`、`20% > 0.96`、`50% > 0.98`、`100% > 0.99` |
| 負載管理（與韌體 `#18` 同一組門檻） | PFC Phase-2 Shedding：`< 22%` 單相 / `> 27%` 雙相（中心 25%）；SR Gate-Drive Shedding + LLC Hybrid Burst：`< 12%` 進入 / `> 15%` 退出 |

## 2. 全系統方塊圖

```mermaid
flowchart LR
    AC["AC 180-305 VAC"] --> S1["S1 Fuse 40A + 2x Relay<br/>2-stage CM nanocrystalline + DM 35uH<br/>CX1=CX2=0.68uF, Rd2-Cd2 5.6ohm/1.8uF"]
    S1 --> S2["S2 2-phase interleaved 3LFC Totem-Pole PFC<br/>CoolSiC 400V IMT40R011M2H x8 + CoolMOS S7 x4<br/>70 kHz/sw, 140 kHz/phase, L0=120uH"]
    S2 --> BUS(("400 V DC bus<br/>1800 uF"))
    BUS --- S3["S3 Parallel Active Hold-up Buffer<br/>Cbuf 1120uF 380->100V, aux boost<br/>standby < 1.2 W"]
    BUS --> S4A["S4 LLC phase A (FB CoolGaN)<br/>matrix planar 2 elem 11:3"]
    BUS --> S4B["S4 LLC phase B (FB CoolGaN)<br/>matrix planar 2 elem 11:3"]
    S4A --> SR["Direct-soldered SR<br/>OptiMOS 6 ISC022N10NM6 x16"]
    S4B --> SR
    SR --> S5["S5 ORing 4x IPT015N10N5<br/>busbar + connector"]
    S5 --> OUT["54 V / 103.7 A"]
    BUS --> S6["S6 GaN QR aux flyback<br/>dual MCU + isolators + fan"]
    S6 -. bias .-> S2
    S6 -. bias .-> S4A
```

```text
AC ─┬─[F 40A]─[2x Relay ∥ NTC]─[CM1]─[L_DM1 35µH]─┬─[CM2]─[L_DM2 35µH]─┬───────────────┐
    │                                          C_X1 0.68µF              C_X2 0.68µF ∥ (R_d2 5.6Ω + C_d2 1.8µF)
    │                                                                                 │
    │   ┌──────── 3LFC phase A (S1a..S4a, C_fly 10µF) ── L_A 120µH ──┐                 │
    └── │                                                           ├── AC node ──────┘
        └──────── 3LFC phase B (S1b..S4b, C_fly 10µF) ── L_B 120µH ──┘   slow leg: S7 x2 ∥ x2
                 │ 400 V bus (C_bus 1800 µF) ── Buffer: aux boost ← C_buf 1120 µF (380→100 V)
                 ├── FB-LLC A: 4x CoolGaN → L_r 5.16µH + C_r 40.1nF → T_A (2 elem, 11:3 each) → FB-SR x8 ─┐
                 ├── FB-LLC B: 4x CoolGaN → L_r 5.16µH + C_r 40.1nF → T_B (2 elem, 11:3 each) → FB-SR x8 ─┴─ ORing x4 → 54 V
                 └── InnoSwitch3-EP PowiGaN QR flyback → 12 V aux / MCU / drivers / fan
```

## 3. 全機損耗帳本總表（`wc` 認證基準）

### 3.1 230 VAC / 50 Hz

| 負載 | P_out (W) | P_in (W) | S1 (W) | S2 (W) | S3 (W) | S4 (W) | S5 (W) | S6 (W) | **ΣP_loss (W)** | Ruby 允許上限 (W) | **效率 (%)** | Ruby 門檻 | 裕度 | PF | iTHD 輸入值 |
| :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5% | 280.0 | 294.60 | 0.93 | 4.64 | 0.63 | 4.99 | 0.06 | 3.35 | **14.60** | 31.11 | **95.044** | 90.0% | +5.044% | 0.9984 | 5.01% |
| 10% | 560.0 | 580.18 | 1.06 | 5.28 | 0.63 | 9.38 | 0.20 | 3.64 | **20.18** | 55.38 | **96.522** | 91.0% | +5.522% | 0.9995 | 2.87% |
| 20% | 1120.0 | 1165.98 | 1.58 | 7.50 | 0.63 | 30.72 | 0.75 | 4.80 | **45.98** | 58.95 | **96.056** | 95.0% | +1.056% | 0.9998 | 1.63% |
| 50% | 2800.0 | 2885.48 | 4.69 | 20.55 | 0.63 | 46.14 | 4.81 | 8.66 | **85.48** | 101.55 | **97.038** | 96.5% | +0.538% | 1.0000 | 0.95% |
| 100% | 5600.0 | 5827.78 | 17.88 | 56.52 | 0.63 | 107.33 | 20.86 | 24.58 | **227.78** | 486.96 | **96.091** | 92.0% | +4.091% | 1.0000 | 0.59% |

### 3.2 277 VAC / 60 Hz

| 負載 | P_out (W) | P_in (W) | S1 (W) | S2 (W) | S3 (W) | S4 (W) | S5 (W) | S6 (W) | **ΣP_loss (W)** | Ruby 允許上限 (W) | **效率 (%)** | Ruby 門檻 | 裕度 | PF | iTHD 輸入值 |
| :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5% | 280.0 | 294.04 | 0.96 | 4.05 | 0.63 | 4.99 | 0.06 | 3.35 | **14.04** | 31.11 | **95.224** | 90.0% | +5.224% | 0.9977 | 5.01% |
| 10% | 560.0 | 579.40 | 1.05 | 4.52 | 0.63 | 9.38 | 0.20 | 3.64 | **19.40** | 55.38 | **96.651** | 91.0% | +5.651% | 0.9993 | 2.87% |
| 20% | 1120.0 | 1164.37 | 1.39 | 6.11 | 0.63 | 30.69 | 0.75 | 4.80 | **44.37** | 58.95 | **96.189** | 95.0% | +1.189% | 0.9998 | 1.63% |
| 50% | 2800.0 | 2880.05 | 3.53 | 16.35 | 0.63 | 46.06 | 4.81 | 8.66 | **80.05** | 101.55 | **97.221** | 96.5% | +0.721% | 0.9999 | 0.95% |
| 100% | 5600.0 | 5808.32 | 12.56 | 42.56 | 0.63 | 107.14 | 20.86 | 24.58 | **208.32** | 486.96 | **96.413** | 92.0% | +4.413% | 1.0000 | 0.59% |

### 3.3 典型角 (`typ`，datasheet typical) 參考

| 負載 | 230 VAC ΣP_loss (W) | 230 VAC 效率 (%) | 277 VAC ΣP_loss (W) | 277 VAC 效率 (%) |
| :---: | ---: | ---: | ---: | ---: |
| 5% | 12.51 | 95.724 | 12.08 | 95.863 |
| 10% | 17.07 | 97.042 | 16.48 | 97.142 |
| 20% | 38.18 | 96.703 | 36.93 | 96.808 |
| 50% | 70.18 | 97.555 | 65.97 | 97.698 |
| 100% | 185.42 | 96.795 | 170.28 | 97.049 |

> [!NOTE]
> **PF / iTHD 欄位說明**：iTHD 輸入值直接取自 `spice_bench/bench_spice_results.json` 的 After 結果（230 VAC，平頂電網 `THDv = 2.01%`），277 VAC 沿用同值；PF = `cos φ1 / √(1+THD²)`，其中 `cos φ1` 由實體 `C_X1+C_X2+C_d2 = 3.16 µF` 的無功經韌體 Virtual-C_X 補償後殘留 15% 計算。此 PF 僅用於把 `P_in` 換成 `I_rms` 以計算 I²R 損耗，iTHD 的實證歸 02 報告。

> [!WARNING]
> **20% 是輕載裕度最小點**：`wc` 230 VAC 為 **96.056%**（Ruby 95.0%，裕度 +1.056%），甚至略低於 10% 點 (96.522%)。原因：20% 已退出 Hybrid Burst（`> 15%`），兩相 LLC 全速連續切換，其固定損（矩陣鐵損、C_oss 遲滯、ZVS 關斷、16 顆 SR 閘極驅動）全額出現。若量產需再加大 20% 裕度，可選擇讓 LLC B 相跟隨 PFC Phase-2 Shedding 旗標（`< 22%`）一起關閉 —— 但此行為不在目前韌體契約內，本帳本**未**計入。

## 4. 元件級損耗明細表（`wc`，單位 W，與 JSON `stage_components_W` 一一對應）

### 4.1 230 VAC / 50 Hz

**S1 輸入 + 2 級 EMI + 雙繼電器**

| 元件 / 機制 | JSON key | 5% | 10% | 20% | 50% | 100% |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| 保險絲 fuse | `fuse` | 0.004 | 0.014 | 0.057 | 0.364 | 1.573 |
| 雙並聯繼電器接點 | `relay_contacts` | 0.003 | 0.010 | 0.042 | 0.255 | 1.040 |
| 繼電器線圈保持 (PWM economizer) | `relay_coils_hold` | 0.340 | 0.340 | 0.340 | 0.340 | 0.340 |
| AC 入口連接器 + L/N PCB | `connector_pcb` | 0.006 | 0.022 | 0.091 | 0.574 | 2.476 |
| 奈米晶 CM choke 銅損 (2 級) | `cm_chokes_copper` | 0.020 | 0.076 | 0.311 | 1.969 | 8.488 |
| CM choke 鐵損 | `cm_chokes_core` | 0.130 | 0.130 | 0.130 | 0.130 | 0.130 |
| DM choke 銅損 (3LFC 減半 DCR) | `dm_chokes_copper` | 0.007 | 0.029 | 0.116 | 0.738 | 3.183 |
| DM choke 鐵損 | `dm_chokes_core` | 0.104 | 0.104 | 0.104 | 0.104 | 0.104 |
| R_d2–C_d2 阻尼 (工頻) | `RdCd_damping_LF` | 0.095 | 0.095 | 0.095 | 0.095 | 0.095 |
| R_d2–C_d2 阻尼 (PFC 高頻漣波) | `RdCd_damping_HF` | 0.218 | 0.234 | 0.277 | 0.010 | 0.016 |
| C_X ESR | `xcap_esr` | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| C_X 放電 IC | `xcap_discharge_ic` | 0.003 | 0.003 | 0.003 | 0.003 | 0.003 |
| 輸入功率計量 Hall | `input_power_metering_hall` | 0.001 | 0.004 | 0.017 | 0.105 | 0.430 |
| **小計** | `stage_loss_W.S1_input_EMI_relays` | **0.930** | **1.061** | **1.583** | **4.688** | **17.878** |

**S2 雙相交錯 3LFC 圖騰柱 PFC**

| 元件 / 機制 | JSON key | 5% | 10% | 20% | 50% | 100% |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| 快臂 CoolSiC 導通 I²R(Tj) | `fast_leg_conduction` | 0.066 | 0.213 | 0.822 | 2.599 | 11.163 |
| 快臂切換 E_on/E_off/Q_oss·V | `fast_leg_switching_Eon_Eoff_Eoss` | 1.746 | 1.860 | 2.036 | 4.232 | 5.168 |
| 慢臂 CoolMOS S7 導通 | `slow_leg_conduction` | 0.012 | 0.045 | 0.189 | 1.267 | 5.986 |
| PFC 電感鐵損 (Steinmetz + DC-bias) | `inductor_core_steinmetz` | 1.866 | 1.927 | 2.056 | 4.229 | 4.757 |
| PFC 電感銅損 (工頻) | `inductor_copper_LF` | 0.045 | 0.176 | 0.721 | 2.311 | 10.142 |
| PFC 電感銅損 (140 kHz AC) | `inductor_copper_HF` | 0.018 | 0.020 | 0.024 | 0.054 | 0.090 |
| C_fly ESR | `cfly_esr` | 0.003 | 0.009 | 0.036 | 0.109 | 0.439 |
| C_fly 均壓/預充網路 | `cfly_balance_precharge_network` | 0.020 | 0.020 | 0.020 | 0.040 | 0.040 |
| 400 V 母線電容 ESR (2f + HF) | `dc_link_cap_esr` | 0.046 | 0.178 | 0.718 | 3.950 | 16.066 |
| PFC 功率迴路 PCB | `pcb_traces` | 0.003 | 0.013 | 0.051 | 0.220 | 0.966 |
| 電流/電壓感測 | `current_voltage_sense` | 0.041 | 0.044 | 0.057 | 0.093 | 0.255 |
| 快臂閘極驅動 (含隔離偏壓) | `gate_drive_fast` | 0.673 | 0.673 | 0.673 | 1.345 | 1.345 |
| 慢臂閘極驅動 | `gate_drive_slow` | 0.101 | 0.101 | 0.101 | 0.101 | 0.101 |
| **小計** | `stage_loss_W.S2_3LFC_TP_PFC` | **4.639** | **5.278** | **7.502** | **20.549** | **56.518** |

**S3 並聯主動 Hold-up 緩衝**

| 元件 / 機制 | JSON key | 5% | 10% | 20% | 50% | 100% |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| 緩衝電容漏電補充 | `cap_leakage_makeup` | 0.150 | 0.150 | 0.150 | 0.150 | 0.150 |
| 涓流充電器靜態 | `trickle_charger_quiescent` | 0.287 | 0.287 | 0.287 | 0.287 | 0.287 |
| 緩衝電壓感測 | `buffer_voltage_sense` | 0.018 | 0.018 | 0.018 | 0.018 | 0.018 |
| 輔助 Boost 控制器待機 | `aux_boost_controller_standby` | 0.172 | 0.172 | 0.172 | 0.172 | 0.172 |
| **小計** | `stage_loss_W.S3_active_holdup_buffer` | **0.628** | **0.628** | **0.628** | **0.628** | **0.628** |

**S4 350 kHz GaN 矩陣 LLC + SR**

| 元件 / 機制 | JSON key | 5% | 10% | 20% | 50% | 100% |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| 原邊 CoolGaN 導通 | `gan_primary_conduction` | 0.500 | 1.000 | 2.434 | 5.408 | 17.633 |
| 原邊 ZVS 關斷損 | `gan_zvs_turnoff` | 0.346 | 0.691 | 3.454 | 3.454 | 3.454 |
| 原邊 C_oss 遲滯損 | `gan_coss_hysteresis` | 0.483 | 0.966 | 4.830 | 4.830 | 4.830 |
| 原邊 GaN 驅動 | `gan_gate_drive` | 0.283 | 0.327 | 0.913 | 0.913 | 0.913 |
| 矩陣變壓器鐵損 | `transformer_core` | 0.674 | 1.347 | 6.734 | 6.734 | 6.734 |
| 變壓器原邊銅損 (R_ac) | `transformer_primary_cu` | 0.718 | 1.435 | 3.522 | 7.472 | 22.642 |
| 變壓器副邊銅損 + 端接 PCB | `transformer_secondary_cu_pcb` | 0.179 | 0.357 | 0.284 | 1.862 | 8.044 |
| 原邊母線/開關節點 PCB | `primary_pcb_bus_switchnode` | 0.069 | 0.138 | 0.339 | 0.718 | 2.177 |
| L_r 鐵損 | `Lr_core` | 0.055 | 0.109 | 0.227 | 0.549 | 2.002 |
| L_r 銅損 | `Lr_copper` | 0.110 | 0.221 | 0.542 | 1.150 | 3.483 |
| C_r ESR | `Cr_esr` | 0.041 | 0.082 | 0.203 | 0.411 | 1.158 |
| SR 導通 | `sr_conduction` | 0.521 | 1.041 | 0.821 | 5.620 | 25.958 |
| SR 閘極驅動 | `sr_gate_drive` | 0.625 | 1.227 | 6.060 | 6.060 | 6.060 |
| SR 體二極體死區 + Q_rr | `sr_body_diode_deadtime_qrr` | 0.039 | 0.077 | 0.155 | 0.387 | 0.776 |
| 輸出電容 ESR | `output_cap_esr` | 0.009 | 0.019 | 0.015 | 0.094 | 0.379 |
| Hybrid-Burst 進出能量 | `burst_transitions` | 0.341 | 0.341 | 0.000 | 0.000 | 0.000 |
| 2f 母線漣波追頻附加損 | `bus_ripple_tracking` | 0.000 | 0.000 | 0.186 | 0.480 | 1.083 |
| B 相待機 | `phaseB_idle_quiescent` | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| **小計** | `stage_loss_W.S4_LLC_matrix_SR` | **4.991** | **9.379** | **30.719** | **46.142** | **107.326** |

**S5 輸出銅排 + ORing**

| 元件 / 機制 | JSON key | 5% | 10% | 20% | 50% | 100% |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| ORing MOSFET ×4 | `oring_mosfets` | 0.013 | 0.052 | 0.214 | 1.448 | 6.590 |
| ORing 控制器 | `oring_controller` | 0.020 | 0.020 | 0.020 | 0.020 | 0.020 |
| 輸出銅排 | `busbar` | 0.010 | 0.041 | 0.166 | 1.085 | 4.648 |
| 輸出金手指/連接器 | `output_connector` | 0.014 | 0.055 | 0.222 | 1.447 | 6.198 |
| 輸出電流分流器 | `current_shunt` | 0.003 | 0.011 | 0.043 | 0.269 | 1.075 |
| 輸出濾波器 | `output_filter` | 0.005 | 0.020 | 0.083 | 0.543 | 2.324 |
| **小計** | `stage_loss_W.S5_output_ORing` | **0.064** | **0.199** | **0.748** | **4.812** | **20.856** |

**S6 輔助源 + 雙 MCU + 風扇**

| 元件 / 機制 | JSON key | 5% | 10% | 20% | 50% | 100% |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| 雙 MCU | `dual_mcu` | 0.575 | 0.575 | 0.575 | 0.575 | 0.575 |
| 數位隔離器 + ΣΔ | `isolators_sigma_delta` | 0.310 | 0.310 | 0.310 | 0.310 | 0.310 |
| PMBus/感測/邏輯 | `pmbus_sensors_misc` | 0.287 | 0.287 | 0.287 | 0.287 | 0.287 |
| 副邊 5 V/3.3 V 偏壓 | `secondary_bias_rails` | 0.345 | 0.345 | 0.345 | 0.345 | 0.345 |
| 智慧風扇 | `fan` | 1.115 | 1.317 | 1.885 | 5.333 | 19.800 |
| GaN QR 輔助 Flyback 轉換損 | `aux_flyback_conversion` | 0.716 | 0.800 | 1.399 | 1.811 | 3.258 |
| **小計** | `stage_loss_W.S6_aux_mcu_fan` | **3.348** | **3.635** | **4.802** | **8.662** | **24.576** |

### 4.2 277 VAC / 60 Hz

**S1 輸入 + 2 級 EMI + 雙繼電器**

| 元件 / 機制 | JSON key | 5% | 10% | 20% | 50% | 100% |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| 保險絲 fuse | `fuse` | 0.002 | 0.010 | 0.039 | 0.250 | 1.077 |
| 雙並聯繼電器接點 | `relay_contacts` | 0.002 | 0.007 | 0.029 | 0.175 | 0.712 |
| 繼電器線圈保持 (PWM economizer) | `relay_coils_hold` | 0.340 | 0.340 | 0.340 | 0.340 | 0.340 |
| AC 入口連接器 + L/N PCB | `connector_pcb` | 0.004 | 0.015 | 0.062 | 0.394 | 1.695 |
| 奈米晶 CM choke 銅損 (2 級) | `cm_chokes_copper` | 0.013 | 0.052 | 0.214 | 1.352 | 5.813 |
| CM choke 鐵損 | `cm_chokes_core` | 0.130 | 0.130 | 0.130 | 0.130 | 0.130 |
| DM choke 銅損 (3LFC 減半 DCR) | `dm_chokes_copper` | 0.005 | 0.020 | 0.080 | 0.507 | 2.180 |
| DM choke 鐵損 | `dm_chokes_core` | 0.104 | 0.104 | 0.104 | 0.104 | 0.104 |
| R_d2–C_d2 阻尼 (工頻) | `RdCd_damping_LF` | 0.198 | 0.198 | 0.198 | 0.198 | 0.198 |
| R_d2–C_d2 阻尼 (PFC 高頻漣波) | `RdCd_damping_HF` | 0.156 | 0.163 | 0.182 | 0.007 | 0.009 |
| C_X ESR | `xcap_esr` | 0.001 | 0.001 | 0.001 | 0.001 | 0.001 |
| C_X 放電 IC | `xcap_discharge_ic` | 0.003 | 0.003 | 0.003 | 0.003 | 0.003 |
| 輸入功率計量 Hall | `input_power_metering_hall` | 0.001 | 0.003 | 0.012 | 0.072 | 0.295 |
| **小計** | `stage_loss_W.S1_input_EMI_relays` | **0.959** | **1.046** | **1.394** | **3.533** | **12.557** |

**S2 雙相交錯 3LFC 圖騰柱 PFC**

| 元件 / 機制 | JSON key | 5% | 10% | 20% | 50% | 100% |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| 快臂 CoolSiC 導通 I²R(Tj) | `fast_leg_conduction` | 0.046 | 0.147 | 0.564 | 1.783 | 7.635 |
| 快臂切換 E_on/E_off/Q_oss·V | `fast_leg_switching_Eon_Eoff_Eoss` | 1.729 | 1.830 | 1.990 | 4.116 | 4.879 |
| 慢臂 CoolMOS S7 導通 | `slow_leg_conduction` | 0.008 | 0.031 | 0.130 | 0.870 | 4.099 |
| PFC 電感鐵損 (Steinmetz + DC-bias) | `inductor_core_steinmetz` | 1.351 | 1.380 | 1.445 | 2.951 | 3.249 |
| PFC 電感銅損 (工頻) | `inductor_copper_LF` | 0.031 | 0.121 | 0.495 | 1.587 | 6.946 |
| PFC 電感銅損 (140 kHz AC) | `inductor_copper_HF` | 0.013 | 0.014 | 0.016 | 0.034 | 0.051 |
| C_fly ESR | `cfly_esr` | 0.001 | 0.004 | 0.014 | 0.041 | 0.164 |
| C_fly 均壓/預充網路 | `cfly_balance_precharge_network` | 0.020 | 0.020 | 0.020 | 0.040 | 0.040 |
| 400 V 母線電容 ESR (2f + HF) | `dc_link_cap_esr` | 0.037 | 0.144 | 0.580 | 3.252 | 13.200 |
| PFC 功率迴路 PCB | `pcb_traces` | 0.002 | 0.009 | 0.035 | 0.151 | 0.662 |
| 電流/電壓感測 | `current_voltage_sense` | 0.041 | 0.043 | 0.052 | 0.076 | 0.187 |
| 快臂閘極驅動 (含隔離偏壓) | `gate_drive_fast` | 0.673 | 0.673 | 0.673 | 1.345 | 1.345 |
| 慢臂閘極驅動 | `gate_drive_slow` | 0.101 | 0.101 | 0.101 | 0.101 | 0.101 |
| **小計** | `stage_loss_W.S2_3LFC_TP_PFC` | **4.052** | **4.515** | **6.115** | **16.349** | **42.558** |

**S3 並聯主動 Hold-up 緩衝**

| 元件 / 機制 | JSON key | 5% | 10% | 20% | 50% | 100% |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| 緩衝電容漏電補充 | `cap_leakage_makeup` | 0.150 | 0.150 | 0.150 | 0.150 | 0.150 |
| 涓流充電器靜態 | `trickle_charger_quiescent` | 0.287 | 0.287 | 0.287 | 0.287 | 0.287 |
| 緩衝電壓感測 | `buffer_voltage_sense` | 0.018 | 0.018 | 0.018 | 0.018 | 0.018 |
| 輔助 Boost 控制器待機 | `aux_boost_controller_standby` | 0.172 | 0.172 | 0.172 | 0.172 | 0.172 |
| **小計** | `stage_loss_W.S3_active_holdup_buffer` | **0.628** | **0.628** | **0.628** | **0.628** | **0.628** |

**S4 350 kHz GaN 矩陣 LLC + SR**

| 元件 / 機制 | JSON key | 5% | 10% | 20% | 50% | 100% |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| 原邊 CoolGaN 導通 | `gan_primary_conduction` | 0.500 | 1.000 | 2.434 | 5.408 | 17.633 |
| 原邊 ZVS 關斷損 | `gan_zvs_turnoff` | 0.346 | 0.691 | 3.454 | 3.454 | 3.454 |
| 原邊 C_oss 遲滯損 | `gan_coss_hysteresis` | 0.483 | 0.966 | 4.830 | 4.830 | 4.830 |
| 原邊 GaN 驅動 | `gan_gate_drive` | 0.283 | 0.327 | 0.913 | 0.913 | 0.913 |
| 矩陣變壓器鐵損 | `transformer_core` | 0.674 | 1.347 | 6.734 | 6.734 | 6.734 |
| 變壓器原邊銅損 (R_ac) | `transformer_primary_cu` | 0.718 | 1.435 | 3.522 | 7.472 | 22.642 |
| 變壓器副邊銅損 + 端接 PCB | `transformer_secondary_cu_pcb` | 0.179 | 0.357 | 0.284 | 1.862 | 8.044 |
| 原邊母線/開關節點 PCB | `primary_pcb_bus_switchnode` | 0.069 | 0.138 | 0.339 | 0.718 | 2.177 |
| L_r 鐵損 | `Lr_core` | 0.055 | 0.109 | 0.227 | 0.549 | 2.002 |
| L_r 銅損 | `Lr_copper` | 0.110 | 0.221 | 0.542 | 1.150 | 3.483 |
| C_r ESR | `Cr_esr` | 0.041 | 0.082 | 0.203 | 0.411 | 1.158 |
| SR 導通 | `sr_conduction` | 0.521 | 1.041 | 0.821 | 5.620 | 25.958 |
| SR 閘極驅動 | `sr_gate_drive` | 0.625 | 1.227 | 6.060 | 6.060 | 6.060 |
| SR 體二極體死區 + Q_rr | `sr_body_diode_deadtime_qrr` | 0.039 | 0.077 | 0.155 | 0.387 | 0.776 |
| 輸出電容 ESR | `output_cap_esr` | 0.009 | 0.019 | 0.015 | 0.094 | 0.379 |
| Hybrid-Burst 進出能量 | `burst_transitions` | 0.341 | 0.341 | 0.000 | 0.000 | 0.000 |
| 2f 母線漣波追頻附加損 | `bus_ripple_tracking` | 0.000 | 0.000 | 0.155 | 0.401 | 0.897 |
| B 相待機 | `phaseB_idle_quiescent` | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| **小計** | `stage_loss_W.S4_LLC_matrix_SR` | **4.991** | **9.379** | **30.688** | **46.062** | **107.140** |

**S5 輸出銅排 + ORing**

| 元件 / 機制 | JSON key | 5% | 10% | 20% | 50% | 100% |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| ORing MOSFET ×4 | `oring_mosfets` | 0.013 | 0.052 | 0.214 | 1.448 | 6.590 |
| ORing 控制器 | `oring_controller` | 0.020 | 0.020 | 0.020 | 0.020 | 0.020 |
| 輸出銅排 | `busbar` | 0.010 | 0.041 | 0.166 | 1.085 | 4.648 |
| 輸出金手指/連接器 | `output_connector` | 0.014 | 0.055 | 0.222 | 1.447 | 6.198 |
| 輸出電流分流器 | `current_shunt` | 0.003 | 0.011 | 0.043 | 0.269 | 1.075 |
| 輸出濾波器 | `output_filter` | 0.005 | 0.020 | 0.083 | 0.543 | 2.324 |
| **小計** | `stage_loss_W.S5_output_ORing` | **0.064** | **0.199** | **0.748** | **4.812** | **20.856** |

**S6 輔助源 + 雙 MCU + 風扇**

| 元件 / 機制 | JSON key | 5% | 10% | 20% | 50% | 100% |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| 雙 MCU | `dual_mcu` | 0.575 | 0.575 | 0.575 | 0.575 | 0.575 |
| 數位隔離器 + ΣΔ | `isolators_sigma_delta` | 0.310 | 0.310 | 0.310 | 0.310 | 0.310 |
| PMBus/感測/邏輯 | `pmbus_sensors_misc` | 0.287 | 0.287 | 0.287 | 0.287 | 0.287 |
| 副邊 5 V/3.3 V 偏壓 | `secondary_bias_rails` | 0.345 | 0.345 | 0.345 | 0.345 | 0.345 |
| 智慧風扇 | `fan` | 1.115 | 1.317 | 1.885 | 5.333 | 19.800 |
| GaN QR 輔助 Flyback 轉換損 | `aux_flyback_conversion` | 0.716 | 0.800 | 1.399 | 1.811 | 3.258 |
| **小計** | `stage_loss_W.S6_aux_mcu_fan` | **3.348** | **3.635** | **4.802** | **8.662** | **24.576** |

## 5. Stage 1：輸入 + 2 級 EMI + 雙並聯突波繼電器

### 5.1 設計方程式

- 輸入電流：`I_ac,rms = P_in / (V_ac · PF)`；各串聯阻抗損耗 `P = I_ac,rms² · R(T)`，銅/接點 `R(T) = R20·[1 + 0.00393(T−20)]`。
- **3LFC 縮減 DM 電感**：3LFC 最大伏秒積 = 2-Level 的 1/4（`ΔI_max = V_bus/(16·L·f_sw)` vs `V_bus/(4·L·f_sw)`），兩級 LC 等衰減時 `L_DM` 可由 `70 µH` 減為 **`35 µH`**；同磁芯下 `N → N/√2`，`DCR ∝ N²` → **DCR 減半**（`1.80 → 0.90 mΩ`/件）。50% 負載 230 VAC 省下 **0.74 W** DM 銅損，100% 省 **3.18 W**。
- **R_d–C_d 並聯阻尼（Middlebrook / Erickson 最佳阻尼）**：`R0 = √(L/C_X2)`，`n = C_d/C_X2`，`R_d,opt = R0·√[(2+n)(4+3n) / (2n²(4+n))]`，`Q_opt = √(2(2+n))/n`；並以 6000 點頻掃數值求 `Q = max|Z_out(jω)|/R0`。

### 5.2 EMI 濾波器參數與阻尼結果

| 參數 | 數值 |
| :--- | :--- |
| `C_X1 + C_X2` | **1.36 µF** (`0.68 + 0.68`) ≤ 1.5 µF ✔ |
| `C_d2` / `R_d2` | `1.80 µF` / **`5.6 Ω`**（理論最佳 `5.54 Ω`）|
| `L_DM1 = L_DM2` | `35 µH` |
| PFC 側段 `R0` / `n` | `7.174 Ω` / `2.647` |
| 未阻尼諧振 `f_res = 1/(2π√(L·C_X2))` | **`32.62 kHz`**（含 C_d 低頻極限 `17.08 kHz`）|
| **阻尼後 `Q`（數值）** | **`1.152`**（理論 `1.152`）**< 1.2 ✔**，峰值頻率 `21.54 kHz` |
| 電網側段 (L_DM1, C_X1) | 未掛 R_d（`f_res = 32.62 kHz`），經與 PFC 側段耦合阻尼 |
| 兩級耦合 `‖Z_out‖` 峰值 | `13.55 Ω` @ `12.73 kHz`（= `1.89·R0`）|
| 兩級耦合電網→PFC 電壓增益峰值 | `2.68` @ `12.06 kHz` |
| DM 電流衰減 @ 280 kHz | `74.5 dB` |

> [!NOTE]
> 與 02 SPICE 報告的對照：02 bench 使用相同的 `C_X1 = C_X2 = 0.68 µF`、`L_DM = 35 µH`、`C_d = 1.8 µF`，但 `R_d = 15 Ω` 並搭配韌體主動虛擬阻尼。硬體 BOM 以**純被動最佳值 `R_d2 = 5.6 Ω`** 定案（`15 Ω` 時被動 `Q ≈ 2.17` 不滿足 `< 1.2`）——阻尼更強，對 iTHD 只會更保守。耦合模態（約 12–13 kHz）遠高於 PFC 電流環頻寬 (~4.5 kHz)，PFC 負阻抗只存在於環路頻寬內，Middlebrook 互動不成立。R_d2 屬「工頻近無損」：230 VAC 時工頻損耗僅 `0.095 W`。

### 5.3 Stage 1 元件

| 位置 | 料號 / 規格 | 關鍵參數 |
| :--- | :--- | :--- |
| 保險絲 | Littelfuse 505-series class 6.3x32 mm ceramic, 40 A / 500 VAC (UL 248-14) | `R_cold = 1.8 mΩ` |
| 突波繼電器 | Panasonic LF-G ALFG2PF12 class (33 A, 12 V coil) x2 parallel (NTC bypass) | `R_contact = 3.0 mΩ`/顆，保持 `0.17 W`/顆 |
| CM choke ×2 | VAC VITROPERM 500F nanocrystalline toroid (T60006-L20xx-W4xx) / Proterial FINEMET FT-3KM | DCR `2.4 mΩ`/繞組 |
| DM choke ×4 | Magnetics High Flux 60u toroid DM choke, split L/N | `35 µH`/級 |
| X 電容 / 阻尼 | TDK/EPCOS B32923C3684 class (0.68 uF X2 305 VAC MKP) x2; C_d2 = 1.8 uF X2 MKP + R_d2 = 5.6 Ohm 3 W (2x 11 Ohm 2512 parallel) | ESR `15 mΩ` |
| C_X 放電 | Power Integrations CAPZero-2 CAP200DG | `0.003 W` |
| 輸入計量 | TI TMCS1133 Hall (0.67 mOhm) in AC line for PMBus P_in metering (+-1 %) | `0.67 mΩ` |

## 6. Stage 2：雙相交錯 3-Level Flying-Cap 無橋圖騰柱 PFC

### 6.1 設計方程式（`py` 以每相半工頻週期 1440 點數值積分）

- 3LFC 開關節點在 `{0, V_bus/2}`（`|v| < V_bus/2`）或 `{V_bus/2, V_bus}` 之間以 `f_eff = 2·f_sw = 140 kHz` 切換：
  - `m = |v|/(V_bus/2)`（或 `|v|/(V_bus/2) − 1`），`ΔI_pp(θ) = (V_bus/2)·m(1−m) / (f_eff · L(i))`，最大 `V_bus/(16·L·f_sw)`。
- 導通：任一時刻電流流經 2 顆快臂元件 → `P_cond = N_ph · 2 · ⟨i² + ΔI²/12⟩ · R_DS(on)(Tj)`；CoolSiC G2 `R(T) = R25·[1 + 0.0028(T−25)]`。
- 切換（每 `f_eff` 週期一次硬開通 + 一次關斷）：`i_v = i − ΔI/2`，`i_p = i + ΔI/2`；
  - `i_v ≥ 0`：`E_on = Q_oss·(V_bus/2) + 0.35·i_v + 0.006·i_v²` µJ（`Q_oss·V` = 自身 E_oss + 互補管 `Q·V − E_oss`，硬開通的物理下限）；
  - `−I_crit < i_v < 0`：部分 ZVS `E_on = Q_oss·V·(1 − (i_v/I_crit)²)`，`I_crit = 2·Q_oss / t_dead = 2.20 A`；`E_off = 0.07·i_p` µJ。
- 慢臂（工頻）：`P = I_ac² · R_DS(on)(Tj) / N_par`；CoolMOS S7 `R(T) = R25·(T_K/298)^2.4`。
- 電感：`L(i) = L0 / [1 + (H/H50)^p]`，`H = 0.4πN·i/l_e`（Oe）；鐵損 `P_v = k·B_pk^β·f^α`（Kool Mµ 60µ 擬合，`B_pk = L·ΔI/(2N·A_e)`）× DC-bias 係數 `[1 + (1 − L/L0)]`。
- C_fly 電流：飛跨電容只在 `V_bus/2` 狀態在路徑上 → `I_Cfly,rms² = ⟨i²·frac_Cfly⟩`；`ΔV_Cfly = |i|·t_state / C_fly`。
- 母線電容：`I_2f = I_dc/√2`、`ESR_2f = tanδ/(2π·2f·C)`；HF 分量 `I_dc²·(16V_bus/(3πV_pk) − 1)`（交錯抵消 0.35）+ LLC 輸入 HF。

### 6.2 關鍵設計值（`wc` 計算輸出）

| 參數 | 5% | 50% | 100% |
| :--- | ---: | ---: | ---: |
| 工作相數 | 1 | 2 | 2 |
| 每相電流峰值 (A) | 1.81 | 8.87 | 17.92 |
| `L(i)` 最小值 (µH)（`L0 = 120.0 µH`）| 115.07 | 91.85 | 69.26 |
| 最大漣波 `ΔI_pp` (A) | 3.09 | 3.81 | 4.98 |
| 最大 `ΔV_Cfly,pp` (V) | 0.80 | 3.90 | 7.87 |
| CoolSiC Tj / S7 Tj (°C) | 67.8 / 62.2 | 92.5 / 82.5 | 120.0 / 105.0 |
| 閘極驅動總功率 (W) | 0.774 | 1.446 | 1.446 |

`L(i)` 擬合（`H50 = 102.4 Oe`、`p = 1.24`）同時對齊 02 bench 的 `L0 = 120 µH → 91.55 µH (50%) → 69.27 µH (100%)`；本帳本得 `91.85 / 69.26 µH`。韌體 `PowderCore_Li_GainScheduler` 的 16 點 LUT 應以此曲線（每相 `0–25 A`）建表。

### 6.3 Stage 2 元件與磁性規格

| 位置 | 料號 / 規格 | 數量 | 模型參數 |
| :--- | :--- | :---: | :--- |
| 快臂 S1–S4 (每相) | Infineon CoolSiC 400 V G2 IMT40R011M2H (TOLL, 11 mOhm typ)；替代 TI LMG3522R030 (650 V GaN, integrated driver) | 8 | `R25 = 11.0 mΩ` typ、`Q_oss(200V) = 55 nC`、`Q_g = 60 nC @ 0/18 V`、`t_dead = 50 ns` |
| 慢臂 (工頻) | Infineon CoolMOS S7 IPQC60R010S7 (600 V, 10 mOhm max, QDPAK TSC) | 4 (2 並 × 2) | `R25 = 8.5 mΩ`、`Q_g = 318 nC` |
| 隔離驅動 | Infineon EiceDRIVER 1EDB8275F (isolated, 1-ch) / TI UCC21330 | 12 | `0.05 W`/通道，隔離偏壓 η = 80% |
| PFC 電感 (每相) | Magnetics Kool Mu 60u toroid 0077083A7 (OD 46.7 mm, A_L 81 nH/T^2 +-8 %, binned), 38 T Litz | 2 | `N = 38`、`A_e = 1.99 cm²`、`l_e = 10.74 cm`、`V_e = 21.3 cm³`、`R_dc,20 = 21.0 mΩ`、`R_ac/R_dc(140k) = 1.30` |
| C_fly (每相) | TDK CeraLink LP B58031U5105M062 (1 uF/500 V) x10 per phase (C_eff ~10 uF @200 V); alt Murata KC3/U2J 630 V MLCC array or TDK B32674 film | 2 組 | `C = 10 µF`、陣列 ESR `1.2 mΩ` |
| C_fly 預充 | 2x 1 MOhm balancing/pre-charge network per phase + PWM-blocking interlock abs(Vcfly - Vbus/2) < 10 V | — | 均壓網路 `2 MΩ` |
| 母線電容 | 450 V 560 uF snap-in x3 (Nippon Chemi-Con KMR / Rubycon USR class) + 6x 20 uF/450 V film (TDK B32776 class) | — | `C = 1800 µF`、`tanδ(2f) = 0.08`、`ESR_HF = 6 mΩ` |
| 感測 | TI TMCS1133 Hall (0.67 mOhm primary) per phase; AMC1306M25 bus/Cfly sigma-delta | — | — |

**C_fly 預充電路**：上電時 PWM 全鎖，母線經繼電器旁路前的 NTC 緩升；每相 C_fly 透過 `2 × 1 MΩ` 均壓分壓 + 小電流預充 MOSFET 被拉到 `V_bus/2`；韌體互鎖 `|V_Cfly − 0.5·V_bus| < 10 V` 才釋放 PWM（`spice_results.json`：未預充時 `V_DS` 峰值 `401 V` vs 預充後 `200.7 V`）。

## 7. Stage 3：並聯主動 Hold-up 能量緩衝（Auxiliary Boost）

| 項目 | 方程式 | 數值 |
| :--- | :--- | :--- |
| 需求能量（契約式） | `5600 W × 12 ms / η_buf` (`η_buf = 0.97`) | **69.28 J** |
| 緩衝電容 | Nichicon/Rubycon 450 V 560 uF snap-in x2 (C_buf = 1.12 mF) | `C_buf = 1120 µF`，`V_max = 380 V` → `V_min = 100 V` |
| 可用能量 | `0.5·C_buf·(V_max² − V_min²)` | **75.26 J ≥ 69.28 J ✔**（裕度 8.64%）|
| 最小 C_buf | `2E/(V_max² − V_min²)` | `1030.9 µF` |
| −10% 容差 + 主母線貢獻 | `E_buf·0.9 + 0.5·C_bus·(400² − 370²)` | `67.74 + 20.79 J` ✔ |
| 待機涓流損耗 | 漏電補充 + 充電器靜態 + 感測 + 控制器待機 | **0.628 W < 1.2 W ✔** |

緩衝支路平時不串在主功率路徑（Boost 開關常閉鎖、無主電流流過），所以**穩態只有涓流損耗**；斷電時 Boost 把 `C_buf` 從 380 V 抽到 100 V 維持母線 `≥ 370 V`。開關：Infineon CoolMOS 600 V CFD7 + CoolSiC 650 V diode aux boost (normally off)。

### 7.1 與傳統 280–400 V 寬增益 LLC 的循環損耗差（量化）

傳統做法：Hold-up 靠母線從 400 V 掉到 280 V，LLC 需 `1.43×` 增益 → `L_n ≈ 3.5`、`Q ≈ 0.35`：`L_m = 25.3 µH`、`I_m,pk = 11.30 A`；本設計 `L_n = 10`：`L_m = 51.6 µH`、`I_m,pk = 5.54 A`。多出的激磁電流造成 `ΔP = ΔI_m,rms²·R_pri,path + 4·f·k_off·ΔI_m,pk²`（每相）：

| 負載 | 5% | 10% | 20% | 50% | 100% |
| :--- | ---: | ---: | ---: | ---: | ---: |
| 230 VAC / 50 Hz 傳統寬增益 LLC 額外損耗 (W) | 2.56 | 5.13 | 25.54 | 26.15 | 27.22 |
| 277 VAC / 60 Hz 傳統寬增益 LLC 額外損耗 (W) | 2.56 | 5.13 | 25.54 | 26.15 | 27.22 |

→ 50% 負載省下 **26.15 W（≈ 0.91% 效率）**；這就是「並聯緩衝 + 定壓母線 + `f_sw = f_r`」對 Ruby 的核心貢獻。

## 8. Stage 4：350 kHz CoolGaN 雙相矩陣平面變壓器 LLC + 貼焊 SR

### 8.1 諧振槽設計（`f_sw = f_r`, DCX）

| 參數 | 方程式 | 數值 |
| :--- | :--- | :--- |
| 拓撲 | 2 相交錯全橋 LLC；每相 1 顆矩陣變壓器 = 2 個元素，原邊串聯、副邊各自全橋 SR 後並聯 | — |
| 匝比 | `n = 2·N_p/N_s = 2·11/3` | **`7.333`**（每元素副邊理想 `54.55 V`）|
| 等效負載 | `R_ac = 8n²V_o/(π²I_o,ph)` | `45.40 Ω` |
| 特性阻抗 | `Z_r = Q·R_ac` (`Q = 0.25`) | `11.349 Ω` |
| `L_r` / `C_r` | `Z_r/ω_r` / `1/(ω_r Z_r)` | **`5.16 µH` / `40.07 nF`** |
| `L_m` | `L_n·L_r` (`L_n = 10`) | **`51.6 µH`** |
| 激磁電流 | `I_m,pk = V_bus/(4L_m f_r)` | `5.54 A` pk / `3.20 A` rms |
| ZVS | `t_ZVS = 2Q_oss/I_m,pk` vs `t_dead` | `29.6 ns` vs `40 ns` → 裕度 **1.35** ✔ |
| 變壓器磁通 | `B_pk = (V_bus/2)/(4N_p f_r A_e)` | `59.0 mT` |
| 2f 母線漣波 @100% | `ΔV_pk = P/(2·ω_line·C_bus·V_bus)` | `±12.66 V`（`3.17%`），追頻最低 `f/f_r = 0.866`；`0.75·f_r` 增益能力 `1.071` |

> [!NOTE]
> DC 工作點鎖在 `f_sw = f_r`；`±1%` 的母線 DC 帶寬用於輸出電壓微調。2f 漣波以「低於 f_r 的窄帶追頻（FHA 反解）+ 全橋相移降增益」吸收，其附加激磁損以 `bus_ripple_tracking` 項逐點計入。

### 8.2 損耗方程式

- 原邊：`I_pri = √[(π/(2√2)·I_o/n)² + I_m,rms²]`，全橋 4 管 `P = 4·(I_pri/√2)²·R(Tj)`；GaN `R(T) = R25·(T_K/298)^2.2`。
- ZVS 關斷 `4·f·k_off·I_m,pk²`；**C_oss 遲滯損** `4·f·E_hys`（`E_hys = 1.5 µJ`，Zulauf/Rivas, IEEE TPEL 2018）。
- 變壓器鐵損 `P_v = P_ref·(f/f_ref)^α·(B/B_ref)^β`（3F46/PC200，`P_ref = 90 kW/m³ @350 kHz, 50 mT, 100°C`）；銅損 `I_pri²·R_pri,ac`、`N_e·I_sec,rms²·(R_sec,ac + R_pcb)`，`I_sec,rms = π/(2√2)·I_o/N_e`。
- SR（全橋，每顆半週導通）：`I_SR,rms = I_sec,rms/√2`，`P = N_SR·I_SR,rms²·R(Tj)`；閘極 `N_SR·Q_g·V_drv·f/η`；體二極體窗 `t_bd = 8 ns < 10 ns`：`I_edge = I_pk·π·t_bd/(T/2)`，`Q_rr,eff = Q_rr,ds·√(I_edge/I_F)·√((di/dt)/(di/dt)_ds)`。
- **輕載（`< 12%`）**：SR Gate-Drive Shedding = 關閉 LLC B 相（原邊 + 8 顆 SR 閘極脈衝全停，SR 閘極損直接減半）；A 相以 `P_on = 1400 W` 封包做 Hybrid Burst，佔空比 `D = P_out/P_on`（5%：`D = 0.200`；10%：`D = 0.400`），封包進出能量 `f_burst·(2E_oss + 5%·E_tank)`，`f_burst = 3000 Hz`。前級 PFC 保持單相連續切換（不打嗝）。

### 8.3 Stage 4 元件

| 位置 | 料號 / 規格 | 數量 | 參數 |
| :--- | :--- | :---: | :--- |
| 原邊全橋 | Infineon CoolGaN 650 V G5 IGLT65R025D2 (TOLT, 30 mOhm max) - full bridge x2 phases；替代 TI LMG3522R030 / LMG3526R030 | 8 | `R25 = 27.5 mΩ`、`Q_oss(400V) = 82 nC`、`Q_g = 11 nC`、`t_dead = 40 ns` |
| GaN 驅動 | Infineon EiceDRIVER 1EDF5673K (CoolGaN isolated driver) | 8 | `0.06 W`/通道 |
| 矩陣變壓器 | Custom matrix planar, 2 elements/phase on shared 4-leg core, Ferroxcube 3F46 / TDK PC200 | 2 (4 元素) | `A_e = 220 mm²`、`V_e = 9.5 cm³`/元素、`N_p:N_s = 11:3`/元素、`R_pri,ac = 52 mΩ`、`R_sec,ac = 1.40 mΩ`/元素 |
| 諧振電感 L_r | Discrete planar E32/6/20 3F46, gapped | 2 | `5.16 µH`、`B_full = 60 mT`、`R_ac = 16 mΩ` |
| 諧振電容 C_r | Murata KCM/GRM C0G 630 V MLCC array | 2 組 | `40.07 nF`、ESR `4 mΩ` |
| 同步整流 SR | Infineon OptiMOS 6 ISC022N10NM6 (100 V, 1.8 mOhm typ / 2.24 max, SuperSO8)；替代 TI CSD19536KTT (100 V) | 16 | `R25 = 1.8 mΩ` typ、`Q_g = 73 nC @ 10 V`、`Q_rr,ds = 60 nC` |
| SR 驅動 | Infineon 2EDN7524F dual low-side driver | 8 | — |

| 運轉點 (230 VAC) | 模式 | I_pri,rms (A) | I_SR,rms (A) | R_GaN(hot) (mΩ) | R_SR(hot) (mΩ) |
| :---: | :--- | ---: | ---: | ---: | ---: |
| 5% | SR gate-drive shedding (phase B off) + phase-A hybrid burst | 5.06 | 10.18 | 48.72 | 3.138 |
| 10% | SR gate-drive shedding (phase B off) + phase-A hybrid burst | 5.06 | 10.18 | 48.72 | 3.138 |
| 20% | 2-phase continuous, f_sw = f_r | 3.56 | 4.08 | 47.96 | 3.091 |
| 50% | 2-phase continuous, f_sw = f_r | 5.07 | 10.20 | 52.62 | 3.377 |
| 100% | 2-phase continuous, f_sw = f_r | 8.51 | 20.44 | 60.93 | 3.884 |

（burst 模式列出的是 A 相封包期間 `P_on` 的電流。）

## 9. Stage 5 / Stage 6

| Stage | 位置 | 料號 / 規格 | 參數 |
| :--- | :--- | :--- | :--- |
| S5 | ORing | Infineon OptiMOS 5 IPT015N10N5 (100 V, 1.5 mOhm max, TOLL) x4 parallel + TI LM5050-1 | `R25 = 1.2 mΩ` typ ×4 並聯 |
| S5 | 銅排 / 金手指 / 分流器 / 輸出濾波 | busbar + M-CRPS 電源刀片 | `0.30 / 0.40 / 0.10 / 0.15 mΩ` |
| S6 | 輔助電源 | Power Integrations InnoSwitch3-EP PowiGaN INN3679C (QR, 750 V GaN) from 400 V bus | `P_loss = 0.25 W + 0.10·P_load` |
| S6 | MCU | Infineon PSoC Control C3 (PSC3M5) primary + secondary; alt TI TMS320F28P550 / F28P650 | `0.50 W` |
| S6 | 隔離 / ΣΔ | TI ISO7741 x3 + AMC1306M25 x3 (alt Infineon ISOFACE / 2DIB) | `0.27 W` |
| S6 | 風扇 | Delta GFC0412DS-class 40x40x56 dual-rotor 12 V | `P = 0.60 + 17.4·s³` W，`s = 0.25 + 0.75·x^1.00` |

| 230 VAC | 5% | 10% | 20% | 50% | 100% |
| :--- | ---: | ---: | ---: | ---: | ---: |
| 輸出電流 (A) | 5.19 | 10.37 | 20.74 | 51.85 | 103.70 |
| S5 壓降 (V) | 0.007 | 0.015 | 0.030 | 0.077 | 0.162 |
| 風扇轉速比 s | 0.287 | 0.325 | 0.400 | 0.625 | 1.000 |
| 輔助源負載 (W) | 4.66 | 5.50 | 11.49 | 15.61 | 30.08 |
| 輔助 Flyback η | 0.867 | 0.873 | 0.891 | 0.896 | 0.902 |

能量記帳規則：閘極驅動與繼電器線圈功率計在其所屬 Stage（S1/S2/S4），但其能量經 400 V → 輔助 Flyback 供應，故 Flyback 轉換損在 S6 對「全部輔助負載」計算；PFC 處理功率 `P_PFC,out = P_out + L3 + L4 + L5 + L6 + P_gate,PFC + P_coil`，確保 `P_in = P_out + ΣL` 恆等。

## 10. 12.2 V / 459 A 輸出比較（230 VAC，`wc`）

同一 PFC/原邊，副邊改為中心抽頭 + 40 V OptiMOS 6 ~0.75 mΩ 級（每位置 6 並、`V_drv = 7 V`），ORing 改 25 V 級 ×12、12 V 銅排/連接器 `0.16 mΩ`：

| 負載 | I_out @12.2 V (A) | 副邊+輸出損 54 V (W) | 副邊+輸出損 12.2 V (W) | **Δ 損耗 (W)** | 效率 54 V (%) | 效率 12.2 V (%) |
| :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 5% | 22.95 | 1.44 | 1.52 | **+0.08** | 95.044 | 95.018 |
| 10% | 45.90 | 2.92 | 3.34 | **+0.42** | 96.522 | 96.452 |
| 20% | 91.80 | 8.08 | 11.79 | **+3.71** | 96.056 | 95.752 |
| 50% | 229.51 | 18.84 | 29.93 | **+11.09** | 97.038 | 96.666 |
| 100% | 459.02 | 62.07 | 102.61 | **+40.54** | 96.091 | 95.428 |

→ 12.2 V 在 50% 已吃掉 11.09 W（−0.372% 效率，`wc` 50% 剩 96.666%，與 96.85% 量產目標已無裕度），證明 **54 V 輸出是 5.6 kW Ruby 的必要條件**。

## 11. 熱與佈局規則

1. **3LFC 換流迴路**：每相 S1–S4 + C_fly 陣列放在同一面，C_fly 的 CeraLink/MLCC 緊貼 S2/S3 汲源（`L_loop < 3 nH`）；外迴路 (S1/S4 + 母線薄膜電容) `< 5 nH`。兩相間距對稱，以免 `d_skew_cal` 過大。
2. **C_fly 預充與量測**：`V_Cfly` 以 AMC1306 隔離量測，分壓電阻 ≥ 3 顆串聯（爬電距離 `≥ 2.5 mm @ 200 V`）；預充 MOSFET 與 PWM 鎖定互鎖為硬體 AND。
3. **熱點**：`wc` 100% 時 CoolSiC `Tj = 120°C`、S7 `Tj = 105°C`；TOLL/QDPAK/TOLT 皆用頂部散熱 (TSC) 共用均溫板，TIM `≤ 0.3 K·cm²/W`。
4. **矩陣變壓器**：原副邊交錯疊層（P-S-S-P-…），副邊 SR **零引線貼焊**於繞組出口；原邊加靜電遮蔽層，CM 位移電流回流至原邊母線負端。
5. **SR 體二極體窗 `< 10 ns`**：以 V_DS 自適應關斷 + 預測導通；SR 閘極迴路 `< 2 nH`，驅動器緊鄰每組 4 顆 SR。
6. **EMI**：R_d2–C_d2 緊貼 C_X2；CM choke 兩級間以接地隔牆分隔；`DM 衰減 @280 kHz = 74.5 dB`（未計 CM 漏感的額外 DM 電感）。
7. **風道**：進風 → EMI/PFC 電感 → 3LFC → 母線電容 → LLC/SR → 出風；電解電容置於最冷區（壽命 `L = L0·2^((Tr−Tc)/10)`）。

## 12. 假設、限制與待實測驗證項

- 料號以 2024–2026 公開資料為準；標示「class / 系列」者（保險絲、繼電器、奈米晶磁芯、電解/薄膜電容、C0G 陣列、矩陣磁芯）需於 EVT 前以供應商確認最終訂購碼與安規認證。
- 切換能量 (`E_on/E_off`、`E_hys`、`k_off`) 為 datasheet 曲線級模型，必須以雙脈衝測試 (DPT) 在 `200 V / 400 V` 實測取代。
- 熱模型為負載線性近似；PFC/LLC 電感與變壓器鐵損需以實測 `B–H` 迴線 + 熱像儀校正。
- iTHD 取自 02 SPICE（230 VAC），277 VAC 沿用；PF 依賴韌體 Virtual-C_X 補償（實體 `C_X1+C_X2+C_d2 = 3.16 µF`）與 ATE 校準。
- 外部 12VSB 未計入輸出（保守）；若依 CRPS 比例加載並計入，效率只會上升。

## 13. Assertion 清單（111 / 111 PASS）

<details><summary>展開全部 assertion</summary>

| # | 檢查 | 結果 | 細節 |
| ---: | :--- | :---: | :--- |
| 1 | 230VAC_50Hz 5% eff >= Ruby 90.0% | PASS | eta=95.044% |
| 2 | 230VAC_50Hz 5% sum(stage)==total (1e-6 W) | PASS |  |
| 3 | 230VAC_50Hz 5% P_in == P_out + losses | PASS |  |
| 4 | 230VAC_50Hz 5% eta == Pout/(Pout+Ploss) | PASS |  |
| 5 | 230VAC_50Hz 5% no negative loss | PASS |  |
| 6 | 230VAC_50Hz 5% fixed-point converged | PASS |  |
| 7 | 230VAC_50Hz 5% Ruby PF >= 0.90 | PASS | PF=0.9984 |
| 8 | 230VAC_50Hz 5% iTHD alloc within M-CRPS | PASS |  |
| 9 | 230VAC_50Hz 10% eff >= Ruby 91.0% | PASS | eta=96.522% |
| 10 | 230VAC_50Hz 10% sum(stage)==total (1e-6 W) | PASS |  |
| 11 | 230VAC_50Hz 10% P_in == P_out + losses | PASS |  |
| 12 | 230VAC_50Hz 10% eta == Pout/(Pout+Ploss) | PASS |  |
| 13 | 230VAC_50Hz 10% no negative loss | PASS |  |
| 14 | 230VAC_50Hz 10% fixed-point converged | PASS |  |
| 15 | 230VAC_50Hz 10% Ruby PF >= 0.90 | PASS | PF=0.9995 |
| 16 | 230VAC_50Hz 10% M-CRPS PF > 0.92 | PASS |  |
| 17 | 230VAC_50Hz 10% iTHD alloc within M-CRPS | PASS |  |
| 18 | 230VAC_50Hz 20% eff >= Ruby 95.0% | PASS | eta=96.056% |
| 19 | 230VAC_50Hz 20% sum(stage)==total (1e-6 W) | PASS |  |
| 20 | 230VAC_50Hz 20% P_in == P_out + losses | PASS |  |
| 21 | 230VAC_50Hz 20% eta == Pout/(Pout+Ploss) | PASS |  |
| 22 | 230VAC_50Hz 20% no negative loss | PASS |  |
| 23 | 230VAC_50Hz 20% fixed-point converged | PASS |  |
| 24 | 230VAC_50Hz 20% Ruby PF >= 0.96 | PASS | PF=0.9998 |
| 25 | 230VAC_50Hz 20% M-CRPS PF > 0.96 | PASS |  |
| 26 | 230VAC_50Hz 20% iTHD alloc within M-CRPS | PASS |  |
| 27 | 230VAC_50Hz 50% eff >= Ruby 96.5% | PASS | eta=97.038% |
| 28 | 230VAC_50Hz 50% sum(stage)==total (1e-6 W) | PASS |  |
| 29 | 230VAC_50Hz 50% P_in == P_out + losses | PASS |  |
| 30 | 230VAC_50Hz 50% eta == Pout/(Pout+Ploss) | PASS |  |
| 31 | 230VAC_50Hz 50% no negative loss | PASS |  |
| 32 | 230VAC_50Hz 50% fixed-point converged | PASS |  |
| 33 | 230VAC_50Hz 50% Ruby PF >= 0.96 | PASS | PF=1.0000 |
| 34 | 230VAC_50Hz 50% M-CRPS PF > 0.98 | PASS |  |
| 35 | 230VAC_50Hz 50% iTHD alloc within M-CRPS | PASS |  |
| 36 | 230VAC_50Hz 100% eff >= Ruby 92.0% | PASS | eta=96.091% |
| 37 | 230VAC_50Hz 100% sum(stage)==total (1e-6 W) | PASS |  |
| 38 | 230VAC_50Hz 100% P_in == P_out + losses | PASS |  |
| 39 | 230VAC_50Hz 100% eta == Pout/(Pout+Ploss) | PASS |  |
| 40 | 230VAC_50Hz 100% no negative loss | PASS |  |
| 41 | 230VAC_50Hz 100% fixed-point converged | PASS |  |
| 42 | 230VAC_50Hz 100% Ruby PF >= 0.96 | PASS | PF=1.0000 |
| 43 | 230VAC_50Hz 100% M-CRPS PF > 0.99 | PASS |  |
| 44 | 230VAC_50Hz 100% iTHD alloc within M-CRPS | PASS |  |
| 45 | 230VAC_50Hz 50% eta >= production floor 96.85% | PASS | eta50=97.038% |
| 46 | 277VAC_60Hz 5% eff >= Ruby 90.0% | PASS | eta=95.224% |
| 47 | 277VAC_60Hz 5% sum(stage)==total (1e-6 W) | PASS |  |
| 48 | 277VAC_60Hz 5% P_in == P_out + losses | PASS |  |
| 49 | 277VAC_60Hz 5% eta == Pout/(Pout+Ploss) | PASS |  |
| 50 | 277VAC_60Hz 5% no negative loss | PASS |  |
| 51 | 277VAC_60Hz 5% fixed-point converged | PASS |  |
| 52 | 277VAC_60Hz 5% Ruby PF >= 0.90 | PASS | PF=0.9977 |
| 53 | 277VAC_60Hz 5% iTHD alloc within M-CRPS | PASS |  |
| 54 | 277VAC_60Hz 10% eff >= Ruby 91.0% | PASS | eta=96.651% |
| 55 | 277VAC_60Hz 10% sum(stage)==total (1e-6 W) | PASS |  |
| 56 | 277VAC_60Hz 10% P_in == P_out + losses | PASS |  |
| 57 | 277VAC_60Hz 10% eta == Pout/(Pout+Ploss) | PASS |  |
| 58 | 277VAC_60Hz 10% no negative loss | PASS |  |
| 59 | 277VAC_60Hz 10% fixed-point converged | PASS |  |
| 60 | 277VAC_60Hz 10% Ruby PF >= 0.90 | PASS | PF=0.9993 |
| 61 | 277VAC_60Hz 10% M-CRPS PF > 0.92 | PASS |  |
| 62 | 277VAC_60Hz 10% iTHD alloc within M-CRPS | PASS |  |
| 63 | 277VAC_60Hz 20% eff >= Ruby 95.0% | PASS | eta=96.189% |
| 64 | 277VAC_60Hz 20% sum(stage)==total (1e-6 W) | PASS |  |
| 65 | 277VAC_60Hz 20% P_in == P_out + losses | PASS |  |
| 66 | 277VAC_60Hz 20% eta == Pout/(Pout+Ploss) | PASS |  |
| 67 | 277VAC_60Hz 20% no negative loss | PASS |  |
| 68 | 277VAC_60Hz 20% fixed-point converged | PASS |  |
| 69 | 277VAC_60Hz 20% Ruby PF >= 0.96 | PASS | PF=0.9998 |
| 70 | 277VAC_60Hz 20% M-CRPS PF > 0.96 | PASS |  |
| 71 | 277VAC_60Hz 20% iTHD alloc within M-CRPS | PASS |  |
| 72 | 277VAC_60Hz 50% eff >= Ruby 96.5% | PASS | eta=97.221% |
| 73 | 277VAC_60Hz 50% sum(stage)==total (1e-6 W) | PASS |  |
| 74 | 277VAC_60Hz 50% P_in == P_out + losses | PASS |  |
| 75 | 277VAC_60Hz 50% eta == Pout/(Pout+Ploss) | PASS |  |
| 76 | 277VAC_60Hz 50% no negative loss | PASS |  |
| 77 | 277VAC_60Hz 50% fixed-point converged | PASS |  |
| 78 | 277VAC_60Hz 50% Ruby PF >= 0.96 | PASS | PF=0.9999 |
| 79 | 277VAC_60Hz 50% M-CRPS PF > 0.98 | PASS |  |
| 80 | 277VAC_60Hz 50% iTHD alloc within M-CRPS | PASS |  |
| 81 | 277VAC_60Hz 100% eff >= Ruby 92.0% | PASS | eta=96.413% |
| 82 | 277VAC_60Hz 100% sum(stage)==total (1e-6 W) | PASS |  |
| 83 | 277VAC_60Hz 100% P_in == P_out + losses | PASS |  |
| 84 | 277VAC_60Hz 100% eta == Pout/(Pout+Ploss) | PASS |  |
| 85 | 277VAC_60Hz 100% no negative loss | PASS |  |
| 86 | 277VAC_60Hz 100% fixed-point converged | PASS |  |
| 87 | 277VAC_60Hz 100% Ruby PF >= 0.96 | PASS | PF=1.0000 |
| 88 | 277VAC_60Hz 100% M-CRPS PF > 0.99 | PASS |  |
| 89 | 277VAC_60Hz 100% iTHD alloc within M-CRPS | PASS |  |
| 90 | 277VAC_60Hz 50% eta >= production floor 96.85% | PASS | eta50=97.221% |
| 91 | 230V 50% eta inside production window 96.85-97.05% | PASS | eta50=97.038% |
| 92 | C_X1 + C_X2 <= 1.5 uF | PASS |  |
| 93 | EMI PFC-side section (L_DM2, C_X2 // R_d2-C_d2) damping Q < 1.2 | PASS | 1.152 |
| 94 | Hold-up 0.5*C*(Vmax^2-Vmin^2) >= 5600*0.012/eta_buf | PASS | 75.26 J >= 69.28 J |
| 95 | Hold-up incl. bus cap at -10% C_buf >= requirement | PASS |  |
| 96 | Buffer standby trickle < 1.2 W | PASS | 0.628 W |
| 97 | LLC Ln = Lm/Lr = 10 | PASS |  |
| 98 | LLC primary ZVS margin >= 1.2 | PASS | 1.35 |
| 99 | SR body-diode window < 10 ns | PASS |  |
| 100 | 230VAC_50Hz LLC 2f-ripple tracking stays within 0.75*f_r (FHA) | PASS | fn_min=0.866 |
| 101 | 230VAC_50Hz 5% legacy wide-gain LLC penalty >= 0 | PASS |  |
| 102 | 230VAC_50Hz 10% legacy wide-gain LLC penalty >= 0 | PASS |  |
| 103 | 230VAC_50Hz 20% legacy wide-gain LLC penalty >= 0 | PASS |  |
| 104 | 230VAC_50Hz 50% legacy wide-gain LLC penalty >= 0 | PASS |  |
| 105 | 230VAC_50Hz 100% legacy wide-gain LLC penalty >= 0 | PASS |  |
| 106 | 277VAC_60Hz LLC 2f-ripple tracking stays within 0.75*f_r (FHA) | PASS | fn_min=0.885 |
| 107 | 277VAC_60Hz 5% legacy wide-gain LLC penalty >= 0 | PASS |  |
| 108 | 277VAC_60Hz 10% legacy wide-gain LLC penalty >= 0 | PASS |  |
| 109 | 277VAC_60Hz 20% legacy wide-gain LLC penalty >= 0 | PASS |  |
| 110 | 277VAC_60Hz 50% legacy wide-gain LLC penalty >= 0 | PASS |  |
| 111 | 277VAC_60Hz 100% legacy wide-gain LLC penalty >= 0 | PASS |  |

</details>

## 14. 參考依據

1. CLEAResult / 80 PLUS — *80 PLUS Ruby (230 V / 277 V Redundant Data Center)*：`90/91/95/96.5/92 %`。
2. Open Compute Project — *M-CRPS Base Specification*, §5.1.1 Power Factor & iTHD。
3. Infineon — CoolSiC™ MOSFET 400 V G2 (`IMT40R011M2H`/`IMT40R025M2H`, 3-level PFC for AI server)、CoolGaN™ 650 V G5 (`IGLT65R025D2`)、CoolMOS™ S7 (`IPQC60R010S7`)、OptiMOS™ 6 100 V (`ISC022N10NM6`)、OptiMOS™ 5 (`IPT015N10N5`)、EiceDRIVER™、PSoC™ Control C3。
4. Texas Instruments — `LMG3522R030`/`LMG3526R030`、`TMCS1133`、`AMC1306M25`、`ISO7741`、`LM5050-1`、C2000™ `F28P55x/F28P65x`；PMP41166 (3LFC + Baby Boost)。
5. R. W. Erickson & D. Maksimović, *Fundamentals of Power Electronics*, Ch. 10 (Input filter design, optimal R_d–C_d damping)。
6. G. Zulauf, S. Park, W. Liang, K. Surakitbovorn, J. Rivas, *C_OSS Losses in 600 V GaN Power Semiconductors in Soft-Switched, High- and Very-High-Frequency Power Converters*, IEEE TPEL, 2018。
7. Magnetics Inc. — *Kool Mµ® Powder Core Catalog*（core-loss & DC-bias curves）；Ferroxcube 3F46 / TDK PC200 datasheets。

