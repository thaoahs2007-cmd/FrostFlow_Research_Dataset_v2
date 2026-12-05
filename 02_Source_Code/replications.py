"""
Bước 10 – Chạy lặp nhiều seed (mặc định 30) và kiểm định thống kê.

Mỗi lần lặp đổi seed của các yếu tố ngẫu nhiên:
  - chia thịt đông/mát (sku_attributes.py)
  - hạn sử dụng & khối lượng pallet (sku_physical.py)
  - thời điểm nhập, phần hạn còn lại khi nhận (gen_flows.py)
  - 2% ô bị khoá, chính sách RANDOM/ABC_CLASS (simulate_putaway.py)
Giữ cố định: 152 SKU đã chọn (bước 2) và layout kho (warehouse_layout.json của seed 42),
tức là cùng một nhà kho, nhận các luồng hàng khác nhau.

Mỗi seed chạy trong thư mục con replications/seed_XX (chép code + đầu vào), chạy song song.
Kết quả:
  replications_raw.csv      : 1 dòng / (seed, chính sách)
  replications_summary.csv  : trung bình, độ lệch chuẩn, KTC 95% theo từng chính sách
  replications_tests.csv    : kiểm định Wilcoxon cặp PROPOSED với từng chính sách (hiệu chỉnh Holm)

Tuỳ chọn (biến môi trường):  FF_REPS=30  FF_WORKERS=<số nhân CPU>  FF_KEEP=1 (giữ thư mục con)
Nếu bị ngắt giữa chừng: chạy lại lệnh, các seed đã xong (replications/result_seed_XX.csv) được dùng lại.
"""
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import math
import os
import shutil
import subprocess
import sys
import time

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

N_REPS = int(os.environ.get("FF_REPS", 30))
SEEDS = list(range(1, N_REPS + 1))
WORKERS = int(os.environ.get("FF_WORKERS", max(1, (os.cpu_count() or 2))))
OUT = BASE / "replications"
SCRIPTS = ["sku_attributes.py", "sku_physical.py", "compatibility.py", "gen_flows.py",
           "simulate_putaway.py"]
INPUTS = ["sku_selected.csv", "FoodKeeper Data.json", "cold_demand_daily.csv",
          "warehouse_layout.json"]
REF = "PROPOSED"
# Chỉ số được kiểm định và hướng "tốt hơn" (-1: nhỏ hơn là tốt, +1: lớn hơn là tốt)
METRICS = {
    "pct_aisle_days_red": -1, "pct_aisle_days_yellow": -1, "overflow_pallets": -1,
    "overflow_rate_pct": -1,
    "travel_m_per_move": -1, "aisle_fill_std": -1, "max_aisle_fill": -1,
    "same_group_neighbors_pct": +1, "kg_x_height_mean": -1,
    "urgent_travel_m": -1, "very_urgent_travel_m": -1, "spearman_U_travel": -1,
}


def run_one(seed):
    """Chạy bước 3-6 và 8 cho 1 seed trong thư mục riêng; trả về bảng kết quả."""
    done = OUT / f"result_seed_{seed:02d}.csv"            # đã chạy xong seed này -> dùng lại (chạy tiếp được khi bị ngắt)
    if done.exists():
        return pd.read_csv(done)
    d = OUT / f"seed_{seed:02d}"
    d.mkdir(parents=True, exist_ok=True)
    for f in SCRIPTS + INPUTS:
        shutil.copy2(BASE / f, d / f)
    env = dict(os.environ, FF_SEED=str(seed), PYTHONIOENCODING="utf-8")
    for f in SCRIPTS:
        r = subprocess.run([sys.executable, f], cwd=d, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise RuntimeError(f"seed {seed}, {f} lỗi:\n{r.stderr[-2000:]}")
    R = pd.read_csv(d / "results_summary.csv")
    R.insert(0, "seed", seed)
    R["n_pallets"] = len(pd.read_csv(d / "pallet_flows.csv", usecols=[0]))
    R.to_csv(done, index=False)
    if not os.environ.get("FF_KEEP"):
        shutil.rmtree(d, ignore_errors=True)
    return R


# ---------- Thống kê (không cần scipy) ----------
def t_quantile(p, df):
    """Phân vị phân phối t (dùng scipy nếu có, nếu không dùng khai triển Cornish-Fisher)."""
    try:
        from scipy import stats
        return float(stats.t.ppf(p, df))
    except Exception:
        # phân vị chuẩn (Acklam) rồi hiệu chỉnh sang t
        z = _norm_ppf(p)
        g1 = (z ** 3 + z) / 4
        g2 = (5 * z ** 5 + 16 * z ** 3 + 3 * z) / 96
        g3 = (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / 384
        return z + g1 / df + g2 / df ** 2 + g3 / df ** 3


def _norm_ppf(p):
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    dd = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
          3.754408661907416e+00]
    if p < 0.02425:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((dd[0]*q+dd[1])*q+dd[2])*q+dd[3])*q+1)
    if p > 1 - 0.02425:
        return -_norm_ppf(1 - p)
    q = p - 0.5; r = q * q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)


def wilcoxon_exact(x, y):
    """Kiểm định Wilcoxon dấu-hạng cặp, 2 phía, phân phối chính xác
    (bỏ các cặp bằng nhau; hạng trung bình cho giá trị trùng). Trả về (n, W+, p, r)."""
    dlt = np.asarray(x, float) - np.asarray(y, float)
    dlt = dlt[np.abs(dlt) > 1e-12]
    n = len(dlt)
    if n == 0:
        return 0, 0.0, 1.0, 0.0
    ranks = pd.Series(np.abs(dlt)).rank(method="average").to_numpy()
    r2 = np.rint(ranks * 2).astype(int)                 # hạng x2 -> số nguyên
    w_plus2 = int(r2[dlt > 0].sum())
    total = int(r2.sum())
    dist = np.zeros(total + 1); dist[0] = 1.0           # phân phối tổng hạng (đếm tổ hợp dấu)
    for r in r2:
        dist[r:] = dist[r:] + dist[:-r].copy()
    dist /= dist.sum()
    cdf = np.cumsum(dist)
    p_low = cdf[w_plus2]
    p_high = 1 - (cdf[w_plus2 - 1] if w_plus2 > 0 else 0.0)
    p = min(1.0, 2 * min(p_low, p_high))
    rbc = (2 * w_plus2 - total) / total                 # hệ số tương quan hạng-hai dãy
    return n, w_plus2 / 2, p, rbc


def holm(pvals):
    p = np.asarray(pvals, float); m = len(p)
    order = np.argsort(p); adj = np.empty(m); run = 0.0
    for k, i in enumerate(order):
        run = max(run, (m - k) * p[i]); adj[i] = min(1.0, run)
    return adj


def add_rate(raw):
    """Tỉ lệ pallet tràn (%) = tràn / (xếp được + tràn); tự suy ra nếu bảng cũ chưa có cột."""
    raw = raw.copy()
    if "overflow_rate_pct" not in raw:
        raw["overflow_rate_pct"] = (100 * raw.overflow_pallets / (raw.putaways + raw.overflow_pallets)).round(3)
    return raw


def summarise(raw):
    raw = add_rate(raw)
    pols = list(dict.fromkeys(raw.policy))
    rows = []
    for pol in pols:
        g = raw[raw.policy == pol]
        for m in list(METRICS) + ["ms_per_decision", "putaways"]:
            v = g[m].to_numpy(float); n = len(v)
            mean, sd = v.mean(), v.std(ddof=1) if n > 1 else 0.0
            half = t_quantile(0.975, n - 1) * sd / math.sqrt(n) if n > 1 else 0.0
            rows.append({"policy": pol, "metric": m, "n": n, "mean": mean, "sd": sd,
                         "ci95_low": mean - half, "ci95_high": mean + half,
                         "median": np.median(v), "min": v.min(), "max": v.max()})
    S = pd.DataFrame(rows)
    tests = []
    for m, sign in METRICS.items():
        block = []
        for pol in pols:
            if pol == REF:
                continue
            a = raw[raw.policy == REF].set_index("seed")[m]
            b = raw[raw.policy == pol].set_index("seed")[m].reindex(a.index)
            n, w, p, r = wilcoxon_exact(a, b)
            diff = (a - b).to_numpy(float)
            better = ((sign * diff) > 1e-12).sum()
            block.append({"metric": m, "comparison": f"{REF} vs {pol}", "n_pairs": n,
                          "mean_diff": diff.mean(), "median_diff": np.median(diff),
                          "W_plus": w, "p_value": p, "rank_biserial_r": r,
                          f"seeds_{REF}_better": int(better), "seeds_total": len(diff)})
        adj = holm([b_["p_value"] for b_ in block])
        for b_, pa in zip(block, adj):
            b_["p_holm"] = pa
            b_["significant_0.05"] = bool(pa < 0.05)
        tests += block
    return S, pd.DataFrame(tests)


if __name__ == "__main__":
    t0 = time.time()
    OUT.mkdir(exist_ok=True)
    print(f"Chạy {N_REPS} seed với {WORKERS} tiến trình song song "
          f"(mỗi seed ~1 phút/nhân CPU)...", flush=True)
    parts = []
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(run_one, s): s for s in SEEDS}
        for k, f in enumerate(as_completed(futs), 1):
            parts.append(f.result())
            print(f"  xong seed {futs[f]:>2}  ({k}/{N_REPS}, {time.time() - t0:.0f} s)", flush=True)
    raw = pd.concat(parts).sort_values(["seed"]).reset_index(drop=True)
    order = {p: i for i, p in enumerate(dict.fromkeys(parts[0].policy))}
    raw = raw.sort_values(["seed", "policy"], key=lambda s: s.map(order) if s.name == "policy" else s)
    raw = add_rate(raw)
    raw.to_csv(BASE / "replications_raw.csv", index=False)
    S, T = summarise(raw)
    S.round(4).to_csv(BASE / "replications_summary.csv", index=False)
    T.round(6).to_csv(BASE / "replications_tests.csv", index=False)
    if not os.environ.get("FF_KEEP"):
        shutil.rmtree(OUT, ignore_errors=True)
    pd.set_option("display.width", 200)
    piv = S.pivot(index="metric", columns="policy", values="mean")[list(order)]
    print("\nTrung bình qua", N_REPS, "seed:\n", piv.round(2).to_string())
    print("\nKiểm định PROPOSED vs chính sách khác (p đã hiệu chỉnh Holm):")
    print(T.pivot(index="metric", columns="comparison", values="p_holm").round(4).to_string())
    print(f"\nĐã lưu replications_raw.csv, replications_summary.csv, replications_tests.csv "
          f"({time.time() - t0:.0f} s)")
