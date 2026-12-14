"""Longitudinal vehicle dynamics, motor efficiency map, and regenerative braking."""

from __future__ import annotations

from dataclasses import dataclass
import math

from .vehicles import MotorSpec, VehicleSpec

GRAVITY_MPS2 = 9.81


@dataclass(frozen=True)
class RoadLoadForces:
    """Breakdown of instantaneous longitudinal forces (N) at the wheels."""

    rolling_n: float
    aero_n: float
    grade_n: float
    accel_n: float
    total_tractive_n: float


def compute_road_load(
    vehicle: VehicleSpec,
    speed_mps: float,
    accel_mps2: float,
    grade_pct: float,
) -> RoadLoadForces:
    """Compute longitudinal forces resisting motion and accelerating vehicle."""
    theta = math.atan(grade_pct / 100.0)
    is_moving = speed_mps > 0.05 or accel_mps2 > 0.05

    if not is_moving:
        return RoadLoadForces(0.0, 0.0, 0.0, 0.0, 0.0)

    f_roll = (
        vehicle.mass_kg
        * GRAVITY_MPS2
        * vehicle.rolling_resistance_coeff
        * math.cos(theta)
    )
    f_aero = (
        0.5
        * vehicle.air_density_kg_m3
        * vehicle.drag_coeff
        * vehicle.frontal_area_m2
        * (speed_mps ** 2)
    )
    f_grade = vehicle.mass_kg * GRAVITY_MPS2 * math.sin(theta)
    f_accel = (
        vehicle.mass_kg
        * (1.0 + vehicle.rotational_inertia_factor)
        * accel_mps2
    )
    total = f_roll + f_aero + f_grade + f_accel
    return RoadLoadForces(
        rolling_n=f_roll,
        aero_n=f_aero,
        grade_n=f_grade,
        accel_n=f_accel,
        total_tractive_n=total,
    )


def motor_max_torque_nm(motor: MotorSpec, motor_rpm: float) -> float:
    """Return continuous/peak motor shaft torque envelope at given speed (RPM)."""
    rpm = abs(motor_rpm)
    if rpm <= motor.base_speed_rpm or rpm < 1.0:
        return motor.peak_torque_nm
    omega = rpm * (2.0 * math.pi / 60.0)
    power_limited = (motor.peak_power_kw * 1000.0) / omega
    return min(motor.peak_torque_nm, power_limited)


def motor_efficiency(
    motor: MotorSpec,
    torque_nm: float,
    motor_rpm: float,
) -> float:
    """Evaluate smooth 2D motor efficiency contour eta(T, RPM)."""
    t_abs = abs(torque_nm)
    if t_abs < 1e-3:
        return 0.70

    rpm_norm = min(abs(motor_rpm) / max(motor.max_speed_rpm, 1.0), 1.0)
    t_env = max(motor_max_torque_nm(motor, motor_rpm), 1e-3)
    load_norm = min(t_abs / t_env, 1.0)

    # Optimal efficiency sweet spot near ~45% max speed and ~55% envelope torque
    speed_penalty = 0.14 * ((rpm_norm - 0.45) ** 2) / 0.30
    load_penalty = 0.18 * ((load_norm - 0.55) ** 2) / 0.35
    low_load_drop = 0.16 * math.exp(-load_norm / 0.10)

    eta = motor.peak_efficiency - speed_penalty - load_penalty - low_load_drop
    return max(0.55, min(motor.peak_efficiency, eta))


def select_optimal_gear(
    vehicle: VehicleSpec,
    speed_mps: float,
    wheel_power_w: float,
    prev_gear: int = 1,
    shift_hysteresis: float = 0.008,
) -> tuple[int, float]:
    """Select gear maximizing motor efficiency within speed and torque limits."""
    ratios = vehicle.transmission.gear_ratios
    if len(ratios) == 1:
        return 1, ratios[0] * vehicle.transmission.final_drive_ratio

    omega_wheel = speed_mps / vehicle.wheel_radius_m
    if omega_wheel <= 0.5 or abs(wheel_power_w) < 50.0:
        return vehicle.transmission.select_gear(speed_mps * 3.6)

    p_shaft_w = (
        wheel_power_w / vehicle.transmission.efficiency
        if wheel_power_w >= 0.0
        else wheel_power_w * vehicle.transmission.efficiency
    )

    best_score = -1.0
    best_gear = prev_gear
    best_ratio = ratios[prev_gear - 1] * vehicle.transmission.final_drive_ratio

    for idx, gr in enumerate(ratios):
        gear_num = idx + 1
        total_ratio = gr * vehicle.transmission.final_drive_ratio
        omega_m = omega_wheel * total_ratio
        rpm_m = omega_m * (60.0 / (2.0 * math.pi))
        if rpm_m > vehicle.motor.max_speed_rpm * 0.98:
            continue
        t_req = abs(p_shaft_w) / max(omega_m, 1e-3)
        t_limit = motor_max_torque_nm(vehicle.motor, rpm_m)
        if wheel_power_w < 0.0:
            t_limit *= vehicle.motor.regen_torque_fraction
        if t_req > t_limit:
            continue

        eta = motor_efficiency(vehicle.motor, t_req, rpm_m)
        score = eta if gear_num == prev_gear else eta - shift_hysteresis
        if score > best_score:
            best_score = score
            best_gear = gear_num
            best_ratio = total_ratio

    if best_score < 0.0:
        return vehicle.transmission.select_gear(speed_mps * 3.6)
    return best_gear, best_ratio
