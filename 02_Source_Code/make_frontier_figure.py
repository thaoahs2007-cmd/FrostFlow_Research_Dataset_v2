"""
Hình bổ sung: đường biên hai mục tiêu (quãng đường di chuyển vs. tích tải x chiều cao) của 7 chính sách.
Đầu vào : replications_summary.csv (bước 10)
Đầu ra  : figures_en/fig7_frontier.png   và   figures/fig7_frontier_vn.png   (nếu thư mục có sẵn; nếu không thì ghi cạnh script)
Chạy    : python make_frontier_figure.py
Chính sách nằm trên đường nét đứt = không bị chính sách nào khác vượt trội đồng thời ở cả hai trục (càng thấp càng tốt).
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

plt.rcParams["font.family"] = "serif"
plt.rcParams["font.serif"] = ["Times New Roman", "DejaVu Serif"]

BASE = Path(__file__).resolve().parent
S = pd.read_csv(BASE / "replications_summary.csv")
X, Y = "travel_m_per_move", "kg_x_height_mean"
P = S[S.metric.isin([X, Y])].pivot(index="policy", columns="metric", values="mean")

LABEL = {"en": {"NEAREST": "Nearest", "RANDOM": "Random", "ABC_CLASS": "ABC", "SAW_EQUAL": "SAW-Equal",
                "ENTROPY": "Entropy", "CRITIC_STATIC": "Fixed (post-hoc)", "PROPOSED": "Proposed"},
         "vn": {"NEAREST": "Gần nhất", "RANDOM": "Ngẫu nhiên", "ABC_CLASS": "ABC", "SAW_EQUAL": "SAW-đều",
                "ENTROPY": "Entropy", "CRITIC_STATIC": "Cố định (hậu nghiệm)", "PROPOSED": "Đề xuất"}}
AXES = {"en": ("Mean travel distance (m/move)", "Mean load × height (kg·m)"),
        "vn": ("Quãng đường di chuyển trung bình (m/lượt)", "Tích tải × chiều cao trung bình (kg·m)")}
# lệch nhãn (điểm) để chữ không đè lên nhau
OFFSET = {"NEAREST": (6, 6), "ENTROPY": (7, 7), "CRITIC_STATIC": (-9, -12), "SAW_EQUAL": (6, 8),
          "PROPOSED": (6, -14), "ABC_CLASS": (-4, -15), "RANDOM": (-10, 9)}


def non_dominated(df):
    keep = []
    for a in df.index:
        dom = any((df.loc[b, X] <= df.loc[a, X]) and (df.loc[b, Y] <= df.loc[a, Y]) and
                  ((df.loc[b, X] < df.loc[a, X]) or (df.loc[b, Y] < df.loc[a, Y])) for b in df.index if b != a)
        if not dom:
            keep.append(a)
    return sorted(keep, key=lambda k: df.loc[k, X])


front = non_dominated(P)
print("Chính sách không bị vượt trội:", front)

for lang, folder, name in [("en", "figures_en", "fig7_frontier.png"), ("vn", "figures", "fig7_frontier_vn.png")]:
    fig, ax = plt.subplots(figsize=(6.2, 3.7))
    ax.plot([P.loc[k, X] for k in front], [P.loc[k, Y] for k in front], ls="--", color="#777777", lw=1.2, zorder=1)
    for k, r in P.iterrows():
        if k == "PROPOSED":
            ax.scatter(r[X], r[Y], marker="D", s=45, color="#1f4e79", zorder=3)
        else:
            ax.scatter(r[X], r[Y], s=40, color="#404040", zorder=2)
        ax.annotate(LABEL[lang][k], (r[X], r[Y]), textcoords="offset points", xytext=OFFSET[k], fontsize=8,
                    ha="right" if k == "CRITIC_STATIC" else "left")
    ax.set_xlabel(AXES[lang][0]); ax.set_ylabel(AXES[lang][1])
    ax.grid(color="#e5e5e5", lw=0.6); ax.set_axisbelow(True)
    ax.margins(x=0.08, y=0.1)
    out = BASE / folder
    out.mkdir(exist_ok=True)
    fig.savefig(out / name, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("Đã lưu", out / name)
