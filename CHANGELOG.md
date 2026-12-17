# Changelog

All notable versions of the **EV & Hybrid Powertrain Drive-Cycle & Thermal Simulator** are documented here.

## [v2.0.0] — Upgraded Control Optimization Release
### Added
- **Thermal-Aware Adaptive ECMS (`src/ev_sim/ems.py`):** Optimal instantaneous Parallel HEV power-split solver with adaptive SoC penalty $s(\text{SoC})$ and $I^2 R_{\text{int}}$ Joule-heat protection above $36\,^\circ\text{C}$.
- **Efficiency-Optimal 2-Speed BEV Gear Shifting (`src/ev_sim/dynamics.py`):** Evaluates candidate gear ratios directly on the 2D motor efficiency contour with `0.8%` anti-hunting hysteresis (`--shift-strategy efficiency_optimal`).
- **Willans-Line IC Engine Losses (`src/ev_sim/engine.py`) & SoC-Corrected Fuel/CO₂ KPIs (`src/ev_sim/simulator.py`):** Captures light-load throttling/pumping overhead and ensures apples-to-apples energy parity across strategies.
- **CLI & Streamlit Controls (`src/ev_sim/cli.py`, `app.py`):** Exposed `--shift-strategy`, `--ems-mode`, and live UI selectors.
- **Automated Benchmark & Tests:** Added `scripts/generate_advancement_plots.py` and expanded `tests/test_simulator.py` (`8 passed`).

### Measured Improvements Over v1.0.0 Baseline
- **2-Speed BEV (IDC):** `180.25` $\rightarrow$ **`171.98 Wh/km`** (**`-4.59%` energy**, range `+17.0 km`)
- **2-Speed BEV (WLTP Class 3):** `157.64` $\rightarrow$ **`155.20 Wh/km`** (**`-1.55%` energy**, range `+6.4 km`)
- **Parallel HEV (IDC, Adaptive ECMS):** `6.54` $\rightarrow$ **`5.53 L/100 km`** (**`-15.44%` SoC-corrected fuel & CO₂**)
- **Parallel HEV (45 °C WLTP, Thermal-Aware ECMS):** Cut cumulative battery Joule heat by **`55.8%`** (`142.4` $\rightarrow$ `62.9 kJ`) vs. fuel-only ECMS while still saving **`4.46%` fuel** over Rule-Based baseline.

---

## [v1.0.0] — Initial Baseline Release
- 1 Hz longitudinal road-load physics (`rolling`, `aero`, `grade`, `rotational inertia`)
- 2D electric motor efficiency contour & constant-torque / field-weakening envelope
- Constrained regenerative braking blending (low-speed cutoff, torque cap, C-rate, high-SoC taper, cold derating)
- $\mathrm{OCV}\text{--}R_{\mathrm{int}}$ battery electrical & lumped thermal model (`passive_air` vs. `active_liquid`)
- Rule-based charge-sustaining Parallel HEV EMS & built-in IDC, WLTP Class 3, and Mixed Grade cycles
- Interactive Streamlit app, CLI exporter, and 4-panel Matplotlib telemetry plots
