from pathlib import Path
import pandas as pd
from simulate_putaway import run_policy, DEFAULT   # dùng lại đúng mô hình ở bước 9

BASE = Path(__file__).resolve().parent
COLS = ["travel_m_per_move", "aisle_fill_std", "max_aisle_fill",
        "pct_aisle_days_yellow", "pct_aisle_days_red", "overflow_pallets", "kg_x_height_mean"]

# ---------- 1. Các kịch bản ----------
# (nhóm, tên kịch bản, tham số thay đổi so với mặc định)
SCENARIOS = [("Cơ sở", "PROPOSED mặc định", {})]
# 1a. Phân tích độ nhạy: thay đổi từng tham số một (one-at-a-time)
for v in [0.3, 0.7, 1.0]:
    SCENARIOS.append(("Độ nhạy", f"yellow_factor = {v}", {"yellow_factor": v}))
for y, r in [(0.75, 0.85), (0.85, 0.95)]:
    SCENARIOS.append(("Độ nhạy", f"ngưỡng vàng/đỏ = {y}/{r}", {"yellow": y, "red": r}))
for v in [15, 60]:
    SCENARIOS.append(("Độ nhạy", f"d_max_days = {v}", {"d_max_days": v}))
for v in [0.4, 0.8]:
    SCENARIOS.append(("Độ nhạy", f"u_fefo = {v}", {"u_fefo": v}))
# 1b. Phân tích loại bỏ (ablation): bỏ từng thành phần của thuật toán
NAMES = ["S1 ưu tiên lấy hàng", "S2 gom nhóm", "S3 cân bằng tải", "S4 tầng kệ", "S5 quãng đường"]
for j, n in enumerate(NAMES):
    SCENARIOS.append(("Loại bỏ", f"bỏ {n}", {"drop": [j]}))
SCENARIOS.append(("Loại bỏ", "bỏ luật tránh dãy đỏ", {"red_rule": False}))

# ---------- 2. Chạy ----------
rows = []
for k, (grp, name, prm) in enumerate(SCENARIOS, 1):
    res, _ = run_policy("PROPOSED", prm)
    rows.append({"nhom": grp, "kich_ban": name, **{c: res[c] for c in COLS}})
    print(f"[{k:2d}/{len(SCENARIOS)}] {name}: overflow={res['overflow_pallets']}, "
          f"red={res['pct_aisle_days_red']}%, std={res['aisle_fill_std']}")

# ---------- 3. So sánh với kịch bản cơ sở ----------
R = pd.DataFrame(rows)
base = R.iloc[0]
for c in ["travel_m_per_move", "aisle_fill_std", "overflow_pallets"]:
    R[f"{c}_vs_base_%"] = (100 * (R[c] - base[c]) / base[c]).round(1)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 20)
print("\n", R[["nhom", "kich_ban"] + COLS].to_string(index=False))
R.to_csv(BASE / "sensitivity_results.csv", index=False, encoding="utf-8-sig")
print("\nĐã lưu sensitivity_results.csv")
