# EV & Hybrid Powertrain Drive-Cycle & Thermal Simulator

A physics-based longitudinal vehicle dynamics, regenerative braking, battery thermal, and Parallel HEV Energy Management Strategy (EMS) simulator built in Python.

## Key Engineering Capabilities

1. **Longitudinal Vehicle Dynamics (`src/ev_sim/dynamics.py`)**
   - Rolling resistance, aerodynamic drag, road grade force ($m g \sin\theta$), and rotational inertia factor.
   - Single-speed and multi-speed transmission gear selection with drivetrain efficiency.
   - 2D electric motor efficiency contour $\eta_m(T, \text{RPM})$ and constant-torque / field-weakening speed envelope.

2. **Regenerative Braking & Friction Blending (`src/ev_sim/simulator.py`)**
   - Splits deceleration torque between regenerative motor braking and hydraulic friction brakes.
   - Enforces motor regen torque limits, low-speed cutoff (< 5 km/h), battery C-rate cap, and high-SoC charging taper.
   - Quantifies **Energy Saved (%)** and **Range Gain (%)** vs. friction-only braking.

3. **Battery Electrical & Lumped Thermal Model (`src/ev_sim/battery.py`)**
   - Open-Circuit Voltage $V_{\text{oc}}(\text{SoC})$ + temperature-dependent internal resistance $R_{\text{int}}(T)$.
   - Solves pack current $I$ and $I^2 R_{\text{int}}$ Joule heat generation at 1 Hz.
   - Compares **Passive Air Cooling** vs. **Active Liquid Cooling** thermal rise.

4. **Parallel HEV Charge-Sustaining EMS (`src/ev_sim/engine.py`, `simulator.py`)**
   - Low-speed pure-EV launch, IC engine load-leveling around optimal BSFC, and battery-charging generator mode.
   - Outputs fuel economy ($\text{km/L}$, $\text{L/100 km}$) and $\text{CO}_2$ emissions ($\text{g/km}$).

5. **Standard Drive Cycles & Custom CSV Support (`src/ev_sim/cycles.py`)**
   - **IDC** (Indian Driving Cycle, 648 s)
   - **WLTP Class 3 Representative** (1800 s, up to 131 km/h)
   - **Mixed Urban + Highway + ±5% Grade** (900 s)

## Benchmark Results & Telemetry Plots

### WLTP Class 3 Fleet Comparison
| Vehicle Platform | Powertrain | Consumption (Wh/km) | Est. Usable Range (km) | Regen Recovered (kWh) | Peak Pack Temp (°C) | Fuel (L/100 km) | CO₂ (g/km) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Compact EV SUV (1-Speed) | BEV | 171.78 | 200.4 | 0.110 | 29.49 | — | — |
| Performance EV Sedan (2-Speed) | BEV | 157.64 | 404.4 | 0.186 | 28.38 | — | — |
| Parallel HEV Crossover (1.5L + E-Motor) | HEV | -1.06 *(charge-sustaining)* | — | 0.551 | 29.05 | 4.57 | 105.48 |

**IDC Regenerative Braking Impact (Compact EV SUV):** `159.55 Wh/km` (`215.8 km` range) with regen vs. `181.33 Wh/km` (`189.8 km` range) without regen — **12.01% energy saved (+13.7% range gain)**.

### Compact EV SUV (1-Speed) — WLTP Class 3
![Compact EV SUV WLTP Class 3 Telemetry](outputs/compact_ev_suv_1-speed__wltp_class3.png)

### Performance EV Sedan (2-Speed) — WLTP Class 3
![Performance EV Sedan 2-Speed WLTP Class 3 Telemetry](outputs/performance_ev_sedan_2-speed__wltp_class3.png)

### Parallel HEV Crossover (1.5L + E-Motor) — WLTP Class 3
![Parallel HEV Crossover WLTP Class 3 Telemetry](outputs/parallel_hev_crossover_1.5l_+_e-motor__wltp_class3.png)

### Compact EV SUV — Indian Driving Cycle (IDC)
![Compact EV SUV IDC Telemetry](outputs/compact_ev_suv_1-speed__idc.png)

## Quick Start

```powershell
# Activate environment
.\.venv\Scripts\Activate.ps1

# Run unit & integration tests
pytest -v

# Benchmark all 3 preset platforms on WLTP Class 3
python -m ev_sim.cli --cycle wltp_class3 --compare-all --output-dir outputs

# Quantify regenerative braking impact on IDC
python -m ev_sim.cli --vehicle compact_ev --cycle idc --compare-regen --output-dir outputs

# Launch interactive Streamlit dashboard
streamlit run app.py
```

## Project Structure

```text
ev-hybrid-powertrain-simulator/
├── app.py                     # Interactive Streamlit simulator UI
├── pyproject.toml
├── requirements.txt
├── src/ev_sim/
│   ├── battery.py             # OCV-Rint electrical + lumped thermal model
│   ├── cli.py                 # CLI runner & fleet comparison exporter
│   ├── cycles.py              # IDC, WLTP Class 3, Grade cycles & CSV loader
│   ├── dynamics.py            # Road loads, motor envelope & efficiency map
│   ├── engine.py              # IC engine BSFC & CO2 model (HEV)
│   ├── plotting.py            # 4-panel engineering telemetry plots
│   ├── simulator.py           # 1 Hz BEV / HEV simulation engine
│   └── vehicles.py            # Preset EV & HEV vehicle definitions
└── tests/
    └── test_simulator.py
```
