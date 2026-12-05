"""
Phân tích thống kê cho các thí nghiệm bổ sung (gọi từ extra_replications.py, hoặc chạy riêng:
    python extra_analysis.py
Đầu vào : extra_raw.csv (bước 13) + replications_raw.csv (bước 10)
Đầu ra  : factorial_raw.csv / factorial_summary.csv / factorial_tests.csv     (P03: 4 trọng số x 2 luật dãy đỏ)
          precal_summary.csv / precal_tests.csv                               (P09: CRITIC-fixed hiệu chỉnh độc lập)
          ablation_raw.csv / ablation_summary.csv / ablation_tests.csv        (P07: ablation 30 seed)
          extra_consistency.csv                                               (đối chứng với bước 10: phải 0 sai khác)
Quy ước dấu: mean_diff = A − B (A là vế đầu của "comparison"); rank_biserial_r > 0 nghĩa là A có giá trị lớn hơn.
"""
from pathlib import Path
import math
import sys

import numpy as np
import pandas as pd

from replications import METRICS, add_rate, holm, t_quantile, wilcoxon_exact

BASE = Path(__file__).resolve().parent
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

EXTRA_METRICS = list(METRICS) + ["ms_per_decision"]
M = list(METRICS)

# (ô giai thừa) -> (trọng số, luật dãy đỏ, nguồn, tên cấu hình)
CELLS = {
    "EQUAL_OFF":   ("Equal",   "OFF", "main",  "SAW_EQUAL"),
    "EQUAL_ON":    ("Equal",   "ON",  "extra", "EQUAL_ON"),
    "ENTROPY_OFF": ("Entropy", "OFF", "extra", "ENTROPY_OFF"),
    "ENTROPY_ON":  ("Entropy", "ON",  "main",  "ENTROPY"),
    "FIXED_OFF":   ("CRITIC-fixed", "OFF", "extra", "FIXED_OFF"),
    "FIXED_ON":    ("CRITIC-fixed", "ON",  "main",  "CRITIC_STATIC"),
    "CRITIC_OFF":  ("CRITIC-dynamic", "OFF", "extra", "CRITIC_OFF"),
    "CRITIC_ON":   ("CRITIC-dynamic", "ON",  "main",  "PROPOSED"),
}
WEIGHTINGS = ["Equal", "Entropy", "CRITIC-fixed", "CRITIC-dynamic"]
ABL = {"FULL": ("main", "PROPOSED"), "NO_S1": ("extra", "ABL_NO_S1"), "NO_S2": ("extra", "ABL_NO_S2"),
       "NO_S3": ("extra", "ABL_NO_S3"), "NO_S4": ("extra", "ABL_NO_S4"), "NO_S5": ("extra", "ABL_NO_S5"),
       "NO_RED_RULE": ("extra", "CRITIC_OFF")}


def get(main, extra, src, name, metric):
    d = (main[main.policy == name] if src == "main" else extra[extra.config == name])
    return d.set_index("seed")[metric].sort_index()


def summarise(wide, label):
    """wide: dict cấu hình -> DataFrame (seed x metric)."""
    rows = []
    for k, df in wide.items():
        for m in M + ["ms_per_decision"]:
            v = df[m].to_numpy(float); n = len(v)
            sd = v.std(ddof=1) if n > 1 else 0.0
            half = t_quantile(0.975, n - 1) * sd / math.sqrt(n) if n > 1 else 0.0
            rows.append({label: k, "metric": m, "n": n, "mean": v.mean(), "sd": sd,
                         "ci95_low": v.mean() - half, "ci95_high": v.mean() + half,
                         "median": np.median(v), "min": v.min(), "max": v.max()})
    return pd.DataFrame(rows)


def paired(a, b, sign, name, family, metric):
    d = (a - b).to_numpy(float)
    n, w, p, r = wilcoxon_exact(a, b)
    return {"family": family, "metric": metric, "comparison": name, "n_pairs": n, "mean_diff": d.mean(),
            "median_diff": float(np.median(d)), "W_plus": w, "p_value": p, "rank_biserial_r": r,
            "seeds_A_better": int(((sign * d) > 1e-12).sum()), "seeds_total": len(d)}


def one_sample(d, sign, name, family, metric):
    d = np.asarray(d, float)
    n, w, p, r = wilcoxon_exact(d, np.zeros_like(d))
    return {"family": family, "metric": metric, "comparison": name, "n_pairs": n, "mean_diff": d.mean(),
            "median_diff": float(np.median(d)), "W_plus": w, "p_value": p, "rank_biserial_r": r,
            "seeds_A_better": int(((sign * d) > 1e-12).sum()), "seeds_total": len(d)}


def finish(rows):
    T = pd.DataFrame(rows)
    T["p_holm"] = np.nan
    for _, idx in T.groupby(["family", "metric"]).groups.items():
        T.loc[idx, "p_holm"] = holm(T.loc[idx, "p_value"].to_numpy())
    T["significant_0.05"] = T.p_holm < 0.05
    return T


def analyze():
    main = add_rate(pd.read_csv(BASE / "replications_raw.csv"))
    main.to_csv(BASE / "replications_raw.csv", index=False)
    extra = add_rate(pd.read_csv(BASE / "extra_raw.csv"))
    seeds = sorted(extra.seed.unique())
    main = main[main.seed.isin(seeds)]

    # ---- 0. đối chứng: cấu hình lặp lại phải trùng đúng bước 10 ----
    chk = []
    for c, pol in [("CHECK_PROPOSED", "PROPOSED"), ("CHECK_FIXED_ON", "CRITIC_STATIC")]:
        for m in M:
            a, b = get(main, extra, "extra", c, m), get(main, extra, "main", pol, m)
            chk.append({"check": f"{c} vs {pol}", "metric": m, "max_abs_diff": float((a - b).abs().max())})
    C = pd.DataFrame(chk)
    C.to_csv(BASE / "extra_consistency.csv", index=False)
    bad = int((C.max_abs_diff > 1e-6).sum())
    print(f"Đối chứng với bước 10: {bad} chỉ số sai khác (phải = 0)")

    # ---- 1. giai thừa 4 x 2 ----
    fw = {k: pd.DataFrame({m: get(main, extra, s, n, m) for m in M + ["ms_per_decision"]}) for k, (_, _, s, n) in CELLS.items()}
    raw_rows = []
    for k, df in fw.items():
        t = df.reset_index(); t.insert(1, "cell", k); t.insert(2, "weighting", CELLS[k][0]); t.insert(3, "red_rule", CELLS[k][1])
        raw_rows.append(t)
    pd.concat(raw_rows).to_csv(BASE / "factorial_raw.csv", index=False)
    S = summarise(fw, "cell")
    S.insert(1, "weighting", S.cell.map(lambda c: CELLS[c][0])); S.insert(2, "red_rule", S.cell.map(lambda c: CELLS[c][1]))
    S.round(4).to_csv(BASE / "factorial_summary.csv", index=False)
    rows = []
    for m, sign in METRICS.items():
        g = lambda w, r: fw[[k for k, v in CELLS.items() if v[0] == w and v[1] == r][0]][m]
        for w in WEIGHTINGS:      # hiệu ứng luật dãy đỏ (ON − OFF) trong từng cách đặt trọng số
            rows.append(paired(g(w, "ON"), g(w, "OFF"), sign, f"{w}: red-rule ON vs OFF", "A_rule_effect", m))
        for r in ("ON", "OFF"):   # CRITIC động so với từng cách đặt trọng số khác, cùng luật
            for w in WEIGHTINGS[:-1]:
                rows.append(paired(g("CRITIC-dynamic", r), g(w, r), sign,
                                   f"CRITIC-dynamic vs {w} (rule {r})", f"B_weighting_rule_{r}", m))
        for w in WEIGHTINGS[:-1]:  # tương tác: hiệu ứng luật của CRITIC động khác hiệu ứng luật của w?
            dd = (g("CRITIC-dynamic", "ON") - g("CRITIC-dynamic", "OFF")) - (g(w, "ON") - g(w, "OFF"))
            rows.append(one_sample(dd, sign, f"interaction: rule effect CRITIC-dynamic minus {w}", "C_interaction", m))
    T = finish(rows)
    T.round(6).to_csv(BASE / "factorial_tests.csv", index=False)

    # ---- 2. CRITIC-fixed hiệu chỉnh độc lập ----
    pc = {"DYNAMIC_ON": fw["CRITIC_ON"], "DYNAMIC_OFF": fw["CRITIC_OFF"],
          "PRECAL_ON": pd.DataFrame({m: get(main, extra, "extra", "PRECAL_ON", m) for m in M + ["ms_per_decision"]}),
          "PRECAL_OFF": pd.DataFrame({m: get(main, extra, "extra", "PRECAL_OFF", m) for m in M + ["ms_per_decision"]}),
          "POSTHOC_FIXED_ON": fw["FIXED_ON"], "POSTHOC_FIXED_OFF": fw["FIXED_OFF"]}
    summarise(pc, "config").round(4).to_csv(BASE / "precal_summary.csv", index=False)
    rows = []
    for m, sign in METRICS.items():
        for a, b in [("DYNAMIC_ON", "PRECAL_ON"), ("DYNAMIC_OFF", "PRECAL_OFF"),
                     ("PRECAL_ON", "POSTHOC_FIXED_ON"), ("PRECAL_OFF", "POSTHOC_FIXED_OFF")]:
            rows.append(paired(pc[a][m], pc[b][m], sign, f"{a} vs {b}", "precal", m))
    finish(rows).round(6).to_csv(BASE / "precal_tests.csv", index=False)

    # ---- 3. ablation nhiều seed ----
    ab = {k: pd.DataFrame({m: get(main, extra, s, n, m) for m in M + ["ms_per_decision"]}) for k, (s, n) in ABL.items()}
    t = []
    for k, df in ab.items():
        x = df.reset_index(); x.insert(1, "variant", k); t.append(x)
    pd.concat(t).to_csv(BASE / "ablation_raw.csv", index=False)
    summarise(ab, "variant").round(4).to_csv(BASE / "ablation_summary.csv", index=False)
    rows = []
    for m, sign in METRICS.items():
        for k in list(ABL)[1:]:
            rows.append(paired(ab["FULL"][m], ab[k][m], sign, f"FULL vs {k}", "ablation", m))
    finish(rows).round(6).to_csv(BASE / "ablation_tests.csv", index=False)

    # ---- in tóm tắt ----
    pd.set_option("display.width", 220)
    show = ["pct_aisle_days_red", "overflow_pallets", "overflow_rate_pct", "travel_m_per_move",
            "kg_x_height_mean", "urgent_travel_m", "spearman_U_travel"]
    for title, d in [("GIAI THỪA 4x2 (trung bình 30 seed)", fw), ("CRITIC-fixed hiệu chỉnh độc lập", pc), ("ABLATION 30 seed", ab)]:
        print(f"\n{title}")
        print(pd.DataFrame({k: v[show].mean() for k, v in d.items()}).T.round(3).to_string())
    for f, t in [("factorial", T)]:
        print("\nHiệu ứng luật dãy đỏ (ON−OFF), p Holm:")
        x = t[t.family == "A_rule_effect"].pivot(index="comparison", columns="metric", values="p_holm")
        print(x[["pct_aisle_days_red", "overflow_pallets", "travel_m_per_move"]].round(4).to_string())
    print("\nĐã lưu factorial_*.csv, precal_*.csv, ablation_*.csv, extra_consistency.csv")
    return bad


if __name__ == "__main__":
    sys.exit(1 if analyze() else 0)
