from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent
daily = pd.read_csv(BASE / "cold_demand_daily.csv", parse_dates=["date"])

# 1. Hồ sơ nhu cầu từng SKU
prof = (daily.groupby(["item_nbr","family","perishable"])
             .unit_sales.agg(total="sum", mean_daily="mean", std_daily="std",
                             active_days=lambda s: (s > 0).sum())
             .reset_index())
prof["cv"] = prof.std_daily / prof.mean_daily          # độ biến động nhu cầu
prof["active_ratio"] = prof.active_days / daily.date.nunique()

# 2. Phân loại ABC theo tổng lượng xuất (A ~ 80%, B ~ 15%, C ~ 5%)
prof = prof.sort_values("total", ascending=False)
prof["cum_share"] = prof.total.cumsum() / prof.total.sum()
prof["abc"] = pd.cut(prof.cum_share, [0, 0.80, 0.95, 1.0], labels=["A","B","C"])

# 3. Chọn ~150 SKU, giữ tỷ lệ theo nhóm hàng và lớp ABC
N = 150
prof = prof[prof.active_ratio >= 0.5]                   # bỏ SKU bán quá thưa
frac = N / len(prof)

idx = []
for (fam, abc), g in prof.groupby(["family", "abc"], observed=True):
    n = max(1, round(len(g) * frac))
    idx += g.sample(n, random_state=42).index.tolist()
sample = prof.loc[idx]

# 4. Bảng tổng hợp (được phép chia sẻ cho nhóm)
summary = (prof.groupby("family")
               .agg(n_sku=("item_nbr","count"),
                    share_volume=("total", lambda s: s.sum() / prof.total.sum()),
                    median_cv=("cv","median"))
               .sort_values("share_volume", ascending=False))
print(summary.round(3))
print("\nSố SKU theo lớp ABC:\n", prof.abc.value_counts().sort_index())
print("\nĐã chọn:", len(sample), "SKU")
print(sample.groupby(["family","abc"], observed=True).size().unstack(fill_value=0))
prof.to_csv(BASE / "sku_profile_all.csv", index=False)
sample.to_csv(BASE / "sku_selected.csv", index=False)
summary.to_csv(BASE / "summary_by_family.csv")
#========================================================================================
check = pd.DataFrame({
    "full":   prof.groupby("family").total.sum() / prof.total.sum(),
    "sample": sample.groupby("family").total.sum() / sample.total.sum(),
}).round(3)
check["diff"] = check["sample"] - check["full"]
print(check.sort_values("full", ascending=False))