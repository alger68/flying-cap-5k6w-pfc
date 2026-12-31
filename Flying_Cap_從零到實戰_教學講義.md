# Flying Cap（飛跨電容）從零到實戰：電源工程師內部教育訓練講義

> **教材定位**：專為電源研發新人、系統工程師及跨部門團隊設計的「**Part 1 五堂課白話基礎實戰教材（第 1～5 課）**」。  
> **進階銜接（Part 2 紅寶石 & CRPS 實測過關篇，第 6～10 課）**：  
> * **Part 2 進階實戰教學講義（含 5 道 Step-by-step 手算例題＋10 題進階測驗）**：[Flying_Cap_Part2_進階實戰教學講義_紅寶石與CRPS過關.md](./Flying_Cap_Part2_進階實戰教學講義_紅寶石與CRPS過關.md)  
> * **Part 2 進階互動電子書＋3 座即時試算沙盒＋10 題計分測驗（單檔離線版）**：[Flying_Cap_Part2_進階互動教學教材_紅寶石與CRPS_獨立版.html](./Flying_Cap_Part2_進階互動教學教材_紅寶石與CRPS_獨立版.html)  
> * **5.6 kW 80 PLUS Ruby & M-CRPS 互動設計工作台（單檔離線版）**：[Flying_Cap_80PLUS紅寶石與CRPS完整方案_互動設計平台_獨立版.html](./Flying_Cap_80PLUS紅寶石與CRPS完整方案_互動設計平台_獨立版.html)  
>
> **Part 1 搭配資源**：  
> * 完整技術參考手冊：[Flying_Cap_伺服器與高壓電源完整詳解.md](./Flying_Cap_伺服器與高壓電源完整詳解.md)  
> * 真實電路模擬報告（`ngspice-47`）：[SPICE_真實模擬報告.md](./simulation/SPICE_真實模擬報告.md)  
> * 互動實驗室（單檔離線版）：[Flying_Cap_完整報告與真實SPICE模擬_獨立版.html](./Flying_Cap_完整報告與真實SPICE模擬_獨立版.html)  
> * Part 1 互動教學電子書＋隨堂測驗（單檔離線版）：[Flying_Cap_互動教學教材_獨立版.html](./Flying_Cap_互動教學教材_獨立版.html)  
> * 本地簡報投影片（12 頁大型峰會純白日式版）：[Flying_Cap_大型峰會級專業簡報_白底日式極簡.pptx](./Flying_Cap_大型峰會級專業簡報_白底日式極簡.pptx)  
> * 系統架構與狀態機 Mermaid 原始碼：[Figma_圖表Mermaid原始碼與連結紀錄.md](./Figma_圖表Mermaid原始碼與連結紀錄.md)

---

## 課程地圖（建議授課時長：90 分鐘）

| 堂次 | 主題 | 學習目標 | 搭配實作 |
| :--- | :--- | :--- | :--- |
| **第一課** | 零公式看懂 Flying Cap | 理解「浮動電容」物理直覺，徹底分清 $C_{\text{fly}}$ 與 $C_{\text{boot}}$ | 互動實驗室 Tab 1 |
| **第二課** | 3-Level 四態換流與自然均壓 | 讀懂 $S_1\text{–}S_4$ 導通路徑，手算 2L/3L/4L 耐壓與電感漣波 | `sim1a/1b/1c` + Fig 1 |
| **第三課** | 2L / 3L / N-L 選型與業界標竿 | 掌握 $1/(N-1)^2$ 縮放與邊際效益，剖析英飛凌 5.6 kW 與 TI/ADI 方案 | 互動實驗室 Tab 2 |
| **第四課** | 伺服器 M-CRPS PFC iTHD 攻防 | 搞懂 10%/20% 輕載失敗主因，手算虛擬 $C_X$ 補償與 6 大對策 | `sim3` + Fig 3 + Tab 3 |
| **第五課** | 上板避坑實戰與隨堂測驗 | 會算 MLCC DC Bias 與 $I_{\text{RMS}}$ 發熱，完成 10 題隨堂測驗 | `sim2a/2b` + Fig 2 + Tab 5 |

---

## 第一課：零公式看懂 Flying Cap（飛跨電容）

### 1.1 一句話核心概念
一般電源電容都有一隻腳焊在 `GND` 或 `V_bus` 上；**Flying Cap（$C_{\text{fly}}$）兩隻腳都不接地**，靠四面八方的開關快速切換，在電路高低電位之間「飛來飛去」，完成兩件事：
1. **搬運電荷（蓄水桶接力）**：在無電感電荷幫浦（Charge Pump / 2:1 SC）中，先把水桶接高壓裝滿，再搬到輸出端倒出，效率可達 98%～99%（例如 ADI LTC7820 [8]）。
2. **切分電壓階梯（把一層高樓拆成多階樓梯）**：在 3-Level / $N$-Level 多電平轉換器（FCML）中，在 $0\text{ V}$ 與 $V_{\text{bus}}$ 之間撐起一個穩定的中間踏板（$V_{\text{bus}}/2$），讓每顆開關只需扛一半耐壓，電感承受的電壓落差也大幅縮水 [1][2][5]。

### 1.2 新人第一關：千萬別把 $C_{\text{fly}}$ 和 $C_{\text{boot}}$ 搞混！
* **$C_{\text{boot}}$（自舉電容）**：長在「驅動晶片（Gate Driver）」旁邊，只負責送幾十毫安（mA）的小電流把上橋 MOSFET 打開，通常一顆 `0.1 µF / 25 V` 小電容就夠了。
* **$C_{\text{fly}}$（飛跨電容）**：直接串在「主功率開關路徑」裡，**主負載的安培級大電流（10 A～50 A）會直接灌進灌出**！必須嚴格計算直流偏壓（DC Bias）容值衰減、$I_{\text{RMS}}$ 溫升與開機預充電！

> **課堂提問**：如果把 3-Level 裡的 $C_{\text{fly}}$ 用一顆普通 `0.1 µF` 小電容取代會發生什麼事？  
> **答案**：第一個開關週期電容電壓就會被大電流瞬間沖爆或拉垮，失去 $V_{\text{bus}}/2$ 支撐平台，導致開關過壓炸管！

---

## 第二課：3-Level 四態換流、自然均壓與手算練習

### 2.1 記憶口訣：外管配外管、內管配內管，相移 180°
由上到下 4 顆串聯開關為 $S_1 \to S_2 \to V_{\text{SW}} \to S_3 \to S_4$，$C_{\text{fly}}$ 跨接於 $(S_1, S_2)$ 中點與 $(S_3, S_4)$ 中點之間：
* **互補對 A（外管對）**：$(S_1, S_4)$ 互補。
* **互補對 B（內管對）**：$(S_2, S_3)$ 互補，PWM 載波與外管對錯開 **180°（半個週期）**。

四種合法狀態一眼看懂：
1. **State 1（$S_1, S_2$ ON）**：$V_{\text{SW}} = V_{\text{bus}}$，$C_{\text{fly}}$ 旁路不動。
2. **State 2（$S_1, S_3$ ON）**：電流由 $V_{\text{bus}} \to S_1 \to C_{\text{fly}} \to S_3 \to L$，**$C_{\text{fly}}$ 充電**，$V_{\text{SW}} = V_{\text{bus}} - V_{C\text{fly}} = \frac{V_{\text{bus}}}{2}$。
3. **State 3（$S_2, S_4$ ON）**：電流由 $\text{GND} \to S_4 \to C_{\text{fly}} \to S_2 \to L$，**$C_{\text{fly}}$ 放電**，$V_{\text{SW}} = V_{C\text{fly}} = \frac{V_{\text{bus}}}{2}$。
4. **State 4（$S_3, S_4$ ON）**：$V_{\text{SW}} = 0\text{ V}$，電感低阻續流，$C_{\text{fly}}$ 旁路不動。

### 2.2 為什麼會「自然均壓」？
只要 $V_{C\text{fly}}$ 不小心掉到低於 $V_{\text{bus}}/2$：
* 充電期（State 2）的 $V_{\text{SW}} = V_{\text{bus}} - V_{C\text{fly}}$ 會變大 → 電感電流爬得更快 → **充進去的電荷變多**；
* 放電期（State 3）的 $V_{\text{SW}} = V_{C\text{fly}}$ 會變小 → 放掉的電荷變少；
* 結果 $V_{C\text{fly}}$ 自動被推回 $V_{\text{bus}}/2$！在真實 `ngspice-47` 模擬（`sim2b_balancing.cir`）中，即使起始嚴重失衡在 **`120.00 V`**，系統也在 **8 ms 內自然收斂至 `199.85 V`**！

### 2.3 【實戰手算例題 1】2L vs. 3L vs. 4L 電感漣波與耐壓計算
**題目條件**：$V_{\text{bus}} = 400\text{ V}$、佔空比 $D = 0.25$（輸出目標 $100\text{ V}$）、單管開關頻率 $f_{\text{sw}} = 50\text{ kHz}$（$T_{\text{sw}} = 20\,\mu\text{s}$）、電感 $L = 100\,\mu\text{H}$。求 2L、3L、4L 的單管耐壓 $V_{\text{DS}}$ 與電感峰對峰漣波 $\Delta I_{L,\text{pp}}$。

**通用公式**（令 $M = N - 1$，$m = \lfloor M \cdot D \rfloor$，$d_{\text{sub}} = M \cdot D - m$）：
$$V_{\text{DS}} = \frac{V_{\text{bus}}}{M}, \qquad \Delta I_{L,\text{pp}} = \frac{V_{\text{bus}} \cdot T_{\text{sw}}}{M^2 \cdot L} \cdot d_{\text{sub}}(1 - d_{\text{sub}})$$

**逐步驗算與真實 `ngspice-47` 實測核對**：
1. **2-Level（$M = 1$）**：
   * $V_{\text{DS}} = 400 / 1 = \mathbf{400\text{ V}}$（SPICE 實測：**`401.26 V`**）
   * $d_{\text{sub}} = 1 \times 0.25 - 0 = 0.25$
   * $\Delta I_{L,\text{pp}} = \frac{400 \times 20\times 10^{-6}}{1^2 \times 100\times 10^{-6}} \times 0.25 \times 0.75 = 80 \times 0.1875 = \mathbf{15.00\text{ A}}$（SPICE 實測：**`14.88 A`**）
2. **3-Level（$M = 2$）**：
   * $V_{\text{DS}} = 400 / 2 = \mathbf{200\text{ V}}$（SPICE 實測：**`200.67 V`**）
   * $d_{\text{sub}} = 2 \times 0.25 - 0 = 0.50$（恰好落在 3L 最差波峰點）
   * $\Delta I_{L,\text{pp}} = \frac{80}{2^2} \times 0.50 \times 0.50 = 20 \times 0.25 = \mathbf{5.00\text{ A}}$（SPICE 實測：**`5.08 A`**）
3. **4-Level（$M = 3$）**：
   * $V_{\text{DS}} = 400 / 3 = \mathbf{133.3\text{ V}}$（SPICE 實測：**`134.24 V`**）
   * $d_{\text{sub}} = 3 \times 0.25 - 0 = 0.75$
   * $\Delta I_{L,\text{pp}} = \frac{80}{3^2} \times 0.75 \times 0.25 = 8.89 \times 0.1875 = \mathbf{1.67\text{ A}}$（SPICE 實測：**`1.80 A`**）

![2L/3L/4L 真實 SPICE 實測對照](./simulation/fig1_2L_3L_4L_spice_comparison.png)

> **【架構橋樑：DC-DC Buck vs. AC-DC 圖騰柱 PFC 的「慢速臂」】**  
> 本課的 4 顆串聯開關（$S_1\text{–}S_4$ ＋ 1 顆 $C_{\text{fly}}$）是 **DC-DC 降壓半橋**，因為直流輸入沒有極性翻轉，所以**沒有慢速臂**。  
> 但若應用於 **AC-DC 伺服器圖騰柱 PFC（3LFC Totem-Pole PFC）**，交流電每半週翻轉正負極性，必須在 `AC-N` 側再並接一組 **50/60 Hz 工頻慢速臂（$S_5 / S_6$）** 提供回流路徑並鉗住共模電壓——因此單相 3LFC PFC 實際上是 **「4 顆高頻快臂（承受 $V_{\text{bus}}/2 = 200\text{ V}$）＋ 2 顆工頻慢速臂（承受全額 $V_{\text{bus}} = 400\text{ V}$）＝ 共 6 顆開關」**。因慢速臂僅切 50/60 Hz（幾乎零切換損耗），首選超低 $R_{\text{DS(on)}}$ 的 600 V 矽基 Super-Junction MOSFET（如 CoolMOS S7 `8.5 mΩ`），在 5.6 kW 50% 載下導通損僅 `1.27 W`！

#### 【實戰手算例題 1B】工頻慢速臂（$S_5 / S_6$）耐壓選型與 5.6 kW 導通損耗手算
**題目**：5.6 kW 3LFC 圖騰柱 PFC（$V_{\text{bus}} = 400\text{ V}$、`230 VAC / 50 Hz`），慢速臂採 600 V CoolMOS S7（$R_{25} = 8.5\text{ m}\Omega$，上下臂各 2 顆並聯）。求：(1) 慢速臂耐壓 Rating；(2) 50% 載（$P_{\text{in}} = 2885.5\text{ W}$、最壞角 $T_j = 82.5^\circ\text{C}$、量產係數 `1.24`）總導通損耗。
1. **耐壓 Rating（不隨 $N$ 縮放）**：關斷慢速管跨接 `+V_bus` 與 `GND` 承受全額 `400 V`，取 `1.5×` 裕度 → 恆選 **600 V / 650 V**。
2. **輸入有效電流**：$I_{\text{ac,rms}} = \frac{2885.5}{230 \times 1.0} = \mathbf{12.55\text{ A}}$（100% 滿載為 `25.34 A`）。
3. **高溫並聯導通電阻**：$R_{\text{sl,wc}} = \frac{8.5\text{ m}\Omega}{2} \times \left(\frac{82.5+273.15}{298.15}\right)^{2.4} \times 1.24 \approx \mathbf{8.05\text{ m}\Omega}$。
4. **總導通損耗**：正負半週 $S_6 / S_5$ 輪流導通（任一時刻恰一組導通，合計全週期 $I_{\text{ac}}^2$）：
   $$P_{\text{cond,slow}} = I_{\text{ac,rms}}^2 \cdot R_{\text{sl,wc}} = 12.55^2 \times 8.05\text{ m}\Omega = \mathbf{1.27\text{ W}}$$
   （與損耗帳本 `loss_budget_5k6w.py` 的 `1.267 W` 完全吻合；且過零軟換向切換損耗 `< 0.01 W`，故矽基 CoolMOS S7 CP 值遠勝 GaN/SiC）。

#### 【實戰手算例題 1C】5.6 kW 3-Level 圖騰柱 PFC 電感 6 步驟完整設計（Kool Mµ 60µ）
**規格目標**：雙相交錯 3LFC PFC（$P_{\text{in,max}} = 5828\text{ W}$、$V_{\text{ac}} = 230\text{ VAC}$、$V_{\text{bus}} = 400\text{ V}$、$f_{\text{sw}} = 70\text{ kHz} \Rightarrow f_{\text{eff}} = 140\text{ kHz}$），滿載單相漣波控制在 `25%–30%` $I_{\text{pk}}$。
1. **單相滿載峰值電流**：$I_{\text{ac,rms}} = \frac{5828}{230} = 25.34\text{ A} \Rightarrow I_{\text{pk,ph}} = \frac{\sqrt{2}\times 25.34}{2} = \mathbf{17.92\text{ A}}$。
2. **3-Level 最小實效感值**（3L 最大伏秒積為 2L 的 $1/4$，發生於 $D = 0.25 / 0.75$）：
   $$\Delta I_{L,\text{max}} = \frac{V_{\text{bus}}}{16 \cdot f_{\text{sw}} \cdot L_{\text{eff}}} \le 30\% \times 17.92 = 5.38\text{ A} \implies L_{\text{eff,min}} = \frac{400}{16 \times 70\text{ kHz} \times 5.38} = \mathbf{66.4\ \mu\text{H}}$$
3. **預留粉芯軟飽和裕度求零偏壓感值 $L_0$**：Kool Mµ 60µ 滿載衰減約 `42%` → $L_0 \approx \frac{66.4}{0.58} \approx \mathbf{120\ \mu\text{H}}$。
4. **選磁芯與算匝數 $N$**：選 `Magnetics 0077083A7`（60µ, $A_L = 83.1\text{ nH/T}^2$, $A_e = 1.99\text{ cm}^2$, $l_e = 10.74\text{ cm}$）：
   $$N = \sqrt{\frac{120\ \mu\text{H}}{83.1\text{ nH}}} = \mathbf{38\text{ 匝}} \quad (\text{實得 } L_0 = 120.0\ \mu\text{H})$$
5. **直流偏壓 $H_{\text{pk}}$ 與軟飽和驗算**：
   $$H_{\text{pk}} = \frac{0.4\pi \cdot N \cdot I_{\text{pk,ph}}}{l_e} = \frac{1.2566 \times 38 \times 17.92}{10.74} = \mathbf{79.7\text{ Oe}}$$
   查 60µ 偏壓曲線（$H_{50} = 102.4\text{ Oe}$）導磁率剩 `57.7%`（衰減 `-42.3%`）→ $L(17.9\text{ A}) = 120.0 \times 0.577 = \mathbf{69.3\ \mu\text{H}} > 66.4\ \mu\text{H}$ **PASS**！回代最大漣波 $\Delta I_{L,\text{max}} = \mathbf{5.15\text{ A}_{\text{pp}}\ (28.7\%)}$。
6. **高頻交變磁通密度 $B_{\text{ac}}$ 驗算**：
   $$B_{\text{ac}} = \frac{L_{\text{eff}} \cdot (\Delta I_L / 2)}{N \cdot A_e} = \frac{69.3\ \mu\text{H} \times 2.575\text{ A}}{38 \times 1.99\times 10^{-4}\text{ m}^2} = \mathbf{23.6\text{ mT}}$$
   （低鐵損、不飽和；`-42.3%` 感值衰減交由 Part 2 第九課 16 點 $L(i)$ 增益排程在韌體端補償）。

---

## 第三課：2L / 3L / N-Level 選型思維與業界標竿拆解

### 3.1 為什麼不是 $N$ 越大越好？（邊際效益與快／慢速臂 MOS 耐壓 CP 值評比）
* **2L → 3L**：多 1 顆 $C_{\text{fly}}$ 與 2 顆管，就把全範圍最大伏秒積從 `100%` 砍到 **`25%`**（直接省 75%！），同時讓 800 V/900 V 系統直接落入成熟的 **650 V GaN / SiC** 耐壓區。
* **3L → 4L → 5L**：最大伏秒積從 `25% → 11.1% → 6.25%`（進步幅度快速變小），但浮動隔離驅動路數暴增為 $2N - 3$ 路（3L=3 路、4L=5 路、5L=7 路），且多階電容體積、串聯開關寄生阻感與單點故障保護難度陡增。
* **關鍵選型鐵律（快臂會隨 $N$ 降壓、慢速臂絕對不會）**：在 400 V 圖騰柱 PFC 中，只有**高頻快臂**耐壓隨 $V_{\text{bus}}/(N-1)$ 縮放；**工頻慢速臂永遠承受全額 400 V 母線電壓**（必須維持 600/650 V 等級），不會隨 $N$ 變低（800 V 母線下則需 1200 V SiC 或改用 3L 慢速臂）。

| 拓撲階層 | 快臂 MOS 耐壓選型（應力） | 慢速臂 MOS 耐壓（恆定） | 單相開關數（快+慢） | 隔離驅動總路數 | $C_{\text{fly}}$ 數 | 最大伏秒積 | 相對 BOM 成本指數＊ | 最高 CP 值適用場景 |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **2-Level** | 650 V GaN / SiC（400 V） | 600/650 V Si SJ（400 V） | 4（2+2） | 3（1+2） | 0 顆 | 100% | **1.0×** | **< 3 kW 中小功率 CP 值最高**（結構最簡） |
| **★ 3-Level** | **300–400 V CoolSiC G2 / GaN**（200 V） | 600/650 V Si SJ（400 V） | 6（4+2） | 5（3+2） | 1 顆 | **25%（−75%）** | **1.2×** | **5.6 kW 80 PLUS Ruby ＆ 高密度伺服器 CP 值最高！** |
| **4-Level** | 200 V GaN / Si（133 V） | 600/650 V Si SJ（400 V） | 8（6+2） | 7（5+2） | 2 顆 | 11.1% | 1.5× | **800 V 高壓母線**才具優勢；400 V 下驅動成本反超 |
| **5-Level** | 150 V Si / GaN（100 V） | 600/650 V Si SJ（400 V） | 10（8+2） | 9（7+2） | 3 顆 | 6.25% | 1.9× | 邊際效益遞減，保護與佈局代價過高 |

> ＊相對 BOM 成本指數為綜合功率管、隔離驅動、$C_{\text{fly}}$ 陣列與磁件縮小後的工程估算值。

### 3.2 四大真實量產／參考設計案例對照（必背業界基準）

| 廠商與方案代號 | 功率 / 電壓級別 | 採用拓撲 | 關鍵工程亮點 |
| :--- | :--- | :--- | :--- |
| **Infineon 5.6 kW M-CRPS 3LFC** | 5.6 kW / 400 V AI 伺服器 | **3-Level Flying Cap Totem-Pole PFC** + CoolGaN LLC | 185 mm 機身達 **170 W/in³**；整機 **>98%** / PFC **>99%**；CoolSiC+CoolMOS PFC、350 kHz CoolGaN LLC、**12 ms 主動能量緩衝**、**PSoC™ Control C3 PPCA** |
| **TI PMP41166** | 3.6 kW / 400 V M-CRPS | **3-Level Flying Cap Totem-Pole PFC** | LMG3522R030 GaN、C2000 MCU、Baby Boost 減小 Bulk 電容、AMC1306/TMCS1133 精密感測 |
| **TI TIDA-010957 / SDAA195** | 15–30 kW / 900 V 三相 | **3-Level GaN Flying Cap 雙向轉換器** | 650 V GaN 安全運行於 900 V 母線，效率達 **98.9%**，等效 125 kHz |
| **ADI LTC7821** | 48 V → 12 V 資料中心 IBC | **Hybrid Buck（SC + Buck）** | 電感等效 **3× 頻率**、體積縮半、內建開機預平衡 Pre-balancing |

---

## 第四課：伺服器 M-CRPS PFC iTHD 實戰與手算練習

### 4.1 為什麼 10%～20% 輕載 iTHD 最難過關？
OCP M-CRPS 要求 20% 載 **iTHD < 7.5%～8%、PF ≥ 0.96**；10% 載 **iTHD < 10%、PF ≥ 0.92**。
原因很直覺：
$$\text{iTHD} = \frac{\sqrt{I_2^2 + I_3^2 + I_4^2 + \dots}}{I_1}, \qquad \text{PF} = \frac{\cos\phi_1}{\sqrt{1 + \text{iTHD}^2}}$$
輕載時分母 $I_1$ 縮水為滿載的 $1/5 \sim 1/10$，但 **EMI X 電容抽取的超前無功電流** 與 **死區時間固定伏秒誤差** 卻幾乎不會變小，比例瞬間被放大 5～10 倍！

### 4.2 【實戰手算例題 2】算出 EMI X 電容超前無功電流與虛擬補償量
**題目條件**：一台 3 kW 伺服器 PFC 運行於 `230 VAC / 50 Hz`（$V_{\text{pk}} = 325.27\text{ V}$）、**20% 輕載（600 W）**。若 2L 設計需要 $C_X = 6.8\,\mu\text{F}$，改用 3L Flying Cap 後因差模雜訊降低，只需 $C_X = 1.2\,\mu\text{F}$。試算兩者的 $C_X$ 峰值無功電流佔比，以及數位控制應減去多少虛擬補償量。

**解答**：
1. 600 W 對應之理想基波有功電流峰值：
   $$I_{1,\text{pk}} = \frac{2 P}{V_{\text{pk}}} = \frac{1200}{325.27} = \mathbf{3.689\text{ A}}$$
2. 2L 方案（$C_X = 6.8\,\mu\text{F}$）之超前無功電流峰值：
   $$I_{C_X,\text{2L}} = \omega C_X V_{\text{pk}} = 2\pi(50)(6.8\times 10^{-6})(325.27) = \mathbf{0.695\text{ A}} \quad (\text{高達基波的 } 18.8\%!)$$
3. 3L 方案（$C_X = 1.2\,\mu\text{F}$）之超前無功電流峰值：
   $$I_{C_X,\text{3L}} = 2\pi(50)(1.2\times 10^{-6})(325.27) = \mathbf{0.123\text{ A}} \quad (\text{直接砍掉 } 82\%!)$$
4. **虛擬 $C_X$ 前饋補償算式**（寫進 MCU 數位電流環）：
   $$I_{\text{ref,comp}}(t) = 3.689 \sin(\omega t) - \mathbf{0.123 \cos(\omega t)}$$
   在真實 `ngspice-47` 模擬（`sim3_pfc_ithd.cir`）中，結合 3L 減容、虛擬 $C_X$ 前饋、自適應死區、過零軟換向與 PR 諧振抑制後，20% 輕載 **iTHD 從 `11.80%` 驟降至 `0.39%`，PF 從 `0.9644` 提升至 `0.99993`**！

![20% 輕載 PFC iTHD 改善前後實測對照](./simulation/fig3_pfc_ithd_before_after.png)

---

## 第五課：上板避坑演練與開會常見 FAQ

### 5.1 【實戰手算例題 3】MLCC DC Bias 衰減與並聯溫升
**題目**：400 V 3-Level PFC 中 $V_{C\text{fly}} = 200\text{ V}$、總紋波電流 $I_{\text{RMS}} = 12\text{ A}$。若選用 4 顆標稱 `10 µF`、單顆 `ESR = 4 mΩ` 的 MLCC 並聯，但在 200 V DC Bias 下剩餘容值比只剩 `45%`（查 Murata SimSurfing），問實際總容值與單顆發熱功耗各是多少？
* **實效總容值**：$C_{\text{eff}} = 10\,\mu\text{F} \times 45\% \times 4 = \mathbf{18.0\,\mu\text{F}}$（不是標稱的 40 µF！）
* **單顆分流**：$I_{\text{each}} = 12 / 4 = 3.0\text{ A}$
* **單顆銅損**：$P_{\text{each}} = 3.0^2 \times 4\,\text{m}\Omega = \mathbf{0.036\text{ W}}$（安全分散熱點；若只用 1 顆硬扛，功耗會暴增 16 倍成 `0.576 W` 導致過熱老化！）

### 5.2 高壓開機為什麼絕對不能「沒預充就開波」？
如 `sim2a_unprecharged.cir` 真實模擬結果所示（下圖左）：當 $V_{C\text{fly}}(0) = 0\text{ V}$ 時，上電瞬間 `S1` 與 `S4` 會直接承受 **`401.1 V～401.3 V`**（原設計耐壓的 **200%**！）並引發 **`18.50 A`** 衝擊電流。因此 **TI SDAA195 / TIDA-010957** 與 **ADI LTC7821** 皆強調開機前必須先將 $C_{\text{fly}}$ 預充至 $V_{\text{bus}}/(N-1)$！

![3L 未預充過壓與自然均壓實測](./simulation/fig2_3L_precharge_and_balancing.png)

### 5.3 工程師開會 / 面試最常被問的 6 個 FAQ
1. **Q：3-Level 已經有自然均壓了，為什麼高功率 PFC 還是常加主動均壓迴路？**  
   A：自然均壓需要靠高頻迴路阻尼慢慢拉回，遇到工頻 50/60 Hz 動態電流變動、開關驅動延遲差（Driver Skew）或突加負載時，$V_{C\text{fly}}$ 會漂移並產生 H2/H4 偶次諧波與過壓風險，因此實務上會用 $\Delta d = K_b \cdot \text{sign}(i_L) \cdot (V_{\text{bus}}/2 - V_{C\text{fly}})$ 做閉迴路鎖定。
2. **Q：在示波器上看到 PFC 輸入電流在過零點出現尖峰（Spike），第一步查什麼？**  
   A：優先查**工頻慢速臂（見第二課快／慢速臂對照，600 V CoolMOS S7）**的極性換向時序（SPLL / 比較器延遲與 Blanking 死區，避免矽管體二極體 $Q_{rr}$ 硬換流）以及高頻快臂是否有在過零後執行多週期佔空比軟斜坡（Soft-Start Ramp）。
3. **Q：若頻譜儀顯示 2 次、4 次偶次諧波異常偏高，跟 3/5/7 次奇次諧波有何不同？**  
   A：3/5/7 奇次多半是「對稱失真」（死區時間、過零平頂、電感波峰飽和、2f 母線漣波）；**2/4 偶次則是「不對稱失真」**，頭號嫌犯是**電流感測器 Zero-Offset** 與 **Flying Cap 均壓偏移**！
4. **Q：為什麼 3-Level 能在 900 V 工業母線上用 650 V GaN？**  
   A：穩態下每顆管子只承受 $900 / 2 = 450\text{ V}$，留有 200 V 切換過沖餘裕；前提是必須有嚴格的開機預充電與過壓保護（如 TI TIDA-010957）。
5. **Q：48 V → 12 V 為什麼 ADI LTC7821 說體積可以縮半？**  
   A：結合開關電容分壓前端與同步 Buck，電感看到 3 倍等效頻率且伏秒積大降，大幅縮小最佔體積的功率電感。
6. **Q：自己想用本資料夾裡的 `.cir` 檔重跑模擬要怎麼做？**  
   A：打開終端機切到 `simulation/` 目錄，執行 `ngspice -b sim1b_3level.cir`（或直接用免費 LTspice 開啟微調 `.control`），再跑 `MPLCONFIGDIR=/tmp/matplotlib python3 analyze_and_plot.py` 即可重現全部實測圖表！

---

## 隨堂測驗（共 10 題，附完整詳解）

> 提示：你也可以直接打開離線互動電子書 [Flying_Cap_互動教學教材_獨立版.html](./Flying_Cap_互動教學教材_獨立版.html) 在線上點選作答並自動批改計分！

1. **Flying Cap（$C_{\text{fly}}$）與 Bootstrap Cap（$C_{\text{boot}}$）最核心的差異為何？**  
   A. $C_{\text{fly}}$ 一端接地，$C_{\text{boot}}$ 兩端浮動  
   B. $C_{\text{fly}}$ 位於主功率路徑承載安培級大電流，$C_{\text{boot}}$ 僅供毫安級上橋驅動  
   C. $C_{\text{fly}}$ 只需 0.1 µF 小電容，$C_{\text{boot}}$ 需要數十 µF  
   D. 兩者功能完全相同  

2. **在相同 $V_{\text{bus}}$ 與單管切換頻率 $f_{\text{sw}}$ 下，3-Level FCML 的最大電感伏秒積為傳統 2-Level 的幾分之幾？**  
   A. 1/2（50%）  
   B. 1/4（25%）  
   C. 1/8（12.5%）  
   D. 1/9（11.1%）  

3. **一個 4-Level（$N=4$）飛跨電容橋臂，每臂需要幾顆開關與幾顆飛跨電容？**  
   A. 4 顆開關、1 顆電容  
   B. 6 顆開關、2 顆電容  
   C. 8 顆開關、3 顆電容  
   D. 6 顆開關、3 顆電容  

4. **3-Level Flying Cap Buck 在哪一個佔空比 $D$ 時，理論電感電流漣波為零（Zero-Ripple Point）？**  
   A. $D = 0.25$  
   B. $D = 0.33$  
   C. $D = 0.50$  
   D. $D = 0.75$  

5. **3-Level 轉換器若未經預充電（$V_{C\text{fly}}(0) = 0\text{ V}$）就直接於 400 V 母線下發波啟動，開關最高會承受多少電壓？**  
   A. 100 V  
   B. 200 V  
   C. 約 400 V（達原額定應力 200%）  
   D. 0 V  

6. **在 400 V 伺服器 M-CRPS PFC 的 10%～20% 輕載下，何者最常造成輸入電流相位明顯超前電壓、拉低位移因數 $\cos\phi_1$？**  
   A. 輸出電解電容過大  
   B. 輸入端 EMI X 電容（$C_X$）抽取的超前無功電流未被補償  
   C. 電感感值過大  
   D. 散熱風扇耗電  

7. **若單相 3-Level PFC 的輸入電流頻譜出現明顯的 2 次、4 次「偶次諧波」且正負半週不對稱，應優先檢查下列哪兩項？**  
   A. 死區時間過長與電感飽和  
   B. 電流感測器零點偏移（Zero-Offset）與飛跨電容 $V_{C\text{fly}}$ 均壓失衡  
   C. EMI Y 電容與保險絲  
   D. 輔助電源切換頻率  

8. **英飛凌（Infineon）5.6 kW M-CRPS AI 伺服器參考設計（170 W/in³）前端 PFC 級採用何種架構與控制核心？**  
   A. 傳統 2-Level 橋式 PFC + 類比晶片  
   B. 3-Level Flying Capacitor 圖騰柱 PFC（CoolSiC+CoolMOS）+ PSoC™ Control C3（PPCA）  
   C. 7-Level FCML + 純電阻均壓  
   D. 無電感純電荷幫浦  

9. **針對高壓 MLCC 飛跨電容（X7R / X7T）選型，為何不能只看 0 V 標稱容值？**  
   A. 因為 X7R 在高直流偏壓（DC Bias）下有效容值可能衰減 50%～70%  
   B. 因為 MLCC 無法承受交流電流  
   C. 因為高頻下容值會變成無窮大  
   D. 因為 MLCC 沒有 ESR  

10. **為何多數 400 V M-CRPS 與 800 V 工業三相設計停留在 3-Level，而不是直接做 6-Level 或 7-Level？**  
    A. 因為 4-Level 以上無法減少電感漣波  
    B. 因為 2L→3L 已先拿走 75% 伏秒積縮減紅利，4L 以上邊際效益遞減，但浮動隔離驅動（$2N-3$ 路）、多階電容佔板與保護複雜度劇增  
    C. 因為 $N \ge 4$ 沒有零漣波點  
    D. 因為 GaN 無法用在 4-Level  

---

### 隨堂測驗解答與解析
1. **B**（$C_{\text{fly}}$ 位於主功率路徑承載大電流，$C_{\text{boot}}$ 僅供上橋驅動微弱電流。）
2. **B**（縮放率 $1/(N-1)^2 = 1/2^2 = 1/4$，一口氣砍掉 75%。）
3. **B**（開關數 $2(N-1) = 6$，電容數 $N-2 = 2$，穩態電壓分別為 $\frac{1}{3}V_{\text{bus}}$ 與 $\frac{2}{3}V_{\text{bus}}$。）
4. **C**（零漣波點為 $D = k/(N-1)$，3L 對應 $D = 0.50$。）
5. **C**（`sim2a_unprecharged.cir` 實測 S1=401.13 V、S4=401.26 V，證實未預充會承受全額母線過壓。）
6. **B**（$i_{C_X} = \omega C_X V_{\text{pk}} \cos(\omega t)$，解法為 3L 縮小實體 $C_X$ 並於數位環加入虛擬 $C_X$ 前饋補償。）
7. **B**（奇次諧波多源自對稱失真，偶次諧波源自不對稱零點偏移或 $C_{\text{fly}}$ 均壓失衡。）
8. **B**（英飛凌 5.6 kW M-CRPS 採 CoolSiC+CoolMOS 3LFC PFC、CoolGaN 350 kHz LLC、12 ms 主動緩衝與 PSoC Control C3 PPCA。）
9. **A**（務必使用 Murata SimSurfing 核對工作電壓下的真實剩餘容值，並透過並聯分攤 $I_{\text{RMS}}$ 功耗。）
10. **B**（3-Level 是在體積、效率、驅動複雜度與系統可靠度之間的工程最佳甜蜜點。）
