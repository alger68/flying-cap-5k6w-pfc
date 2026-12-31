# 5.6 kW 3-Level Flying Cap 伺服器電源工程設計準則（Design Guideline）

> **適用平台**：5.6 kW OCP M-CRPS（230 / 277 VAC → 400 V DC Bus → 54 V 主輸出）｜**認證目標**：80 PLUS Ruby（紅寶石）＋ OCP M-CRPS `iTHD` ＋ CISPR 32 Class A/B ＋ IEC 62368-1  
> **數據來源**：元件級物理損耗模型（`ruby_solution/loss_budget_5k6w.json`, 111/111 PASS）、`ngspice-47` 非理想模擬（`bench_spice_results.json`, 342/342 PASS）、ISO C11 數位控制核心（`pfc_ruby_control_core.c`, 195/195 PASS）。

---

## 一、快臂 vs. 工頻慢速臂 MOS 選型準則（2L / 3L / 4L / 5L CP 值判準）

### 1.1 耐壓縮放鐵律
- **高頻快臂（Fast Leg）**：阻塞耐壓依級數 $N$ 縮放為 $V_{\text{DS,block}} = \frac{V_{\text{bus}}}{N - 1}$，保留 `1.5×` 過壓與雜散振鈴裕度。
- **工頻慢速臂（Slow Leg, $S_5 / S_6$）**：**絕對不隨 $N$ 縮放**！關斷慢速管永遠直接跨接 `+V_bus` 與 `GND` 承受 100% 全額母線電壓（400 V 母線恆選 **600 V / 650 V**；800 V 母線須選 **1200 V SiC** 或改採 3L 慢速臂）。

| 拓撲階層 | 快臂 MOS 耐壓（應力） | 慢速臂耐壓（恆定） | 單相開關數（快+慢） | 隔離驅動總路數 | $C_{\text{fly}}$ 數 | 最大伏秒積 | 相對 BOM 成本＊ | 最高 CP 值適用區間 |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **2-Level** | 650 V GaN / SiC（400 V） | 600/650 V Si SJ（400 V） | 4（2+2） | 3（1+2） | 0 顆 | 100% | **1.0×** | **< 3 kW 中小功率首選** |
| **★ 3-Level** | **300–400 V CoolSiC G2 / GaN**（200 V） | 600/650 V Si SJ（400 V） | 6（4+2） | 5（3+2） | 1 顆 | **25%（−75%）** | **1.2×** | **5.6 kW 80 PLUS Ruby ＆ 高密度伺服器最佳甜蜜點** |
| **4-Level** | 200 V GaN / Si（133 V） | 600/650 V Si SJ（400 V） | 8（6+2） | 7（5+2） | 2 顆 | 11.1% | 1.5× | **800 V 高壓母線**才具優勢 |
| **5-Level** | 150 V Si / GaN（100 V） | 600/650 V Si SJ（400 V） | 10（8+2） | 9（7+2） | 3 顆 | 6.25% | 1.9× | 400 V 系統驅動與保護成本過高 |

### 1.2 慢速臂導通損耗設計公式（為何用矽基 CoolMOS S7 而非 GaN/SiC）
- 正負半週由 $S_6 / S_5$ 輪流導通（任一時刻恰一組導通），以 5.6 kW、50% 載（$P_{\text{in}} = 2885.5\text{ W}$、$230\text{ VAC}$、$I_{\text{ac,rms}} = 12.55\text{ A}$、`IPQC60R010S7` $R_{25} = 8.5\text{ m}\Omega$ 兩並、最壞角 $T_j = 82.5^\circ\text{C}$、容差 `×1.24`）為例：
  $$R_{\text{sl,wc}} = \frac{8.5\text{ m}\Omega}{2} \times \left(\frac{82.5 + 273.15}{298.15}\right)^{2.4} \times 1.24 \approx \mathbf{8.05\text{ m}\Omega}, \qquad P_{\text{cond,slow}} = I_{\text{ac,rms}}^2 \cdot R_{\text{sl,wc}} = \mathbf{1.27\text{ W}}$$
- 切換頻率僅 50/60 Hz 且過零零電流軟換向，開關損耗 `< 0.01 W` → **超低 $R_{\text{DS(on)}}$ 600 V 矽基 Super-Junction MOSFET CP 值無敵**。

---

## 二、3-Level 圖騰柱 PFC 粉芯電感 6 步驟設計準則

以雙相交錯 5.6 kW（$P_{\text{in,max}} = 5828\text{ W}$、$230\text{ VAC}$、$V_{\text{bus}} = 400\text{ V}$、$f_{\text{sw}} = 70\text{ kHz} \Rightarrow f_{\text{eff}} = 140\text{ kHz}$）為基準：

1. **單相滿載峰值電流**：$I_{\text{pk,ph}} = \frac{\sqrt{2}\cdot (P_{\text{in,max}}/V_{\text{ac}})}{N_{\text{ph}}} = \frac{\sqrt{2}\times 25.34}{2} = \mathbf{17.92\text{ A}}$。
2. **最小實效感值（目標漣波 $\le 30\%\ I_{\text{pk}} = 5.38\text{ A}$）**：3-Level 最大伏秒積為 2-Level 的 $1/4$（發生於 $D = 0.25 / 0.75$）：
   $$L_{\text{eff,min}} = \frac{V_{\text{bus}}}{16 \cdot f_{\text{sw}} \cdot \Delta I_{L,\text{max}}} = \frac{400}{16 \times 70\text{ kHz} \times 5.38} = \mathbf{66.4\ \mu\text{H}}$$
3. **預留粉芯軟飽和裕度求零偏壓 $L_0$**：Kool Mµ 60µ 允許滿載感值衰減 $\le 45\%$ → $L_0 \approx \frac{66.4}{0.58} \approx \mathbf{120\ \mu\text{H}}$。
4. **磁芯選型與匝數**：`Magnetics 0077083A7`（Kool Mµ 60µ, $A_L = 83.1\text{ nH/T}^2$, $A_e = 1.99\text{ cm}^2$, $l_e = 10.74\text{ cm}$）→ $N = \sqrt{120\ \mu\text{H} / 83.1\text{ nH}} = \mathbf{38\text{ 匝}}$（Litz 線，$R_{\text{dc,20}} = 21.0\text{ m}\Omega$）。
5. **直流偏壓軟飽和驗算**：$H_{\text{pk}} = \frac{0.4\pi N I_{\text{pk,ph}}}{l_e} = \mathbf{79.7\text{ Oe}}$ → 查表導磁率餘 `57.7%`（衰減 `-42.3%`）→ $L(17.9\text{ A}) = \mathbf{69.3\ \mu\text{H}} > 66.4\ \mu\text{H}$ **PASS**，實算最大漣波 `5.15 A_pp (28.7%)`。
6. **高頻交變磁通密度驗算**：$B_{\text{ac}} = \frac{L_{\text{eff}} (\Delta I_L / 2)}{N A_e} = \mathbf{23.6\text{ mT}} \le 30\text{ mT}$ **PASS**（滿載 `-42.3%` 感值衰減由韌體 16 點 $L(i)$ 增益排程補償）。

---

## 三、飛跨電容 $C_{\text{fly}}$ 與開機預充電安全紅線

- **DC Bias 降額鐵律**：高壓 X7R MLCC 在 `200 V` 偏壓下實效容值常衰減 50–70%；本案採用 `TDK CeraLink LP (1 µF / 500 V) × 10 並聯／相`（實效 $C_{\text{eff}} = 10\ \mu\text{F}$、陣列 ESR `1.2 mΩ`、滿載 $\Delta V_{\text{pp}} = 7.87\text{ V}$）。
- **強制開機預充互鎖（不可妥協紅線）**：若 $V_{C_{\text{fly}}}(0) = 0\text{ V}$ 直接解鎖 PWM，開關管瞬間承受 **401.3 V（200% 致命過壓）** 與 `18.5 A` 湧浪。硬體須配分壓預充網路，韌體解鎖條件鎖死 **`|V_Cfly − V_bus/2| < 10 V`**。

---

## 四、EMI 差模（DM）＋ 共模（CM）雙軌設計準則

### 4.1 差模（DM）Middlebrook 無損阻尼（防 11.7 kHz 諧振與 `iTHD` 劣化）
- 兩級差模濾波：`L_DM1 = L_DM2 = 35 µH`、`C_X1 = C_X2 = 0.68 µF`（總 $C_X = 1.36\ \mu\text{F} \le 1.5\ \mu\text{F}$ 以保護輕載 PF）。
- 第二級並聯 `C_d2 = 1.80 µF`（$n = C_{d2}/C_{X2} = 2.65$）與最佳阻尼電阻 $R_{d2} = 5.6\ \Omega$：
  - 被動品質因數 **$Q_{\text{opt}} = 1.152 < 1.2$ PASS**、`11.7 kHz` 諧振峰抑振 **`−22.02 dB`**、50 Hz 工頻損耗僅 **`0.095 W`**。

### 4.2 共模（CM）安規漏電流與兩級奈米晶濾波（過 CISPR 32 與 IEC 62368-1）
- **安規漏電流鎖定 $C_Y$ 上限**（IEC 62368-1 `< 3.5 mA`，277 VAC / 60 Hz 留裕度取 `< 2.5 mA`）：
  $$C_{Y,\text{tot}} \le \frac{2.5\text{ mA}}{2\pi \times 60 \times 277} \approx \mathbf{23.9\text{ nF}}$$
  實作兩級採 `4 × 4.7 nF = 18.8 nF`（實算漏電流 **`1.96 mA < 3.5 mA`** PASS）。
- **兩級奈米晶共模電感**：`VAC VITROPERM 500F`（每級 $L_{\text{CM}} \approx 2.2\text{ mH}$，50% 載銅損 `1.97 W` ＋ 鐵損 `0.13 W`）→ $f_{c,\text{CM}} = \frac{1}{2\pi\sqrt{2.2\text{ mH}\times 9.4\text{ nF}}} \approx \mathbf{35.0\text{ kHz}}$，於 `150 kHz` 雙級提供 **`> 50 dB`** 共模衰減。
- **3LFC 共模優勢與風險**：快臂 `dv/dt` 減半讓高頻共模噪訊先天降 **6 dB**；過零慢速臂 `400 V` 共模階躍由過零軟換向與雙級奈米晶 CM 電感抑振。

---

## 五、80 PLUS Ruby 效率與 12 ms 主動維持緩衝準則

- **54 V 主輸出匯流排**：相較 12.2 V 電流縮減 `4.4×`，230 V 最壞角 50% 載次級＋輸出損耗減少 `11.1 W`（`+0.37%`）。
- **並聯主動維持緩衝（Active Hold-up）**：平時待機僅 **`0.63 W < 1.2 W`**，將主母線鎖定於 `400 V`，讓 350 kHz 雙相矩陣 LLC 恆定工作於窄增益 $L_n = 10$ 最佳點（模型對比寬增益 LLC 省 **`26.15 W`**）；掉電時釋放 `75.26 J ≥ 69.28 J`（12 ms @ 5.6 kW，量產建議依電容容差降額預留）。
- **5% 極輕載前後級脫鉤**：**嚴禁前級 PFC 低頻打嗝**（否則 5% iTHD 飆至 `94.41%` FAIL）；改採「前級單相 70 kHz 連續抽電 ＋ 後級 LLC 200 Hz 跳週期打嗝」，由 `1800 µF` 主母線吸收能量脈動（`ΔV = 2.34 Vpp`），5% SPICE iTHD 壓至 **`5.01% ≤ 8.5%`** PASS。

---

## 六、70 kHz 數位控制、過零軟換向與 45s ATE 校準準則

- **70 kHz ISR 執行時間預算**：週期 `14.286 µs`，總執行時間必須 **`< 6.5 µs`**（實測估算 TI F28P65x `4.25 µs (30%)` / Infineon PSoC C3 `5.49 µs (38%)`）。
- **Delta-Form 雙二階 PR 諧振器**：32-bit `float` 改存 $\alpha_1 = a_1 + 2, \alpha_2 = a_2 - 1$，中心頻率漂移由 `8.3 mHz` 降至 **`0.01 mHz`**。
- **16 點 $L(i)$ 增益排程**：$K_p(i^*) = K_{p0} \cdot L(|i^*|)/L_0$，256 角落最差相位裕度 **`PM ≥ 49.63° > 45°`**。
- **二段式 $C^0$ 連續 $C_{\text{oss}}$ 查表**：以 $I_{\text{crit}} = Q_{\text{oss,eff}}/t_{\text{dt,max}} = 1.375\text{ A}$ 為界，小電流區伏秒補償線性歸零，根除 5.73× 過補台階。
- **慢速臂過零 Blanking 時序**：SPLL 偵測過零 → **先封鎖快臂 PWM → 零電流安全翻轉 CoolMOS S7 慢速臂 → 快臂多週期 Soft Duty Ramp**，杜絕矽管體二極體 $Q_{rr}$ 尖峰。
- **45 秒產線 ATE 三點自動校準**：自動寫入電流零偏、驅動 Skew 差、虛擬 $C_X$ 與 16 點 $L(i)$ 曲線至 EEPROM，並以 **IEEE 802.3 CRC32** 保護（魔數 `0x52554259`）。

---

## 七、1U M-CRPS 散熱與風量預算準則（Thermal & Airflow）

- **1U（40 mm 高）高風阻風量計算**：5.6 kW 滿載最壞角總損耗 $P_{\text{loss,100}} = 227.78\text{ W}$；為使機殼出風溫升控制在 $\Delta T_{\text{air}} \le 18^\circ\text{C}$（環境進風 $45^\circ\text{C} \to$ 出風 $\le 63^\circ\text{C}$）：
  $$\text{CFM}_{\min} = \frac{1.76 \times P_{\text{loss,100}}}{\Delta T_{\text{air}}} = \frac{1.76 \times 227.78}{18} \approx \mathbf{22.3\text{ CFM}}$$
  考慮 M-CRPS 高密度風阻曲線（背壓 0.8–1.2 inH₂O），須選用 40 mm 雙轉子高靜壓風扇（如 `Delta GFC0412DS`，保留 `≥ 40%` 風量裕度），並在 5%–20% 輕載啟用溫控降速將風扇耗電壓至 `1.11 W`。
- **頂部散熱（TSC）與磁件溫升紅線**：
  - 慢速臂採 `QDPAK TSC` 頂部散熱（$R_{\theta JC} \approx 0.45^\circ\text{C/W}$），直接透過高導熱絕緣墊片（$\ge 5\text{ W/m}\cdot\text{K}$）貼合上蓋散熱片，避免與 PCB 銅箔搶散熱面積。
  - 粉芯電感 `0077083A7` 滿載銅鐵總損耗須控制在溫升 $\Delta T \le 40^\circ\text{C}$（熱點 $\le 105^\circ\text{C}$，遠低於粉芯與漆包線 `155°C` 等級）。

---

## 八、雷擊突波與開機湧浪保護準則（IEC 61000-4-5 Surge 2kV/4kV & Inrush）

- **3LFC 過雷擊的核心痛點**：`2 kV` 差模／`4 kV` 共模雷擊（1.2/50 µs）打入時，前級 MOV 鉗位殘壓仍高達 **`700–1000 V`**。若雷擊電流直接灌入 3-Level 快臂（單管僅耐 `400 V`）或 $C_{\text{fly}}$（耐 `200 V`），會瞬間擊穿整組快臂！
- **量產必備三道防護**：
  1. **前級兩段鉗位**：輸入端配置 `470 V / 510 V` 大能量 MOV（20 mm 級）＋ 氣體放電管 GDT（共模對地，防 MOV 漏電流劣化），搭配差模電感限流。
  2. **母線旁路二極體（Bypass Diode $D_{\text{bypass}}$）**：在整流輸入與 `400 V` 主母線之間並聯 **650 V 高湧浪旁路二極體（$I_{\text{FSM}} \ge 150\text{ A}$）**，讓雷擊與開機湧浪電流**完全繞過 3LFC 快臂與粉芯電感**，直接由 `1800 µF` 主母線電解電容吸收能量。
  3. **軟啟動湧浪限流**：以串聯 PTC/NTC 限流電阻將開機湧浪壓在 `< 40 A`，待 $V_{\text{bus}}$ 充至 `> 300 V` 且 $|V_{C_{\text{fly}}} - V_{\text{bus}}/2| < 10\text{ V}$ 後，再閉合雙並聯繼電器（`ALFG2PF12 × 2`，接觸電阻 `1.5 mΩ`）並以 PWM 節能保持（`0.34 W`）。

---

## 九、單點故障與硬體 `< 500 ns` 快速保護鏈路（OVP / OCP / $C_{\text{fly}}$ 短路）

- **絕不依賴軟體中斷救命**：若單顆快臂開關或 $C_{\text{fly}}$ 發生短路，電感電流與殘餘管耐壓會在數微秒內失控；所有致命保護必須走 **純硬體比較器（TI C2000 CMPSS / Infineon PSoC C3）→ 硬體 Trip-Zone 封鎖 PWM**，總反應延遲鎖死 **`< 250–400 ns`**（不經過 70 kHz ISR）。
- **四重硬體互鎖紅線**：
  - **快臂過流（CBC / Latch OCP）**：逐週期限流設於 `125%` 峰值電流；硬體鎖存關斷設於 `145%`。
  - **母線過壓（HW OVP）**：硬體比較器鎖定 `445 V`（低於 `450 V` 電容額定耐壓）。
  - **$C_{\text{fly}}$ 失衡／短路保護**：隔離 ΣΔ / 差分偵測 `|V_Cfly − V_bus/2| > 35 V` 持續 `> 20 µs` 立即硬體鎖存關機。
  - **驅動級 UVLO 與互鎖**：隔離驅動器（`1EDB8275F`）內建欠壓鎖定與硬體上下管防直通互鎖。

---

## 十、高頻 PCB Layout（`< 5 nH` 換流迴路）與 IEC 62368-1 安規間距

- **極小化 3LFC 換流寄生電感（目標 $L_{\text{stray}} < 5\text{ nH}$）**：
  - 採用 **6–8 層、2–3 oz 厚銅 PCB**，將 `S1–S4`、`C_fly` 陣列與高頻母線薄膜電容採**垂直疊層返迴路徑（Vertical Power Loop）**佈局（鄰層電流反向抵消磁場），把 `200 V` 硬切過衝壓在 `< 25 V`。
  - 所有快臂功率管強制使用 **獨立 Kelvin Source 腳位** 回流至隔離驅動器，避免功率地 `L·di/dt` 串擾造成誤導通。
- **IEC 62368-1 高壓安規間距（海拔 ≤ 5000 m、污染等級 PD2、CTI ≥ 400）**：
  - **一次側 400 V 基本絕緣（Basic Insulation）**：電氣間隙 Clearance $\ge \mathbf{2.0\text{ mm}}$（5000 m 乘係數 `1.48` → $\ge 3.0\text{ mm}$）、爬電距離 Creepage $\ge \mathbf{3.2\text{ mm}}$。
  - **初／次級強化絕緣（Reinforced Insulation，400 V ↔ 54 V）**：Clearance $\ge \mathbf{4.0\text{ mm}}$（5000 m → $\ge 6.0\text{ mm}$）、Creepage $\ge \mathbf{6.4\text{ mm}}$，隔離帶下禁走任何銅箔與導孔。

---

## 十一、AI GPU 陡峭動態負載暫態準則（10% ↔ 90% Load Transient）

- **母線能量階躍估算**：AI 伺服器 5.6 kW 在 `10% ↔ 90%`（$\Delta P = 4.48\text{ kW}$）瞬間卸載時，若電壓環響應時間 $t_{\text{resp}} \approx 8\text{ ms}$，未加前饋之母線過衝為：
  $$\Delta V_{\text{bus}} \approx \frac{\Delta P \cdot t_{\text{resp}}}{C_{\text{bus}} \cdot V_{\text{bus}}} \approx \frac{4480 \times 0.008}{1800\ \mu\text{F} \times 400} \approx \mathbf{49.8\text{ V}} \quad (\text{衝至 } 450\text{ V 觸發 OVP!})$$
- **量產雙層穩壓對策**：
  1. **輸出負載功率前饋（Load Power Feedforward）**：透過初／次級隔離通訊（或原邊電流估算）將副邊負載階躍直接前饋至 PFC 電流命令 $I_{\text{ref}}$，把反應時間由 `8 ms` 縮短至 **`< 2.5 ms`**，母線過衝壓低至 **`< 428 V`**（遠離 `445 V` OVP）。
  2. **54 V 副邊動態壓降控制**：LLC 鎖定 `350 kHz` 窄增益運作 ＋ 低 ESR 固態／陶瓷輸出電容陣列，確保 `10% ↔ 90%`（`1 A/µs`）動態壓降控制在 **`< ±3.5%`**（優於 OCP M-CRPS `±5%` 規範）。

---

## 十二、量產設計簽核檢核表（17 項全覆蓋紅線）

- [ ] **01** 快臂耐壓 $\ge 1.5 \times V_{\text{bus}}/(N-1)$，工頻慢速臂恆定 $\ge 1.5 \times V_{\text{bus}}$（400 V 母線必選 600/650 V）。
- [ ] **02** 慢速臂 CoolMOS S7 50% 載導通損 $\le 1.5\text{ W}$、過零採 Blanking＋軟斜坡防 $Q_{rr}$ 尖峰。
- [ ] **03** 3L PFC 粉芯電感滿載 $L(I_{\text{pk}}) > L_{\text{eff,min}}$（衰減 $\le 45\%$）、$\Delta I_L \le 30\% I_{\text{pk}}$、$B_{\text{ac}} \le 30\text{ mT}$。
- [ ] **04** $C_{\text{fly}}$ 已以實效 DC Bias 容值驗算 $\Delta V_{\text{pp}}$ 與陣列 ESR 溫升。
- [ ] **05** 開機硬體預充＋韌體 `|V_Cfly − V_bus/2| < 10 V` 互鎖驗證（杜絕 200% 過壓）。
- [ ] **06** 兩級 DM EMI 採 Middlebrook `Rd-Cd` 阻尼，$Q < 1.2$、$C_{X1}+C_{X2} \le 1.5\ \mu\text{F}$、工頻損 $< 0.15\text{ W}$。
- [ ] **07** 共模 $C_{Y,\text{tot}}$ 符合 IEC 62368-1（277 V/60 Hz 漏電流 $< 2.5\text{ mA}$），雙級奈米晶 `150 kHz` 衰減 $> 50\text{ dB}$。
- [ ] **08** 5% 輕載啟用前後級脫鉤（前級連續抽電＋後級 LLC 跳週期），5% iTHD $\le 8.5\%$。
- [ ] **09** 並聯主動緩衝待機損耗 $< 1.2\text{ W}$、12 ms Hold-up 能量留足電容容差與 EOL 老化裕度。
- [ ] **10** 230 VAC 量產最壞角 50% 載模型效率 $\ge 96.85\%$（高於 Ruby 96.5% 至少 `+0.35%` 裕度）。
- [ ] **11** 70 kHz ISR 執行時間 $< 6.5\ \mu\text{s}$、Delta-Form PR ＋ 16 點 $L(i)$ 全角落 $\text{PM} > 45^\circ$。
- [ ] **12** 45 秒產線 ATE 三點校準參數通過 CRC32 校驗並寫入非揮發記憶體。
- [ ] **13** 1U 滿載風量滿足 $\ge 22.3\text{ CFM}$（保留 40% 高風阻裕度），粉芯電感溫升 $\Delta T \le 40^\circ\text{C}$。
- [ ] **14** 輸入配置 MOV/GDT ＋ `650 V` 旁路二極體 $D_{\text{bypass}}$，通過 IEC 61000-4-5 `2 kV/4 kV` 雷擊不傷 3LFC 快臂。
- [ ] **15** 硬體比較器 Trip-Zone 實現 `< 400 ns` 過流／過壓／$C_{\text{fly}}$ 短路保護（不依賴軟體 ISR）。
- [ ] **16** 6–8 層 PCB 垂直換流迴路 $L_{\text{stray}} < 5\text{ nH}$，且滿足 IEC 62368-1 5000 m 海拔爬電與電氣間隙。
- [ ] **17** `10% ↔ 90%` AI GPU 動態負載測試母線過衝 `< 430 V`、54 V 輸出壓降 `< ±3.5%`。
