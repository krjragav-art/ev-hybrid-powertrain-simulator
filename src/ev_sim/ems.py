"""Energy management strategies (Rule-Based, Adaptive ECMS, Thermal-Aware ECMS) for Parallel HEV."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Literal

from .battery import (
    BatteryState,
    effective_internal_resistance_ohm,
    max_regen_charge_power_w,
    open_circuit_voltage_v,
)
from .dynamics import motor_efficiency, motor_max_torque_nm
from .engine import EngineOutput, evaluate_engine
from .vehicles import VehicleSpec

EmsMode = Literal["rule_based", "ecms", "thermal_ecms"]

GASOLINE_LHV_KJ_PER_G = 43.9
BASE_EQUIVALENCE_FACTOR = 3.45


@dataclass(frozen=True)
class EmsDecision:
    """Selected engine and electric motor split for one simulation step."""

    engine_out: EngineOutput
    motor_torque_nm: float
    motor_efficiency: float
    elec_traction_w: float
    regen_elec_w: float


def _evaluate_motor_split(
    vehicle: VehicleSpec,
    batt_state: BatteryState,
    p_motor_kw: float,
    omega_motor: float,
    motor_rpm: float,
) -> tuple[bool, float, float, float, float]:
    """Return (feasible, motor_torque_nm, eta_m, elec_traction_w, regen_elec_w)."""
    if omega_motor <= 1e-3 or abs(p_motor_kw) <= 1e-3:
        return True, 0.0, 0.70, 0.0, 0.0

    t_m_req = (p_motor_kw * 1000.0) / omega_motor
    t_env = motor_max_torque_nm(vehicle.motor, motor_rpm)
    if abs(t_m_req) > t_env * 1.001:
        return False, 0.0, 0.70, 0.0, 0.0

    motor_torque_nm = max(-t_env, min(t_env, t_m_req))
    eta_m = motor_efficiency(vehicle.motor, motor_torque_nm, motor_rpm)
    p_m_mech_w = motor_torque_nm * omega_motor

    if p_m_mech_w >= 0.0:
        p_elec_w = p_m_mech_w / (eta_m * vehicle.motor.inverter_efficiency)
        return True, motor_torque_nm, eta_m, p_elec_w, 0.0

    p_gen_w = abs(p_m_mech_w) * eta_m * vehicle.motor.inverter_efficiency
    p_cap_w = max_regen_charge_power_w(
        vehicle.battery, batt_state.soc, batt_state.temperature_c
    )
    if p_gen_w > p_cap_w + 50.0:
        # Engine-driven charging exceeding battery limit is infeasible/wasteful
        return False, 0.0, 0.70, 0.0, 0.0
    p_gen_w = min(p_gen_w, p_cap_w)
    return True, motor_torque_nm, eta_m, -p_gen_w, p_gen_w


def _solve_pack_electrical(
    vehicle: VehicleSpec,
    batt_state: BatteryState,
    elec_traction_w: float,
) -> tuple[bool, float, float]:
    """Return (feasible, total_pack_power_kw, joule_heat_w) including R_int loss."""
    p_batt_w = elec_traction_w + vehicle.battery.auxiliary_load_kw * 1000.0
    v_oc = open_circuit_voltage_v(vehicle.battery, batt_state.soc)
    r_int = effective_internal_resistance_ohm(vehicle.battery, batt_state.temperature_c)
    disc = (v_oc ** 2) - 4.0 * r_int * p_batt_w
    if disc < 0.0:
        return False, 0.0, 0.0
    current_a = (v_oc - math.sqrt(disc)) / (2.0 * r_int)
    joule_w = (current_a ** 2) * r_int
    # Chemical battery power drawn (V_oc * I) captures internal resistive loss
    p_chem_kw = (v_oc * current_a) / 1000.0
    return True, p_chem_kw, joule_w


def select_hev_power_split(
    vehicle: VehicleSpec,
    batt_state: BatteryState,
    v_kmh: float,
    p_shaft_req_w: float,
    omega_motor: float,
    motor_rpm: float,
    ems_mode: EmsMode = "rule_based",
) -> EmsDecision:
    """Compute instantaneous engine/motor split using the selected EMS strategy."""
    assert vehicle.engine is not None
    eng = vehicle.engine
    p_req_kw = p_shaft_req_w / 1000.0

    if p_req_kw <= 0.05:
        return EmsDecision(evaluate_engine(eng, 0.0), 0.0, 0.70, 0.0, 0.0)

    if ems_mode == "rule_based":
        has_charge = batt_state.soc > (vehicle.battery.min_soc + 0.05)
        ev_launch = (
            v_kmh < eng.ev_launch_speed_kmh and p_req_kw < eng.assist_power_threshold_kw
        )
        ev_bleed = (
            batt_state.soc > (eng.target_soc + 0.04)
            and p_req_kw < eng.assist_power_threshold_kw
        )
        if has_charge and (ev_launch or ev_bleed):
            p_motor_kw = p_req_kw
            p_eng_kw = 0.0
        else:
            soc_bias_kw = 25.0 * (eng.target_soc - batt_state.soc)
            if batt_state.soc >= eng.target_soc + 0.02:
                desired_eng_kw = max(
                    0.0, min(eng.max_power_kw, p_req_kw + soc_bias_kw)
                )
            else:
                desired_eng_kw = max(
                    0.18 * eng.max_power_kw,
                    min(eng.max_power_kw, p_req_kw + soc_bias_kw),
                )
            p_eng_kw = desired_eng_kw
            p_motor_kw = p_req_kw - p_eng_kw

        eng_out = evaluate_engine(eng, p_eng_kw)
        _, t_m, eta_m, p_elec_w, p_regen_w = _evaluate_motor_split(
            vehicle, batt_state, p_motor_kw, omega_motor, motor_rpm
        )
        return EmsDecision(eng_out, t_m, eta_m, p_elec_w, p_regen_w)

    # Adaptive ECMS & Thermal-Aware Adaptive ECMS
    soc_span = max(0.08, (vehicle.battery.max_soc - vehicle.battery.min_soc) * 0.32)
    soc_err = (eng.target_soc - batt_state.soc) / soc_span
    s_soc = BASE_EQUIVALENCE_FACTOR * (
        1.0 + 0.55 * soc_err + 0.40 * (soc_err ** 3)
    )
    s_soc = max(1.15, min(4.60, s_soc))

    # Thermal protection penalty above 36 C for thermal_ecms
    thermal_weight = 0.0
    if ems_mode == "thermal_ecms" and batt_state.temperature_c > 36.0:
        temp_excess = batt_state.temperature_c - 36.0
        thermal_weight = min(0.35, 0.030 * temp_excess)

    candidate_eng_kw: list[float] = []
    if batt_state.soc > (vehicle.battery.min_soc + 0.03):
        candidate_eng_kw.append(0.0)  # Pure EV candidate

    min_eng = 0.14 * eng.max_power_kw
    max_eng = eng.max_power_kw
    for step in range(36):
        candidate_eng_kw.append(min_eng + (max_eng - min_eng) * (step / 35.0))
    if min_eng <= p_req_kw <= max_eng:
        candidate_eng_kw.append(p_req_kw)

    best_cost = float("inf")
    best_decision: EmsDecision | None = None

    for p_eng in candidate_eng_kw:
        p_motor = p_req_kw - p_eng
        # Guard hard SoC limits
        if p_motor > 0.0 and batt_state.soc <= vehicle.battery.min_soc + 0.02:
            continue
        if p_motor < 0.0 and batt_state.soc >= vehicle.battery.max_soc - 0.02:
            continue

        feasible_m, t_m, eta_m, p_elec_w, p_regen_w = _evaluate_motor_split(
            vehicle, batt_state, p_motor, omega_motor, motor_rpm
        )
        if not feasible_m:
            continue

        feasible_b, p_chem_kw, joule_w = _solve_pack_electrical(
            vehicle, batt_state, p_elec_w
        )
        if not feasible_b:
            continue

        eng_out = evaluate_engine(eng, p_eng)
        equiv_fuel_g_s = eng_out.fuel_rate_g_per_s + s_soc * (
            p_chem_kw / GASOLINE_LHV_KJ_PER_G
        )
        thermal_penalty = thermal_weight * (joule_w / 1000.0)
        total_cost = equiv_fuel_g_s + thermal_penalty

        if total_cost < best_cost:
            best_cost = total_cost
            best_decision = EmsDecision(eng_out, t_m, eta_m, p_elec_w, p_regen_w)

    if best_decision is not None:
        return best_decision

    # Fallback if request exceeds combined envelope
    eng_out = evaluate_engine(eng, eng.max_power_kw)
    _, t_m, eta_m, p_elec_w, p_regen_w = _evaluate_motor_split(
        vehicle, batt_state, p_req_kw - eng.max_power_kw, omega_motor, motor_rpm
    )
    return EmsDecision(eng_out, t_m, eta_m, p_elec_w, p_regen_w)
