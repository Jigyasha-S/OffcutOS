import pandas as pd


def get_initial_inventory() -> pd.DataFrame:
    """
    Returns realistic sheet-metal shop stock:
    - Existing remnants (is_remnant=True) that the engine must prioritize first.
    - Standard 2440x1220 mm (8x4 ft) full sheets (is_remnant=False) as fallback.
    """
    data = [
        # --- Existing Offcuts / Remnants ---
        {
            "sheet_id": "REM-MS-01",
            "material": "Mild Steel",
            "thickness_mm": 2.0,
            "width_mm": 900,
            "height_mm": 600,
            "is_remnant": True,
            "cost_per_sqm": 1800.0,
        },
        {
            "sheet_id": "REM-MS-02",
            "material": "Mild Steel",
            "thickness_mm": 2.0,
            "width_mm": 1200,
            "height_mm": 450,
            "is_remnant": True,
            "cost_per_sqm": 1800.0,
        },
        {
            "sheet_id": "REM-SS-01",
            "material": "SS 304",
            "thickness_mm": 1.5,
            "width_mm": 800,
            "height_mm": 500,
            "is_remnant": True,
            "cost_per_sqm": 4200.0,
        },
        # --- Fresh Standard Sheets (2440 x 1220 mm) ---
        {
            "sheet_id": "NEW-MS-01",
            "material": "Mild Steel",
            "thickness_mm": 2.0,
            "width_mm": 2440,
            "height_mm": 1220,
            "is_remnant": False,
            "cost_per_sqm": 1800.0,
        },
        {
            "sheet_id": "NEW-MS-02",
            "material": "Mild Steel",
            "thickness_mm": 2.0,
            "width_mm": 2440,
            "height_mm": 1220,
            "is_remnant": False,
            "cost_per_sqm": 1800.0,
        },
        {
            "sheet_id": "NEW-SS-01",
            "material": "SS 304",
            "thickness_mm": 1.5,
            "width_mm": 2440,
            "height_mm": 1220,
            "is_remnant": False,
            "cost_per_sqm": 4200.0,
        },
    ]
    return pd.DataFrame(data)


def get_sample_order() -> pd.DataFrame:
    """
    1-click demo cutting order engineered to trigger all 3 engine behaviors:
    1. Small/medium brackets pack into REM-MS-01 and REM-MS-02 first.
    2. Larger panels spill over into NEW-MS-01.
    3. Leftover space generates both Reusable Remnants and True Scrap.
    """
    order = [
        {
            "part_id": "BRACKET-A",
            "material": "Mild Steel",
            "thickness_mm": 2.0,
            "width_mm": 400,
            "height_mm": 250,
            "quantity": 3,
        },
        {
            "part_id": "MOUNT-PLATE",
            "material": "Mild Steel",
            "thickness_mm": 2.0,
            "width_mm": 550,
            "height_mm": 400,
            "quantity": 2,
        },
        {
            "part_id": "ENCLOSURE-SIDE",
            "material": "Mild Steel",
            "thickness_mm": 2.0,
            "width_mm": 1100,
            "height_mm": 600,
            "quantity": 2,
        },
        {
            "part_id": "GUSSET-SMALL",
            "material": "Mild Steel",
            "thickness_mm": 2.0,
            "width_mm": 280,
            "height_mm": 180,
            "quantity": 4,
        },
    ]
    return pd.DataFrame(order)


if __name__ == "__main__":
    print("=== INITIAL INVENTORY ===")
    print(get_initial_inventory().to_string(index=False))
    print("\n=== SAMPLE CUTTING ORDER ===")
    print(get_sample_order().to_string(index=False))
