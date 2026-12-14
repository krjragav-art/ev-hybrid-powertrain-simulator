"""Command-line interface for EV & Hybrid Powertrain Simulator."""

from __future__ import annotations

import argparse
from dataclasses import replace
import json
from pathlib import Path

import pandas as pd

from .cycles import DRIVE_CYCLE_CATALOG, get_drive_cycle, load_custom_cycle_csv
from .plotting import save_cycle_plots
from .simulator import compare_regen_impact, run_simulation
from .vehicles import PRESET_VEHICLES, get_preset_vehicle


def build_parser() -> argparse.ArgumentParser:
    """Construct CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="ev-sim",
        description="EV & Parallel HEV Drive-Cycle, Regenerative Braking & Thermal Simulator",
    )
    parser.add_argument(
        "--vehicle",
        choices=sorted(PRESET_VEHICLES),
        default="compact_ev",
        help="Preset vehicle configuration.",
    )
    parser.add_argument(
        "--cycle",
        choices=sorted(DRIVE_CYCLE_CATALOG),
        default="wltp_class3",
        help="Built-in standard drive cycle.",
    )
    parser.add_argument(
        "--custom-csv",
        type=Path,
        default=None,
        help="Optional path to custom 1 Hz CSV cycle (overrides --cycle).",
    )
    parser.add_argument(
        "--ambient-temp",
        type=float,
        default=28.0,
        help="Ambient & initial pack temperature in deg C.",
    )
    parser.add_argument(
        "--shift-strategy",
        choices=["speed_based", "efficiency_optimal"],
        default="speed_based",
        help="Multi-speed BEV gear shift controller.",
    )
    parser.add_argument(
        "--ems-mode",
        choices=["rule_based", "ecms", "thermal_ecms"],
        default="rule_based",
        help="Parallel HEV Energy Management Strategy.",
    )
    parser.add_argument(
        "--compare-regen",
        action="store_true",
        help="Compare regen-enabled vs friction-only baseline.",
    )
    parser.add_argument(
        "--compare-all",
        action="store_true",
        help="Benchmark all preset vehicles on the chosen cycle.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs"),
        help="Directory for exported telemetry CSV, JSON summary, and PNG plots.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run CLI simulation workflow."""
    args = build_parser().parse_args(argv)

    if args.custom_csv is not None:
        cycle_df = load_custom_cycle_csv(args.custom_csv)
        cycle_name = args.custom_csv.stem
    else:
        cycle_df = get_drive_cycle(args.cycle)
        cycle_name = args.cycle

    args.output_dir.mkdir(parents=True, exist_ok=True)

    if args.compare_all:
        rows = []
        for key, veh in PRESET_VEHICLES.items():
            res = run_simulation(veh, cycle_df, cycle_name, args.ambient_temp)
            fig_path = save_cycle_plots(res, args.output_dir)
            rows.append(res.summary)
            print(f"[Saved Plot] {fig_path}")
        comp_df = pd.DataFrame(rows)
        comp_csv = args.output_dir / f"comparison__{cycle_name}.csv"
        comp_df.to_csv(comp_csv, index=False)
        print("\n=== Fleet Comparison Summary ===")
        cols = [
            "vehicle_name",
            "powertrain",
            "energy_consumption_wh_per_km",
            "estimated_usable_range_km",
            "regen_recovered_kwh",
            "peak_battery_temp_c",
            "fuel_consumption_l_per_100km",
            "co2_g_per_km",
        ]
        print(comp_df[cols].to_string(index=False))
        print(f"\n[Saved Comparison CSV] {comp_csv}")
        return 0

    vehicle = replace(
        get_preset_vehicle(args.vehicle),
        shift_strategy=args.shift_strategy,
        ems_mode=args.ems_mode,
    )

    if args.compare_regen:
        comp = compare_regen_impact(vehicle, cycle_df, cycle_name, args.ambient_temp)
        res_on = comp["with_regen"]
        res_off = comp["without_regen"]
        print(f"\n=== Regen Impact: {vehicle.name} on {cycle_name} ===")
        print(f"With Regen    : {res_on.summary['energy_consumption_wh_per_km']} Wh/km | Range: {res_on.summary['estimated_usable_range_km']} km")
        print(f"Without Regen : {res_off.summary['energy_consumption_wh_per_km']} Wh/km | Range: {res_off.summary['estimated_usable_range_km']} km")
        print(f"Energy Saved  : {comp['energy_saved_pct']}% | Range Gain: +{comp['range_gain_pct']}%")
        result = res_on
    else:
        result = run_simulation(vehicle, cycle_df, cycle_name, args.ambient_temp)

    telemetry_path = args.output_dir / f"{args.vehicle}__{cycle_name}__telemetry.csv"
    summary_path = args.output_dir / f"{args.vehicle}__{cycle_name}__summary.json"
    result.telemetry.to_csv(telemetry_path, index=False)
    summary_path.write_text(json.dumps(result.summary, indent=2), encoding="utf-8")
    fig_path = save_cycle_plots(result, args.output_dir)

    print("\n=== Simulation Summary ===")
    for k, v in result.summary.items():
        print(f"{k:32s}: {v}")
    print(f"\n[Saved Telemetry] {telemetry_path}")
    print(f"[Saved Summary]   {summary_path}")
    print(f"[Saved Figure]    {fig_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
