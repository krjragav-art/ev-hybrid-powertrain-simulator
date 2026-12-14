"""Vehicle, powertrain, battery, and engine specifications."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


PowertrainType = Literal["BEV", "HEV"]
CoolingMode = Literal["passive_air", "active_liquid"]
ShiftStrategy = Literal["speed_based", "efficiency_optimal"]
EmsStrategy = Literal["rule_based", "ecms", "thermal_ecms"]


@dataclass(frozen=True)
class MotorSpec:
    """Traction electric motor and inverter specification."""

    peak_power_kw: float
    peak_torque_nm: float
    base_speed_rpm: float
    max_speed_rpm: float
    peak_efficiency: float = 0.94
    inverter_efficiency: float = 0.97
    regen_torque_fraction: float = 0.85


@dataclass(frozen=True)
class TransmissionSpec:
    """Single-speed or multi-speed drivetrain specification."""

    gear_ratios: tuple[float, ...]
    final_drive_ratio: float = 1.0
    efficiency: float = 0.96
    shift_speeds_kmh: tuple[float, ...] = ()

    def select_gear(self, speed_kmh: float) -> tuple[int, float]:
        """Return 1-indexed gear number and total reduction ratio for speed."""
        if len(self.gear_ratios) == 1:
            return 1, self.gear_ratios[0] * self.final_drive_ratio

        gear_idx = 0
        for threshold in self.shift_speeds_kmh:
            if speed_kmh >= threshold:
                gear_idx += 1
        gear_idx = min(gear_idx, len(self.gear_ratios) - 1)
        return gear_idx + 1, self.gear_ratios[gear_idx] * self.final_drive_ratio


@dataclass(frozen=True)
class BatterySpec:
    """Pack electrical and lumped-capacitance thermal specification."""

    capacity_kwh: float
    nominal_voltage_v: float
    internal_resistance_ohm: float
    thermal_mass_j_per_k: float
    surface_area_m2: float
    cooling_mode: CoolingMode = "active_liquid"
    passive_h_w_per_m2k: float = 12.0
    liquid_coolant_max_w: float = 3500.0
    liquid_target_temp_c: float = 35.0
    initial_soc: float = 0.85
    min_soc: float = 0.10
    max_soc: float = 0.95
    max_charge_c_rate: float = 2.0
    auxiliary_load_kw: float = 0.45

    @property
    def capacity_ah(self) -> float:
        """Nominal pack capacity in Ampere-hours."""
        return (self.capacity_kwh * 1000.0) / self.nominal_voltage_v


@dataclass(frozen=True)
class EngineSpec:
    """Internal combustion engine specification for Parallel HEV mode."""

    max_power_kw: float
    peak_torque_nm: float
    min_bsfc_g_per_kwh: float = 225.0
    idle_fuel_g_per_s: float = 0.22
    fuel_density_g_per_l: float = 745.0
    co2_g_per_l_fuel: float = 2310.0
    ev_launch_speed_kmh: float = 32.0
    assist_power_threshold_kw: float = 22.0
    target_soc: float = 0.55


@dataclass(frozen=True)
class VehicleSpec:
    """Complete vehicle and powertrain configuration."""

    name: str
    powertrain: PowertrainType
    mass_kg: float
    drag_coeff: float
    frontal_area_m2: float
    rolling_resistance_coeff: float
    wheel_radius_m: float
    rotational_inertia_factor: float
    motor: MotorSpec
    transmission: TransmissionSpec
    battery: BatterySpec
    engine: EngineSpec | None = None
    regen_enabled: bool = True
    max_regen_brake_share: float = 0.70
    air_density_kg_m3: float = 1.225
    shift_strategy: ShiftStrategy = "speed_based"
    ems_mode: EmsStrategy = "rule_based"
    description: str = field(default="")


COMPACT_EV_SUV = VehicleSpec(
    name="Compact EV SUV (1-Speed)",
    powertrain="BEV",
    mass_kg=1540.0,
    drag_coeff=0.33,
    frontal_area_m2=2.42,
    rolling_resistance_coeff=0.010,
    wheel_radius_m=0.335,
    rotational_inertia_factor=0.04,
    motor=MotorSpec(
        peak_power_kw=105.0,
        peak_torque_nm=250.0,
        base_speed_rpm=4010.0,
        max_speed_rpm=12000.0,
        peak_efficiency=0.94,
    ),
    transmission=TransmissionSpec(
        gear_ratios=(9.2,),
        final_drive_ratio=1.0,
        efficiency=0.965,
    ),
    battery=BatterySpec(
        capacity_kwh=40.5,
        nominal_voltage_v=350.0,
        internal_resistance_ohm=0.085,
        thermal_mass_j_per_k=145000.0,
        surface_area_m2=2.8,
        cooling_mode="active_liquid",
        initial_soc=0.85,
    ),
    description="Front-wheel-drive compact electric SUV with 40.5 kWh liquid-cooled pack.",
)

PERFORMANCE_EV_2SPD = VehicleSpec(
    name="Performance EV Sedan (2-Speed)",
    powertrain="BEV",
    mass_kg=1880.0,
    drag_coeff=0.24,
    frontal_area_m2=2.22,
    rolling_resistance_coeff=0.0085,
    wheel_radius_m=0.345,
    rotational_inertia_factor=0.05,
    motor=MotorSpec(
        peak_power_kw=220.0,
        peak_torque_nm=410.0,
        base_speed_rpm=5120.0,
        max_speed_rpm=16000.0,
        peak_efficiency=0.96,
    ),
    transmission=TransmissionSpec(
        gear_ratios=(11.2, 6.4),
        final_drive_ratio=1.0,
        efficiency=0.96,
        shift_speeds_kmh=(78.0,),
    ),
    battery=BatterySpec(
        capacity_kwh=75.0,
        nominal_voltage_v=400.0,
        internal_resistance_ohm=0.055,
        thermal_mass_j_per_k=240000.0,
        surface_area_m2=3.6,
        cooling_mode="active_liquid",
        initial_soc=0.90,
    ),
    description="High-efficiency aero EV sedan featuring a 2-speed gearbox for launch & highway efficiency.",
)

PARALLEL_HEV_CROSSOVER = VehicleSpec(
    name="Parallel HEV Crossover (1.5L + E-Motor)",
    powertrain="HEV",
    mass_kg=1590.0,
    drag_coeff=0.31,
    frontal_area_m2=2.38,
    rolling_resistance_coeff=0.0095,
    wheel_radius_m=0.338,
    rotational_inertia_factor=0.05,
    motor=MotorSpec(
        peak_power_kw=65.0,
        peak_torque_nm=180.0,
        base_speed_rpm=3450.0,
        max_speed_rpm=11000.0,
        peak_efficiency=0.93,
    ),
    transmission=TransmissionSpec(
        gear_ratios=(3.60, 2.15, 1.45, 1.05, 0.82),
        final_drive_ratio=3.85,
        efficiency=0.94,
        shift_speeds_kmh=(22.0, 42.0, 68.0, 96.0),
    ),
    battery=BatterySpec(
        capacity_kwh=1.8,
        nominal_voltage_v=240.0,
        internal_resistance_ohm=0.11,
        thermal_mass_j_per_k=26000.0,
        surface_area_m2=0.85,
        cooling_mode="passive_air",
        initial_soc=0.58,
        min_soc=0.30,
        max_soc=0.80,
        max_charge_c_rate=8.0,
        auxiliary_load_kw=0.35,
    ),
    engine=EngineSpec(
        max_power_kw=85.0,
        peak_torque_nm=148.0,
        min_bsfc_g_per_kwh=222.0,
        ev_launch_speed_kmh=32.0,
        assist_power_threshold_kw=22.0,
        target_soc=0.55,
    ),
    description="Charge-sustaining parallel hybrid crossover with EV launch, engine load-leveling, and regen.",
)

PRESET_VEHICLES: dict[str, VehicleSpec] = {
    "compact_ev": COMPACT_EV_SUV,
    "performance_ev_2spd": PERFORMANCE_EV_2SPD,
    "parallel_hev": PARALLEL_HEV_CROSSOVER,
}


def get_preset_vehicle(key: str) -> VehicleSpec:
    """Return a preset VehicleSpec by registry key."""
    if key not in PRESET_VEHICLES:
        available = ", ".join(sorted(PRESET_VEHICLES))
        raise KeyError(f"Unknown vehicle preset '{key}'. Available: {available}")
    return PRESET_VEHICLES[key]
