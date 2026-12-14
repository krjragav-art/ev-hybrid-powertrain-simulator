"""Unit and integration tests for EV & Hybrid Powertrain Simulator."""

from __future__ import annotations

from dataclasses import replace

import pytest

from ev_sim.battery import BatteryState, open_circuit_voltage_v, step_battery
from ev_sim.cycles import get_drive_cycle
from ev_sim.dynamics import compute_road_load, motor_efficiency, motor_max_torque_nm
from ev_sim.simulator import compare_regen_impact, run_simulation
from ev_sim.vehicles import COMPACT_EV_SUV, PARALLEL_HEV_CROSSOVER, PERFORMANCE_EV_2SPD


def test_road_load_components_match_physics() -> None:
    forces = compute_road_load(
        COMPACT_EV_SUV, speed_mps=20.0, accel_mps2=0.0, grade_pct=0.0
    )
    expected_roll = 1540.0 * 9.81 * 0.010
    expected_aero = 0.5 * 1.225 * 0.33 * 2.42 * (20.0 ** 2)
    assert forces.rolling_n == pytest.approx(expected_roll, rel=1e-4)
    assert forces.aero_n == pytest.approx(expected_aero, rel=1e-4)
    assert forces.grade_n == pytest.approx(0.0, abs=1e-6)
    assert forces.total_tractive_n == pytest.approx(expected_roll + expected_aero, rel=1e-4)


def test_motor_torque_envelope_and_efficiency_bounds() -> None:
    m = COMPACT_EV_SUV.motor
    assert motor_max_torque_nm(m, 1500.0) == pytest.approx(m.peak_torque_nm)
    assert motor_max_torque_nm(m, 9000.0) < m.peak_torque_nm

    eta = motor_efficiency(m, 140.0, 5000.0)
    assert 0.55 <= eta <= m.peak_efficiency


def test_battery_discharge_lowers_soc_and_active_cooling_limits_temp() -> None:
    spec_air = replace(COMPACT_EV_SUV.battery, cooling_mode="passive_air")
    spec_liq = replace(COMPACT_EV_SUV.battery, cooling_mode="active_liquid")

    s_air = BatteryState(soc=0.80, temperature_c=38.0)
    s_liq = BatteryState(soc=0.80, temperature_c=38.0)

    for _ in range(180):
        s_air = step_battery(spec_air, s_air, power_demand_w=35000.0, ambient_temp_c=30.0)
        s_liq = step_battery(spec_liq, s_liq, power_demand_w=35000.0, ambient_temp_c=30.0)

    assert s_air.soc < 0.80
    assert s_liq.soc < 0.80
    assert s_liq.temperature_c < s_air.temperature_c
    assert open_circuit_voltage_v(spec_liq, 0.9) > open_circuit_voltage_v(spec_liq, 0.2)


def test_regen_reduces_consumption_and_extends_range() -> None:
    idc = get_drive_cycle("idc")
    comp = compare_regen_impact(COMPACT_EV_SUV, idc, cycle_name="idc", ambient_temp_c=30.0)
    assert comp["energy_saved_pct"] > 5.0
    assert comp["range_gain_pct"] > 5.0
    assert comp["with_regen"].summary["regen_recovered_kwh"] > 0.0
    assert comp["without_regen"].summary["regen_recovered_kwh"] == 0.0


def test_two_speed_ev_shifts_gears_on_wltp() -> None:
    wltp = get_drive_cycle("wltp_class3")
    res = run_simulation(PERFORMANCE_EV_2SPD, wltp, cycle_name="wltp_class3")
    assert set(res.telemetry["gear"].unique()) == {1, 2}
    assert res.summary["estimated_usable_range_km"] > 300.0


def test_parallel_hev_charge_sustaining_and_emissions() -> None:
    grade_cycle = get_drive_cycle("urban_highway_grade")
    res = run_simulation(PARALLEL_HEV_CROSSOVER, grade_cycle, cycle_name="urban_highway_grade")
    assert res.summary["fuel_consumed_l"] > 0.0
    assert res.summary["co2_g_per_km"] > 0.0
    # Charge-sustaining EMS should keep end SoC within +/-15% of start
    assert abs(float(res.summary["delta_soc_pct"])) < 15.0


def test_efficiency_optimal_shift_beats_fixed_speed_shift() -> None:
    idc = get_drive_cycle("idc")
    wltp = get_drive_cycle("wltp_class3")
    for name, df in (("idc", idc), ("wltp_class3", wltp)):
        base = run_simulation(replace(PERFORMANCE_EV_2SPD, shift_strategy="speed_based"), df, name)
        opt = run_simulation(replace(PERFORMANCE_EV_2SPD, shift_strategy="efficiency_optimal"), df, name)
        assert opt.summary["energy_consumption_wh_per_km"] < base.summary["energy_consumption_wh_per_km"]
        assert opt.summary["estimated_usable_range_km"] > base.summary["estimated_usable_range_km"]


def test_ecms_reduces_hev_fuel_and_thermal_ecms_protects_hot_battery() -> None:
    wltp = get_drive_cycle("wltp_class3")
    rb = run_simulation(replace(PARALLEL_HEV_CROSSOVER, ems_mode="rule_based"), wltp, "wltp_class3", 45.0)
    ecms = run_simulation(replace(PARALLEL_HEV_CROSSOVER, ems_mode="ecms"), wltp, "wltp_class3", 45.0)
    th_ecms = run_simulation(replace(PARALLEL_HEV_CROSSOVER, ems_mode="thermal_ecms"), wltp, "wltp_class3", 45.0)

    assert ecms.summary["soc_corrected_l_per_100km"] < rb.summary["soc_corrected_l_per_100km"]
    assert th_ecms.summary["soc_corrected_l_per_100km"] < rb.summary["soc_corrected_l_per_100km"]
    assert th_ecms.summary["peak_battery_temp_c"] < ecms.summary["peak_battery_temp_c"]
    assert th_ecms.telemetry["heat_gen_w"].sum() < ecms.telemetry["heat_gen_w"].sum()
