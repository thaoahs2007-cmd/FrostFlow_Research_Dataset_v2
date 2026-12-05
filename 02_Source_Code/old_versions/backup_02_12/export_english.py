"""
Bước 13 – Xuất bộ kết quả TIẾNG ANH để nộp kèm bài báo.

Đọc các file kết quả (tiếng Việt) của bước 2–12 và tạo thư mục PAPER_EN/ gồm:
    FrostFlow_results_EN.xlsx   – 1 file Excel gộp mọi bảng, có công thức tính % so sánh
    *.csv                       – từng bảng dạng CSV, tên cột và nội dung tiếng Anh
    warehouse_layout_EN.json    – cấu trúc kho, tên khu tiếng Anh
    figures/                    – 4 hình + bảng tiếng Anh (chép từ figures_en/)

Không đọc hay xuất bất kỳ dữ liệu Favorita nào.
"""
from pathlib import Path
import json
import shutil

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

BASE = Path(__file__).resolve().parent
OUT = BASE / "PAPER_EN"
OUT.mkdir(exist_ok=True)

# ---------------- Từ điển dịch ----------------
GROUP_EN = {
    "DONG_LANH_DONG_GOI": "PACKAGED_FROZEN", "HAI_SAN_SONG": "RAW_SEAFOOD",
    "THIT_DO": "RAW_RED_MEAT", "GIA_CAM": "RAW_POULTRY", "TRUNG": "SHELL_EGGS",
    "SUA": "DAIRY", "AN_LIEN": "READY_TO_EAT", "RAU_QUA": "PRODUCE",
}
BASIS_EN = {
    "S3 §3-302.11(A)(1): tách thực phẩm động vật sống khỏi hàng ăn liền":
        "FDA Food Code 2022 §3-302.11(A)(1): separate raw animal foods from ready-to-eat food",
    "S3 §3-302.11(A)(2): tách các loại thực phẩm động vật sống với nhau":
        "FDA Food Code 2022 §3-302.11(A)(2): separate different types of raw animal foods from each other",
    "Giả định: hai nhóm hàng ăn liền/đóng gói được đặt cạnh nhau":
        "Assumption: two ready-to-eat/packaged groups may be stored adjacently",
}
POLICY_EN = {"RANDOM": "Random", "NEAREST": "Nearest", "ABC_CLASS": "Class-based (ABC)",
             "SAW_EQUAL": "SAW (equal weights)", "ENTROPY": "Entropy weights",
             "PROPOSED": "Proposed (CRITIC)", "CRITIC_STATIC": "CRITIC (fixed weights)"}
RESULT_COLS = {
    "policy": "Policy",
    "travel_m_per_move": "Travel distance (m/move)",
    "aisle_fill_std": "Inter-aisle load imbalance (std)",
    "max_aisle_fill": "Peak aisle fill",
    "pct_aisle_days_yellow": "Warning aisle-days 80-90% (%)",
    "pct_aisle_days_red": "Critical aisle-days >=90% (%)",
    "overflow_pallets": "Unassigned pallets",
    "same_group_neighbors_pct": "Same-group adjacency (%)",
    "kg_x_height_mean": "Mean load x height (kg·m)",
    "urgent_travel_m": "Putaway distance, urgent pallets U>=0.5 (m)",
    "nonurgent_travel_m": "Putaway distance, non-urgent pallets U<0.5 (m)",
    "very_urgent_travel_m": "Putaway distance, very urgent pallets U>=0.8 (m)",
    "spearman_U_travel": "Spearman rho (urgency U vs. putaway distance)",
    "ms_per_decision": "Decision time (ms, machine-dependent)",
    "putaways": "Pallets assigned",
}
GROUP_SCN = {"Cơ sở": "Baseline", "Độ nhạy": "Sensitivity", "Loại bỏ": "Ablation"}
SCENARIO_EN = {
    "PROPOSED mặc định": "Proposed (default parameters)",
    "yellow_factor = 0.3": "Warning penalty factor = 0.3",
    "yellow_factor = 0.7": "Warning penalty factor = 0.7",
    "yellow_factor = 1.0": "Warning penalty factor = 1.0",
    "ngưỡng vàng/đỏ = 0.75/0.85": "Warning/critical thresholds = 0.75/0.85",
    "ngưỡng vàng/đỏ = 0.85/0.95": "Warning/critical thresholds = 0.85/0.95",
    "d_max_days = 15": "FEFO horizon = 15 days",
    "d_max_days = 60": "FEFO horizon = 60 days",
    "u_fefo = 0.4": "FEFO weight in urgency = 0.4",
    "u_fefo = 0.8": "FEFO weight in urgency = 0.8",
    "bỏ S1 ưu tiên lấy hàng": "Without S1 (picking priority)",
    "bỏ S2 gom nhóm": "Without S2 (product grouping)",
    "bỏ S3 cân bằng tải": "Without S3 (load balancing)",
    "bỏ S4 tầng kệ": "Without S4 (rack-level safety)",
    "bỏ S5 quãng đường": "Without S5 (travel distance)",
    "bỏ luật tránh dãy đỏ": "Without critical-aisle exclusion rule",
}
SENS_METRICS = ["travel_m_per_move", "aisle_fill_std", "max_aisle_fill",
                "pct_aisle_days_yellow", "pct_aisle_days_red", "overflow_pallets",
                "kg_x_height_mean"]
CRITIC_COLS = {"S1_uu_tien": "S1 Picking priority", "S2_gom_nhom": "S2 Product grouping",
               "S3_can_bang": "S3 Load balancing", "S4_tang_ke": "S4 Rack-level safety",
               "S5_quang_duong": "S5 Travel distance"}
ZONE_EN = {"A": "Frozen", "B": "Chilled", "C": "Cool"}


def need(name):
    p = BASE / name
    if not p.exists():
        raise SystemExit(f"❌ Thiếu {name}. Chạy run_all.py trước.")
    return p


# ---------------- 1. Dịch từng bảng ----------------
res = pd.read_csv(need("results_summary.csv"))
res["policy"] = res["policy"].map(POLICY_EN)
res = res.rename(columns=RESULT_COLS)

sens = pd.read_csv(need("sensitivity_results.csv"), encoding="utf-8-sig")
sens_en = pd.DataFrame({
    "Analysis": sens["nhom"].map(GROUP_SCN),
    "Scenario": sens["kich_ban"].map(SCENARIO_EN),
})
for c in SENS_METRICS:
    if c in sens:
        sens_en[RESULT_COLS[c]] = sens[c]
if sens_en.isna().any().any():
    raise SystemExit("❌ Có kịch bản/nhóm chưa có bản dịch trong SCENARIO_EN/GROUP_SCN.")

crit = pd.read_csv(need("critic_weights_summary.csv"), index_col=0).rename(columns=CRITIC_COLS)
crit.index.name = "Statistic"
crit = crit.rename(index={"count": "n (decisions sampled)", "25%": "Q1 (25%)",
                          "50%": "Median", "75%": "Q3 (75%)"})

cm = pd.read_csv(need("compatibility_matrix.csv"), index_col=0)
cm = cm.rename(index=GROUP_EN, columns=GROUP_EN)
cm.index.name = "Group (1 = may be adjacent, 0 = must not be adjacent)"

cb = pd.read_csv(need("compatibility_basis.csv"), encoding="utf-8-sig")
cb = pd.DataFrame({
    "Group 1": cb["nhom_1"].map(GROUP_EN),
    "Group 2": cb["nhom_2"].map(GROUP_EN),
    "Compatible (1 = yes)": cb["tuong_thich"],
    "Basis": cb["can_cu"].map(BASIS_EN),
})
if cb.isna().any().any():
    raise SystemExit("❌ compatibility_basis.csv có căn cứ chưa có bản dịch trong BASIS_EN.")

fam = pd.read_csv(need("summary_by_family.csv")).rename(columns={
    "family": "Product family", "n_sku": "Active SKUs (population, n = 855)",
    "share_volume": "Share of total demand volume", "median_cv": "Median CV of daily demand"})

# --- Chạy lặp (bước 10) & độ nhạy tỷ lệ thịt đông (bước 11) ---
rep_s = pd.read_csv(need("replications_summary.csv"))
rep_s["policy"] = rep_s["policy"].map(POLICY_EN)
rep_s["metric"] = rep_s["metric"].map(RESULT_COLS)
rep_s = rep_s.rename(columns={"policy": "Policy", "metric": "Indicator", "n": "Replications",
                              "mean": "Mean", "sd": "SD", "ci95_low": "95% CI low",
                              "ci95_high": "95% CI high", "median": "Median", "min": "Min", "max": "Max"})
rep_t = pd.read_csv(need("replications_tests.csv"))
rep_t["metric"] = rep_t["metric"].map(RESULT_COLS)
rep_t["comparison"] = rep_t["comparison"].map(
    lambda x: " vs. ".join(POLICY_EN[p] for p in x.split(" vs ")))
rep_t = rep_t.rename(columns={
    "metric": "Indicator", "comparison": "Comparison", "n_pairs": "Non-tied pairs",
    "mean_diff": "Mean difference (Proposed − Other)", "median_diff": "Median difference",
    "W_plus": "Wilcoxon W+", "p_value": "p (exact, two-sided)", "rank_biserial_r": "Rank-biserial r",
    "seeds_PROPOSED_better": "Replications where Proposed is better", "seeds_total": "Replications",
    "p_holm": "p (Holm-adjusted)", "significant_0.05": "Significant at 0.05 (Holm)"})
rep_raw = pd.read_csv(need("replications_raw.csv"))
rep_raw["policy"] = rep_raw["policy"].map(POLICY_EN)
rep_raw = rep_raw.rename(columns=dict(RESULT_COLS, seed="Seed", n_pallets="Pallets in stream"))
meat = pd.read_csv(need("sensitivity_meat_results.csv"))
meat["policy"] = meat["policy"].map(POLICY_EN)
meat = meat.rename(columns=dict(RESULT_COLS, meat_frozen_share="Frozen share of meat/poultry SKUs",
                                n_pallets="Pallets in stream", n_slots="Rack slots",
                                slots_zone_A="Slots zone A (frozen)", slots_zone_B="Slots zone B (chilled)",
                                slots_zone_C="Slots zone C (cool)", sku_zone_A="SKUs in zone A",
                                sku_zone_B="SKUs in zone B"))
for name, df in [("replications", rep_s), ("tests", rep_t), ("raw", rep_raw), ("meat", meat)]:
    if df.isna().any().any():
        raise SystemExit(f"❌ Bảng {name} có ô chưa dịch/thiếu giá trị (kiểm tra POLICY_EN/RESULT_COLS).")

occ = pd.read_csv(need("occupancy_daily.csv")).rename(columns={
    "date": "Date", "A": "Zone A Frozen (pallets)", "B": "Zone B Chilled (pallets)",
    "C": "Zone C Cool (pallets)"})

# ---------------- 2. Ghi CSV ----------------
CSV = {
    "results_summary_EN.csv": (res, False),
    "sensitivity_results_EN.csv": (sens_en, False),
    "critic_weights_summary_EN.csv": (crit, True),
    "compatibility_matrix_EN.csv": (cm, True),
    "compatibility_basis_EN.csv": (cb, False),
    "summary_by_family_EN.csv": (fam, False),
    "occupancy_daily_EN.csv": (occ, False),
    "replications_summary_EN.csv": (rep_s, False),
    "replications_tests_EN.csv": (rep_t, False),
    "replications_raw_EN.csv": (rep_raw, False),
    "meat_share_sensitivity_EN.csv": (meat, False),
}
for name, (df, idx) in CSV.items():
    df.to_csv(OUT / name, index=idx, encoding="utf-8-sig")

# ---------------- 3. Layout tiếng Anh ----------------
lay = json.load(open(need("warehouse_layout.json"), encoding="utf-8"))
lay["meta"]["code_format"] = "<zone><aisle>-T<level>-<slot>"
for z in lay["zones"]:
    z["name"] = ZONE_EN.get(z["id"], z["name"])
json.dump(lay, open(OUT / "warehouse_layout_EN.json", "w", encoding="utf-8"), indent=1)

# ---------------- 4. Hình tiếng Anh ----------------
src = BASE / "figures_en"
if not src.exists():
    raise SystemExit("❌ Chưa có figures_en/. Chạy make_figures.py trước.")
shutil.copytree(src, OUT / "figures", dirs_exist_ok=True)

# ---------------- 5. File Excel gộp ----------------
FONT = "Arial"
HEAD = Font(name=FONT, bold=True, color="FFFFFF")
HFILL = PatternFill("solid", fgColor="1F4E79")
NOTE = Font(name=FONT, italic=True, color="666666", size=9)
BODY = Font(name=FONT, size=10)
BOLD = Font(name=FONT, size=10, bold=True)
THIN = Border(bottom=Side(style="thin", color="D0D0D0"))


def write_table(ws, df, r0=1, index=False, index_label=None):
    """Ghi DataFrame từ hàng r0, trả về (hàng đầu dữ liệu, hàng cuối, map tên cột → chữ cột)."""
    d = df.reset_index() if index else df
    if index and index_label:
        d = d.rename(columns={d.columns[0]: index_label})
    for j, col in enumerate(d.columns, 1):
        c = ws.cell(r0, j, col)
        c.font, c.fill = HEAD, HFILL
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for i, row in enumerate(d.itertuples(index=False), r0 + 1):
        for j, v in enumerate(row, 1):
            c = ws.cell(i, j, v.item() if hasattr(v, "item") else v)
            c.font, c.border = BODY, THIN
    ws.row_dimensions[r0].height = 45
    letters = {col: get_column_letter(j) for j, col in enumerate(d.columns, 1)}
    return r0 + 1, r0 + len(d), letters


def widths(ws, w):
    for j, x in enumerate(w, 1):
        ws.column_dimensions[get_column_letter(j)].width = x


wb = Workbook()

# --- README ---
ws = wb.active
ws.title = "README"
lines = [
    ("FrostFlow WMS – Simulation results (supplementary material)", Font(name=FONT, bold=True, size=14)),
    ("", BODY),
    ("Semi-synthetic simulation of putaway policies in a three-zone cold warehouse. Demand: Corporación "
     "Favorita (Kaggle, 2017; raw data not redistributed). Shelf life: USDA FSIS FoodKeeper (CC0). "
     "Compatibility: FDA Food Code 2022 §3-302.11. The base case uses seed 42; robustness is assessed over "
     "30 independent replications (seeds 1–30).", BODY),
    ("", BODY),
    ("Sheets", BOLD),
    ("Policy_comparison – base case (seed 42): indicators for 7 policies, plus relative changes computed with formulas", BODY),
    ("Replications – mean, SD and 95% CI of each indicator over 30 replications", BODY),
    ("Replication_tests – paired exact Wilcoxon signed-rank tests, Proposed vs. each policy, Holm-adjusted", BODY),
    ("Replications_raw – one row per (seed, policy)", BODY),
    ("Meat_share_sensitivity – frozen share of meat/poultry SKUs 30% / 50% / 70%, layout re-sized per scenario", BODY),
    ("Sensitivity_ablation – 16 scenarios; % change vs. baseline computed with formulas", BODY),
    ("CRITIC_weights – distribution of criterion weights across sampled decisions", BODY),
    ("Compatibility_matrix / Compatibility_basis – adjacency rules between 8 contamination groups", BODY),
    ("Family_summary – demand profile of the 8 temperature-controlled product families", BODY),
    ("Occupancy_daily – simulated pallets in stock per zone per day (independent of putaway policy)", BODY),
    ("", BODY),
    ("Indicator definitions", BOLD),
    ("Travel distance: mean rectilinear distance dock→slot (x + y + z, 1 m lift = 1 m horizontal) over all "
     "putaway and retrieval moves after the 28-day warm-up. Lower is better.", BODY),
    ("Aisle fill: max(occupied slot volume / aisle volume capacity, stored weight / aisle weight capacity).", BODY),
    ("Inter-aisle load imbalance: daily standard deviation of aisle fill within each zone, averaged over days "
     "and zones. Lower is better.", BODY),
    ("Warning / critical aisle-days: share of (aisle, day) pairs with fill in [80%, 90%) / ≥ 90%.", BODY),
    ("Unassigned pallets: pallets with no feasible slot after hard constraints (escalated to the manager).", BODY),
    ("Same-group adjacency: share of occupied adjacent slots holding the same contamination group.", BODY),
    ("Load × height: mean of pallet weight (kg) × level height (m); rack-safety proxy. Lower is better.", BODY),
    ("Decision time: CPU time per putaway decision; depends on hardware, report order of magnitude only.", BODY),
    ("Urgency U = 0.6 × FEFO urgency + 0.4 × demand frequency (0–1). Putaway distance by urgency: mean dock→slot "
     "distance of pallets with U ≥ 0.5 (urgent) or U ≥ 0.8 (very urgent). Spearman rho: rank correlation between "
     "U and putaway distance; negative = more urgent pallets are stored closer to the dock.", BODY),
    ("", BODY),
    ("Policies", BOLD),
    ("Random: random feasible slot. Nearest: closest feasible slot. Class-based (ABC): within each zone, slots ranked "
     "by distance are split into A/B/C regions sized by each class's share of pallet-days; random slot within the "
     "pallet's class region (next region if full). SAW: equal weights. Entropy: Shannon-entropy weights recomputed per "
     "decision. Proposed: CRITIC weights recomputed per decision. CRITIC (fixed): mean CRITIC weights of the Proposed "
     "run held constant. Entropy, Proposed and CRITIC (fixed) apply the critical-aisle exclusion rule.", BODY),
    ("", BODY),
    ("Notes", BOLD),
    ("Base case: all policies run on the same pallet stream (seed 42). Replications: each seed changes the "
     "frozen/chilled split of meat SKUs, shelf lives and pallet weights, arrival offsets and remaining shelf life at "
     "receipt, and the 2% blocked slots; the 152 SKUs and the warehouse layout (seed 42) are held fixed. All "
     "policies within a seed share the same stream (common random numbers), so tests are paired.", BODY),
    ("Blue cells contain hard-coded simulation outputs; black cells are formulas.", NOTE),
]
for i, (t, f) in enumerate(lines, 1):
    c = ws.cell(i, 1, t)
    c.font = f
    c.alignment = Alignment(wrap_text=True, vertical="top")
ws.column_dimensions["A"].width = 120

INPUT = Font(name=FONT, size=10, color="0000FF")

# --- Policy comparison ---
ws = wb.create_sheet("Policy_comparison")
r1, r2, L = write_table(ws, res)
for row in ws.iter_rows(min_row=r1, max_row=r2, min_col=2):
    for c in row:
        c.font = INPUT
POL_ROW = {p: r1 + i for i, p in enumerate(res["Policy"])}
r = r2 + 3
ws.cell(r, 1, "Relative change of the proposed policy (%) = (Proposed − Other) / Other × 100").font = BOLD
r += 1
comp = [(p, f"vs. {p}") for p in ["Nearest", "Class-based (ABC)", "SAW (equal weights)",
                                   "Entropy weights", "CRITIC (fixed weights)", "Random"]]
COMP_METRICS = ["Travel distance (m/move)", "Inter-aisle load imbalance (std)", "Peak aisle fill",
                "Unassigned pallets", "Mean load x height (kg·m)"]
hdr = ["Comparison"] + COMP_METRICS
for j, h in enumerate(hdr, 1):
    c = ws.cell(r, j, h)
    c.font, c.fill = HEAD, HFILL
    c.alignment = Alignment(wrap_text=True)
ws.row_dimensions[r].height = 45
p_row = POL_ROW["Proposed (CRITIC)"]
for k, (pol, label) in enumerate(comp, 1):
    o_row = POL_ROW[pol]
    ws.cell(r + k, 1, label).font = BODY
    for j, m in enumerate(COMP_METRICS, 2):
        col = L[m]
        c = ws.cell(r + k, j, f"=IFERROR(({col}{p_row}-{col}{o_row})/{col}{o_row}*100,\"-\")")
        c.font, c.number_format = BODY, '+0.0;-0.0;0.0'
ws.cell(r + len(comp) + 2, 1, "Critical aisle-days are compared in absolute terms (Nearest 26.25% → Proposed 0%), "
                  "because a relative change from zero is undefined.").font = NOTE
widths(ws, [22] + [16] * 15)
ws.freeze_panes = "B2"

# --- Replications ---
ws = wb.create_sheet("Replications")
r1, r2, L = write_table(ws, rep_s.round(4))
ws.cell(r2 + 2, 1, "95% CI = mean ± t(0.975, n−1) · SD / √n.").font = NOTE
widths(ws, [22, 46] + [12] * 8)
ws.freeze_panes = "C2"

ws = wb.create_sheet("Replication_tests")
r1, r2, L = write_table(ws, rep_t.round(6))
ws.cell(r2 + 2, 1, "Exact two-sided Wilcoxon signed-rank test on paired replications (ties dropped, mid-ranks); "
                   "Holm correction across the six comparisons of each indicator. Rank-biserial r > 0 means "
                   "Proposed has the larger value.").font = NOTE
widths(ws, [46, 40] + [14] * 11)
ws.freeze_panes = "C2"

ws = wb.create_sheet("Replications_raw")
write_table(ws, rep_raw)
widths(ws, [8, 22] + [14] * 16)
ws.freeze_panes = "C2"

ws = wb.create_sheet("Meat_share_sensitivity")
r1, r2, L = write_table(ws, meat)
ws.cell(r2 + 2, 1, "Steps 3–8 re-run with seed 42 for each share; the warehouse layout is re-dimensioned for each "
                   "scenario (target utilisation 70%). The 50% row is the base case.").font = NOTE
widths(ws, [14, 12, 10, 12, 12, 12, 10, 10, 22] + [14] * 16)
ws.freeze_panes = "C2"

# --- Sensitivity ---
ws = wb.create_sheet("Sensitivity_ablation")
r1, r2, L = write_table(ws, sens_en)
for row in ws.iter_rows(min_row=r1, max_row=r2, min_col=3):
    for c in row:
        c.font = INPUT
start = len(sens_en.columns) + 2
metrics_pct = ["Travel distance (m/move)", "Inter-aisle load imbalance (std)", "Unassigned pallets",
               "Mean load x height (kg·m)"]
for k, m in enumerate(metrics_pct):
    c = ws.cell(1, start + k, f"{m}: % change vs. baseline")
    c.font, c.fill = HEAD, HFILL
    c.alignment = Alignment(wrap_text=True, vertical="center")
    col = L[m]
    for i in range(r1, r2 + 1):
        f = ws.cell(i, start + k, f"=IFERROR(({col}{i}-{col}${r1})/{col}${r1}*100,\"-\")")
        f.font, f.number_format = BODY, '+0.0;-0.0;0.0'
ws.cell(r2 + 2, 1, "Sensitivity: one parameter changed at a time (one-at-a-time). Ablation: one component "
                   "removed at a time; remaining CRITIC weights are recomputed.").font = NOTE
widths(ws, [14, 42] + [15] * (len(sens_en.columns) - 2) + [3] + [18] * 4)
ws.column_dimensions[get_column_letter(start - 1)].width = 3
ws.freeze_panes = "C2"

# --- CRITIC ---
ws = wb.create_sheet("CRITIC_weights")
r1, r2, L = write_table(ws, crit.round(3), index=True, index_label="Statistic")
ws.cell(r2 + 2, 1, "Weights are recomputed at every putaway decision from the candidate-slot decision "
                   "matrix (Diakoulaki et al., 1995): C_j = σ_j · Σ_k (1 − r_jk), w_j = C_j / Σ C_j. "
                   "Statistics over a random 2% sample of post-warm-up decisions.").font = NOTE
widths(ws, [24] + [20] * 5)

# --- Compatibility ---
ws = wb.create_sheet("Compatibility_matrix")
write_table(ws, cm, index=True, index_label="Group (1 = may be adjacent, 0 = must not)")
ws.cell(12, 1, "Adjacent = same rack column at any level, or ±1 slot on the same level, within an aisle. "
               "The §3-302.11(A)(1)(d) exemption for frozen packaged foods is not applied (conservative).").font = NOTE
widths(ws, [38] + [17] * 8)

ws = wb.create_sheet("Compatibility_basis")
write_table(ws, cb)
widths(ws, [20, 20, 14, 90])

# --- Family & occupancy ---
ws = wb.create_sheet("Family_summary")
r1, r2, L = write_table(ws, fam)
for i in range(r1, r2 + 1):
    ws[f"{L['Share of total demand volume']}{i}"].number_format = "0.0%"
    ws[f"{L['Median CV of daily demand']}{i}"].number_format = "0.00"
ws.cell(r2 + 1, 1, "Total").font = BOLD
c = ws.cell(r2 + 1, 2, f"=SUM(B{r1}:B{r2})"); c.font = BOLD
c = ws.cell(r2 + 1, 3, f"=SUM(C{r1}:C{r2})"); c.font, c.number_format = BOLD, "0.0%"
ws.cell(r2 + 3, 1, "Population after removing intermittent SKUs (sold on < 50% of days). "
                   "The study sample (152 SKUs) was drawn by stratified sampling (family × ABC class).").font = NOTE
widths(ws, [18, 20, 20, 20])

ws = wb.create_sheet("Occupancy_daily")
r1, r2, L = write_table(ws, occ)
ws.cell(1, 6, "Statistic").font = BOLD
for j, z in enumerate(["B", "C", "D"], 7):
    ws.cell(1, j, f"={z}1").font = BOLD
for k, (lab, fn) in enumerate([("Mean", "AVERAGE"), ("Max", "MAX"), ("Min", "MIN")], 2):
    ws.cell(k, 6, lab).font = BODY
    for j, z in enumerate(["B", "C", "D"], 7):
        c = ws.cell(k, j, f"={fn}({z}{r1}:{z}{r2})")
        c.font, c.number_format = BODY, "0.0"
widths(ws, [12, 16, 16, 16, 3, 12, 22, 22, 22])
ws.freeze_panes = "A2"

wb.save(OUT / "FrostFlow_results_EN.xlsx")

print("Đã tạo thư mục PAPER_EN/:")
for f in sorted(OUT.rglob("*")):
    if f.is_file():
        print("  -", f.relative_to(OUT))
