# OffcutOS — 2D Remnant-First Nesting Engine

**Vertical:** Industrial / Business Environment  
**Live App:** *(Add your Streamlit Community Cloud URL here right after deploying)*

## Problem Statement
Small and mid-sized sheet-metal and fabrication shops lose 15%–30% of raw material value because leftover offcuts (remnants) sit untracked in racks while operators keep cutting new parts from fresh standard sheets (2440×1220 mm).

## Solution
**OffcutOS** is a web-based 2D Remnant-First Nesting Engine that automatically packs cutting orders onto existing shop offcuts *before* opening fresh sheets, then classifies leftover space into **Reusable Remnants** vs. **True Scrap** and updates live shop inventory.

## Core Architecture
- **Backend (`nesting_engine.py`):** 2D Guillotine Bin-Packing using **Best Short Side Fit (BSSF)** + **Longer Leftover Axis Split**, strict remnant-first priority, configurable blade/laser kerf allowance (mm), 90° part rotation toggle, and automatic remnant-vs-scrap classification.
- **Visualizer (`visualizer.py`):** High-contrast Matplotlib 2D cutting blueprints showing solid color-coded parts with dimensions/rotation tags, green dashed reusable remnants, and gray hatched true scrap.
- **Frontend (`app.py`):** 3-tab Streamlit workflow:
  1. **Live Offcut Inventory:** View/edit stock or upload a custom CSV.
  2. **New Cutting Order:** 1-click sample order or custom part list with live nesting execution.
  3. **2D Blueprint & Impact:** KPIs (Parts Placed, Remnants Reused, Fresh Sheets Used, Material Utilization, ₹ Value Saved), downloadable CSV cutting plan, and **Confirm Cut & Update Live Inventory** via `st.session_state`.

## Tech Stack
- Python, Streamlit, Pandas, Matplotlib, NumPy

## Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py