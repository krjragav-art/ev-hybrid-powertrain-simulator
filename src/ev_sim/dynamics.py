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
