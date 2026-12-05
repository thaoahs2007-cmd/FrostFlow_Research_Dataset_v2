"""
Bước 11 – Độ nhạy theo tỷ lệ SKU thịt/gia cầm trữ đông (giả định ở bước 3).

Kịch bản gốc trong bài: 50% SKU thịt/gia cầm trữ đông (khu A), 50% trữ mát (khu B).
Bước này chạy lại bước 3 -> 8 với tỷ lệ 30% và 70% (seed 42), THIẾT KẾ LẠI layout kho
cho từng kịch bản (vì số pallet mỗi khu thay đổi), rồi so sánh 7 chính sách.
Kịch bản 50% lấy từ results_summary.csv của lần chạy chính (bước 8).

Kết quả: sensitivity_meat_results.csv (1 dòng / (tỷ lệ, chính sách))
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys

import pandas as pd

BASE = Path(__file__).resolve().parent
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SHARES = [0.3, 0.7]          # 0,5 = kịch bản gốc
OUT = BASE / "sensitivity_meat"
SCRIPTS = ["sku_attributes.py", "sku_physical.py", "compatibility.py", "gen_flows.py",
           "warehouse_layout.py", "simulate_putaway.py"]
INPUTS = ["sku_selected.csv", "FoodKeeper Data.json", "cold_demand_daily.csv"]


def run_share(share):
    d = OUT / f"meat_{int(share * 100)}"
    d.mkdir(parents=True, exist_ok=True)
    for f in SCRIPTS + INPUTS:
        shutil.copy2(BASE / f, d / f)
    env = dict(os.environ, FF_MEAT_FROZEN=str(share), FF_SEED="42", PYTHONIOENCODING="utf-8")
    for f in SCRIPTS:
        r = subprocess.run([sys.executable, f], cwd=d, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise RuntimeError(f"tỷ lệ {share}, {f} lỗi:\n{r.stderr[-2000:]}")
    return describe(d, share)


def describe(d, share):
    R = pd.read_csv(d / "results_summary.csv")
    sku = pd.read_csv(d / "sku_master.csv")
    lay = json.load(open(d / "warehouse_layout.json", encoding="utf-8"))
    zones = pd.Series([loc["zone"] for loc in lay["locations"]]).value_counts()
    R.insert(0, "meat_frozen_share", share)
    R.insert(1, "n_pallets", len(pd.read_csv(d / "pallet_flows.csv", usecols=[0])))
    R.insert(2, "n_slots", len(lay["locations"]))
    for z in "ABC":
        R.insert(3 + "ABC".index(z), f"slots_zone_{z}", int(zones.get(z, 0)))
    R.insert(6, "sku_zone_A", int((sku.zone == "A").sum()))
    R.insert(7, "sku_zone_B", int((sku.zone == "B").sum()))
    return R


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=min(len(SHARES), os.cpu_count() or 1)) as ex:
        parts = list(ex.map(run_share, SHARES))
    base = describe(BASE, 0.5)                    # kịch bản gốc (bước 3-8 đã chạy ở thư mục chính)
    R = pd.concat([parts[0], base, parts[1]], ignore_index=True)
    R.to_csv(BASE / "sensitivity_meat_results.csv", index=False)
    if not os.environ.get("FF_KEEP"):
        shutil.rmtree(OUT, ignore_errors=True)
    pd.set_option("display.width", 220)
    cols = ["meat_frozen_share", "policy", "n_pallets", "n_slots", "pct_aisle_days_red",
            "overflow_pallets", "travel_m_per_move", "kg_x_height_mean", "very_urgent_travel_m"]
    print(R[cols].to_string(index=False))
    print("\nĐã lưu sensitivity_meat_results.csv")
