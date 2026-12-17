# EV & Hybrid Powertrain Drive-Cycle & Thermal Simulator (`v2.0.0`)

A physics-based longitudinal vehicle dynamics, regenerative braking, battery thermal, and optimal Parallel HEV Energy Management Strategy (EMS) simulator built in Python.

> **Version Upgrade (`v1.0.0` $\rightarrow$ `v2.0.0`):** Upgraded from fixed rule-based thresholds (`v1.0.0` baseline) to **Efficiency-Optimal 2-Speed BEV Shifting** (`-4.59%` IDC energy) and **Thermal-Aware Adaptive ECMS** (`-15.44%` IDC fuel/$\text{CO}_2$, `-55.8%` battery Joule heat at `45 °C`). See [`CHANGELOG.md`](CHANGELOG.md) for the full release comparison.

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

4. **Parallel HEV Energy Management & Optimal Control (`src/ev_sim/ems.py`, `engine.py`, `simulator.py`)**
   - Supports **Rule-Based EMS**, **Adaptive ECMS** (Equivalent Consumption Minimization Strategy), and **Thermal-Aware ECMS** (penalizes Joule heating $I^2 R_{\text{int}}$ above $36\,^\circ\text{C}$).
   - Evaluates Willans-line BSFC fuel economy ($\text{km/L}$, $\text{L/100 km}$), $\text{CO}_2$ emissions ($\text{g/km}$), and SoC-corrected fuel parity.

5. **Efficiency-Optimal Multi-Speed Shift & Standard Drive Cycles (`src/ev_sim/dynamics.py`, `cycles.py`)**
   - Selects BEV gear ratios dynamically from the 2D motor efficiency contour with hysteresis anti-hunting (`--shift-strategy efficiency_optimal`).
   - Built-in **IDC** (648 s), **WLTP Class 3 Representative** (1800 s), **Mixed Urban + Highway + ±5% Grade** (900 s), and custom CSV import.

## Benchmark Results & Control Advancements

### Control Optimization: Before vs. After (28 °C Ambient)
* **2-Speed BEV Efficiency-Optimal Shift (`efficiency_optimal` vs. fixed `78 km/h`):**
  * **IDC:** `180.25` $\rightarrow$ **`171.98 Wh/km`** (**`-4.59%` energy**, range `353.7` $\rightarrow$ `370.7 km`)
  * **WLTP Class 3:** `157.64` $\rightarrow$ **`155.20 Wh/km`** (**`-1.55%` energy**, range `404.4` $\rightarrow$ `410.8 km`)
  * **Mixed Grade (±5%):** `170.04` $\rightarrow$ **`168.85 Wh/km`** (**`-0.70%` energy**, range `374.9` $\rightarrow$ `377.6 km`)
* **Parallel HEV Adaptive ECMS (`ecms` vs. `rule_based`, SoC-corrected):**
  * **IDC:** `6.54` $\rightarrow$ **`5.53 L/100 km`** (**`-15.44%` fuel & $\text{CO}_2$**)
  * **WLTP Class 3:** `5.60` $\rightarrow$ **`5.29 L/100 km`** (**`-5.54%` fuel & $\text{CO}_2$**)
  * **Mixed Grade (±5%):** `5.29` $\rightarrow$ **`5.10 L/100 km`** (**`-3.59%` fuel & $\text{CO}_2$**)

![Control Optimization Comparison](outputs/advancement_optimization_comparison.png)

### Thermal-Aware ECMS at 45 °C Ambient (WLTP Class 3, Parallel HEV)
| Control Strategy | SoC-Corr. Fuel (L/100 km) | SoC-Corr. CO₂ (g/km) | Peak Pack Temp (°C) | Temp Rise (°C) | Cumulative Joule Heat (kJ) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Rule-Based EMS *(Baseline)* | 5.60 | 129.4 | 46.05 | +1.05 | 40.6 |
| Standard ECMS *(Fuel-Only)* | 5.29 | 122.1 | 49.18 | +4.18 | 142.4 |
| **Thermal-Aware ECMS *(Proposed)*** | **5.35** | **123.5** | **46.76** | **+1.76** | **62.9** *(−55.8% heat vs. ECMS)* |

![Thermal-Aware ECMS at 45 C](outputs/advancement_thermal_ecms_45c.png)

### WLTP Class 3 Baseline Fleet Comparison (`rule_based` / `speed_based`)
| Vehicle Platform | Powertrain | Consumption (Wh/km) | Est. Usable Range (km) | Regen Recovered (kWh) | Peak Pack Temp (°C) | Fuel (L/100 km) | CO₂ (g/km) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Compact EV SUV (1-Speed) | BEV | 171.78 | 200.4 | 0.110 | 29.49 | — | — |
| Performance EV Sedan (2-Speed) | BEV | 157.64 | 404.4 | 0.186 | 28.38 | — | — |
| Parallel HEV Crossover (1.5L + E-Motor) | HEV | -1.06 *(charge-sustaining)* | — | 0.551 | 29.05 | 5.63 | 129.94 |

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

# Run Thermal-Aware ECMS on Parallel HEV at 45 C ambient
python -m ev_sim.cli --vehicle parallel_hev --cycle wltp_class3 --ems-mode thermal_ecms --ambient-temp 45 --output-dir outputs

# Run Efficiency-Optimal Shift on 2-Speed EV
python -m ev_sim.cli --vehicle performance_ev_2spd --cycle idc --shift-strategy efficiency_optimal --output-dir outputs

# Generate Before-vs-After advancement benchmark plots
python scripts/generate_advancement_plots.py

# Launch interactive Streamlit dashboard
streamlit run app.py
```

## Project Structure

```text
ev-hybrid-powertrain-simulator/
├── app.py                     # Interactive Streamlit simulator UI
├── pyproject.toml
├── requirements.txt
├── scripts/
│   └── generate_advancement_plots.py
├── src/ev_sim/
│   ├── battery.py             # OCV-Rint electrical + lumped thermal model
│   ├── cli.py                 # CLI runner & fleet comparison exporter
│   ├── cycles.py              # IDC, WLTP Class 3, Grade cycles & CSV loader
│   ├── dynamics.py            # Road loads, optimal gear shift & efficiency map
│   ├── ems.py                 # Rule-Based, Adaptive ECMS & Thermal-Aware ECMS
│   ├── engine.py              # Willans-line IC engine BSFC & CO2 model
│   ├── plotting.py            # 4-panel engineering telemetry plots
│   ├── simulator.py           # 1 Hz BEV / HEV simulation engine
│   └── vehicles.py            # Preset EV & HEV vehicle definitions
└── tests/
    └── test_simulator.py
```
