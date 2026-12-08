from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional
import pandas as pd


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


class GuillotineBin:
    """2D Guillotine bin using Best Short Side Fit (BSSF) + Longer Leftover Axis Split."""

    def __init__(self, width: float, height: float, kerf_mm: float = 3.0):
        self.width = float(width)
        self.height = float(height)
        self.kerf = float(kerf_mm)
        self.free_rects: List[Rect] = [Rect(0.0, 0.0, self.width, self.height)]

    def find_best_position(
        self, part_w: float, part_h: float, allow_rotation: bool
    ) -> Optional[Tuple[int, float, float, bool]]:
        """Returns (rect_index, placed_w, placed_h, rotated) or None if no fit."""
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
        """Places a part and splits the remaining space along the longer leftover axis."""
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


def run_nesting(
    inventory_df: pd.DataFrame,
    order_df: pd.DataFrame,
    kerf_mm: float = 3.0,
    allow_rotation: bool = True,
    min_remnant_w: float = 200.0,
    min_remnant_h: float = 200.0,
) -> Dict:
    """
    Runs strict remnant-first 2D Guillotine nesting across all materials and thicknesses.
    Returns sheet plans, unplaced parts, KPIs, and updated inventory preview.
    """
    inv = inventory_df.copy()
    inv["area"] = inv["width_mm"] * inv["height_mm"]

    expanded_parts = []
    for _, row in order_df.iterrows():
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
    inv_sorted = inv.sort_values(by=["is_remnant", "area"], ascending=[False, True])

    active_bins: List[Tuple[SheetPlan, GuillotineBin]] = []
    used_sheet_ids = set()
    unplaced_parts = []

    for part in expanded_parts:
        placed = False

        # 1. Try already-opened REMNANTS first
        for plan, gbin in active_bins:
            if plan.is_remnant and plan.material == part["material"] and plan.thickness_mm == part["thickness_mm"]:
                pos = gbin.place_part(part["width_mm"], part["height_mm"], allow_rotation)
                if pos is not None:
                    x, y, w, h, rot = pos
                    plan.placed_parts.append(
                        PlacedPart(part["part_id"], x, y, w, h, rot, part["material"], part["thickness_mm"])
                    )
                    placed = True
                    break
        if placed:
            continue

        # 2. Try opening an unused REMNANT from inventory
        matching_remnants = inv_sorted[
            (inv_sorted["is_remnant"] == True)
            & (inv_sorted["material"] == part["material"])
            & (inv_sorted["thickness_mm"] == part["thickness_mm"])
            & (~inv_sorted["sheet_id"].isin(used_sheet_ids))
        ]
        for _, sheet in matching_remnants.iterrows():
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
                    is_remnant=True,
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
            continue

        # 3. Try already-opened FRESH sheets
        for plan, gbin in active_bins:
            if not plan.is_remnant and plan.material == part["material"] and plan.thickness_mm == part["thickness_mm"]:
                pos = gbin.place_part(part["width_mm"], part["height_mm"], allow_rotation)
                if pos is not None:
                    x, y, w, h, rot = pos
                    plan.placed_parts.append(
                        PlacedPart(part["part_id"], x, y, w, h, rot, part["material"], part["thickness_mm"])
                    )
                    placed = True
                    break
        if placed:
            continue

        # 4. Fallback: open a new FRESH sheet
        matching_fresh = inv_sorted[
            (inv_sorted["is_remnant"] == False)
            & (inv_sorted["material"] == part["material"])
            & (inv_sorted["thickness_mm"] == part["thickness_mm"])
            & (~inv_sorted["sheet_id"].isin(used_sheet_ids))
        ]
        for _, sheet in matching_fresh.iterrows():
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
                    is_remnant=False,
                    cost_per_sqm=float(sheet["cost_per_sqm"]),
                )
                plan.placed_parts.append(
                    PlacedPart(part["part_id"], x, y, w, h, rot, part["material"], part["thickness_mm"])
                )
                active_bins.append((plan, gbin))
                used_sheet_ids.add(plan.sheet_id)
                placed = True
                break

        if not placed:
            unplaced_parts.append(part)

    sheet_plans: List[SheetPlan] = []
    new_remnants_rows = []
    remnant_counter = 1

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

    total_sheet_area = sum(p.total_area for p in sheet_plans)
    total_used_area = sum(p.used_area for p in sheet_plans)
    total_scrap_area = sum(p.scrap_area for p in sheet_plans)

    remnants_reused = sum(1 for p in sheet_plans if p.is_remnant)
    fresh_sheets_used = sum(1 for p in sheet_plans if not p.is_remnant)

    remnant_value_saved = sum(
        (p.used_area / 1_000_000.0) * p.cost_per_sqm for p in sheet_plans if p.is_remnant
    )

    kpis = {
        "total_parts_requested": len(expanded_parts),
        "parts_placed": len(expanded_parts) - len(unplaced_parts),
        "parts_unplaced": len(unplaced_parts),
        "remnants_reused": remnants_reused,
        "fresh_sheets_used": fresh_sheets_used,
        "new_remnants_generated": len(new_remnants_rows),
        "utilization_pct": round((total_used_area / total_sheet_area * 100.0), 1) if total_sheet_area > 0 else 0.0,
        "true_scrap_pct": round((total_scrap_area / total_sheet_area * 100.0), 1) if total_sheet_area > 0 else 0.0,
        "remnant_value_saved": round(remnant_value_saved, 2),
    }

    remaining_inv = inventory_df[~inventory_df["sheet_id"].isin(used_sheet_ids)].copy()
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
    print("=== NESTING KPIs ===")
    for k, v in result["kpis"].items():
        print(f"{k}: {v}")

    print("\n=== SHEET BREAKDOWN ===")
    for plan in result["sheet_plans"]:
        tag = "REMNANT" if plan.is_remnant else "FRESH"
        print(
            f"[{tag}] {plan.sheet_id} ({plan.width}x{plan.height} mm) -> "
            f"{len(plan.placed_parts)} parts | Util: {plan.utilization_pct:.1f}% | "
            f"New Remnants: {len(plan.reusable_remnants)} | Scrap rects: {len(plan.true_scrap)}"
        )
