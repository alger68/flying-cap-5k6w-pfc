# 03｜數位控制韌體演算法與產線 ATE 校準規範
## 5.6 kW AI Server M-CRPS｜80 PLUS Ruby + OCP M-CRPS Sec 5.1.1 iTHD｜2 相交錯 3-Level Flying Cap 無橋圖騰柱 PFC

> [!IMPORTANT]
> 本規範的每一個數字都可以由兩支程式重算出來，文件與程式碼一一對應：
> * [pfc_ruby_control_core.c](./pfc_ruby_control_core.c)：ISO C11 / FP32 量產參考實作（8 大演算法 + Flash 校準紀錄 + ATE 數學 + 主機端平均化電力級模型），內含 `-DPFC_CORE_SELFTEST` 單元測試（**195 項全數通過**）。
> * [verify_control_math.py](./verify_control_math.py)：獨立的離散時間迴路數學驗證（相位裕度、閉迴路特徵值、Notch、遲滯防抖、C/Python 參數逐位元比對，以及與硬體 BOM 模型 `loss_budget_5k6w.py` 的跨切片一致性）（**49 項全數通過**）。

```bash
# 1) 冒煙測試（不含單元測試，仍可連結執行）
clang -std=c11 -Wall -Wextra -Werror -O2 -o /tmp/test_pfc_core ruby_solution/pfc_ruby_control_core.c -lm && /tmp/test_pfc_core
# 2) 完整單元測試 + 閉迴路整合測試
clang -std=c11 -Wall -Wextra -Werror -DPFC_CORE_SELFTEST -O2 -o /tmp/test_pfc_core ruby_solution/pfc_ruby_control_core.c -lm && /tmp/test_pfc_core
# 3) 迴路數學與參數一致性驗證
python3 ruby_solution/verify_control_math.py
# 4) 韌體庫建置（移除主機測試框架與 main）：加 -DPFC_CORE_LIBRARY
```

---

## 一、驗證結果摘要（給審查者的一頁版）

| 驗證項目 | 規格要求 | 驗證結果 | 來源 |
| :--- | :---: | :---: | :--- |
| 電流迴路相位裕度（47–63 Hz × 400/460 V × L(i)/L₀ = 1.00…0.25，含 ATE 微調角落共 256 組） | > 45° | **最差 49.63°**（L=L₀ 時 61.33°） | `verify_control_math.py` (a1) |
| 電流迴路增益裕度 | > 6 dB | **最差 30.74 dB**（標稱 30.91 dB） | 同上 |
| 電流迴路穿越頻率（0 A → 38 A） | ≈ 4.5 kHz | **4482–4703 Hz**（未排程時飆到 11.77 kHz、PM 只剩 23.4°） | 同上 |
| 閉迴路特徵值 | \|z\| < 1 | **最大 0.99988**（全部 256 組） | 同上（狀態空間） |
| 1f / 3f / 5f / 7f / 9f 追蹤／排斥 \|S\| | — | **−75.9 / −61.9 / −56.0 / −51.2 / −46.6 dB**（50 Hz；60 Hz 為 −74.3…−45.0 dB） | 同上 |
| 電壓迴路相位裕度（50/60 Hz、400/460 V） | > 45° | **71.8°–73.5°**，f_c = 10.69–12.23 Hz，GM = 50.9–52.1 dB | (a2) |
| 2f Notch（100/120 Hz，±1 Hz 抖動） | ≥ 25 dB | **−30.9 / −32.5 dB**；滿載 H3 注入 **6.01 % → 0.171 %** | (a2) |
| 5 % → 100 % → 5 % 負載斜坡（±3 % 雜訊）切相／SR／LLC 轉態次數 | 零抖動 | **剛好 2 / 2 / 2 次**，C 編譯碼與 Python float32 複本**逐毫秒一致** | (b) |
| ISR CPU 時間（70 kHz，Ts = 14.286 µs） | < 6.5 µs | **C2000 F28P65x：850 cycles = 4.25 µs**；**PSoC C3：988 cycles = 5.49 µs** | (d) |
| 閉迴路平均化模型 iTHD（4 種線電壓 × 5 個負載點，2.5 % 削頂 THDv） | M-CRPS 5.1.1 | **全部 20 點 PASS**（230 V/5 %：3.57 %；305 V/63 Hz/5 % 極限角：8.27 % vs 8.5 %） | C self-test [10] |
| 基波位移因數 cos φ₁（含 5 % 載） | > 0.999 | **≥ 0.99922**（305 V/63 Hz/5 %），230 V 全負載 ≥ 0.99991 | C self-test [10] |

> [!WARNING]
> C 自測 [10] 的 iTHD 數字來自**週期平均化（averaged）**電力級模型：含 L(i) 軟飽和、ADC 12-bit 量化、Hall 1 µs 群延遲與 ±0.2 A 零偏、Q_oss +10 % 誤差、Cx、2f 母線漣波與 2.5 % 削頂電網，但**不含**開關漣波、EMI 濾波器 LC 諧振與 PCB 雜訊。它證明的是「控制律本身的諧波上限」，切換級實機非理想效應以 `02_非理想實機環境SPICE壓力測試報告.md` 與第六章的實驗室 Playbook 收斂。

---

## 二、控制架構與任務分割

### 2.1 系統控制方塊圖

```mermaid
flowchart LR
    subgraph ADC["ADC / SDFM 同步取樣 (CTR=0)"]
        VAC["v_ac"]
        VBUS["v_bus"]
        IL["i_L1, i_L2 (TMCS1133 Hall)"]
        VCF["V_cfly1, V_cfly2 (AMC1306)"]
    end
    VAC --> SPLL["[1] SOGI-SPLL<br/>theta, omega, V_pk"]
    SPLL --> ZC["[7b] ZC 軟交接狀態機<br/>-2.5/-1.5/+1.0/+2.5 deg"]
    IL --> AZ["[2] 過零 Auto-Zero<br/>+ DCM 重建"]
    ZC -- "quiet window" --> AZ
    VBUS --> VL["[8] 電壓迴路 10 kHz<br/>2f Notch + PI + 負載前饋"]
    VL -- "P_cmd -> G_eq" --> REF["[4] 純淨正弦基準<br/>G_eq V_pk sin(theta)"]
    SPLL --> CX["[3] 虛擬 C_X<br/>-omega C_x V_pk cos(theta)"]
    CX --> REF
    REF --> LI["[6] L(i) 增益排程<br/>Kp = Kp0 L(i)/L0"]
    REF --> COSS["[7a] C_oss 二段式<br/>死區 + 伏秒 LUT"]
    REF --> PR["[5] PI + PR 1f/3f/5f/7f/9f<br/>delta 係數雙二階 + 抗飽和"]
    AZ --> PR
    LI --> PR
    VAC --> FF["[4] 瞬時 v_ac 佔空比前饋<br/>1 - |v_ac|/v_bus"]
    PR --> MOD["調變合成<br/>m = sgn(v)(1-d_ff) - u - sgn(i) dm"]
    FF --> MOD
    COSS --> MOD
    VCF --> BAL["[8] C_fly 主動均壓<br/>+ Skew 校準"]
    MOD --> BAL
    BAL --> PWM["HRPWM 載波對 A/B<br/>(d+delta, d-delta), 死區"]
    ZC --> PWM
    MM["[8] Ruby 模式管理 1 kHz<br/>切相 / SR 切驅動 / LLC Burst"] --> PWM
    ILK["[8] 預充電互鎖<br/>|V_cfly - V_bus/2| < 10 V"] --> PWM
    FLASH["Flash 校準紀錄 (CRC32)<br/>C_x, offset, skew, k_L"] --> CX
    FLASH --> AZ
    FLASH --> BAL
    FLASH --> LI
```

### 2.2 三層任務分割

| 任務層 | 頻率 | 內容 | 執行位置（C2000 / PSoC C3） |
| :--- | :---: | :--- | :--- |
| **快速 ISR** | 70 kHz（= f_sw，Ts = 14.286 µs） | [1] SPLL、[7b] ZC 狀態機、[2] Auto-Zero、[3][4] 基準與前饋、[6] L(i)、[7a] C_oss LUT、[5] PI+PR ×2 相、[8] C_fly 均壓 ×2、預充電互鎖、HRPWM 更新 | C28x CPU（或 CLA Task1）/ M33 + PPCA |
| **電壓迴路** | 10 kHz（ISR 內 1/7 抽取，7 點平均） | 2f Notch → PI（W/V）+ LLC 側負載前饋 → `P_cmd` | 同上（攤銷 12–14 cycles） |
| **背景任務** | 1 kHz | PR／Notch 頻率自適應重設計（`tan()` 雙精度）、Ruby 模式管理、自適應母線電壓參考、Flash/通訊/遙測 | CPU 背景迴圈 |

### 2.3 關鍵參數總表（與 BOM 模型逐位元一致）

| 參數 | 值 | 依據 |
| :--- | :---: | :--- |
| 每相 PFC 電感 L₀ | **120.00 µH**（Kool Mµ 60µ 0077083A7，A_L = 83.1 nH，N = 38） | `loss_budget_5k6w.py` `L_of_i()` & `02_` SPICE |
| L(i) 軟飽和 | L/L₀ = 1 / (1 + (H/102.4 Oe)^1.24)，H = 4.4462 Oe/A × i；17.9 A 時 −42 %、38 A 時 **0.3496** | 同上 |
| C_fly / C_bus | 10 µF / **1800 µF** | 同上 |
| C_X 總和（C_X1 + C_X2 + C_d1 + C_d2） | **3.16 µF**（0.68 + 0.68 + 0 + 1.80 µF） | 同上（01 BOM / 02 SPICE / 03 FW 三方一致） |
| 快管 Q_oss,eff | 2 × 55 nC @ 200 V = **110 nC**（CoolSiC 400 V G2） | 同上 |
| 電流迴路 Kp₀ / Ki / Kr(1,3,5,7,9) | 8.4820e-3 /A、7.9941 /(A·s)（PI 零點 150 Hz）、0.20 / 0.12 / 0.10 / 0.08 / 0.06 | 第 4.5 節 |
| SPLL PI | Kp = 125.66、Ki = 3947.8（ωn = 2π·10 Hz，ζ = 1.0），SOGI k = 1.0 | 第 4.1 節 |
| 電壓迴路 | Kpv = 54.287 W/V（f_c = 12 Hz）、Kiv = 852.73 W/(V·s)（零點 2.5 Hz）、Notch ζ = 0.35 | 第 4.8 節 |
| 切相／SR／LLC Burst | 22 %↓/27 %↑、12 %↓/15 %↑、12 %↓/15 %↑，最短駐留 20 ms | 與 BOM ModeManager 契約一致 |

---

## 三、ISR 時序與 CPU 週期預算

### 3.1 為什麼預算是 6.5 µs？——把迴路延遲從 1.5 Ts 壓到 1.0 Ts

* ADC 在載波 **CTR = 0** 觸發取樣（三角波中點 = 3LFC 電感電流週期平均值）。
* ISR 必須在 **Ts/2 = 7.143 µs** 內寫完 HRPWM 比較值，PWM 影子暫存器在 **CTR = PRD** 載入 → 計算 + 更新延遲 = 0.5 Ts，加上 ZOH 等效 0.5 Ts，**總延遲 1.0 Ts + Hall 1 µs = 1.07 Ts**。
* 若 ISR 超過 Ts/2 只能等下一個 CTR = 0 載入，延遲變成 1.5 Ts，4.5 kHz 處額外損失 **11.6°** 相位，最差 PM 會從 49.6° 掉到約 38°，直接不及格。因此 6.5 µs（保留 0.64 µs 中斷抖動餘裕）是**硬約束**，不是建議值。

離散模型中，零階保持 + λTs 延遲的積分器植體（modified z-transform）為：

$$G(z)=\frac{V_{bus}}{L(i)}\,T_s\,\frac{(1-\lambda)z+\lambda}{z(z-1)},\qquad \lambda=\frac{0.5T_s+t_{\text{Hall}}}{T_s}=0.570$$

### 3.2 週期預算表（`verify_control_math.py` (d) 逐項加總）

| 區塊 | C2000 F28P65x C28x+TMU @200 MHz (cycles) | PSoC C3 M33 @180 MHz (cycles) |
| :--- | :---: | :---: |
| ISR 進出 + context 保存 | 28 | 24 |
| ADC 讀值與標度（v_ac、v_bus、2×i_L、2×V_cfly） | 34 | 40 |
| [1] SOGI-QSG 雙二階 + 係數更新（1 次除法） | 62 | 70 |
| [1] PLL Park + PI + sin/cos（TMU / CORDIC）+ sqrt | 58 | 96 |
| [2] Auto-Zero 累加 ×2 + 零偏修正 | 22 | 24 |
| [3][4] 虛擬 C_X + 純淨正弦基準 + 佔空比前饋（1 次除法） | 40 | 44 |
| [6] L(i) LUT 內插 + 母線增益正規化（1 次除法） | 36 | 40 |
| [7] C_oss LUT（死區 + 伏秒）內插 | 30 | 34 |
| [7] ZC 軟交接狀態機 | 34 | 38 |
| [5] PI + 5 組諧振器（delta 型 DF2）× 2 相 | 196 | 220 |
| [8] C_fly 均壓 + Skew 校準 × 2 相 | 36 | 40 |
| [8] 預充電互鎖 × 2 + 第二相電流分配斜坡 | 32 | 36 |
| [8] 電壓迴路 + 2f Notch（1/7 攤銷） | 12 | 14 |
| HRPWM / TCPWM 比較值 + 死區暫存器寫入（2 相） | 48 | 56 |
| OVP / OCP / C_fly 故障檢查 + 看門狗 | 40 | 44 |
| 最差 Flash 等待狀態／快取失誤餘裕（+20 %） | 142 | 168 |
| **合計** | **850 cycles = 4.25 µs（Ts 的 30 %）** | **988 cycles = 5.49 µs（Ts 的 38 %）** |

> [!TIP]
> 量產建議：C2000 將 [5] 兩相 PR（196 cycles）搬到 **CLA Task1** 與 CPU 平行執行，CPU 側可降到約 3.3 µs；PSoC C3 則將 [1] 的 sin/cos 與 [5] 的雙二階交給 **PPCA**。主機端參考量測（Apple Silicon，含刺激產生）為每次 ISR 約 150 ns，僅作演算法無無窮迴圈／無異常分支的健全性檢查，**不可**代表目標 MCU 時間——目標時間必須以 GPIO toggle + 示波器或 C2000 `ERAD` / M33 `DWT->CYCCNT` 實測。

---

## 四、八大演算法數學推導

### 4.1 [1] 頻率自適應 SOGI-SPLL（47–63 Hz，免疫 2.5 % 削頂 THDv）

二階廣義積分器（SOGI-QSG）：

$$D(s)=\frac{v'}{v}=\frac{k\omega s}{s^2+k\omega s+\omega^2},\qquad Q(s)=\frac{qv'}{v}=\frac{k\omega^2}{s^2+k\omega s+\omega^2}$$

Tustin 離散化（x = 2kωTs，y = (ωTs)²，每個樣本依 **5 Hz 低通後的 PLL 頻率** 重算，使 SOGI 中心頻率自適應且與 PLL 快速動態解耦）：

$$b_0=\frac{x}{x+y+4},\; a_1=\frac{8-2y}{x+y+4},\; a_2=\frac{x-y-4}{x+y+4},\; q_{b0}=\frac{ky}{x+y+4}$$

Park 相位誤差（以瞬時振幅正規化，使迴路增益與電網電壓無關）：

$$v_q=\alpha\cos\hat\theta+\beta\sin\hat\theta=V\sin(\theta_g-\hat\theta),\qquad e=\frac{v_q}{\sqrt{\alpha^2+\beta^2}}$$

PLL 迴路 θ̂ = (Kp + Ki/s)/s · e，取 ωn = 2π·10 Hz、ζ = 1.0 → Kp = 2ζωn = 125.66、Ki = ωn² = 3947.8。（設計註記：ωn 若取 25 Hz 會與 k=1 SOGI 約 25 Hz 的包絡頻寬交互作用，自測實際觀察到 47/50 Hz 無法鎖定，故降至 10 Hz。）

| 測試（2.5 % 削頂 + 0.5 Hz 階躍） | 最大相位誤差 | 頻率誤差 | V_pk 誤差 | sin θ̂ 的 THD |
| :---: | :---: | :---: | :---: | :---: |
| 47 → 47.5 Hz | 0.110° | 0.0066 Hz | 0.083 % | **0.052 %** |
| 50 → 50.5 Hz | 0.150° | 0.0062 Hz | 0.075 % | **0.046 %** |
| 63 → 63.5 Hz | 0.055° | 0.0047 Hz | 0.062 % | **0.038 %** |

SOGI 在基波處 |D| = 1.0000∠0°、|Q| = 1.0000∠−90°；3f/5f 洩漏 D = 0.351/0.204、Q = 0.117/0.041，再經 10 Hz PLL 迴路平均，sin θ̂ 實質為純正弦。

### 4.2 [2] 過零 Auto-Zero 與 DCM 幾何電流重建

**Auto-Zero**：ZC 狀態機處於 BLANK（所有閘極關閉、I_L 經本體二極體回饋至零）時即為「靜默窗」，寬度 2.5° = **139 µs @50 Hz / 110 µs @63 Hz**。先丟棄 20 µs（2 個樣本）振鈴，再累加 N ≥ 3 個樣本取平均 $\bar i$，以 IIR 更新：

$$I_{os}\leftarrow I_{os}+\alpha(\bar i-I_{os}),\quad \alpha=0.25$$

若 $|\bar i| > 1.5$ A（感測器故障或靜默窗不乾淨）則拒收並計數 `rejects`。自測：0.370 A 零偏 40 個過零窗後殘差 0.3 mA；閉迴路自測中 +0.20 A / −0.15 A 零偏殘差 < 20 mA。這直接消除了 DC 偏磁與 H2 偶次諧波（關閉此功能時 5 % 載 iTHD 由 3.57 % 惡化到 4.88 %、PF 由 0.9988 掉到 0.9834）。

**DCM 幾何重建**（3LFC 開關節點在 {0, V_bus/2}（m < 0.5）或 {V_bus/2, V_bus}（m ≥ 0.5）之間以 f_eff = 2f_sw = 140 kHz 切換）：

| 區域 | 充磁電壓 v_on | 去磁電壓 v_off | 充磁佔比 D₁ |
| :---: | :---: | :---: | :---: |
| m < 0.5 | \|v_ac\| | V_bus/2 − \|v_ac\| | 1 − 2m |
| m ≥ 0.5 | \|v_ac\| − V_bus/2 | V_bus − \|v_ac\| | 2 − 2m |

$$i_{pk}=\frac{v_{on}D_1T_{eff}}{L},\quad D_2=D_1\frac{v_{on}}{v_{off}},\quad \bar i_{DCM}=\tfrac12\,i_{pk}(D_1+D_2)\quad(\text{當 }D_1+D_2<1\text{ 且 }|i_{mid}|<0.6\,i_{pk})$$

邊界（BCM）時兩種估計相等，切換連續。自測以 20 000 點數值波形驗證：四個工作點重建誤差 < 0.01 %，而中點取樣誤差達 25 %–250 %。

### 4.3 [3] 虛擬 C_X 補償

電網電流 = PFC 電感電流 + X 電容電流：$i_g=i_L+C_X\,\dfrac{dv}{dt}=i_L+\omega C_XV_{pk}\cos\theta$。令電感電流命令

$$i_L^*=G_{eq}V_{pk}\sin\theta\;\underbrace{-\;\omega\,C_{x,cal}\,V_{pk}\cos\theta}_{i_{cx,comp}}$$

則 $i_g=G_{eq}V_{pk}\sin\theta+\omega(C_X-C_{x,cal})V_{pk}\cos\theta$，殘餘位移角 $\tan\varphi_1=\omega\,\Delta C\,V_{pk}/I_{pk}$。最嚴苛角落 305 V / 63 Hz / 5 % 載（$C_X=3.16\;\mu\text{F}$，$I_{pk}=1.44\;\text{A}$）：未補償 $\cos\varphi_1=\mathbf{0.9366}$（超前角 20.5°）；完全補償 1.000000；ATE 公差 −5 %（$\Delta C=158\;\text{nF}$）時仍為 **0.999825 > 0.999**。

### 4.4 [4] 純淨正弦電流基準 + 瞬時 v_ac 佔空比前饋

* **電流基準只用 SPLL 純淨基波**：$G_{eq}=2P_{cmd}/V_{pk}^2$，$i^*=w_{zc}\,(G_{eq}V_{pk}\sin\hat\theta+i_{cx,comp})$（過零軟交接權重 $w_{zc}$ 直接乘在電流基準上，絕不拿削頂的實測 v_ac 當模板）。
* **佔空比前饋只用實測瞬時電壓**：$d_{ff}=1-|v_{ac}(t)|/v_{bus,f}$（v_bus 以 2 kHz 低通，保留 100/120 Hz 漣波資訊以精確抵銷）。
* 交流座標下的正規化開關節點命令（[5] 輸出 u = v_L / V_bus，[7a] 輸出 Δm）：

$$m=\operatorname{sgn}(v_{ac})(1-d_{ff})-u-\operatorname{sgn}(i^*)\Delta m,\qquad d_{boost}=\operatorname{clamp}(1-p\,m,0,1)$$

p 為慢臂極性。前饋使 $v_{sw}=v_{ac}$ 精確成立（自測誤差 0.0000 V，含 15 V 2f 漣波），即使在過零軟啟 $w_{zc}\to 0$ 瞬間開關節點仍與電網瞬時電壓無縫對齊（零伏秒突跳），電網背景諧波的反電動勢在進入電感之前就被抵銷，電流迴路只需處理殘差。

> [!NOTE]
> 為何非用瞬時前饋不可？3f 處電感阻抗僅 $3\omega L_0 = 0.113\;\Omega$，即使迴路增益 30 倍，6.5 V 的 3 次背景電壓仍可推出數安培的 3 次電流。消融測試：關閉瞬時前饋（改用 SPLL 正弦前饋）時 230 V/5 % iTHD 由 3.57 % 惡化到 **10.42 %（直接超標 FAIL）**。

### 4.5 [5] PI + 多諧振 PR 控制器（1f + 3f + 5f + 7f + 9f）

$$C(z)=K_p(i)+\frac{K_iT_s\,z}{z-1}+\sum_{h\in\{1,3,5,7,9\}}R_h(z),\qquad R_h(s)=K_{r,h}\frac{2\omega_c s}{s^2+2\omega_c s+(h\omega)^2},\;\omega_c=8\text{ rad/s}$$

**預翹曲 Tustin**：$s=K\dfrac{z-1}{z+1}$，$K=\dfrac{h\omega}{\tan(h\omega T_s/2)}$，$a_0=K^2+2\omega_cK+(h\omega)^2$：

$$b_0=\frac{2K_{r,h}\omega_cK}{a_0},\quad b_1=0,\quad b_2=-b_0,\quad a_1=\frac{2((h\omega)^2-K^2)}{a_0},\quad a_2=\frac{K^2-2\omega_cK+(h\omega)^2}{a_0}$$

**Delta 係數雙二階（FP32 量產關鍵）**：a₁ ≈ −2、a₂ ≈ +1，直接以 FP32 儲存會使 50 Hz 諧振頻率偏移；改存

$$\alpha_1=a_1+2=\frac{4(h\omega)^2+4\omega_cK}{a_0},\qquad \alpha_2=a_2-1=\frac{-4\omega_cK}{a_0}$$

（閉式計算無相消誤差），執行 $y=b_0(x-x_2)+(y_1-y_2)+y_1-\alpha_1y_1-\alpha_2y_2$。驗證：精確極點 49.9838 Hz、FP32 直接型 49.9921 Hz（+8.3 mHz）、**delta 型 49.9838 Hz（誤差 0.01 mHz）**。

* **頻率自適應**：背景任務在 |ω − ω_design| > 0.1 rad/s 時以雙精度重算係數；±0.5 Hz 偏調時諧振增益仍保有 **0.93 Kr**，3f 排斥仍達 −52.8 dB。
* **抗飽和**：輸出鉗位 |u| ≤ 0.30、積分器 |x_i| ≤ 0.10、每組諧振器 |y_h| ≤ 0.15；條件積分（只在能脫離飽和的方向積分）。自測：誤差反向後 **1 個樣本**即脫離飽和。
* **ZC BLANK 期間**誤差置零送入（諧振器持續自由振盪保留相位記憶，既不凍結造成每次過零 2.5° 相位遺失，也不追逐靜默窗內的電流缺口）。
* **母線電壓正規化**：整個控制器輸出（P、I、R 三路）乘上 400 V / v_bus，使 400–460 V 自適應母線下開迴路增益完全不變。

**Bode（50 Hz 電網、L = L₀ = 120 µH、400 V）**：

| f (Hz) | 50 | 150 | 250 | 450 | 1000 | 2000 | **4500** | 9000 | 20000 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| \|L\| (dB) | 67.0 | 53.2 | 47.3 | 38.2 | 13.6 | 7.2 | **−0.04** | −6.4 | −15.7 |
| ∠L (°) | −96.9 | −95.7 | −95.6 | −98.1 | −113.6 | −110.0 | **−118.8** | −141.6 | 156.5 |

| L(i)/L₀ | 1.000 | 0.580（17.7 A） | 0.350（38 A） | 0.252（38 A + ATE k=1.15） | 0.350 **未排程** |
| :--- | :---: | :---: | :---: | :---: | :---: |
| f_c (Hz) | 4482 | 4523 | 4605 | 4703 | 11772 |
| PM (°) | 61.3 | 58.3 | 53.8 | **49.6** | **23.4（不及格）** |

### 4.6 [6] 粉芯電感 L(i) 增益排程

$$K_p(i)=K_{p0}\cdot\frac{L(|i^*|)}{L_0}\Big|_{trim},\qquad \frac{L}{L_0}\Big|_{trim}=\operatorname{clamp}\!\left(1-k_{L}\left(1-\frac{L}{L_0}\Big|_{LUT}\right),\;0.20,\;1.0\right)$$

因 P 路徑穿越頻率 $f_c\approx K_pV_{bus}/(2\pi L)$，令 K_p ∝ L 即可使 f_c 恆定。輸入用無雜訊的 |i*|（非量測值）。16 點 LUT（i_k = k × 38/15 A，與 BOM `L_of_i()` 差 < 6×10⁻⁵）：

| i (A) | 0 | 2.53 | 5.07 | 7.60 | 10.13 | 12.67 | 15.20 | 17.73 | 20.27 | 22.80 | 25.33 | 27.87 | 30.40 | 32.93 | 35.47 | 38.0 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| L/L₀ | 1.0000 | 0.9392 | 0.8673 | 0.7982 | 0.7346 | 0.6773 | 0.6260 | 0.5803 | 0.5396 | 0.5031 | 0.4705 | 0.4412 | 0.4148 | 0.3909 | 0.3693 | 0.3496 |

自測：排程後 P 路徑穿越 4482–4505 Hz，未排程最高 12.87 kHz。

### 4.7 [7] 非線性 C_oss 二段式死區／伏秒 LUT + ±2.5° 非對稱 ZC 軟交接

**自適應死區**：$t_{dt}=\operatorname{clamp}\!\left(1.3\,Q_{oss}/|i|,\;25\text{ ns},\;80\text{ ns}\right)$，Q_oss,eff = 110 nC。

**伏秒時間誤差（每個切換邊緣），t_tr = Q_oss / |i|**：

$$t_{err}=\begin{cases}t_{dt}-\dfrac{t_{tr}}{2}, & t_{tr}\le t_{dt}\;(\text{區域 A：節點於死區內完成翻轉})\\[2mm]\dfrac{t_{dt}^2}{2\,t_{tr}}=\dfrac{|i|\,t_{dt}^2}{2Q_{oss}}, & t_{tr}>t_{dt}\;(\text{區域 B：部分翻轉，隨電流線性衰減})\end{cases}$$

兩區在 $I_{crit}=Q_{oss}/t_{dt,max}=1.375$ A 處皆等於 t_dt/2 = 40 ns（C⁰ 連續），且 |i| → 0 時 t_err → 0。正規化補償 $\Delta m=0.5\cdot 2f_{sw}\cdot t_{err}$。LUT 覆蓋 0–6 A（16 點，內插誤差 ≤ 4.1 ns），6 A 以上以解析式計算。固定 50 ns 補償在 0.3 A 會**過補 5.7 倍**——這就是過零小台階（shelf）的成因；消融測試關閉 LUT 時 5 % 載 iTHD 由 3.57 % 惡化到 6.25 %。

**ZC 軟極性交接（以 SPLL 電壓相位 φ = θ − θ_ZC 計）**：

| 區段 | 相位窗 | 50 Hz / 63 Hz 時間 | 動作 |
| :--- | :---: | :---: | :--- |
| RAMP_DOWN | −2.5° → −1.5° | 56 / 44 µs | 同步切換維持前饋對齊（$v_{sw}\approx v_{ac}$），電流基準權重 $w_{zc}$ 由 1 → 0 線性下降 |
| BLANK | −1.5° → +1.0° | 139 / 110 µs | 全閘極關閉；**慢臂只在此區、於 φ = 0 換向**；Auto-Zero 靜默窗 |
| SOFTSTART | +1.0° → +2.5° | 83 / 66 µs | 同步切換啟動（前饋已對齊無伏秒突跳，可追蹤反向 $C_X$ 補償電流），基準權重 0 → 1 **二次曲線**爬升 |
| ACTIVE | 其餘 | — | 同步整流、完整 CCM 控制（$w_{zc}=1$） |

```mermaid
stateDiagram-v2
    [*] --> BLANK
    ACTIVE --> RAMP_DOWN: phi >= -2.5 deg
    ACTIVE --> BLANK: 慢臂極性不符 (安全)
    RAMP_DOWN --> BLANK: phi >= -1.5 deg
    BLANK --> SOFTSTART: phi >= +1.0 deg (只在過零後軟啟窗)
    SOFTSTART --> ACTIVE: phi >= +2.5 deg
    SOFTSTART --> BLANK: 慢臂極性不符 (安全)
    ACTIVE --> BLANK: PLL 失鎖
```

狀態只能依序前進（PLL 抖動造成的倒退被忽略、權重單調）；開機或 PLL 相位跳變時，必須等到下一個過零軟啟窗才進入 ACTIVE。自測：4 個週期內 8 次慢臂換向全部落在 BLANK 內、非法轉移 0 次、BLANK 寬 2.57°（含 1 樣本量化）。

### 4.8 [8] C_fly 主動均壓、2f Notch、電壓迴路、Ruby 模式管理與預充電互鎖

**C_fly 均壓 + Skew 校準**（載波對 A 取 d + δ、載波對 B 取 d − δ）：

$$\delta=\operatorname{clamp}\!\left(K_b\,\operatorname{sgn}(i^*)\left(\tfrac12V_{bus}-V_{cfly}\right),\pm0.03\right)+d_{skew,cal},\qquad K_b=8\times10^{-4}\,/\text{V}$$

平均模型 $\dot V_c=2i\,\delta_{tot}/C_{fly}$ → 收斂時間常數 $\tau=C_{fly}/(2K_b|i|)$（10 A 時 0.63 ms；自測 160 V → 200 V ±2 V 為 1.84 ms）。若驅動器傳播延遲差造成固定偏移 s，平衡點為 $V_c-\tfrac12V_{bus}=\operatorname{sgn}(i)\,s/K_b$，正負半週差 $\Delta V_{half}=2s/K_b$ → ATE 公式 $d_{skew}\leftarrow d_{skew}-\tfrac12K_b\Delta V_{half}$。自測：0.4 % skew 造成 8.74 V 半週差，兩次迭代後 0.139 V。|i*| < 0.2 A 時 sgn 取 0（過零附近無資訊）。

**2f Notch（10 kHz，中心 2ω̂ 自適應）**：$N(s)=\dfrac{s^2+\omega_n^2}{s^2+2\zeta\omega_ns+\omega_n^2}$，ζ = 0.35，預翹曲 Tustin，TDF-II 執行，開機以 400 V 預載狀態。

**電壓迴路**：植體 $v_{bus}/P_{cmd}=1/(sC_{bus}V)$（$C_{bus}=1800\;\mu\text{F}$），Kpv = 2π·12 Hz·C·V = 54.287 W/V，Kiv = 852.73 W/(V·s)（零點 2.5 Hz），加 LLC 側負載前饋 $P_{ff}$。滿載 230 V/50 Hz 時母線 2f 漣波為 12.7 Vpk（25.4 Vpp）；無 Notch 時經 G_eq 注入 **H3 ≈ Kpv·V_rip/(2P) = 6.01 %**（與閉迴路消融的 5.59 % 吻合），有 Notch（±1 Hz 最差）降到 **0.171 %**。

**自適應母線電壓**：$V_{bus}^*=\operatorname{clamp}\left(V_{pk}+\dfrac{P_{cmd}}{2\omega C_{bus}V_{bus}^*}+15\text{ V},\;400,\;460\right)$——確保 2f 漣波谷值仍高於電網峰值（230 V 時恆為 400 V；277 V 時 407–427 V；305 V 時約 446–460 V）。

**Ruby 模式管理（1 kHz，負載 5 Hz 低通 + 20 ms 最短駐留）**：

| 功能 | 進入 | 離開 | 說明 |
| :--- | :---: | :---: | :--- |
| PFC 切相（Phase Shedding） | < 22 % → 單相 + **關閉第二相隔離驅動偏壓** | > 27 % → 先開偏壓 2 ms → 預充電複驗 → 2 ms 電流分配斜坡 0 → 50 % | 原始負載 > 40 % 直接旁路駐留（負載階躍保護：5 → 60 % 階躍 3 ms 內恢復雙相） |
| SR 閘極驅動切半 | < 12 % | > 15 % | 輸出給 LLC/SR 控制器 |
| LLC Hybrid-Burst 旗標 | < 12 % | > 15 % | **只允許後級**；`pfc_continuous` 恆為 true，前級 PFC 永不 Burst |

**預充電安全互鎖**：每相 $|V_{cfly}-V_{bus}/2|<10$ V 且 V_bus > 240 V 連續 64 個樣本（0.91 ms）才允許 PWM；運轉中 > 40 V 即鎖存故障、封鎖全部 PWM，需明確重置。被切除的第二相 C_fly 浮接，重新啟用前必須重新取得許可。

---

## 五、整合驗證結果（C 自測 [10]：平均化電力級閉迴路）

條件：2.5 % 削頂電網（+2.0 % H3、−1.5 % H5）、C_X = 3.16 µF、C_bus = 1800 µF、L₀ = 120.0 µH（BOM L(i) 軟飽和）、Hall 零偏 +0.20 / −0.15 A、Q_oss 實際值 +10 %、12-bit ADC、1 µs Hall 延遲。iTHD 計算至 H40，量測最後 10 個完整週期。

| 線電壓 / 頻率 | 5 % | 10 % | 20 % | 50 % | 100 % |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **M-CRPS 上限** | ≤ 8.5 % | < 7.5 % | < 5.0 % | < 3.5 % | < 3.5 % |
| 180 V / 47 Hz | 2.11 % / PF 0.9994 | 1.10 % | 0.60 % | 0.34 % | 0.27 % |
| 230 V / 50 Hz | 3.57 % / PF 0.9988 | 1.82 % | 0.95 % | 0.46 % | 0.32 % / PF 0.9997 |
| 277 V / 60 Hz | 6.80 % / PF 0.9961 | 3.44 % | 1.75 % | 0.76 % | 0.43 % |
| 305 V / 63 Hz | **8.27 %** / PF 0.9944 | 4.17 % | 2.11 % | 0.89 % | 0.48 % |

所有 20 點 PF ≥ 0.9944、cos φ₁ ≥ 0.99922；20 % 以下單相、50 % 以上雙相。高壓極輕載（305 V/63 Hz/5 %）殘餘 iTHD 主要來自過零 BLANK 靜默窗（2.5°）內 PFC 閘極全關、$C_X=3.16\;\mu\text{F}$ 電容電流無法由橋臂抵銷所形成的窄脈衝諧波；過零前後軟交接改採「基準加權 + 同步前饋追蹤」後，305 V/5 % 仍壓在 **8.27 % ≤ 8.5 %** 以內。

**消融分析（230 V / 50 Hz，一次關閉一項，iTHD %：5 % / 20 % / 100 % 載）**：

| 關閉的功能 | 5 % | 20 % | 100 % | 解讀 |
| :--- | :---: | :---: | :---: | :--- |
| （全部啟用） | 3.57 | 0.95 | 0.32 | 基準（PF 0.9988 / 0.9996 / 0.9997） |
| 虛擬 C_X | 2.16 | 0.64 | 0.30 | 5 % 載 PF 掉到 0.9821（305 V/63 Hz 未補償時 cos φ₁ 掉到 0.9366） |
| 3f–9f 諧振 | 4.22 | 1.23 | 0.60 | 削頂 THDv 殘差放大 |
| Auto-Zero | 4.88 | 1.31 | 0.32 | DC/H2 偶次諧波，5 % 載 PF 掉到 0.9834 |
| L(i) 排程 | 3.57 | 0.95 | 0.31 | 180 V/38 A 峰值角落維持 PM 49.6°（未排程僅 23.4°），切換級 SPICE 滿載 H3 由 5.57 % 壓至 0.32 % |
| C_oss LUT | 6.25 | 1.25 | 0.52 | 過零小電流 5.7× 過補台階 |
| 瞬時 v_ac 前饋 | **10.42** | 2.66 | 1.09 | 電網背景諧波反電動勢，5 % 載直接超標 FAIL |
| 2f Notch | 4.74 | **5.35** | **5.59** | 母線漣波回灌 G_eq → H3，20 % 以上全部超標 FAIL |
| 舊式韌體（全部關閉，只留 Notch） | 88.49 | 22.67 | 9.16 | 全數 FAIL（5 % PF 0.7366） |

---

## 六、Chroma / WT5000 實驗室上板除錯手冊（Lab Bring-up Troubleshooting Playbook）

### 6.1 儀器設定（量測不對，調再久都是白工）

| 儀器 | 設定 | 理由 |
| :--- | :--- | :--- |
| **Chroma 61800 系列可程式 AC 源** | 先以純正弦 230 V/50 Hz 完成 bring-up；再以 `Harmonic Synthesis` 載入 **H3 = +2.0 %（同相削頂）、H5 = −1.5 %**（THDv = 2.5 %），並掃 47 / 50 / 60 / 63 Hz、180–305 V | 重現實際電網削頂；先純正弦才能區分「控制問題」與「電網問題」 |
| **Yokogawa WT5000** | 諧波模式（IEC 61000-4-7 群組），PLL 來源 = 電壓通道 U1，量測至 **H50**，`Line filter` 關、`Freq filter` 開（0.5 kHz）；積分 ≥ 10 s；同時記錄 **P、Q1、φ1（基波相角）、PF、iTHD、H2–H9** | iTHD 與 φ₁ 必須分開看：「PF 低但 iTHD 低」是無功問題，不是諧波問題 |
| **電子負載** | LLC 54 V 輸出側 CC 模式；5 % = 280 W、10 % = 560 W、20 % = 1120 W、50 % = 2800 W、100 % = 5600 W | 與 Ruby 測點一致 |
| **示波器** | 4 通道：v_ac、i_ac（電流探棒 ≥ 50 MHz）、V_cfly1（差動 ≥ 1 kV）、GPIO（ISR 時間 / ZC 狀態） | 對照韌體狀態 |
| **除錯介面** | C2000 CCS Graph / PSoC ModusToolbox 即時變數；10 kHz 資料記錄緩衝 | 觀察下表所列韌體變數 |

### 6.2 分階段 Bring-up 程序

| 階段 | 條件 | 允許進入下一階段的判據（韌體變數） |
| :---: | :--- | :--- |
| 0 | PWM 封鎖，AC 由 0 升到 230 V（繼電器旁路突波電阻） | `spll.locked = 1`、`|spll.v_q_norm| < 0.02`、`spll.v_pk` 與 WT5000 V_pk 差 < 1 % |
| 1 | 預充電網路完成 | `ilk.permit[0..1] = 1`、`|V_cfly − V_bus/2| < 10 V`；**若不允許，不准強制啟動** |
| 2 | 單相、5 % 載、純正弦 | 示波器 GPIO 量 ISR < 6.5 µs；`zc.safety_blanks = 0`；`az[0].updates` 持續遞增、`rejects = 0` |
| 3 | 單相 5–20 %、純正弦 | `pr[0].saturated` 只在負載階躍瞬間出現；WT5000 iTHD < 3 % |
| 4 | 雙相 20–100 % | `mode.n_tr_ph` 每次跨越門檻只 +1；兩相電流均分誤差 < 5 % |
| 5 | 2.5 % 削頂 THDv、47–63 Hz | 全負載點符合 M-CRPS，H3/H5 < 1.5 % |
| 6 | 180 / 277 / 305 V | `v_bus_ref` 依 4.8 節自適應；305 V 滿載 V_bus 谷值 > 431 V |

### 6.3 症狀 → 第一眼看什麼 → 韌體旋鈕（90 % 命中）

| 實測症狀 | 第一眼該看的波形／頻譜 | 韌體變數／處置 |
| :--- | :--- | :--- |
| 10–20 % 載 PF 只有 0.93，但電流看起來很圓 | WT5000 φ₁ 超前 > 10°，iTHD 卻 < 6 % | **不是諧波，是 C_X 超前無功**：執行第七章 ATE 點 ①（`cal.c_x_cal_f`），確認 `feat.virtual_cx = 1` |
| 5–10 % 載效率過 90 % 但 iTHD 飆到 14 % | 示波器 100 ms/div 看 i_ac 是否有斷續包絡 | 前級誤入 Burst：`mode.pfc_continuous` 必須為 1；只允許 `llc_burst_en` |
| 20–50 % 載過零有小台階（H3/H5 高） | 放大過零 ±1 ms 看 i_L 與 V_SW | `feat.coss_lut = 1`；檢查 `q_oss_eff_c` 是否與實際元件一致（區域 B 斜率） |
| 過零有尖刺（一正一負） | i_ac 過零 ±200 µs | `zc.state` 時序是否 −2.5/−1.5/+1.0/+2.5°；SOFTSTART 太短可微調 `zc_softstart_end_deg`（**須重跑 Python 驗證與 iTHD 矩陣**） |
| H2 / H4 偶次諧波 > 1.5 % | 正負半週峰值不對稱、V_cfly 半週平均差 | ① `az[k].offset` 是否收斂、`rejects` 是否 > 0；② V_cfly 半週差 > 1 V → ATE 點 ② skew 校準 |
| 100 % 載波峰變尖（H3 > 3 %） | 比較波峰與 30° 處開關漣波 ΔI_L | 粉芯軟飽和：`feat.li_sched = 1`、ATE 點 ③ `k_l_trim`；同時確認 `feat.notch = 1`（Notch 關閉時 H3 ≈ 5.6 %） |
| 全負載 H19–H35 異常凸起 | 頻譜 3–15 kHz 固定隆起 | EMI 兩級 LC 諧振：硬體 R_d–C_d 阻尼；韌體不可再提高穿越頻率（4.5 kHz 已是 PM 49.6° 的上限） |
| 47 Hz 或 63 Hz 時 iTHD 變差 | `spll.omega_filt` 是否追上、`pr[k].omega_design` 是否更新 | 背景任務是否被高優先權通訊卡住（重設計門檻 0.1 rad/s） |
| 單相 ↔ 雙相來回切換（抖動） | 1 kHz 記錄 `mode.frac_filt` | 檢查 LLC 側 `p_load_ff_w` 雜訊；遲滯 22/27 % + 20 ms 駐留已驗證 ±3 % 雜訊下零抖動 |
| 啟動即 OCP | GPIO 看 `ilk.permit`、`zc.state` | 是否繞過預充電互鎖；是否在半週中間啟動（韌體只允許過零軟啟窗起動） |
| 277/305 V 滿載波峰電流失控 | V_bus 谷值 vs V_pk | `v_bus_ref` 自適應是否生效；V_bus 上限 460 V（後級 LLC 需同意，見第八章） |

---

## 七、產線 ATE 三點 Flash 校準 SOP（Factory ATE 3-Point Flash Calibration）

### 7.1 設備與前置條件

* Chroma 61800 AC 源（純正弦 230.0 V ± 0.1 %、50.00 Hz）、Yokogawa WT5000（或 WT1800E，功率精度 ±0.05 %）、Chroma 63600 電子負載、UART/PMBus 校準通道（MCU 進入 `CAL` 模式，回報 `az[k].offset`、V_cfly 半週平均、iTHD 內部估計）。
* 單機暖機：50 % 載 3 分鐘（電感／Hall 溫漂穩定）。每台總校準時間約 **45 s**。

### 7.2 校準點 ①：C_X 無功微調（230 V / 50 Hz / 5 % 載 = 280 W）

1. 以預設 `c_x_cal_f = 3.16 µF` 運轉，穩定 2 s，WT5000 積分 2 s 讀取基波電壓 V₁、基波無功 Q₁（**Q₁ > 0 定義為電流超前 = 欠補償**）。
2. 計算並寫入 RAM：

$$C_{x,new}=C_{x,old}+\frac{Q_1}{\omega V_1^2}$$

   （例：真值 3.40 µF、殘餘 Q₁ = +3.99 var → ΔC = +0.24 µF；自測 2 次迭代收斂至 3.4000 µF）
3. 重複一次（最多 2 次迭代；第 3 次仍不合格判 FAIL）。

| 判定項目 | 合格窗 |
| :--- | :---: |
| 殘餘基波相角 \|φ₁\| | ≤ 0.5°（cos φ₁ ≥ 0.99996） |
| C_x,cal 範圍 | 1.58–4.74 µF（標稱 3.16 µF ±50 %，超出代表 X 電容或 R_d–C_d 支路漏件／錯件） |
| PF（5 %） | ≥ 0.95（Ruby 0.90 + 守衛帶） |
| iTHD（5 %） | ≤ 6.0 %（M-CRPS 8.5 % − 2.5 % 守衛帶） |

### 7.3 校準點 ②：Hall Auto-Zero 與驅動 Skew / V_cfly 校準（230 V / 20 % 載 = 1120 W）

1. **Hall 零偏**：運轉 2 s（約 200 個過零靜默窗），讀取 `az[0..1].offset`、`updates`、`rejects`；再於 PWM 封鎖狀態讀 0 A 原始值作交叉檢查，寫入 `i_offset_a[k]`（作為下次開機的種子值）。
2. **Skew**：MCU 在 50 個週期內分別累加 i* > +5 A 與 i* < −5 A 時的 $V_{cfly}-V_{bus}/2$，回報 $\Delta V_{half}$；計算

$$d_{skew,new}=d_{skew,old}-\tfrac12K_b\,\Delta V_{half}\quad(K_b=8\times10^{-4}/\text{V})$$

   迭代 2 次（自測：8.74 V → 0.139 V）。

| 判定項目 | 合格窗 |
| :--- | :---: |
| \|i_offset_a[k]\| | ≤ 0.30 A（韌體硬限制 1.5 A） |
| 韌體零偏 vs 封鎖時 0 A 讀值差 | ≤ 20 mA |
| `rejects` | = 0 |
| \|ΔV_half\|（迭代後） | ≤ 1.0 V |
| \|d_skew_cal[k]\| | ≤ 0.010（= 143 ns @ T_sw = 14.29 µs；超出代表驅動器／隔離器異常） |
| H2 + H4（20 %） | ≤ 0.5 % |
| 輸入電流 DC 分量 | ≤ 50 mA |

### 7.4 校準點 ③：L(i) 滿載 H3 微調（230 V / 100 % 載 = 5600 W）

1. 依序設定 `k_l_trim` = 0.90、0.95、1.00、1.05、1.10，每點穩定 2 s、WT5000 積分 1 s，記錄 iTHD 與 H3。
2. 最小平方拋物線擬合 $iTHD(k)=ak^2+bk+c$，取 $k_{opt}=-b/2a$（a ≤ 0 → 保持 1.00 並標記）。韌體函式 `Ate_ParabolaMin()`，自測真值 1.035 → 1.0350。
3. 以 k_opt 驗證一次。

| 判定項目 | 合格窗 |
| :--- | :---: |
| k_opt | 0.85–1.15（韌體 `PfcCal_Validate` 同窗；PM 已驗證到 1.15 角落 49.6°） |
| iTHD（100 %） | ≤ 2.0 %（M-CRPS 3.5 % 守衛帶） |
| H3（100 %） | ≤ 1.5 % |
| PF（100 %） | ≥ 0.99 |

### 7.5 Flash 校準紀錄格式（`PfcCal_t`，36 bytes，小端序）

| 偏移 | 欄位 | 型別 | 預設 | 驗證窗 |
| :---: | :--- | :---: | :---: | :---: |
| 0x00 | `magic` = 0x52554259（'RUBY'） | u32 | — | 必須相符 |
| 0x04 | `version` = 0x0103 | u16 | — | 必須相符 |
| 0x06 | `reserved` | u16 | 0 | — |
| 0x08 | `c_x_cal_f` | f32 | 3.16e-6 | 0.5–1.5 × C_X,nom |
| 0x0C | `i_offset_a[0]`、0x10 `i_offset_a[1]` | f32 ×2 | 0 | ≤ 1.5 A |
| 0x14 | `d_skew_cal[0]`、0x18 `d_skew_cal[1]` | f32 ×2 | 0 | ≤ 0.01 |
| 0x1C | `k_l_trim` | f32 | 1.00 | 0.85–1.15 |
| 0x20 | `crc32`（IEEE 802.3，`"123456789"` → 0xCBF43926） | u32 | — | 覆蓋 0x00–0x1F |

* 寫入採 **A/B 雙區塊 + 讀回比對**；開機 `PfcCore_Init()` 呼叫 `PfcCal_Validate()`（magic、版本、CRC、範圍），任何一項失敗即回退預設值並設定告警旗標（PMBus `STATUS_MFR_SPECIFIC`），PSU 仍可運轉但效率／iTHD 裕度降低，產線重測。
* ATE 紀錄需包含序號、三點量測原始值、迭代次數、寫入值與 CRC，供 DVT/PVT 製程能力（Cpk ≥ 1.33）統計。

---

## 八、跨切片參數對齊與工程備註

> [!IMPORTANT]
> 1. **三切片硬體參數 100 % 對齊**：本韌體（`pfc_ruby_control_core.c` 與 `verify_control_math.py`）已與 `01_` 硬體損耗帳本（`loss_budget_5k6w.py`）及 `02_` SPICE 壓力測試（`bench1..bench5`）完全統一：$L_0 = 120.0\;\mu\text{H}$（Kool Mµ 60µ `0077083A7`，$N=38$，$H_{50}=102.4\;\text{Oe}$，$\text{exp}=1.24$）、$C_{bus}=1800\;\mu\text{F}$、$C_{fly}=10\;\mu\text{F}$、$C_X=3.16\;\mu\text{F}$（$0.68+0.68+1.80\;\mu\text{F}$）、快管 $Q_{oss,eff}=2\times55\;\text{nC}$、切相門檻 `22 % / 27 %`、SR 切驅動與 LLC Hybrid-Burst 門檻 `12 % / 15 %`（由 `verify_control_math.py` 自動載入 `loss_budget_5k6w.py` 逐項斷言通過）。
> 2. **高壓線自適應母線電壓**：`180–240 VAC` 標稱區間母線鎖定 `400 V`（後級 350 kHz 矩陣 LLC 緊貼 $f_{sw}=f_r$ DCX 點）；當輸入升至 `277 VAC`（$V_{pk}=392\;\text{V}$）或 `305 VAC` 極限角（$V_{pk}=431\;\text{V}$）時，韌體依 $V_{bus}^*=\operatorname{clamp}(V_{pk}+V_{rip}+15\;\text{V},400,460)$ 自動抬升母線（`277 V` 時 `407–427 V`、`305 V` 時 `446–460 V`），確保 2f 漣波谷值恆高於電網峰值、避免波峰失控；400 V CoolSiC 快管在 $V_{bus}/2\le 230\;\text{V}$ 下仍保有 $\ge 57.5\%$ 電壓額定裕度。

---

## 九、參考依據

1. OCP *M-CRPS Base Specification*, Sec. 5.1.1 Power Factor and iTHD.
2. CLEAResult / 80 PLUS® *Ruby Certification Requirements for Data Center & Redundant PSUs*.
3. M. Ciobotaru, R. Teodorescu, F. Blaabjerg, "A New Single-Phase PLL Structure Based on Second Order Generalized Integrator," IEEE PESC 2006.
4. A. G. Yepes *et al.*, "Effects of Discretization Methods on the Performance of Resonant Controllers," IEEE Trans. Power Electron., 2010（預翹曲 Tustin 與 FP 係數敏感度）。
5. Texas Instruments, TIDM-02008 / TIDA-01604 與 C2000 *Digital Power SDK*（SPLL_1PH_SOGI、過零軟啟、CLA 分工）。
6. Infineon, *PSoC™ Control C3* 參考手冊（PPCA、HRPWM/TCPWM）與 5.6 kW 3LFC M-CRPS 參考設計。
7. Magnetics Inc., *Kool Mµ® Powder Core Catalog*（DC bias 滾降曲線）。
