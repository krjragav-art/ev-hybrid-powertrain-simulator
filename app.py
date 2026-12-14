"""Interactive Streamlit dashboard for EV & Hybrid Powertrain Simulation."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys

import streamlit as st

ROOT_SRC = Path(__file__).resolve().parent / "src"
if str(ROOT_SRC) not in sys.path:
    sys.path.insert(0, str(ROOT_SRC))

from ev_sim.cycles import DRIVE_CYCLE_CATALOG, get_drive_cycle, load_custom_cycle_csv
from ev_sim.plotting import plot_cycle_overview
from ev_sim.simulator import compare_regen_impact, run_simulation
from ev_sim.vehicles import PRESET_VEHICLES

st.set_page_config(
    page_title="EV & Hybrid Powertrain Simulator",
    page_icon="⚡",
    layout="wide",
)

st.title("EV & Hybrid Powertrain Drive-Cycle & Thermal Simulator")
st.caption(
    "Longitudinal Vehicle Dynamics | Motor Efficiency Contour | Regenerative Braking | "
    "Battery Thermal & HEV Energy Management"
)

with st.sidebar:
    st.header("1. Vehicle & Powertrain")
    preset_key = st.selectbox(
        "Preset Platform",
        options=list(PRESET_VEHICLES.keys()),
        format_func=lambda k: PRESET_VEHICLES[k].name,
    )
    base_veh = PRESET_VEHICLES[preset_key]

    mass_kg = st.slider("Vehicle Mass (kg)", 1000, 2600, int(base_veh.mass_kg), step=20)
    drag_coeff = st.slider("Drag Coefficient (Cd)", 0.20, 0.45, float(base_veh.drag_coeff), step=0.01)
    frontal_area = st.slider("Frontal Area (m^2)", 1.80, 3.20, float(base_veh.frontal_area_m2), step=0.02)
    crr = st.slider("Rolling Resistance (Crr)", 0.006, 0.018, float(base_veh.rolling_resistance_coeff), step=0.0005, format="%.4f")

    st.header("2. Motor, Regen & Battery Thermal")
    motor_kw = st.slider("Peak Motor Power (kW)", 40, 300, int(base_veh.motor.peak_power_kw), step=5)
    batt_kwh = st.slider("Battery Capacity (kWh)", 1.0, 100.0, float(base_veh.battery.capacity_kwh), step=0.5)
    regen_enabled = st.checkbox("Enable Regenerative Braking", value=True)
    regen_share = st.slider(
        "Max Regen Brake Share",
        0.0,
        0.90,
        float(base_veh.max_regen_brake_share),
        step=0.05,
        disabled=not regen_enabled,
    )
    cooling_mode = st.radio(
        "Battery Cooling Architecture",
        options=["active_liquid", "passive_air"],
        index=0 if base_veh.battery.cooling_mode == "active_liquid" else 1,
    )
    ambient_temp_c = st.slider("Ambient Temperature (C)", 0.0, 48.0, 30.0, step=1.0)

    st.header("3. Control Optimization")
    shift_strategy = st.selectbox(
        "Multi-Speed BEV Shift Strategy",
        options=["efficiency_optimal", "speed_based"],
        disabled=(base_veh.powertrain != "BEV" or len(base_veh.transmission.gear_ratios) <= 1),
        help="efficiency_optimal selects the gear maximizing motor efficiency within speed/torque bounds.",
    )
    ems_mode = st.selectbox(
        "Parallel HEV Energy Management (EMS)",
        options=["thermal_ecms", "ecms", "rule_based"],
        disabled=(base_veh.powertrain != "HEV"),
        help="ECMS minimizes equivalent fuel cost; Thermal-ECMS adds Joule-heat protection above 36 C.",
    )

    st.header("4. Drive Cycle")
    cycle_key = st.selectbox(
        "Standard Drive Cycle",
        options=list(DRIVE_CYCLE_CATALOG.keys()),
        format_func=lambda k: DRIVE_CYCLE_CATALOG[k].name,
    )
    uploaded_csv = st.file_uploader("Or upload custom 1 Hz CSV (time_s, speed_kmh, grade_pct)", type=["csv"])

custom_veh = replace(
    base_veh,
    mass_kg=float(mass_kg),
    drag_coeff=float(drag_coeff),
    frontal_area_m2=float(frontal_area),
    rolling_resistance_coeff=float(crr),
    regen_enabled=regen_enabled,
    max_regen_brake_share=float(regen_share),
    shift_strategy=shift_strategy,
    ems_mode=ems_mode,
    motor=replace(base_veh.motor, peak_power_kw=float(motor_kw)),
    battery=replace(
        base_veh.battery,
        capacity_kwh=float(batt_kwh),
        cooling_mode=cooling_mode,
    ),
)

if uploaded_csv is not None:
    cycle_df = load_custom_cycle_csv(uploaded_csv)
    cycle_label = uploaded_csv.name
else:
    cycle_df = get_drive_cycle(cycle_key)
    cycle_label = cycle_key

if regen_enabled:
    comp = compare_regen_impact(custom_veh, cycle_df, cycle_label, ambient_temp_c)
    result = comp["with_regen"]
    energy_saved_pct = comp["energy_saved_pct"]
    range_gain_pct = comp["range_gain_pct"]
else:
    result = run_simulation(custom_veh, cycle_df, cycle_label, ambient_temp_c)
    energy_saved_pct = 0.0
    range_gain_pct = 0.0

s = result.summary

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Distance", f"{s['distance_km']} km")
col2.metric("Consumption", f"{s['energy_consumption_wh_per_km']} Wh/km", delta=f"-{energy_saved_pct}% w/ regen" if regen_enabled else "Regen OFF")
if custom_veh.powertrain == "BEV":
    col3.metric("Est. Range", f"{s['estimated_usable_range_km']} km", delta=f"+{range_gain_pct}% w/ regen" if regen_enabled else None)
else:
    col3.metric("SoC-Corr. Fuel", f"{s['soc_corrected_l_per_100km']} L/100km", delta=f"{s['soc_corrected_co2_g_per_km']} g CO2/km")
col4.metric("Regen Recovered", f"{s['regen_recovered_kwh']} kWh", delta=f"{s['regen_recovery_pct_of_braking']}% of braking")
col5.metric("Peak Pack Temp", f"{s['peak_battery_temp_c']} C", delta=f"+{s['temp_rise_c']} C rise")

st.pyplot(plot_cycle_overview(result))

with st.expander("View Cycle Summary Table & Raw 1 Hz Telemetry"):
    st.json(s)
    st.dataframe(result.telemetry.head(200), use_container_width=True)
    csv_bytes = result.telemetry.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download Full 1 Hz Telemetry CSV",
        data=csv_bytes,
        file_name=f"{preset_key}_{cycle_label}_telemetry.csv",
        mime="text/csv",
    )
