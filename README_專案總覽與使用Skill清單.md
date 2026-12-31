# Flying Cap（飛跨電容）多電平電源設計與 80 PLUS Ruby / M-CRPS iTHD 完整工程專案總覽

本專案整合 **理論推導、互動教學網頁、大型峰會級白底簡報 (`.pptx` + Canva)、Plugin API 精雕 Figma FigJam 工程白板、ngspice-47 真實電氣瞬態模擬**，以及 **5.6 kW AI 伺服器 M-CRPS 80 PLUS Ruby（紅寶石）+ OCP M-CRPS 實機 iTHD 完整量產工程方案（六級物理損耗帳本 + 5 檔非理想 SPICE 壓力測試 + ISO C11 數位控制核心 + 產線 ATE 三點校準規範）**，全面涵蓋 48 V Hybrid Buck（ADI LTC7821）、400 V M-CRPS 伺服器圖騰柱 PFC（Infineon 5.6 kW 3LFC / TI PMP41166）與 800 V～900 V 工業三相雙向轉換器（TI TIDA-010957）。

---

## 一、本地簡報與視覺架構交付總覽（已移除外部個人帳號連結）

| 交付類型 | 交付內容 | 本地檔案路徑 |
| :--- | :--- | :--- |
| **本地峰會簡報 (14 頁 `.pptx`)** | `Flying_Cap_大型峰會級專業簡報_白底日式極簡.pptx`（13.333×7.5 吋 Keynote 等級純白日式排版、極簡水平線條提表＋完整嵌入 6 張 300 DPI 圖表，含 5.6 kW Ruby 成績單） | [開啟 `.pptx` 檔案](./Flying_Cap_大型峰會級專業簡報_白底日式極簡.pptx) ｜ [14 頁講稿大綱](./Canva_簡報大綱與連結紀錄.md) |
| **工程架構圖與 Mermaid 原始碼** | 四大分區系統架構紀錄（1. 縱向半橋拓撲；2. 預充電閘門＋四態對稱雙軌＋自然均壓鏈；3. PFC iTHD 六大改善流水線；4. 實測圖表對照） | [Mermaid 原始碼與架構紀錄](./Figma_圖表Mermaid原始碼與連結紀錄.md) |

---

## 二、工作區完整檔案索引（`.md` / `.html` / `.pptx` / `.c` / `.py` / `.cir` / `.json` / `.png`）

### 2.1 根目錄主交付：專案總入口首頁、5.6 kW 80 PLUS Ruby & M-CRPS 量產總綱方案、進階實戰教材與互動平台
| 檔案名稱 | 格式 | 用途與說明 |
| :--- | :---: | :--- |
| [index.html](./index.html) | HTML | **全專案視覺化總入口首頁（Master Portal Page）**：100% 本地離線架構，一頁整合 4 大角色路線篩選、Part 1+2 共 10 堂課學習進度自動同步、`230/277 VAC × wc/typ × 5–100%` 紅寶石／CRPS 實測互動速查台、8 張 300 DPI 圖表點擊放大藝廊、全專案 42 項交付物即時搜尋總表與一鍵複製 CLI 驗證指令 |
| [Flying_Cap_80PLUS紅寶石與CRPS實測過關_完整工程方案.md](./Flying_Cap_80PLUS%E7%B4%85%E5%AF%B6%E7%9F%B3%E8%88%87CRPS%E5%AF%A6%E6%B8%AC%E9%81%8E%E9%97%9C_%E5%AE%8C%E6%95%B4%E5%B7%A5%E7%A8%8B%E6%96%B9%E6%A1%88.md) | Markdown | **總綱工程白皮書（Master Whitepaper）**：統整 `ruby_solution/` 三大切片——5.6 kW 六級可採購 BOM、230/277 VAC 最壞角/典型角損耗帳本、54 V vs. 12.2 V 損耗差、主動緩衝省損 `26.15 W`、5 檔非理想 `ngspice-47` 實證、ISO C11 控制架構、70 kHz ISR 預算、實驗室除錯矩陣與產線 ATE 三點校準 SOP |
| [Flying_Cap_80PLUS紅寶石與CRPS完整方案_互動設計平台_獨立版.html](./Flying_Cap_80PLUS%E7%B4%85%E5%AF%B6%E7%9F%B3%E8%88%87CRPS%E5%AE%8C%E6%95%B4%E6%96%B9%E6%A1%88_%E4%BA%92%E5%8B%95%E8%A8%AD%E8%A8%88%E5%B9%B3%E5%8F%B0_%E7%8D%A8%E7%AB%8B%E7%89%88.html) | HTML | **100% 離線獨立版 5 分頁工程互動設計平台**（零外部 CDN/URL、`node --check` 通過、SHA256 精確內嵌 `bench_fig1` / `bench_fig2` Base64 圖檔）：(1) 80 PLUS Ruby 損耗計算機、(2) 512-pt DFT 實機 iTHD 互動模擬器與 SPICE 圖集、(3) 可搜尋六級 BOM 與緩衝驗算器、(4) ISO C11 核心碼 / ISR 預算 / 256 角穩定度與遲滯模擬、(5) ATE 三點校準 CRC32 與實驗室症狀診斷器 |
| [Flying_Cap_Part2_進階實戰教學講義_紅寶石與CRPS過關.md](./Flying_Cap_Part2_%E9%80%B2%E9%9A%8E%E5%AF%A6%E6%88%B0%E6%95%99%E5%AD%B8%E8%AC%9B%E7%BE%A9_%E7%B4%85%E5%AF%B6%E7%9F%B3%E8%88%87CRPS%E9%81%8E%E9%97%9C.md) | Markdown | **Part 2 進階實戰教學講義（第 6～10 課，120 分鐘研發內訓課綱）**：銜接 Part 1 基礎篇，涵蓋白話物理導讀、公式推導、**5 道 Step-by-step 設計手算例題**（Middlebrook EMI 無損阻尼、12 ms 主動緩衝 `1120 µF` 與 `Ln=10`、350 kHz 矩陣 LLC 與 ZVS、二段式 `Coss` 過補 5.73 倍、產線 ATE 三點校準）、5 題互動平台 Lab 實作題與 **10 題進階認證測驗詳解** |
| [Flying_Cap_Part2_進階互動教學教材_紅寶石與CRPS_獨立版.html](./Flying_Cap_Part2_%E9%80%B2%E9%9A%8E%E4%BA%92%E5%8B%95%E6%95%99%E5%AD%B8%E6%95%99%E6%9D%90_%E7%B4%85%E5%AF%B6%E7%9F%B3%E8%88%87CRPS_%E7%8D%A8%E7%AB%8B%E7%89%88.html) | HTML | **100% 離線獨立版 Part 2 進階互動教學電子書＋試算沙盒＋計分測驗**（零外部 CDN/URL、`node --check` 通過、內嵌 3 張 300 DPI Base64 實測圖與點擊放大燈箱）：第 6～10 課進度追蹤、深淺色切換、**4 組即時互動工程試算器與動態 Canvas 曲線**、5 題摺疊手算詳解與 **10 題即時計分認證測驗** |

### 2.2 根目錄既有專題、簡報與教學文件
| 檔案名稱 | 格式 | 用途與說明 |
| :--- | :---: | :--- |
| `Flying_Cap_大型峰會級專業簡報_白底日式極簡.pptx` | PPTX | **大型技術峰會 Keynote 等級 14 頁純白日式極簡簡報**（零多欄卡片、大標題、極簡提表、5.6 kW Ruby 成績單與 6 張 300 DPI 圖表） |
| `Flying_Cap_實測iTHD過關CRPS與80PLUS紅寶石Ruby全攻略.md` | Markdown | **實機認證與紅寶石攻堅全攻略**（盤點模擬未涵蓋的 6 大實機非理想缺口、M-CRPS 全負載 iTHD 卡關除錯 SOP、80 PLUS Ruby `96.5%` 逐級損耗帳本與 6 步跨級協同設計路線圖，附 `chart6` 量化圖表） |
| `Flying_Cap_完整報告與真實SPICE模擬_獨立版.html` | HTML | **100% 離線獨立版互動報告**（零外部 CDN、Base64 內嵌基準 SPICE 實測圖、5 個互動模擬分頁） |
| `Flying_Cap_互動教學教材_獨立版.html` | HTML | **100% 離線互動教學電子書＋隨堂測驗**（五堂課進度追蹤、手算詳解、10 題即時計分測驗） |
| `FlyingCap_PFC_教學計畫書.html` | HTML | Flying Cap PFC 專題教學計畫書 |
| `flying_cap_interactive_lab.html` | HTML | 初始版互動教學實驗室（4 分頁 SVG/Canvas 互動工具） |
| `Flying_Cap_從零到實戰_教學講義.md` | Markdown | 五堂課內部教育訓練講義（90 分鐘課綱、三題手算練習、Infineon/TI/ADI 案例與 10 題測驗詳解） |
| `Flying_Cap_伺服器與高壓電源完整詳解.md` | Markdown | 完整技術詳解指南（物理直覺、2L/3L/N-L 推導、Infineon 5.6 kW / TI PMP41166 / TIDA-010957 案例、iTHD 改善與 16 項權威來源） |
| `Canva_簡報大綱與連結紀錄.md` | Markdown | 大型峰會版 14 頁簡報逐頁結構大綱與本地 `.pptx` 說明（已移除外部帳號連結） |
| `Figma_圖表Mermaid原始碼與連結紀錄.md` | Markdown | 四大分區工程白板架構說明與 Mermaid 備份原始碼（已移除外部帳號連結） |
| `README.md` | Markdown | **專案根目錄標準導覽入口（Master README）**：依角色推薦 4 條學習與研發閱讀路線、完整目錄樹、量化驗證總表與本地一鍵重現 CLI 指令 |
| `README_專案總覽與使用Skill清單.md` | Markdown | 本文件：專案完整檔案索引、線上連結、使用 Skill / MCP 清單與驗證數據速查 |

### 2.3 `ruby_solution/` 5.6 kW 80 PLUS Ruby + M-CRPS 完整量產驗證套件（三切片全數通過獨立審查）
| 目錄 / 檔案 | 格式 | 用途與說明 |
| :--- | :---: | :--- |
| `ruby_solution/01_硬體架構_磁性元件與關鍵BOM損耗帳本.md` | Markdown | 六級系統架構、元件級物理損耗方程式、可採購 BOM、Kool Mµ 粉芯磁件、主動 Hold-up 緩衝與 54 V vs. 12.2 V 比較 |
| `ruby_solution/loss_budget_5k6w.py` / `loss_budget_5k6w.json` | Python / JSON | 無寫死效率之元件級物理模型與定點功率流求解器（**111/111 assertions PASS**，涵蓋 `230/277 VAC` × `wc/typ` × `5–100%`） |
| `ruby_solution/02_非理想實機環境SPICE壓力測試報告.md` | Markdown | 5 檔全負載非理想 `ngspice-47` 壓力測試報告（削頂電網 `THDv=2.01%`、兩級 EMI `11.7 kHz` 諧振、5% 打嗝脫鉤與 100% `-42.3%` 粉芯飽和） |
| `ruby_solution/spice_bench/bench1`～`bench5*.cir` (+ `.dat`) | SPICE | 5 組真實非線性瞬態網表（`bench1` 20% 削頂+EMI、`bench2` 5% Burst vs. 脫鉤、`bench3` 100% 粉芯飽和、`bench4` 10%、`bench5` 50%，全數 0 收斂錯誤） |
| `ruby_solution/spice_bench/analyze_bench_spice.py` / `bench_spice_results.json` | Python / JSON | 穩態 `[20, 40) ms` 1024-pt `rfft`（`H2..H40`）分析、物理邊界斷言與 300-DPI 日式極簡繪圖腳本 |
| `ruby_solution/spice_bench/bench_fig1_lightload_and_flatgrid.png` / `bench_fig2_full_load_saturation_and_5pt_curve.png` | PNG (300 DPI) | 兩張經視覺審查零重疊之實機壓力測試圖表（已同步 SHA256 精確 Base64 內嵌至獨立版互動 HTML） |
| `ruby_solution/03_數位控制韌體演算法與產線ATE校準規範.md` | Markdown | 八大數位演算法推導、70 kHz ISR 週期預算、Chroma/WT5000 實驗室除錯手冊與產線 ATE 三點校準 SOP |
| `ruby_solution/pfc_ruby_control_core.c` | ISO C11 (FP32) | 量產參考控制核心（`clang -Wall -Wextra -Werror -DPFC_CORE_SELFTEST` **195/195 PASS**，20 角落閉迴路全過關） |
| `ruby_solution/verify_control_math.py` | Python | 256 角落離散穩定度（`PM ≥ 49.63°`）、2f 陷波（`-108.2 dB`）、遲滯防抖與 C/Python/BOM 逐位元一致驗證（**49/49 PASS**） |

### 2.4 `charts_keynote/` 與 `simulation/` 既有簡報圖表與基準 SPICE 目錄
| 目錄 / 檔案 | 格式 | 用途與說明 |
| :--- | :---: | :--- |
| `charts_keynote/generate_keynote_charts.py` / `generate_ruby_and_bench_chart.py` | Python | 產出 6 張 300 DPI 白底日式峰會級圖表（`chart1`～`chart6`，其中 `chart1`～`chart5` 同步嵌入 `.pptx`、Canva 與 FigJam） |
| `charts_keynote/build_keynote_pptx.py` | Python | 使用 `python-pptx` 自動編排 14 頁大型活動級簡報與無邊框提表（含 5.6 kW Ruby 與 `chart6`） |
| `simulation/SPICE_真實模擬報告.md` | Markdown | 基準 ngspice-47 完整實測報告（2L/3L/4L 拓撲對比、未預充過壓、自然均壓與 3 kW PFC 20% 基準） |
| `simulation/spice_results.json` | JSON | 經自動化邊界驗證 (`verify_bounds()`) 的基準模擬數據輸出 |
| `simulation/analyze_and_plot.py` | Python | 基準波形解析、1024 點 `rfft` 諧波計算、物理檢查與圖表繪製腳本 |
| `simulation/sim1a`～`sim3*.cir` | SPICE | 6 個基準電力電子瞬態 `.cir` 網表 |

---

## 三、本專案使用之 Skills、MCP 與本地工具鏈總覽

| 類別 | Skill / 工具名稱 | 實際扮演角色與工作內容 |
| :--- | :--- | :--- |
| **系統 Skill** | `brainstorming` | 前期需求對齊、定義 48 V / 400 V M-CRPS / 800 V 目標架構與交付藍圖 |
| **系統 Skill** | `generative_ui` | 設計 100% 離線互動式教學實驗室、獨立版電子教材與 5.6 kW Ruby 互動設計平台 |
| **Canva Plugin Skill** | `canva-agent-guide` / `canva_canva` MCP | 上傳 5 張 300 DPI 原創圖表 (`create-upload-url`)、生成大型峰會級純白簡報 (`create-design`)、以 `read-design` + `export-design` 逐頁查驗排版與數據 |
| **Figma Plugin Skill** | `figma-create-new-file` / `figma-generate-diagram` / `figma-use` / `figma-use-figjam` / `figma-generate-design` | 以 Plugin API (`use_figma`) 精雕重構 4 大分區工程白板（縱向半橋、原生 `Table`、對稱雙軌 PS-PWM、一對一 iTHD 改善流線），並以 `upload_assets` 貼入實測圖與 `get_screenshot` 視覺除錯 |
| **Swarm 協作 Skill** | `native_swarm` / `swarm_pane` / `swarm_monitor` | 跨模型分工執行硬體物理帳本（`hw-bom-architect`）、非理想 SPICE 壓力測試與系統整合（`spice-bench-sim`）、ISO C11 韌體與 ATE（`fw-ate-architect`）及獨立唯讀審查（`ruby-verifier`） |
| **本地模擬與編譯工具** | `ngspice-47` / `clang` (C11) / `node --check` / Python `numpy`·`matplotlib`·`python-pptx` | 執行 11 組真實 SPICE 瞬態模擬、編譯並執行 195 項 C11 單元測試、驗證離線 HTML JS 語法與 Base64 SHA256、繪製 300 DPI 白底圖表與自動編排 `.pptx` |
| **選用 Marketplace 插件** | `CAD and Simulation` (`antigravity-plugins-official/plugin/cad`) | *（選用擴充建議）* 若需進一步進行 3D 機構散熱外殼、PCB 3D 視覺化，可從 Agent Marketplace 安裝使用 |

---

## 四、關鍵驗證數據速查（5.6 kW Ruby 實機方案 & 基準拓撲模擬）

### 4.1 5.6 kW M-CRPS 80 PLUS Ruby + 非理想實機 `ngspice-47` 方案驗證（`ruby_solution/`）
* **80 PLUS Ruby 效率（量產最壞角 `wc` / 54 V 主輸出，111/111 斷言 PASS）**：
  * **230 VAC / 50 Hz**：5% **`95.044%`**（`14.60 W`）｜10% **`96.522%`**（`20.18 W`）｜20% **`96.056%`**（`45.98 W`）｜50% **`97.038%`**（`85.48 W`，裕度 `+0.538%`）｜100% **`96.091%`**（`227.78 W`）
  * **277 VAC / 60 Hz**：5% **`95.224%`**｜10% **`96.651%`**｜20% **`96.189%`**｜50% **`97.221%`**（裕度 `+0.721%`）｜100% **`96.413%`**
  * **並聯主動 Hold-up 緩衝**：`C_buf = 1120 µF`（`75.26 J ≥ 69.28 J`，待機 `0.628 W`），50% 載省下 LLC 環流損耗 **`26.15 W`（`+0.91%`）**；54 V 較 12.2 V 於 50% 載再省 **`11.09 W`（`+0.372%`）**。
* **非理想實機 `ngspice-47` 五檔 iTHD（`THDv = 2.0125%` 平頂削波電網 + 2-Stage DM EMI + `-42.3%` 粉芯飽和）**：
  * **5% (`280 W`)**：Before `94.41%` / `PF 0.7256`（PFC Burst FAIL）→ After **`5.01%`** / **`PF 0.9987`**（LLC 脫鉤 Burst，母線 `2.34 Vpp`，PASS `<= 8.5%`）
  * **10% (`560 W`)**：Before `13.53%`（FAIL）→ After **`2.87%`** / **`PF 0.9995`**（PASS `<= 8.5%`）
  * **20% (`1120 W`)**：Before `9.11%` / `11.70 kHz` EMI 峰 `1.79%`（FAIL）→ After **`1.63%`** / **`PF 0.9999`**，EMI 峰抑振 **`-22.02 dB`**（PASS `< 7.5%`）
  * **50% (`2800 W`)**：Before `6.51%`（FAIL）→ After **`0.95%`** / **`PF 1.0000`**（PASS `< 5.0%`）
  * **100% (`5600 W`)**：Before `6.41%` / `H3 5.57%`（FAIL）→ After **`0.59%`** / **`H3 0.32%`** / **`PF 0.9998`**（PASS `< 3.5%`）
* **ISO C11 控制核心與離散驗證（`pfc_ruby_control_core.c` + `verify_control_math.py`）**：
  * **70 kHz ISR 時間**：TI F28P65x **`4.25 µs`（850 cycles / 30%）**｜Infineon PSoC C3 **`5.49 µs`（988 cycles / 38%）**（均 `< 6.5 µs`）
  * **256 角落穩定度**：最差 **`PM = 49.63° > 45°`**（`GM = 30.74 dB`），2f 陷波 **`-108.2 dB @ 100 Hz`**，遲滯切相/切驅動 **0 抖動**，C11 20 角落全數 PASS。

### 4.2 基準拓撲 `ngspice-47` 實測速查（`simulation/spice_results.json`）
* **2L vs 3L vs 4L（$V_{\text{bus}}=400\text{ V}, D=0.25, f_{\text{sw}}=50\text{ kHz}, L=100\,\mu\text{H}, R_{\text{load}}=10\,\Omega$）**：
  * **2-Level**：$V_{\text{DS,max}} = \mathbf{401.26\text{ V}}$、$\Delta I_{L,\text{pp}} = \mathbf{14.88\text{ A}}$、$V_{\text{out,avg}} = 98.22\text{ V}$
  * **3-Level**：$V_{\text{DS,max}} = \mathbf{200.67\text{ V}}$（降 50%）、$\Delta I_{L,\text{pp}} = \mathbf{5.08\text{ A}}$（降 65.9%）、$V_{C\text{fly,avg}} = \mathbf{201.47\text{ V}}$（$\Delta V_{C\text{fly,pp}} = 2.56\text{ V}$）、$V_{\text{out,avg}} = 98.13\text{ V}$
  * **4-Level**：$V_{\text{DS,max}} = \mathbf{134.24\text{ V}}$（降 66.5%）、$\Delta I_{L,\text{pp}} = \mathbf{1.80\text{ A}}$（降 87.9%）、$V_{C\text{fly2}}/V_{C\text{fly1}} = \mathbf{267.55 / 132.49\text{ V}}$、$V_{\text{out,avg}} = 97.90\text{ V}$
* **3L 預充電與自然均壓**：
  * 未預充（`sim2a`）：$S_1 = \mathbf{401.13\text{ V}}$、$S_4 = \mathbf{401.26\text{ V}}$（200% 過壓）、$I_{L,\text{peak}} = \mathbf{18.50\text{ A}}$；已預充僅 $\mathbf{200.67\text{ V}}$。
  * 自然均壓（`sim2b`）：$V_{C\text{fly}}$ 於 $8\text{ ms}$ 內由 $\mathbf{120.00\text{ V}} \to \mathbf{199.85\text{ V}}$ 穩定收斂。
* **3 kW M-CRPS PFC 20% 輕載理想基準（`sim3_pfc_ithd.cir`）**：
  * **Before**：$\text{iTHD} = \mathbf{11.80\%}$（$H_3=10.63\%, H_5=4.67\%, H_7=1.95\%$）、$\cos\phi_1 = 0.9711$、$\text{PF} = \mathbf{0.9644}$、$I_{\text{rms}} = 1.941\text{ A}$
  * **After**：$\text{iTHD} = \mathbf{0.39\%}$（`0.388%`，$H_3=0.29\%, H_5=0.17\%, H_7=0.12\%$）、$\cos\phi_1 = 0.99994$、$\text{PF} = \mathbf{0.99993}$、$I_{\text{rms}} = 2.570\text{ A}$
