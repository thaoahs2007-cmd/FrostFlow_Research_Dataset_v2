"""
Bước 12 – Hiệu chỉnh trọng số CRITIC cố định ĐỘC LẬP (P09).

Vấn đề: ở bước 8/10, CRITIC-fixed lấy trọng số trung bình từ chính lần chạy PROPOSED
đang được đánh giá -> dùng thông tin "hậu nghiệm".
Cách xử lý: hiệu chỉnh trọng số trên 10 seed RIÊNG (101–110), không giao với 30 seed đánh giá (1–30)
và không phải seed 42; ghi log MỌI quyết định của PROPOSED; lấy trung bình theo quyết định.
Kết quả: fixed_weights.json (bị khóa, không đổi theo seed đánh giá), dùng ở bước 13.

Giữ cố định: 152 SKU, layout kho seed 42. Mỗi seed hiệu chỉnh sinh luồng pallet riêng.
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np

BASE = Path(__file__).resolve().parent
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

CAL_SEEDS = list(range(101, 111))
EVAL_SEEDS = list(range(1, 31))
assert not set(CAL_SEEDS) & set(EVAL_SEEDS) and 42 not in CAL_SEEDS
OUT = BASE / "calibration"
SCRIPTS = ["sku_attributes.py", "sku_physical.py", "compatibility.py", "gen_flows.py",
           "simulate_putaway.py", "seed_worker.py"]
INPUTS = ["sku_selected.csv", "FoodKeeper Data.json", "cold_demand_daily.csv", "warehouse_layout.json"]
CRITERIA = ["S1_priority", "S2_grouping", "S3_balance", "S4_rack_level", "S5_distance"]


def run_seed(seed):
    d = OUT / f"seed_{seed}"
    d.mkdir(parents=True, exist_ok=True)
    for f in SCRIPTS + INPUTS:
        shutil.copy2(BASE / f, d / f)
    env = dict(os.environ, FF_SEED=str(seed), FF_LOG_FRAC="1.0", PYTHONIOENCODING="utf-8")
    for f in SCRIPTS[:4]:
        r = subprocess.run([sys.executable, f], cwd=d, env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise RuntimeError(f"seed {seed}, {f} lỗi:\n{r.stderr[-2000:]}")
    r = subprocess.run([sys.executable, "seed_worker.py", "calib"], cwd=d, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"seed {seed}, hiệu chỉnh lỗi:\n{r.stderr[-2000:]}")
    out = json.load(open(d / "calib_out.json"))
    shutil.rmtree(d, ignore_errors=True)
    return out


if __name__ == "__main__":
    t0 = time.time()
    OUT.mkdir(exist_ok=True)
    workers = int(os.environ.get("FF_WORKERS", max(1, os.cpu_count() or 2)))
    print(f"Hiệu chỉnh trên seed {CAL_SEEDS[0]}–{CAL_SEEDS[-1]} ({workers} tiến trình)...", flush=True)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        parts = list(ex.map(run_seed, CAL_SEEDS))
    n = sum(p["n"] for p in parts)
    total = np.sum([p["sum"] for p in parts], axis=0)
    w = total / n
    assert abs(w.sum() - 1) < 1e-9
    per_seed = {p["seed"]: (np.array(p["sum"]) / p["n"]).round(4).tolist() for p in parts}
    json.dump({"weights": w.tolist(), "criteria": CRITERIA, "calibration_seeds": CAL_SEEDS,
               "evaluation_seeds": EVAL_SEEDS, "n_decisions": int(n),
               "per_seed_mean_weights": per_seed,
               "note": "Mean CRITIC weights over every post-warm-up decision of the Proposed policy on "
                       "calibration seeds only; frozen before evaluation on seeds 1-30."},
              open(BASE / "fixed_weights.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    shutil.rmtree(OUT, ignore_errors=True)
    print(f"{n} quyết định. Trọng số cố định (hiệu chỉnh độc lập):")
    for c, v in zip(CRITERIA, w):
        print(f"  {c:15s} {v:.4f}")
    print(f"Đã lưu fixed_weights.json ({time.time() - t0:.0f} s)")
