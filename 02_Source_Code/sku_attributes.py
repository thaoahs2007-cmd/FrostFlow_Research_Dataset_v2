from pathlib import Path
import os
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
sku = pd.read_csv(BASE / "sku_selected.csv")
assert {"family", "abc"} <= set(sku.columns), "sku_selected.csv thiếu cột family/abc -> chạy lại sku_profile.py"

# ---- 1. Bảng ánh xạ (GIẢ ĐỊNH MÔ HÌNH, nhóm cần trích nguồn FDA/FoodKeeper) ----
ZONE_INFO = {   # mã khu: (tên, nhiệt độ min, max)
    "A": ("Đông lạnh", -25, -18),
    "B": ("Lạnh",        0,   4),
    "C": ("Mát",         8,  12),
}
ZONE_BY_FAMILY = {
    "FROZEN FOODS": "A", "SEAFOOD": "A",
    "DAIRY": "B", "DELI": "B", "EGGS": "B",
    "PRODUCE": "C",
    # MEATS, POULTRY: chia đôi Đông/Lạnh ở bước 2
}
GROUP_BY_FAMILY = {   # nhóm lây nhiễm chéo, dùng cho ma trận tương thích
    "FROZEN FOODS": "DONG_LANH_DONG_GOI",
    "SEAFOOD": "HAI_SAN_SONG",
    "MEATS": "THIT_SONG", "POULTRY": "THIT_SONG",
    "DAIRY": "SUA", "EGGS": "TRUNG",
    "DELI": "AN_LIEN",
    "PRODUCE": "RAU_QUA",
}
SHARE_MEAT_FROZEN = float(os.environ.get("FF_MEAT_FROZEN", 0.5))   # tỷ lệ SKU thịt/gia cầm trữ đông -> đưa vào phân tích độ nhạy

# ---- 2. Gán khu nhiệt ----
sku["zone"] = sku.family.map(ZONE_BY_FAMILY)
SEED = int(os.environ.get("FF_SEED", 42))   # seed (đổi khi chạy lặp, xem replications.py)
rng = np.random.default_rng(SEED)
for (fam, abc), g in sku[sku.family.isin(["MEATS", "POULTRY"])].groupby(["family", "abc"]):
    ids = g.index.to_numpy().copy()
    rng.shuffle(ids)
    k = round(len(ids) * SHARE_MEAT_FROZEN)
    sku.loc[ids[:k], "zone"] = "A"
    sku.loc[ids[k:], "zone"] = "B"

sku["zone_name"] = sku.zone.map(lambda z: ZONE_INFO[z][0])
sku["temp_min"]  = sku.zone.map(lambda z: ZONE_INFO[z][1])
sku["temp_max"]  = sku.zone.map(lambda z: ZONE_INFO[z][2])
sku["group"]     = sku.family.map(GROUP_BY_FAMILY)

# ---- 3. Kiểm tra ----
assert sku.zone.notna().all() and sku.group.notna().all(), "Có SKU chưa được gán khu/nhóm"
print("Số SKU theo nhóm hàng × khu:")
print(pd.crosstab(sku.family, sku.zone, margins=True))
print("\nTỷ trọng lượng xuất theo khu:")
print((sku.groupby("zone_name").total.sum() / sku.total.sum()).round(3))

sku.to_csv(BASE / "sku_attributes.csv", index=False)
print("\nĐã lưu sku_attributes.csv:", sku.shape)