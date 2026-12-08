import matplotlib.pyplot as plt
import matplotlib.patches as patches
from nesting_engine import SheetPlan

# High-contrast industrial palette for cut parts
PART_COLORS = [
    "#2563EB",  # Royal Blue
    "#D97706",  # Industrial Amber
    "#7C3AED",  # Violet
    "#0891B2",  # Cyan
    "#DB2777",  # Magenta
    "#0D9488",  # Teal
    "#EA580C",  # Safety Orange
    "#4F46E5",  # Indigo
]


def draw_sheet_blueprint(plan: SheetPlan) -> plt.Figure:
    """
    Renders a high-contrast 2D cutting blueprint for a single SheetPlan:
    - Solid colored rectangles: Placed parts (with ID, dimensions, and 90° tag)
    - Green dashed rectangles: Reusable remnants
    - Gray hatched rectangles: True scrap
    """
    aspect = plan.height / plan.width if plan.width > 0 else 0.5
    fig_w = 10.5
    fig_h = max(3.8, min(7.2, fig_w * aspect + 1.4))

    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=130)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F8FAFC")

    # Sheet boundary
    sheet_bg = patches.Rectangle(
        (0, 0),
        plan.width,
        plan.height,
        linewidth=2.2,
        edgecolor="#0F172A",
        facecolor="#F1F5F9",
        zorder=1,
    )
    ax.add_patch(sheet_bg)

    # 1. Draw True Scrap (gray hatched)
    for scrap in plan.true_scrap:
        rect = patches.Rectangle(
            (scrap.x, scrap.y),
            scrap.width,
            scrap.height,
            linewidth=0.8,
            edgecolor="#94A3B8",
            facecolor="#CBD5E1",
            hatch="///",
            alpha=0.7,
            zorder=2,
        )
        ax.add_patch(rect)

    # 2. Draw Reusable Remnants (green dashed)
    for rem in plan.reusable_remnants:
        rect = patches.Rectangle(
            (rem.x, rem.y),
            rem.width,
            rem.height,
            linewidth=1.8,
            linestyle="--",
            edgecolor="#15803D",
            facecolor="#DCFCE7",
            alpha=0.88,
            zorder=3,
        )
        ax.add_patch(rect)

        if rem.width >= plan.width * 0.08 and rem.height >= plan.height * 0.08:
            ax.text(
                rem.x + rem.width / 2,
                rem.y + rem.height / 2,
                f"REMNANT\n{int(rem.width)}×{int(rem.height)}",
                ha="center",
                va="center",
                fontsize=7.5,
                fontweight="bold",
                color="#166534",
                zorder=4,
            )

    # 3. Draw Placed Parts (solid color with readable labels)
    color_map = {}
    for part in plan.placed_parts:
        base_id = part.part_id.rsplit("-", 1)[0] if "-" in part.part_id else part.part_id
        if base_id not in color_map:
            color_map[base_id] = PART_COLORS[len(color_map) % len(PART_COLORS)]

        rect = patches.Rectangle(
            (part.x, part.y),
            part.width,
            part.height,
            linewidth=1.4,
            edgecolor="#0F172A",
            facecolor=color_map[base_id],
            alpha=0.92,
            zorder=5,
        )
        ax.add_patch(rect)

        rot_tag = " [90°]" if part.rotated else ""
        if part.width >= plan.width * 0.09 and part.height >= plan.height * 0.09:
            label = f"{part.part_id}{rot_tag}\n{int(part.width)}×{int(part.height)}"
            ax.text(
                part.x + part.width / 2,
                part.y + part.height / 2,
                label,
                ha="center",
                va="center",
                fontsize=7.5,
                fontweight="bold",
                color="#FFFFFF",
                zorder=6,
            )
        elif part.width >= plan.width * 0.05 and part.height >= plan.height * 0.05:
            ax.text(
                part.x + part.width / 2,
                part.y + part.height / 2,
                f"{int(part.width)}×{int(part.height)}",
                ha="center",
                va="center",
                fontsize=6.5,
                fontweight="bold",
                color="#FFFFFF",
                zorder=6,
            )

    # Axes & grid styling
    ax.set_xlim(-plan.width * 0.02, plan.width * 1.02)
    ax.set_ylim(-plan.height * 0.03, plan.height * 1.03)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("Width (mm)", fontsize=9, fontweight="bold", color="#334155")
    ax.set_ylabel("Height (mm)", fontsize=9, fontweight="bold", color="#334155")
    ax.tick_params(colors="#475569", labelsize=8)
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)

    tag = "EXISTING REMNANT" if plan.is_remnant else "FRESH SHEET"
    ax.set_title(
        f"[{tag}] {plan.sheet_id} — {plan.material} ({plan.thickness_mm} mm) | "
        f"{int(plan.width)}×{int(plan.height)} mm\n"
        f"Cut: {plan.utilization_pct:.1f}%   •   Reusable Remnant: {plan.reusable_pct:.1f}%   •   True Scrap: {plan.scrap_pct:.1f}%",
        fontsize=10,
        fontweight="bold",
        color="#0F172A",
        pad=12,
    )

    legend_handles = [
        patches.Patch(facecolor="#2563EB", edgecolor="#0F172A", label="Cut Parts"),
        patches.Patch(
            facecolor="#DCFCE7",
            edgecolor="#15803D",
            linestyle="--",
            linewidth=1.5,
            label="Reusable Remnant",
        ),
        patches.Patch(
            facecolor="#CBD5E1",
            edgecolor="#94A3B8",
            hatch="///",
            label="True Scrap",
        ),
    ]
    ax.legend(
        handles=legend_handles,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.15),
        ncol=3,
        frameon=False,
        fontsize=8.5,
    )

    plt.tight_layout()
    return fig


def draw_impact_charts(kpis: dict) -> plt.Figure:
    """
    Renders a 2-panel business impact figure:
    - Left: Traditional (Fresh-Only) vs. OffcutOS Fresh Material Consumed (m²)
    - Right: Overall Sheet Area Breakdown (Cut Parts vs. Reusable Remnants vs. True Scrap)
    """
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.0), dpi=130)
    fig.patch.set_facecolor("#FFFFFF")

    # --- Panel 1: Fresh Material Benchmark Bar Chart ---
    labels = ["Traditional\n(Fresh Only)", "OffcutOS\n(Remnant-First)"]
    values = [
        float(kpis.get("baseline_fresh_area_sqm", 0.0)),
        float(kpis.get("offcutos_fresh_area_sqm", 0.0)),
    ]
    colors = ["#94A3B8", "#16A34A"]

    bars = ax1.bar(labels, values, color=colors, width=0.5, edgecolor="#0F172A", linewidth=1.0)
    ax1.set_title("Fresh Sheet Area Consumed (m²)", fontsize=10.5, fontweight="bold", color="#0F172A", pad=10)
    ax1.set_ylabel("Area (m²)", fontsize=9, fontweight="bold", color="#334155")
    ax1.set_ylim(0, max(values + [0.5]) * 1.28)
    ax1.grid(axis="y", linestyle="--", alpha=0.4, color="#CBD5E1")
    ax1.set_axisbelow(True)
    for spine in ["top", "right"]:
        ax1.spines[spine].set_visible(False)

    for bar, val in zip(bars, values):
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            val + max(values + [0.5]) * 0.04,
            f"{val:.2f} m²",
            ha="center",
            va="bottom",
            fontsize=9.5,
            fontweight="bold",
            color="#0F172A",
        )

    # --- Panel 2: Material Yield Breakdown Donut Chart ---
    used_sqm = max(0.0, float(kpis.get("total_used_sqm", 0.0)))
    rem_sqm = max(0.0, float(kpis.get("total_reusable_sqm", 0.0)))
    scrap_sqm = max(0.0, float(kpis.get("total_scrap_sqm", 0.0)))

    total = used_sqm + rem_sqm + scrap_sqm
    if total > 0:
        sizes = [used_sqm, rem_sqm, scrap_sqm]
        pie_labels = ["Cut Parts", "Reusable Remnant", "True Scrap"]
        pie_colors = ["#2563EB", "#22C55E", "#CBD5E1"]

        wedges, _, autotexts = ax2.pie(
            sizes,
            labels=pie_labels,
            colors=pie_colors,
            autopct=lambda p: f"{p:.1f}%" if p >= 4 else "",
            startangle=140,
            pctdistance=0.76,
            wedgeprops={"width": 0.42, "edgecolor": "#FFFFFF", "linewidth": 2},
            textprops={"fontsize": 8.5, "color": "#0F172A", "fontweight": "bold"},
        )
        for autotext in autotexts:
            autotext.set_color("#0F172A")
            autotext.set_fontsize(8)

        ax2.text(
            0,
            0,
            f"{kpis.get('reusable_yield_pct', 0.0)}%\nUseful\nYield",
            ha="center",
            va="center",
            fontsize=9.5,
            fontweight="bold",
            color="#0F172A",
        )
    else:
        ax2.text(0.5, 0.5, "No area data", ha="center", va="center", fontsize=10, color="#64748B")
        ax2.axis("off")

    ax2.set_title("Sheet Area Outcome Breakdown", fontsize=10.5, fontweight="bold", color="#0F172A", pad=10)

    plt.tight_layout()
    return fig