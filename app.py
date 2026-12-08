import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt

from sample_data import get_initial_inventory, get_sample_order
from nesting_engine import run_nesting
from visualizer import draw_sheet_blueprint

st.set_page_config(
    page_title="OffcutOS — Remnant-First 2D Nesting Engine",
    page_icon="⚙️",
    layout="wide",
)

# --- Session State Initialization ---
if "inventory_df" not in st.session_state:
    st.session_state.inventory_df = get_initial_inventory()
if "order_df" not in st.session_state:
    st.session_state.order_df = get_sample_order()
if "nesting_result" not in st.session_state:
    st.session_state.nesting_result = None

# --- Sidebar: Engine Parameters ---
with st.sidebar:
    st.header("⚙️ Engine Controls")
    kerf_mm = st.number_input("Blade / Laser Kerf (mm)", min_value=0.0, max_value=15.0, value=3.0, step=0.5)
    allow_rotation = st.toggle("Allow 90° Part Rotation", value=True)
    st.divider()
    st.subheader("Remnant Threshold")
    min_rem_w = st.number_input("Min Reusable Width (mm)", min_value=50.0, max_value=1000.0, value=200.0, step=25.0)
    min_rem_h = st.number_input("Min Reusable Height (mm)", min_value=50.0, max_value=1000.0, value=200.0, step=25.0)
    st.divider()
    if st.button("🔄 Reset Demo Data", use_container_width=True):
        st.session_state.inventory_df = get_initial_inventory()
        st.session_state.order_df = get_sample_order()
        st.session_state.nesting_result = None
        st.rerun()

# --- Header ---
st.title("OffcutOS — 2D Remnant-First Nesting Engine")
st.caption("Guillotine Best-Short-Side-Fit (BSSF) optimizer that exhausts shop offcuts before opening fresh sheets.")

tab1, tab2, tab3 = st.tabs([
    "📦 1. Live Offcut Inventory",
    "📋 2. New Cutting Order",
    "📐 3. 2D Blueprint & Impact",
])

# ==========================================
# TAB 1: LIVE OFFCUT INVENTORY
# ==========================================
with tab1:
    st.subheader("Current Shop Stock (Remnants + Fresh Sheets)")

    col_up, col_info = st.columns([2, 1])
    with col_up:
        uploaded_inv = st.file_uploader("Upload Custom Inventory CSV (optional)", type=["csv"])
        if uploaded_inv is not None:
            try:
                csv_df = pd.read_csv(uploaded_inv)
                required_cols = {"sheet_id", "material", "thickness_mm", "width_mm", "height_mm", "is_remnant", "cost_per_sqm"}
                if required_cols.issubset(csv_df.columns):
                    st.session_state.inventory_df = csv_df
                    st.success(f"Loaded {len(csv_df)} sheets from CSV.")
                else:
                    st.error(f"CSV missing required columns: {sorted(required_cols - set(csv_df.columns))}")
            except Exception as e:
                st.error(f"Failed to read CSV: {e}")

    # Placeholder filled AFTER data_editor so metrics never lag behind edits
    with col_info:
        metrics_placeholder = st.empty()

    st.caption("Edit cells directly or add rows below. Remnants (`is_remnant = True`) are always prioritized first.")
    edited_inv = st.data_editor(
        st.session_state.inventory_df,
        num_rows="dynamic",
        use_container_width=True,
        key="inv_editor",
    )
    st.session_state.inventory_df = edited_inv

    with metrics_placeholder.container():
        if not edited_inv.empty and "is_remnant" in edited_inv.columns:
            rem_flags = edited_inv["is_remnant"].fillna(False).astype(bool)
            rem_count = int(rem_flags.sum())
            fresh_count = int((~rem_flags).sum())
        else:
            rem_count = 0
            fresh_count = 0
        st.metric("Available Remnants", rem_count)
        st.metric("Fresh Full Sheets", fresh_count)

# ==========================================
# TAB 2: NEW CUTTING ORDER
# ==========================================
with tab2:
    st.subheader("Parts to Cut")

    btn_col1, btn_col2 = st.columns([1.2, 2.8])
    with btn_col1:
        if st.button("⚡ Load Sample Order", use_container_width=True):
            st.session_state.order_df = get_sample_order()
            st.rerun()

    edited_order = st.data_editor(
        st.session_state.order_df,
        num_rows="dynamic",
        use_container_width=True,
        key="order_editor",
    )
    st.session_state.order_df = edited_order

    st.divider()
    if st.button("🚀 Run Remnant-First Nesting", type="primary", use_container_width=True):
        clean_inv = st.session_state.inventory_df.dropna(subset=["sheet_id", "material", "width_mm", "height_mm"])
        clean_order = st.session_state.order_df.dropna(subset=["part_id", "material", "width_mm", "height_mm", "quantity"])

        if clean_inv.empty or clean_order.empty:
            st.error("Both Inventory and Cutting Order must contain at least one valid row.")
        else:
            st.session_state.nesting_result = run_nesting(
                inventory_df=clean_inv,
                order_df=clean_order,
                kerf_mm=kerf_mm,
                allow_rotation=allow_rotation,
                min_remnant_w=min_rem_w,
                min_remnant_h=min_rem_h,
            )
            st.success("Nesting complete! Switch to **Tab 3 (2D Blueprint & Impact)** to inspect layouts and confirm the cut.")

# ==========================================
# TAB 3: 2D BLUEPRINT & IMPACT
# ==========================================
with tab3:
    res = st.session_state.nesting_result

    if res is None:
        st.info("No nesting run yet. Go to **Tab 2 (New Cutting Order)** and click **Run Remnant-First Nesting**.")
    else:
        kpis = res["kpis"]
        sheet_plans = res["sheet_plans"]
        unplaced = res["unplaced_parts"]

        # KPI Row
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Parts Placed", f"{kpis['parts_placed']} / {kpis['total_parts_requested']}")
        c2.metric("Remnants Reused", kpis["remnants_reused"])
        c3.metric("Fresh Sheets Used", kpis["fresh_sheets_used"])
        c4.metric("Material Utilization", f"{kpis['utilization_pct']}%")
        c5.metric("Remnant Value Saved", f"₹{kpis['remnant_value_saved']:,.2f}")

        if unplaced:
            st.warning(f"{len(unplaced)} part(s) could not fit in current stock. Add matching sheets in Tab 1.")
            st.dataframe(pd.DataFrame(unplaced), use_container_width=True)

        # Action Bar: CSV Download + Confirm Cut
        st.divider()
        act_col1, act_col2 = st.columns(2)

        # Build flat CSV cutting plan
        plan_rows = []
        for plan in sheet_plans:
            for p in plan.placed_parts:
                plan_rows.append({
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
                })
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
            if st.button("✅ Confirm Cut & Update Live Inventory", type="primary", use_container_width=True):
                st.session_state.inventory_df = res["updated_inventory"]
                st.session_state.nesting_result = None
                st.success("Live inventory updated! Consumed sheets removed and new reusable remnants added.")
                st.rerun()

        # 2D Blueprints
        st.subheader("2D Cutting Blueprints")
        for plan in sheet_plans:
            fig = draw_sheet_blueprint(plan)
            st.pyplot(fig, use_container_width=True)
            plt.close(fig)

        with st.expander("View Detailed Cut Coordinates Table"):
            st.dataframe(plan_df, use_container_width=True)
