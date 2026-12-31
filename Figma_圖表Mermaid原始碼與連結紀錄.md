# 工程系統架構白板結構與 Mermaid 原始碼紀錄

> **隱私與離線說明**：本文件已移除外部 Figma 個人帳號白板連結與 File Key，完整保留四大分區架構設計說明與可直接匯入任何本地工具渲染的 Mermaid 圖表原始碼。

---

## 一、為何從初始 Mermaid 升級為 Plugin API (`use_figma`) 工程白板？

最初透過 `generate_diagram`（Mermaid ELK 自動排版）生成的版本會將 3-Level 功率開關串聯拉成一條長長的水平方塊、狀態機迴圈互交且字體擁擠。本次改採 **`figma-use` + `figma-use-figjam` Plugin API 精雕重構**，在同一個白板連結內升級為 **4 大色塊分區（`2960 × 4598 px` 純白日式會議總板）**，全部元素（框體、箭頭、原生資料表格、文字）皆可獨立拖拉編輯：

1. **頂端 Keynote 橫幅區**：
   * 明確標題、技術範疇副標（48V / 400V M-CRPS / 800–900V 三相）與 4 顆關鍵量化指標膠囊（`−75% 電感伏秒積`、`401.3V → 200.7V`、`iTHD 11.80% → 0.39%`、`Infineon 5.6 kW 3LFC`）。
2. **Zone 1（淺藍 `#F5FBFF`）｜3-Level 縱向半橋拓撲結構圖 & 2L/3L/N-L 原生選型表**：
   * **左側縱向電力電子半橋**：`+V_bus` → `S1` → `Node A (C_fly+)` → `S2` → `V_SW` → `S3` → `Node B (C_fly−)` → `S4` → `GND`，`C_fly` 清楚跨接於 `Node A ↔ B` 左側支路，電感 `L (2× f_sw, 伏秒積 1/4)` 與 `輸出 C_out` 自 `V_SW` 右側引出，下方標註 3 路浮動驅動與預充要求。
   * **右側原生 `Table`（`表 1`）＋決策樹**：對比 2L / ★3L / 4L / 5L / N-L 的開關數、$C_{\text{fly}}$、耐壓、伏秒積與 `ngspice-47` 實測值（`★ 3-Level` 列以淺綠高亮）。
3. **Zone 2（淺紫 `#F8F5FF`）｜PS-PWM 四態換流、自然均壓閉環與開機預充電狀態機**：
   * **A. 開機強制預充電安全閘門**：線性順序展開，右側紅框標記未預充 `S1=401.13V / S4=401.26V`（200% 過壓）及 `18.50A` 湧浪實測警告。
   * **B. 合法四態卡片**：整齊並排 State 1–4 導通開關與 `V_SW` 電位。
   * **C. 雙區間對稱序列雙軌**：清晰拆出 `D < 0.5`（State 4→2→4→3）與 `D > 0.5`（State 1→2→1→3）兩條不交叉的平行軌道。
   * **D. 自然均壓負回饋閉環**：4 步因果鏈說明為何能於 8 ms 將 `120V` 失衡拉回 `199.85V`。
4. **Zone 3（淺橘 `#FFF7F0`）｜M-CRPS PFC iTHD 系統級改善路徑（一對一流線）＋實測／標竿原生表格**：
   * **左欄 6 列水平一對一通道**：從「物理失真根因（紅）」→「諧波／波形症狀（黃）」→「iTHD 如何變好機制（藍）」，零交叉亂線。
   * **右欄兩張原生 `Table`**：`表 2` 對標 OCP M-CRPS 規範門檻與 `ngspice-47` 20% 輕載實測（11.80% → 0.39%）；`表 3` 彙整 Infineon 5.6 kW 3LFC、TI PMP41166、TIDA-010957 與 ADI LTC7821 核心指標。
5. **Zone 4（淺綠 `#EBFFEE`）｜ngspice-47 三張高解析度實測圖表嵌入區**：
   * 透過 `upload_assets` 直接貼入 `chart3`（2L/3L/4L 波形與柱狀圖）、`chart4`（未預充過壓 vs 自然均壓）與 `chart5`（20% 輕載 iTHD 波形與 H2–H11 頻譜），方便團隊開會對照原始數據審查。
* **截圖驗證紀錄**：已透過 `get_screenshot` 對總板與四分區逐區檢查，並針對圓角方塊內 CJK 文字截斷 (`...`) 執行了一輪精準高度與版面間距修正 (`fixedShapes: 63`)，確認文字完整顯示、圖表就位、連線無遮擋。

---

## 二、原始 Mermaid 備份原始碼（保留供純文字檢索或 Git 版控）

### 圖表一：Flying Cap 3-Level 拓撲與選型決策
```mermaid
flowchart LR
    busIn["Vbus (400V / 800V)"] --> swS1["S1 高側上管"]
    swS1 --> nodeA["節點 A (Cfly+)"]
    nodeA --> swS2["S2 高側下管"]
    nodeA -.->|"Cfly = Vbus/2"| nodeB["節點 B (Cfly-)"]
    swS2 --> nodeSw["Vsw (0 / Vbus/2 / Vbus)"]
    nodeSw --> swS3["S3 低側上管"]
    swS3 --> nodeB
    nodeB --> swS4["S4 低側下管"]
    swS4 --> gndNode["GND"]
    nodeSw --> indL["電感 L (2x fsw)"]
    indL --> outLoad["輸出 / PFC 電網"]
```

### 圖表二：3-Level PS-PWM 四態切換與自然均壓
```mermaid
stateDiagram-v2
    [*] --> PreCharge: 上電檢查 V_Cfly -> Vbus/2
    PreCharge --> DutyUnderHalf: D < 0.5 (State 4 -> 2 -> 4 -> 3)
    PreCharge --> DutyOverHalf: D > 0.5 (State 1 -> 2 -> 1 -> 3)
```

### 圖表三：PFC iTHD 六大根因與改善對策
```mermaid
flowchart LR
    rcZC["1. 過零交越突波 / Coss"] --> mitZC["GaN + CMPSS/SPLL + 過零軟換向"]
    rcCX["2. EMI C_X 超前無功 (輕載)"] --> mitCX["3L 減容 Cx + 虛擬 Cx 前饋補償"]
    rcDT["3. 死區伏秒誤差 (H3/H5/H7)"] --> mitDT["自適應死區 + 極性伏秒前饋"]
    rcBal["4. Cfly 電壓偏移 (H2/H4)"] --> mitBal["Driver Skew 對齊 + 閉迴路主動均壓"]
    rcDCM["5. 輕載 DCM 與切相抖動"] --> mitDCM["DCM 幾何重建 + TCM ZVS 平滑轉態"]
    rcBus["6. 2f 母線漣波與電感飽和"] --> mitBus["Multi-Resonant PR + 2f Notch Filter"]
```
