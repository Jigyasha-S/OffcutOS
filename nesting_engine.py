from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
import re
import pandas as pd

# Physical constants for steel impact metrics
STEEL_DENSITY_KG_PER_SQM_MM = 7.85  # 1 sqm of 1 mm steel = 7.85 kg
CO2_KG_PER_KG_STEEL = 1.85          # World Steel Association average


@dataclass
class Rect:
    x: float
    y: float
    width: float
    height: float

    @property
    def area(self) -> float:
        return self.width * self.height


@dataclass
class PlacedPart:
    part_id: str
    x: float
    y: float
    width: float
    height: float
    rotated: bool
    material: str
    thickness_mm: float


@dataclass
class SheetPlan:
    sheet_id: str
    material: str
    thickness_mm: float
    width: float
    height: float
    is_remnant: bool
    cost_per_sqm: float
    placed_parts: List[PlacedPart] = field(default_factory=list)
    reusable_remnants: List[Rect] = field(default_factory=list)
    true_scrap: List[Rect] = field(default_factory=list)

    @property
    def total_area(self) -> float:
        return self.width * self.height

    @property
    def used_area(self) -> float:
        return sum(p.width * p.height for p in self.placed_parts)

    @property
    def reusable_area(self) -> float:
        return sum(r.area for r in self.reusable_remnants)

    @property
    def scrap_area(self) -> float:
        return max(0.0, self.total_area - self.used_area - self.reusable_area)

    @property
    def utilization_pct(self) -> float:
        return (self.used_area / self.total_area * 100.0) if self.total_area > 0 else 0.0

    @property
    def reusable_pct(self) -> float:
        return (self.reusable_area / self.total_area * 100.0) if self.total_area > 0 else 0.0

    @property
    def scrap_pct(self) -> float:
        return (self.scrap_area / self.total_area * 100.0) if self.total_area > 0 else 0.0


class GuillotineBin:
    """2D Guillotine bin using Best Short Side Fit (BSSF) + Longer Leftover Axis Split."""

    def __init__(self, width: float, height: float, kerf_mm: float = 3.0):
        self.width = float(width)
        self.height = float(height)
        self.kerf = max(0.0, float(kerf_mm))
        self.free_rects: List[Rect] = [Rect(0.0, 0.0, self.width, self.height)]

    def find_best_position(
        self, part_w: float, part_h: float, allow_rotation: bool
    ) -> Optional[Tuple[int, float, float, bool]]:
        best_score = (float("inf"), float("inf"))
        best_choice = None

        orientations = [(part_w, part_h, False)]
        if allow_rotation and part_w != part_h:
            orientations.append((part_h, part_w, True))

        for idx, rect in enumerate(self.free_rects):
            for w, h, rotated in orientations:
                if w <= rect.width + 1e-6 and h <= rect.height + 1e-6:
                    leftover_w = rect.width - w
                    leftover_h = rect.height - h
                    short_side = min(leftover_w, leftover_h)
                    long_side = max(leftover_w, leftover_h)
                    score = (short_side, long_side)

                    if score < best_score:
                        best_score = score
                        best_choice = (idx, w, h, rotated)

        return best_choice

    def place_part(
        self, part_w: float, part_h: float, allow_rotation: bool
    ) -> Optional[Tuple[float, float, float, float, bool]]:
        choice = self.find_best_position(part_w, part_h, allow_rotation)
        if choice is None:
            return None

        idx, w, h, rotated = choice
        rect = self.free_rects.pop(idx)

        used_w = min(rect.width, w + self.kerf)
        used_h = min(rect.height, h + self.kerf)

        rem_w = rect.width - used_w
        rem_h = rect.height - used_h

        if rem_w >= rem_h:
            if rem_w > 1e-6:
                self.free_rects.append(Rect(rect.x + used_w, rect.y, rem_w, rect.height))
            if rem_h > 1e-6:
                self.free_rects.append(Rect(rect.x, rect.y + used_h, used_w, rem_h))
        else:
            if rem_h > 1e-6:
                self.free_rects.append(Rect(rect.x, rect.y + used_h, rect.width, rem_h))
            if rem_w > 1e-6:
                self.free_rects.append(Rect(rect.x + used_w, rect.y, rem_w, used_h))

        return (rect.x, rect.y, w, h, rotated)


def _parse_bool(val) -> bool:
    if isinstance(val, bool):
        return val
    if pd.isna(val):
        return False
    return str(val).strip().lower() in {"true", "1", "yes", "y"}


def _sanitize_inventory(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["sheet_id", "material", "thickness_mm", "width_mm", "height_mm", "is_remnant", "cost_per_sqm"])
    inv = df.copy()
    inv["sheet_id"] = inv["sheet_id"].astype(str).str.strip()
    inv["material"] = inv["material"].astype(str).str.strip()
    for col in ["thickness_mm", "width_mm", "height_mm", "cost_per_sqm"]:
        inv[col] = pd.to_numeric(inv[col], errors="coerce")
    inv["is_remnant"] = inv["is_remnant"].apply(_parse_bool)
    inv["cost_per_sqm"] = inv["cost_per_sqm"].fillna(0.0).clip(lower=0.0)
    inv = inv.dropna(subset=["thickness_mm", "width_mm", "height_mm"])
    inv = inv[
        (inv["sheet_id"] != "")
        & (inv["sheet_id"].str.lower() != "nan")
        & (inv["width_mm"] > 0)
        & (inv["height_mm"] > 0)
        & (inv["thickness_mm"] > 0)
    ]
    return inv.reset_index(drop=True)


def _sanitize_order(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["part_id", "material", "thickness_mm", "width_mm", "height_mm", "quantity"])
    order = df.copy()
    order["part_id"] = order["part_id"].astype(str).str.strip()
    order["material"] = order["material"].astype(str).str.strip()
    for col in ["thickness_mm", "width_mm", "height_mm", "quantity"]:
        order[col] = pd.to_numeric(order[col], errors="coerce")
    order = order.dropna(subset=["thickness_mm", "width_mm", "height_mm", "quantity"])
    order["quantity"] = order["quantity"].astype(int)
    order = order[
        (order["part_id"] != "")
        & (order["part_id"].str.lower() != "nan")
        & (order["width_mm"] > 0)
        & (order["height_mm"] > 0)
        & (order["thickness_mm"] > 0)
        & (order["quantity"] > 0)
    ]
    return order.reset_index(drop=True)


def _next_remnant_start_index(inventory_df: pd.DataFrame) -> int:
    max_num = 0
    if not inventory_df.empty and "sheet_id" in inventory_df.columns:
        for sid in inventory_df["sheet_id"].astype(str):
            match = re.match(r"^REM-NEW-(\d+)$", sid.strip())
            if match:
                max_num = max(max_num, int(match.group(1)))
    return max_num + 1


def _pack_parts(
    inv_df: pd.DataFrame,
    expanded_parts: List[Dict],
    kerf_mm: float,
    allow_rotation: bool,
    remnant_first: bool = True,
) -> Tuple[List[Tuple[SheetPlan, GuillotineBin]], set, List[Dict]]:
    if inv_df.empty or not expanded_parts:
        return [], set(), list(expanded_parts)

    inv = inv_df.copy()
    inv["area"] = inv["width_mm"] * inv["height_mm"]
    inv_sorted = inv.sort_values(by=["is_remnant", "area"], ascending=[False, True])

    active_bins: List[Tuple[SheetPlan, GuillotineBin]] = []
    used_sheet_ids = set()
    unplaced_parts = []

    sheet_tiers = [True, False] if remnant_first else [False]

    for part in expanded_parts:
        placed = False

        for is_rem_tier in sheet_tiers:
            # 1. Try already-opened sheets in this tier
            for plan, gbin in active_bins:
                if (
                    plan.is_remnant == is_rem_tier
                    and plan.material == part["material"]
                    and abs(plan.thickness_mm - part["thickness_mm"]) < 1e-6
                ):
                    pos = gbin.place_part(part["width_mm"], part["height_mm"], allow_rotation)
                    if pos is not None:
                        x, y, w, h, rot = pos
                        plan.placed_parts.append(
                            PlacedPart(part["part_id"], x, y, w, h, rot, part["material"], part["thickness_mm"])
                        )
                        placed = True
                        break
            if placed:
                break

            # 2. Try opening an unused sheet in this tier
            matching = inv_sorted[
                (inv_sorted["is_remnant"] == is_rem_tier)
                & (inv_sorted["material"] == part["material"])
                & ((inv_sorted["thickness_mm"] - part["thickness_mm"]).abs() < 1e-6)
                & (~inv_sorted["sheet_id"].isin(used_sheet_ids))
            ]
            for _, sheet in matching.iterrows():
                gbin = GuillotineBin(sheet["width_mm"], sheet["height_mm"], kerf_mm=kerf_mm)
                pos = gbin.place_part(part["width_mm"], part["height_mm"], allow_rotation)
                if pos is not None:
                    x, y, w, h, rot = pos
                    plan = SheetPlan(
                        sheet_id=str(sheet["sheet_id"]),
                        material=str(sheet["material"]),
                        thickness_mm=float(sheet["thickness_mm"]),
                        width=float(sheet["width_mm"]),
                        height=float(sheet["height_mm"]),
                        is_remnant=bool(sheet["is_remnant"]),
                        cost_per_sqm=float(sheet["cost_per_sqm"]),
                    )
                    plan.placed_parts.append(
                        PlacedPart(part["part_id"], x, y, w, h, rot, part["material"], part["thickness_mm"])
                    )
                    active_bins.append((plan, gbin))
                    used_sheet_ids.add(plan.sheet_id)
                    placed = True
                    break
            if placed:
                break

        if not placed:
            unplaced_parts.append(part)

    return active_bins, used_sheet_ids, unplaced_parts


def run_nesting(
    inventory_df: pd.DataFrame,
    order_df: pd.DataFrame,
    kerf_mm: float = 3.0,
    allow_rotation: bool = True,
    min_remnant_w: float = 200.0,
    min_remnant_h: float = 200.0,
) -> Dict:
    """
    Runs strict remnant-first 2D Guillotine nesting and compares it against
    a traditional fresh-sheets-only baseline.
    """
    clean_inv = _sanitize_inventory(inventory_df)
    clean_order = _sanitize_order(order_df)

    expanded_parts = []
    for _, row in clean_order.iterrows():
        qty = int(row["quantity"])
        for i in range(1, qty + 1):
            expanded_parts.append(
                {
                    "part_id": f"{row['part_id']}-{i}" if qty > 1 else str(row["part_id"]),
                    "material": str(row["material"]),
                    "thickness_mm": float(row["thickness_mm"]),
                    "width_mm": float(row["width_mm"]),
                    "height_mm": float(row["height_mm"]),
                    "area": float(row["width_mm"]) * float(row["height_mm"]),
                }
            )

    expanded_parts.sort(key=lambda p: (p["area"], max(p["width_mm"], p["height_mm"])), reverse=True)

    # --- Primary Run: OffcutOS (Remnant-First) ---
    active_bins, used_sheet_ids, unplaced_parts = _pack_parts(
        clean_inv, expanded_parts, kerf_mm=kerf_mm, allow_rotation=allow_rotation, remnant_first=True
    )

    sheet_plans: List[SheetPlan] = []
    new_remnants_rows = []
    remnant_counter = _next_remnant_start_index(clean_inv)

    for plan, gbin in active_bins:
        for rect in gbin.free_rects:
            fits_normal = rect.width >= min_remnant_w and rect.height >= min_remnant_h
            fits_rotated = rect.width >= min_remnant_h and rect.height >= min_remnant_w
            if fits_normal or fits_rotated:
                plan.reusable_remnants.append(rect)
                new_remnants_rows.append(
                    {
                        "sheet_id": f"REM-NEW-{remnant_counter:02d}",
                        "material": plan.material,
                        "thickness_mm": plan.thickness_mm,
                        "width_mm": round(rect.width, 1),
                        "height_mm": round(rect.height, 1),
                        "is_remnant": True,
                        "cost_per_sqm": plan.cost_per_sqm,
                    }
                )
                remnant_counter += 1
            else:
                plan.true_scrap.append(rect)
        sheet_plans.append(plan)

    # --- Baseline Run: Traditional Shop (Fresh Sheets Only) ---
    base_bins, _, _ = _pack_parts(
        clean_inv, expanded_parts, kerf_mm=kerf_mm, allow_rotation=allow_rotation, remnant_first=False
    )
    baseline_fresh_sheets = len(base_bins)
    baseline_fresh_used_area = sum(p.used_area for p, _ in base_bins)

    # --- KPI & Impact Calculations ---
    total_sheet_area = sum(p.total_area for p in sheet_plans)
    total_used_area = sum(p.used_area for p in sheet_plans)
    total_reusable_area = sum(p.reusable_area for p in sheet_plans)
    total_scrap_area = sum(p.scrap_area for p in sheet_plans)

    remnant_used_area = sum(p.used_area for p in sheet_plans if p.is_remnant)
    fresh_used_area = sum(p.used_area for p in sheet_plans if not p.is_remnant)

    remnants_reused = sum(1 for p in sheet_plans if p.is_remnant)
    fresh_sheets_used = sum(1 for p in sheet_plans if not p.is_remnant)

    remnant_value_saved = sum(
        (p.used_area / 1_000_000.0) * p.cost_per_sqm for p in sheet_plans if p.is_remnant
    )
    steel_reused_kg = sum(
        (p.used_area / 1_000_000.0) * p.thickness_mm * STEEL_DENSITY_KG_PER_SQM_MM
        for p in sheet_plans
        if p.is_remnant
    )
    co2_avoided_kg = steel_reused_kg * CO2_KG_PER_KG_STEEL

    fresh_material_saved_pct = (
        (remnant_used_area / total_used_area * 100.0) if total_used_area > 0 else 0.0
    )

    kpis = {
        "total_parts_requested": len(expanded_parts),
        "parts_placed": len(expanded_parts) - len(unplaced_parts),
        "parts_unplaced": len(unplaced_parts),
        "remnants_reused": remnants_reused,
        "fresh_sheets_used": fresh_sheets_used,
        "baseline_fresh_sheets": baseline_fresh_sheets,
        "fresh_sheets_saved": max(0, baseline_fresh_sheets - fresh_sheets_used),
        "new_remnants_generated": len(new_remnants_rows),
        "utilization_pct": round((total_used_area / total_sheet_area * 100.0), 1) if total_sheet_area > 0 else 0.0,
        "reusable_yield_pct": round(((total_used_area + total_reusable_area) / total_sheet_area * 100.0), 1)
        if total_sheet_area > 0
        else 0.0,
        "true_scrap_pct": round((total_scrap_area / total_sheet_area * 100.0), 1) if total_sheet_area > 0 else 0.0,
        "fresh_material_saved_pct": round(fresh_material_saved_pct, 1),
        "remnant_value_saved": round(remnant_value_saved, 2),
        "steel_reused_kg": round(steel_reused_kg, 2),
        "co2_avoided_kg": round(co2_avoided_kg, 2),
        "baseline_fresh_area_sqm": round(baseline_fresh_used_area / 1_000_000.0, 2),
        "offcutos_fresh_area_sqm": round(fresh_used_area / 1_000_000.0, 2),
        "total_used_sqm": round(total_used_area / 1_000_000.0, 2),
        "total_reusable_sqm": round(total_reusable_area / 1_000_000.0, 2),
        "total_scrap_sqm": round(total_scrap_area / 1_000_000.0, 2),
    }

    remaining_inv = clean_inv[~clean_inv["sheet_id"].isin(used_sheet_ids)].copy()
    if new_remnants_rows:
        updated_inventory = pd.concat([remaining_inv, pd.DataFrame(new_remnants_rows)], ignore_index=True)
    else:
        updated_inventory = remaining_inv.reset_index(drop=True)

    return {
        "sheet_plans": sheet_plans,
        "unplaced_parts": unplaced_parts,
        "kpis": kpis,
        "updated_inventory": updated_inventory,
    }


if __name__ == "__main__":
    from sample_data import get_initial_inventory, get_sample_order

    result = run_nesting(get_initial_inventory(), get_sample_order())
    print("=== UPGRADED NESTING KPIs ===")
    for k, v in result["kpis"].items():
        print(f"{k}: {v}")