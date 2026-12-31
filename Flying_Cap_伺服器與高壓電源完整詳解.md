# 伺服器與高壓電源設計實戰：Flying Cap（飛跨電容）與 2L / 3L / N-Level 拓撲暨 iTHD 改善完整指南

> **適用場景**：48 V → 12 V 伺服器板端混合降壓（Hybrid Buck）、400 V M-CRPS 伺服器圖騰柱 PFC（Totem-Pole Bridgeless PFC）、800 V～900 V 工業三相 AC-DC / DC-AC 飛跨電容多電平（FCML）轉換器。  
> **寫作原則**：先用生活比喻建立物理直覺，再拆解開關切換路徑與推導核心公式，最後給出可落地的 iTHD 改善對策、選型避坑與經過查證的權威出處（文末附完整參考文獻 `[1]`～`[16]`）。

---

## 第一章：白話直覺——到底什麼是 Flying Cap（飛跨電容）？

### 1.1 為什麼叫「飛跨／飛行（Flying）」電容？
在傳統電源電路中，絕大多數電容的「腳」都有一邊穩穩地焊在參考地上（`GND`）或固定直流母線（`V_bus`）上，負責濾波或儲能。

而 **Flying Capacitor（簡稱 $C_{\text{fly}}$，中文常稱「飛跨電容」或「飛行電容」）** 的最大特徵是：**它的正極與負極「兩端都沒有固定接地」**。隨著上下橋功率開關（MOSFET / GaN / SiC）快速切換，這顆電容就像在電路節點之間「飛來飛去」一樣，動態連接到不同的電位節點，肩負兩個核心任務：
1. **電荷搬運工（無電感開關電容／電荷幫浦）**：把能量一桶一桶從輸入端搬到輸出端，或直接進行 2:1 倍壓／分壓 [6][8][9]。
2. **電壓階梯支撐柱（多電平飛跨電容轉換器 FCML）**：在直流母線與開關節點之間建立一個穩定的「中間電位平台（例如 $V_{\text{bus}}/2$）」，幫每顆開關分擔耐壓，同時大幅降低電感承受的電壓擺幅 [1][2][5][11]。

---

### 1.2 兩大生活比喻，三分鐘建立物理直覺

#### 比喻一：蓄水桶接力（對應 Switched-Capacitor / Charge Pump）
想像你要把水從 48 V 的高位水塔送到 12 V 或 24 V 的低位水池（或反過來將 12 V 升到 24 V）：
* **傳統電感式（Buck / Boost）**：像用「飛輪與水泵（電感磁場）」持續抽水、推水。
* **飛跨電容式（Switched-Capacitor, SC）**：拿著一個**固定容量的水桶（$C_{\text{fly}}$）**，Phase 1 先把水桶接進高壓水塔裝水（充電），Phase 2 斷開水塔、把水桶「飛跨」搬到輸出水池倒水（放電）[6][8]。
* **為什麼固定整數變壓比（如 2:1 分壓或 1:2 倍壓）效率可高達 98%～99%，但任意調整壓差會發熱？**
  因為兩顆電位差很大的電容直接並聯瞬間，會有電荷重新分配損耗（Charge Sharing Loss，類似高水位水桶直接倒進低水位水池產生的水花亂流損耗）。因此純 SC 轉換器在**固定倍比**時效率極高（如 ADI LTC7820 可達 98.8% [8]）；若需要寬範圍連續調壓，就會改用 **Flying Cap + 電感（如 3-Level Buck 或 Hybrid Buck [5][7]）**，讓電感吸收平滑壓差！

#### 比喻二：把「一躍而下」的高樓拆成「多階樓梯」（對應 3-Level / N-Level FCML）
傳統 **2-Level（兩電平）** 轉換器就像從 400 V 或 800 V 的二樓陽台「直接跳到一樓地面（0 V）」，又從地面「瞬間彈回二樓」：
* 腳（開關元件）必須承受整層樓的衝擊（全額耐壓 $V_{\text{bus}}$）；
* 避震器（電感 $L$）每次都要吸收「從 $V_{\text{bus}}$ 到 0 V」的超大落差（伏秒積大，電感只好做很大顆）。

**3-Level Flying Cap** 則是在樓梯中間擺了一個穩穩停在 $V_{\text{bus}}/2$ 高度的「懸空踏板（$C_{\text{fly}}$）」：
* 每次跨步最多只跨越半層樓（$V_{\text{bus}}/2$），每顆開關只需一半耐壓；
* 電感看到的電壓擺幅減半、頻率加倍，避震器（電感）體積瞬間大縮水 [1][2][5]！

---

### 1.3 工程師最常搞混：`Flying Cap (C_fly)` vs. `Bootstrap Cap (C_boot)`

同樣是「兩端都不接地、隨開關節點浮動」的電容，設計規格卻天差地遠：

| 比較項目 | Flying Cap（飛跨電容 $C_{\text{fly}}$） | Bootstrap Cap（自舉電容 $C_{\text{boot}}$） |
| :--- | :--- | :--- |
| **所在位置** | **主功率級（Power Stage）** 內部，直接串接在主開關之間 | **閘極驅動輔助迴路（Gate Driver）** 上，跨接於 HB/BOOT 與 SW |
| **承載電流** | **安培級至數十安培（主負載電流）**，承受劇烈高頻 $I_{\text{RMS}}$ | **毫安級（mA）**，只提供上橋開關 $Q_g$ 充放電與靜態偏壓 |
| **核心目的** | 搬運主功率能量、切分開關耐壓（$V_{\text{bus}}/(N-1)$）、倍增電感頻率 | 墊高上橋驅動器電源電位，讓上橋 NMOS/GaN 能正常導通 |
| **典型容值與材質** | 數 µF ～ 數十 µF（多顆大容量 X7R MLCC 或薄膜電容並聯） | 0.1 µF ～ 1 µF 小型 MLCC |
| **直流耐壓與偏壓要求** | 極嚴格！須精算 **DC Bias 容值衰減**、$I_{\text{RMS}}$ 溫升與開機均壓 | 只需高於 $V_{\text{GS}} / V_{\text{CC}}$（常見 16 V～25 V 耐壓即可） |
| **失效後果** | 開關瞬間過壓炸管、電感飽和、iTHD 暴衝 | 上橋無法導通、切換異常或驅動晶片損毀 |

---

## 第二章：從 2-Level → 3-Level → N-Level 運作原理解析

本章聚焦 **伺服器（48 V / 400 V M-CRPS）** 與 **工業高壓（800 V～900 V）** 最常用的飛跨電容拓撲。

### 2.1 對照基準：傳統 2-Level（兩電平）半橋
傳統 2-Level 降壓／圖騰柱高速橋臂只有 2 顆開關（$S_{\text{top}}, S_{\text{bot}}$）與 1 顆電感 $L$：
* **開關節點電壓 $V_{\text{SW}}$**：只在 $0$ 與 $V_{\text{bus}}$ 之間兩階跳動。
* **開關耐壓應力**：每顆開關必須阻斷完整母線電壓 $V_{\text{DS,max}} = V_{\text{bus}}$。
* **電感單週期峰對峰伏秒積（Volt-Second Product, $\Lambda_{\text{pp,2L}}$）**：
  $$\Lambda_{\text{pp,2L}}(D) = V_{\text{bus}} \cdot T_{\text{sw}} \cdot D(1 - D)$$
  在佔空比 $D = 0.5$ 時達到最大值：
  $$\Lambda_{\text{pp,2L,max}} = \frac{V_{\text{bus}} \cdot T_{\text{sw}}}{4}$$
  電感電流峰對峰漣波為 $\Delta I_{L,\text{pp}} = \frac{\Lambda_{\text{pp}}}{L}$。

---

### 2.2 3-Level Flying Cap（三電平飛跨電容橋臂）逐步拆解

將 2 顆開關擴充為 **4 顆串聯開關**（$S_1, S_2, S_3, S_4$，其中 $(S_1, S_4)$ 互補、$(S_2, S_3)$ 互補），並在 $(S_1\text{–}S_2)$ 中點與 $(S_3\text{–}S_4)$ 中點之間跨接 1 顆飛跨電容 $C_{\text{fly}}$，穩態電壓維持在 $V_{C\text{fly}} = \frac{V_{\text{bus}}}{2}$。

```mermaid
flowchart LR
    VBUS["V_bus (+母線)"] --> S1["S1 (高壓側上管)"]
    S1 --> N1["節點 A (S1-S2中點 / C_fly+)"]
    N1 --> S2["S2 (高壓側下管)"]
    N1 -.->|"跨接飛跨電容 C_fly (穩態 V_bus/2)"| N2["節點 B (S3-S4中點 / C_fly-)"]
    S2 --> SW["開關節點 V_SW (0 / V_bus/2 / V_bus)"]
    SW --> S3["S3 (低壓側上管)"]
    S3 --> N2
    N2 --> S4["S4 (低壓側下管)"]
    S4 --> GND["GND (母線負端)"]
    SW --> L["功率電感 L (等效頻率 2·f_sw)"]
    L --> OUT["輸出電容 / PFC 電網端"]
```

#### 四種合法開關狀態（$V_{C\text{fly}} \approx V_{\text{bus}}/2$）

由上至下串聯開關依序為 **$S_1$（最上）→ $S_2$ → $V_{\text{SW}}$ → $S_3$ → $S_4$（最下）**，$C_{\text{fly}}^+$ 接於 $(S_1, S_2)$ 之間，$C_{\text{fly}}^-$ 接於 $(S_3, S_4)$ 之間。  
兩組互補 PWM 為：**$(S_1, S_4)$ 互補**、**$(S_2, S_3)$ 互補**（各自相差 $180^\circ$ 相移）。據此，電流路徑（假設電感電流 $I_L > 0$ 由 $V_{\text{SW}}$ 流向負載）如下表：

| 狀態 | 導通開關 | 關斷開關（各承壓） | $V_{\text{SW}}$ 電位 | 物理路徑與 $C_{\text{fly}}$ 充放電方向（$I_L > 0$） |
| :--- | :---: | :---: | :---: | :--- |
| **State 1** | $S_1, S_2$ | $S_3, S_4$（各 $V_{\text{bus}}/2$） | **$V_{\text{bus}}$** | $V_{\text{bus}} \to S_1 \to S_2 \to V_{\text{SW}} \to L$（旁路，$C_{\text{fly}}$ 不動） |
| **State 2** | $S_1, S_3$ | $S_2, S_4$（各 $V_{\text{bus}}/2$） | **$V_{\text{bus}} - V_{C\text{fly}} = \frac{V_{\text{bus}}}{2}$** | $V_{\text{bus}} \to S_1 \to C_{\text{fly}}^+ \to C_{\text{fly}}^- \to S_3 \to V_{\text{SW}} \to L$（**$C_{\text{fly}}$ 充電**，電壓上升） |
| **State 3** | $S_2, S_4$ | $S_1, S_3$（各 $V_{\text{bus}}/2$） | **$V_{C\text{fly}} = \frac{V_{\text{bus}}}{2}$** | $\text{GND} \to S_4 \to C_{\text{fly}}^- \to C_{\text{fly}}^+ \to S_2 \to V_{\text{SW}} \to L$（**$C_{\text{fly}}$ 放電**，電壓下降） |
| **State 4** | $S_3, S_4$ | $S_1, S_2$（各 $V_{\text{bus}}/2$） | **$0$** | $\text{GND} \to S_4 \to S_3 \to V_{\text{SW}} \to L$（續流旁路，$C_{\text{fly}}$ 不動） |

#### 白話看懂「自然均壓（Natural Balancing）」機制
在 **180° 相移 PWM（Phase-Shifted PWM, PS-PWM）** 下，外管對 $(S_1, S_4)$ 與內管對 $(S_2, S_3)$ 使用相同的佔空比 $D$，載波錯開半個週期（$T_{\text{sw}}/2$）：
* **當 $D < 0.5$ 時**：開關狀態依序循環 **`State 4 (0) → State 2 (充電) → State 4 (0) → State 3 (放電)`**。
  * 在一個週期內，充電時間（State 2）與放電時間（State 3）都剛好等於 $D \cdot T_{\text{sw}}$！
  * 若某瞬間 $V_{C\text{fly}}$ 不小心偏低於 $V_{\text{bus}}/2$：State 2 的 $V_{\text{SW}} = V_{\text{bus}} - V_{C\text{fly}}$ 會變高，導致電感電流在 State 2 期間爬升得比 State 3 更快，於是充進 $C_{\text{fly}}$ 的電荷比放掉的多，**自動把 $V_{C\text{fly}}$ 推回 $V_{\text{bus}}/2$**！反之偏高時也會自動拉回。
* **當 $D > 0.5$ 時**：開關狀態依序循環 **`State 1 (V_bus) → State 2 (充電) → State 1 (V_bus) → State 3 (放電)`**。充電與放電時間皆等於 $(1 - D) \cdot T_{\text{sw}}$，同樣具備自然平衡能力！

#### 3-Level 帶來的 3 大硬體紅利（以 TI 實戰設計為證 [1][2][3][5]）
1. **開關耐壓減半（$V_{\text{bus}} / 2$）**：
   * 800 V～900 V 工業／儲能三相系統，可直接採用 **650 V GaN FET**（如 TI **TIDA-010957** 與 **SDAA195** [2][3]），不必被迫用高導通電阻的 1200 V SiC。
   * 400 V 伺服器 M-CRPS PFC（如 TI **PMP41166** [1]），可用低耐壓、低 $R_{\text{DS(on)}} \cdot Q_g$ 品質因數（FOM）更優異的元件。
2. **電感看到的等效開關頻率加倍（$f_{\text{eff}} = 2 \cdot f_{\text{sw}}$）**：
   每顆 MOSFET 只需以 $f_{\text{sw}}$ 切換（控制切換損耗），但電感卻收到兩倍頻率的脈波。
3. **電感伏秒積最大值驟降為傳統 2-Level 的 1/4（減少 75%！）**：
   * 在 $D = 0.5$ 時，$V_{\text{SW}}$ 永遠停在 $V_{\text{bus}}/2$，若輸出也為 $V_{\text{bus}}/2$，**電感漣波理論值為零**！
   * 最差工作點發生在 $D = 0.25$ 與 $D = 0.75$：
     $$\Lambda_{\text{pp,3L,max}} = \frac{V_{\text{bus}} \cdot T_{\text{sw}}}{16} = \frac{1}{4} \Lambda_{\text{pp,2L,max}}$$
   如 TI SLYT807 所示 [5]，這能大幅縮小電感體積與磁芯損耗，或在相同熱封裝下顯著提升輸出功率密度。

---

### 2.3 N-Level FCML（多電平飛跨電容轉換器）通用縮放法則

將結構推廣至任意 **$N$ 電平（$N \ge 3$）**，每一組橋臂包含：
* **開關數量**：$2(N - 1)$ 顆串聯開關（搭配 $(N - 1)$ 組互補對，載波彼此相移 $\frac{360^\circ}{N - 1}$）。
* **飛跨電容數量**：$(N - 2)$ 顆飛跨電容。
* **飛跨電容穩態電壓階梯**：第 $k$ 顆電容（由靠近負端或低電位側算起，$k = 1, 2, \dots, N-2$）的穩態直流電壓為：
  $$V_{C\text{fly},k} = \frac{k}{N - 1} V_{\text{bus}}$$
* **單顆開關耐壓應力**：
  $$V_{\text{DS,max}} = \frac{V_{\text{bus}}}{N - 1}$$
* **電感等效頻率**：
  $$f_{\text{eff}} = (N - 1) \cdot f_{\text{sw}}$$

根據 **Z. Liao, Y. Lei & R. C. N. Pilawa-Podgurski (IEEE TPEL 2019)** [10] 對 $N$-Level FCML 電感伏秒積與被動元件體積的嚴謹推導，令 $M = N - 1$，將佔空比 $D \in [0, 1]$ 劃分為 $M$ 個區間，設區間索引 $m = \lfloor M \cdot D \rfloor$、區間內正規化佔空比 $d_{\text{sub}} = M \cdot D - m \in [0, 1)$，則**任意佔空比 $D$ 下的電感峰對峰伏秒積**為：
$$\Lambda_{\text{pp}}(D) = \frac{V_{\text{bus}} \cdot T_{\text{sw}}}{(N - 1)^2} \cdot d_{\text{sub}}(1 - d_{\text{sub}})$$

而在全工作範圍內相對傳統 2-Level 的**正規化最大電感伏秒積縮放率**為 [10]：
$$\hat{\Lambda} = \frac{1}{(N - 1)^2} \cdot \frac{f_{s,\text{2L}}}{f_{s,\text{ML}}}$$

* **零漣波點（Zero-Ripple Points）**：每當 $D = \frac{k}{N - 1}$（$k = 0, 1, \dots, N-1$）時，$d_{\text{sub}} = 0$，電感電流漣波為零！
* **驚人的平方反比效益**：當切換頻率不變（$f_{s,\text{2L}} = f_{s,\text{ML}}$）時，3-Level 電感伏秒積降為 **1/4（25%）**，4-Level 降為 **1/9（11.1%）**，5-Level 降為 **1/16（6.25%）**！

---

### 2.4 伺服器 48 V → 12 V 延伸架構：Hybrid Buck 與高功率 Switched-Cap

在 AI 伺服器／資料中心機架 48 V / 54 V 轉 12 V 中間匯流排轉換器（IBC）中，除了標準 3-Level Buck，工業界還大量採用以下兩種 Flying Cap 衍生架構：

1. **Hybrid Step-Down Converter（以 ADI LTC7821 為代表 [7]）**：
   * **原理**：前端先以開關電容分壓架構（帶多顆 $C_{\text{fly}}$）將 48 V 柔性降壓（Charge-Pump Front-End），後端無縫整合同步 Buck 電感調節輸出至精準 12 V。
   * **實務效益**：電感看到 **3 倍等效頻率**，開關管承受減半電壓應力且實現軟切換特性；相比傳統 Buck **體積可縮減達 50%**（或在同頻率下效率提升約 3%）[7]。
   * **啟動保護**：內建開機前**預平衡電路（Pre-balancing）**，在正式切換前先把飛跨電容與輸出電容充至目標比率，徹底消除純電容切換開機湧浪電流 [7]。
2. **高功率固定變壓比 Switched-Cap（以 ADI LTC7820 / DN571 為代表 [8]）**：
   * **原理**：完全無電感，只用 4 顆 MOSFET 驅動多顆 1210 X7R 10 µF 陶瓷 $C_{\text{fly}}$，在 DN571 實測 12 V 轉 24 V / 170 W（500 kHz）達到 **98.8% 峰值效率** 與 **1500 W/in³** 超高功率密度 [8]。
   * **理論根基（Seeman & Sanders, IEEE TPEL 2008 [9]）**：開關電容轉換器的損耗可用等效輸出阻抗 $R_{\text{eq}}$ 模型描述，隨切換頻率分為兩區：
     * **慢速切換極限（Slow Switching Limit, SSL）**：頻率較低時，$C_{\text{fly}}$ 每次都完全充放電平衡，損耗主要來自電容充放電的電荷重新分配，$R_{\text{SSL}} \propto \frac{1}{f_{\text{sw}} \cdot C_{\text{fly}}}$。
     * **快速切換極限（Fast Switching Limit, FSL）**：頻率很高時，開關時間遠小於 $RC$ 時間常數，$R_{\text{FSL}} \propto R_{\text{DS(on)}} + \text{ESR}$。
     工程選型必須讓工作點落在 SSL 與 FSL 轉折交叉點附近，才能兼顧體積與效率 [9]。

### 2.5 伺服器與高壓 3-Level 業界標竿參考設計對比

在 400 V 伺服器電源（M-CRPS）與 800 V～900 V 工業高壓系統中，3-Level Flying Capacitor 已成為兼具功率密度與效率的主流旗艦方案：

* **Infineon 5.6 kW M-CRPS 參考設計（AI / 企業級伺服器電源）[12]**：
  * **尺寸與功率密度**：185 mm M-CRPS 規範，實現 **170 W/in³** 超高功率密度與 **>98%** 系統峰值效率。
  * **PFC 級**：採用 **3-Level Flying Capacitor (3LFC) Totem-Pole PFC**（結合 **CoolSiC™ + CoolMOS™**），PFC 單級峰值效率達 **>99%**。
  * **隔離 DC-DC 級**：採用 **CoolGaN™** 驅動之精巧半橋 **LLC + SR**（切換頻率約 **350 kHz**）並搭配整合式磁性元件。
  * **保持時間（Hold-up）**：導入主動儲能緩衝（Active Energy Buffer），於 5.6 kW 滿載下提供完整 **12 ms Hold-up Time**，大幅縮減傳統高壓鋁電解電容體積。
  * **數位控制核心**：**PSoC™ Control C3** MCU 整合可編程電源控制加速器（PPCA），應對 AI 伺服器極端動態負載瞬態。
* **Texas Instruments PMP41166（3.6 kW M-CRPS）[1]**：3-Level Flying Cap Totem-Pole PFC 搭配 LMG3522R030 GaN、C2000 MCU 與 Baby Boost 保持架構，瞄準低輕載 iTHD 與 80+ Titanium 效率。
* **Texas Instruments TIDA-010957（15–30 kW 三相雙向）[2]**：以 650 V GaN 運行於最高 900 V DC 母線，峰值效率 98.9%，完整示範預充電與閉迴路主動均壓。

---

## 第三章：2-Level vs. 3-Level vs. N-Level（4L / 5L / N-L）全方位優缺點比較

這是決定系統架構時最關鍵的一張決策矩陣：

### 3.1 量化規格與工程代價完整對照表

| 比較維度 | 2-Level（傳統兩電平） | 3-Level（三電平） | 4-Level（四電平） | 5-Level（五電平） | 一般 $N$-Level FCML |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **每橋臂開關數** | $2$ | $4$ | $6$ | $8$ | $2(N - 1)$ |
| **每橋臂 $C_{\text{fly}}$ 數** | $0$ | $1$ | $2$ | $3$ | $N - 2$ |
| **$C_{\text{fly}}$ 電壓階梯** | 無 | $\frac{1}{2}V_{\text{bus}}$ | $\frac{1}{3}V_{\text{bus}}, \frac{2}{3}V_{\text{bus}}$ | $\frac{1}{4}, \frac{2}{4}, \frac{3}{4}V_{\text{bus}}$ | $\frac{k}{N-1}V_{\text{bus}}$ |
| **單開關阻斷電壓** | $100\%\,V_{\text{bus}}$ | $50\%\,V_{\text{bus}}$ | $33.3\%\,V_{\text{bus}}$ | $25\%\,V_{\text{bus}}$ | $\frac{1}{N-1}V_{\text{bus}}$ |
| **電感等效頻率** | $1\times f_{\text{sw}}$ | $2\times f_{\text{sw}}$ | $3\times f_{\text{sw}}$ | $4\times f_{\text{sw}}$ | $(N-1)\cdot f_{\text{sw}}$ |
| **最大伏秒積縮放率** | **$100\%$** (基準) | **$25\%$**（降 4 倍） | **$11.1\%$**（降 9 倍） | **$6.25\%$**（降 16 倍） | $\frac{1}{(N-1)^2}$ |
| **零漣波佔空比點** | $0, 1$ | $0, \mathbf{0.5}, 1$ | $0, \mathbf{0.33, 0.67}, 1$ | $0, \mathbf{0.25, 0.5, 0.75}, 1$ | $k/(N-1)$ |
| **導通損耗趨勢** | 單迴路串 1 顆管，但高壓管 $R_{\text{DS(on)}}$ 較差 | 串 2 顆管，但低半壓管 FOM 遠優，總導通常更低或持平 | 串 3 顆管；若從 650 V 降至 200 V/300 V 矽/GaN 可能更低，但封裝與走線寄生電阻上升 | 串 4 顆管；超過某臨界後「串聯顆數與 PCB 走線電阻」開始抵消低壓優勢 | 串聯 $(N-1)$ 顆管，存在最佳級數甜蜜點 |
| **開關切換與 EMI ($dv/dt$)** | $dv/dt$ 極大，共模/差模雜訊強，EMI 濾波器龐大 | 階梯電壓減半，高頻諧波大幅下降，X 電容可縮小 | $dv/dt$ 降至 $1/3$，電感與 EMI 進一步微縮 | 極低 $dv/dt$，電感極小 | $dv/dt$ 縮為 $1/(N-1)$，EMI 極佳 |
| **浮動驅動電源複雜度** | 極低（1 自舉 + 1 接地） | 中等（3 浮動或隔離供電） | 高（5 浮動驅動，級聯自舉壓降嚴重） | 極高（7 浮動，須多路隔離電源與隔離訊號） | $2N-3$ 路浮動驅動，隔離電源成本急升 |
| **均壓控制與預充電** | 無均壓問題 | 自然均壓強，高動態/AC 負載常輔以簡單 P/PI 主動均壓 + 開機預充電 | 多顆 $C_{\text{fly}}$ 耦合，對驅動延遲偏差敏感，多數高功率應用需主動偵測均壓 | 需多組電壓感測、高速 MCU/FPGA 精密相移控制與複雜開機預充序列 | 控制與保護難度隨 $N$ 呈指數級上升 |
| **單點故障與保護難度** | 單純（硬體過流/退飽和保護成熟） | 中等（任一級失衡會連鎖過壓另一級） | 複雜（多電容能量儲存，故障隔離與關斷序列難設計） | 極複雜 | 工業量產認證門檻高 |
| **伺服器/工業典型落點** | 低成本 2 kW 以下、傳統 1200 V SiC 兩電平 | **400 V M-CRPS PFC（PMP41166）[1]、800–900 V 三相 GaN（TIDA-010957）[2]** | **48 V 轉 1～12 V 超高密度點負載、部分 800 V～1.5 kV 高壓設計** | 航空電力、極限功率密度競賽（如 Google Little Box）、超高壓 DC-DC | 特定極端體積受限或特高壓模組化系統 |

---

### 3.2 深度洞察：為什麼「3-Level」常是伺服器與高壓電源的工程甜蜜點？

從數學邊際效益來看，**從 2-Level 跨入 3-Level 是性價比最高的一步**：
* **2L → 3L**：僅增加 **1 顆** $C_{\text{fly}}$ 與 **2 顆** 開關，就一口氣砍掉 **75% 的電感最大伏秒積**（$\frac{1}{1^2} \to \frac{1}{2^2}$），同時把 800 V 母線降進最成熟、性價比最高的 **650 V GaN / SiC** 耐壓甜蜜區 [2][3]；在 400 V PFC 上則可跨入超低 $R_{\text{DS(on)}}$ 的 300 V～400 V 元件區，並大幅縮小 PFC 電感與 EMI X 電容 [1]。
* **3L → 4L 以降的邊際遞減**：
  * 伏秒積從 $25\%$ 降到 $11.1\%$（再省 13.9 個百分點），再到 5L 的 $6.25\%$（再省 4.85 個百分點），節省幅度快速收斂；
  * 但代價卻急劇放大：
    1. **多顆飛跨電容體積反噬**：4L/5L 的高壓薄膜／MLCC 電容須分別承受 $\frac{1}{3}V_{\text{bus}}, \frac{2}{3}V_{\text{bus}} \dots$，並聯顆數與佔板面積反而抵消了電感縮小的紅利；
    2. **串聯導通與寄生電感（Commutation Loop）**：每一顆開關與相鄰 $C_{\text{fly}}$ 構成的換流迴路（$L_{\text{loop}}$）若無法對稱收緊，高頻切換振鈴（Ringing）反而拉高開關損耗與 EMI；
    3. **隔離電源與故障保護**：6～8 顆高速浮動驅動電源、ADC 採樣通道、C2000/FPGA 高解析度 PWM 資源與安規爬電距離，使 BOM 成本與可靠度風險陡增。

> **選型口訣**：  
> * 需要「最高性價比、易過安規、電感與 EMI 大瘦身」→ 優先選 **3-Level**；  
> * 遇到「電感空間被極度壓縮（如超薄 1U/OCP 機箱或極高降壓比 48 V → 1 V）」且願意投入多迴路主動均壓控制 → 才評估 **4-Level 以上（或 Hybrid SC）**。

---

## 第四章：iTHD（輸入電流總諧波失真）深度解析與改善方向

在伺服器電源（特別是 AI 伺服器電源）與工業 AC-DC 系統中，PFC 級的任務不只是把交流整成穩定的 400 V / 800 V 直流，還必須讓抽自電網的輸入電流波形盡可能貼近完美正弦波，也就是壓低 **iTHD（Input Current Total Harmonic Distortion）**。

### 4.1 產業真實規格門檻（OCP CRPS / M-CRPS & 80+ Titanium）

根據 Open Compute Project（OCP）伺服器電源 **CRPS / M-CRPS** 規範，電源必須在 10%、20%、50%、100% 負載點同時滿足嚴格的 PF、iTHD 與鈦金級（80+ Titanium）效率 [1][16]：

| 負載點 | 典型 M-CRPS PF 下限 | 典型 M-CRPS iTHD 上限 | 新世代 AI 伺服器 GaN 實測參考目標 | 80+ Titanium 效率要求 (230 VAC) |
| :---: | :---: | :---: | :---: | :---: |
| **10% 輕載** | $\ge 0.90 \sim 0.92$ | **$< 10\%$**（舊版放寬至 $\le 20\%$） | $< 5\%$ [1][16] | $\ge 90\%$ [16] |
| **20% 負載** | $\ge 0.96$ | **$< 7.5\% \sim 8\%$** | $< 4\% \sim 5\%$ | $\ge 94\%$ [16] |
| **50% 負載** | $\ge 0.98$ | **$< 5.0\%$** | $< 2\%$ [1][16] | $\ge 96\%$ [16] |
| **100% 滿載** | $\ge 0.99$ | **$< 3.5\% \sim 4.0\%$** | $< 2\%$ [1][16] | $\ge 91\% \sim 94\%$ [16] |

其中，功率因數（True Power Factor）與位移因數 $\cos\phi_1$、總諧波失真 $\text{THD}_i$ 的嚴格數學關係為：
$$\text{PF} = \frac{\cos\phi_1}{\sqrt{1 + \text{THD}_i^2}}$$
**為什麼「10% 輕載 iTHD」最難過？** 因為滿載時電流很大，雜訊或固定無功電流佔比微不足道；但到了 10% 輕載，基波有效電流 $I_1$ 縮水為 $1/10$，任何一點 EMI X 電容超前電流、過零點毛刺或死區誤差，都會被分母放大 10 倍，同時還要維持 90% 以上的輕載效率，形成工程上經典的兩難！

---

### 4.2 為什麼 Flying Cap 拓撲天生對 iTHD 有利？
1. **階梯電壓與極低高頻漣波**：$0 \leftrightarrow \frac{V_{\text{bus}}}{2} \leftrightarrow V_{\text{bus}}$ 的三電平切換讓電感電流漣波大幅減小，差模 EMI 噪聲基底明顯降低。
2. **間接大幅減少 EMI X 電容（$C_X$）容值**：因為開關側高頻雜訊變小，前端 EMI 濾波器所需的 $C_X$ 可以跟著縮小——而 **較小的 $C_X$ 正是挽救 10% 輕載 iTHD 與 PF 的最大結構性紅利**！
3. **高等效頻率推升電流環頻寬**：等效 $2 f_{\text{sw}}$ 或 $(N-1)f_{\text{sw}}$ 允許更高的數位電流控制頻寬，在電網電壓波動或過零轉態時追得更緊 [1][2]。

---

### 4.3 iTHD 惡化的 6 大根因 × 8 大系統級改善方向

以下將伺服器／工業 PFC（特別是 Totem-Pole 與 3-Level Flying Cap PFC）實務中最有效的改善手段拆解為「病徵 → 物理根因 → 具體工程對策 → 業界參考來源」：

#### 方向一：消除「AC 過零點交越失真（Zero-Crossing Distortion）」
* **病徵**：交流電壓經過 0 V 附近時，輸入電流出現突波尖峰（Spike）或短暫平頂死區（Dead-band）。
* **物理根因**：
  1. Totem-Pole 慢速工頻橋臂（Slow Leg）在過零點切換極性時，若存在反向恢復電荷 $Q_{\text{rr}}$ 或上下管寄生電容 $C_{\text{oss}}$ 充放電失衡，會瞬間對電網灌出尖峰電流；
  2. 在過零點處高速橋臂與慢速橋臂的驅動交接時序若與軟體鎖相環（SPLL）有幾十微秒誤差，或電感電流反灌，就會炸出明顯突波。
* **具體改善對策**：
  * **元件端**：高頻腳選用無反向恢復電荷的 **GaN HEMT**（如 TI PMP41166 [1]）或 SiC MOSFET。
  * **偵測與鎖相**：用高速比較器（如 TI C2000 內建 **CMPSS**）搭配高精度 **SPLL** 鎖定精準過零點，並避開過零極小電壓區的誤觸發 [4]。
  * **軟換向策略（Soft-Start at Zero-Crossing）**：在極性翻轉後的最初數個切換週期內，封鎖或平滑漸進拉升高速管佔空比（Duty Ramp-up），讓儲存在寄生電容的能量緩慢釋放，避免硬切換衝擊電網 [4]。

#### 方向二：EMI X 電容（$C_X$）超前無功電流補償與減容設計
* **病徵**：10%～20% 輕載時，電流波形看起來還是正弦波，但相位明顯**超前**輸入電壓，導致 $\cos\phi_1$ 下降、位移 PF 惡化，且高頻雜訊放大。
* **物理根因**：輸入端的安規濾波 X 電容持續從電網抽取超前 $90^\circ$ 的電容性無功電流：
  $$i_{C_X}(t) = C_X \frac{d v_{\text{ac}}(t)}{dt} = \omega C_X V_{\text{pk}} \cos(\omega t)$$
  當電流感測器位於電橋／$C_X$ **之後** 時，控制迴路以為電網電流已經跟電壓同相，卻忘了加上前面 $C_X$ 吃掉的那一塊超前電流！
* **具體改善對策**：
  * **虛擬 X 電容前饋補償（Virtual Admittance / $C_X$ Feedforward）**：在數位控制迴路（如 C2000 MCU）的電流參考值 $I_{\text{ref}}$ 中，預先減去已知的 $C_X$ 電流模型：
    $$I_{\text{ref,comp}}(t) = I_{\text{ref}}(t) - \hat{C}_X \frac{d v_{\text{ac}}(t)}{dt}$$
    （實作時直接把 SPLL 算出的正交餘弦分量乘上 $\omega \hat{C}_X V_{\text{pk}}$ 扣掉，不需直接對含噪訊號微分，即可讓「真正流進插頭的電流」重新與電網電壓精準同相！）
  * **善用 3-Level 減容**：利用 3L/NL 較低的差模噪聲特性，盡可能壓低實體 $C_X$ 總容值。

#### 方向三：死區時間失真補償（Adaptive Dead-Time & Volt-Second Feedforward）
* **病徵**：電流波形在過零點附近變扁或扭曲，頻譜分析顯示 **3 次、5 次、7 次等奇次諧波** 偏高。
* **物理根因**：為了防止橋臂上下管直通（Shoot-through），必須插入死區時間 $t_{\text{dead}}$。在 $t_{\text{dead}}$ 期間，電流走向取決於電感電流方向而非 PWM 指令，等於在每個切換週期注入了與電流方向相反的誤差伏秒數 $\Delta V_{\text{dead}} = \frac{t_{\text{dead}}}{T_{\text{sw}}} V_{\text{bus}} \cdot \text{sign}(i_L)$。輕載時這塊固定誤差佔比極大，造成類方波壓降，直接推高 3/5/7 次奇次諧波。
* **具體改善對策**：
  * **自適應死區時間（Adaptive Dead-Time）**：根據即時電流大小動態調整 $t_{\text{dead}}$（如 TI **TIDM-02008** [4] 與 Infineon 技術文件 [12]）；在輕載低電流時適當調整以協助 $C_{\text{oss}}$ 諧振達成 ZVS，重載高電流時縮短不必要死區。
  * **數位死區前饋補償**：在 PWM 佔空比輸出端預先加上 $\pm \frac{t_{\text{dead}} - t_{\text{delay}}}{T_{\text{sw}}}$ 的極性補償量（在 $i_L \approx 0$ 附近採線性過渡區避免振盪）。

#### 方向四：Flying Cap 專用——主動飛跨電容均壓與紋波抑制
* **病徵**：只有多電平（3L/NL）才會出現的特徵——輸入電流出現 **偶次諧波（如 2 次、4 次）**、波形正負半週不對稱，或電感高頻漣波突然變大、甚至過零轉態抖動。
* **物理根因**：理想上 180° 相移 PWM 會自然平衡 $C_{\text{fly}}$ 電壓，但真實世界中：**閘極驅動器傳播延遲差（Driver Skew）**、開關 $R_{\text{DS(on)}}$ 微小差異，以及 PFC 本身工頻 $50/60\text{ Hz}$ 電流劇烈變動，會導致 $V_{C\text{fly}}$ 偏離 $\frac{V_{\text{bus}}}{2}$。一旦偏離，State 2（$V_{\text{bus}} - V_{C\text{fly}}$）與 State 3（$V_{C\text{fly}}$）給電感的電壓就不一樣高，直接產生**不對稱伏秒誤差與低頻電流畸變** [1][2][3]。
* **具體改善對策**：
  * **硬體時序對稱**：兩組互補通道的隔離驅動器務必挑選同批次／低通道間延遲誤差（Channel-to-Channel Skew $< 2\text{ ns}$）的規格，PCB 走線等長。
  * **閉迴路主動均壓控制（Active Voltage Balancing）**：即時量測 $V_{C\text{fly}}$（搭配隔離差分放大器或電阻分壓採樣），透過簡單的比例控制器（P Controller）微調外管與內管的佔空比差值 $\Delta d$：
    $$\Delta d = K_b \cdot \text{sign}(i_L) \cdot \left(\frac{V_{\text{bus}}}{2} - V_{C\text{fly}}\right)$$
    並疊加為 $d_1 = D + \Delta d$、$d_2 = D - \Delta d$（注意隨電感電流方向 $\text{sign}(i_L)$ 反號！），即可把 $V_{C\text{fly}}$ 牢牢釘在 $V_{\text{bus}}/2$ [2][3]。
  * **兼顧 DC Bias 的 $C_{\text{fly}}$ 容值選型**：避免低估直流偏壓導致電容電壓紋波過大，進而放大動態均壓誤差。

#### 方向五：電流內環佔空比前饋、多諧振抑制與「THD 增強器」
* **病徵**：電流跟不上工頻正弦變化（特別在波峰或 1/4 週期附近凹陷），3/5/7/9 次諧波壓不下去。
* **物理根因**：傳統單純 PI 控制器對 50/60 Hz 交流追蹤存在穩態相位誤差，面對 3 倍頻（150/180 Hz）、5 倍頻（250/300 Hz）的增益又不夠高。
* **具體改善對策**：
  * **佔空比前饋（Duty-Cycle Feedforward）**：直接依理論穩態關係計算基礎佔空比 $d_{\text{ff}} = 1 - \frac{|v_{\text{ac}}(t)|}{V_{\text{bus}}}$（對 3-Level 依等效電平映射），讓電流環 PI 只需負責極小幅度的誤差微調，大幅減輕環路負擔。
  * **多諧振比例諧振控制器（Multi-Resonant PR Controller）**：在電流內環並聯針對 $3 f_{\text{line}}, 5 f_{\text{line}}, 7 f_{\text{line}}$ 的諧振峰補償器（或重複控制器 Repetitive Control），精準把特定奇次諧波「壓扁」。
  * **THD Enhancer（onsemi 經典技巧 [13]）**：如 onsemi NCP1680 / NCP1681 在臨界導通（CrM）圖騰柱 PFC 中，於電流靠近過零點低谷時適度微幅延長導通時間，專門抵銷自然電流塌陷，讓輕中載保持極低 iTHD [13]。

#### 方向六：輕載 CCM / DCM 邊界校正與平滑模式切換
* **病徵**：10% 輕載一旦進入不連續導通模式（DCM），電流瞬間大幅偏低、波峰變尖或劇烈震盪，iTHD 暴衝。
* **物理根因**：在 CCM 下採樣電感中點電流等於「平均電流」；但進入 DCM 後，電流有很大一段時間歸零，若沿用 CCM 佔空比算式與中點採樣法，會嚴重高估實際平均電流，導致迴路輸出過低！
* **具體改善對策**：
  * **DCM 佔空比數學重建 / 補償**：根據連續與不連續模式下的電流三角形幾何關係，在輕載切換至精確的 DCM 佔空比映射公式，或採用對平均電流進行過採樣積分。
  * **TCM / CrM ZVS 轉換與遲滯平滑切換**：如 Infineon [12] 與 TI [4] 方案，在輕載切入 TCM/CrM 並延長死區達成 ZVS（同時顧及 90% 輕載鈦金效率！）；若是多相或「3-Level ↔ 2-Level 切相／降階省電模式（Phase / Level Shedding）」，必須加上足夠的功率遲滯區間（Hysteresis）與斜坡過渡，防止在臨界點來回跳動拉高 iTHD。
  * **高精度低失調感測**：採用零偏壓漂移、高共模抑制的隔離電流調變器或霍爾感測器（如 TI PMP41166 使用的 AMC1306 / TMCS1133 [1]），避免 mV 級零點偏移在輕載產生 2 次偶次諧波或單邊偏移。

#### 方向七：磁性元件非線性防飽和與母線雙頻（$2f_{\text{line}}$）濾波
* **病徵**：電網電流「波峰削平（Peak Clipping）」，或正弦波明顯不對稱、含大量 3 次諧波。
* **物理根因**：
  1. 升壓電感磁芯（如部分高初始磁導率粉芯）在波峰大電流時感值 $L(I)$ 劇烈下降（軟飽和），電流環增益暴增引起局部振盪或削波；
  2. 單相 PFC 的輸出直流母線天生帶有 2 倍工頻（100 Hz / 120 Hz）電壓漣波，若直接回饋進電壓外環，會與輸入電壓相乘調變出 **3 次諧波**！
* **具體改善對策**：
  * **電壓外環 $2f_{\text{line}}$ 陷波濾波器（Notch Filter）** + 極低頻寬設計（如 10～15 Hz），阻斷 100/120 Hz 漣波污染電流參考值 $I_{\text{ref}}$。
  * **Baby Boost 保持時間架構（Hold-up Time Optimization）**：如 TI **PMP41166** [1] 在主 PFC 後端搭配微型輔助升壓級（Baby Boost），既能縮小大體積電解電容、也可讓主母線電壓漣波設計更有彈性，確保 PFC 電感留足飽和餘裕度。

---

### 4.4 工程師 iTHD 除錯快速診斷表

| 實測異常現象 | 頻譜特徵（主要諧波） | 最可能的物理根因 | 優先下手順序（Checklist） |
| :--- | :--- | :--- | :--- |
| **過零點出現向上/向下尖峰** | 高頻寬帶諧波 + 奇次偏高 | 慢管 $Q_{\text{rr}}$、$C_{\text{oss}}$ 放電衝擊、SPLL 相位不準 | 1. 檢查過零軟換向時序<br>2. 校準 SPLL 與比較器濾波延遲 |
| **過零點整段平平的（平頂死區）** | **3、5、7 次奇次諧波** 暴衝 | 死區時間過長未補償、輕載進 DCM 未校正 | 1. 開啟死區前饋與自適應死區<br>2. 檢查 DCM 佔空比修正與過零電流採樣 |
| **波形還是正弦，但相位超前電壓** | 基波相位超前（$\cos\phi_1$ 掉） | EMI $C_X$ 無功電流未補償（感測器在 $C_X$ 後） | 1. 加入虛擬 $C_X$ 前饋補償<br>2. 評估 3-Level 降低實體 $C_X$ |
| **正負半週不對稱／電流有直流偏置** | **2、4 次偶次諧波** 顯著 | 電流感測器 Zero-Offset、**$C_{\text{fly}}$ 均壓失衡** | 1. 校準 ADC / 感測器零點偏置<br>2. 量測 $V_{C\text{fly}}$ 確認均壓與 Driver Skew |
| **波峰處高頻振盪或局部削平** | 3 次諧波 + 高次群聚諧波 | 升壓電感磁芯在峰值電流飽和、電流環相位裕度不足 | 1. 量測電感電流波峰斜率確認 $L(I)$ 跌落<br>2. 檢查電壓環 $2f_{\text{line}}$ Notch Filter |

---

## 第五章：高壓與伺服器 Flying Cap 實務設計 5 大避坑指南

1. **MLCC 直流偏壓衰減（DC Bias Derating）——最容易踩的隱形陷阱 [15]**：
   * Class II 陶瓷電容（X5R / X7R / X7T）在加上直流電壓後，有效容值可能暴跌 **50%～70%** [15]！
   * **實務做法**：千萬不要只看規格書上的「0 V 標稱容值」。例如在 400 V PFC 中，$C_{\text{fly}}$ 工作在 200 V DC 偏壓下，若選用 250 V 額定電容，實效容值可能只剩標稱的三成。務必使用 **Murata SimSurfing** 等動態模型 [15] 查出實際 $V_{C\text{fly}}$ 與溫度下的真實容值，並透過提高耐壓餘裕（如 450 V/630 V 規格或改用薄膜／C0G 混搭）確保穩定。
2. **$I_{\text{RMS}}$ 紋波電流與內部自發熱（$P_{\text{loss}} = I_{\text{RMS}}^2 \cdot \text{ESR}$）[8][14]**：
   * 無論是在 48 V Hybrid Buck 還是在 3-Level PFC，主電流高頻切換都直接流經 $C_{\text{fly}}$ 介質。
   * **實務做法**：不要用單一顆大容值 MLCC 硬扛，應將所需容值拆分為 **多顆較小封裝並聯**（如 ADI DN571 並聯多顆 1210 10 µF [8]），既能把總 ESR 除以降溫，又能分散 PCB 熱點。
3. **高壓開機預充電（Pre-charging）與湧浪電流保護 [2][3][7]**：
   * 想像一下：800 V 系統剛上電瞬間，$C_{\text{fly}}$ 上面電壓是 **0 V**。如果此時直接開啟開關，$S_1$ 或 $S_3$ 兩端會瞬間承受整條 800 V 母線而超過 650 V GaN 的耐壓極限，或產生毀滅性湧浪電流！
   * **實務做法**：參考 TI **SDAA195 / TIDA-010957** 與 ADI **LTC7821**，必須設計專用的電阻／輔助預充網路或軟啟動演算法，確保在 PWM 正式發波前，先將 $C_{\text{fly}}$ 緩慢預充至穩態目標電壓（如 $V_{\text{bus}}/2$） [2][3][7]。
4. **浮動閘極驅動供電策略**：
   * 傳統 2-Level 用單純 Bootstrap（自舉二極體+電容）很省錢；但在 3-Level 以上，各層級的開關參考點浮動且連續級聯，級聯 Bootstrap 會累積二極體壓降與充電視窗受限（特別在極端佔空比下）。高壓高可靠度伺服器／工業機種（如 TIDA-010957）多建議為高側開關配置獨立小型隔離電源或專用的多通道浮動供電架構 [2][3]。
5. **PCB Layout 黃金法則**：
   * **最小化每個 Cell 的高頻換流迴路**：在 3-Level 橋臂中，最致命的寄生電感迴路是「$(S_1, S_4)$ 經由 $V_{\text{bus}}$ 退耦電容與 $C_{\text{fly}}$ 的迴路」以及「$(S_2, S_3)$ 經由 $C_{\text{fly}}$ 的迴路」。$C_{\text{fly}}$ 與高頻退耦電容必須緊貼對應開關腳位，並利用相鄰內層作緊密回流路徑抵銷磁場。
   * **對稱性**：並聯的多顆 $C_{\text{fly}}$ 走線長度與過孔數必須對稱，避免電流集中燒毀其中一顆；高壓腳位保留足夠安規爬電與電氣間隙（Creepage & Clearance）。

---

## 第六章：設計檢核清單（Checklist）與實際權威來源

### 6.1 設計上板前快速檢核清單
- [ ] **拓撲確認**：已評估 2L vs. 3L vs. 4L 的電感縮減效益 vs. 浮動驅動與佈局複雜度（400 V PFC / 800 V 三相建議優先驗證 3-Level）。
- [ ] **$C_{\text{fly}}$ 實效容值**：已查核工作直流偏壓（DC Bias）與最高環境溫度下的實際剩餘容值，而非只看 0 V 標稱值 [15]。
- [ ] **電容 $I_{\text{RMS}}$ 溫升**：已模擬切換週期內通過 $C_{\text{fly}}$ 的 $I_{\text{RMS}}$，並透過多顆並聯把單顆溫升壓在規格書安全範圍內 [8]。
- [ ] **開機預充電機制**：已設計並驗證上電預充電流程，確保正式切換前 $V_{C\text{fly}} \approx \frac{V_{\text{bus}}}{N-1}$，防止上電過壓 [2][3][7]。
- [ ] **均壓與延遲匹配**：確認各級互補驅動器的通道間延遲差（Skew），並於高動態／AC 負載加入閉迴路主動均壓微調 [2][3]。
- [ ] **iTHD 輕載過關對策**：確認已納入過零軟換向、$C_X$ 無功前饋補償、自適應死區補償、DCM 校正與母線 $2f_{\text{line}}$ 陷波濾波器 [1][4][12][13]。

---

### 6.2 已核實的實際權威來源清單（Verified References）

1. **Texas Instruments — PMP41166**：*3.6-kW, 3-Level Flying Cap Totem-Pole Bridgeless PFC Reference Design for M-CRPS Server Power Supplies*（採用 LMG3522R030 GaN、C2000 即時 MCU、Baby Boost 保持電容優化架構、AMC1306/TMCS1133 高精度電表採樣，目標 M-CRPS 高效低 iTHD 伺服器電源）。
2. **Texas Instruments — TIDA-010957**：*15kW to 30kW Bidirectional, Three-Phase Plus Neutral Flying Capacitor Based on GaN Reference Design*（以 650 V GaN FET 運行於最高 900 V DC 母線之三電平飛跨電容設計，峰值效率達 98.9%，含 C2000 TMS320F28P55x 預充電與均壓控制）。
3. **Texas Instruments — SDAA195**（2026 年 1 月）：*Design Consideration of 3-Level Flying Capacitor Converters for Three-Phase AC/DC Applications*（三電平飛跨電容開關狀態分析、$C_{\text{fly}}$ 選型、預充電網路與閉迴路均壓設計指南）。
4. **Texas Instruments — TIDM-02008 & TIDA-01604**：*3-kW Bidirectional Interleaved CCM Totem-Pole Bridgeless PFC* ＆ *6.6-kW SiC Totem-Pole PFC Reference Design*（自適應死區控制、C2000 CMPSS 過零點數位鎖定與輕載 iTHD 改善實務）。
5. **Texas Instruments — SLYT807**（Analog Design Journal, Q1 2021）：Jeff Falin & Alvaro Aguilar, *Maximize power density with three-level buck-switching chargers*（詳述 3-Level Buck 開關耐壓減半、電感倍頻與電感縮小的量化原理）。
6. **Texas Instruments — SLVA398 / SLVA398A**：*Design for a Discrete Charge Pump*（離散式飛跨電容選型、ESR 與紋波計算基礎）。
7. **Analog Devices — LTC7821 技術文件與設計筆記**：*Hybrid Step-Down Synchronous Controller*（https://www.analog.com/en/products/ltc7821.html）與 *Hybrid Converter Simplifies 48 V/54 V Step-Down Conversion in Data Centers and Telecom Systems*（48 V 轉 12 V 混合架構、3 倍電感有效頻率與開機預平衡 Pre-balancing 說明）。
8. **Analog Devices (Linear Technology) — DN571 (LTC7820) & AN3**：*170W Voltage Doubler in 23mm × 16.5mm Package*（12 V 轉 24 V 高功率開關電容達 98.8% 效率、多顆 1210 X7R 10 µF 並聯實例）及 Jim Williams 經典筆記 *AN3: Applications for a Switched-Capacitor Instrumentation Building Block*。
9. **M. D. Seeman & S. R. Sanders (2008)**：*"Analysis and Optimization of Switched-Capacitor DC–DC Converters,"* *IEEE Transactions on Power Electronics*, Vol. 23, No. 2, pp. 841–851. DOI: https://doi.org/10.1109/TPEL.2007.915182（開關電容 SSL / FSL 等效輸出阻抗最佳化經典論文）。
10. **Z. Liao, Y. Lei & R. C. N. Pilawa-Podgurski (2019)**：*"Analysis and Design of a High Power Density Flying-Capacitor Multilevel Boost Converter for High Step-up Conversion,"* *IEEE Transactions on Power Electronics*, Vol. 34, No. 5, pp. 4087–4099. DOI: https://doi.org/10.1109/TPEL.2018.2858184（$N$-Level FCML 電感伏秒積 $\hat{\Lambda} \propto \frac{1}{(N-1)^2}$ 與被動元件體積縮放理論）。
11. **T. A. Meynard & H. Foch (1992)**：*"Multi-level conversion: high voltage choppers and voltage-source inverters,"* *23rd Annual IEEE Power Electronics Specialists Conference (PESC '92)*, Vol. 1, pp. 397–403. DOI: https://doi.org/10.1109/PESC.1992.254717（飛跨電容多電平拓撲開山奠基論文）。
12. **Infineon Technologies**：*5.6 kW M-CRPS 3-Level Flying Capacitor (3LFC) Reference Design*（185 mm M-CRPS、170 W/in³、>98% 系統峰值效率 / >99% 3LFC PFC 效率、CoolSiC™ + CoolMOS™ PFC、~350 kHz CoolGaN™ LLC + SR、12 ms Active Buffer Hold-up、PSoC™ Control C3 PPCA）暨 *CoolGaN™ / CoolSiC™ Multilevel & Totem-Pole PFC Application Notes*（TCM / CrM 輕載死區延長達成 ZVS 及高密度伺服器電源架構說明）。
13. **onsemi**：*NCP1680 / NCP1681 CrM & Multi-Mode Totem-Pole PFC Application Notes*（整合式 THD Enhancer 過零導通補償與輕載軟跳週期控制）。
14. **Monolithic Power Systems (MPS)**：*Multilevel Converters* 技術指南與閘極驅動器內建 Charge Pump（如 MPQ6530）`C_fly` 選型原則。
15. **Murata Manufacturing（村田製作所）**：*Murata SimSurfing* MLCC DC Bias 直流偏壓與動態 SPICE 選型模擬工具。
16. **Open Compute Project (OCP)**：*CRPS / M-CRPS Server Power Supply Specifications*（10% / 20% / 50% / 100% 負載下之 PF、iTHD 與 80+ Platinum / Titanium 效率規範）。
