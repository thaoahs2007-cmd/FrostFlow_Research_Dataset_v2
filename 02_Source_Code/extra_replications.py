"""
Bước 13 – Các thí nghiệm bổ sung trên 30 seed (1–30), cùng luồng pallet với bước 10:
  P03  thiết kế giai thừa 4 (trọng số: Equal / Entropy / CRITIC-fixed / CRITIC-dynamic) x 2 (luật dãy đỏ ON/OFF)
  P07  ablation nhiều seed: bỏ từng tiêu chí S1..S5 và bỏ luật dãy đỏ
  P09  CRITIC-fixed hiệu chỉnh độc lập (fixed_weights.json từ bước 12)
Mỗi seed chạy trong thư mục riêng extra_replications/seed_XX, chạy song song; nếu bị ngắt, chạy lại sẽ làm tiếp.
Sau khi xong gọi extra_analysis.py để tính thống kê và kiểm định.

Kết quả: extra_raw.csv (1 dòng / (seed, cấu hình)) rồi factorial_*.csv, ablation_*.csv, precal_*.csv.
Biến môi trường: FF_REPS=30  FF_WORKERS=<số nhân CPU>  FF_KEEP=1
"""
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import os
import shutil
import subprocess
import sys
import time

import pandas as pd

BASE = Path(__file__).resolve().parent
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

N_REPS = int(os.environ.get("FF_REPS", 30))
SEEDS = list(range(1, N_REPS + 1))
WORKERS = int(os.environ.get("FF_WORKERS", max(1, os.cpu_count() or 2)))
OUT = BASE / "extra_replications"
STEPS = ["sku_attributes.py", "sku_physical.py", "compatibility.py", "gen_flows.py"]
SCRIPTS = STEPS + ["simulate_putaway.py", "seed_worker.py"]
INPUTS = ["sku_selected.csv", "FoodKeeper Data.json", "cold_demand_daily.csv",
          "warehouse_layout.json", "fixed_weights.json"]


def run_one(seed):
    done = OUT / f"result_seed_{seed:02d}.csv"
    if done.exists():
        return pd.read_csv(done)
    d = OUT / f"seed_{seed:02d}"
    d.mkdir(parents=True, exist_ok=True)
    for f in SCRIPTS + INPUTS:
        shutil.copy2(BASE / f, d / f)
    env = dict(os.environ, FF_SEED=str(seed), PYTHONIOENCODING="utf-8")
    for f in STEPS + ["seed_worker.py extra"]:
        cmd = [sys.executable] + f.split()
        r = subprocess.run(cmd, cwd=d, env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise RuntimeError(f"seed {seed}, {f} lỗi:\n{r.stderr[-2000:]}")
    R = pd.read_csv(d / "extra_out.csv")
    R.to_csv(done, index=False)
    if not os.environ.get("FF_KEEP"):
        shutil.rmtree(d, ignore_errors=True)
    return R


if __name__ == "__main__":
    t0 = time.time()
    if not (BASE / "fixed_weights.json").exists():
        sys.exit("Thiếu fixed_weights.json: chạy bước 12 trước (python calibrate_fixed.py).")
    OUT.mkdir(exist_ok=True)
    print(f"Chạy {N_REPS} seed x 12 cấu hình bổ sung với {WORKERS} tiến trình "
          f"(~15–30 phút tuỳ máy)...", flush=True)
    parts = []
    with ProcessPoolExecutor(max_workers=WORKERS) as ex:
        futs = {ex.submit(run_one, s): s for s in SEEDS}
        for k, f in enumerate(as_completed(futs), 1):
            parts.append(f.result())
            print(f"  xong seed {futs[f]:>2}  ({k}/{N_REPS}, {time.time() - t0:.0f} s)", flush=True)
    raw = pd.concat(parts).sort_values(["seed"], kind="stable").reset_index(drop=True)
    raw.to_csv(BASE / "extra_raw.csv", index=False)
    if not os.environ.get("FF_KEEP"):
        shutil.rmtree(OUT, ignore_errors=True)
    print(f"Đã lưu extra_raw.csv ({len(raw)} dòng, {time.time() - t0:.0f} s). Phân tích thống kê...\n", flush=True)
    import extra_analysis
    extra_analysis.analyze()
    print(f"\nHoàn tất ({time.time() - t0:.0f} s)")
