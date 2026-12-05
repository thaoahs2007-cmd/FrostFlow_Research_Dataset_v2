from pathlib import Path
import json
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
sku = pd.read_csv(BASE / "sku_master.csv")
P = pd.read_csv(BASE / "pallet_flows.csv")          # tạo bởi gen_flows.py
WARMUP_DAYS = 28                                    # phải khớp gen_flows.py

# ---------- 1. Cấu hình kệ (GIẢ ĐỊNH, xem bảng nguồn) ----------
PALLET_L, PALLET_W = 1.2, 1.0
LEVELS = [   # tầng: chiều cao thông thủy (m), tải tối đa (kg)
    {"level": 1, "clear_h": 1.8, "max_kg": 1200},
    {"level": 2, "clear_h": 1.8, "max_kg": 1000},
    {"level": 3, "clear_h": 1.6, "max_kg": 1000},
    {"level": 4, "clear_h": 1.4, "max_kg": 800},
]
SLOTS_PER_LEVEL = 8      # số ô mỗi tầng trong 1 dãy
BAY_W = 1.3              # bề rộng 1 ô (m)
AISLE_PITCH = 3.5        # khoảng cách tâm giữa 2 dãy (m)
TARGET_UTIL = 0.70       # tồn kho TRUNG BÌNH chiếm 70% số ô đặt được
for lv in LEVELS:
    lv["max_m3"] = round(PALLET_L * PALLET_W * lv["clear_h"], 2)

# ---------- 2. Số pallet nằm trong kho mỗi ngày (từ mô phỏng luồng hàng) ----------
T = int(P.depart_day.max())
P["feasible_frac"] = [np.mean([(m3 <= lv["max_m3"]) and (kg <= lv["max_kg"]) for lv in LEVELS])
                      for m3, kg in zip(P.m3, P.kg)]
assert (P.feasible_frac > 0).all(), "Có pallet không vừa tầng nào"
occ = {z: np.zeros(T) for z in "ABC"}
need = {z: np.zeros(T) for z in "ABC"}      # số ô quy đổi (pallet / tỷ lệ tầng đặt được)
for a, d, z, f in zip(P.arrive_day, P.depart_day, P.zone, P.feasible_frac):
    occ[z][a:d] += 1
    need[z][a:d] += 1 / f

# ---------- 3. Số dãy mỗi khu ----------
ZONE_INFO = sku.groupby("zone")[["zone_name", "temp_min", "temp_max"]].first()
slots_per_aisle = len(LEVELS) * SLOTS_PER_LEVEL
zones, locations, rows = [], [], []
for z in "ABC":
    o, n = occ[z][WARMUP_DAYS:], need[z][WARMUP_DAYS:]
    req = max(n.mean() / TARGET_UTIL, n.max())     # đủ cho tồn TB ở 70% và chứa được tồn đỉnh
    n_aisles = max(2, int(np.ceil(req / slots_per_aisle)))   # tối thiểu 2 dãy để cân bằng tải
    zones.append({"id": z, "name": ZONE_INFO.loc[z, "zone_name"],
                  "temp_min": int(ZONE_INFO.loc[z, "temp_min"]),
                  "temp_max": int(ZONE_INFO.loc[z, "temp_max"]),
                  "n_aisles": n_aisles, "dock": {"x": 0.0, "y": 0.0}})
    for a in range(1, n_aisles + 1):
        z_h = 0.0
        for lv in LEVELS:
            for s in range(1, SLOTS_PER_LEVEL + 1):
                locations.append({
                    "code": f"{z}{a}-T{lv['level']}-{s:02d}",
                    "zone": z, "aisle": a, "level": lv["level"], "slot": s,
                    "x": round((s - 0.5) * BAY_W, 2), "y": round((a - 1) * AISLE_PITCH, 2),
                    "z": round(z_h, 2), "max_kg": lv["max_kg"], "max_m3": lv["max_m3"]})
            z_h += lv["clear_h"] + 0.15   # cộng chiều dày thanh beam
    total = n_aisles * slots_per_aisle
    rows.append({"zone": z, "pallet_mean": round(o.mean(), 1), "pallet_max": int(o.max()),
                 "n_aisles": n_aisles, "total_slots": total,
                 "util_mean": round(o.mean() / total, 2), "util_max": round(o.max() / total, 2)})

# ---------- 4. Kiểm tra ----------
print(pd.DataFrame(rows).set_index("zone"))
print("\nTổng số ô:", len(locations), "| ví dụ:", locations[0]["code"], locations[-1]["code"])
print("\nTỷ lệ tầng đặt được theo nhóm hàng (trung bình theo pallet):")
print(P.merge(sku[["item_nbr", "family"]], on="item_nbr").groupby("family").feasible_frac.mean().round(2))
assert len({l["code"] for l in locations}) == len(locations), "Trùng mã ô"

# ---------- 5. Lưu (KHÔNG chứa dữ liệu Favorita -> chia sẻ được) ----------
layout = {
    "meta": {"pallet": [PALLET_L, PALLET_W], "slots_per_level": SLOTS_PER_LEVEL,
             "bay_w": BAY_W, "aisle_pitch": AISLE_PITCH, "target_util": TARGET_UTIL,
             "levels": LEVELS, "fill_thresholds": {"yellow": 0.80, "red": 0.90},
             "code_format": "<khu><dãy>-T<tầng>-<ô>"},
    "zones": zones,
    "locations": locations,
}
json.dump(layout, open(BASE / "warehouse_layout.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\nĐã lưu warehouse_layout.json")
