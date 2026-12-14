"""Build a formatted Microsoft Word (.docx) technical paper and presentation guide."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
PAPER_DIR = ROOT / "paper"
FIG_DIR = PAPER_DIR / "figures"
OUT_FIG_DIR = ROOT / "outputs"
DOCX_PATH = PAPER_DIR / "Technical_Paper_EV_HEV_Powertrain_Simulator.docx"

NAVY = RGBColor(0x1B, 0x36, 0x5D)
DARK_TEXT = RGBColor(0x22, 0x22, 0x22)
MUTED = RGBColor(0x55, 0x55, 0x55)


def set_cell_shading(cell, hex_color: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_cell_margins(cell, top: int = 80, bottom: int = 80, left: int = 110, right: int = 110) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for name, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{name}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def add_heading_styled(doc: Document, text: str, level: int = 1) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12 if level == 1 else 9)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(13 if level == 1 else 11.5)
    run.font.color.rgb = NAVY


def add_body(doc: Document, text: str, bold_prefix: str = "", italic: bool = False) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.15
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.bold = True
        r_pre.font.name = "Times New Roman"
        r_pre.font.size = Pt(10.5)
        r_pre.font.color.rgb = DARK_TEXT
    r = p.add_run(text)
    r.italic = italic
    r.font.name = "Times New Roman"
    r.font.size = Pt(10.5)
    r.font.color.rgb = DARK_TEXT


def add_equation(doc: Document, eq_text: str, eq_num: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(5)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"{eq_text}      ({eq_num})")
    r.italic = True
    r.font.name = "Cambria Math"
    r.font.size = Pt(10.5)
    r.font.color.rgb = DARK_TEXT


def add_bullet(doc: Document, bold_lead: str, text: str) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.12
    if bold_lead:
        rb = p.add_run(bold_lead)
        rb.bold = True
        rb.font.name = "Times New Roman"
        rb.font.size = Pt(10.5)
        rb.font.color.rgb = DARK_TEXT
    rt = p.add_run(text)
    rt.font.name = "Times New Roman"
    rt.font.size = Pt(10.5)
    rt.font.color.rgb = DARK_TEXT


def add_styled_table(
    doc: Document,
    caption: str,
    headers: list[str],
    rows: list[list[str]],
) -> None:
    cap_p = doc.add_paragraph()
    cap_p.paragraph_format.space_before = Pt(7)
    cap_p.paragraph_format.space_after = Pt(3)
    cap_p.paragraph_format.keep_with_next = True
    cap_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rc = cap_p.add_run(caption)
    rc.bold = True
    rc.font.name = "Times New Roman"
    rc.font.size = Pt(9.5)
    rc.font.color.rgb = NAVY

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"

    for j, h in enumerate(headers):
        cell = table.rows[0].cells[j]
        set_cell_shading(cell, "1B365D")
        set_cell_margins(cell, 70, 70, 90, 90)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(h)
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for i, row in enumerate(rows):
        bg = "F4F7FA" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(row):
            cell = table.rows[i + 1].cells[j]
            set_cell_shading(cell, bg)
            set_cell_margins(cell, 60, 60, 90, 90)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j <= 1 and len(headers) >= 5 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(8.8)
            r.font.color.rgb = DARK_TEXT

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def add_figure(doc: Document, image_path: Path, caption: str, width_in: float = 6.35) -> None:
    if not image_path.exists():
        raise FileNotFoundError(f"Missing figure: {image_path}")
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(image_path), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(7)
    rc = p_cap.add_run(caption)
    rc.italic = True
    rc.font.name = "Times New Roman"
    rc.font.size = Pt(9)
    rc.font.color.rgb = MUTED


def build_document() -> Path:
    doc = Document()

    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.85)
        section.right_margin = Inches(0.85)
        header = section.header.paragraphs[0]
        header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        rh = header.add_run("Coupled Electro-Thermal & Drive-Cycle Evaluation of BEV and Parallel HEV Powertrains")
        rh.font.name = "Times New Roman"
        rh.font.size = Pt(8.5)
        rh.font.color.rgb = MUTED

    # Title Block
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(6)
    rt = p_title.add_run(
        "Coupled Electro-Thermal, Regenerative Braking, and Drive-Cycle Energy Evaluation "
        "of BEV and Parallel HEV Powertrains"
    )
    rt.bold = True
    rt.font.name = "Times New Roman"
    rt.font.size = Pt(16)
    rt.font.color.rgb = NAVY

    p_auth = doc.add_paragraph()
    p_auth.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_auth.paragraph_format.space_after = Pt(10)
    ra = p_auth.add_run(
        "Guru Ragavendren R\n"
        "Department of Mechanical Engineering, Sri Krishna College of Technology\n"
        "Coimbatore, Tamil Nadu, India  |  krjragav@gmail.com"
    )
    ra.font.name = "Times New Roman"
    ra.font.size = Pt(10)
    ra.font.color.rgb = DARK_TEXT

    # Abstract
    add_heading_styled(doc, "Abstract", level=1)
    add_body(
        doc,
        "Early-stage powertrain sizing relies on fast longitudinal vehicle models that capture drivetrain losses "
        "without sacrificing battery electro-thermal realism. Simplistic constant-efficiency calculators omit "
        "speed-dependent motor losses, charge-acceptance limits during regenerative braking, and Joule heating "
        "under high ambient temperatures. This study presents a 1 Hz discrete-time simulation framework implemented "
        "in Python to evaluate three representative passenger-vehicle architectures—a single-speed battery electric "
        "vehicle (BEV) compact SUV, a two-speed performance BEV sedan, and a five-speed charge-sustaining parallel "
        "hybrid electric vehicle (HEV)—across the Indian Driving Cycle (IDC), a representative WLTP Class 3 profile, "
        "and a mixed urban–highway route featuring ±5% road grades. Simulation results demonstrate a drive-cycle "
        "performance crossover: the lighter single-speed SUV outperforms the two-speed sedan under low-speed IDC "
        "stop-and-go conditions (159.55 vs. 180.25 Wh/km), whereas the two-speed aerodynamic sedan achieves superior "
        "efficiency on WLTP Class 3 (157.64 vs. 171.78 Wh/km). Regenerative braking extends usable driving range by "
        "13.70%–14.99% on IDC compared with 2.40%–4.47% on WLTP Class 3. Under sustained twin-WLTP operation at "
        "45 °C ambient temperature, active liquid cooling restricts end-of-cycle pack temperature to 36.32 °C, "
        "compared with 47.51 °C under passive air cooling.",
    )
    add_body(
        doc,
        "Battery electric vehicle, parallel hybrid electric vehicle, longitudinal vehicle dynamics, regenerative "
        "braking, battery thermal management, WLTP, Indian Driving Cycle.",
        bold_prefix="Keywords: ",
        italic=True,
    )

    # 1. Introduction
    add_heading_styled(doc, "1. Introduction", level=1)
    add_body(
        doc,
        "Electrified vehicle architectures require coordinated selection of traction motor ratings, transmission "
        "gear ratios, regenerative braking schedules, and battery thermal management hardware. Because vehicle energy "
        "consumption and pack thermal rise depend strongly on mission speed profiles and road topography, evaluating "
        "a powertrain on a single operating point or with a constant drivetrain efficiency yields misleading range estimates [1], [2].",
    )
    add_body(
        doc,
        "In developing automotive markets such as India, passenger vehicles routinely operate across contrasting duty "
        "cycles: congested urban corridors characterized by low average speeds and frequent deceleration, alongside "
        "higher-speed expressways under ambient temperatures exceeding 40 °C [4], [7]. Two engineering trade-offs "
        "emerge directly from these conditions. First, while multi-speed transmissions can shift electric motor "
        "operation toward higher-efficiency speed–torque islands during highway cruising, added vehicle mass and "
        "driveline complexity may yield little or negative return in low-speed urban traffic. Second, elevated ambient "
        "temperatures narrow the safe thermal operating margin of lithium-ion packs, whereas cold conditions raise "
        "internal resistance and limit regenerative charge acceptance [4], [5].",
    )
    add_body(
        doc,
        "This paper develops and exercises a unified 1 Hz quasi-static electro-thermal simulator to quantify these "
        "trade-offs across three distinct powertrain topologies without relying on proprietary commercial suites. "
        "The specific contributions are:",
    )
    add_bullet(doc, "Coupled Multi-Domain Formulation: ", "Integration of longitudinal dynamics, a 2D motor efficiency contour, constrained regenerative blending, and an OCV–Rint lumped thermal model.")
    add_bullet(doc, "Cross-Cycle Powertrain Benchmarking: ", "Quantitative evaluation of 1-speed BEV, 2-speed BEV, and rule-based charge-sustaining parallel HEV platforms across IDC, WLTP Class 3, and ±5% grade profiles.")
    add_bullet(doc, "Regenerative & Thermal Sensitivity Analysis: ", "Isolation of braking recovery gains and passive-air versus active-liquid battery cooling performance across 5 °C–45 °C ambient temperatures.")

    # 2. Nomenclature
    add_heading_styled(doc, "2. Nomenclature", level=1)
    add_styled_table(
        doc,
        "Table 1. Physical Symbols and Engineering Units",
        ["Symbol", "Physical Quantity", "Unit"],
        [
            ["m", "Vehicle test mass", "kg"],
            ["Cr", "Tire rolling resistance coefficient", "—"],
            ["Cd, Af", "Aerodynamic drag coefficient, frontal area", "—, m²"],
            ["δ_rot", "Rotational inertia mass factor", "—"],
            ["rw, G_tot", "Dynamic wheel radius, total gear reduction ratio", "m, —"],
            ["θ", "Road grade inclination angle", "rad"],
            ["η_m, η_inv, η_t", "Motor, inverter, and transmission efficiencies", "—"],
            ["V_oc, R_int", "Pack open-circuit voltage and internal resistance", "V, Ω"],
            ["C_th, T_b, T_amb", "Pack thermal capacitance, pack temp., ambient temp.", "J/K, °C, °C"],
            ["SoC", "Battery State of Charge", "—"],
        ],
    )

    # 3. Mathematical Modeling
    add_heading_styled(doc, "3. Mathematical Modeling and Control Architecture", level=1)
    add_heading_styled(doc, "3.1 Longitudinal Road-Load Dynamics", level=2)
    add_body(
        doc,
        "At each discrete time step Δt = 1 s, vehicle acceleration is evaluated from the 1 Hz reference speed trace. "
        "When the vehicle is in motion (v > 0.05 m/s or a > 0.05 m/s²), instantaneous tractive force F_w at the "
        "tire–road contact patch balances rolling resistance, aerodynamic drag, road grade weight component, and "
        "translational plus rotational inertia [3]:",
    )
    add_equation(doc, "F_w = m·g·Cr·cos(θ) + 0.5·ρ·Cd·Af·v² + m·g·sin(θ) + m·(1 + δ_rot)·a", "1")
    add_body(
        doc,
        "where g = 9.81 m/s², air density ρ = 1.225 kg/m³, and θ = arctan(grade% / 100). Instantaneous wheel "
        "mechanical power follows as P_w = F_w · v, and motor angular velocity is ω_m = (v / rw) · G_tot, with "
        "G_tot selected automatically by the transmission gear-shift schedule.",
    )

    add_heading_styled(doc, "3.2 Electric Motor Envelope and 2D Efficiency Contour", level=2)
    add_body(
        doc,
        "The traction machine delivers constant peak torque T_peak below base speed ω_base and enters constant-power "
        "field weakening above ω_base:",
    )
    add_equation(doc, "T_max(ω_m) = min( T_peak ,  P_peak / max(ω_m, 10⁻³) )", "2")
    add_body(
        doc,
        "Rather than assuming fixed motor efficiency, instantaneous efficiency η_m(T_m, RPM_m) is computed over a "
        "smooth two-dimensional contour bounded within [0.55, η_peak]. The contour models peak efficiency near 45% of "
        "maximum speed and 55% of envelope torque while capturing core/switching loss penalties at light torque loads "
        "and copper-loss drop-off at extreme speeds.",
    )

    add_heading_styled(doc, "3.3 Constrained Regenerative Braking and Friction Blending", level=2)
    add_body(
        doc,
        "During deceleration or downhill descent (P_w < 0), wheel braking power |P_w| is split between regenerative "
        "electrical recovery and hydraulic friction brakes. Electric regeneration is disabled below 1.4 m/s (~5 km/h) "
        "and when SoC ≥ SoC_max. Active regenerative power is governed by three cascaded hardware constraints: "
        "(1) a 70% maximum regenerative brake-force share for longitudinal braking stability, (2) a motor regenerative "
        "torque cap of 0.85·T_max, and (3) battery charge acceptance P_chg,max(SoC, T_b), which enforces the pack C-rate "
        "limit, tapers linearly across the top 10% SoC band, and derates charge current below 10 °C. Any excess braking "
        "demand is absorbed by mechanical friction brakes.",
    )

    add_heading_styled(doc, "3.4 Battery Electro-Thermal Model", level=2)
    add_body(
        doc,
        "Pack open-circuit voltage scales linearly with SoC as V_oc(SoC) = V_nom·(0.88 + 0.20·SoC), while internal "
        "resistance rises below 25 °C to represent cold electrolyte polarization:",
    )
    add_equation(doc, "R_int(T_b) = R_ref · [ 1 + 0.015 · max(0, 25 − T_b) ]", "3")
    add_body(
        doc,
        "For net pack electrical load P_batt (traction or regen power plus 0.45 kW auxiliary load for BEVs, 0.35 kW for HEV), "
        "pack current I (positive on discharge) solves V_oc·I − I²·R_int = P_batt:",
    )
    add_equation(doc, "I = [ V_oc − √(V_oc² − 4·R_int·P_batt) ] / (2·R_int)", "4")
    add_body(
        doc,
        "State of charge updates by Coulomb counting, and Joule heat generation I²·R_int drives a single-node lumped "
        "thermal energy balance:",
    )
    add_equation(doc, "C_th · (dT_b / dt) = I²·R_int − h·A_s·(T_b − T_amb) − Q_liq(T_b)", "5")
    add_body(
        doc,
        "Under passive air cooling, Q_liq = 0 with natural convection coefficient h = 12 W/(m²·K). Under active liquid "
        "cooling, a proportional chiller loop Q_liq = min(3500 W, 450·(T_b − 35)) engages whenever T_b exceeds 35 °C.",
    )

    add_heading_styled(doc, "3.5 Parallel HEV Charge-Sustaining EMS and Emissions", level=2)
    add_body(
        doc,
        "The parallel HEV uses a rule-based charge-sustaining energy management strategy targeting SoC_tgt = 55%. "
        "Pure-EV launch operates below 32 km/h when shaft demand is under 22 kW and sufficient charge remains, or when "
        "regen pushes SoC above 59% (EV-assist bleed). Above these thresholds, the 85 kW IC engine delivers load-leveled "
        "power biased toward 55% SoC, routing excess engine torque to charge the HV battery via the motor-generator. "
        "Fuel flow and tailpipe CO2 are computed from a quadratic Brake Specific Fuel Consumption (BSFC) curve with a "
        "222 g/kWh optimal efficiency floor.",
    )

    # 4. Simulation Setup
    add_heading_styled(doc, "4. Vehicle Platforms and Drive-Cycle Setup", level=1)
    add_styled_table(
        doc,
        "Table 2. Baseline Vehicle and Powertrain Parameters",
        ["Parameter", "Compact EV SUV (1-Spd)", "Performance EV Sedan (2-Spd)", "Parallel HEV Crossover"],
        [
            ["Vehicle Mass m (kg)", "1540", "1880", "1590"],
            ["Drag Coeff. Cd / Frontal Area (m²)", "0.33 / 2.42", "0.24 / 2.22", "0.31 / 2.38"],
            ["Rolling Resistance Cr", "0.0100", "0.0085", "0.0095"],
            ["Motor Peak (kW / Nm)", "105 / 250", "220 / 410", "65 / 180"],
            ["IC Engine Peak (kW / Nm)", "—", "—", "85 / 148"],
            ["Gear Ratios", "9.2 : 1", "11.2, 6.4 (@78 km/h)", "5-Speed × 3.85 Final Drive"],
            ["Battery Capacity / Voltage", "40.5 kWh / 350 V", "75.0 kWh / 400 V", "1.8 kWh / 240 V"],
            ["Default Thermal Architecture", "Active Liquid", "Active Liquid", "Passive Air"],
        ],
    )
    add_body(
        doc,
        "Three 1 Hz drive cycles were evaluated: (1) Indian Driving Cycle (IDC) comprising six 108 s urban sub-cycles "
        "(648 s total, 3.281 km, 42.0 km/h peak); (2) WLTP Class 3 Representative (1800 s four-phase urban/highway cycle "
        "peaking at 131.3 km/h) [6]; and (3) Mixed Urban–Highway–Grade (900 s with a +5% uphill climb over 300–450 s "
        "and a −5% downhill descent over 520–670 s).",
    )

    # 5. Results & Discussion
    add_heading_styled(doc, "5. Results and Parametric Discussion", level=1)
    add_heading_styled(doc, "5.1 Cross-Cycle Architecture Benchmark", level=2)
    add_styled_table(
        doc,
        "Table 3. Cross-Cycle Powertrain Benchmark at 28 °C Ambient Temperature",
        ["Cycle", "Platform", "Energy (Wh/km)", "Range (km)", "Regen (kWh)", "Peak T (°C)", "Fuel (L/100km)", "CO2 (g/km)"],
        [
            ["IDC", "Compact EV SUV (1-Spd)", "159.55", "215.8", "0.071", "28.07", "—", "—"],
            ["IDC", "Performance EV Sedan (2-Spd)", "180.25", "353.7", "0.089", "28.03", "—", "—"],
            ["IDC", "Parallel HEV Crossover", "1.24", "—", "0.312", "29.07", "4.95", "114.29"],
            ["WLTP Class 3", "Compact EV SUV (1-Spd)", "171.78", "200.4", "0.110", "29.49", "—", "—"],
            ["WLTP Class 3", "Performance EV Sedan (2-Spd)", "157.64", "404.4", "0.186", "28.38", "—", "—"],
            ["WLTP Class 3", "Parallel HEV Crossover", "-1.06", "—", "0.551", "29.05", "4.57", "105.48"],
            ["Mixed Grade", "Compact EV SUV (1-Spd)", "167.61", "205.4", "0.181", "29.14", "—", "—"],
            ["Mixed Grade", "Performance EV Sedan (2-Spd)", "170.04", "374.9", "0.312", "28.41", "—", "—"],
            ["Mixed Grade", "Parallel HEV Crossover", "0.51", "—", "0.342", "28.84", "4.48", "103.51"],
        ],
    )
    add_figure(
        doc,
        FIG_DIR / "fig1_architecture_benchmark.png",
        "Figure 1. (a) Specific BEV energy consumption and (b) parallel HEV fuel and CO2 performance across cycles.",
    )
    add_body(
        doc,
        "A pronounced duty-cycle efficiency crossover appears between the two electric vehicles. On urban IDC, the "
        "lighter 1-speed SUV achieves 159.55 Wh/km versus 180.25 Wh/km for the heavier 2-speed sedan (+340 kg), because "
        "inertial acceleration and rolling loads dominate while speed stays below the 78 km/h upshift point. Conversely, "
        "on WLTP Class 3, aerodynamic drag (∝ v²) dominates and the sedan's lower Cd·Af (0.533 vs. 0.799 m²) coupled "
        "with second-gear motor speed reduction drops consumption to 157.64 Wh/km against 171.78 Wh/km for the SUV. "
        "Meanwhile, the parallel HEV maintains charge-sustaining SoC across all cycles (−1.06 to +1.24 Wh/km net battery "
        "energy) with 4.48–4.95 L/100 km fuel consumption.",
    )
    add_figure(
        doc,
        OUT_FIG_DIR / "compact_ev_suv_1-speed__wltp_class3.png",
        "Figure 2. Detailed 4-panel WLTP Class 3 telemetry for the Compact EV SUV (speed/gear, power split, motor efficiency contour, and SoC/thermal curve).",
    )
    add_figure(
        doc,
        OUT_FIG_DIR / "parallel_hev_crossover_1.5l_+_e-motor__wltp_class3.png",
        "Figure 3. Detailed 4-panel WLTP Class 3 telemetry for the Parallel HEV Crossover illustrating 5-speed shifting, engine load-leveling, and charge-sustaining SoC.",
    )

    add_heading_styled(doc, "5.2 Regenerative Braking Sensitivity", level=2)
    add_styled_table(
        doc,
        "Table 4. Paired Regenerative Braking ON vs. OFF Comparison",
        ["Cycle", "Vehicle", "Regen ON (Wh/km)", "Regen OFF (Wh/km)", "Energy Saved", "Range Gain"],
        [
            ["IDC", "Compact EV SUV (1-Spd)", "159.55", "181.33", "12.01%", "+13.70%"],
            ["IDC", "Performance EV Sedan (2-Spd)", "180.25", "207.23", "13.02%", "+14.99%"],
            ["WLTP Class 3", "Compact EV SUV (1-Spd)", "171.78", "175.92", "2.35%", "+2.40%"],
            ["WLTP Class 3", "Performance EV Sedan (2-Spd)", "157.64", "164.67", "4.27%", "+4.47%"],
            ["Mixed Grade", "Compact EV SUV (1-Spd)", "167.61", "179.88", "6.82%", "+7.31%"],
            ["Mixed Grade", "Performance EV Sedan (2-Spd)", "170.04", "191.16", "11.05%", "+12.41%"],
        ],
    )
    add_figure(
        doc,
        FIG_DIR / "fig2_regen_range_gain.png",
        "Figure 4. Percentage driving range extension from regenerative braking across IDC, Mixed Grade, and WLTP Class 3.",
    )

    add_heading_styled(doc, "5.3 Ambient Temperature and Cooling Architecture Sweep (2× WLTP)", level=2)
    add_styled_table(
        doc,
        "Table 5. Compact EV SUV Thermal Sweep Over 3600 s Sustained 2× WLTP Class 3",
        ["Ambient (°C)", "Cooling Architecture", "Peak Temp (°C)", "End Temp (°C)", "ΔT (°C)", "End SoC (%)"],
        [
            ["5.0", "Passive Air / Active Liquid", "8.28", "8.23", "+3.28", "62.71%"],
            ["15.0", "Passive Air / Active Liquid", "17.88", "17.84", "+2.88", "62.76%"],
            ["25.0", "Passive Air / Active Liquid", "27.55", "27.51", "+2.55", "62.81%"],
            ["35.0", "Passive Air", "37.55", "37.51", "+2.55", "62.81%"],
            ["35.0", "Active Liquid (35 °C Setpoint)", "35.84", "35.63", "+0.84", "62.81%"],
            ["45.0", "Passive Air", "47.55", "47.51", "+2.55", "62.81%"],
            ["45.0", "Active Liquid (35 °C Setpoint)", "44.98", "36.32", "-0.02", "62.81%"],
        ],
    )
    add_figure(
        doc,
        FIG_DIR / "fig3_thermal_ambient_sweep.png",
        "Figure 5. (a) End-of-cycle pack temperature vs. ambient temperature and (b) 60-minute transient thermal profiles at 35 °C and 45 °C.",
    )
    add_body(
        doc,
        "Cold operation at 5 °C raises internal resistance via Eq. (3), amplifying ΔT by 28.6% compared with 25 °C "
        "(3.28 °C vs. 2.55 °C). At 45 °C ambient (representative of peak Indian summer highway conditions), passive air "
        "cooling climbs to 47.51 °C—beyond typical 40 °C continuous lithium-ion limits—whereas active liquid cooling "
        "pulls pack temperature down to 36.32 °C, achieving an 11.19 °C thermal reduction.",
    )

    add_heading_styled(doc, "5.4 Model Limitations and Future Scope", level=2)
    add_body(
        doc,
        "Three modeling boundaries warrant note: (1) auxiliary load is fixed at 0.45 kW rather than scaling dynamically "
        "with cabin HVAC compressor or PTC heater demand; (2) the single-node thermal capacitance neglects intra-pack "
        "cell-to-cell temperature gradients; and (3) the parallel HEV controller uses causal heuristic rules rather than "
        "globally optimal Dynamic Programming or ECMS. Future work will incorporate ambient-dependent HVAC models, "
        "Hydrogen Fuel-Cell (FCEV) polarization curves, and empirical validation against on-road OBD-II logs.",
    )

    # 6. Conclusion & References
    add_heading_styled(doc, "6. Conclusion", level=1)
    add_body(
        doc,
        "A modular 1 Hz electro-thermal powertrain simulator was formulated and applied across BEV and parallel HEV "
        "platforms. Results highlight a clear duty-cycle crossover between lightweight single-speed urban gearing "
        "(159.55 Wh/km on IDC) and two-speed aerodynamic highway cruising (157.64 Wh/km on WLTP Class 3), quantify "
        "regenerative range extensions up to +14.99% in stop-and-go urban driving, and confirm that active liquid "
        "cooling provides an 11.19 °C pack temperature reduction at 45 °C ambient.",
    )

    add_heading_styled(doc, "References", level=1)
    refs = [
        "[1] M. Ehsani, Y. Gao, S. Longo, and K. Ebrahimi, Modern Electric, Hybrid Electric, and Fuel Cell Vehicles, 3rd ed. CRC Press, 2018.",
        "[2] L. Guzzella and A. Sciarretta, Vehicle Propulsion Systems: Introduction to Modeling and Optimization, 3rd ed. Springer, 2013.",
        "[3] T. D. Gillespie, Fundamentals of Vehicle Dynamics. SAE International, 1992.",
        "[4] A. A. Pesaran, 'Battery thermal models for hybrid vehicle simulations,' J. Power Sources, vol. 110, no. 2, pp. 377–382, 2002.",
        "[5] K. Smith and C.-Y. Wang, 'Power and thermal characterization of a lithium-ion battery pack for HEVs,' J. Power Sources, vol. 160, no. 1, pp. 662–673, 2006.",
        "[6] UNECE, Global Technical Regulation No. 15: Worldwide harmonized Light vehicles Test Procedure (WLTP), Geneva, 2014.",
        "[7] ARAI, Indian Driving Cycle (IDC) for Emission and Energy Consumption Measurement, Pune, India.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(ref)
        r.font.name = "Times New Roman"
        r.font.size = Pt(9.5)
        r.font.color.rgb = DARK_TEXT

    # Appendix: Slide-by-Slide Presentation Guide
    doc.add_page_break()
    add_heading_styled(doc, "Appendix: 10-Slide Technical Presentation & Viva Q&A Guide", level=1)
    add_body(
        doc,
        "Use this structured talking guide when presenting your technical paper at college symposiums, SAE/IEEE student "
        "events, or technical interviews (target duration: 8–10 minutes).",
    )
    slides = [
        ("Slide 1 — Title & Motivation: ", "Introduce the title and explain why simple constant-efficiency EV range spreadsheets fail (they ignore part-load motor efficiency, regen limits, and battery thermal rise)."),
        ("Slide 2 — Objectives & Scope: ", "State the 3 powertrain platforms (1-Spd BEV, 2-Spd BEV, 5-Spd HEV) and 3 cycles (IDC, WLTP Class 3, ±5% Grade) simulated at 1 Hz."),
        ("Slide 3 — Road-Load & Motor Map: ", "Walk through Eq. (1) (rolling, aero, grade, inertia) and Eq. (2) (constant-torque vs. field-weakening), pointing out the 2D efficiency contour in Figure 2."),
        ("Slide 4 — Regenerative Braking & HEV EMS: ", "Highlight the 3 physical regen caps (< 5 km/h cutoff, 0.85 motor torque cap, C-rate/SoC/cold battery limit) and how the HEV maintains 55% target SoC."),
        ("Slide 5 — Battery Electro-Thermal Model: ", "Show Eq. (3)–(5): OCV–Rint current solver, I²R Joule heat, and 35 °C active liquid cooling threshold."),
        ("Slide 6 — Architecture Crossover Result (Figure 1): ", "Emphasize your headline finding: lighter 1-speed SUV wins IDC (159.55 vs. 180.25 Wh/km), while 2-speed aero sedan wins WLTP (157.64 vs. 171.78 Wh/km)."),
        ("Slide 7 — Regenerative Sensitivity (Figure 4): ", "Explain why urban IDC recovers +13.70% to +14.99% range while WLTP recovers +2.40% to +4.47% (aerodynamic drag ∝ v² dominates highway loss)."),
        ("Slide 8 — Thermal Sweep 5–45 °C (Figure 5): ", "Show how 5 °C cold resistance raises ΔT by 28.6%, while at 45 °C active liquid cooling reduces end pack temp by 11.19 °C (36.32 °C vs. 47.51 °C)."),
        ("Slide 9 — Limitations & Engineering Honesty: ", "Acknowledge constant 0.45 kW aux load (no dynamic AC), single-node lumped thermal mass, and rule-based EMS."),
        ("Slide 10 — Conclusion & Future Scope: ", "Summarize quantitative metrics and mention Hydrogen FCEV polarization modeling and OBD-II validation."),
    ]
    for lead, body in slides:
        add_bullet(doc, lead, body)

    add_heading_styled(doc, "Anticipated Judge / Interviewer Q&A", level=2)
    add_bullet(doc, "Q1: Why did the 2-speed sedan consume MORE energy than the 1-speed SUV on IDC? ", "Because IDC peaks at 42 km/h, never reaching the 78 km/h upshift threshold. Thus the heavier sedan (1880 kg vs. 1540 kg) pays an inertial acceleration penalty without benefiting from second gear.")
    add_bullet(doc, "Q2: Why didn't you use Dynamic Programming (DP) for the hybrid controller? ", "DP is non-causal and requires knowing the entire future trip beforehand. A rule-based charge-sustaining controller runs in real time at 1 Hz and still held net battery delta to −1.06 Wh/km on WLTP.")
    add_bullet(doc, "Q3: How would adding cabin A/C at 45 °C change the thermal results? ", "A 2–3 kW HVAC compressor load increases pack discharge current I and I²R Joule heating, making active liquid cooling even more vital to stay below 40 °C.")

    PAPER_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(str(DOCX_PATH))
    return DOCX_PATH


if __name__ == "__main__":
    out = build_document()
    print(f"Generated Word document: {out}")
