"""Generate parametric study data and publication-grade figures for the technical paper."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from ev_sim.cycles import get_drive_cycle
from ev_sim.simulator import compare_regen_impact, run_simulation
from ev_sim.vehicles import PRESET_VEHICLES

PAPER_DIR = ROOT / "paper"
FIG_DIR = PAPER_DIR / "figures"
DATA_DIR = PAPER_DIR / "data"


def build_repeated_wltp(repeats: int = 2) -> pd.DataFrame:
    """Concatenate WLTP Class 3 cycles for sustained electro-thermal evaluation."""
    base = get_drive_cycle("wltp_class3")
    frames = []
    offset = 0.0
    for idx in range(repeats):
        chunk = base.copy()
        if idx > 0:
            chunk = chunk.iloc[1:].copy()
        chunk["time_s"] = offset + np.arange(len(chunk), dtype=float)
        offset = float(chunk["time_s"].iloc[-1]) + 1.0
        frames.append(chunk)
    return pd.concat(frames, ignore_index=True)


def run_study_1_matrix() -> pd.DataFrame:
    """Benchmark all 3 powertrain architectures across IDC, WLTP Class 3, and Grade cycles."""
    rows = []
    for cycle_key in ("idc", "wltp_class3", "urban_highway_grade"):
        cycle_df = get_drive_cycle(cycle_key)
        for veh_key, veh in PRESET_VEHICLES.items():
            res = run_simulation(veh, cycle_df, cycle_name=cycle_key, ambient_temp_c=28.0)
            row = dict(res.summary)
            row["vehicle_key"] = veh_key
            rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(DATA_DIR / "study1_architecture_matrix.csv", index=False)
    return df


def run_study_2_regen() -> pd.DataFrame:
    """Quantify regenerative braking savings across cycles for 1-speed and 2-speed BEVs."""
    rows = []
    for cycle_key in ("idc", "wltp_class3", "urban_highway_grade"):
        cycle_df = get_drive_cycle(cycle_key)
        for veh_key in ("compact_ev", "performance_ev_2spd"):
            veh = PRESET_VEHICLES[veh_key]
            comp = compare_regen_impact(veh, cycle_df, cycle_name=cycle_key, ambient_temp_c=28.0)
            s_on = comp["with_regen"].summary
            s_off = comp["without_regen"].summary
            rows.append(
                {
                    "cycle": cycle_key,
                    "vehicle": veh.name,
                    "wh_per_km_regen_on": s_on["energy_consumption_wh_per_km"],
                    "wh_per_km_regen_off": s_off["energy_consumption_wh_per_km"],
                    "range_km_regen_on": s_on["estimated_usable_range_km"],
                    "range_km_regen_off": s_off["estimated_usable_range_km"],
                    "regen_recovered_kwh": s_on["regen_recovered_kwh"],
                    "regen_pct_of_braking": s_on["regen_recovery_pct_of_braking"],
                    "energy_saved_pct": comp["energy_saved_pct"],
                    "range_gain_pct": comp["range_gain_pct"],
                }
            )
    df = pd.DataFrame(rows)
    df.to_csv(DATA_DIR / "study2_regen_sensitivity.csv", index=False)
    return df


def run_study_3_thermal() -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Sweep ambient temperature (5-45 C) comparing passive air vs active liquid cooling."""
    sustained_cycle = build_repeated_wltp(repeats=2)
    base_veh = PRESET_VEHICLES["compact_ev"]
    rows = []
    traces: dict[str, pd.DataFrame] = {}

    for amb_c in (5.0, 15.0, 25.0, 35.0, 45.0):
        for cooling in ("passive_air", "active_liquid"):
            veh = replace(
                base_veh,
                battery=replace(base_veh.battery, cooling_mode=cooling),
            )
            res = run_simulation(
                veh,
                sustained_cycle,
                cycle_name="2x_wltp_class3",
                ambient_temp_c=amb_c,
            )
            s = res.summary
            rows.append(
                {
                    "ambient_temp_c": amb_c,
                    "cooling_mode": cooling,
                    "peak_battery_temp_c": s["peak_battery_temp_c"],
                    "end_battery_temp_c": round(float(res.telemetry["battery_temp_c"].iloc[-1]), 2),
                    "temp_rise_c": s["temp_rise_c"],
                    "regen_recovered_kwh": s["regen_recovered_kwh"],
                    "energy_wh_per_km": s["energy_consumption_wh_per_km"],
                    "end_soc_pct": s["end_soc_pct"],
                }
            )
            if amb_c in (35.0, 45.0):
                traces[f"{cooling}_{int(amb_c)}c"] = res.telemetry[["time_s", "battery_temp_c"]].copy()

    df = pd.DataFrame(rows)
    df.to_csv(DATA_DIR / "study3_thermal_ambient_sweep.csv", index=False)
    return df, traces


def make_figures(
    df1: pd.DataFrame,
    df2: pd.DataFrame,
    df3: pd.DataFrame,
    traces: dict[str, pd.DataFrame],
) -> None:
    """Create crisp IEEE-style figures for the paper."""
    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": "#333333"})

    # Figure 1: Energy Consumption across Cycles & BEV Platforms + HEV CO2 inset
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2), dpi=200)
    cycles = ["idc", "urban_highway_grade", "wltp_class3"]
    cycle_labels = ["IDC\n(Urban)", "Mixed Grade\n(±5% Hill)", "WLTP Class 3\n(Combined)"]
    x = np.arange(len(cycles))
    width = 0.34

    bev1 = [float(df1[(df1["cycle_name"] == c) & (df1["vehicle_key"] == "compact_ev")]["energy_consumption_wh_per_km"].iloc[0]) for c in cycles]
    bev2 = [float(df1[(df1["cycle_name"] == c) & (df1["vehicle_key"] == "performance_ev_2spd")]["energy_consumption_wh_per_km"].iloc[0]) for c in cycles]

    b1 = ax1.bar(x - width / 2, bev1, width, label="Compact EV SUV (1-Speed)", color="#1f77b4")
    b2 = ax1.bar(x + width / 2, bev2, width, label="Performance EV Sedan (2-Speed)", color="#2ca02c")
    ax1.bar_label(b1, fmt="%.1f", padding=2, fontsize=8)
    ax1.bar_label(b2, fmt="%.1f", padding=2, fontsize=8)
    ax1.set_xticks(x)
    ax1.set_xticklabels(cycle_labels)
    ax1.set_ylabel("Net Energy Consumption (Wh/km)")
    ax1.set_title("(a) BEV Specific Energy Consumption by Cycle")
    ax1.set_ylim(0, max(bev1 + bev2) * 1.18)
    ax1.grid(axis="y", alpha=0.3)
    ax1.legend(fontsize=8)

    hev_rows = df1[df1["vehicle_key"] == "parallel_hev"].set_index("cycle_name").loc[cycles]
    bars_f = ax2.bar(x - width / 2, hev_rows["fuel_consumption_l_per_100km"], width, label="Fuel (L/100 km)", color="#9467bd")
    ax2_r = ax2.twinx()
    bars_c = ax2_r.bar(x + width / 2, hev_rows["co2_g_per_km"], width, label="CO2 (g/km)", color="#d62728", alpha=0.85)
    ax2.bar_label(bars_f, fmt="%.2f", padding=2, fontsize=8)
    ax2_r.bar_label(bars_c, fmt="%.1f", padding=2, fontsize=8)
    ax2.set_xticks(x)
    ax2.set_xticklabels(cycle_labels)
    ax2.set_ylabel("Fuel Consumption (L/100 km)", color="#9467bd")
    ax2_r.set_ylabel("Tailpipe CO2 Emissions (g/km)", color="#d62728")
    ax2.set_title("(b) Parallel HEV Fuel & CO2 Performance")
    ax2.set_ylim(0, hev_rows["fuel_consumption_l_per_100km"].max() * 1.28)
    ax2_r.set_ylim(0, hev_rows["co2_g_per_km"].max() * 1.28)
    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8)
    ax2.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig1_architecture_benchmark.png", dpi=220)
    plt.close(fig)

    # Figure 2: Regenerative Braking Energy Saved & Range Extension
    fig, ax = plt.subplots(figsize=(7.5, 4.2), dpi=200)
    suv_r = df2[df2["vehicle"] == PRESET_VEHICLES["compact_ev"].name].set_index("cycle").loc[cycles]
    sed_r = df2[df2["vehicle"] == PRESET_VEHICLES["performance_ev_2spd"].name].set_index("cycle").loc[cycles]

    r1 = ax.bar(x - width / 2, suv_r["range_gain_pct"], width, label="Compact EV SUV (1-Speed)", color="#ff7f0e")
    r2 = ax.bar(x + width / 2, sed_r["range_gain_pct"], width, label="Performance EV Sedan (2-Speed)", color="#17becf")
    ax.bar_label(r1, fmt="+%.1f%%", padding=2, fontsize=8.5)
    ax.bar_label(r2, fmt="+%.1f%%", padding=2, fontsize=8.5)
    ax.set_xticks(x)
    ax.set_xticklabels(cycle_labels)
    ax.set_ylabel("Usable Driving Range Gain (%)")
    ax.set_title("Regenerative Braking Range Extension Across Drive Cycles")
    ax.set_ylim(0, max(suv_r["range_gain_pct"].max(), sed_r["range_gain_pct"].max()) * 1.22)
    ax.grid(axis="y", alpha=0.3)
    ax.legend(fontsize=8.5)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig2_regen_range_gain.png", dpi=220)
    plt.close(fig)

    # Figure 3: Thermal & Ambient Temperature Sweep (Air vs Liquid Cooling)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2), dpi=200)
    air_df = df3[df3["cooling_mode"] == "passive_air"]
    liq_df = df3[df3["cooling_mode"] == "active_liquid"]

    ax1.plot(air_df["ambient_temp_c"], air_df["end_battery_temp_c"], "o-", lw=1.8, color="#d62728", label="Passive Air Cooling (End Temp)")
    ax1.plot(liq_df["ambient_temp_c"], liq_df["end_battery_temp_c"], "s-", lw=1.8, color="#1f77b4", label="Active Liquid Cooling (End Temp)")
    ax1.axhline(35.0, color="#555555", ls="--", lw=1.0, label="Liquid Chiller Setpoint (35 °C)")
    ax1.set_xlabel("Ambient Temperature (°C)")
    ax1.set_ylabel("End-of-Cycle Pack Temp (°C)")
    ax1.set_title("(a) End-of-Cycle Pack Temp vs. Ambient (2x WLTP)")
    ax1.grid(True, alpha=0.3)
    ax1.legend(fontsize=8)

    t_air_35 = traces["passive_air_35c"]
    t_liq_35 = traces["active_liquid_35c"]
    t_air_45 = traces["passive_air_45c"]
    t_liq_45 = traces["active_liquid_45c"]

    ax2.plot(t_air_45["time_s"] / 60.0, t_air_45["battery_temp_c"], color="#d62728", lw=1.6, label="Air @ 45 °C Amb.")
    ax2.plot(t_liq_45["time_s"] / 60.0, t_liq_45["battery_temp_c"], color="#1f77b4", lw=1.6, label="Liquid @ 45 °C Amb.")
    ax2.plot(t_air_35["time_s"] / 60.0, t_air_35["battery_temp_c"], color="#ff7f0e", ls="--", lw=1.4, label="Air @ 35 °C Amb.")
    ax2.plot(t_liq_35["time_s"] / 60.0, t_liq_35["battery_temp_c"], color="#2ca02c", ls="--", lw=1.4, label="Liquid @ 35 °C Amb.")
    ax2.set_xlabel("Elapsed Time (min)")
    ax2.set_ylabel("Pack Temperature (°C)")
    ax2.set_title("(b) Transient Thermal Trajectory During 2x WLTP")
    ax2.grid(True, alpha=0.3)
    ax2.legend(fontsize=8)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig3_thermal_ambient_sweep.png", dpi=220)
    plt.close(fig)


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    df1 = run_study_1_matrix()
    df2 = run_study_2_regen()
    df3, traces = run_study_3_thermal()
    make_figures(df1, df2, df3, traces)

    print("=== STUDY 1: Architecture Matrix ===")
    print(df1[["cycle_name", "vehicle_name", "powertrain", "energy_consumption_wh_per_km", "estimated_usable_range_km", "regen_recovered_kwh", "peak_battery_temp_c", "fuel_consumption_l_per_100km", "co2_g_per_km"]].to_string(index=False))
    print("\n=== STUDY 2: Regen Sensitivity ===")
    print(df2.to_string(index=False))
    print("\n=== STUDY 3: Ambient & Cooling Sweep (2x WLTP) ===")
    print(df3.to_string(index=False))


if __name__ == "__main__":
    main()
