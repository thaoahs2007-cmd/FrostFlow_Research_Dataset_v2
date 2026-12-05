from pathlib import Path
import json
import os
import time
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
P = pd.read_csv(BASE / "pallet_flows.csv")
sku = pd.read_csv(BASE / "sku_master.csv").set_index("item_nbr")
layout = json.load(open(BASE / "warehouse_layout.json", encoding="utf-8"))
comp = json.load(open(BASE / "compatibility.json", encoding="utf-8"))
L = pd.DataFrame(layout["locations"])

# ---------- 1. Tham số (theo tài liệu thiết kế; GIẢ ĐỊNH xem bảng nguồn) ----------
WARMUP_DAYS = 28            # phải khớp gen_flows.py
BLOCKED_FRAC = 0.02         # 2% ô đang khóa/bảo trì (bộ lọc trạng thái ô)
VERT_FACTOR = 1.0           # 1 m nâng hạ = 1 m di chuyển ngang
YELLOW = layout["meta"]["fill_thresholds"]["yellow"]   # 0.80
RED = layout["meta"]["fill_thresholds"]["red"]         # 0.90
YELLOW_FACTOR = 0.5         # S3 x 0.5 nếu mức đầy sau khi cất vượt ngưỡng vàng
D_MAX_DAYS = 30             # mốc hạn dài nhất trong công thức FEFO
U_FEFO, U_FREQ = 0.6, 0.4   # trọng số độ gấp U = 0,6·FEFO + 0,4·Tần suất
SEED = int(os.environ.get("FF_SEED", 42))   # seed (đổi khi chạy lặp, xem replications.py)
# Thứ tự chạy: PROPOSED phải chạy trước CRITIC_STATIC (lấy trọng số CRITIC trung bình của PROPOSED)
POLICIES = ["RANDOM", "NEAREST", "ABC_CLASS", "SAW_EQUAL", "ENTROPY", "PROPOSED", "CRITIC_STATIC"]
if os.environ.get("FF_POLICIES"):           # chạy một phần chính sách (dùng khi chạy lặp)
    POLICIES = [p for p in POLICIES if p in os.environ["FF_POLICIES"].split(",")]
LOG_FRAC = float(os.environ.get("FF_LOG_FRAC", 0.02))   # tỷ lệ quyết định được ghi log trọng số CRITIC (hiệu chỉnh: 1.0)
# Cách tính trọng số mặc định của từng chính sách MCDM; có thể ghi đè bằng params["weighting"]
# ("equal" | "entropy" | "critic" | "static") và params["red_on"] (True/False) – dùng cho thiết kế giai thừa (factorial)
DEFAULT_WEIGHTING = {"SAW_EQUAL": "equal", "ENTROPY": "entropy", "PROPOSED": "critic", "CRITIC_STATIC": "static"}
RED_POLICIES = ("PROPOSED", "ENTROPY", "CRITIC_STATIC")      # chính sách mặc định có luật tránh dãy đỏ
URGENT_U = 0.5             # pallet "gấp" (độ gấp U >= 0,5) -> chỉ số quãng đường hàng gấp
VERY_URGENT_U = 0.8        # pallet "rất gấp" (U >= 0,8)

# ---------- 2. Chuẩn bị dữ liệu ô kệ ----------
rng0 = np.random.default_rng(SEED)
L["blocked"] = rng0.random(len(L)) < BLOCKED_FRAC
L["dist"] = L.x + L.y + VERT_FACTOR * L.z
L["aisle_key"] = L.zone + L.aisle.astype(str)
aisle_keys = list(dict.fromkeys(L.aisle_key))
L["aid"] = L.aisle_key.map({k: i for i, k in enumerate(aisle_keys)})
n_levels = L.level.max()
h = ((L.level - 1) / (n_levels - 1)).to_numpy()            # 0 = tầng sàn, 1 = tầng cao nhất
d_max = L.groupby("zone").dist.transform("max").to_numpy()
prox = 1 - L.dist.to_numpy() / d_max                         # P = 1 - d/d_max
dist = L.dist.to_numpy(); zpos = L.z.to_numpy()
max_m3 = L.max_m3.to_numpy(); max_kg = L.max_kg.to_numpy()
aid = L.aid.to_numpy(); blocked = L.blocked.to_numpy()
A_cap_m3 = np.bincount(aid, max_m3); A_cap_kg = np.bincount(aid, max_kg)

# ô liền kề: cùng cột (mọi tầng) hoặc cùng tầng lệch 1 ô, trong cùng dãy
rule = comp["neighbor_rule"]
key = {(r.zone, r.aisle, r.level, r.slot): i for i, r in enumerate(L.itertuples())}
nb = []
for r in L.itertuples():
    ids = [key[(r.zone, r.aisle, lv, r.slot)] for lv in range(1, n_levels + 1) if lv != r.level]
    for ds in (-rule["horizontal_offset"], rule["horizontal_offset"]):
        if (r.zone, r.aisle, r.level, r.slot + ds) in key:
            ids.append(key[(r.zone, r.aisle, r.level, r.slot + ds)])
    nb.append(ids)
NB = np.full((len(L), max(map(len, nb))), -1)
for i, ids in enumerate(nb):
    NB[i, :len(ids)] = ids

G = {g: i for i, g in enumerate(comp["groups"])}
EMPTY = len(G)
COMP = np.ones((len(G), len(G) + 1), bool)                   # cột cuối = ô trống
COMP[:, :len(G)] = np.array(comp["matrix"], bool)
zone_slots = {z: np.where(L.zone.to_numpy() == z)[0] for z in "ABC"}

# ---------- 3. Dữ liệu pallet ----------
P["gid"] = P.group.map(G)
N_XDOCK = int(((P.depart_day == P.arrive_day) & (P.arrive_day >= WARMUP_DAYS)).sum())
P = P[P.depart_day > P.arrive_day].copy()                    # đến-đi cùng ngày: xuất thẳng
f_month = sku.pallets_per_day * 30                           # số pallet xuất / tháng của SKU
F_MAX = f_month.quantile(0.95)
P["freq"] = (P.item_nbr.map(f_month) / F_MAX).clip(upper=1)

# ABC_CLASS (class-based storage): mỗi khu chia ô theo khoảng cách thành 3 vùng A/B/C,
# kích thước vùng tỷ lệ với số pallet-ngày lưu kho của từng lớp ABC trong khu đó.
P["abc"] = P.item_nbr.map(sku.abc)
CLS = {"A": 0, "B": 1, "C": 2}
P["cls"] = P.abc.map(CLS)
region = np.zeros(len(L), int)
for z, idx in zone_slots.items():
    q = P[P.zone == z]
    share = ((q.depart_day - q.arrive_day).groupby(q.cls).sum().reindex([0, 1, 2], fill_value=0))
    cut = np.round(np.cumsum(share.to_numpy()) / share.sum() * len(idx)).astype(int)
    order = idx[np.argsort(dist[idx], kind="stable")]       # gần cửa -> xa cửa
    for k, (lo, hi) in enumerate(zip(np.r_[0, cut[:-1]], cut)):
        region[order[lo:hi]] = k
REGION_ORDER = {0: [0, 1, 2], 1: [1, 2, 0], 2: [2, 1, 0]}   # hết chỗ vùng mình -> vùng kế tiếp

def entropy_w(S):
    """Trọng số Entropy (Shannon) trên ma trận điểm S (n x m, 0..1) – dùng cho chính sách ENTROPY."""
    n, m = S.shape
    if n < 3:
        return np.full(m, 1 / m)
    col = S.sum(axis=0)
    p = np.where(col > 0, S / np.where(col > 0, col, 1), 1 / n)
    with np.errstate(invalid="ignore", divide="ignore"):
        e = -np.nansum(np.where(p > 0, p * np.log(p), 0), axis=0) / np.log(n)
    d = 1 - e
    return d / d.sum() if d.sum() > 1e-12 else np.full(m, 1 / m)

def critic(S):
    """Trọng số CRITIC (Diakoulaki et al., 1995) trên ma trận điểm S (n x m, 0..1)."""
    sd = S.std(axis=0)
    if S.shape[0] < 3 or np.all(sd == 0):
        return np.full(S.shape[1], 1 / S.shape[1])
    with np.errstate(invalid="ignore", divide="ignore"):
        R = np.nan_to_num(np.corrcoef(S, rowvar=False))
    c = sd * (1 - R).sum(axis=0)
    return c / c.sum() if c.sum() > 0 else np.full(S.shape[1], 1 / S.shape[1])

# ---------- 4. Mô phỏng ----------
T = int(P.depart_day.max())
arr = P.sort_values(["arrive_day", "pallet_id"]).groupby("arrive_day")
dep = P.groupby("depart_day")
zone_of = np.array([k[0] for k in aisle_keys])
DEFAULT = {"yellow": YELLOW, "red": RED, "yellow_factor": YELLOW_FACTOR,
           "d_max_days": D_MAX_DAYS, "u_fefo": U_FEFO, "red_rule": True,
           "drop": []}                     # drop: danh sách tiêu chí bỏ ra (0..4) khi phân tích loại bỏ
STATIC_W = np.full(5, 0.2)   # được thay bằng trọng số CRITIC trung bình của PROPOSED trước khi chạy CRITIC_STATIC

def run_policy(pol, params=None, log=None, assign=None):
    """Chạy 1 chính sách. pol: RANDOM / NEAREST / SAW_EQUAL / PROPOSED. Trả về (dict chỉ số, mức đầy theo ngày)."""
    prm = {**DEFAULT, **(params or {})}
    keep_cols = [j for j in range(5) if j not in prm["drop"]]
    rng = np.random.default_rng(SEED)
    occ_g = np.full(len(L), EMPTY)
    slot_kg = np.zeros(len(L))
    A_m3 = np.zeros(len(aisle_keys)); A_kg = np.zeros(len(aisle_keys))
    where = {}
    travel, overflow, n_put, heavy, same_nb, t_dec = [], 0, 0, [], [], []
    u_list = []                                               # (độ gấp U, quãng đường cất) của từng pallet -> đo FEFO
    wm = prm.get("weighting") or DEFAULT_WEIGHTING.get(pol)          # cách tính trọng số
    red_on = (prm["red_rule"] and pol in RED_POLICIES) if prm.get("red_on") is None else bool(prm["red_on"])
    w_static = np.asarray(prm.get("static_w", STATIC_W))[keep_cols] if wm == "static" else None
    daily_fill = np.zeros((T, len(aisle_keys)))
    for t in range(T):
        if t in dep.groups:                                  # (1) giải phóng ô
            for pid in dep.get_group(t).pallet_id:
                i = where.pop(pid, None)
                if i is None:
                    continue
                A_m3[aid[i]] -= max_m3[i]; A_kg[aid[i]] -= slot_kg[i]
                occ_g[i] = EMPTY; slot_kg[i] = 0
                if t >= WARMUP_DAYS:
                    travel.append(dist[i])                   # quãng đường lấy hàng
        if t in arr.groups:                                  # (2) xếp chỗ pallet mới
            for p in arr.get_group(t).itertuples():
                t0 = time.perf_counter()
                c = zone_slots[p.zone]                       # lọc 1: đúng vùng nhiệt
                ok = ((occ_g[c] == EMPTY) & ~blocked[c]      # lọc 2: trạng thái ô
                      & (max_m3[c] >= p.m3)                  # lọc 3: thể tích
                      & (max_kg[c] >= p.kg))                 # lọc 4: tải trọng
                c = c[ok]
                if len(c):                                   # lọc 5: lây nhiễm chéo
                    nbg = np.where(NB[c] >= 0, occ_g[np.maximum(NB[c], 0)], EMPTY)
                    c = c[COMP[p.gid][nbg].all(axis=1)]
                if len(c) == 0:
                    overflow += t >= WARMUP_DAYS             # hết chỗ -> chuyển quản lý
                    continue
                a = aid[c]
                fill_after = np.maximum((A_m3[a] + max_m3[c]) / A_cap_m3[a],
                                        (A_kg[a] + p.kg) / A_cap_kg[a])
                days_left = max(p.expiry_day - t, 0)
                dmx = prm["d_max_days"]
                U = (prm["u_fefo"] * (1 - min(days_left, dmx) / dmx)
                     + (1 - prm["u_fefo"]) * p.freq)
                if pol == "RANDOM":
                    best = rng.choice(c)
                elif pol == "NEAREST":
                    best = c[np.argmin(dist[c])]
                elif pol == "ABC_CLASS":
                    for k in REGION_ORDER[p.cls]:
                        ck = c[region[c] == k]
                        if len(ck):
                            break
                    best = rng.choice(ck)
                else:
                    # --- 5 tiêu chí mềm, thang 0..1, càng lớn càng tốt ---
                    Pc = prox[c]
                    S1 = U * Pc + (1 - U) * (1 - Pc)                         # ưu tiên lấy hàng
                    nbg = np.where(NB[c] >= 0, occ_g[np.maximum(NB[c], 0)], EMPTY)
                    n_occ = (nbg != EMPTY).sum(axis=1)
                    S2 = np.where(n_occ > 0, (nbg == p.gid).sum(axis=1) / np.maximum(n_occ, 1), 0.5)
                    S3 = (1 - fill_after) * np.where(fill_after > prm["yellow"], prm["yellow_factor"], 1)
                    m = p.kg / max_kg[c]
                    S4 = 1 - m * h[c]          # tầng kệ: chỉ phạt hàng nặng ở tầng cao (đã hiệu chỉnh)
                    S5 = Pc                                                  # quãng đường
                    S = np.column_stack([S1, S2, S3, S4, S5])[:, keep_cols]
                    if red_on:
                        keep = fill_after < prm["red"]           # tránh dãy đỏ nếu còn lựa chọn
                        if keep.any():
                            c, S = c[keep], S[keep]
                    if wm == "critic":
                        w = critic(S)
                        if log is not None and t >= WARMUP_DAYS and rng.random() < LOG_FRAC:
                            log.append(w)
                    elif wm == "entropy":
                        w = entropy_w(S)
                    elif wm == "static":
                        w = w_static
                    else:
                        w = np.full(S.shape[1], 1 / S.shape[1])
                    best = c[np.argmax(S @ w)]
                t_dec.append(time.perf_counter() - t0)
                nbb = NB[best][NB[best] >= 0]                # thống kê gom nhóm
                occ_nb = occ_g[nbb][occ_g[nbb] != EMPTY]
                occ_g[best] = p.gid; slot_kg[best] = p.kg
                A_m3[aid[best]] += max_m3[best]; A_kg[aid[best]] += p.kg
                where[p.pallet_id] = best
                if assign is not None:
                    assign.append((pol, p.pallet_id, L.code[best], t))
                if t >= WARMUP_DAYS:
                    n_put += 1
                    travel.append(dist[best])                # quãng đường cất hàng
                    heavy.append(p.kg * zpos[best])
                    u_list.append((U, dist[best]))
                    if len(occ_nb):
                        same_nb.append((occ_nb == p.gid).mean())
        daily_fill[t] = np.maximum(A_m3 / A_cap_m3, A_kg / A_cap_kg)
    F = daily_fill[WARMUP_DAYS:]
    uv, dv = np.asarray(u_list).T
    res = {
        "travel_m_per_move": round(np.mean(travel), 2),
        "aisle_fill_std": round(np.mean([F[:, zone_of == z].std(axis=1).mean() for z in "ABC"]), 4),
        "max_aisle_fill": round(F.max(), 3),
        "pct_aisle_days_yellow": round(100 * ((F >= prm["yellow"]) & (F < prm["red"])).mean(), 2),
        "pct_aisle_days_red": round(100 * (F >= prm["red"]).mean(), 2),
        "overflow_pallets": overflow,
        "overflow_rate_pct": round(100 * overflow / max(n_put + overflow, 1), 3),   # % pallet cần cất mà không có ô hợp lệ
        "same_group_neighbors_pct": round(100 * np.mean(same_nb), 1),
        "kg_x_height_mean": round(np.mean(heavy), 1),
        "urgent_travel_m": round(np.mean(dv[uv >= URGENT_U]), 2),
        "nonurgent_travel_m": round(np.mean(dv[uv < URGENT_U]), 2),
        "very_urgent_travel_m": round(np.mean(dv[uv >= VERY_URGENT_U]), 2),
        "spearman_U_travel": round(np.corrcoef(pd.Series(uv).rank(), pd.Series(dv).rank())[0, 1], 3),   # Spearman = Pearson trên hạng (không cần scipy)
        "ms_per_decision": round(1000 * np.mean(t_dec), 3),
        "putaways": n_put,
    }
    return res, pd.DataFrame(F, columns=aisle_keys, index=range(WARMUP_DAYS, T))

# ---------- 5. Chạy các chính sách & lưu kết quả ----------
if __name__ == "__main__":
    results, weight_log, assign_rows = {}, [], []
    for pol in POLICIES:
        if pol == "CRITIC_STATIC":
            STATIC_W = np.mean(weight_log, axis=0)            # trọng số cố định = trung bình CRITIC
        res, F = run_policy(pol, log=weight_log if pol == "PROPOSED" else None, assign=assign_rows)
        results[pol] = res
        F.round(4).to_csv(BASE / f"aisle_fill_{pol}.csv", index_label="day")
        print(f"Xong {pol}")
    R = pd.DataFrame(results).T.rename_axis("policy")
    pd.set_option("display.width", 200)
    print("\n", R.T)
    print("\nPallet xuất thẳng (không cần xếp chỗ):", N_XDOCK)
    W = pd.DataFrame(weight_log, columns=["S1_uu_tien", "S2_gom_nhom", "S3_can_bang",
                                          "S4_tang_ke", "S5_quang_duong"])
    print("\nTrọng số CRITIC trung bình (PROPOSED):\n", W.mean().round(3).to_string())
    R.to_csv(BASE / "results_summary.csv")
    W.describe().round(3).to_csv(BASE / "critic_weights_summary.csv")
    pd.DataFrame(assign_rows, columns=["policy", "pallet_id", "location", "day"]).to_csv(
        BASE / "assignments.csv", index=False)
    print("\nĐã lưu results_summary.csv, critic_weights_summary.csv, aisle_fill_<POLICY>.csv, assignments.csv")
