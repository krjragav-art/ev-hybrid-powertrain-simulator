"""Generate Before-vs-After advancement benchmark charts and summary tables."""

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
from ev_sim.simulator import run_simulation
from ev_sim.vehicles import PARALLEL_HEV_CROSSOVER, PERFORMANCE_EV_2SPD

OUT_DIR = ROOT / "outputs"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": "#333333"})

    cycles = ["idc", "urban_highway_grade", "wltp_class3"]
    cycle_labels = ["IDC\n(Urban)", "Mixed Grade\n(±5% Hill)", "WLTP Class 3\n(Combined)"]

    # 1. 2-Speed BEV: Fixed Speed Shift vs Efficiency-Optimal Shift
    bev_rows = []
    for c in cycles:
        df = get_drive_cycle(c)
        base = run_simulation(replace(PERFORMANCE_EV_2SPD, shift_strategy="speed_based"), df, c, 28.0).summary
        opt = run_simulation(replace(PERFORMANCE_EV_2SPD, shift_strategy="efficiency_optimal"), df, c, 28.0).summary
        w0 = float(base["energy_consumption_wh_per_km"])
        w1 = float(opt["energy_consumption_wh_per_km"])
        bev_rows.append(
            {
                "cycle": c,
                "speed_based_wh_km": w0,
                "optimal_shift_wh_km": w1,
                "energy_saved_pct": round(100.0 * (w0 - w1) / w0, 2),
                "range_speed_km": base["estimated_usable_range_km"],
                "range_opt_km": opt["estimated_usable_range_km"],
            }
        )
    df_bev = pd.DataFrame(bev_rows)

    # 2. Parallel HEV: Rule-Based vs Adaptive ECMS at 28 C
    hev_rows = []
    for c in cycles:
        df = get_drive_cycle(c)
        rb = run_simulation(replace(PARALLEL_HEV_CROSSOVER, ems_mode="rule_based"), df, c, 28.0).summary
        ec = run_simulation(replace(PARALLEL_HEV_CROSSOVER, ems_mode="ecms"), df, c, 28.0).summary
        f0 = float(rb["soc_corrected_l_per_100km"])
        f1 = float(ec["soc_corrected_l_per_100km"])
        hev_rows.append(
            {
                "cycle": c,
                "rule_based_l_100km": f0,
                "ecms_l_100km": f1,
                "fuel_saved_pct": round(100.0 * (f0 - f1) / f0, 2),
                "rb_co2_g_km": rb["soc_corrected_co2_g_per_km"],
                "ecms_co2_g_km": ec["soc_corrected_co2_g_per_km"],
                "rb_end_soc": rb["end_soc_pct"],
                "ecms_end_soc": ec["end_soc_pct"],
            }
        )
    df_hev = pd.DataFrame(hev_rows)

    # 3. Hot Ambient (45 C) WLTP Class 3: Rule-Based vs ECMS vs Thermal-Aware ECMS
    wltp_df = get_drive_cycle("wltp_class3")
    res_rb_45 = run_simulation(replace(PARALLEL_HEV_CROSSOVER, ems_mode="rule_based"), wltp_df, "wltp_class3", 45.0)
    res_ec_45 = run_simulation(replace(PARALLEL_HEV_CROSSOVER, ems_mode="ecms"), wltp_df, "wltp_class3", 45.0)
    res_th_45 = run_simulation(replace(PARALLEL_HEV_CROSSOVER, ems_mode="thermal_ecms"), wltp_df, "wltp_class3", 45.0)

    # Figure A: Before vs After Optimization (BEV Shift & HEV ECMS)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=200)
    fig.suptitle(
        "Control Optimization Impact: Before vs. After Advancement (28 °C Ambient)",
        fontsize=12.5,
        fontweight="bold",
    )

    x = np.arange(len(cycles))
    w = 0.34
    b1 = ax1.bar(x - w / 2, df_bev["speed_based_wh_km"], w, label="Before: Fixed 78 km/h Shift", color="#7f7f7f")
    b2 = ax1.bar(x + w / 2, df_bev["optimal_shift_wh_km"], w, label="After: Efficiency-Optimal Shift", color="#1f77b4")
    ax1.bar_label(b1, fmt="%.1f", padding=3, fontsize=8)
    b2_labels = [f"{v:.1f}\n(-{p:.1f}%)" for v, p in zip(df_bev["optimal_shift_wh_km"], df_bev["energy_saved_pct"])]
    ax1.bar_label(b2, labels=b2_labels, padding=3, fontsize=7.8, fontweight="bold", color="#0d47a1")
    ax1.set_xticks(x)
    ax1.set_xticklabels(cycle_labels)
    ax1.set_ylabel("Energy Consumption (Wh/km)")
    ax1.set_title("(a) 2-Speed BEV: Fixed vs. Efficiency-Optimal Shift")
    ax1.set_ylim(0, max(df_bev["speed_based_wh_km"]) * 1.28)
    ax1.grid(axis="y", alpha=0.3)
    ax1.legend(fontsize=8)

    h1 = ax2.bar(x - w / 2, df_hev["rule_based_l_100km"], w, label="Before: Rule-Based EMS", color="#7f7f7f")
    h2 = ax2.bar(x + w / 2, df_hev["ecms_l_100km"], w, label="After: Adaptive ECMS", color="#2ca02c")
    ax2.bar_label(h1, fmt="%.2f", padding=3, fontsize=8)
    h2_labels = [f"{v:.2f}\n(-{p:.1f}%)" for v, p in zip(df_hev["ecms_l_100km"], df_hev["fuel_saved_pct"])]
    ax2.bar_label(h2, labels=h2_labels, padding=3, fontsize=7.8, fontweight="bold", color="#1b5e20")
    ax2.set_xticks(x)
    ax2.set_xticklabels(cycle_labels)
    ax2.set_ylabel("SoC-Corrected Fuel (L/100 km)")
    ax2.set_title("(b) Parallel HEV: Rule-Based vs. Adaptive ECMS")
    ax2.set_ylim(0, max(df_hev["rule_based_l_100km"]) * 1.28)
    ax2.grid(axis="y", alpha=0.3)
    ax2.legend(fontsize=8)

    fig.tight_layout(rect=[0, 0.02, 1, 0.94])
    fig.savefig(OUT_DIR / "advancement_optimization_comparison.png", dpi=220)
    plt.close(fig)

    # Figure B: 45 C Thermal-Aware ECMS Battery Protection
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=200)
    fig.suptitle(
        "Thermal-Aware ECMS at 45 °C Ambient (WLTP Class 3, Parallel HEV Passive-Air Pack)",
        fontsize=12,
        fontweight="bold",
    )

    ax1.plot(res_rb_45.telemetry["time_s"] / 60.0, res_rb_45.telemetry["battery_temp_c"], label="Rule-Based EMS", color="#7f7f7f", lw=1.6)
    ax1.plot(res_ec_45.telemetry["time_s"] / 60.0, res_ec_45.telemetry["battery_temp_c"], label="Standard ECMS (Fuel-Only)", color="#d62728", lw=1.8)
    ax1.plot(res_th_45.telemetry["time_s"] / 60.0, res_th_45.telemetry["battery_temp_c"], label="Thermal-Aware ECMS (Proposed)", color="#1f77b4", lw=2.0)
    ax1.set_xlabel("Elapsed Time (min)")
    ax1.set_ylabel("Battery Pack Temperature (°C)")
    ax1.set_title("(a) Pack Temperature Trajectory at 45 °C")
    ax1.grid(True, alpha=0.3)
    ax1.legend(fontsize=8)

    modes = ["Rule-Based\n(Baseline)", "Standard\nECMS", "Thermal-Aware\nECMS"]
    fuels = [
        float(res_rb_45.summary["soc_corrected_l_per_100km"]),
        float(res_ec_45.summary["soc_corrected_l_per_100km"]),
        float(res_th_45.summary["soc_corrected_l_per_100km"]),
    ]
    heats_kj = [
        round(float(res_rb_45.telemetry["heat_gen_w"].sum() / 1000.0), 1),
        round(float(res_ec_45.telemetry["heat_gen_w"].sum() / 1000.0), 1),
        round(float(res_th_45.telemetry["heat_gen_w"].sum() / 1000.0), 1),
    ]
    xm = np.arange(len(modes))
    wm = 0.35
    b_f = ax2.bar(xm - wm / 2, fuels, wm, label="Fuel (L/100 km)", color="#2ca02c")
    ax2_r = ax2.twinx()
    b_h = ax2_r.bar(xm + wm / 2, heats_kj, wm, label="Joule Heat (kJ)", color="#ff7f0e")
    ax2.bar_label(b_f, fmt="%.2f", padding=2, fontsize=8)
    ax2_r.bar_label(b_h, fmt="%.1f", padding=2, fontsize=8)
    ax2.set_xticks(xm)
    ax2.set_xticklabels(modes)
    ax2.set_ylabel("SoC-Corrected Fuel (L/100 km)", color="#2ca02c")
    ax2_r.set_ylabel("Cumulative Battery Heat (kJ)", color="#ff7f0e")
    ax2.set_title("(b) Fuel Economy vs. Battery Thermal Load Trade-Off")
    ax2.set_ylim(0, max(fuels) * 1.28)
    ax2_r.set_ylim(0, max(heats_kj) * 1.28)
    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8)
    ax2.grid(axis="y", alpha=0.3)

    fig.tight_layout(rect=[0, 0.02, 1, 0.94])
    fig.savefig(OUT_DIR / "advancement_thermal_ecms_45c.png", dpi=220)
    plt.close(fig)

    print("=== 2-SPEED BEV: Speed-Based vs Efficiency-Optimal Shift ===")
    print(df_bev.to_string(index=False))
    print("\n=== PARALLEL HEV (28 C): Rule-Based vs Adaptive ECMS ===")
    print(df_hev.to_string(index=False))
    print("\n=== PARALLEL HEV (45 C WLTP Class 3): 3-Way Comparison ===")
    for label, r in (("Rule-Based", res_rb_45), ("Standard ECMS", res_ec_45), ("Thermal-Aware ECMS", res_th_45)):
        s = r.summary
        heat = round(float(r.telemetry["heat_gen_w"].sum() / 1000.0), 1)
        print(
            f"{label:19s} | Fuel={s['soc_corrected_l_per_100km']:.2f} L/100km | "
            f"CO2={s['soc_corrected_co2_g_per_km']:.1f} g/km | PeakT={s['peak_battery_temp_c']:.2f} C "
            f"(+{s['temp_rise_c']:.2f} C) | Heat={heat} kJ"
        )


if __name__ == "__main__":
    main()
