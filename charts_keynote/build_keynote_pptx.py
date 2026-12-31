import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
from pptx.oxml import parse_xml

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHARTS_DIR = os.path.join(BASE_DIR, "charts_keynote")
OUT_PPTX = os.path.join(BASE_DIR, "Flying_Cap_大型峰會級專業簡報_白底日式極簡.pptx")

# Colors — Pure White + Official LITEON Turquoise Blue (PANTONE 7466 C: #00B0B9) + Deep Tech Navy
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_INDIGO = RGBColor(0x0B, 0x1F, 0x3A)       # Commanding Deep Tech Navy
C_VERMILION = RGBColor(0x00, 0xB0, 0xB9)    # Official LITEON Turquoise Blue (PANTONE 7466 C)
C_TEAL = RGBColor(0x00, 0x86, 0x8D)         # High-Contrast Deep Turquoise for body/table emphasis
C_SLATE = RGBColor(0x64, 0x74, 0x8B)
C_TEXT = RGBColor(0x1E, 0x29, 0x3B)
C_LINE = RGBColor(0xCB, 0xD5, 0xE1)
C_SOFT = RGBColor(0xF8, 0xFA, 0xFC)
C_SOFT_TEAL = RGBColor(0xEC, 0xFA, 0xFB)    # Soft Turquoise Highlight Tint
C_SOFT_RED = RGBColor(0xE6, 0xF7, 0xF8)     # Soft Turquoise Callout Banner Tint

FONT_MAIN = "PingFang TC"
FONT_LATIN = "Helvetica Neue"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def set_run_font(run, size_pt, bold=False, color=C_INDIGO, name=FONT_MAIN):
    run.font.name = name
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = parse_xml(f'<{tag} xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" typeface="{name}"/>')
            rPr.append(el)
        else:
            el.set("typeface", name)


def add_rect(slide, x, y, w, h, fill_rgb, line_rgb=None, line_pt=0):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_rgb
    if line_rgb and line_pt > 0:
        shape.line.color.rgb = line_rgb
        shape.line.width = Pt(line_pt)
    else:
        shape.line.fill.background()
    return shape


def add_text(slide, x, y, w, h, text, size_pt, bold=False, color=C_INDIGO, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, line_spacing=1.18):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0)
    tf.margin_right = Inches(0)
    tf.margin_top = Inches(0)
    tf.margin_bottom = Inches(0)
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        run = p.add_run()
        run.text = line
        set_run_font(run, size_pt, bold=bold, color=color)
    return tb


def add_keynote_chrome(slide, page_num, total_pages, kicker, headline, source_note="來源：ngspice-47 實測審查 · Infineon / TI / ADI / OCP M-CRPS"):
    # Pure white background explicit
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = C_WHITE

    # Top razor-thin gray hairline + left vermilion keynote anchor bar
    add_rect(slide, 0.75, 0.30, 11.833, 0.015, C_LINE)
    add_rect(slide, 0.75, 0.285, 0.95, 0.055, C_VERMILION)

    # Section Kicker
    add_text(slide, 0.75, 0.42, 10.5, 0.28, kicker, 11, bold=True, color=C_SLATE)

    # Commanding Keynote Big Headline (28-34pt Bold Midnight Indigo)
    h_size = 28 if len(headline) > 26 else 31
    add_text(slide, 0.75, 0.68, 11.833, 0.75, headline, h_size, bold=True, color=C_INDIGO, line_spacing=1.12)

    # Subtle separator under headline
    add_rect(slide, 0.75, 1.48, 11.833, 0.012, C_LINE)

    # Uniform Footer
    add_rect(slide, 0.75, 7.00, 11.833, 0.012, C_LINE)
    add_text(slide, 0.75, 7.07, 9.5, 0.28, source_note, 9.5, bold=False, color=C_SLATE)
    add_text(slide, 11.30, 7.07, 1.28, 0.28, f"{page_num:02d} / {total_pages:02d}", 10, bold=True, color=C_INDIGO, align=PP_ALIGN.RIGHT)


def set_cell_borders(cell, top_hex=None, bottom_hex="E2E8F0", top_sz="12700", bottom_sz="9525"):
    tcPr = cell._tc.get_or_add_tcPr()
    # Remove any default left/right/top/bottom first
    for edge in ("lnL", "lnR", "lnT", "lnB"):
        old = tcPr.find(qn(f"a:{edge}"))
        if old is not None:
            tcPr.remove(old)
    # No left/right borders (Japanese editorial table)
    for edge in ("lnL", "lnR"):
        tcPr.append(parse_xml(f'<a:{edge} xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:noFill/></a:{edge}>'))
    if top_hex:
        tcPr.append(parse_xml(f'<a:lnT xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" w="{top_sz}"><a:solidFill><a:srgbClr val="{top_hex}"/></a:solidFill></a:lnT>'))
    else:
        tcPr.append(parse_xml('<a:lnT xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:noFill/></a:lnT>'))
    if bottom_hex:
        tcPr.append(parse_xml(f'<a:lnB xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" w="{bottom_sz}"><a:solidFill><a:srgbClr val="{bottom_hex}"/></a:solidFill></a:lnB>'))
    else:
        tcPr.append(parse_xml('<a:lnB xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:noFill/></a:lnB>'))


def add_editorial_table(slide, x, y, w, h, col_widths, headers, rows, highlight_row_idx=None, font_size=12.5, header_size=13.0):
    n_rows = len(rows) + 1
    n_cols = len(headers)
    shape = slide.shapes.add_table(n_rows, n_cols, Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = shape.table
    # Disable built-in style banding tint so colors are 100% pure Japanese white/slate
    tblPr = tbl._tbl.tblPr
    for attr in ("firstRow", "bandRow", "firstCol", "lastCol", "bandCol"):
        tblPr.set(attr, "0")

    for c_idx, cw in enumerate(col_widths):
        tbl.columns[c_idx].width = Inches(cw)

    # Header row
    for c_idx, h_text in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_WHITE
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.10)
        cell.margin_right = Inches(0.10)
        cell.margin_top = Inches(0.08)
        cell.margin_bottom = Inches(0.08)
        set_cell_borders(cell, top_hex="0B1F3A", bottom_hex="0B1F3A", top_sz="19050", bottom_sz="19050")
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        run = p.add_run()
        run.text = h_text
        set_run_font(run, header_size, bold=True, color=C_INDIGO)

    # Body rows
    for r_idx, row in enumerate(rows):
        is_hl = (highlight_row_idx is not None and r_idx == highlight_row_idx)
        bg_col = C_SOFT_TEAL if is_hl else C_WHITE
        b_hex = "0B1F3A" if r_idx == len(rows) - 1 else "E2E8F0"
        b_sz = "19050" if r_idx == len(rows) - 1 else "9525"
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg_col
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.10)
            cell.margin_right = Inches(0.10)
            cell.margin_top = Inches(0.08)
            cell.margin_bottom = Inches(0.08)
            set_cell_borders(cell, top_hex=None, bottom_hex=b_hex, bottom_sz=b_sz)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            p.line_spacing = 1.15
            # Support bold highlight markers wrapped in [[...]]
            text_str = str(val)
            parts = text_str.split("[[")
            if len(parts) == 1:
                run = p.add_run()
                run.text = text_str
                is_first_col_bold = (c_idx == 0)
                col_rgb = C_TEAL if (is_hl and c_idx == 0) else (C_INDIGO if is_first_col_bold else C_TEXT)
                set_run_font(run, font_size, bold=(is_first_col_bold or is_hl and c_idx == 0), color=col_rgb)
            else:
                for part in parts:
                    if "]]" in part:
                        hi, rest = part.split("]]", 1)
                        r1 = p.add_run()
                        r1.text = hi
                        set_run_font(r1, font_size, bold=True, color=C_VERMILION)
                        if rest:
                            r2 = p.add_run()
                            r2.text = rest
                            set_run_font(r2, font_size, bold=False, color=C_TEXT)
                    elif part:
                        r0 = p.add_run()
                        r0.text = part
                        set_run_font(r0, font_size, bold=(c_idx == 0), color=C_INDIGO if c_idx == 0 else C_TEXT)
    return shape


def add_bottom_takeaway(slide, label, message, accent_rgb=C_INDIGO):
    add_rect(slide, 0.75, 6.26, 11.833, 0.56, C_SOFT)
    add_rect(slide, 0.75, 6.26, 0.08, 0.56, accent_rgb)
    add_text(slide, 0.98, 6.33, 11.4, 0.44, f"{label}：{message}", 12.5, bold=True, color=C_INDIGO, valign=MSO_ANCHOR.MIDDLE)


def add_chart_image(slide, img_name, top_in=1.60, max_w=11.833, max_h=4.52):
    path = os.path.join(CHARTS_DIR, img_name)
    from PIL import Image
    with Image.open(path) as im:
        iw, ih = im.size
    aspect = iw / ih
    w = max_w
    h = w / aspect
    if h > max_h:
        h = max_h
        w = h * aspect
    x = 0.75 + (11.833 - w) / 2.0
    y = top_in + (max_h - h) / 2.0
    slide.shapes.add_picture(path, Inches(x), Inches(y), Inches(w), Inches(h))


# ===========================================================================
# SLIDE 1: Major-Event Architectural Keynote Cover
# ===========================================================================
s1 = prs.slides.add_slide(BLANK)
s1.background.fill.solid()
s1.background.fill.fore_color.rgb = C_WHITE

add_rect(s1, 0.85, 1.05, 1.45, 0.08, C_VERMILION)
add_text(s1, 0.85, 1.32, 11.6, 0.35, "POWER ELECTRONICS ENGINEERING KEYNOTE  ·  OPTION C SERVER & HV ARCHITECTURE", 12, bold=True, color=C_SLATE)
add_text(s1, 0.85, 1.85, 11.6, 1.95, "飛跨電容（Flying Cap）\n伺服器與高壓電源系統設計實戰", 44, bold=True, color=C_INDIGO, line_spacing=1.18)
add_text(s1, 0.85, 4.00, 11.6, 0.55, "48V Hybrid Buck  ·  400V M-CRPS 圖騰柱 PFC  ·  800–900V 工業三相 FCML", 20, bold=False, color=C_TEAL)

add_rect(s1, 0.85, 4.95, 11.6, 0.015, C_LINE)
add_editorial_table(
    s1, 0.85, 5.18, 11.6, 1.25,
    [2.9, 2.9, 2.9, 2.9],
    ["核心理論依據", "業界標竿案例", "真實電路模擬審查", "工程痛點深度解決"],
    [["2L / 3L / N-L 四態均壓\n1 / (N − 1)² 伏秒積縮放定律",
      "Infineon 5.6 kW M-CRPS 3LFC\nTI PMP41166 · ADI LTC7821",
      "ngspice-47 六組瞬態網表\n獨立審查全數通過",
      "M-CRPS PFC iTHD 改善\nMLCC 偏壓與預充電避坑"]],
    font_size=12, header_size=11.5
)
add_text(s1, 0.85, 6.95, 11.6, 0.30, "2026 電源工程專題簡報  ·  純白松石藍專業版（PANTONE 7466 C · #00B0B9）", 10.5, bold=False, color=C_SLATE)

# ===========================================================================
# SLIDE 2: Hero Impact Slide (Massive Single KPI + Executive Summary Table)
# ===========================================================================
s2 = prs.slides.add_slide(BLANK)
add_keynote_chrome(s2, 2, 14, "01 ｜ EXECUTIVE KEYNOTE TAKEAWAY", "只多 1 顆飛跨電容，直接砍掉 75% 電感伏秒積")

# Giant Vermilion KPI focal statement (single focus, NO multi-column cards)
add_text(s2, 0.75, 1.65, 3.3, 1.35, "−75%", 76, bold=True, color=C_VERMILION, valign=MSO_ANCHOR.MIDDLE)
add_text(s2, 4.15, 1.72, 8.4, 1.25,
         "從 2-Level 跨入 3-Level Flying Cap，是伺服器與高壓電源系統邊際效益最高的一次升級：\n電感等效開關頻率加倍至 2× f_sw，單管阻塞耐壓直接減半，磁性元件體積大幅縮水。",
         16, bold=True, color=C_INDIGO, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.35)

add_editorial_table(
    s2, 0.75, 3.30, 11.833, 3.30,
    [2.7, 2.5, 3.1, 3.533],
    ["核心工程指標", "2-Level 傳統基準", "3-Level Flying Cap 實測", "對系統級設計帶來的關鍵變革"],
    [
        ["開關管阻塞耐壓 V_DS,max", "401.26 V（400V 母線）", "[[200.67 V]]（精準減半 −50.0%）", "800V 平台可用 650V GaN；400V 可用低壓低 R_DS(on) 管"],
        ["電感峰對峰漣波 ΔI_L,pp", "14.88 A（50 kHz）", "[[5.08 A]]（縮減 −65.9%）", "維持相同漣波時，電感感值與銅損可大幅縮減，提升功率密度"],
        ["電感等效工作頻率 f_eff", "1× f_sw（50 kHz）", "[[2× f_sw]]（100 kHz）", "在不拉高單管切換損耗的前提下，讓磁性與 EMI 濾波器見 2 倍頻"],
        ["20% 輕載 PFC iTHD", "11.80%（未補償不合格）", "[[0.39%]]（PF 拉升至 0.99993）", "低 dv/dt 允許大幅縮減 EMI C_X 電容（6.8 → 1.2 µF），救回輕載 PF"],
    ],
    highlight_row_idx=0, font_size=12.5, header_size=13.0
)

# ===========================================================================
# SLIDE 3: Physical Intuition & C_fly vs C_boot Clarification Table
# ===========================================================================
s3 = prs.slides.add_slide(BLANK)
add_keynote_chrome(s3, 3, 14, "02 ｜ FUNDAMENTAL PHYSICS", "C_fly 扛主功率大電流與一半耐壓，C_boot 僅供閘極偏壓")

add_rect(s3, 0.75, 1.68, 11.833, 0.90, C_SOFT)
add_rect(s3, 0.75, 1.68, 0.08, 0.90, C_INDIGO)
add_text(s3, 0.98, 1.76, 11.4, 0.76,
         "一句話物理直覺：Flying Cap 是「兩端皆不接地的浮動儲能電容」，就像在 400 V 一樓與 0 V 地面之間架設一個 200 V 懸空踏板，\n"
         "讓功率開關管與電感分兩段優雅上下階梯，而不必一次承受全額母線壓差與陡峭 dv/dt 衝擊。",
         14.5, bold=True, color=C_INDIGO, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.28)

add_editorial_table(
    s3, 0.75, 2.82, 11.833, 3.85,
    [2.3, 4.75, 4.783],
    ["工程比較維度", "Flying Cap（C_fly 飛跨主電容）", "Bootstrap Cap（C_boot 自舉電容）"],
    [
        ["電路位置與角色", "跨接於[[主功率級]]高／低側開關節點之間（Node A ↔ B），\n直接參與主能量傳遞與分壓", "位於低功耗閘極驅動晶片（Gate Driver）旁，\n僅對高側驅動級提供浮動電源偏壓"],
        ["流過電流與容值等級", "承受安培至數十安培級[[全負載主電流 I_RMS]]；\n典型容值數 µF 至數十 µF 並聯陣列", "僅提供毫安級閘極充放電荷 Q_g；\n典型容值僅 0.1 µF – 1 µF"],
        ["工作電壓與元件風險", "穩定建立於 V_bus/(N−1)（例如 200 V / 450 V）；\n[[MLCC DC Bias 直流偏壓衰減 50–70%]] 與 ESR 溫升極為關鍵", "僅承受約 12 V – 20 V 驅動電源；\n設計重點僅為避免最大導通週期時自舉壓降過深"],
        ["開機保護與控制責任", "[[未預充電直接開機將造成 200% 開關管過壓！]]\n須閉迴路／PS-PWM 維持均壓並防過壓擊穿", "透過高壓自舉二極體於低側導通時自動補電，\n不承擔主功率母線分壓責任"],
    ],
    highlight_row_idx=2, font_size=12.5, header_size=13.0
)

# ===========================================================================
# SLIDE 4: Chart 1 — 3-Level Topology & 4-State Switching
# ===========================================================================
s4 = prs.slides.add_slide(BLANK)
add_keynote_chrome(s4, 4, 14, "03 ｜ TOPOLOGY & 4-STATE COMMUTATION", "四態交錯換流：把 400V 硬切拆成 200V 對稱兩階階梯")
add_chart_image(s4, "chart1_3L_schematic_and_states.png", top_in=1.58, max_w=11.833, max_h=4.54)
add_bottom_takeaway(s4, "180° 相移自然均壓機制",
                    "D < 0.5 依序循環 State 4 → State 2 (充電) → State 4 → State 3 (放電)；若 V_Cfly 偏低則充電斜率自動變陡並推回 V_bus/2。",
                    C_TEAL)

# ===========================================================================
# SLIDE 5: Chart 2 — N-Level 1/(N-1)^2 Scaling Law
# ===========================================================================
s5 = prs.slides.add_slide(BLANK)
add_keynote_chrome(s5, 5, 14, "04 ｜ N-LEVEL SCALING LAW", "1 / (N−1)² 縮放定律：2L 到 3L 吃下最大工程紅利")
add_chart_image(s5, "chart2_Nlevel_voltsec_scaling.png", top_in=1.58, max_w=11.833, max_h=4.54)
add_bottom_takeaway(s5, "IEEE TPEL 通用縮放公式",
                    "對 N 電平 FCML（N−2 顆 C_fly, 2(N−1) 顆管）：單管耐壓縮為 1/(N−1)、電感最大伏秒積縮為 1/(N−1)²，零漣波點落於 D = k/(N−1)。",
                    C_VERMILION)

# ===========================================================================
# SLIDE 6: Complete 2L / 3L / 4L / 5L / N-L Comparison Table
# ===========================================================================
s6 = prs.slides.add_slide(BLANK)
add_keynote_chrome(s6, 6, 14, "05 ｜ 2L VS 3L VS N-LEVEL MATRIX", "為什麼 3-Level 是 400V 伺服器與 800V 系統的工程甜蜜點？")

add_editorial_table(
    s6, 0.75, 1.65, 11.833, 4.42,
    [1.45, 1.15, 1.05, 1.50, 1.45, 2.35, 1.15, 1.733],
    ["拓撲階層", "開關數\n2(N−1)", "C_fly 數\n(N−2)", "單管耐壓\nV_bus/(N−1)", "最大伏秒積\n1/(N−1)²", "ngspice-47 實測\n(V_DS / ΔI_L)", "浮動驅動\n路數", "工程甜蜜點結論"],
    [
        ["2-Level", "2 顆", "0 顆", "100%\n(V_bus)", "100%", "401.26 V / 14.88 A", "1 路", "結構最簡；高壓下磁性體積大"],
        ["★ 3-Level", "4 顆", "[[1 顆]]", "[[50%]]\n(V_bus/2)", "[[25% (-75%)]]", "[[200.67 V / 5.08 A]]", "3 路", "性價比最高！400V/800V 首選"],
        ["4-Level", "6 顆", "2 顆", "33.3%\n(V_bus/3)", "11.1%", "134.24 V / 1.80 A", "5 路", "48V→1V 或特高壓大降壓比評估"],
        ["5-Level", "8 顆", "3 顆", "25.0%\n(V_bus/4)", "6.25%", "理論推導 −93.75%", "7 路", "多階電容體積與均壓難度急升"],
        ["N-Level", "2(N−1)", "N−2", "V_bus/(N−1)", "1/(N−1)²", "零漣波於 k/(N−1)", "2N−3 路", "極限無感化，佈局與保護代價最高"],
    ],
    highlight_row_idx=1, font_size=11.5, header_size=11.8
)
add_bottom_takeaway(s6, "總結判準（快臂耐壓隨 N 縮放，工頻慢速臂恆定 600V 不變）",
                    "400V 圖騰柱 PFC 中慢速臂 S5/S6 恆承全母線 400V（600V CoolMOS S7）；2L→3L 多 1 顆 C_fly 即省 75% 伏秒積，5.6 kW 紅寶石 CP 值最高。",
                    C_TEAL)

# ===========================================================================
# SLIDE 7: Industry Benchmarks Table (Infineon 5.6kW Leading)
# ===========================================================================
s7 = prs.slides.add_slide(BLANK)
add_keynote_chrome(s7, 7, 14, "06 ｜ INDUSTRY FLAGSHIP BENCHMARKS", "從 48V 到 900V：英飛凌 5.6 kW 與 TI／ADI 實作標竿")

# Top single-line hero banner highlighting Infineon 5.6kW
add_rect(s7, 0.75, 1.64, 11.833, 0.76, C_SOFT_TEAL)
add_rect(s7, 0.75, 1.64, 0.08, 0.76, C_TEAL)
add_text(s7, 0.98, 1.70, 11.4, 0.64,
         "Infineon 5.6 kW M-CRPS AI 伺服器方案（3LFC）：185 mm 超短機身達成 170 W/in³ 功率密度 · 整機峰值 >98% · PFC 級 >99% · 12 ms 滿載維持時間",
         14, bold=True, color=C_INDIGO, valign=MSO_ANCHOR.MIDDLE)

add_editorial_table(
    s7, 0.75, 2.58, 11.833, 4.18,
    [2.55, 2.15, 4.333, 2.80],
    ["業界標竿參考設計", "應用電壓／功率級", "飛跨電容架構與功率晶片組合", "已公開關鍵工程指標"],
    [
        ["Infineon 5.6 kW M-CRPS\n（AI 伺服器電源標竿）", "400V M-CRPS\n5.6 kW AC-DC",
         "3LFC Totem-Pole PFC（CoolSiC™ + CoolMOS™）；\nCoolGaN™ 350 kHz 整合磁件 LLC + SR；PSoC™ C3 PPCA",
         "[[170 W/in³]] · 185 mm 機身\n整機 >98% · PFC >99%\n主動緩衝 [[12 ms Hold-up]]"],
        ["TI PMP41166\n（M-CRPS 圖騰柱 PFC）", "400V M-CRPS\n3.6 kW PFC",
         "3-Level Flying Cap 圖騰柱 PFC + LMG3522R030 GaN；\nC2000™ 控制 + Baby Boost 保持架構 + AMC1306/TMCS1133",
         "大幅縮小電感與 EMI C_X；\n低輕載過零畸變與低 iTHD"],
        ["TI TIDA-010957 / SDAA195\n（高壓三相雙向轉換）", "800–900V 母線\n15–30 kW 三相",
         "3-Level ANPC / Flying Cap 多電平架構，\n使 650 V GaN 安全運行於 900 V 工業／儲能高壓母線",
         "峰值轉換效率 [[98.9%]]；\nTMS320F28P55x 閉迴路均壓"],
        ["ADI LTC7821\n（伺服器板端大降壓比）", "48V → 12V\n板端 Hybrid Buck",
         "開關電容前端分壓（Switch-Cap）與同步 Buck 融合；\n內建主動 Pre-balancing 上電防湧浪機制",
         "電感看見 [[3× 等效頻率]]；\n電感體積縮半（或效率 +3%）"],
    ],
    highlight_row_idx=0, font_size=11.8, header_size=12.5
)

# ===========================================================================
# SLIDE 8: DEDICATED "iTHD 如何變好" Actionable Mechanism Matrix
# ===========================================================================
s8 = prs.slides.add_slide(BLANK)
add_keynote_chrome(s8, 8, 14, "07 ｜ HOW TO FIX PFC iTHD（核心解決方法）", "iTHD 如何變好？五大硬體與數位控制對策壓低諧波 96.7%")

add_rect(s8, 0.75, 1.60, 11.833, 0.56, C_SOFT_RED)
add_rect(s8, 0.75, 1.60, 0.08, 0.56, C_VERMILION)
add_text(s8, 0.98, 1.64, 11.4, 0.48,
         "關鍵結論：高 PF 與低 iTHD 必須雙軌並治 — PF = cos φ₁ / √(1 + iTHD²)。僅抑諧波不夠，輕載還須靠「減容 C_X + 虛擬前饋」救回基波相位 cos φ₁。",
         13, bold=True, color=C_INDIGO, valign=MSO_ANCHOR.MIDDLE)

add_editorial_table(
    s8, 0.75, 2.28, 11.833, 4.55,
    [2.25, 1.95, 5.133, 2.50],
    ["物理失真根因", "波形／諧波症狀", "讓 iTHD 真正變好的工程對策（硬體＋數位控制）", "ngspice-47／實測改善結果"],
    [
        ["1. 輕載 EMI C_X 電容\n超前無功電流", "i_Cx = ω C_X V_pk cos(ωt)\n稀釋基波，cos φ₁ 降至 0.97",
         "• 3L 低 dv/dt 讓實體 C_X 由 6.8 µF 縮減至 1.2 µF；\n• 數位端從電流命令 I_ref 直接減去 ω Ĉ_X V_pk cos(ωt)",
         "[[cos φ₁: 0.9711 → 0.99994]]\nPF 由 0.9644 躍升 0.99993"],
        ["2. 工頻過零點交越\nQ_rr 與 C_oss 突波", "過零點產生尖銳電流突波\n並伴隨寬頻高次諧波",
         "• 改用零反向恢復電荷 GaN / SiC 元件；\n• C2000 CMPSS + SPLL 精準鎖相 + 過零軟換向 Duty Ramp",
         "徹底抹除過零突波，\n大幅壓低 H7–H25 切換尖峰"],
        ["3. 固定死區與開關\n伏秒面積失落", "奇次諧波 [[H3=10.63%]]、\n[[H5=4.67%]]、H7 嚴重超標",
         "• 依負載電流方向動態微調死區（Adaptive Dead-Time）；\n• 依 sign(i_L) 注入等面積死區伏秒補償前饋量",
         "[[H3 10.63% → 0.29%]]\n[[H5 4.67% → 0.17%]]"],
        ["4. 3L 飛跨電容均壓\n偏移與 Skew 誤差", "專屬 [[H2 / H4 偶次諧波]]\n與正負半週波形不對稱",
         "• 對齊 180° PS-PWM 驅動傳播延遲（Driver Skew）；\n• 加入閉迴路主動均壓 Δd = K_b · sign(i_L) · (V_bus/2 − V_Cfly)",
         "正負半週完全對稱，\nH2 / H4 偶次諧波趨近歸零"],
        ["5. 2f 母線漣波耦合\n與輕載 DCM 畸變", "100/120 Hz 漣波調變出\n三次削頂與輕載掉相",
         "• 電壓環加入 2f_line Notch Filter；電流環用 Multi-Resonant PR；\n• 輕載進入 DCM 重建佔空比或採 TCM ZVS 遲滯換向",
         "20% 輕載 iTHD 總指標：\n[[11.80% → 0.39% (-96.7%)]]"],
    ],
    highlight_row_idx=4, font_size=11.0, header_size=12.0
)

# ===========================================================================
# SLIDE 9: Chart 5 — Proof of PFC iTHD Improvement (20% Light Load, Ideal Base sim3)
# ===========================================================================
s9 = prs.slides.add_slide(BLANK)
add_keynote_chrome(s9, 9, 14, "08 ｜ 20% LIGHT-LOAD PFC VERIFICATION (sim3 理想基準模型)", "20% 輕載理想基準：iTHD 由 11.80% 壓低至 0.39%，PF 達 0.99993")
add_chart_image(s9, "chart5_pfc_ithd_improvement.png", top_in=1.58, max_w=11.833, max_h=4.54)
add_bottom_takeaway(s9, "對標 OCP M-CRPS 規範上限（非理想實機五點見 P.13）",
                    "規範上限：5–10% ≤ 8.5% ｜ 20% < 7.5% ｜ 50% < 5.0% ｜ 100% < 3.5%。理想基準 sim3 於 20% 載壓低至 0.39%，實機非理想壓力測試見 P.13。",
                    C_TEAL)

# ===========================================================================
# SLIDE 10: Chart 3 — ngspice-47 2L/3L/4L Verification
# ===========================================================================
s10 = prs.slides.add_slide(BLANK)
add_keynote_chrome(s10, 10, 14, "09 ｜ SPICE TRANSIENT BENCHMARK (400V → 98V, 50kHz)", "ngspice-47 實測：3-Level 耐壓直降 50%，電感漣波降 65.9%")
add_chart_image(s10, "chart3_spice_2L_3L_4L.png", top_in=1.58, max_w=11.833, max_h=4.54)
add_bottom_takeaway(s10, "獨立審查核對數據",
                    "400V → ~98V, D=0.25, 100µH：2L (401.26V / 14.88A) → 3L (200.67V / 5.08A / V_Cfly=201.47V) → 4L (134.24V / 1.80A)。",
                    C_INDIGO)

# ===========================================================================
# SLIDE 11: Chart 4 — Safety Red Line (Un-Precharged vs Natural Balancing)
# ===========================================================================
s11 = prs.slides.add_slide(BLANK)
add_keynote_chrome(s11, 11, 14, "10 ｜ STARTUP SAFETY & NATURAL BALANCING", "未預充直接開機，3-Level 瞬間承受 401V（200%）致命過壓")
add_chart_image(s11, "chart4_precharge_and_balancing.png", top_in=1.58, max_w=11.833, max_h=4.54)
add_bottom_takeaway(s11, "強制軟啟動設計紅線",
                    "C_fly(0)=0V 未預充導致 S1=401.13V / S4=401.26V 與 18.50A 湧浪；必須先預充至 V_bus/2 再解鎖 PWM，後續 120V 失衡可在 8 ms 自然收斂回 199.85V。",
                    C_VERMILION)

# ===========================================================================
# SLIDE 12: 5.6 kW 80 PLUS Ruby 5-Point Scorecard (WC & Typ + Bench iTHD)
# ===========================================================================
s12_ruby = prs.slides.add_slide(BLANK)
add_keynote_chrome(s12_ruby, 12, 14, "11 ｜ 5.6 KW 80 PLUS RUBY PRODUCTION SCORECARD", "5.6 kW 80 PLUS 紅寶石五點成績單：最壞角 97.038%，常溫 97.555%",
                   source_note="來源：loss_budget_5k6w.json (111/111 PASS) · bench_spice_results.json (342/342 PASS) · ISO C11 (195/195 PASS)")

add_rect(s12_ruby, 0.75, 1.60, 11.833, 0.60, C_SOFT_TEAL)
add_rect(s12_ruby, 0.75, 1.60, 0.08, 0.60, C_TEAL)
add_text(s12_ruby, 0.98, 1.64, 11.4, 0.52,
         "六級量產架構：雙相交錯 3LFC Totem-Pole PFC ＋ 主動維持緩衝（待機僅 0.63 W，鎖定 400 V 母線）＋ 350 kHz 雙相矩陣 LLC ＋ 70 kHz ISO C11 數位控制核心",
         13.0, bold=True, color=C_INDIGO, valign=MSO_ANCHOR.MIDDLE)

add_editorial_table(
    s12_ruby, 0.75, 2.34, 11.833, 3.74,
    [1.65, 1.25, 2.05, 1.55, 1.55, 1.95, 1.833],
    ["負載點\n(54V 輸出)", "Ruby\n認證底線", "230V 最壞角效率\n(總損耗)", "230V 常溫\n典型效率", "277V 最壞角\n量產效率", "實機非理想 iTHD\n(改善前 → 後)", "OCP 規範上限 /\n加嚴內控線"],
    [
        ["5% (280 W)", "≥ 90.0%", "95.044% (14.60 W)", "95.724%", "95.224%", "94.41% → [[5.01%]]", "≤ 8.5% / ≤ 8.5%"],
        ["10% (560 W)", "≥ 91.0%", "96.522% (20.18 W)", "97.042%", "96.651%", "13.53% → [[2.87%]]", "≤ 8.5% / ≤ 7.5%"],
        ["20% (1120 W)", "≥ 95.0%", "96.056% (45.98 W)", "96.703%", "96.189%", "9.11% → [[1.63%]]", "< 7.5% / ≤ 5.0%"],
        ["★ 50% (2800 W)", "≥ 96.5%", "[[97.038%]] (85.48 W)", "[[97.555%]]", "[[97.221%]]", "6.51% → [[0.95%]]", "< 5.0% / ≤ 3.5%"],
        ["100% (5600 W)", "≥ 92.0%", "96.091% (227.78 W)", "96.795%", "96.413%", "6.41% → [[0.59%]]", "< 3.5% / ≤ 3.5%"],
    ],
    highlight_row_idx=3, font_size=11.3, header_size=11.2
)
add_bottom_takeaway(s12_ruby, "雙重門檻全數過關",
                    "230V 量產最壞角於 50% 峰值達 97.038%（超標 +0.538%）；實機五點 iTHD 同時大幅通過 OCP M-CRPS 規範線與加嚴一級內部內控線（裕度 > +2.55%）。",
                    C_VERMILION)

# ===========================================================================
# SLIDE 13: Chart 6 — 6-Stage Loss Budget & Non-Ideal Bench iTHD Curve
# ===========================================================================
s13_chart6 = prs.slides.add_slide(BLANK)
add_keynote_chrome(s13_chart6, 13, 14, "12 ｜ NON-IDEAL BENCH SPICE & 6-STAGE LOSS BUDGET (chart6)", "非理想實機五點壓力測試與 5.6 kW 六級物理損耗拆解",
                   source_note="來源：charts_keynote/chart6_ruby_loss_budget_and_bench_ithd.png · ngspice-47 bench1–bench5")
add_chart_image(s13_chart6, "chart6_ruby_loss_budget_and_bench_ithd.png", top_in=1.58, max_w=11.833, max_h=4.54)
add_bottom_takeaway(s13_chart6, "五大實機痛點全解",
                    "Rd-Cd 阻尼抑振 11.7 kHz EMI (-22.02 dB) · 5% 1800µF 脫鉤降 iTHD 94.41%→5.01% · 16 點 L(i) 補償克服滿載 -42.3% 粉芯飽和。",
                    C_TEAL)

# ===========================================================================
# SLIDE 14: Closing Production Checklist & 16 Verified Sources
# ===========================================================================
s12 = prs.slides.add_slide(BLANK)
add_keynote_chrome(s12, 14, 14, "13 ｜ PRODUCTION SIGN-OFF CHECKLIST & SOURCES", "量產上板五大檢核底線與 16 項權威技術出處")

checklist = [
    ("01", "MLCC DC Bias 降額驗證", "X7R 高壓陶瓷電容於 200V–450V 偏壓下實效容值常衰減 50–70%；務必以 Murata SimSurfing 核對真實容值再計算 ΔV_Cfly。"),
    ("02", "多顆並聯分散 I_RMS² · ESR 熱點", "飛跨電容流過全額主功率電流，須以低 ESR 多顆並聯均流，防止局部溫升超出 MLCC 額定上限造成熱失控。"),
    ("03", "強制開機 Pre-Charge 預充電順序", "確認 V_Cfly 已預充至 V_bus/(N−1) ± 5% 內才開放閘極驅動 PWM 脈衝，完全杜絕 200% 開關管過壓與電感湧浪。"),
    ("04", "低 Skew 隔離驅動＋閉迴路主動均壓", "對齊 180°/120° 交錯相移驅動傳播延遲，並加上主動 Δd 微調防止高溫負載失衡引發 H2/H4 偶次諧波。"),
    ("05", "對稱最小化高頻換流迴路與安規爬電", "S1–S4 與 C_fly / C_bus 緊鄰對稱佈局消除寄生電感振鈴；400V / 800V 高壓節點嚴守 IEC 安規間距。"),
]

y_cur = 1.66
for idx_s, title_s, desc_s in checklist:
    add_text(s12, 0.75, y_cur, 0.75, 0.72, idx_s, 22, bold=True, color=C_VERMILION, valign=MSO_ANCHOR.MIDDLE)
    add_text(s12, 1.55, y_cur + 0.02, 3.6, 0.68, title_s, 14, bold=True, color=C_INDIGO, valign=MSO_ANCHOR.MIDDLE)
    add_text(s12, 5.25, y_cur + 0.02, 7.333, 0.68, desc_s, 11.8, bold=False, color=C_TEXT, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.2)
    add_rect(s12, 0.75, y_cur + 0.76, 11.833, 0.012, C_LINE)
    y_cur += 0.84

add_rect(s12, 0.75, 6.00, 11.833, 0.82, C_SOFT)
add_rect(s12, 0.75, 6.00, 0.08, 0.82, C_INDIGO)
add_text(s12, 0.98, 6.06, 11.4, 0.70,
         "16 項權威參考文獻總覽：Infineon (5.6 kW M-CRPS 3LFC / CoolSiC / CoolGaN / PSoC C3) · TI (PMP41166, TIDA-010957, SDAA195, TIDM-02008, SLYT807, SLVA398) ·\n"
         "ADI (LTC7821, DN571, LTC7820, AN3) · IEEE TPEL / PESC (Meynard 1992, Seeman 2008, Pilawa-Podgurski 2019) · onsemi (NCP1680) · MPS · Murata SimSurfing · OCP M-CRPS",
         10.8, bold=False, color=C_INDIGO, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.25)

prs.save(OUT_PPTX)
print("Saved PPTX:", OUT_PPTX, "| Size:", f"{os.path.getsize(OUT_PPTX):,} bytes", "| Slides:", len(prs.slides))
