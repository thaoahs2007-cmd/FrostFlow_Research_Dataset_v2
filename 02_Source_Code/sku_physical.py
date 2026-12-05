from pathlib import Path
import json
import os
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
sku = pd.read_csv(BASE / "sku_attributes.csv")
SEED = int(os.environ.get("FF_SEED", 42))   # seed (đổi khi chạy lặp, xem replications.py)
rng = np.random.default_rng(SEED)

# ---------- 1. Tách nhóm thịt sống (Food Code §3-302.11(A)(2)) ----------
sku.loc[sku.family == "MEATS", "group"] = "THIT_DO"
sku.loc[sku.family == "POULTRY", "group"] = "GIA_CAM"

# ---------- 2. Hạn sử dụng từ FoodKeeper ----------
fk = json.load(open(BASE / "FoodKeeper Data.json", encoding="utf-8"))
sheets = {s["name"]: s["data"] for s in fk["sheets"]}
P = pd.DataFrame([{k: v for c in r for k, v in c.items()} for r in sheets["Product"]])
UNIT_DAYS = {"Days": 1, "Weeks": 7, "Months": 30, "Years": 365}

def fk_days(row, kind):
    """Số ngày bảo quản tối đa (Refrigerate hoặc Freeze) của 1 sản phẩm FoodKeeper."""
    best = None
    for pre in ("", "DOP_"):
        mx, mn, met = row.get(f"{pre}{kind}_Max"), row.get(f"{pre}{kind}_Min"), row.get(f"{pre}{kind}_Metric")
        v = mx if pd.notna(mx) else mn
        if pd.notna(v) and met in UNIT_DAYS:
            best = max(best or 0, v * UNIT_DAYS[met])
    return best

P["ref_days"] = P.apply(lambda r: fk_days(r, "Refrigerate"), axis=1)
P["frz_days"] = P.apply(lambda r: fk_days(r, "Freeze"), axis=1)
P["is_egg"] = P.Name.str.contains("Egg", case=False, na=False)

FK_CATEGORY = {   # family -> Category_ID trong FoodKeeper
    "MEATS": [10], "POULTRY": [15], "SEAFOOD": [20, 21], "DAIRY": [7],
    "DELI": [25], "FROZEN FOODS": [8], "PRODUCE": [18, 19],
}
def pool(family, zone):
    col = "frz_days" if zone == "A" else "ref_days"
    if family == "EGGS":                       # dùng 'Eggs in shell' (ID 21)
        return P.loc[P.ID == 21, col].dropna().to_numpy()
    q = P[P.Category_ID.isin(FK_CATEGORY[family])]
    if family == "DAIRY":
        q = q[~q.is_egg]
    return q[col].dropna().to_numpy()

# mỗi SKU lấy ngẫu nhiên 1 giá trị trong danh mục FoodKeeper tương ứng (seed = SEED, mặc định 42)
sku["shelf_life_days"] = [int(rng.choice(pool(f, z))) for f, z in zip(sku.family, sku.zone)]

# ---------- 3. Thuộc tính pallet (GIẢ ĐỊNH, xem bảng nguồn) ----------
UNIT_KG = {      # khối lượng 1 đơn vị bán lẻ (unit_sales) -> kg
    "PRODUCE": 1.0, "DAIRY": 1.0, "DELI": 0.5, "EGGS": 1.8,
    "MEATS": 1.0, "POULTRY": 1.5, "SEAFOOD": 0.5, "FROZEN FOODS": 0.8,
}
PALLET_KG = {    # khối lượng hàng danh định trên 1 pallet (kg)
    "PRODUCE": 500, "DAIRY": 700, "DELI": 400, "EGGS": 450,
    "MEATS": 700, "POULTRY": 650, "SEAFOOD": 600, "FROZEN FOODS": 550,
}
PALLET_H = {     # chiều cao hàng trên pallet (m)
    "PRODUCE": 1.6, "DAIRY": 1.4, "DELI": 1.3, "EGGS": 1.5,
    "MEATS": 1.2, "POULTRY": 1.3, "SEAFOOD": 1.2, "FROZEN FOODS": 1.4,
}
PALLET_L, PALLET_W, PALLET_MAX_KG = 1.2, 1.0, 1000   # pallet ISO 1200x1000 mm
CV_WEIGHT = 0.15                                      # độ biến thiên khối lượng giữa các SKU

w = sku.family.map(PALLET_KG) * rng.lognormal(0, CV_WEIGHT, len(sku))
sku["pallet_kg"] = w.clip(upper=PALLET_MAX_KG).round(0)
sku["pallet_m3"] = (PALLET_L * PALLET_W * sku.family.map(PALLET_H)).round(2)
sku["unit_kg"] = sku.family.map(UNIT_KG)
sku["units_per_pallet"] = (sku.pallet_kg / sku.unit_kg).round(0).astype(int)
sku["pallets_per_day"] = sku.mean_daily / sku.units_per_pallet

# ---------- 4. Kiểm tra ----------
assert sku[["shelf_life_days", "pallet_kg", "units_per_pallet"]].notna().all().all()
summary = sku.groupby(["zone", "family"]).agg(
    n_sku=("item_nbr", "count"),
    shelf_life_median=("shelf_life_days", "median"),
    pallet_kg_mean=("pallet_kg", "mean"),
    pallets_per_day=("pallets_per_day", "sum"),
).round(1)
print(summary)
print("\nPallet xuất/ngày theo khu:")
print(sku.groupby("zone_name").pallets_per_day.sum().round(1))
print("Tổng:", round(sku.pallets_per_day.sum(), 1), "pallet/ngày")
print("\nNhóm lây nhiễm:", sorted(sku.group.unique()))

sku.to_csv(BASE / "sku_master.csv", index=False)
print("\nĐã lưu sku_master.csv:", sku.shape)
