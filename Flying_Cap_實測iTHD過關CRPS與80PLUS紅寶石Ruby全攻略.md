# Flying Cap 伺服器電源進階實戰：為什麼實測 iTHD 難過 CRPS？邁向 80 PLUS 紅寶石（Ruby）逐步分解全攻略

本文件直接補強「**SPICE 理想模擬（0.39%）到真實實驗室認證機台（Chroma / Yokogawa WT5000）之間的最後一哩路**」，完整拆解：
1. **盤點尚未覆蓋的 6 大實機量產缺口**（模擬與實測為何差這麼多？）。
2. **為什麼實機 iTHD 極難 PASS OCP CRPS / M-CRPS 規範？** 六大實驗室卡關真兇與韌體／硬體除錯配方。
3. **邁向最新頂規 `80 PLUS Ruby（紅寶石認證）`** 的全系統損耗帳本（精算到每一瓦）與 **Step 1 → Step 6 跨級協同設計分解路線圖**。

* **配套量化分析圖表**：[chart6_ruby_loss_budget_and_bench_ithd.png](./charts_keynote/chart6_ruby_loss_budget_and_bench_ithd.png)
* **配套損耗與邊界模型腳本**：[generate_ruby_and_bench_chart.py](./charts_keynote/generate_ruby_and_bench_chart.py) ｜ [ruby_and_bench_model.json](./charts_keynote/ruby_and_bench_model.json)

---

## 一、誠實工程盤點：目前我們「還有什麼還沒做／模擬尚未覆蓋」？

先前 `ngspice-47` 模擬證明了 3-Level Flying Cap 在純淨正弦電源與理想採樣下可將 20% 輕載 iTHD 從 `11.80%` 壓到 `0.39%`。但若要真正推向 **EVT / DVT 量產上板與安規／效率認證**，以下 **6 項真實物理非理想效應** 是純電路原理模擬尚未涵蓋、必須在硬體與韌體補齊的工作：

1. **真實電網背景電壓失真（Flat-Topped Grid $THD_v \approx 1.5\%\text{–}3.0\%$）與測試源內阻耦合**：
   * 理想模擬採用純正弦 $V_{\text{ac}}$；但工廠電網或鄰近整流負載會把正弦波峰削平（含 $3\text{rd}/5\text{th}$ 背景電壓諧波）。無橋圖騰柱 PFC 對低頻壓差極度敏感，**僅 $1.5\%$ 的背景電壓諧波就足以誘發 $3\%\text{–}5\%$ 的額外電流 iTHD**。
2. **「5%–10% 極輕載效率 vs. iTHD」的打嗝死結（Burst Mode Dilemma）**：
   * 先前模擬僅跑在 20% 連續導通；實機在 **5%–10% 極輕載（尤其 240 VAC / 277 VAC 高壓輸入）** 時，若為了衝效率讓 PFC 進入傳統低頻間歇打嗝（Burst Mode），輸入電流呈斷續包絡，**iTHD 會瞬間飆到 `15%–30%` 直接 FAIL M-CRPS**。
3. **電流感測器與 ADC 採樣鏈的非理想誤差（Hall / CT / Shunt 的零偏、相位延遲與開關振鈴混疊）**：
   * 實機 Hall Sensor（如 TMCS1133）存在 $1\text{–}3\,\mu\text{s}$ 群延遲、溫漂 Offset，且 GaN 高 $dv/dt$ 切換會在三角波中點耦合共模尖峰；一旦進入輕載 DCM，中點採樣值不再等於真實週期平均電流。
4. **粉末鐵芯電感 $L(i)$ 在大電流下的非線性軟飽和（50%–100% 重載 `< 3.5%` 卡關主因）**：
   * 伺服器高密度 PFC 普遍採用 High-Flux / Sendust / Kool M$\mu$ 類金屬粉芯，在滿載波峰電流下感值常衰減 $35\%\text{–}50\%$，導致工頻波峰與過零點的電流環增益相差一倍，產生「波峰尖頂 H3 諧波」。
5. **多級差模 EMI 濾波器（2-Stage DM $L_{\text{DM}}\text{–}C_X$）的 LC 諧振放大**：
   * 實機兩級 $L_{\text{DM}}\text{–}C_X$ 常在 $4\text{–}15\text{ kHz}$ 形成高 $Q$ 值諧振峰，若無阻尼，會把電流環微幅雜訊放大成 H15–H39 高次諧波，使總 iTHD 莫名墊高 $1.5\%\text{–}3\%$。
6. **從 AC 插座到 12V / 54V 金手指的「整機損耗帳本」與後級 LLC + SR + 主動緩衝聯調**：
   * 單靠前級 3-Level Flying Cap PFC 無法拿到 **80 PLUS Ruby**；必須連同 EMI、Hold-up 主動緩衝、高頻 GaN 矩陣平面變壓器 LLC、副邊同步整流 SR、ORing MOSFET 與輔助源待機功耗一起配平。

---

## 二、為什麼實測 iTHD 這麼難 PASS CRPS / M-CRPS 規範？六大真兇與逐步解法

### 2.1 OCP M-CRPS Base Specification 實測硬門檻（230 / 240 VAC）

| 負載區間 | OCP M-CRPS 電流 iTHD 上限 | OCP M-CRPS 功率因數 PF 下限 | 實機最容易 FAIL 的典型原因 |
| :--- | :---: | :---: | :--- |
| **`< 5%` 極輕載** | $\le 20.0\%$ | — | $C_X$ 電容無功電流完全淹沒有功基波 |
| **`5% – 10%` 輕載** | **$\le 8.5\%$** | $> 0.92$（@10%） | **最難關卡 ①**：PFC 開 Burst 打嗝衝效率、DCM 採樣失準、$C_X$ 超前相移 |
| **`10% – 20%` 輕載** | **$< 7.5\%$** | $> 0.96$（@20%） | 過零 $C_{\text{oss}}$ 殘壓尖峰、雙相交錯切相（Phase Shedding）邊界抖動 |
| **`20% – 50%` 中載** | **$< 5.0\%$** | $> 0.98$（@50%） | 固定死區補償在過零小電流區「過補」、3L $V_{C\text{fly}}$ 偶次拍頻 |
| **`50% – 100%` 重載** | **$< 3.5\%$** | $> 0.99$（@100%） | **最難關卡 ②**：粉芯電感 $L(i)$ 飽和削頂、$2f$ 母線漣波回灌、背景 $THD_v$ |

### 2.2 實驗室實測 iTHD 六步攻堅SOP（對症下藥）

1. **解開 5%–10% 輕載「打嗝死結」—— 前後級脫鉤調變（Decoupled Light-Load Modulation）**：
   * **錯誤做法**：讓前級 PFC 進入工頻間歇 Burst Mode（電流斷續必爆 iTHD）。
   * **正確做法**：利用中間 400 V 大電解電容當防火牆——**後級 LLC 允許進入低損耗跳週期（Hybrid Burst / PFM）省輕載損耗，但前級 3-Level PFC 必須維持「單相連續切換（關閉第二相 Phase Shedding + 連續 TCM 或高頻同步 PFM > 25 kHz）」**，搭配虛擬 $C_X$ 前饋，即可同時保住 `< 6%` 低 iTHD 與 `> 90%` 輕載效率！
2. **抵抗實驗室／電網背景削頂（$THD_v$ 免疫架構）**：
   * **電流基準 $i_{\text{ref}}(t)$** 必須由 **SPLL 鎖相環產生的純淨基波 $\sin(\theta_{\text{SPLL}})$** 乘上等效電導 $G_{\text{eq}}$ 生成（絕不可直接拿削頂的實測 $v_{\text{ac}}$ 波形當電流命令模板！）。
   * **佔空比前饋 $d_{\text{ff}}(t)$** 則必須採用 **實測瞬時電壓 $1 - |v_{\text{ac}}(t)|/V_{\text{bus}}$**，即時抵銷電網背景諧波反電動勢；再於電流環並聯 **3f / 5f / 7f / 9f 多諧振 PR（Proportional-Resonant）控制器**，即使外部電網有 $2\%$ 削頂，輸入電流依然維持純正弦。
3. **非線性 $C_{\text{oss}}(V)$ 二段式查表死區補償（取代固定常數補償）**：
   * 在工頻過零附近（$|i_L| < I_{\text{ZVS,crit}}$），電感電流不足以在死區內抽乾 GaN/SiC 的非線性 $Q_{\text{oss}}$，固定死區伏秒補償會變成「過補償」反而製造過零凸起。
   * 韌體應建立 **依瞬時電流絕對值 $|i_L|$ 查表的分段曲線**：大電流區採恆定死區時間補償；小電流過零區改依 $\Delta d(|i_L|) \propto Q_{\text{oss}} / |i_L|$ 平滑衰減，並在過零 $\pm 2.5^\circ$ 執行極性軟斜坡交接（Soft Polarity Handover）。
4. **採樣鏈路自動歸零（Auto-Zero）與 DCM 幾何電流重建**：
   * 每次工頻過零無脈衝窄窗（約 $150\,\mu\text{s}$）即時更新電流感測器 DC Offset，根除 `H2` 偶次諧波與直流偏磁。
   * 改用 $\Sigma\Delta$ 隔離調變器（如 AMC1306 + C2000 SDFM `Sinc3` 視窗平均整數個開關週期，$f_{\text{eff}} = 2 f_{\text{sw}}$），並於輕載 DCM 區套用導通／續流時間幾何公式重建真實週期平均電流。
5. **重載 50%–100% 衝破 `< 3.5%` —— 電感飽和增益排程（$L(i)$ Gain Scheduling）**：
   * 將粉芯電感實測 $L(i)$ 曲線寫入 MCU 16 點 LUT，隨瞬時電流動態調整比例增益 $K_p(i) = K_{p0} \cdot \frac{L(i)}{L_0}$，確保工頻波峰（高電流低感值）與過零（低電流高感值）擁有完全一致的電流環頻寬與相位裕度。
6. **抑制 H15–H40 高次諧波 —— EMI 差模主動阻尼（Active Damping）**：
   * 在第二級 $C_{X2}$ 並聯小容值高損耗串聯 $R_d\text{–}C_d$ 阻尼支路，或於數位控制器回授電網側電容電壓高頻分量注入虛擬阻尼電阻，抹平 $5\text{–}12\text{ kHz}$ LC 諧振峰。

---

## 三、邁向 `80 PLUS Ruby（紅寶石認證）`：官方門檻與 3.5% 總損耗帳本

### 3.1 80 PLUS Ruby vs. 80 PLUS Titanium 官方效率與 PF 門檻對比（230V / 277V / 480V 伺服器冗餘電源）

CLEAResult 針對 AI 與高密度資料中心推出的 **80 PLUS Ruby（紅寶石）** 是目前全球最嚴苛的伺服器電源認證，比鈦金級（Titanium）多出兩道生死關卡：**① 新增 5% 極輕載 $\ge 90.0\%$ 硬門檻**、**② 50% 峰值效率拉高至 $\ge 96.5\%$**（相當於整機允許總損耗從 $4.0\%$ 壓縮到 $3.5\%$，一口氣再砍 $12.5\%$ 發熱量！）：

| 負載點 | 5.6 kW 對應輸出功率 | 80 PLUS Titanium（舊頂規） | **80 PLUS Ruby（紅寶石新頂規）** | Ruby 最低 PF 要求 | 搭配 M-CRPS iTHD 要求 |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **5% 負載** | `280 W` | *未強制規範* | **$\ge \mathbf{90.0\%}$（總損耗 $\le 31.1\text{ W}$）** | $\ge 0.90$ | $\le 8.5\%$ |
| **10% 負載** | `560 W` | $\ge 90.0\%$ | **$\ge \mathbf{91.0\%}$（總損耗 $\le 55.4\text{ W}$）** | $\ge 0.90$ *(M-CRPS >0.92)* | $\le 8.5\%$ |
| **20% 負載** | `1,120 W` | $\ge 94.0\%$ | **$\ge \mathbf{95.0\%}$（總損耗 $\le 58.9\text{ W}$）** | **$\ge 0.96$** | $< 7.5\%$ |
| **50% 負載（峰值）** | `2,800 W` | $\ge 96.0\%$ | **$\ge \mathbf{96.5\%}$（總損耗 $\le 101.5\text{ W}$）** | **$\ge 0.96$** *(M-CRPS >0.98)* | $< 5.0\%$ |
| **100% 滿載** | `5,600 W` | $\ge 91.0\%$ | **$\ge \mathbf{92.0\%}$（總損耗 $\le 486.9\text{ W}$）** | **$\ge 0.96$** *(M-CRPS >0.99)* | $< 3.5\%$ |

### 3.2 5.6 kW 紅寶石級伺服器 PSU 逐級損耗預算帳本（50% 負載 = `2,800 W` 輸出，量產設計目標 `96.9%` 留 `+0.4%` 安全餘裕）

要穩拿 Ruby 認證，量產名義值必須設計在 **`96.8%–97.0%`**（即總損耗壓在 **`88.6 W` / `3.07%`** 以內），每一級一瓦都不能超支：

| 子系統層級 | 50% 負載允許損耗 (W) | 佔輸入功率損耗比 | 單級等效效率 | 達成該配額的必備硬體與控制技術 |
| :--- | :---: | :---: | :---: | :--- |
| **1. 輸入端 + EMI + 突波繼電器** | `6.2 W` | `0.22%` | `99.78%` | 靠 **3LFC 砍 75% 伏秒積** 縮減差模電感 DCR；奈米晶共模磁芯；雙並聯超低阻繼電器 |
| **2. 無橋 3-Level Flying Cap PFC** | `22.0 W` | `0.76%` | **`99.24%`** | 雙相交錯 3LFC；快臂低壓差低 $R_{\text{DS(on)}}$ GaN/SiC + 慢臂 $<8\text{ m}\Omega$ CoolMOS S7 |
| **3. 並聯式主動儲能緩衝（Hold-up）** | `1.1 W` | `0.04%` | `99.96%` | **關鍵秘訣**：並聯架構穩態不流過主功率電流，僅消耗微瓦級待命維持電流 |
| **4. 高頻 GaN 矩陣平面 LLC + SR** | `45.4 W` | `1.57%` | **`98.43%`** | 母線定壓鎖死 $f_{\text{sw}} = f_r$（零環流損）；CoolGaN + 矩陣平面變壓器直連超低阻 SR |
| **5. 輸出銅排 + 理想二極體 ORing** | `5.0 W` | `0.17%` | `99.83%` | 多顆超低阻 MOSFET 並聯 ORing；若採 **48V/54V 輸出** 比 12V 可再省近半銅損 |
| **6. 輔助源 + 雙 MCU + 散熱風扇** | `8.9 W` | `0.31%` | *(固定底噪)* | GaN QR 輔助源；5% 輕載時整機底噪壓至 `< 7 W`（關閉從相驅動 + 智慧溫控風扇） |
| **整機合計（AC 輸入 `2,888.6 W`）** | **`88.6 W`** | **`3.07%`** | **`96.93%`（PASS）** | **高於 80 PLUS Ruby `96.5%` 門檻達 `+0.43%`（省下 `12.9 W` 量產公差裕度）** |

---

## 四、一步一步分解：達到「80 PLUS 紅寶石 + M-CRPS iTHD」的六大協同配方

單靠更換一顆好晶片或只做 Flying Cap PFC 絕對到不了紅寶石；必須按照以下 **6 個步驟全鏈路一起配合**：

### Step 1｜架構選型與電壓平台決策（先搶物理紅利）
* **輸入／母線**：鎖定高壓線 `200–277 VAC`（AI 機櫃主流）轉 `400 V`（或 `800 V` HVDC 架構），免除低壓 90 VAC 大電流雙倍導通損包袱。
* **輸出電壓**：若系統規範允許（如 OCP ORv3 / 新世代 AI Server），優先選 **48 V / 54 V 輸出**（5.6 kW 僅 `104 A`），相比傳統 **12 V 輸出**（高達 `467 A`）可直接省去二次側與金手指超過 `15–25 W` 的 $I^2R$ 損耗。

### Step 2｜前級：雙相交錯「3-Level Flying Cap 無橋圖騰柱 PFC」（效率 > 99.2% + 救 EMI）
* **為什麼非用 3-Level Flying Cap 不可？**
  1. 單管耐壓減半至 `200 V`，可選用低耐壓等級、超低 $R_{\text{DS(on)}}$ 與超低 $E_{\text{oss}}$ 的寬能隙元件，切換損耗較 2-Level 650 V 管銳減 $50\%$ 以上。
  2. 電感等效頻率倍增（$2\times f_{\text{sw}}$）、最大伏秒積降至 **1/4（-75%）**，不僅讓 PFC 電感鐵損與銅損雙降，更把前級 EMI 濾波器的差模電感 DCR 與 $C_X$ 容值一起砍下來——**同時貢獻了效率與輕載 PF/iTHD**！
* **器件混搭黃金組合**：快臂（$S_1\text{–}S_4$）用 **CoolGaN™ / TI LMG3522**（零 $Q_{\text{rr}}$，消除過零突波）；工頻慢臂用超低阻抗 **600 V CoolMOS™ S7（或低阻 SiC）**；飛跨電容用多顆 C0G / 高壓低損 X7R MLCC（或薄膜電容）並聯並強制開機預充電。

### Step 3｜中樞王牌：並聯式「主動儲能緩衝器（Active Hold-up Buffer / Baby Boost）」
* **為什麼沒有它就很難過 Ruby 96.5%？**
  * 伺服器規範要求滿載斷電維持 **12 ms – 20 ms Hold-up Time**。傳統做法靠大電解電容從 `400 V` 掉到 `280 V`，逼迫後級 LLC 為了涵蓋 `280–420 V` 寬輸入範圍而把激磁電感 $L_m$ 做得很小（$L_n = L_m/L_r \approx 3\text{–}4$），導致平常 `400 V` 正常供電時 **LLC 原邊激磁環流損耗全天候白白燒掉 `15–25 W`（掉 0.6%–0.9% 效率）**！
  * **協同解法**（英飛凌 5.6 kW 3LFC 與 TI PMP41166 共同採用）：把儲能電容改放到**並聯主動升壓緩衝支路**。平時 AC 正常時緩衝器休眠不串聯在主路徑（損耗 `< 1 W`），讓主母線死死鎖在 `400 V ± 1%`；後級 LLC 因此能把 $L_m$ 拉大到 $L_n \ge 8\text{–}12$、永遠緊貼 **最佳諧振點 $f_{\text{sw}} = f_r$（DCX 準定頻模式）** 運行，一口氣拿回 **+0.7% 峰值效率** 並縮小 40% 電容體積！

### Step 4｜後級：高頻 GaN 矩陣平面變壓器 LLC + 貼焊式同步整流 SR（效率 > 98.4%）
* 原邊採用 **CoolGaN™ 半橋／全橋／三相交錯 LLC**（`250–350 kHz`），實現全負載 ZVS 零電壓導通。
* 變壓器採用 **矩陣式分立磁芯＋多層厚銅平面 PCB 繞組（Matrix Planar Transformer）**，將大電流拆成 2～4 組並聯磁路；每組二次側繞組出口**零引線直接貼焊超低 $R_{\text{DS(on)}}$ 同步整流 MOSFET（如 25 V–80 V OptiMOS™）與輸出 MLCC**，徹底消滅高頻趨膚效應與鄰近效應交流銅損。
* SR 控制採用 **漏源電壓 $V_{\text{DS}}$ 精準預測自適應關斷**，避免體二極體導通死區過長（每多 `15 ns` 體二極體導通在大電流下就會吃掉 `0.2%–0.3%` 效率！）。

### Step 5｜破局 5% 極輕載 90% 效率：全機「靜態底噪瘦身 + 前後級分治調變」
* 在 `5%` 負載（5.6 kW 僅 `280 W`）要達 `90.0%`，**整機全部損耗加總不能超過 `31.1 W`**！必須三管齊下：
  1. **Phase & Gate-Drive Shedding（切相與切驅動）**：負載 `< 25%` 時，PFC 切為單相並**斷開從相隔離驅動 IC 電源**；`< 12%` 時，關閉並聯多顆 SR MOSFET 中的一半閘極脈衝（直接砍半閘極驅動損 $P_{\text{gate}} = N \cdot Q_g V_{\text{drive}} f_{\text{sw}}$）。
  2. **前後級脫鉤控制**：後級 LLC 在 `5%–10%` 載進入高效混合間歇模式（Hybrid Burst），而前級 3LFC PFC 保持**單相連續 TCM／精準 DCM 重建＋虛擬 $C_X$ 前饋**——**後級負責救 90% 效率、前級負責守住 `< 8.5%` M-CRPS iTHD**。
  3. **輔助源與風扇極致節能**：待機偏壓源改用 GaN QR Flyback（輕載效率 `> 86%`），並依內部熱點溫度將散熱風扇壓在最低維持轉速（`< 1.5–2.0 W`）。

### Step 6｜高速數位雙核韌體與出廠 ATE 自動校準（量產一致性保障）
* 控制器選用具備平行硬體控制加速器的數位平台（如 **Infineon PSoC™ Control C3 + PPCA** 或 **TI C2000 F28P55x / F28P65x + CLA + HRPWM**）。
* 在產線 ATE 自動測試站寫入三項單機校準參數至 Flash：
  1. 實機 EMI $C_X$ 等效容值（校準 `5%/10%/20%` 輕載 $\cos\phi_1$ 超前角至 `< 0.5°`）；
  2. 電流感測器零偏與高低側隔離驅動傳播延遲差（消除偶次諧波 `H2/H4` 與 $V_{C\text{fly}}$ 穩態偏差）；
  3. 電感 $L(i)$ 兩點斜率係數（確保 `100%` 滿載 `iTHD < 2.0%`，穩過 `< 3.5%` 紅線）。

---

## 五、實驗室上板實測除錯速查卡（當 Chroma / WT5000 測不過時怎麼查？）

| 實測卡關現象 | 第一時間該看哪個頻譜／波形？ | 90% 命中的優先調整項 |
| :--- | :--- | :--- |
| **10%–20% 載 PF 只有 `0.93`，但電流看起來很圓** | 檢查 `cos φ₁`（基波相角）是否超前電壓 `> 15°`，而 `iTHD` 其實 `< 6%` | **不是諧波問題，是 $C_X$ 超前無功！** 縮減實體 $C_X$ 容值並加大數位「虛擬 $C_X$ 正交前饋補償量」 |
| **5%–10% 載效率過了 90%，但 iTHD 飆到 `14%`** | 示波器拉長到 `100 ms/div` 看 $I_{\text{ac}}$ 是否出現間歇斷續包絡 | **前級 PFC 誤進低頻 Burst 打嗝！** 鎖住前級 PFC 單相連續切換，只讓後級 LLC 進 Burst |
| **20%–50% 載過零點有明顯小台階／凸起（H3/H5 高）** | 放大過零 $\pm 1\text{ ms}$ 看 $I_L$ 包絡與 $V_{\text{SW}}$ 翻轉延遲 | 小電流無法完成 $C_{\text{oss}}$ ZVS，**固定死區補償過頭了**；將死區前饋在 $|i_L| < 1.5\text{ A}$ 區改為隨電流線性遞減 |
| **3-Level 特有：`H2` / `H4` 偶次諧波超標（`> 1.5%`）** | 同時量正負半週峰值與飛跨電容電壓 $V_{C\text{fly}}(t)$ | ① $V_{C\text{fly}}$ 偏離 $V_{\text{bus}}/2$（調高主動均壓環增益 $K_b$ 並校準 Skew）；② 電流 Hall 零點 Offset 未做過零 Auto-Zero |
| **100% 滿載波峰變尖（尖頂波，`H3 > 3.0%`）** | 對比波峰與 $30^\circ$ 相位處的開關漣波幅度 $\Delta I_L$ | $\Delta I_L$ 在波峰暴增代表**粉芯電感軟飽和**；啟用韌體 $K_p(i) \propto L(i)$ 增益排程＋檢查電壓環 `100/120 Hz` Notch 深度 |
| **全負載都有毛刺，`H19–H35` 高頻諧波異常凸起** | 頻譜儀看 `3 kHz – 15 kHz` 是否有固定頻率隆起 | **兩級差模 EMI $L_{\text{DM}}\text{–}C_X$ 發生 LC 諧振**；在 $C_{X2}$ 加 $R_d\text{–}C_d$ 阻尼支路或調降電流環 `> 5 kHz` 開迴路增益 |

---

## 六、權威參考依據（Verified Real Sources）
1. **CLEAResult / 80 PLUS Official Specification (2025)** — *80 PLUS® Ruby Certification Technical Requirements for Data Center & Redundant Server PSUs* (`5%=90%, 10%=91%, 20%=95%, 50%=96.5%, 100%=92%`, `PF ≥ 0.96` @ 20%/50%/100% load).
2. **Open Compute Project (OCP)** — *Modular Hardware System – Common Redundant Power Supply (M-CRPS) Base Specification*, Section 5.1.1 *Power Factor and iTHD* (`5–10% ≤ 8.5%`, `10–20% < 7.5%`, `20–50% < 5.0%`, `50–100% < 3.5%`).
3. **Infineon Technologies (2025–2026)** — *5.6 kW High-Density M-CRPS Server PSU Reference Design & AI Data Center Power Roadmap (80 PLUS Titanium / Ruby)*: 3-Level Flying Capacitor (3LFC) Bridgeless Totem-Pole PFC (`CoolSiC™` + `CoolMOS™`, `>99%` PFC eff.) + Parallel Active Hold-up Energy Buffer (`12 ms`) + `CoolGaN™` High-Frequency Matrix LLC + `PSoC™ Control C3` PPCA.
4. **Texas Instruments** — *PMP41166 (3.6 kW M-CRPS 3-Level Flying Cap Totem-Pole PFC + Baby Boost)* & *TIDM-02008 / TIDA-01604 (Zero-Crossing Soft-Start, Adaptive Dead-Time, SPLL & Current Loop Compensation on C2000™ F28004x / F28P55x / F28P65x)*.
5. **Delta Electronics / Compuware / Lite-On (2025)** — Commercial `5.5 kW+` AI Server Redundant PSUs achieving **80 PLUS Ruby** (`>96.5%–97.5%` peak efficiency).
