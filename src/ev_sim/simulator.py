"""Time-stepped BEV & Parallel HEV powertrain and thermal simulation engine."""

from __future__ import annotations

from dataclasses import dataclass, replace
import math

import numpy as np
import pandas as pd

from .battery import (
    BatteryState,
    max_regen_charge_power_w,
    step_battery,
)
from .dynamics import (
    compute_road_load,
    motor_efficiency,
    motor_max_torque_nm,
)
from .engine import evaluate_engine
from .vehicles import VehicleSpec


@dataclass
class SimulationResult:
    """Container for 1 Hz time-series telemetry and cycle-level KPIs."""

    vehicle: VehicleSpec
    cycle_name: str
    telemetry: pd.DataFrame
    summary: dict[str, float | str]


def run_simulation(
    vehicle: VehicleSpec,
    cycle_df: pd.DataFrame,
    cycle_name: str = "custom",
    ambient_temp_c: float = 28.0,
) -> SimulationResult:
    """Run a 1 Hz forward/backward quasi-static powertrain + thermal simulation."""
    time_s = cycle_df["time_s"].to_numpy(dtype=float)
    speed_mps = cycle_df["speed_mps"].to_numpy(dtype=float)
    speed_kmh = cycle_df["speed_kmh"].to_numpy(dtype=float)
    grade_pct = cycle_df["grade_pct"].to_numpy(dtype=float)

    dt_arr = np.diff(time_s, prepend=time_s[0] - 1.0)
    dt_arr[0] = 1.0
    accel_mps2 = np.diff(speed_mps, prepend=speed_mps[0]) / dt_arr
    accel_mps2[0] = 0.0

    batt_state = BatteryState(
        soc=vehicle.battery.initial_soc,
        temperature_c=ambient_temp_c,
        voltage_v=vehicle.battery.nominal_voltage_v,
    )

    records: list[dict[str, float | int]] = []
    torque_clip_events = 0

    for i in range(len(time_s)):
        dt = float(dt_arr[i])
        v_mps = float(speed_mps[i])
        v_kmh = float(speed_kmh[i])
        a_mps2 = float(accel_mps2[i])
        grade = float(grade_pct[i])

        gear, total_ratio = vehicle.transmission.select_gear(v_kmh)
        omega_wheel = v_mps / vehicle.wheel_radius_m
        omega_motor = omega_wheel * total_ratio
        motor_rpm = omega_motor * (60.0 / (2.0 * math.pi))

        forces = compute_road_load(vehicle, v_mps, a_mps2, grade)
        p_wheel_w = forces.total_tractive_n * v_mps
        t_wheel_nm = forces.total_tractive_n * vehicle.wheel_radius_m

        motor_torque_nm = 0.0
        eta_m = 0.70
        p_elec_traction_w = 0.0
        p_regen_elec_w = 0.0
        p_friction_brake_w = 0.0
        p_engine_w = 0.0
        fuel_g_s = 0.0
        co2_g_s = 0.0
        bsfc_g_kwh = 0.0

        if p_wheel_w >= 0.0:
            p_shaft_req_w = p_wheel_w / vehicle.transmission.efficiency
            if vehicle.powertrain == "BEV" or vehicle.engine is None:
                if omega_motor > 1e-3:
                    t_req_nm = p_shaft_req_w / omega_motor
                else:
                    t_req_nm = t_wheel_nm / (total_ratio * vehicle.transmission.efficiency)
                t_max_nm = motor_max_torque_nm(vehicle.motor, motor_rpm)
                if t_req_nm > t_max_nm:
                    torque_clip_events += 1
                    t_req_nm = t_max_nm
                motor_torque_nm = t_req_nm
                if motor_torque_nm > 1e-3 and omega_motor > 1e-3:
                    eta_m = motor_efficiency(vehicle.motor, motor_torque_nm, motor_rpm)
                    p_mech_m_w = motor_torque_nm * omega_motor
                    p_elec_traction_w = p_mech_m_w / (
                        eta_m * vehicle.motor.inverter_efficiency
                    )
            else:
                # Parallel HEV rule-based charge-sustaining EMS
                eng = vehicle.engine
                p_req_kw = p_shaft_req_w / 1000.0
                if p_req_kw > 0.05:
                    has_charge = batt_state.soc > (vehicle.battery.min_soc + 0.05)
                    ev_launch = v_kmh < eng.ev_launch_speed_kmh and p_req_kw < eng.assist_power_threshold_kw
                    ev_bleed = batt_state.soc > (eng.target_soc + 0.04) and p_req_kw < eng.assist_power_threshold_kw
                    if has_charge and (ev_launch or ev_bleed):
                        p_motor_kw = p_req_kw
                        p_eng_kw = 0.0
                    else:
                        soc_bias_kw = 25.0 * (eng.target_soc - batt_state.soc)
                        if batt_state.soc >= eng.target_soc + 0.02:
                            desired_eng_kw = max(0.0, min(eng.max_power_kw, p_req_kw + soc_bias_kw))
                        else:
                            desired_eng_kw = max(
                                0.18 * eng.max_power_kw,
                                min(eng.max_power_kw, p_req_kw + soc_bias_kw),
                            )
                        p_eng_kw = desired_eng_kw
                        p_motor_kw = p_req_kw - p_eng_kw

                    eng_out = evaluate_engine(eng, p_eng_kw)
                    p_engine_w = eng_out.power_kw * 1000.0
                    fuel_g_s = eng_out.fuel_rate_g_per_s
                    co2_g_s = eng_out.co2_rate_g_per_s
                    bsfc_g_kwh = eng_out.bsfc_g_per_kwh

                    if omega_motor > 1e-3 and abs(p_motor_kw) > 1e-3:
                        t_m_req = (p_motor_kw * 1000.0) / omega_motor
                        t_env = motor_max_torque_nm(vehicle.motor, motor_rpm)
                        motor_torque_nm = max(-t_env, min(t_env, t_m_req))
                        eta_m = motor_efficiency(vehicle.motor, motor_torque_nm, motor_rpm)
                        p_m_mech_w = motor_torque_nm * omega_motor
                        if p_m_mech_w >= 0.0:
                            p_elec_traction_w = p_m_mech_w / (
                                eta_m * vehicle.motor.inverter_efficiency
                            )
                        else:
                            # Engine charging battery via motor-generator
                            p_gen_elec_w = abs(p_m_mech_w) * eta_m * vehicle.motor.inverter_efficiency
                            p_cap_w = max_regen_charge_power_w(
                                vehicle.battery, batt_state.soc, batt_state.temperature_c
                            )
                            p_gen_elec_w = min(p_gen_elec_w, p_cap_w)
                            p_elec_traction_w = -p_gen_elec_w
                            p_regen_elec_w = p_gen_elec_w
        else:
            # Braking / downhill energy recovery
            p_brake_wheel_w = -p_wheel_w
            can_regen = (
                vehicle.regen_enabled
                and v_mps >= 1.4
                and batt_state.soc < vehicle.battery.max_soc
                and omega_motor > 1e-3
            )
            if can_regen:
                p_regen_wheel_target_w = p_brake_wheel_w * vehicle.max_regen_brake_share
                p_regen_shaft_w = p_regen_wheel_target_w * vehicle.transmission.efficiency
                t_regen_max = (
                    motor_max_torque_nm(vehicle.motor, motor_rpm)
                    * vehicle.motor.regen_torque_fraction
                )
                p_motor_regen_cap_w = t_regen_max * omega_motor
                p_shaft_actual_w = min(p_regen_shaft_w, p_motor_regen_cap_w)
                motor_torque_nm = -(p_shaft_actual_w / omega_motor)
                eta_m = motor_efficiency(vehicle.motor, motor_torque_nm, motor_rpm)

                p_elec_raw_w = p_shaft_actual_w * eta_m * vehicle.motor.inverter_efficiency
                p_batt_cap_w = max_regen_charge_power_w(
                    vehicle.battery, batt_state.soc, batt_state.temperature_c
                )
                p_regen_elec_w = min(p_elec_raw_w, p_batt_cap_w)
                p_elec_traction_w = -p_regen_elec_w

                wheel_regen_equiv_w = p_regen_elec_w / max(
                    eta_m * vehicle.motor.inverter_efficiency * vehicle.transmission.efficiency,
                    0.1,
                )
                p_friction_brake_w = max(0.0, p_brake_wheel_w - wheel_regen_equiv_w)
            else:
                p_friction_brake_w = p_brake_wheel_w

        aux_w = vehicle.battery.auxiliary_load_kw * 1000.0
        p_batt_demand_w = p_elec_traction_w + aux_w
        batt_state = step_battery(
            vehicle.battery,
            batt_state,
            p_batt_demand_w,
            ambient_temp_c=ambient_temp_c,
            dt_s=dt,
        )

        records.append(
            {
                "time_s": float(time_s[i]),
                "dt_s": dt,
                "speed_kmh": v_kmh,
                "speed_mps": v_mps,
                "accel_mps2": a_mps2,
                "grade_pct": grade,
                "gear": gear,
                "motor_rpm": motor_rpm,
                "motor_torque_nm": motor_torque_nm,
                "motor_efficiency": eta_m,
                "f_roll_n": forces.rolling_n,
                "f_aero_n": forces.aero_n,
                "f_grade_n": forces.grade_n,
                "f_accel_n": forces.accel_n,
                "wheel_power_kw": p_wheel_w / 1000.0,
                "battery_power_kw": p_batt_demand_w / 1000.0,
                "regen_power_kw": p_regen_elec_w / 1000.0,
                "friction_brake_kw": p_friction_brake_w / 1000.0,
                "engine_power_kw": p_engine_w / 1000.0,
                "fuel_rate_g_s": fuel_g_s,
                "co2_rate_g_s": co2_g_s,
                "bsfc_g_kwh": bsfc_g_kwh,
                "soc_pct": batt_state.soc * 100.0,
                "pack_voltage_v": batt_state.voltage_v,
                "pack_current_a": batt_state.current_a,
                "battery_temp_c": batt_state.temperature_c,
                "heat_gen_w": batt_state.heat_gen_w,
                "heat_rejected_w": batt_state.heat_rejected_w,
            }
        )

    df = pd.DataFrame(records)
    summary = _compute_summary(vehicle, cycle_name, df, ambient_temp_c, torque_clip_events)
    return SimulationResult(
        vehicle=vehicle,
        cycle_name=cycle_name,
        telemetry=df,
        summary=summary,
    )


def _compute_summary(
    vehicle: VehicleSpec,
    cycle_name: str,
    df: pd.DataFrame,
    ambient_temp_c: float,
    torque_clip_events: int,
) -> dict[str, float | str]:
    """Compute cycle-level energy, range, thermal, and emissions KPIs."""
    dt = df["dt_s"]
    distance_km = float((df["speed_mps"] * dt).sum() / 1000.0)
    duration_s = float(df["time_s"].iloc[-1] - df["time_s"].iloc[0])

    # Convert kW*s -> kWh by dividing by 3600
    net_batt_kwh = float((df["battery_power_kw"] * dt).sum() / 3600.0)
    discharge_kwh = float((df["battery_power_kw"].clip(lower=0.0) * dt).sum() / 3600.0)
    regen_kwh = float((df["regen_power_kw"] * dt).sum() / 3600.0)
    friction_loss_kwh = float((df["friction_brake_kw"] * dt).sum() / 3600.0)
    wheel_braking_kwh = float(((-df["wheel_power_kw"]).clip(lower=0.0) * dt).sum() / 3600.0)
    engine_kwh = float((df["engine_power_kw"] * dt).sum() / 3600.0)

    wh_per_km = (net_batt_kwh * 1000.0 / distance_km) if distance_km > 1e-4 else 0.0
    usable_kwh = vehicle.battery.capacity_kwh * (
        vehicle.battery.max_soc - vehicle.battery.min_soc
    )
    if vehicle.powertrain == "BEV" and wh_per_km > 1e-3:
        est_range_km = (usable_kwh * 1000.0) / wh_per_km
    else:
        est_range_km = 0.0

    regen_share_pct = (
        100.0 * regen_kwh / wheel_braking_kwh if wheel_braking_kwh > 1e-5 else 0.0
    )

    fuel_total_g = float((df["fuel_rate_g_s"] * dt).sum())
    co2_total_g = float((df["co2_rate_g_s"] * dt).sum())
    fuel_l = (
        fuel_total_g / vehicle.engine.fuel_density_g_per_l
        if vehicle.engine is not None
        else 0.0
    )
    l_per_100km = (100.0 * fuel_l / distance_km) if (distance_km > 1e-4 and fuel_l > 0) else 0.0
    km_per_l = (distance_km / fuel_l) if fuel_l > 1e-5 else 0.0
    co2_g_per_km = (co2_total_g / distance_km) if distance_km > 1e-4 else 0.0

    start_soc = float(vehicle.battery.initial_soc * 100.0)
    end_soc = float(df["soc_pct"].iloc[-1])

    return {
        "vehicle_name": vehicle.name,
        "powertrain": vehicle.powertrain,
        "cycle_name": cycle_name,
        "distance_km": round(distance_km, 3),
        "duration_s": round(duration_s, 1),
        "avg_speed_kmh": round(float(df["speed_kmh"].mean()), 2),
        "max_speed_kmh": round(float(df["speed_kmh"].max()), 2),
        "net_battery_energy_kwh": round(net_batt_kwh, 3),
        "gross_discharge_kwh": round(discharge_kwh, 3),
        "regen_recovered_kwh": round(regen_kwh, 3),
        "friction_brake_loss_kwh": round(friction_loss_kwh, 3),
        "regen_recovery_pct_of_braking": round(regen_share_pct, 2),
        "energy_consumption_wh_per_km": round(wh_per_km, 2),
        "estimated_usable_range_km": round(est_range_km, 1),
        "start_soc_pct": round(start_soc, 2),
        "end_soc_pct": round(end_soc, 2),
        "delta_soc_pct": round(end_soc - start_soc, 2),
        "ambient_temp_c": round(ambient_temp_c, 1),
        "peak_battery_temp_c": round(float(df["battery_temp_c"].max()), 2),
        "temp_rise_c": round(float(df["battery_temp_c"].max() - ambient_temp_c), 2),
        "peak_discharge_kw": round(float(df["battery_power_kw"].max()), 2),
        "peak_regen_kw": round(float(df["regen_power_kw"].max()), 2),
        "engine_energy_kwh": round(engine_kwh, 3),
        "fuel_consumed_l": round(fuel_l, 3),
        "fuel_consumption_l_per_100km": round(l_per_100km, 2),
        "fuel_economy_km_per_l": round(km_per_l, 2),
        "co2_g_per_km": round(co2_g_per_km, 2),
        "torque_clip_events": int(torque_clip_events),
    }


def compare_regen_impact(
    vehicle: VehicleSpec,
    cycle_df: pd.DataFrame,
    cycle_name: str = "custom",
    ambient_temp_c: float = 28.0,
) -> dict[str, object]:
    """Run paired simulations with regen enabled vs disabled to quantify range gain."""
    veh_regen = replace(vehicle, regen_enabled=True)
    veh_no_regen = replace(vehicle, regen_enabled=False)

    res_regen = run_simulation(veh_regen, cycle_df, cycle_name, ambient_temp_c)
    res_no_regen = run_simulation(veh_no_regen, cycle_df, cycle_name, ambient_temp_c)

    wh_regen = float(res_regen.summary["energy_consumption_wh_per_km"])
    wh_no_regen = float(res_no_regen.summary["energy_consumption_wh_per_km"])
    energy_saved_pct = (
        100.0 * (wh_no_regen - wh_regen) / wh_no_regen if wh_no_regen > 1e-4 else 0.0
    )

    range_regen = float(res_regen.summary["estimated_usable_range_km"])
    range_no_regen = float(res_no_regen.summary["estimated_usable_range_km"])
    range_gain_pct = (
        100.0 * (range_regen - range_no_regen) / range_no_regen
        if range_no_regen > 1e-4
        else 0.0
    )

    return {
        "with_regen": res_regen,
        "without_regen": res_no_regen,
        "energy_saved_pct": round(energy_saved_pct, 2),
        "range_gain_pct": round(range_gain_pct, 2),
    }
