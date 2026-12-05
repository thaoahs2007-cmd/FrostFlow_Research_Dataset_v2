"""
Chạy lại toàn bộ quy trình FrostFlow WMS bằng 1 lệnh.

    python run_all.py                 # chạy tất cả (tự bỏ bước 1 nếu không có train.csv)
    python run_all.py --skip-filter   # bỏ bước 1 (dùng cold_demand_daily.csv có sẵn)
    python run_all.py --from 6        # chạy từ bước 6 trở đi (sau khi sửa tham số)
    python run_all.py --from 12       # từ bước 12: hiệu chỉnh CRITIC-fixed, thí nghiệm bổ sung, hình, Excel
    python run_all.py --from 14       # chỉ vẽ lại hình + xuất tiếng Anh (vd. sau khi đổi font)
    (Bước 10 chạy lặp lâu nhất; nếu bị ngắt, chạy lại `python run_all.py --from 10` sẽ làm tiếp.)
    python run_all.py --check         # chỉ đối chiếu kết quả, không chạy lại
"""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import time

import pandas as pd

BASE = Path(__file__).resolve().parent
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ---------- 1. Dây chuyền: (bước, file code, mô tả, file đầu vào, file đầu ra) ----------
STEPS = [
    (1, "field.py", "Lọc dữ liệu Favorita (hàng lạnh, Quito)",
     ["train.csv", "items.csv", "stores.csv"], ["cold_demand_daily.csv"]),
    (2, "sku_profile.py", "Hồ sơ nhu cầu, ABC, chọn 152 SKU",
     ["cold_demand_daily.csv"], ["sku_selected.csv", "sku_profile_all.csv", "summary_by_family.csv"]),
    (3, "sku_attributes.py", "Gán vùng nhiệt và nhóm hàng",
     ["sku_selected.csv"], ["sku_attributes.csv"]),
    (4, "sku_physical.py", "Hạn sử dụng (FoodKeeper) và thông số pallet",
     ["sku_attributes.csv", "FoodKeeper Data.json"], ["sku_master.csv"]),
    (5, "compatibility.py", "Ma trận tương thích (Food Code)",
     ["sku_master.csv"], ["compatibility.json", "compatibility_matrix.csv", "compatibility_basis.csv"]),
    (6, "gen_flows.py", "Mô phỏng luồng nhập/xuất pallet 365 ngày",
     ["sku_master.csv", "cold_demand_daily.csv"], ["pallet_flows.csv", "occupancy_daily.csv"]),
    (7, "warehouse_layout.py", "Thiết kế layout kho theo tồn kho mô phỏng",
     ["sku_master.csv", "pallet_flows.csv"], ["warehouse_layout.json"]),
    (8, "simulate_putaway.py", "Mô phỏng 7 chính sách xếp chỗ",
     ["pallet_flows.csv", "sku_master.csv", "warehouse_layout.json", "compatibility.json"],
     ["results_summary.csv", "critic_weights_summary.csv", "assignments.csv"]),
    (9, "sensitivity.py", "Phân tích độ nhạy và loại bỏ (16 kịch bản)",
     ["simulate_putaway.py"], ["sensitivity_results.csv"]),
    (10, "replications.py", "Chạy lặp 30 seed + kiểm định Wilcoxon (lâu nhất, ~10-20 phút)",
     ["simulate_putaway.py", "warehouse_layout.json"],
     ["replications_raw.csv", "replications_summary.csv", "replications_tests.csv"]),
    (11, "sensitivity_meat.py", "Độ nhạy tỷ lệ thịt trữ đông 30%/70% (~2-4 phút)",
     ["simulate_putaway.py", "results_summary.csv"], ["sensitivity_meat_results.csv"]),
    (12, "calibrate_fixed.py", "Hiệu chỉnh trọng số CRITIC-fixed độc lập (seed 101–110, ~1-3 phút)",
     ["simulate_putaway.py", "seed_worker.py", "warehouse_layout.json"], ["fixed_weights.json"]),
    (13, "extra_replications.py", "30 seed: giai thừa 4×2, ablation, CRITIC-fixed độc lập (~20-40 phút)",
     ["simulate_putaway.py", "seed_worker.py", "fixed_weights.json", "replications_raw.csv"],
     ["extra_raw.csv", "factorial_summary.csv", "factorial_tests.csv", "ablation_summary.csv",
      "ablation_tests.csv", "precal_summary.csv", "precal_tests.csv"]),
    (14, "make_figures.py", "Vẽ hình và bảng cho bài báo",
     ["results_summary.csv", "sensitivity_results.csv", "aisle_fill_NEAREST.csv",
      "aisle_fill_PROPOSED.csv", "replications_summary.csv", "sensitivity_meat_results.csv", "factorial_summary.csv", "ablation_summary.csv"],
     ["figures/fig1_heatmap_nearest_vs_proposed.png",
      "figures_en/fig1_heatmap_nearest_vs_proposed.png"]),
    (15, "export_english.py", "Xuất bộ kết quả tiếng Anh (PAPER_EN/)",
     ["results_summary.csv", "sensitivity_results.csv", "replications_summary.csv",
      "sensitivity_meat_results.csv", "factorial_summary.csv", "ablation_summary.csv",
      "precal_summary.csv", "figures_en/fig1_heatmap_nearest_vs_proposed.png"],
     ["PAPER_EN/FrostFlow_results_EN.xlsx"]),
]

# ---------- 2. Con số chuẩn để đối chiếu (kết quả trong bài báo) ----------
def verify():
    checks = []
    def add(name, got, expected):
        checks.append((name, got, expected, got == expected))
    try:
        add("Số SKU được chọn", len(pd.read_csv(BASE / "sku_selected.csv")), 152)
        add("Số cột sku_master", pd.read_csv(BASE / "sku_master.csv", nrows=1).shape[1], 24)
        add("Số pallet trong luồng", len(pd.read_csv(BASE / "pallet_flows.csv")), 36301)
        lay = json.load(open(BASE / "warehouse_layout.json", encoding="utf-8"))
        add("Số ô kệ", len(lay["locations"]), 672)
        R = pd.read_csv(BASE / "results_summary.csv", index_col="policy")
        add("NEAREST: % dãy-ngày đỏ", float(R.loc["NEAREST", "pct_aisle_days_red"]), 26.25)
        add("PROPOSED: % dãy-ngày đỏ", float(R.loc["PROPOSED", "pct_aisle_days_red"]), 0.0)
        add("PROPOSED: pallet hết chỗ", int(R.loc["PROPOSED", "overflow_pallets"]), 147)
        add("PROPOSED: quãng đường (m)", float(R.loc["PROPOSED", "travel_m_per_move"]), 17.97)
        add("SAW_EQUAL: pallet hết chỗ", int(R.loc["SAW_EQUAL", "overflow_pallets"]), 880)
        add("Số chính sách so sánh", len(R), 7)
        add("ENTROPY: pallet hết chỗ", int(R.loc["ENTROPY", "overflow_pallets"]), 147)
        add("CRITIC_STATIC: pallet hết chỗ", int(R.loc["CRITIC_STATIC", "overflow_pallets"]), 57)
        add("ABC_CLASS: pallet hết chỗ", int(R.loc["ABC_CLASS", "overflow_pallets"]), 2224)
        add("Số kịch bản độ nhạy", len(pd.read_csv(BASE / "sensitivity_results.csv")), 16)
        add("Chạy lặp: số dòng (30 seed × 7)", len(pd.read_csv(BASE / "replications_raw.csv")), 210)
        RS = pd.read_csv(BASE / "replications_summary.csv").set_index(["policy", "metric"])["mean"]
        add("Chạy lặp: NEAREST % đỏ (TB)", round(float(RS["NEAREST", "pct_aisle_days_red"]), 2), 27.4)
        add("Chạy lặp: PROPOSED hết chỗ (TB)", round(float(RS["PROPOSED", "overflow_pallets"]), 2), 148.57)
        add("Độ nhạy thịt đông: số dòng", len(pd.read_csv(BASE / "sensitivity_meat_results.csv")), 21)
        fw = json.load(open(BASE / "fixed_weights.json", encoding="utf-8"))
        add("CRITIC-fixed độc lập: tổng trọng số", round(sum(fw["weights"]), 6), 1.0)
        add("CRITIC-fixed: seed hiệu chỉnh ∩ seed đánh giá", len(set(fw["calibration_seeds"]) & set(fw["evaluation_seeds"])), 0)
        add("Thí nghiệm bổ sung: số dòng (30 seed × 13)", len(pd.read_csv(BASE / "extra_raw.csv")), 390)
        add("Giai thừa: số dòng (30 seed × 8 ô)", len(pd.read_csv(BASE / "factorial_raw.csv")), 240)
        add("Ablation: số dòng (30 seed × 7)", len(pd.read_csv(BASE / "ablation_raw.csv")), 210)
        C = pd.read_csv(BASE / "extra_consistency.csv")
        add("Đối chứng bước 13 với bước 10 (số sai khác)", int((C.max_abs_diff > 1e-6).sum()), 0)
        add("Số hình đã vẽ", len(list((BASE / "figures").glob("fig*.png"))), 6)
    except Exception as e:
        print(f"\n⚠️  Không đối chiếu được: {e}")
        return False
    print("\n" + "=" * 64 + "\nĐỐI CHIẾU KẾT QUẢ VỚI SỐ LIỆU TRONG BÀI BÁO\n" + "=" * 64)
    for name, got, exp, ok in checks:
        print(f"  {'✅' if ok else '❌'} {name:<28} được {got!s:<10} chuẩn {exp}")
    all_ok = all(c[3] for c in checks)
    print("\n" + ("✅ TÁI LẬP THÀNH CÔNG: mọi con số khớp với bài báo."
                  if all_ok else
                  "⚠️  CÓ SỐ LỆCH. Nếu bạn vừa cố ý sửa tham số thì đây là bình thường;\n"
                  "    nếu không, kiểm tra lại phiên bản file code và dữ liệu đầu vào."))
    return all_ok

# ---------- 3. Chạy ----------
LIVE = {"replications.py", "sensitivity_meat.py", "calibrate_fixed.py", "extra_replications.py"}
def run_step(step, script, desc, inputs, outputs):
    missing = [f for f in inputs + [script] if not (BASE / f).exists()]
    if missing:
        print(f"\n❌ Bước {step} ({script}) thiếu file: {', '.join(missing)}")
        return False
    print(f"\n[{step:2d}/{len(STEPS)}] {desc}  ({script}) ...", end=" ", flush=True)
    t0 = time.time()
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "MPLBACKEND": "Agg"}
    if script in LIVE:                      # bước chạy lâu: in tiến độ trực tiếp ra màn hình
        print()
        proc = subprocess.run([sys.executable, script], cwd=BASE, env=env)
        proc.stdout = proc.stderr = ""
    else:
        proc = subprocess.run([sys.executable, script], cwd=BASE, env=env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    dt = time.time() - t0
    if proc.returncode != 0:
        print(f"LỖI sau {dt:.1f}s\n" + "-" * 64)
        print("\n".join((proc.stdout + proc.stderr).strip().splitlines()[-25:]))
        print("-" * 64 + f"\n❌ Dừng tại bước {step}. Sửa lỗi rồi chạy lại: python run_all.py --from {step}")
        return False
    stale = [f for f in outputs if not (BASE / f).exists() or (BASE / f).stat().st_mtime < t0 - 1]
    if stale:
        print(f"xong {dt:.1f}s nhưng KHÔNG tạo mới: {', '.join(stale)}")
        return False
    print(f"xong ({dt:.1f}s)")
    return True

def main():
    ap = argparse.ArgumentParser(description="Chạy lại toàn bộ quy trình FrostFlow WMS")
    ap.add_argument("--skip-filter", action="store_true", help="bỏ bước 1 (lọc train.csv)")
    ap.add_argument("--from", dest="start", type=int, default=1, help="chạy từ bước số mấy")
    ap.add_argument("--check", action="store_true", help="chỉ đối chiếu kết quả")
    a = ap.parse_args()
    if a.check:
        sys.exit(0 if verify() else 1)

    start = a.start
    if not 1 <= start <= len(STEPS):
        ap.error(f"--from phải nằm trong khoảng 1–{len(STEPS)}")
    if start == 1 and (a.skip_filter or not (BASE / "train.csv").exists()):
        if not (BASE / "cold_demand_daily.csv").exists():
            print("❌ Không có train.csv lẫn cold_demand_daily.csv. Xem README.md, mục 'Chuẩn bị dữ liệu'.")
            sys.exit(1)
        print("ℹ️  Bỏ bước 1: dùng cold_demand_daily.csv có sẵn.")
        start = 2

    t_all = time.time()
    for st in STEPS:
        if st[0] >= start and not run_step(*st):
            sys.exit(1)
    print(f"\nHoàn tất các bước {start}–{len(STEPS)} trong {time.time() - t_all:.0f} giây.")
    sys.exit(0 if verify() else 1)

if __name__ == "__main__":
    main()
