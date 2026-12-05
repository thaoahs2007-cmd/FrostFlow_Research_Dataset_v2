from pathlib import Path
import json
import os
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
sku = pd.read_csv(BASE / "sku_master.csv").set_index("item_nbr")
daily = pd.read_csv(BASE / "cold_demand_daily.csv", parse_dates=["date"])
SEED = int(os.environ.get("FF_SEED", 42))   # seed (đổi khi chạy lặp, xem replications.py)
rng = np.random.default_rng(SEED)
ORIG_COLS = list(pd.read_csv(BASE / "sku_master.csv", nrows=0).columns[:22])  # 22 cột từ sku_physical.py

# ---------- 1. Tham số (GIẢ ĐỊNH, xem bảng nguồn) ----------
REVIEW_DAYS = {"A": 7, "B": 2, "C": 2}   # chu kỳ đặt hàng theo khu (ngày)
LEAD_DAYS = 1                  # thời gian giao hàng (ngày)
Z_SERVICE = 1.65               # mức phục vụ 95%
SHELF_CAP = 0.5                # chu kỳ không vượt quá 50% hạn sử dụng
REMAIN_MIN, REMAIN_MAX = 0.8, 1.0   # tỷ lệ hạn còn lại khi nhận (so với giá trị FoodKeeper)
WARMUP_DAYS = 28               # bỏ qua khi tính chỉ số
MIN_M3_FRAC = 0.3              # pallet lẻ vẫn chiếm ít nhất 30% thể tích pallet đầy

# nhu cầu thực tế: ma trận ngày x SKU
D = (daily[daily.item_nbr.isin(sku.index)]
     .pivot_table(index="date", columns="item_nbr", values="unit_sales", fill_value=0)
     .reindex(columns=sku.index, fill_value=0))
dates = D.index
T = len(dates)

# chính sách (R, S): chu kỳ R và mức đặt hàng tối đa S (đơn vị)
sku = sku.drop(columns=[c for c in sku.columns if c not in ORIG_COLS], errors="ignore")
sku["R_days"] = [max(1, min(REVIEW_DAYS[z], int(SHELF_CAP * sl)))
                 for z, sl in zip(sku.zone, sku.shelf_life_days)]
R = sku.R_days
S = (sku.mean_daily * (R + LEAD_DAYS)
     + Z_SERVICE * sku.std_daily * np.sqrt(R + LEAD_DAYS)).round()
sku["S_units"] = S

pallets, lost = [], {i: 0.0 for i in sku.index}
pid = 0

def make_pallets(item, units, day):
    """Chia 1 lô hàng thành các pallet, trả về list pallet (dict)."""
    global pid
    s = sku.loc[item]
    remain = rng.uniform(REMAIN_MIN, REMAIN_MAX)
    expiry = day + max(1, int(round(s.shelf_life_days * remain)))
    out = []
    while units > 0:
        u = min(units, s.units_per_pallet)
        frac = u / s.units_per_pallet
        pid += 1
        out.append({"pallet_id": f"P{pid:06d}", "item_nbr": item, "zone": s.zone,
                    "group": s.group, "arrive_day": day, "units": int(u),
                    "kg": round(u * s.unit_kg, 1),
                    "m3": round(s.pallet_m3 * max(frac, MIN_M3_FRAC), 3),
                    "expiry_day": expiry, "depart_day": None, "depart_reason": None,
                    "left": u})
        units -= u
    return out

# ---------- 2. Mô phỏng tồn kho từng SKU (không phụ thuộc chính sách xếp chỗ) ----------
for item in sku.index:
    r, s_lvl = int(R[item]), S[item]
    offset = int(rng.integers(0, r))          # lệch ngày đặt hàng giữa các SKU
    on_hand = make_pallets(item, s_lvl, 0) if s_lvl > 0 else []
    for p in on_hand:                          # tồn đầu kỳ: hạn còn lại ngẫu nhiên
        p["arrive_day"] = 0
    pipeline = {}                              # ngày đến -> số đơn vị
    dem = D[item].to_numpy()
    for t in range(T):
        if t in pipeline:                      # (a) nhận hàng
            on_hand += make_pallets(item, pipeline.pop(t), t)
        for p in on_hand:                      # (b) loại hàng đã quá hạn (vẫn bán được trong ngày hết hạn)
            if p["expiry_day"] < t and p["depart_day"] is None:
                p["depart_day"], p["depart_reason"] = t, "expired"
        pallets += [p for p in on_hand if p["depart_day"] is not None]
        on_hand = [p for p in on_hand if p["depart_day"] is None]
        need = dem[t]                          # (c) xuất hàng theo FEFO
        on_hand.sort(key=lambda p: (p["expiry_day"], p["arrive_day"]))
        for p in on_hand:
            if need <= 0:
                break
            take = min(need, p["left"])
            p["left"] -= take
            need -= take
            if p["left"] <= 0:
                p["depart_day"], p["depart_reason"] = t, "picked"
        lost[item] += need
        pallets += [p for p in on_hand if p["depart_day"] is not None]
        on_hand = [p for p in on_hand if p["depart_day"] is None]
        if t % r == offset:                    # (d) đặt hàng
            pos = sum(p["left"] for p in on_hand) + sum(pipeline.values())
            q = s_lvl - pos
            if q > 0:
                pipeline[t + LEAD_DAYS] = pipeline.get(t + LEAD_DAYS, 0) + q
    for p in on_hand:                          # còn tồn cuối kỳ
        p["depart_day"], p["depart_reason"] = T, "end"
    pallets += on_hand

P = pd.DataFrame(pallets).drop(columns="left").sort_values(["arrive_day", "pallet_id"])
P["arrive_date"] = dates[P.arrive_day.clip(upper=T - 1)].date

# ---------- 3. Kiểm tra ----------
occ = np.zeros((T, 3), int)
zidx = {"A": 0, "B": 1, "C": 2}
for a, d, z in zip(P.arrive_day, P.depart_day, P.zone):
    occ[a:d, zidx[z]] += 1                     # pallet chiếm ô từ ngày đến tới trước ngày rời
occ = pd.DataFrame(occ, index=dates, columns=list("ABC")).iloc[WARMUP_DAYS:]

print("Số pallet nhập mỗi ngày theo khu (sau warm-up):")
inb = (P[P.arrive_day >= WARMUP_DAYS].groupby(["arrive_day", "zone"]).size()
       .unstack(fill_value=0).reindex(range(WARMUP_DAYS, T), fill_value=0))
print(inb.describe().loc[["mean", "max"]].round(1))
print("\nSố pallet đang nằm trong kho theo khu (sau warm-up):")
print(occ.describe().loc[["mean", "max"]].round(1))
fam = sku.family
fill = 1 - pd.Series(lost).groupby(fam).sum() / D.sum().groupby(fam).sum()
exp_units = (P[P.depart_reason == "expired"].groupby("item_nbr").units.sum()
             .reindex(sku.index, fill_value=0))
waste = exp_units.groupby(fam).sum() / D.sum().groupby(fam).sum()
print("\nTỷ lệ đáp ứng (fill rate) và tỷ lệ hủy do hết hạn theo nhóm:")
print(pd.DataFrame({"fill_rate": fill.round(3), "waste_ratio": waste.round(3)}))
print("\nLý do rời kho:", P.depart_reason.value_counts().to_dict())

# ---------- 4. Lưu (CHỨA dữ liệu suy ra từ Favorita -> KHÔNG chia sẻ) ----------
P.to_csv(BASE / "pallet_flows.csv", index=False)
occ.to_csv(BASE / "occupancy_daily.csv")      # bảng tổng hợp -> chia sẻ được
sku.reset_index().to_csv(BASE / "sku_master.csv", index=False)
print("\nĐã lưu pallet_flows.csv:", P.shape, "| occupancy_daily.csv:", occ.shape,
      "| sku_master.csv:", sku.reset_index().shape)
