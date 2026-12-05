from pathlib import Path
import json
import pandas as pd

BASE = Path(__file__).resolve().parent
sku = pd.read_csv(BASE / "sku_master.csv")

# ---------- 1. Phân loại nhóm theo Food Code ----------
GROUPS = ["DONG_LANH_DONG_GOI", "HAI_SAN_SONG", "THIT_DO", "GIA_CAM",
          "TRUNG", "SUA", "AN_LIEN", "RAU_QUA"]
RAW_ANIMAL = {"HAI_SAN_SONG", "THIT_DO", "GIA_CAM", "TRUNG"}   # thực phẩm động vật sống
# các nhóm còn lại coi là hàng ăn liền / đóng gói (RTE)

def rule(g1, g2):
    """Trả về (tương thích 0/1, căn cứ)."""
    if g1 == g2:
        return 1, "Cùng nhóm"
    r1, r2 = g1 in RAW_ANIMAL, g2 in RAW_ANIMAL
    if r1 and r2:
        return 0, "S3 §3-302.11(A)(2): tách các loại thực phẩm động vật sống với nhau"
    if r1 or r2:
        return 0, "S3 §3-302.11(A)(1): tách thực phẩm động vật sống khỏi hàng ăn liền"
    return 1, "Giả định: hai nhóm hàng ăn liền/đóng gói được đặt cạnh nhau"

M = pd.DataFrame(0, index=GROUPS, columns=GROUPS)
basis = []
for i, g1 in enumerate(GROUPS):
    for g2 in GROUPS[i:]:
        ok, why = rule(g1, g2)
        M.loc[g1, g2] = M.loc[g2, g1] = ok
        if g1 != g2:
            basis.append({"nhom_1": g1, "nhom_2": g2, "tuong_thich": ok, "can_cu": why})

# ---------- 2. Quy tắc "liền kề" dùng trong bộ lọc cứng ----------
NEIGHBOR_RULE = {
    "mo_ta": "Hai nhóm không tương thích không được nằm cùng cột kệ (mọi tầng) "
             "hoặc ở ô liền kề ngang (cùng tầng, số ô lệch 1) trong cùng dãy.",
    "same_column_any_level": True,
    "horizontal_offset": 1,
}

# ---------- 3. Kiểm tra ----------
assert (M.values == M.values.T).all(), "Ma trận phải đối xứng"
assert set(sku.group) <= set(GROUPS), "sku_master có nhóm lạ"
print("Ma trận tương thích (1 = được đặt cạnh nhau):")
print(M.rename(columns=lambda c: c[:6]))
print("\nCác nhóm có trong từng khu và cặp KHÔNG tương thích trong khu:")
for z, g in sku.groupby("zone"):
    gs = sorted(g.group.unique())
    bad = [(a, b) for i, a in enumerate(gs) for b in gs[i+1:] if M.loc[a, b] == 0]
    print(f"  Khu {z}: {gs}\n    -> {len(bad)} cặp cấm: {bad}")

# ---------- 4. Lưu (file này KHÔNG chứa dữ liệu Favorita -> chia sẻ được cho nhóm) ----------
M.to_csv(BASE / "compatibility_matrix.csv")
pd.DataFrame(basis).to_csv(BASE / "compatibility_basis.csv", index=False, encoding="utf-8-sig")
json.dump({"groups": GROUPS, "raw_animal": sorted(RAW_ANIMAL),
           "matrix": M.values.tolist(), "neighbor_rule": NEIGHBOR_RULE},
          open(BASE / "compatibility.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("\nĐã lưu compatibility_matrix.csv, compatibility_basis.csv, compatibility.json")
