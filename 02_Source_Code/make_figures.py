"""
Bước 14 – Vẽ hình và bảng cho bài báo, 2 ngôn ngữ:
    figures/      → bản tiếng Việt (báo cáo trong nước)
    figures_en/   → bản tiếng Anh (nộp tạp chí)
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch
from matplotlib import font_manager
import logging
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)   # tắt cảnh báo lặp lại

BASE = Path(__file__).resolve().parent

# =====================================================================
#  CHỈNH Ở ĐÂY: font chữ và vị trí tiêu đề hình
# =====================================================================
FONT = "Times New Roman"   # ví dụ: "Times New Roman", "Arial", "Calibri", "DejaVu Sans"
FONT_SIZE = 9              # cỡ chữ chung (nhãn, số); tiêu đề hình = FONT_SIZE + 2
TITLE_POS = "bottom"          # "top" = trên hình · "bottom" = dưới hình · "none" = không in tiêu đề
TITLE_ALIGN = "center"       # "left" = canh trái · "center" = canh giữa
TITLE_BOLD = True          # True = in đậm · False = chữ thường
# =====================================================================

# ---------- Kiểu chữ & màu dùng chung ----------
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#b5b5b5"
plt.rcParams.update({
    "font.family": [FONT, "Liberation Serif", "DejaVu Sans"], "font.size": FONT_SIZE, "text.color": INK,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.titlesize": 10,
    "axes.titleweight": "bold", "axes.titlelocation": "left",
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
    "axes.spines.right": False, "savefig.dpi": 300, "savefig.bbox": "tight",
})

# ---------- Toàn bộ chữ trong hình, theo ngôn ngữ ----------
TEXT = {
    "vi": {
        "out": "figures",
        "policy": {"RANDOM": "Ngẫu nhiên", "NEAREST": "Gần nhất", "ABC_CLASS": "Theo lớp ABC",
                   "SAW_EQUAL": "SAW trọng số đều", "ENTROPY": "Trọng số Entropy",
                   "PROPOSED": "Đề xuất (CRITIC)", "CRITIC_STATIC": "CRITIC cố định"},
        "f1_sub": "{pol}  ·  dãy-ngày vàng {yel:.1f}%  ·  đỏ {red:.1f}%",
        "f1_y": "Dãy kệ",
        "f1_x": "Ngày mô phỏng (sau giai đoạn khởi động)",
        "f1_leg": ["< 20%", "20–40%", "40–60%", "60–80%", "80–90% (vàng)", "≥ 90% (đỏ)"],
        "f1_title": "Hình 1. Mức đầy theo dãy = max(% thể tích, % tải trọng)",
        "f2_metrics": ["Quãng đường\n(m/lượt)", "Độ lệch mức đầy\ngiữa các dãy",
                       "Dãy-ngày đỏ\n≥ 90% (%)", "Pallet không\ntìm được chỗ", "Nặng × cao\n(kg·m)"],
        "f2_title": "Hình 2. So sánh 7 chính sách xếp chỗ (càng thấp càng tốt)",
        "f2_note": "Cột = trung bình {n} lần lặp, vạch = khoảng tin cậy 95%",
        "f4_metrics": ["Dãy-ngày đỏ ≥ 90% (%)", "Pallet không tìm được chỗ", "Quãng đường (m/lượt)"],
        "f4_x": "Tỷ lệ SKU thịt/gia cầm trữ đông",
        "f4_title": "Hình 4. Độ nhạy theo tỷ lệ thịt/gia cầm trữ đông (layout thiết kế lại cho từng mức)",
        "f3_metrics": ["Pallet không\ntìm được chỗ", "Độ lệch mức đầy", "Quãng đường", "Nặng × cao"],
        "f3_rows": None,                      # giữ nguyên tên kịch bản tiếng Việt
        "f3_leg": ["Xấu hơn so với thuật toán đầy đủ", "Tốt hơn"],
        "f3_title": "Hình 3. Phân tích loại bỏ: thay đổi (%) khi bỏ từng thành phần",
        "table_cols": None,                   # giữ tên cột gốc
        "f5_metrics": ["Dãy-ngày đỏ ≥ 90% (%)", "Pallet không tìm được chỗ", "Quãng đường (m/lượt)"],
        "f5_w": ["Trọng số\nđều", "Entropy", "CRITIC\ncố định", "CRITIC\nđộng"],
        "f5_leg": ["Tắt luật tránh dãy đỏ", "Bật luật tránh dãy đỏ"],
        "f5_note": "Cột = trung bình {n} lần lặp, vạch = KTC 95%",
        "f5_title": "Hình 5. Thiết kế giai thừa: cách đặt trọng số × luật tránh dãy đỏ",
        "f6_rows": {"NO_S1": "bỏ S1 ưu tiên lấy hàng", "NO_S2": "bỏ S2 gom nhóm", "NO_S3": "bỏ S3 cân bằng tải",
                    "NO_S4": "bỏ S4 tầng kệ", "NO_S5": "bỏ S5 quãng đường", "NO_RED_RULE": "bỏ luật tránh dãy đỏ"},
        "f6_note": "Thay đổi so với thuật toán đầy đủ, trung bình {n} lần lặp",
        "f6_title": "Hình 6. Phân tích loại bỏ lặp nhiều seed: thay đổi (%) khi bỏ từng thành phần",
    },
    "en": {
        "out": "figures_en",
        "policy": {"RANDOM": "Random", "NEAREST": "Nearest", "ABC_CLASS": "Class-based (ABC)",
                   "SAW_EQUAL": "SAW (equal weights)", "ENTROPY": "Entropy weights",
                   "PROPOSED": "Proposed (CRITIC)", "CRITIC_STATIC": "CRITIC (fixed weights)"},
        "f1_sub": "{pol}  ·  warning aisle-days {yel:.1f}%  ·  critical {red:.1f}%",
        "f1_y": "Aisle",
        "f1_x": "Simulation day (after warm-up)",
        "f1_leg": ["< 20%", "20–40%", "40–60%", "60–80%", "80–90% (warning)", "≥ 90% (critical)"],
        "f1_title": "Figure 1. Aisle fill level = max(volume utilisation, weight utilisation)",
        "f2_metrics": ["Travel distance\n(m/move)", "Inter-aisle\nload imbalance",
                       "Critical aisle-days\n≥ 90% (%)", "Unassigned\npallets",
                       "Load × height\n(kg·m)"],
        "f2_title": "Figure 2. Comparison of seven putaway policies (lower is better)",
        "f2_note": "Bars = mean of {n} replications, whiskers = 95% confidence interval",
        "f4_metrics": ["Critical aisle-days ≥ 90% (%)", "Unassigned pallets", "Travel distance (m/move)"],
        "f4_x": "Share of meat/poultry SKUs stored frozen",
        "f4_title": "Figure 4. Sensitivity to the frozen share of meat/poultry SKUs (layout re-sized per scenario)",
        "f3_metrics": ["Unassigned\npallets", "Load imbalance", "Travel distance", "Load × height"],
        "f3_rows": {"bỏ S1 ưu tiên lấy hàng": "w/o S1 picking priority",
                    "bỏ S2 gom nhóm": "w/o S2 product grouping",
                    "bỏ S3 cân bằng tải": "w/o S3 load balancing",
                    "bỏ S4 tầng kệ": "w/o S4 rack-level safety",
                    "bỏ S5 quãng đường": "w/o S5 travel distance",
                    "bỏ luật tránh dãy đỏ": "w/o critical-aisle rule"},
        "f3_leg": ["Worse than the full method", "Better"],
        "f3_title": "Figure 3. Ablation analysis: change (%) when each component is removed",
        "table_cols": {"travel_m_per_move": "Travel distance (m/move)",
                       "aisle_fill_std": "Inter-aisle load imbalance (std)",
                       "pct_aisle_days_red": "Critical aisle-days >= 90% (%)",
                       "overflow_pallets": "Unassigned pallets",
                       "kg_x_height_mean": "Mean load x height (kg·m)",
                       "pct_aisle_days_yellow": "Warning aisle-days 80-90% (%)",
                       "same_group_neighbors_pct": "Same-group adjacency (%)",
                       "urgent_travel_m": "Putaway distance, urgent pallets U>=0.5 (m)",
                       "very_urgent_travel_m": "Putaway distance, very urgent pallets U>=0.8 (m)",
                       "spearman_U_travel": "Spearman rho (urgency vs. putaway distance)"},
        "f5_metrics": ["Critical aisle-days ≥ 90% (%)", "Unassigned pallets", "Travel distance (m/move)"],
        "f5_w": ["Equal\nweights", "Entropy", "CRITIC\n(fixed)", "CRITIC\n(dynamic)"],
        "f5_leg": ["Critical-aisle rule OFF", "Critical-aisle rule ON"],
        "f5_note": "Bars = mean of {n} replications, whiskers = 95% confidence interval",
        "f5_title": "Figure 5. Factorial design: weighting scheme × critical-aisle rule",
        "f6_rows": {"NO_S1": "w/o S1 picking priority", "NO_S2": "w/o S2 product grouping",
                    "NO_S3": "w/o S3 load balancing", "NO_S4": "w/o S4 rack-level safety",
                    "NO_S5": "w/o S5 travel distance", "NO_RED_RULE": "w/o critical-aisle rule"},
        "f6_note": "Change relative to the full method, mean of {n} replications",
        "f6_title": "Figure 6. Multi-seed ablation: change (%) when each component is removed",
    },
}


try:
    font_manager.findfont(FONT, fallback_to_default=False)
except ValueError:
    print(f"⚠️  Máy không có font '{FONT}', tạm dùng font thay thế. Kiểm tra lại tên font.")


def add_title(fig, text, top, bottom):
    """Đặt tiêu đề hình theo TITLE_POS / TITLE_ALIGN.
    top, bottom: phần lề (0–1) đang dành cho tiêu đề ở trên và chú giải ở dưới."""
    x, ha = (0.01, "left") if TITLE_ALIGN == "left" else (0.5, "center")
    style = dict(ha=ha, fontsize=FONT_SIZE + 2, fontweight="bold" if TITLE_BOLD else "normal")
    if TITLE_POS == "top":
        fig.suptitle(text, x=x, **style)
        fig.tight_layout(rect=(0, bottom, 1, top))
    else:
        fig.tight_layout(rect=(0, bottom, 1, 1))
        if TITLE_POS == "bottom":
            # đặt dưới chú giải (legend), lùi xuống thêm nếu hình có chú giải
            fig.text(x, -0.06 if bottom > 0 else -0.02, text, va="top", **style)


ORDER = ["RANDOM", "NEAREST", "ABC_CLASS", "SAW_EQUAL", "ENTROPY", "PROPOSED", "CRITIC_STATIC"]
M2 = [("travel_m_per_move", "{:.1f}"), ("aisle_fill_std", "{:.3f}"),
      ("pct_aisle_days_red", "{:.1f}"), ("overflow_pallets", "{:,.0f}"),
      ("kg_x_height_mean", "{:.0f}")]
M3 = ["overflow_pallets", "aisle_fill_std", "travel_m_per_move", "kg_x_height_mean"]

R = pd.read_csv(BASE / "results_summary.csv", index_col="policy")
S = pd.read_csv(BASE / "sensitivity_results.csv")
REP = (pd.read_csv(BASE / "replications_summary.csv")
       if (BASE / "replications_summary.csv").exists() else None)   # bước 10 (chạy lặp)
MEAT = (pd.read_csv(BASE / "sensitivity_meat_results.csv")
        if (BASE / "sensitivity_meat_results.csv").exists() else None)   # bước 11
FACT = (pd.read_csv(BASE / "factorial_summary.csv") if (BASE / "factorial_summary.csv").exists() else None)   # bước 13
ABLS = (pd.read_csv(BASE / "ablation_summary.csv") if (BASE / "ablation_summary.csv").exists() else None)
FILL = {p: pd.read_csv(BASE / f"aisle_fill_{p}.csv", index_col="day") for p in ["NEAREST", "PROPOSED"]}


def draw(lang):
    T = TEXT[lang]
    out = BASE / T["out"]
    out.mkdir(exist_ok=True)

    # ================= Hình 1: Heatmap mức đầy theo dãy =================
    # 4 bậc xanh (< 80%) + vàng (80–90%) + đỏ (≥ 90%), đúng ngưỡng cảnh báo của hệ thống
    bounds = [0, 0.2, 0.4, 0.6, 0.8, 0.9, 1.0001]
    cmap = ListedColormap(["#b6d5f8", "#6aabf1", "#2370cd", "#0f4a96", "#fbb315", "#dc3c3d"])
    norm = BoundaryNorm(bounds, cmap.N)
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 6.4), sharex=True)
    for ax, pol in zip(axes, ["NEAREST", "PROPOSED"]):
        F = FILL[pol]
        x_edges = np.append(F.index.values, F.index.values[-1] + 1) - 0.5   # biên ô theo ngày
        ax.pcolormesh(x_edges, np.arange(F.shape[1] + 1), F.T.values, cmap=cmap, norm=norm,
                      shading="flat", rasterized=True)
        ax.set_yticks(np.arange(F.shape[1]) + 0.5)
        ax.set_yticklabels(F.columns, fontsize=7)
        ax.invert_yaxis()
        zones = [c[0] for c in F.columns]          # vạch ngăn giữa các khu
        for k in range(1, len(zones)):
            if zones[k] != zones[k - 1]:
                ax.axhline(k, color="white", lw=2)
        red = 100 * (F.values >= 0.9).mean()
        yel = 100 * ((F.values >= 0.8) & (F.values < 0.9)).mean()
        ax.set_title(T["f1_sub"].format(pol=T["policy"][pol], yel=yel, red=red))
        ax.set_ylabel(T["f1_y"])
        ax.spines[["left", "bottom"]].set_visible(False)
        ax.tick_params(length=0)
    axes[1].set_xlabel(T["f1_x"])
    fig.legend(handles=[Patch(color=cmap(i), label=l) for i, l in enumerate(T["f1_leg"])],
               loc="lower center", ncol=6, frameon=False, fontsize=7.5, bbox_to_anchor=(0.5, -0.02))
    add_title(fig, T["f1_title"], top=0.97, bottom=0.04)
    fig.savefig(out / "fig1_heatmap_nearest_vs_proposed.png")
    plt.close(fig)

    # ================= Hình 2: So sánh các chính sách =================
    # Có kết quả chạy lặp (bước 10) -> trung bình ± KTC 95%; nếu không -> kết quả seed 42
    nP = len(ORDER)
    fig, axes = plt.subplots(1, 5, figsize=(10, 3.4), sharey=True)
    for ax, (col, fmt), title in zip(axes, M2, T["f2_metrics"]):
        if REP is not None:
            g = REP[REP.metric == col].set_index("policy").loc[ORDER]
            v, lo, hi = g["mean"], g["ci95_low"], g["ci95_high"]
        else:
            v = R.loc[ORDER, col].astype(float); lo = hi = v
        colors = [BLUE if p == "PROPOSED" else GRAY for p in ORDER]
        ax.barh(range(nP), v, color=colors, height=0.62)
        ax.errorbar(v, range(nP), xerr=[(v - lo).clip(lower=0), (hi - v).clip(lower=0)],
                    fmt="none", ecolor=INK, elinewidth=0.8, capsize=2)
        top = max(hi.max(), v.max())
        for i, (x, xh) in enumerate(zip(v, hi)):
            ax.text(max(x, xh) + top * 0.03, i, fmt.format(x), va="center", fontsize=7.5, color=INK)
        ax.set_xlim(0, top * 1.4)
        ax.set_title(title, fontsize=8.5)
        ax.xaxis.set_visible(False)
        ax.spines[["bottom", "left"]].set_visible(False)
        ax.tick_params(length=0)
    axes[0].set_yticks(range(nP))
    axes[0].set_yticklabels([T["policy"][p] for p in ORDER])
    axes[0].invert_yaxis()
    if REP is not None:
        fig.text(0.5, 0.0, T["f2_note"].format(n=int(REP["n"].iloc[0])), ha="center",
                 va="top", fontsize=7.5, color=INK2)
    add_title(fig, T["f2_title"], top=0.92, bottom=0.04 if REP is not None else 0)
    fig.savefig(out / "fig2_policy_comparison.png")
    plt.close(fig)

    # ================= Hình 3: Phân tích loại bỏ =================
    base = S.iloc[0]
    A = S[S.nhom == "Loại bỏ"].set_index("kich_ban")
    rows = [T["f3_rows"][k] for k in A.index] if T["f3_rows"] else list(A.index)
    fig, axes = plt.subplots(1, 4, figsize=(10, 2.8), sharey=True)
    for ax, col, title in zip(axes, M3, T["f3_metrics"]):
        d = 100 * (A[col] - base[col]) / base[col]
        ax.barh(range(len(d)), d, color=[ORANGE if x > 0 else BLUE for x in d], height=0.62)
        ax.axvline(0, color=AXIS, lw=1)
        lim = max(abs(d).max() * 1.45, 10)
        ax.set_xlim(-lim, lim)
        for i, x in enumerate(d):
            ax.text(x + (lim * 0.03 if x >= 0 else -lim * 0.03), i, f"{x:+.0f}%",
                    va="center", ha="left" if x >= 0 else "right", fontsize=7.5)
        ax.set_title(title, fontsize=8.5)
        ax.xaxis.set_visible(False)
        ax.spines[["bottom", "left"]].set_visible(False)
        ax.tick_params(length=0)
    axes[0].set_yticks(range(len(A)))
    axes[0].set_yticklabels(rows)
    axes[0].invert_yaxis()
    fig.legend(handles=[Patch(color=ORANGE, label=T["f3_leg"][0]),
                        Patch(color=BLUE, label=T["f3_leg"][1])],
               loc="lower center", ncol=2, frameon=False, fontsize=8, bbox_to_anchor=(0.5, -0.04))
    add_title(fig, T["f3_title"], top=0.92, bottom=0.06)
    fig.savefig(out / "fig3_ablation.png")
    plt.close(fig)

    # ================= Hình 4: Độ nhạy tỷ lệ thịt trữ đông =================
    if MEAT is not None:
        HL = {"PROPOSED": (BLUE, 2.0), "NEAREST": (ORANGE, 1.4)}
        fig, axes = plt.subplots(1, 3, figsize=(10, 3.0))
        for ax, col, title in zip(axes, ["pct_aisle_days_red", "overflow_pallets",
                                         "travel_m_per_move"], T["f4_metrics"]):
            for pol in ORDER:
                g = MEAT[MEAT.policy == pol].sort_values("meat_frozen_share")
                c, lw = HL.get(pol, (GRAY, 0.9))
                ax.plot(100 * g.meat_frozen_share, g[col], marker="o", ms=4, lw=lw, color=c,
                        zorder=3 if pol in HL else 2,
                        label=T["policy"][pol] if pol in HL else None)
            others = [p for p in ORDER if p not in HL]
            ax.plot([], [], color=GRAY, lw=0.9, marker="o", ms=4,
                    label=", ".join(T["policy"][p] for p in others) if ax is axes[0] else None)
            ax.set_title(title, fontsize=8.5)
            ax.set_xticks([30, 50, 70]); ax.set_xticklabels(["30%", "50%", "70%"])
            ax.set_xlabel(T["f4_x"], fontsize=8)
            ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
        h, l = axes[0].get_legend_handles_labels()
        fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=7.5,
                   bbox_to_anchor=(0.5, -0.06))
        add_title(fig, T["f4_title"], top=0.92, bottom=0.08)
        fig.savefig(out / "fig4_meat_share_sensitivity.png")
        plt.close(fig)

    # ================= Hình 5: Thiết kế giai thừa 4 x 2 =================
    if FACT is not None:
        cells = [["EQUAL", "ENTROPY", "FIXED", "CRITIC"], ["OFF", "ON"]]
        fig, axes = plt.subplots(1, 3, figsize=(10, 3.0))
        for ax, col, title in zip(axes, ["pct_aisle_days_red", "overflow_pallets", "travel_m_per_move"], T["f5_metrics"]):
            for j, (rule, colr) in enumerate([("OFF", GRAY), ("ON", BLUE)]):
                g = FACT[(FACT.metric == col)].set_index("cell")
                names = [f"{w}_{rule}" for w in cells[0]]
                v, lo, hi = g.loc[names, "mean"].to_numpy(), g.loc[names, "ci95_low"].to_numpy(), g.loc[names, "ci95_high"].to_numpy()
                x = np.arange(4) + (j - 0.5) * 0.38
                ax.bar(x, v, width=0.36, color=colr, label=T["f5_leg"][j])
                ax.errorbar(x, v, yerr=[(v - lo).clip(min=0), (hi - v).clip(min=0)], fmt="none", ecolor=INK, elinewidth=0.8, capsize=2)
            ax.set_xticks(range(4)); ax.set_xticklabels(T["f5_w"], fontsize=7)
            ax.set_title(title, fontsize=8.5)
            ax.grid(axis="y", color=GRID, lw=0.6); ax.set_axisbelow(True)
        h, l = axes[0].get_legend_handles_labels()
        fig.legend(h, l, loc="lower center", ncol=2, frameon=False, fontsize=7.5, bbox_to_anchor=(0.5, -0.06))
        fig.text(0.5, -0.17, T["f5_note"].format(n=int(FACT["n"].iloc[0])), ha="center", va="top", fontsize=7.5, color=INK2)
        add_title(fig, T["f5_title"], top=0.92, bottom=0.08)
        fig.savefig(out / "fig5_factorial.png")
        plt.close(fig)

    # ================= Hình 6: Ablation nhiều seed =================
    if ABLS is not None:
        A6 = ABLS[ABLS.metric.isin(M3)].pivot(index="variant", columns="metric", values="mean")
        keys = list(T["f6_rows"])
        fig, axes = plt.subplots(1, 4, figsize=(10, 2.8), sharey=True)
        for ax, col, title in zip(axes, M3, T["f3_metrics"]):
            d = 100 * (A6.loc[keys, col] - A6.loc["FULL", col]) / A6.loc["FULL", col]
            ax.barh(range(len(d)), d, color=[ORANGE if x > 0 else BLUE for x in d], height=0.62)
            ax.axvline(0, color=AXIS, lw=1)
            lim = max(abs(d).max() * 1.45, 10)
            ax.set_xlim(-lim, lim)
            for i, x in enumerate(d):
                ax.text(x + (lim * 0.03 if x >= 0 else -lim * 0.03), i, f"{x:+.0f}%", va="center",
                        ha="left" if x >= 0 else "right", fontsize=7.5)
            ax.set_title(title, fontsize=8.5)
            ax.xaxis.set_visible(False)
            ax.spines[["bottom", "left"]].set_visible(False)
            ax.tick_params(length=0)
        axes[0].set_yticks(range(len(keys)))
        axes[0].set_yticklabels([T["f6_rows"][k] for k in keys])
        axes[0].invert_yaxis()
        fig.legend(handles=[Patch(color=ORANGE, label=T["f3_leg"][0]), Patch(color=BLUE, label=T["f3_leg"][1])],
                   loc="lower center", ncol=2, frameon=False, fontsize=8, bbox_to_anchor=(0.5, -0.04))
        fig.text(0.5, -0.17, T["f6_note"].format(n=int(ABLS["n"].iloc[0])), ha="center", va="top", fontsize=7.5, color=INK2)
        add_title(fig, T["f6_title"], top=0.92, bottom=0.06)
        fig.savefig(out / "fig6_ablation_multiseed.png")
        plt.close(fig)

    # ================= Bảng cho bài báo =================
    T1 = R.loc[ORDER, [m[0] for m in M2] + ["pct_aisle_days_yellow", "same_group_neighbors_pct",
                                            "urgent_travel_m", "very_urgent_travel_m",
                                            "spearman_U_travel"]]
    T1.index = [T["policy"][p] for p in ORDER]
    T1.index.name = "Policy" if lang == "en" else None
    if T["table_cols"]:
        T1 = T1.rename(columns=T["table_cols"])
    T1.to_csv(out / "table_policy_comparison.csv", encoding="utf-8-sig")
    if REP is not None:                       # bảng trung bình ± độ lệch chuẩn qua các lần lặp
        cols = [m[0] for m in M2] + ["same_group_neighbors_pct", "very_urgent_travel_m"]
        g = REP[REP.metric.isin(cols)].copy()
        g["txt"] = [f"{m:.3f} ± {s_:.3f}" if c in ("aisle_fill_std",) else f"{m:.2f} ± {s_:.2f}"
                    for m, s_, c in zip(g["mean"], g["sd"], g.metric)]
        T2 = g.pivot(index="policy", columns="metric", values="txt").loc[ORDER, cols]
        T2.index = [T["policy"][p] for p in ORDER]
        T2.index.name = "Policy" if lang == "en" else None
        if T["table_cols"]:
            T2 = T2.rename(columns=T["table_cols"])
        T2.to_csv(out / "table_replications_mean_sd.csv", encoding="utf-8-sig")

    print(f"Đã lưu trong thư mục {T['out']}/:")
    for f in sorted(out.iterdir()):
        print("  -", f.name)


if __name__ == "__main__":
    for lang in ["vi", "en"]:
        draw(lang)
