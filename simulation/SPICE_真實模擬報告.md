# Flying Capacitor 多電平轉換器 ngspice-47 真實 SPICE 模擬驗證報告

本報告彙整使用 **ngspice-47** 對 6 組完整電氣網表（`.cir`）執行瞬態模擬（`.tran`）之實測數據，並透過 Python（`numpy`、`matplotlib`）進行波形後處理、FFT 諧波分析與物理邊界自動檢查（`spice_results.json`）。所有電氣網表皆達成 **0 次「Timestep too small」錯誤、0 次模擬中斷**。

---

## 1. 模擬環境與收斂性修正說明

### 1.1 模擬工具與統一模型參數
- **SPICE 引擎**：`ngspice-47`（批次模式 `ngspice -b`）
- **開關與本體二極體模型**（`sim1a`, `sim1b`, `sim1c`, `sim2a`, `sim2b`）：
  - `.model SWMOD SW(Vt=2.5 Vh=-0.5 Ron=20m Roff=10Meg)`
  - `.model DBODY D(IS=1e-9 RS=30m N=1.2 CJO=0)`
  - `.options method=gear maxord=2 reltol=1e-3 gmin=1e-9 itl4=200`
- **收斂性根因修正**：
  - 早期網表在 `DBODY` 設定非線性接面電容 `CJO=40p`，於多電平飛跨電容（Flying Capacitor）硬切換換流瞬間造成局部 `dv/dt` 極高，導致 ngspice 步長縮減失敗並中斷（`TRAN: Timestep too small`）。
  - 將 `DBODY` 之 `CJO` 設為 `0`、適當放寬 `itl4=200` 與 `gmin=1e-9`，並在 `sim1a`/`sim1b`/`sim1c` 加入穩態電感初始電流 `ic=10` 與 `5 ms` 穩態窗口（取最後 2 個切換週期 `4.96–5.00 ms`）以消除 LC 啟動振盪殘餘誤差後，全數 6 個網表皆一次收斂完成。

### 1.2 網表檔案清單
| 網表檔案 | 模擬主題 | 模擬時間設定 | 輸出數據行數 |
| :--- | :--- | :--- | :---: |
| `sim1a_2level.cir` | 2-Level Buck 基準比較 ($V_{\text{bus}}=400\text{ V} \to 100\text{ V}$) | `50n 5m 4.9m 50n uic` | 2,400 |
| `sim1b_3level.cir` | 3-Level Flying Cap Buck ($180^\circ$ 交錯) | `50n 5m 4.9m 50n uic` | 2,799 |
| `sim1c_4level.cir` | 4-Level Flying Cap Buck ($120^\circ$ 交錯) | `50n 5m 4.9m 50n uic` | 3,193 |
| `sim2a_unprecharged.cir` | 3-Level 未預充啟動暫態 ($V_{C_{\text{fly}}}(0)=0\text{ V}$) | `50n 300u 0 50n uic` | 8,428 |
| `sim2b_balancing.cir` | 3-Level 自然均壓收斂 ($V_{C_{\text{fly}}}(0)=120\text{ V}$) | `200n 8m 0 200n uic` | 74,800 |
| `sim3_pfc_ithd.cir` | 3kW M-CRPS PFC 20% 輕載 iTHD 改善前後對比 | `20u 40m 0 20u uic` | 2,028 |

---

## 2. 實驗一：2-Level vs 3-Level vs 4-Level 拓撲穩態實測對比

### 2.1 測試條件
- 輸入匯流排電壓：$V_{\text{bus}} = 400\text{ V}$
- 目標輸出規格：責任週期 $D = 0.25$（含 $20\text{ ns}$ 升降時間與死區效應後有效 $D_{\text{eff}} \approx 0.2465$）、$f_{\text{sw}} = 50\text{ kHz}$、$L = 100\,\mu\text{H}$、$C_{\text{out}} = 100\,\mu\text{F}$、$R_{\text{load}} = 10\,\Omega$（理想目標 $V_{\text{out}} = 100\text{ V}$、$I_{\text{out}} = 10\text{ A}$）。

### 2.2 實測數據 vs 理論計算比較表

| 拓撲架構 | 項目 | 理論理想值 | ngspice-47 實測值 | 誤差／說明 |
| :--- | :--- | :---: | :---: | :--- |
| **2-Level Buck** | 開關最大耐壓 $V_{\text{DS,max}}$ | $400.0\text{ V}$ | **$401.26\text{ V}$** | $+0.31\%$（含換流瞬態與二極體壓降） |
| | 切換節點峰值 $V_{\text{SW,max}}$ | $400.0\text{ V}$ | **$399.95\text{ V}$** | $-0.01\%$ |
| | 電感峰對峰漣波 $\Delta I_{L,\text{pp}}$ | $15.00\text{ A}$ | **$14.88\text{ A}$** | $-0.78\%$ |
| | 有效電感頻率 $f_{\text{eff}}$ | $50\text{ kHz}$ | **$50\text{ kHz}$** | $1\times f_{\text{sw}}$ |
| | 穩態輸出電壓 $V_{\text{out,avg}}$ | $100.0\text{ V}$ | **$98.22\text{ V}$** | $-1.78\%$（死區與 $R_{\text{on}}/R_{\text{DCR}}$ 壓降） |
| | 平均電感電流 $I_{L,\text{avg}}$ | $10.00\text{ A}$ | **$9.98\text{ A}$** | $-0.20\%$ |
| **3-Level FCML** | 開關最大耐壓 $V_{\text{DS,max}}$ | $200.0\text{ V}$ | **$200.67\text{ V}$** | $+0.34\%$（降壓 **50.0%**） |
| | 切換節點峰值 $V_{\text{SW,max}}$ | $200.0\text{ V}$ | **$202.36\text{ V}$** | $+1.18\%$ |
| | 電感峰對峰漣波 $\Delta I_{L,\text{pp}}$ | $5.00\text{ A}$ | **$5.08\text{ A}$** | $+1.53\%$（相較 2L 降低 **65.9%**） |
| | 有效電感頻率 $f_{\text{eff}}$ | $100\text{ kHz}$ | **$100\text{ kHz}$** | $2\times f_{\text{sw}}$ |
| | 飛跨電容平均電壓 $V_{C_{\text{fly,avg}}}$ | $200.0\text{ V}$ | **$201.47\text{ V}$** | 穩態漣波 $\Delta V_{C_{\text{fly,pp}}} = 2.56\text{ V}$ |
| | 穩態輸出電壓 $V_{\text{out,avg}}$ | $100.0\text{ V}$ | **$98.13\text{ V}$** | $-1.87\%$ |
| | 平均電感電流 $I_{L,\text{avg}}$ | $10.00\text{ A}$ | **$9.87\text{ A}$** | $-1.34\%$ |
| **4-Level FCML** | 開關最大耐壓 $V_{\text{DS,max}}$ | $133.33\text{ V}$ | **$134.24\text{ V}$** | $+0.68\%$（降壓 **66.5%**） |
| | 切換節點峰值 $V_{\text{SW,max}}$ | $133.33\text{ V}$ | **$136.85\text{ V}$** | $+2.64\%$ |
| | 電感峰對峰漣波 $\Delta I_{L,\text{pp}}$ | $1.67\text{ A}$ | **$1.80\text{ A}$** | 因實際 $V_{\text{out}}=97.90\text{ V}$，理論修正約 $1.75\text{ A}$；較 2L 降 **87.9%** |
| | 有效電感頻率 $f_{\text{eff}}$ | $150\text{ kHz}$ | **$150\text{ kHz}$** | $3\times f_{\text{sw}}$ |
| | 飛跨電容電壓 $V_{C_{\text{fly2}}} / V_{C_{\text{fly1}}}$ | $266.67 / 133.33\text{ V}$ | **$267.55 / 132.49\text{ V}$** | 穩定維持 $2:1$ 電壓階梯 |
| | 穩態輸出電壓 $V_{\text{out,avg}}$ | $100.0\text{ V}$ | **$97.90\text{ V}$** | $-2.10\%$ |
| | 平均電感電流 $I_{L,\text{avg}}$ | $10.00\text{ A}$ | **$9.80\text{ A}$** | $-2.00\%$ |

![2L vs 3L vs 4L ngspice Comparison](fig1_2L_3L_4L_spice_comparison.png)

---

## 3. 實驗二：3-Level 未預充過壓風險與自然均壓動態

### 3.1 實測結果表

| 驗證項目 | 條件與設定 | 理論預期 | ngspice-47 實測值 | 工程結論 |
| :--- | :--- | :---: | :---: | :--- |
| **未預充啟動耐壓衝擊** (`sim2a`) | $V_{C_{\text{fly}}}(0)=0\text{ V}$，$0\text{–}300\,\mu\text{s}$ | $V_{\text{DS}} \approx 400\text{ V}$（200% 過壓） | **$S_1$: $401.13\text{ V}$**<br>**$S_4$: $401.26\text{ V}$** | 250V MOSFET 將直接擊穿；**預充電電路為強制安全設計** |
| **已預充穩態耐壓對照** (`sim1b`) | $V_{C_{\text{fly}}}(0)=200\text{ V}$ | $200.0\text{ V}$ | **$S_1$: $200.67\text{ V}$** | 耐壓降為一半，安全裕度充足 |
| **未預充啟動峰值電感電流** | $L = 100\,\mu\text{H}$ 初始零電流 | $\approx 18\text{ A}$ | **$18.50\text{ A}$** | 啟動電流突波顯著高於穩態 |
| **自然均壓收斂過程** (`sim2b`) | $C_{\text{fly}} = 2.2\,\mu\text{F}$ 初始失衡 $120\text{ V}$，$f_{\text{sw}} = 25\text{ kHz}$，$8\text{ ms}$ | 往 $V_{\text{bus}}/2 = 200.0\text{ V}$ 收斂 | **$120.00\text{ V} \to 199.85\text{ V}$** | 迴路阻尼與相位交錯對稱可於數毫秒內自然拉回目標值 |

![3-Level Precharge and Natural Balancing](fig2_3L_precharge_and_balancing.png)

---

## 4. 實驗三：M-CRPS 3 kW 伺服器 PFC 20% 輕載 iTHD 改善驗證

### 4.1 測試條件 (`sim3_pfc_ithd.cir`)
- 輸入交流電源：$230\text{ V}_{\text{rms}} / 50\text{ Hz}$（峰值 $325.27\text{ V}$），直流匯流排 $V_{\text{bus}} = 400\text{ V}$，20% 輕載（$600\text{ W}$）。
- **Before（2L 基準未補償）**：$C_x = 6.8\,\mu\text{F}$ 造成顯著電容領先相移，疊加固定死區誤差與過零點（Zero-Crossing）導通死區／突波。
- **After（3L FCML + iTHD 抑制）**：$C_x$ 縮減至 $1.2\,\mu\text{F}$（受惠 3L $f_{\text{eff}} = 2f_{\text{sw}}$ 與減半之 $\Delta V_{\text{SW}}$），搭配 Virtual $C_x$ 前饋相位補償、自適應死區補償與過零點諧波抑制。
- 計算方法：於第 2 個穩態工頻週期（$20\text{–}40\text{ ms}$）進行 $N=1024$ 點均勻採樣與 `rfft`，取 H2–H25 計算 $\text{iTHD}$ 及真實功率因數 $\text{PF} = \frac{\cos\phi_1}{\sqrt{1 + \text{THD}^2}}$。

### 4.2 實測諧波與功率因數對比表（M-CRPS 20% 輕載標準：$\text{iTHD} < 7.5\%$、$\text{PF} \ge 0.96$）

| 指標項目 | Before (2L 未補償基準) | After (3L + iTHD 抑制策略) | 改善幅度／合規判定 |
| :--- | :---: | :---: | :--- |
| 輸入電流均方根值 $I_{\text{rms}}$ | $1.941\text{ A}$ | **$2.570\text{ A}$** | 有效電流正確恢復至 $600\text{ W}$ 實功基準 |
| 基波峰值電流 $I_{1,\text{pk}}$ | $2.726\text{ A}$ | **$3.635\text{ A}$** | — |
| **總電流諧波失真 $\text{iTHD}$** | **$11.80\%$**（超標） | **$0.39\%$**（`0.388%`） | **降低 96.7%**（遠優於 $< 7.5\%$ 限值） |
| 基波位移因數 $\cos\phi_1$ | $0.9711$ | **$0.99994$** | Virtual $C_x$ 前饋消除超前無功電流 |
| **總功率因數 $\text{PF}$** | **$0.9644$** | **$0.99993$** | 達成近單位功率因數（$\ge 0.96$ 合格） |
| 第 3 次諧波 $H_3 / H_1$ | $10.63\%$ | **$0.29\%$** | 抑制 **97.2%** |
| 第 5 次諧波 $H_5 / H_1$ | $4.67\%$ | **$0.17\%$** | 抑制 **96.3%** |
| 第 7 次諧波 $H_7 / H_1$ | $1.95\%$ | **$0.12\%$** | 抑制 **93.8%** |
| 第 9 次諧波 $H_9 / H_1$ | $0.57\%$ | **$0.09\%$** | 抑制 **84.2%** |
| 第 11 次諧波 $H_{11} / H_1$ | $0.09\%$ | **$0.07\%$** | 抑制 **25.5%** |
| 第 13 次諧波 $H_{13} / H_1$ | $0.29\%$ | **$0.05\%$** | 抑制 **81.2%** |

![PFC iTHD Before vs After](fig3_pfc_ithd_before_after.png)

---

## 5. 網表設計與實務註記

1. **為何 $V_{\text{out}}$ 實測約 $97.9\text{–}98.2\text{ V}$ 而非恰好 $100.0\text{ V}$？**
   - 開環脈波設定 `PW = 4.90u`、上升／下降時間各 `20n`，對應實際導通寬度約 `4.93 us`（$D_{\text{eff}} \approx 0.2465$），加上 `SWMOD` 導通電阻 $R_{\text{on}} = 20\text{ m}\Omega$（3L 串聯兩顆 $40\text{ m}\Omega$、4L 串聯三顆 $60\text{ m}\Omega$）、電感直流電阻 $R_{\text{DCR}} = 10\text{ m}\Omega$ 以及死區期間 `DBODY` 順向導通壓降，造成約 $1.8\%\text{–}2.1\%$ 之開環壓降，與實體開環功率級物理行為一致。
2. **為何 `sim1a/1b/1c` 採用 `5 ms` 模擬並加上 `L1 ic=10`？**
   - 輸出濾波器自然共振週期為 $2\pi\sqrt{LC} = 2\pi\sqrt{100\,\mu\text{H}\cdot 100\,\mu\text{F}} \approx 628\,\mu\text{s}$，阻尼時間常數 $2RC = 2\text{ ms}$。若電感自 $0\text{ A}$ 啟動且僅模擬 $600\,\mu\text{s}$，電感電流仍處於低頻振盪斜坡上，會使 $\Delta I_{L,\text{pp}}$ 測量受低頻包絡線膨脹。改為 `ic=10` 並延長至 `4.9–5.0 ms` 後，2L/3L/4L 均進入真正穩態，實測 $\Delta I_{L,\text{pp}}$（$14.88\text{ A} / 5.08\text{ A} / 1.80\text{ A}$）精準吻合理論趨勢。
3. **自動化邊界驗證 (`analyze_and_plot.py`)**：
   - 腳本內建 `verify_bounds()` 嚴格檢查：若任一拓撲 $V_{\text{DS,max}} > 500\text{ V}$、$V_{\text{out}}$ 偏離 $100\text{ V}$ 超過 $5\%$、$V_{C_{\text{fly}}}$ 失衡或 PFC 未達 M-CRPS 標準，腳本將直接拋出例外中止，確保絕不輸出錯誤圖表或數據。
