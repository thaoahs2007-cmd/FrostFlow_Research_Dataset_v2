"""
Worker chạy BÊN TRONG thư mục của một seed (do calibrate_fixed.py và extra_replications.py gọi).
Không chạy trực tiếp ở thư mục chính.

  python seed_worker.py calib   -> ghi calib_out.json  (tổng trọng số CRITIC của MỌI quyết định của PROPOSED)
  python seed_worker.py extra   -> ghi extra_out.csv   (các cấu hình bổ sung: giai thừa, ablation, CRITIC hiệu chỉnh trước)
"""
import json
import sys

import numpy as np
import pandas as pd

import simulate_putaway as sp          # dùng đúng mô hình ở bước 8 (cùng thư mục seed)

task = sys.argv[1] if len(sys.argv) > 1 else ""

if task == "calib":
    # Ghi log trọng số của MỌI quyết định (đặt FF_LOG_FRAC=1 ở tiến trình gọi)
    log = []
    sp.run_policy("PROPOSED", log=log)
    W = np.asarray(log)
    json.dump({"seed": sp.SEED, "n": int(len(W)), "sum": W.sum(axis=0).tolist()},
              open("calib_out.json", "w"))
    print(f"seed {sp.SEED}: {len(W)} quyết định, trọng số TB {W.mean(axis=0).round(3).tolist()}")

elif task == "extra":
    fixed = json.load(open("fixed_weights.json", encoding="utf-8"))["weights"]    # hiệu chỉnh ở seed 101–110
    rows = []

    def run(name, pol, params=None, log=None):
        res, _ = sp.run_policy(pol, params, log=log)
        rows.append({"seed": sp.SEED, "config": name, **res})
        print(f"  {name}: overflow={res['overflow_pallets']}, red={res['pct_aisle_days_red']}%", flush=True)

    # --- đối chứng: phải trùng đúng kết quả đã có ở bước 10 (PROPOSED, CRITIC_STATIC) ---
    wl = []
    run("CHECK_PROPOSED", "PROPOSED", log=wl)
    sw = np.mean(wl, axis=0)                                  # trọng số cố định "hậu nghiệm" (cùng lần chạy)
    run("CHECK_FIXED_ON", "CRITIC_STATIC", {"static_w": sw})

    # --- thiết kế giai thừa 4 (trọng số) x 2 (luật dãy đỏ): các ô chưa có ở bước 10 ---
    run("EQUAL_ON", "SAW_EQUAL", {"red_on": True})
    run("ENTROPY_OFF", "ENTROPY", {"red_on": False})
    run("FIXED_OFF", "CRITIC_STATIC", {"static_w": sw, "red_on": False})
    run("CRITIC_OFF", "PROPOSED", {"red_on": False})          # = bỏ luật tránh dãy đỏ (như ablation seed 42)

    # --- CRITIC cố định hiệu chỉnh độc lập (seed 101–110), đánh giá ở seed 1–30 ---
    run("PRECAL_ON", "CRITIC_STATIC", {"static_w": fixed})
    run("PRECAL_OFF", "CRITIC_STATIC", {"static_w": fixed, "red_on": False})

    # --- ablation nhiều seed: bỏ từng tiêu chí S1..S5 (luật dãy đỏ giữ nguyên) ---
    for j in range(5):
        run(f"ABL_NO_S{j + 1}", "PROPOSED", {"drop": [j]})

    pd.DataFrame(rows).to_csv("extra_out.csv", index=False)

else:
    sys.exit("Cách dùng: python seed_worker.py calib|extra (chạy trong thư mục seed)")
