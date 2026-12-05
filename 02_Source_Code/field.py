from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent   # thư mục chứa field.py

items = pd.read_csv(BASE / "items.csv")
cold = ["MEATS","POULTRY","SEAFOOD","DAIRY","FROZEN FOODS","PRODUCE","DELI","EGGS"]
keep_items = set(items.loc[items.family.isin(cold), "item_nbr"])

stores = pd.read_csv(BASE / "stores.csv")
keep_stores = set(stores.loc[stores.city == "Quito", "store_nbr"])
print("SKU lạnh:", len(keep_items), "| Cửa hàng Quito:", len(keep_stores))

parts = []
for i, chunk in enumerate(pd.read_csv(
        BASE / "train.csv", chunksize=5_000_000,
        usecols=["date","store_nbr","item_nbr","unit_sales"],
        dtype={"store_nbr":"int16","item_nbr":"int32","unit_sales":"float32"},
        parse_dates=["date"])):
    c = chunk[(chunk.date >= "2016-08-16")
              & chunk.item_nbr.isin(keep_items)
              & chunk.store_nbr.isin(keep_stores)]
    parts.append(c)
    print(f"Đã đọc chunk {i+1}, giữ {len(c):,} dòng")

demand = pd.concat(parts)
demand["unit_sales"] = demand.unit_sales.clip(lower=0)
daily = demand.groupby(["date","item_nbr"]).unit_sales.sum().reset_index()

# Bù ngày không bán = 0
all_dates = pd.date_range(daily.date.min(), daily.date.max(), freq="D")
full = pd.MultiIndex.from_product([all_dates, daily.item_nbr.unique()],
                                  names=["date","item_nbr"])
daily = (daily.set_index(["date","item_nbr"])
              .reindex(full, fill_value=0).reset_index())

daily = daily.merge(items[["item_nbr","family","perishable"]], on="item_nbr")
daily.to_csv(BASE / "cold_demand_daily.csv", index=False)
print("Xong:", daily.shape, "| từ", daily.date.min().date(), "đến", daily.date.max().date())