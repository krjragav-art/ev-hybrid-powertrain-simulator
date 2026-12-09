"""Lumped-parameter battery electrical (OCV-Rint) and thermal model."""

from __future__ import annotations

from dataclasses import dataclass
import math

from .vehicles import BatterySpec


@dataclass
class BatteryState:
    """Mutable battery state tracked over simulation time steps."""

    soc: float
    temperature_c: float
    voltage_v: float = 0.0
    current_a: float = 0.0
    heat_gen_w: float = 0.0
    heat_rejected_w: float = 0.0


def open_circuit_voltage_v(spec: BatterySpec, soc: float) -> float:
    """Compute pack open-circuit voltage as a smooth function of SoC."""
    soc_clamped = max(0.0, min(1.0, soc))
    return spec.nominal_voltage_v * (0.88 + 0.20 * soc_clamped)


def effective_internal_resistance_ohm(spec: BatterySpec, temp_c: float) -> float:
    """Account for cold-temperature resistance rise below 25 C."""
    cold_delta = max(0.0, 25.0 - temp_c)
    return spec.internal_resistance_ohm * (1.0 + 0.015 * cold_delta)


def max_regen_charge_power_w(spec: BatterySpec, soc: float, temp_c: float) -> float:
    """Maximum allowable battery charge power (W) considering C-rate and high-SoC taper."""
    if soc >= spec.max_soc:
        return 0.0
    v_oc = open_circuit_voltage_v(spec, soc)
    max_i = spec.max_charge_c_rate * spec.capacity_ah
    # Taper charging smoothly above (max_soc - 0.10)
    taper_start = spec.max_soc - 0.10
    if soc > taper_start:
        taper = max(0.0, (spec.max_soc - soc) / 0.10)
        max_i *= taper
    # Cold derating below 10 C
    if temp_c < 10.0:
        max_i *= max(0.25, (temp_c + 10.0) / 20.0)
    return v_oc * max_i


def step_battery(
    spec: BatterySpec,
    state: BatteryState,
    power_demand_w: float,
    ambient_temp_c: float,
    dt_s: float = 1.0,
) -> BatteryState:
    """Advance electrical SoC and lumped-capacitance temperature by dt_s."""
    v_oc = open_circuit_voltage_v(spec, state.soc)
    r_int = effective_internal_resistance_ohm(spec, state.temperature_c)

    # Solve V_oc * I - I^2 * R_int = P_batt (I > 0 is discharge)
    discriminant = (v_oc ** 2) - 4.0 * r_int * power_demand_w
    if discriminant < 0.0:
        # Power exceeds pack theoretical maximum; clamp to max deliverable
        current_a = v_oc / (2.0 * r_int)
    else:
        current_a = (v_oc - math.sqrt(discriminant)) / (2.0 * r_int)

    v_term = v_oc - current_a * r_int

    delta_soc = -(current_a * dt_s) / (3600.0 * spec.capacity_ah)
    next_soc = max(0.0, min(1.0, state.soc + delta_soc))

    # Joule heating + cooling rejection
    q_gen_w = (current_a ** 2) * r_int
    q_passive_w = spec.passive_h_w_per_m2k * spec.surface_area_m2 * (
        state.temperature_c - ambient_temp_c
    )

    q_active_w = 0.0
    if (
        spec.cooling_mode == "active_liquid"
        and state.temperature_c > spec.liquid_target_temp_c
    ):
        overtemp = state.temperature_c - spec.liquid_target_temp_c
        q_active_w = min(spec.liquid_coolant_max_w, 450.0 * overtemp)

    q_total_out_w = q_passive_w + q_active_w
    d_temp_c = ((q_gen_w - q_total_out_w) / spec.thermal_mass_j_per_k) * dt_s
    next_temp_c = state.temperature_c + d_temp_c

    return BatteryState(
        soc=next_soc,
        temperature_c=next_temp_c,
        voltage_v=v_term,
        current_a=current_a,
        heat_gen_w=q_gen_w,
        heat_rejected_w=q_total_out_w,
    )
