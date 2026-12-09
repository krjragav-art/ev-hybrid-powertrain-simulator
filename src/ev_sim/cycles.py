"""Standard and custom 1 Hz drive-cycle generators and CSV loader."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class DriveCycleInfo:
    """Metadata describing a built-in drive cycle."""

    key: str
    name: str
    description: str


DRIVE_CYCLE_CATALOG: dict[str, DriveCycleInfo] = {
    "idc": DriveCycleInfo(
        key="idc",
        name="Indian Driving Cycle (IDC - 6x108s)",
        description="648 s urban Indian cycle (6 repeated 108 s sub-cycles, peak 42 km/h) with frequent stop-go.",
    ),
    "wltp_class3": DriveCycleInfo(
        key="wltp_class3",
        name="WLTP Class 3 Representative (1800s)",
        description="1800 s 4-phase cycle (Low, Medium, High, Extra-High) peaking at 131 km/h.",
    ),
    "urban_highway_grade": DriveCycleInfo(
        key="urban_highway_grade",
        name="Mixed Urban + Highway + Hill Grade (900s)",
        description="900 s mixed route with +5% uphill climb and -5% downhill regen descent.",
    ),
}


def _piecewise_speed_profile(
    total_seconds: int,
    waypoints: list[tuple[int, float]],
) -> np.ndarray:
    """Interpolate smooth 1 Hz speed profile (km/h) from (time_s, speed_kmh) points."""
    times = np.array([p[0] for p in waypoints], dtype=float)
    speeds = np.array([p[1] for p in waypoints], dtype=float)
    t_grid = np.arange(0, total_seconds + 1, dtype=float)
    return np.interp(t_grid, times, speeds)


def build_idc_cycle() -> pd.DataFrame:
    """Build the 648 s Indian Driving Cycle (6 x 108 s sub-cycles)."""
    # Classic ARAI IDC 108s sub-cycle waypoints (time_s, speed_kmh)
    sub_waypoints = [
        (0, 0.0),
        (8, 0.0),
        (13, 14.0),
        (17, 14.0),
        (21, 0.0),
        (27, 0.0),
        (33, 22.0),
        (38, 22.0),
        (45, 36.0),
        (53, 36.0),
        (60, 42.0),
        (69, 42.0),
        (76, 25.0),
        (82, 25.0),
        (88, 12.0),
        (94, 0.0),
        (108, 0.0),
    ]
    sub_speed = _piecewise_speed_profile(107, sub_waypoints)
    speed_kmh = np.tile(sub_speed, 6)
    time_s = np.arange(len(speed_kmh), dtype=float)
    grade_pct = np.zeros_like(time_s)
    return pd.DataFrame(
        {
            "time_s": time_s,
            "speed_kmh": speed_kmh,
            "speed_mps": speed_kmh / 3.6,
            "grade_pct": grade_pct,
        }
    )


def build_wltp_class3_representative() -> pd.DataFrame:
    """Build a representative 1800 s 4-phase WLTP Class 3 speed profile."""
    waypoints = [
        # Phase 1: Low (0 - 589s, peak ~56.5 km/h)
        (0, 0.0), (12, 0.0), (24, 32.0), (35, 18.0), (45, 0.0), (62, 0.0),
        (78, 44.0), (95, 48.0), (112, 28.0), (125, 0.0), (145, 0.0),
        (165, 52.0), (190, 56.5), (215, 38.0), (235, 15.0), (250, 0.0),
        (275, 0.0), (295, 39.0), (320, 45.0), (345, 22.0), (365, 0.0),
        (390, 0.0), (415, 54.0), (450, 49.0), (480, 30.0), (505, 55.0),
        (535, 35.0), (560, 10.0), (575, 0.0), (589, 0.0),
        # Phase 2: Medium (590 - 1022s, peak ~76.6 km/h)
        (605, 36.0), (625, 62.0), (655, 72.0), (685, 52.0), (710, 24.0),
        (728, 0.0), (745, 0.0), (770, 58.0), (805, 76.6), (845, 70.0),
        (880, 46.0), (910, 64.0), (945, 55.0), (975, 25.0), (1000, 0.0),
        (1022, 0.0),
        # Phase 3: High (1023 - 1477s, peak ~97.4 km/h)
        (1042, 42.0), (1070, 74.0), (1110, 88.0), (1155, 97.4), (1205, 84.0),
        (1245, 65.0), (1285, 91.0), (1330, 82.0), (1375, 62.0), (1415, 40.0),
        (1450, 12.0), (1465, 0.0), (1477, 0.0),
        # Phase 4: Extra-High (1478 - 1800s, peak ~131.3 km/h)
        (1500, 52.0), (1535, 96.0), (1575, 118.0), (1625, 131.3), (1675, 126.0),
        (1715, 112.0), (1750, 82.0), (1775, 38.0), (1792, 0.0), (1800, 0.0),
    ]
    speed_kmh = _piecewise_speed_profile(1800, waypoints)
    time_s = np.arange(len(speed_kmh), dtype=float)
    grade_pct = np.zeros_like(time_s)
    return pd.DataFrame(
        {
            "time_s": time_s,
            "speed_kmh": speed_kmh,
            "speed_mps": speed_kmh / 3.6,
            "grade_pct": grade_pct,
        }
    )


def build_urban_highway_grade_cycle() -> pd.DataFrame:
    """Build a 900 s mixed urban + highway cycle including +/-5% hill grades."""
    waypoints = [
        (0, 0.0), (10, 0.0), (25, 35.0), (45, 45.0), (65, 20.0), (80, 0.0),
        (95, 0.0), (120, 50.0), (160, 55.0), (200, 30.0), (220, 0.0),
        (240, 0.0), (275, 72.0), (330, 90.0), (420, 95.0), (500, 85.0),
        (580, 80.0), (650, 85.0), (720, 75.0), (770, 48.0), (810, 55.0),
        (855, 28.0), (885, 0.0), (900, 0.0),
    ]
    speed_kmh = _piecewise_speed_profile(900, waypoints)
    time_s = np.arange(len(speed_kmh), dtype=float)

    grade_pct = np.zeros_like(time_s)
    # Uphill climb (+5%) from 300s to 450s; downhill descent (-5%) from 520s to 670s
    grade_pct[(time_s >= 300) & (time_s <= 450)] = 5.0
    grade_pct[(time_s >= 520) & (time_s <= 670)] = -5.0

    return pd.DataFrame(
        {
            "time_s": time_s,
            "speed_kmh": speed_kmh,
            "speed_mps": speed_kmh / 3.6,
            "grade_pct": grade_pct,
        }
    )


def get_drive_cycle(key: str) -> pd.DataFrame:
    """Return a built-in 1 Hz drive-cycle DataFrame."""
    builders = {
        "idc": build_idc_cycle,
        "wltp_class3": build_wltp_class3_representative,
        "urban_highway_grade": build_urban_highway_grade_cycle,
    }
    if key not in builders:
        available = ", ".join(sorted(builders))
        raise KeyError(f"Unknown drive cycle '{key}'. Available: {available}")
    return builders[key]()


def list_drive_cycles() -> list[DriveCycleInfo]:
    """Return metadata for all built-in drive cycles."""
    return list(DRIVE_CYCLE_CATALOG.values())


def load_custom_cycle_csv(csv_path: str | Path) -> pd.DataFrame:
    """Load a custom 1 Hz drive-cycle CSV with columns time_s, speed_kmh, [grade_pct]."""
    df = pd.read_csv(csv_path)
    if "speed_kmh" not in df.columns and "speed_mps" not in df.columns:
        raise ValueError("CSV must contain either 'speed_kmh' or 'speed_mps' column.")
    if "speed_kmh" not in df.columns:
        df["speed_kmh"] = df["speed_mps"] * 3.6
    if "speed_mps" not in df.columns:
        df["speed_mps"] = df["speed_kmh"] / 3.6
    if "time_s" not in df.columns:
        df["time_s"] = np.arange(len(df), dtype=float)
    if "grade_pct" not in df.columns:
        df["grade_pct"] = 0.0
    return df[["time_s", "speed_kmh", "speed_mps", "grade_pct"]].copy()
