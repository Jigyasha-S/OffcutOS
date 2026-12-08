import matplotlib.pyplot as plt
import matplotlib.patches as patches
from nesting_engine import SheetPlan

# Distinct, high-contrast color palette for cut parts
PART_COLORS = [
    "#3B82F6",  # Blue
    "#F59E0B",  # Amber
    "#8B5CF6",  # Purple
    "#06B6D4",  # Cyan
    "#EC4899",  # Pink
    "#14B8A6",  # Teal
    "#F97316",  # Orange
    "#6366F1",  # Indigo
]


def draw_sheet_blueprint(plan: SheetPlan) -> plt.Figure:
    """
    Renders a 2D cutting blueprint for a single SheetPlan:
    - Solid colored rectangles: Placed parts (with ID, dimensions, and rotation tag)
    - Green dashed rectangles: Reusable remnants
    - Gray hatched rectangles: True scrap
    """
    aspect = plan.height / plan.width if plan.width > 0 else 0.5
    fig_w = 10.0
    fig_h = max(3.5, min(7.5, fig_w * aspect + 1.2))

    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=120)

    # Sheet background (kerf & unallocated baseline)
    sheet_bg = patches.Rectangle(
        (0, 0),
        plan.width,
        plan.height,
        linewidth=2.0,
        edgecolor="#1E293B",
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
            alpha=0.75,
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
            alpha=0.85,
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

    # 3. Draw Placed Parts (solid color with labels)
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
            alpha=0.9,
            zorder=5,
        )
        ax.add_patch(rect)

        # Only draw full label if the part is large enough to stay readable
        if part.width >= plan.width * 0.07 and part.height >= plan.height * 0.07:
            rot_tag = " [90°]" if part.rotated else ""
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

    # Axes & formatting
    ax.set_xlim(-plan.width * 0.02, plan.width * 1.02)
    ax.set_ylim(-plan.height * 0.03, plan.height * 1.03)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("Width (mm)", fontsize=9, fontweight="bold", color="#334155")
    ax.set_ylabel("Height (mm)", fontsize=9, fontweight="bold", color="#334155")

    tag = "EXISTING REMNANT" if plan.is_remnant else "FRESH SHEET"
    ax.set_title(
        f"[{tag}] {plan.sheet_id} — {plan.material} ({plan.thickness_mm} mm) | "
        f"{int(plan.width)}×{int(plan.height)} mm | Util: {plan.utilization_pct:.1f}%",
        fontsize=10.5,
        fontweight="bold",
        color="#0F172A",
        pad=10,
    )

    # Legend placed cleanly below the chart
    legend_handles = [
        patches.Patch(facecolor="#3B82F6", edgecolor="#0F172A", label="Cut Parts"),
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
        bbox_to_anchor=(0.5, -0.14),
        ncol=3,
        frameon=False,
        fontsize=8.5,
    )

    plt.tight_layout()
    return fig


if __name__ == "__main__":
    from sample_data import get_initial_inventory, get_sample_order
    from nesting_engine import run_nesting

    res = run_nesting(get_initial_inventory(), get_sample_order())
    for sheet_plan in res["sheet_plans"]:
        figure = draw_sheet_blueprint(sheet_plan)
        plt.close(figure)
    print(f"SUCCESS: Rendered {len(res['sheet_plans'])} 2D blueprints with zero errors.")
