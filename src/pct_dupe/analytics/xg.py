"""A coarse expected-goals estimate from the two shot zones EA's events record.

Each shot is worth the conversion rate of its zone (inside or outside the box),
fitted by least squares to every saved player-match. Real xG models also use
distance, angle, body part and defender positions, none of which are available.
"""

import numpy as np
import pandas as pd

# Below this many shots in either zone, both zones use the overall conversion rate.
MIN_ZONE_SHOTS = 30


def fit_shot_values(table: pd.DataFrame) -> tuple[float, float]:
    """(value of a shot inside the box, value of a shot outside it)."""
    zones = table[["box_shots", "outside_shots"]].to_numpy(float)
    goals = table["goals"].to_numpy(float)
    total = zones.sum()
    overall = float(goals.sum() / total) if total else 0.0
    if zones.sum(axis=0).min() < MIN_ZONE_SHOTS:
        return overall, overall
    inside, outside = np.linalg.lstsq(zones, goals, rcond=None)[0]
    # A noisy fit can give nonsense such as long shots beating close ones.
    outside = 0.0 if abs(outside) < 1e-9 else outside
    if not 0 <= outside <= inside <= 1:
        return overall, overall
    return float(inside), float(outside)


def add_xg(table: pd.DataFrame) -> pd.DataFrame:
    inside, outside = fit_shot_values(table)
    return table.assign(xg=table["box_shots"] * inside + table["outside_shots"] * outside)
