# FrostFlow WMS – Mô phỏng thuật toán xếp chỗ (putaway) cho kho lạnh thực phẩm

Mã nguồn đi kèm bài báo về thuật toán **gợi ý vị trí cất hàng** cho kho lạnh có 3 vùng nhiệt.
Thuật toán gồm 2 bước:

1. **Lọc cứng:** đúng vùng nhiệt, ô còn trống và không bị khóa, đủ thể tích, không vượt tải trọng,
   không đặt cạnh nhóm hàng gây lây nhiễm chéo (theo FDA Food Code 2022).
2. **Chấm điểm 5 tiêu chí** (S1 ưu tiên lấy hàng, S2 gom nhóm, S3 cân bằng tải, S4 tầng kệ,
   S5 quãng đường), trọng số tính tự động bằng phương pháp **CRITIC**, kèm luật tránh dãy đã đầy ≥ 90%.

Thuật toán được so sánh với 3 chính sách (Ngẫu nhiên, Gần nhất, SAW trọng số đều) trên dữ liệu
**bán thực (semi-synthetic)**: nhu cầu thật của chuỗi siêu thị Favorita (Ecuador), kết hợp thông số
bảo quản từ USDA FoodKeeper và các giả định về kho được ghi rõ trong `bang_nguon_tham_so.xlsx`.

---

## 1. Cài đặt

Cần **Python 3.10 trở lên**. Mở terminal tại thư mục chứa các file này rồi chạy:

```
pip install -r requirements.txt
```

## 2. Chuẩn bị dữ liệu

Có **2 nguồn dữ liệu bên ngoài**. Đặt cả hai vào **cùng thư mục** với các file `.py`.

| File | Nguồn | Ghi chú |
|---|---|---|
| `train.csv`, `items.csv`, `stores.csv` | Kaggle: *Corporación Favorita Grocery Sales Forecasting* – https://www.kaggle.com/competitions/favorita-grocery-sales-forecasting/data | Phải đăng nhập Kaggle và **chấp nhận luật cuộc thi** mới tải được. Theo luật (mục 7B), **không được chia sẻ lại** dữ liệu này, kể cả bản đã lọc |
| `FoodKeeper Data.json` | USDA FoodKeeper – https://catalog.data.gov/dataset/fsis-foodkeeper-data | Giấy phép CC0, dùng tự do |

> **Các file không được chia sẻ** vì suy ra từ dữ liệu Favorita: `train.csv`, `items.csv`,
> `cold_demand_daily.csv`, `sku_*.csv`, `pallet_flows.csv`, `assignments.csv`.
> **Được chia sẻ:** toàn bộ code, các bảng tổng hợp, `compatibility.*`, `warehouse_layout.json`,
> `occupancy_daily.csv`, `aisle_fill_*.csv`, `results_summary.csv`, `sensitivity_results.csv`,
> thư mục `figures/`, `figures_en/`, `PAPER_EN/`.

## 3. Chạy lại toàn bộ

```
python run_all.py
```

Lệnh này chạy lần lượt 11 bước. Mỗi bước được kiểm tra đủ file đầu vào trước khi chạy, và dừng
ngay nếu có lỗi. Cuối cùng chương trình **tự đối chiếu các con số chính với bài báo**.
Mất khoảng **2–3 phút**, chưa tính bước 1.

| Lệnh | Khi nào dùng |
|---|---|
| `python run_all.py` | Chạy tất cả. Nếu không có `train.csv` thì tự bỏ bước 1 và dùng `cold_demand_daily.csv` có sẵn |
| `python run_all.py --skip-filter` | Bỏ bước 1. Bước này đọc `train.csv` (~5 GB) nên rất chậm |
| `python run_all.py --from 6` | Sau khi sửa tham số ở bước 6, chỉ chạy lại từ bước 6 trở đi |
| `python run_all.py --check` | Chỉ đối chiếu kết quả hiện có, không chạy lại |

Khi tái lập đúng, màn hình hiện dòng cuối:

```
✅ TÁI LẬP THÀNH CÔNG: mọi con số khớp với bài báo.
```

## 4. Các bước trong quy trình

| Bước | File | Việc làm | Đọc vào | Tạo ra |
|---|---|---|---|---|
| 1 | `field.py` | Lọc 8 nhóm hàng lạnh, cửa hàng ở Quito, từ 16/08/2016; bù 0 cho ngày không bán | `train.csv`, `items.csv`, `stores.csv` | `cold_demand_daily.csv` |
| 2 | `sku_profile.py` | Tính nhu cầu trung bình, độ biến động, phân lớp ABC; chọn 152 SKU theo lấy mẫu phân tầng (nhóm hàng × ABC) | `cold_demand_daily.csv` | `sku_selected.csv`, `sku_profile_all.csv`, `summary_by_family.csv` |
| 3 | `sku_attributes.py` | Gán vùng nhiệt (A đông lạnh, B lạnh, C mát) và nhóm lây nhiễm | `sku_selected.csv` | `sku_attributes.csv` |
| 4 | `sku_physical.py` | Gán hạn sử dụng (FoodKeeper), khối lượng và thể tích pallet; tách thịt đỏ / gia cầm | `sku_attributes.csv`, `FoodKeeper Data.json` | `sku_master.csv` |
| 5 | `compatibility.py` | Lập ma trận tương thích 8×8 theo Food Code §3-302.11 | `sku_master.csv` | `compatibility.json`, `compatibility_matrix.csv`, `compatibility_basis.csv` |
| 6 | `gen_flows.py` | Mô phỏng tồn kho theo chính sách (R, S) và xuất FEFO trong 365 ngày, sinh vòng đời từng pallet | `sku_master.csv`, `cold_demand_daily.csv` | `pallet_flows.csv`, `occupancy_daily.csv` |
| 7 | `warehouse_layout.py` | Tính số dãy kệ mỗi khu từ lượng tồn mô phỏng; sinh mã ô `A1-T1-01` | `sku_master.csv`, `pallet_flows.csv` | `warehouse_layout.json` |
| 8 | `simulate_putaway.py` | Chạy 4 chính sách xếp chỗ trên cùng luồng pallet | các file trên + `compatibility.json` | `results_summary.csv`, `aisle_fill_<chính sách>.csv`, `critic_weights_summary.csv`, `assignments.csv` |
| 9 | `sensitivity.py` | 16 kịch bản: thay từng tham số (độ nhạy) và bỏ từng thành phần (loại bỏ) | gọi lại `simulate_putaway.py` | `sensitivity_results.csv` |
| 10 | `make_figures.py` | Vẽ heatmap, biểu đồ so sánh, biểu đồ loại bỏ (tiếng Việt và tiếng Anh) | kết quả bước 8–9 | `figures/`, `figures_en/` |
| 11 | `export_english.py` | Xuất bộ kết quả tiếng Anh để nộp kèm bài báo | kết quả bước 2–10 | `PAPER_EN/` |

## 5. Tính tái lập

- **Mọi bước có yếu tố ngẫu nhiên đều cố định `seed = 42`**: chọn mẫu SKU, chia thịt đông/mát,
  hạn sử dụng, khối lượng pallet, ô bị khóa. Chạy lại luôn ra đúng cùng một kết quả.
- Luồng pallet (bước 6) **không phụ thuộc chính sách xếp chỗ**. Nhờ vậy 4 chính sách được so sánh
  trên cùng một chuỗi 36.301 pallet.
- Riêng chỉ số `ms_per_decision` (thời gian ra quyết định) thay đổi theo tốc độ máy.
- Nguồn gốc của từng tham số (tiêu chuẩn, tài liệu hay giả định) được ghi trong
  `bang_nguon_tham_so.xlsx`.

## 6. Kết quả chính (để đối chiếu)

| Chỉ số | Ngẫu nhiên | Gần nhất | SAW đều | **Đề xuất** |
|---|---|---|---|---|
| Quãng đường (m/lượt) | 20,62 | 15,94 | 17,87 | **17,97** |
| Độ lệch mức đầy giữa các dãy | 0,074 | 0,273 | 0,072 | **0,114** |
| Dãy-ngày đỏ ≥ 90% (%) | 0,06 | 26,25 | 0,04 | **0,00** |
| Pallet không tìm được chỗ | 2152 | 88 | 880 | **147** |
| Nặng × cao (kg·m) | 695 | 598 | 343 | **319** |

## 6b. Thí nghiệm bổ sung (bước 12–13 của `run_all.py`)

| Bước | File | Việc làm | Tạo ra |
|---|---|---|---|
| 12 | `calibrate_fixed.py` | Hiệu chỉnh trọng số CRITIC-fixed độc lập trên seed 101–110 (không giao seed 1–30) | `fixed_weights.json` |
| 13 | `extra_replications.py` + `extra_analysis.py` + `seed_worker.py` | 30 seed × 13 cấu hình: giai thừa 4×2 (trọng số × luật dãy đỏ), ablation nhiều seed, CRITIC-fixed độc lập; kiểm định Wilcoxon + Holm | `extra_raw.csv`, `factorial_*.csv`, `precal_*.csv`, `ablation_*.csv`, `extra_consistency.csv` |

Bước 14 = vẽ hình (thêm Hình 5, 6), bước 15 = xuất `PAPER_EN/`. Lệnh: `python run_all.py --from 12` (~25–40 phút).
Chỉ số mới `overflow_rate_pct` (tỉ lệ pallet tràn) có trong mọi bảng kết quả. Biến môi trường `FF_LOG_FRAC` (mặc định 0,02) là tỉ lệ quyết định được ghi log trọng số.

## 7. Hạn chế đã biết

- Hạn sử dụng lấy từ FoodKeeper là thời gian bảo quản **của người tiêu dùng**, chỉ dùng làm giá trị
  gần đúng cho kho. Vì vậy tỷ lệ hủy hàng của gia cầm và thịt cao hơn thực tế.
- Kích thước pallet, cấu hình kệ và chính sách đặt hàng là **giả định**. Các tham số quan trọng
  đã được phân tích độ nhạy.
- Tiêu chí S1 (FEFO + tần suất) chưa được đo lợi ích trực tiếp trong mô phỏng.
