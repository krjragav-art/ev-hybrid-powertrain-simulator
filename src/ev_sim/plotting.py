"""Publication-quality engineering plots for powertrain telemetry."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from .dynamics import motor_efficiency, motor_max_torque_nm
from .simulator import SimulationResult


def plot_cycle_overview(result: SimulationResult) -> plt.Figure:
    """Create a 4-panel engineering figure summarizing speed, power, motor map, and thermal state."""
    df = result.telemetry
    veh = result.vehicle

    fig, axes = plt.subplots(2, 2, figsize=(14, 9), dpi=140)
    fig.suptitle(
        f"{veh.name} — {result.cycle_name.upper()} Simulation",
        fontsize=14,
        fontweight="bold",
    )

    # Panel 1: Speed profile & gear / grade
    ax1 = axes[0, 0]
    ax1.plot(df["time_s"], df["speed_kmh"], color="#1f77b4", lw=1.6, label="Speed (km/h)")
    ax1.set_title("Drive Cycle Speed & Road Grade / Gear")
    ax1.set_xlabel("Time (s)")
    ax1.set_ylabel("Speed (km/h)", color="#1f77b4")
    ax1.grid(True, alpha=0.3)

    ax1_r = ax1.twinx()
    if df["grade_pct"].abs().max() > 0.01:
        ax1_r.plot(df["time_s"], df["grade_pct"], color="#d62728", ls="--", lw=1.2, label="Grade (%)")
        ax1_r.set_ylabel("Road Grade (%)", color="#d62728")
    else:
        ax1_r.step(df["time_s"], df["gear"], color="#2ca02c", ls=":", lw=1.3, label="Gear")
        ax1_r.set_ylabel("Gear", color="#2ca02c")

    # Panel 2: Power flows (Wheel, Battery, Regen, Engine if HEV)
    ax2 = axes[0, 1]
    ax2.plot(df["time_s"], df["battery_power_kw"], color="#ff7f0e", lw=1.3, label="Battery Power (kW)")
    ax2.fill_between(
        df["time_s"],
        0,
        -df["regen_power_kw"],
        color="#2ca02c",
        alpha=0.35,
        label="Regen Recovery (kW)",
    )
    if veh.powertrain == "HEV":
        ax2.plot(df["time_s"], df["engine_power_kw"], color="#9467bd", lw=1.3, label="IC Engine (kW)")
    ax2.axhline(0.0, color="black", lw=0.8)
    ax2.set_title("Powertrain Power Split & Regenerative Braking")
    ax2.set_xlabel("Time (s)")
    ax2.set_ylabel("Power (kW)")
    ax2.legend(loc="upper right", fontsize=8)
    ax2.grid(True, alpha=0.3)

    # Panel 3: Motor Torque-Speed Operating Points on Efficiency Contour
    ax3 = axes[1, 0]
    rpm_grid = np.linspace(100, veh.motor.max_speed_rpm, 60)
    t_env = np.array([motor_max_torque_nm(veh.motor, r) for r in rpm_grid])
    tq_grid = np.linspace(-veh.motor.peak_torque_nm, veh.motor.peak_torque_nm, 60)
    R, T = np.meshgrid(rpm_grid, tq_grid)
    Z = np.zeros_like(R)
    for ii in range(R.shape[0]):
        for jj in range(R.shape[1]):
            env_val = motor_max_torque_nm(veh.motor, float(R[ii, jj]))
            if abs(T[ii, jj]) <= env_val * 1.02:
                Z[ii, jj] = motor_efficiency(veh.motor, float(T[ii, jj]), float(R[ii, jj])) * 100.0
            else:
                Z[ii, jj] = np.nan

    contour = ax3.contourf(R, T, Z, levels=np.linspace(60, 96, 13), cmap="viridis", alpha=0.75)
    fig.colorbar(contour, ax=ax3, label="Motor Efficiency (%)")
    ax3.plot(rpm_grid, t_env, "k-", lw=1.8, label="Peak Envelope")
    ax3.plot(rpm_grid, -t_env * veh.motor.regen_torque_fraction, "r--", lw=1.4, label="Regen Limit")

    active_pts = df[df["motor_torque_nm"].abs() > 0.5]
    ax3.scatter(
        active_pts["motor_rpm"],
        active_pts["motor_torque_nm"],
        s=8,
        c="white",
        edgecolors="black",
        linewidths=0.4,
        alpha=0.7,
        label="Operating Points",
    )
    ax3.set_title("Motor Efficiency Map & Operating Points")
    ax3.set_xlabel("Motor Speed (RPM)")
    ax3.set_ylabel("Motor Torque (Nm)")
    ax3.legend(loc="lower right", fontsize=7.5)
    ax3.grid(True, alpha=0.25)

    # Panel 4: Battery SoC & Thermal Trajectory
    ax4 = axes[1, 1]
    l1 = ax4.plot(df["time_s"], df["soc_pct"], color="#1f77b4", lw=1.7, label="SoC (%)")
    ax4.set_title(f"Battery SoC & Thermal Response ({veh.battery.cooling_mode})")
    ax4.set_xlabel("Time (s)")
    ax4.set_ylabel("State of Charge (%)", color="#1f77b4")
    ax4.grid(True, alpha=0.3)

    ax4_r = ax4.twinx()
    l2 = ax4_r.plot(
        df["time_s"], df["battery_temp_c"], color="#d62728", lw=1.7, label="Pack Temp (C)"
    )
    ax4_r.set_ylabel("Battery Temp (C)", color="#d62728")
    lines = l1 + l2
    labels = [line.get_label() for line in lines]
    ax4.legend(lines, labels, loc="best", fontsize=8)

    fig.tight_layout(rect=[0, 0.02, 1, 0.96])
    return fig


def save_cycle_plots(result: SimulationResult, output_dir: str | Path) -> Path:
    """Save the 4-panel simulation figure to output_dir and return its path."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    safe_vehicle = result.vehicle.name.lower().replace(" ", "_").replace("(", "").replace(")", "").replace("/", "-")
    fig_path = out / f"{safe_vehicle}__{result.cycle_name}.png"
    fig = plot_cycle_overview(result)
    fig.savefig(fig_path, dpi=150)
    plt.close(fig)
    return fig_path
