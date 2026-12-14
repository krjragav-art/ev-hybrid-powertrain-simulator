"""Internal combustion engine BSFC and emissions model for Parallel HEV mode."""

from __future__ import annotations

from dataclasses import dataclass

from .vehicles import EngineSpec


@dataclass(frozen=True)
class EngineOutput:
    """Instantaneous engine operating result."""

    engine_on: bool
    power_kw: float
    bsfc_g_per_kwh: float
    fuel_rate_g_per_s: float
    co2_rate_g_per_s: float


def evaluate_engine(
    spec: EngineSpec,
    requested_power_kw: float,
) -> EngineOutput:
    """Evaluate BSFC-based fuel rate and CO2 emissions for requested shaft power."""
    if requested_power_kw <= 0.1:
        return EngineOutput(
            engine_on=False,
            power_kw=0.0,
            bsfc_g_per_kwh=0.0,
            fuel_rate_g_per_s=0.0,
            co2_rate_g_per_s=0.0,
        )

    p_kw = min(requested_power_kw, spec.max_power_kw)
    load_frac = p_kw / spec.max_power_kw

    # Willans-line friction/pumping overhead + load-dependent BSFC curve
    penalty = 115.0 * ((load_frac - 0.62) ** 2) + 45.0 * max(0.0, 0.25 - load_frac)
    bsfc_indicated = spec.min_bsfc_g_per_kwh + penalty

    fuel_g_per_s = spec.idle_fuel_g_per_s + (bsfc_indicated * p_kw) / 3600.0
    bsfc = (fuel_g_per_s * 3600.0) / p_kw
    fuel_l_per_s = fuel_g_per_s / spec.fuel_density_g_per_l
    co2_g_per_s = fuel_l_per_s * spec.co2_g_per_l_fuel

    return EngineOutput(
        engine_on=True,
        power_kw=p_kw,
        bsfc_g_per_kwh=bsfc,
        fuel_rate_g_per_s=fuel_g_per_s,
        co2_rate_g_per_s=co2_g_per_s,
    )
