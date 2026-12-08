import time
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt

from sample_data import get_initial_inventory, get_sample_order
from nesting_engine import run_nesting
from visualizer import draw_sheet_blueprint, draw_impact_charts

st.set_page_config(
    page_title="OffcutOS — Remnant-First 2D Nesting Engine",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- Custom CSS: Industrial Steel-Blue Theme, Card Animations & Polish ---
st.markdown(
    """
<style>
@keyframes fadeSlideIn {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
}

/* Main App Background (Cool Steel-Blue to Soft Teal — not black or white) */
.stApp {
    background: linear-gradient(155deg, #DCE7F2 0%, #E8F1F5 52%, #DFF0EC 100%);
    color: #0F172A;
}

/* Sidebar Styling */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #D0DFEC 0%, #DCE8F0 100%);
    border-right: 1px solid #B8CCE0;
}

/* Hero Banner */
.hero-banner {
    background: linear-gradient(135deg, #0F172A 0%, #1E3A5F 58%, #0F766E 100%);
    border-radius: 14px;
    padding: 22px 28px;
    margin-bottom: 18px;
    color: #F8FAFC;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 20px;
    box-shadow: 0 10px 25px rgba(15, 23, 42, 0.18);
    animation: fadeSlideIn 0.5s ease-out;
}
.hero-title {
    font-size: 1.85rem;
    font-weight: 800;
    margin: 0 0 6px 0;
    letter-spacing: -0.02em;
    color: #FFFFFF;
}
.hero-sub {
    font-size: 0.96rem;
    color: #CBD5E1;
    margin: 0 0 12px 0;
    line-height: 1.45;
}
.hero-badges {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
}
.hero-badge {
    background: rgba(255, 255, 255, 0.13);
    border: 1px solid rgba(255, 255, 255, 0.24);
    color: #E2E8F0;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
}

/* Frosted Metric Cards */
div[data-testid="stMetric"] {
    background: rgba(255, 255, 255, 0.78);
    border: 1px solid #BFD3E6;
    border-left: 4px solid #0F766E;
    border-radius: 10px;
    padding: 12px 14px;
    box-shadow: 0 3px 10px rgba(15, 23, 42, 0.05);
    transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
    animation: fadeSlideIn 0.45s ease-out;
}
div[data-testid="stMetric"]:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 18px rgba(15, 23, 42, 0.10);
    border-color: #0284C7;
}

/* Info & Eco Strips */
.eco-strip {
    background: linear-gradient(90deg, #DCFCE7 0%, #E6F7F2 100%);
    border-left: 4px solid #15803D;
    border-radius: 8px;
    padding: 12px 16px;
    margin: 10px 0 14px 0;
    color: #14532D;
    font-size: 0.92rem;
    animation: fadeSlideIn 0.5s ease-out;
}
.rack-strip {
    background: linear-gradient(90deg, #E0F2FE 0%, #EBF5FB 100%);
    border-left: 4px solid #0284C7;
    border-radius: 8px;
    padding: 11px 16px;
    margin: 8px 0 14px 0;
    color: #0C4A6E;
    font-size: 0.90rem;
    animation: fadeSlideIn 0.45s ease-out;
}

/* Tab Bar Polish */
button[data-baseweb="tab"] {
    background-color: rgba(255, 255, 255, 0.55);
    border-radius: 8px 8px 0 0;
    padding: 8px 16px;
    font-weight: 600;
}
</style>
""",
    unsafe_allow_html=True,
)


def draw_inventory_chart(inv_df: pd.DataFrame) -> plt.Figure:
    """Compact horizontal stacked bar chart of Remnant vs. Fresh stock area (m²) by material."""
    fig, ax = plt.subplots(figsize=(6.2, 2.5), dpi=130)
    fig.patch.set_facecolor("#EAF2F8")
    ax.set_facecolor("#F4F8FB")

    if inv_df is None or inv_df.empty:
        ax.text(0.5, 0.5, "No stock data", ha="center", va="center", color="#64748B", fontsize=9.5)
        ax.axis("off")
        plt.tight_layout()
        return fig

    df = inv_df.copy()
    df["width_mm"] = pd.to_numeric(df.get("width_mm", 0), errors="coerce").fillna(0.0)
    df["height_mm"] = pd.to_numeric(df.get("height_mm", 0), errors="coerce").fillna(0.0)
    df["material"] = df.get("material", "Unknown").astype(str).str.strip()
    df["is_remnant"] = df.get("is_remnant", False).fillna(False).astype(bool)
    df["area_sqm"] = (df["width_mm"] * df["height_mm"]) / 1_000_000.0
    df = df[(df["area_sqm"] > 0) & (df["material"] != "") & (df["material"].str.lower() != "nan")]

    if df.empty:
        ax.text(0.5, 0.5, "Add valid sheet dimensions", ha="center", va="center", color="#64748B", fontsize=9.5)
        ax.axis("off")
        plt.tight_layout()
        return fig

    grouped = df.groupby(["material", "is_remnant"])["area_sqm"].sum().unstack(fill_value=0.0)
    rem_vals = grouped[True] if True in grouped.columns else pd.Series(0.0, index=grouped.index)
    fresh_vals = grouped[False] if False in grouped.columns else pd.Series(0.0, index=grouped.index)

    materials = grouped.index.tolist()
    ax.barh(materials, rem_vals, color="#16A34A", edgecolor="#0F172A", linewidth=0.7, label="Remnants (Priority)")
    ax.barh(
        materials,
        fresh_vals,
        left=rem_vals,
        color="#2563EB",
        edgecolor="#0F172A",
        linewidth=0.7,
        label="Fresh Sheets",
    )

    ax.set_title("Live Stock Area by Material (m²)", fontsize=9.5, fontweight="bold", color="#0F172A", pad=6)
    ax.set_xlabel("Area (m²)", fontsize=8.5, fontweight="bold", color="#334155")
    ax.tick_params(labelsize=8, colors="#334155")
    ax.grid(axis="x", linestyle="--", alpha=0.4, color="#94A3B8")
    ax.set_axisbelow(True)
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    ax.legend(loc="lower right", frameon=True, facecolor="#FFFFFF", edgecolor="#CBD5E1", fontsize=7.5)

    plt.tight_layout()
    return fig


# --- Session State Initialization ---
if "inventory_df" not in st.session_state:
    st.session_state.inventory_df = get_initial_inventory()
if "order_df" not in st.session_state:
    st.session_state.order_df = get_sample_order()
if "nesting_result" not in st.session_state:
    st.session_state.nesting_result = None
if "last_uploaded_file" not in st.session_state:
    st.session_state.last_uploaded_file = None
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0

# --- Sidebar: Engine Parameters ---
with st.sidebar:
    st.markdown("### ⚙️ Engine Controls")
    kerf_mm = st.number_input(
        "Blade / Laser Kerf (mm)",
        min_value=0.0,
        max_value=15.0,
        value=3.0,
        step=0.5,
        help="Width of material vaporized/removed by the cutting beam or blade.",
    )
    allow_rotation = st.toggle(
        "Allow 90° Part Rotation",
        value=True,
        help="Lets the solver rotate rectangular parts 90° for tighter packing.",
    )

    st.divider()
    st.markdown("### ♻️ Remnant Threshold")
    min_rem_w = st.number_input(
        "Min Reusable Width (mm)", min_value=50.0, max_value=1000.0, value=200.0, step=25.0
    )
    min_rem_h = st.number_input(
        "Min Reusable Height (mm)", min_value=50.0, max_value=1000.0, value=200.0, step=25.0
    )

    st.divider()
    if st.button("🔄 Reset Demo Data", use_container_width=True):
        st.session_state.inventory_df = get_initial_inventory()
        st.session_state.order_df = get_sample_order()
        st.session_state.nesting_result = None
        st.session_state.last_uploaded_file = None
        st.session_state.uploader_key += 1
        st.toast("Demo inventory and sample order restored.", icon="🔄")
        st.rerun()

    st.caption("Algorithm: Guillotine BSSF + Longer Leftover Axis Split")

# --- Hero Header with Inline SVG Graphic ---
st.markdown(
    """
<div class="hero-banner">
  <div>
    <div class="hero-title">OffcutOS — 2D Remnant-First Nesting Engine</div>
    <div class="hero-sub">
      Industrial Guillotine BSSF optimizer that exhausts shop floor offcuts before opening fresh stock sheets,
      quantifying ₹ savings, steel recovery, and CO₂ avoided in real time.
    </div>
    <div class="hero-badges">
      <span class="hero-badge">♻️ Remnant-First Priority</span>
      <span class="hero-badge">📐 Guillotine BSSF + Kerf</span>
      <span class="hero-badge">📊 Live ROI &amp; CO₂ Benchmark</span>
      <span class="hero-badge">🔄 Closed-Loop Inventory</span>
    </div>
  </div>
  <svg width="168" height="96" viewBox="0 0 168 96" fill="none" xmlns="http://www.w3.org/2000/svg" style="flex-shrink:0;">
    <rect x="3" y="3" width="162" height="90" rx="6" fill="#0F172A" stroke="#38BDF8" stroke-width="2"/>
    <rect x="9" y="9" width="66" height="44" rx="3" fill="#2563EB" stroke="#E2E8F0" stroke-width="1.2"/>
    <rect x="79" y="9" width="44" height="44" rx="3" fill="#D97706" stroke="#E2E8F0" stroke-width="1.2"/>
    <rect x="9" y="57" width="114" height="30" rx="3" fill="#0D9488" stroke="#E2E8F0" stroke-width="1.2"/>
    <rect x="127" y="9" width="32" height="78" rx="3" fill="#14532D" fill-opacity="0.7" stroke="#4ADE80" stroke-width="1.6" stroke-dasharray="4 3"/>
    <text x="42" y="34" fill="#FFFFFF" font-size="9" font-family="sans-serif" font-weight="bold" text-anchor="middle">PART A</text>
    <text x="101" y="34" fill="#FFFFFF" font-size="9" font-family="sans-serif" font-weight="bold" text-anchor="middle">90°</text>
    <text x="66" y="75" fill="#FFFFFF" font-size="9" font-family="sans-serif" font-weight="bold" text-anchor="middle">PART B</text>
    <text x="143" y="51" fill="#86EFAC" font-size="8" font-family="sans-serif" font-weight="bold" text-anchor="middle">REM</text>
  </svg>
</div>
""",
    unsafe_allow_html=True,
)

# --- Main 3-Tab Workflow ---
tab1, tab2, tab3 = st.tabs(
    [
        "📦 1. Live Offcut Inventory",
        "📋 2. New Cutting Order",
        "📐 3. Blueprints & Impact Dashboard",
    ]
)

# ==========================================
# TAB 1: LIVE OFFCUT INVENTORY (UPGRADED)
# ==========================================
with tab1:
    # Top KPI Row placeholder (filled after data_editor for instant sync)
    inv_kpi_placeholder = st.empty()

    st.markdown(
        """
<div class="rack-strip">
  🏭 <strong>Smart Rack Priority:</strong> Every sheet marked <code>Remnant</code> is automatically scanned and packed
  <strong>smallest-fit-first</strong> before the engine touches a fresh full sheet.
</div>
""",
        unsafe_allow_html=True,
    )

    col_chart, col_up = st.columns([1.35, 1.0])
    with col_chart:
        inv_chart_placeholder = st.empty()

    with col_up:
        st.markdown("#### 📥 Import Custom Stock CSV")
        uploaded_inv = st.file_uploader(
            "Upload shop inventory CSV (optional)",
            type=["csv"],
            key=f"inv_uploader_{st.session_state.uploader_key}",
        )
        if uploaded_inv is not None:
            file_token = (uploaded_inv.name, uploaded_inv.size)
            if file_token != st.session_state.last_uploaded_file:
                try:
                    csv_df = pd.read_csv(uploaded_inv)
                    required_cols = {
                        "sheet_id",
                        "material",
                        "thickness_mm",
                        "width_mm",
                        "height_mm",
                        "is_remnant",
                        "cost_per_sqm",
                    }
                    if required_cols.issubset(csv_df.columns):
                        st.session_state.inventory_df = csv_df
                        st.session_state.last_uploaded_file = file_token
                        st.toast(f"Loaded {len(csv_df)} sheets from {uploaded_inv.name}", icon="✅")
                    else:
                        missing = sorted(required_cols - set(csv_df.columns))
                        st.error(f"CSV missing required columns: {missing}")
                except Exception as e:
                    st.error(f"Failed to read CSV: {e}")

        st.caption("Required columns: `sheet_id`, `material`, `thickness_mm`, `width_mm`, `height_mm`, `is_remnant`, `cost_per_sqm`.")

    st.markdown("#### ✏️ Interactive Shop Floor Stock Table")
    edited_inv = st.data_editor(
        st.session_state.inventory_df,
        num_rows="dynamic",
        use_container_width=True,
        key="inv_editor",
        column_config={
            "sheet_id": st.column_config.TextColumn("Sheet ID", required=True),
            "material": st.column_config.TextColumn("Material", required=True),
            "thickness_mm": st.column_config.NumberColumn("Thickness (mm)", min_value=0.1, format="%.1f mm"),
            "width_mm": st.column_config.NumberColumn("Width (mm)", min_value=1.0, format="%.0f mm"),
            "height_mm": st.column_config.NumberColumn("Height (mm)", min_value=1.0, format="%.0f mm"),
            "is_remnant": st.column_config.CheckboxColumn("Remnant?"),
            "cost_per_sqm": st.column_config.NumberColumn("Cost (₹/m²)", min_value=0.0, format="₹%.0f"),
        },
    )
    st.session_state.inventory_df = edited_inv

    # Populate Tab 1 KPIs & Stock Chart from latest edited_inv
    with inv_kpi_placeholder.container():
        if not edited_inv.empty:
            w_s = pd.to_numeric(edited_inv.get("width_mm", 0), errors="coerce").fillna(0.0)
            h_s = pd.to_numeric(edited_inv.get("height_mm", 0), errors="coerce").fillna(0.0)
            c_s = pd.to_numeric(edited_inv.get("cost_per_sqm", 0), errors="coerce").fillna(0.0)
            rem_flags = edited_inv.get("is_remnant", False).fillna(False).astype(bool)

            area_sqm_series = (w_s * h_s) / 1_000_000.0
            rem_count = int(rem_flags.sum())
            fresh_count = int((~rem_flags).sum())
            total_area_sqm = float(area_sqm_series.sum())
            total_value_inr = float((area_sqm_series * c_s).sum())
        else:
            rem_count = fresh_count = 0
            total_area_sqm = total_value_inr = 0.0

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("♻️ Available Remnants", rem_count)
        k2.metric("📄 Fresh Full Sheets", fresh_count)
        k3.metric("📐 Total Stock Area", f"{total_area_sqm:.2f} m²")
        k4.metric("💰 Total Stock Value", f"₹{total_value_inr:,.0f}")

    with inv_chart_placeholder.container():
        inv_fig = draw_inventory_chart(edited_inv)
        st.pyplot(inv_fig, use_container_width=True)
        plt.close(inv_fig)

# ==========================================
# TAB 2: NEW CUTTING ORDER
# ==========================================
with tab2:
    st.subheader("Parts to Cut")

    btn_col1, btn_col2 = st.columns([1.3, 2.7])
    with btn_col1:
        if st.button("⚡ Load Sample Order", use_container_width=True):
            st.session_state.order_df = get_sample_order()
            st.toast("Sample cutting order loaded.", icon="⚡")
            st.rerun()

    edited_order = st.data_editor(
        st.session_state.order_df,
        num_rows="dynamic",
        use_container_width=True,
        key="order_editor",
        column_config={
            "part_id": st.column_config.TextColumn("Part ID", required=True),
            "material": st.column_config.TextColumn("Material", required=True),
            "thickness_mm": st.column_config.NumberColumn("Thickness (mm)", min_value=0.1, format="%.1f mm"),
            "width_mm": st.column_config.NumberColumn("Width (mm)", min_value=1.0, format="%.0f mm"),
            "height_mm": st.column_config.NumberColumn("Height (mm)", min_value=1.0, format="%.0f mm"),
            "quantity": st.column_config.NumberColumn("Qty", min_value=1, step=1, format="%d"),
        },
    )
    st.session_state.order_df = edited_order

    st.divider()
    if st.button("🚀 Run Remnant-First Nesting", type="primary", use_container_width=True):
        with st.status("Running OffcutOS Guillotine BSSF Engine...", expanded=True) as status:
            st.write("1/3 Sanitizing shop stock and sorting parts by area...")
            time.sleep(0.22)
            st.write("2/3 Packing onto existing remnants first (kerf & 90° rotation active)...")
            result = run_nesting(
                inventory_df=st.session_state.inventory_df,
                order_df=st.session_state.order_df,
                kerf_mm=kerf_mm,
                allow_rotation=allow_rotation,
                min_remnant_w=min_rem_w,
                min_remnant_h=min_rem_h,
            )
            time.sleep(0.22)
            st.write("3/3 Benchmarking against traditional fresh-sheet baseline & calculating CO₂ impact...")
            time.sleep(0.2)

            if result["kpis"]["total_parts_requested"] == 0:
                status.update(label="No valid cutting parts found.", state="error", expanded=False)
                st.error("Add at least one valid row (positive dimensions and quantity) to run nesting.")
            else:
                st.session_state.nesting_result = result
                status.update(label="Nesting complete! Open Tab 3 to inspect blueprints and impact.", state="complete", expanded=False)
                st.toast("Nesting complete! Switch to Tab 3.", icon="🎯")
                st.success(
                    f"Placed **{result['kpis']['parts_placed']}/{result['kpis']['total_parts_requested']}** parts — "
                    f"reused **{result['kpis']['remnants_reused']}** remnant(s) and saved "
                    f"**₹{result['kpis']['remnant_value_saved']:,.2f}**. Open **Tab 3** to view blueprints."
                )

# ==========================================
# TAB 3: BLUEPRINTS & IMPACT DASHBOARD
# ==========================================
with tab3:
    res = st.session_state.nesting_result

    if res is None:
        st.info(
            "No nesting run yet. Go to **Tab 2 (New Cutting Order)** and click **🚀 Run Remnant-First Nesting**."
        )
    else:
        kpis = res["kpis"]
        sheet_plans = res["sheet_plans"]
        unplaced = res["unplaced_parts"]

        # Row 1: Core Operational KPIs
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Parts Placed", f"{kpis['parts_placed']} / {kpis['total_parts_requested']}")
        c2.metric("Remnants Reused", kpis["remnants_reused"])
        c3.metric(
            "Fresh Sheets Used",
            kpis["fresh_sheets_used"],
            delta=f"-{kpis['fresh_sheets_saved']} vs baseline" if kpis["fresh_sheets_saved"] > 0 else "0 saved",
            delta_color="normal",
        )
        c4.metric("Fresh Material Saved", f"{kpis['fresh_material_saved_pct']}%")
        c5.metric("Remnant Value Saved", f"₹{kpis['remnant_value_saved']:,.2f}")

        # Sustainability & ROI Banner
        st.markdown(
            f"""
<div class="eco-strip">
  🌱 <strong>Sustainability &amp; Yield Impact:</strong>
  Reused <strong>{kpis['steel_reused_kg']:.1f} kg</strong> of existing steel offcuts &nbsp;|&nbsp;
  Avoided <strong>{kpis['co2_avoided_kg']:.1f} kg CO₂</strong> emissions &nbsp;|&nbsp;
  Useful Sheet Yield (Cut + New Remnants): <strong>{kpis['reusable_yield_pct']}%</strong> &nbsp;|&nbsp;
  True Scrap: <strong>{kpis['true_scrap_pct']}%</strong>
</div>
""",
            unsafe_allow_html=True,
        )

        if unplaced:
            st.warning(
                f"{len(unplaced)} part(s) could not fit in current stock. Add matching sheets in Tab 1."
            )
            st.dataframe(pd.DataFrame(unplaced), use_container_width=True)

        # Action Bar: CSV Download + Confirm Cut
        act_col1, act_col2 = st.columns(2)

        plan_rows = []
        for plan in sheet_plans:
            for p in plan.placed_parts:
                plan_rows.append(
                    {
                        "sheet_id": plan.sheet_id,
                        "sheet_type": "Remnant" if plan.is_remnant else "Fresh",
                        "part_id": p.part_id,
                        "material": p.material,
                        "thickness_mm": p.thickness_mm,
                        "x_mm": round(p.x, 1),
                        "y_mm": round(p.y, 1),
                        "cut_width_mm": round(p.width, 1),
                        "cut_height_mm": round(p.height, 1),
                        "rotated_90": p.rotated,
                    }
                )
        plan_df = pd.DataFrame(plan_rows)

        with act_col1:
            st.download_button(
                label="⬇️ Download Cutting Plan CSV",
                data=plan_df.to_csv(index=False).encode("utf-8"),
                file_name="offcut_os_cutting_plan.csv",
                mime="text/csv",
                use_container_width=True,
                disabled=plan_df.empty,
            )

        with act_col2:
            if st.button(
                "✅ Confirm Cut & Update Live Inventory",
                type="primary",
                use_container_width=True,
                disabled=len(sheet_plans) == 0,
            ):
                st.session_state.inventory_df = res["updated_inventory"]
                st.session_state.nesting_result = None
                st.toast(
                    f"Inventory updated! Added {kpis['new_remnants_generated']} new reusable remnant(s).",
                    icon="✅",
                )
                st.rerun()

        st.divider()

        # Analytics Charts Section
        st.subheader("📊 Benchmark & Material Yield Analytics")
        impact_fig = draw_impact_charts(kpis)
        st.pyplot(impact_fig, use_container_width=True)
        plt.close(impact_fig)

        st.divider()

        # Interactive 2D Blueprints
        st.subheader("📐 Interactive 2D Cutting Blueprints")
        if sheet_plans:
            sheet_tab_labels = [
                f"{'♻️' if p.is_remnant else '📄'} {p.sheet_id} ({p.utilization_pct:.0f}% cut)"
                for p in sheet_plans
            ]
            bp_tabs = st.tabs(sheet_tab_labels)
            for bp_tab, plan in zip(bp_tabs, sheet_plans):
                with bp_tab:
                    fig = draw_sheet_blueprint(plan)
                    st.pyplot(fig, use_container_width=True)
                    plt.close(fig)
        else:
            st.info("No sheets were used in this run.")

        with st.expander("📋 View Detailed Cut Coordinates Table"):
            st.dataframe(plan_df, use_container_width=True)