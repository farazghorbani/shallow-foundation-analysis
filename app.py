"""Streamlit GUI for Shallow Foundation Bearing Capacity & Settlement Analysis.

AFE05 Advanced Foundation Engineering — Project 1 (Student ID Digit = 7 + All 3 Bonuses).
All inputs and outputs strictly use SI units (m, mm, kN, kPa, kN/m^3, deg, years).
"""

from __future__ import annotations

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.bearing_capacity import (
    compute_general_bearing_capacity,
    compute_slope_bearing_capacity,
    compute_uplift_capacity,
)
from src.explanations import format_report_markdown
from src.eccentricity import compute_one_way_eccentricity
from src.load_settlement import compute_load_settlement_curve
from src.models import (
    BearingCapacityInput,
    BearingCapacityMethod,
    BurlandBurbidgeInput,
    BurlandN60Trend,
    BurlandSandState,
    CalculationReport,
    ConsolidationInput,
    EccentricityDirection,
    EccentricityInput,
    ElasticSettlementMethod,
    FoundationShape,
    LoadSettlementInput,
    MaynePoulosInput,
    SchmertmannInput,
    SchmertmannLayer,
    ShearMode,
    SlopeBearingInput,
    SlopeMethod,
    UpliftInput,
    UpliftSoilType,
)
from src.plotting import (
    plot_burland_burbidge,
    plot_consolidation,
    plot_eccentricity,
    plot_general_bc_comparison,
    plot_load_settlement,
    plot_mayne_poulos,
    plot_schmertmann,
    plot_slope_sensitivity,
    plot_uplift_curve,
)
from src.settlement import (
    compute_burland_burbidge_settlement,
    compute_consolidation_settlement,
    compute_mayne_poulos_settlement,
    compute_schmertmann_settlement,
)

DOCS_DIR = PROJECT_ROOT / "docs"

st.set_page_config(
    page_title="Shallow Foundations Analyzer (AFE05 — ID Digit 7)",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
    div[data-testid="stMetricValue"] {font-size: 1.22rem; font-weight: 700;}
    div[data-testid="stMetricLabel"] p {font-size: 0.85rem;}
    .katex-display {overflow-x: auto; overflow-y: hidden; padding-bottom: 0.2rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


def render_report_panel(report: CalculationReport, filename: str, key_prefix: str) -> None:
    """Render warnings, expandable LaTeX step-by-step solution, and Markdown download."""
    for w in report.warnings:
        st.warning(w)

    with st.expander("Step-by-Step Descriptive Analytical Solution (LaTeX — Module G)", expanded=True):
        st.caption(f"**{report.method_name}**")
        for step in report.steps:
            st.markdown(f"**Step {step.step_number}: {step.title}**")
            if step.explanation:
                st.write(step.explanation)
            if step.formula_latex:
                st.latex(step.formula_latex)
            if step.substitution_latex:
                st.latex(step.substitution_latex)
            st.success(step.result_text)

        if report.assumptions:
            st.markdown("**Engineering Assumptions & Modeling Notes (Note 9)**")
            for a in report.assumptions:
                st.markdown(f"- {a}")

        if report.references:
            st.markdown("**Authoritative References**")
            for r in report.references:
                st.markdown(f"- {r}")

    md_text = format_report_markdown(report)
    st.download_button(
        label="Download Calculation Report (.md)",
        data=md_text,
        file_name=filename,
        mime="text/markdown",
        key=f"{key_prefix}_dl",
    )


def render_plot(fig: plt.Figure) -> None:
    """Display a Matplotlib figure and close it safely."""
    st.pyplot(fig, width="stretch")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("AFE05 — Project 1")
    st.markdown("**Shallow Foundation Bearing Capacity & Settlement**")
    st.info(
        "**Active Scope (ID Digit 7 + Bonuses):**\n"
        "- General BC: Terzaghi, Meyerhof, Hansen, Das Sec. 3.6 + 3 GWT Cases\n"
        "- Slope BC: Meyerhof (1957) & Graham et al. (1988)\n"
        "- Uplift (+10%): Granular & Cohesive\n"
        "- Elastic Settlement: Mayne & Poulos (ID 7), Schmertmann, Burland & Burbidge (+10%)\n"
        "- Primary Consolidation: Single-Layer Clay\n"
        "- One-Way Eccentricity & Load-Settlement Curve\n"
        "- Full LaTeX Step-by-Step Engine (+20%)"
    )
    st.markdown("**Strict SI Units:** `m`, `mm`, `kN`, `kPa`, `kN/m^3`, `deg`, `yr`")
    st.caption("Reference: Braja M. Das, Principles of Foundation Engineering (SI 7th Ed.)")


st.title("Shallow Foundation Bearing Capacity & Settlement Suite")
st.caption("Classical Analytical & Semi-Empirical Geotechnical Solver • Strict SI Units • Zero Hardcoded Inputs")

tabs = st.tabs([
    "A: General Bearing Capacity",
    "B.1: Slope BC (ID 7)",
    "B.2: Uplift (+10%)",
    "C: Elastic Settlement",
    "D: Consolidation",
    "E: Eccentricity",
    "F: Load-Settlement Curve",
    "User Guide & Notes",
])


# ===========================================================================
# TAB 1: MODULE A — GENERAL BEARING CAPACITY
# ===========================================================================
with tabs[0]:
    st.subheader("Module A: General Bearing Capacity (Terzaghi, Meyerhof, Hansen, Das General)")

    PRESETS_A = {
        "Das Example 3.1 (Terzaghi Square)": dict(
            method="Terzaghi (1943)", shape="square", B=2.0, L=2.0, Df=1.5,
            gamma=16.5, gamma_sat=18.5, gwt_enabled=False, gwt=5.0,
            c=20.0, phi=25.0, fs=3.0, beta=0.0, shear="general",
        ),
        "Das Example 3.2 (Das General Square)": dict(
            method="Das General (Sec. 3.6)", shape="square", B=2.0, L=2.0, Df=1.5,
            gamma=16.5, gamma_sat=18.5, gwt_enabled=False, gwt=5.0,
            c=20.0, phi=25.0, fs=3.0, beta=0.0, shear="general",
        ),
        "Das Example 3.3 GWT Case I (SI Corrected)": dict(
            method="Das General (Sec. 3.6)", shape="square", B=1.359, L=1.359, Df=1.22,
            gamma=16.5, gamma_sat=18.55, gwt_enabled=True, gwt=0.61,
            c=0.0, phi=34.0, fs=3.0, beta=0.0, shear="general",
        ),
        "Undrained Clay + Inclined Load (Hansen)": dict(
            method="Hansen (1970)", shape="rectangular", B=2.0, L=3.5, Df=1.2,
            gamma=18.0, gamma_sat=19.2, gwt_enabled=True, gwt=2.0,
            c=65.0, phi=0.0, fs=3.0, beta=12.0, shear="general",
        ),
    }

    def apply_preset_a() -> None:
        sel = st.session_state["a_preset"]
        if sel in PRESETS_A:
            p = PRESETS_A[sel]
            st.session_state["a_method"] = p["method"]
            st.session_state["a_shape"] = p["shape"]
            st.session_state["a_B"] = p["B"]
            st.session_state["a_L"] = p["L"]
            st.session_state["a_Df"] = p["Df"]
            st.session_state["a_gamma"] = p["gamma"]
            st.session_state["a_gamma_sat"] = p["gamma_sat"]
            st.session_state["a_gwt_on"] = p["gwt_enabled"]
            st.session_state["a_gwt"] = p["gwt"]
            st.session_state["a_c"] = p["c"]
            st.session_state["a_phi"] = p["phi"]
            st.session_state["a_fs"] = p["fs"]
            st.session_state["a_beta"] = p["beta"]
            st.session_state["a_shear"] = p["shear"]

    if "a_method" not in st.session_state:
        st.session_state["a_preset"] = "Das Example 3.1 (Terzaghi Square)"
        apply_preset_a()
    st.selectbox(
        "Load Textbook Benchmark Preset (or edit freely below)",
        ["Custom"] + list(PRESETS_A.keys()),
        key="a_preset",
        on_change=apply_preset_a,
    )

    method_map_a = {
        "Terzaghi (1943)": BearingCapacityMethod.TERZAGHI,
        "Meyerhof (1963)": BearingCapacityMethod.MEYERHOF,
        "Hansen (1970)": BearingCapacityMethod.HANSEN,
        "Das General (Sec. 3.6)": BearingCapacityMethod.DAS_GENERAL,
    }

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        a_method_lbl = st.selectbox("Theory / Method", list(method_map_a.keys()), key="a_method")
        a_shape_lbl = st.selectbox("Foundation Shape", ["strip", "rectangular", "square", "circular"], key="a_shape")
        a_shear_lbl = st.selectbox("Shear Mode", ["general", "local"], key="a_shear")
    with c2:
        a_B = st.number_input("Width / Diameter B (m)", min_value=0.1, step=0.1, format="%.3f", key="a_B")
        a_L = st.number_input(
            "Length L (m)", min_value=0.1, step=0.1, format="%.3f", key="a_L",
            disabled=(a_shape_lbl != "rectangular"),
        )
        a_Df = st.number_input("Embedment Depth Df (m)", min_value=0.0, step=0.1, format="%.3f", key="a_Df")
    with c3:
        a_c = st.number_input("Cohesion c' or cu (kPa)", min_value=0.0, step=1.0, format="%.2f", key="a_c")
        a_phi = st.number_input("Friction Angle phi' (deg)", min_value=0.0, max_value=50.0, step=0.5, format="%.2f", key="a_phi")
        a_beta = st.number_input("Load Inclination beta (deg)", min_value=0.0, max_value=85.0, step=1.0, format="%.2f", key="a_beta")
    with c4:
        a_gamma = st.number_input("Moist Unit Weight gamma (kN/m^3)", min_value=1.0, step=0.2, format="%.2f", key="a_gamma")
        a_gwt_on = st.checkbox("Shallow Groundwater Table?", key="a_gwt_on")
        a_gwt = st.number_input("GWT Depth z_w below GS (m)", min_value=0.0, step=0.1, format="%.3f", key="a_gwt", disabled=not a_gwt_on)
        a_gamma_sat = st.number_input("Saturated gamma_sat (kN/m^3)", min_value=10.0, step=0.2, format="%.2f", key="a_gamma_sat", disabled=not a_gwt_on)
        a_fs = st.number_input("Factor of Safety FS", min_value=1.0, step=0.25, format="%.2f", key="a_fs")

    try:
        shape_a = FoundationShape(a_shape_lbl)
        inp_a = BearingCapacityInput(
            method=method_map_a[a_method_lbl],
            shape=shape_a,
            width_B=float(a_B),
            length_L=float(a_L) if shape_a == FoundationShape.RECTANGULAR else None,
            depth_Df=float(a_Df),
            gamma=float(a_gamma),
            gamma_sat=float(a_gamma_sat) if a_gwt_on else None,
            cohesion_c=float(a_c),
            phi_deg=float(a_phi),
            factor_of_safety=float(a_fs),
            load_inclination_beta_deg=float(a_beta),
            gwt_depth_m=float(a_gwt) if a_gwt_on else None,
            shear_mode=ShearMode(a_shear_lbl),
        )
        res_a = compute_general_bearing_capacity(inp_a)
        unit_a = "kN/m" if res_a.is_per_unit_length else "kN"

        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Gross Ultimate q_u", f"{res_a.q_u:.2f} kPa")
        m2.metric("Gross Allowable q_all", f"{res_a.q_all:.2f} kPa")
        m3.metric("Ultimate Load Q_u", f"{res_a.Q_u:.1f} {unit_a}")
        m4.metric("Allowable Load Q_all", f"{res_a.Q_all:.1f} {unit_a}")
        m5.metric("Net Allowable q_all(net)", f"{res_a.q_all_net:.2f} kPa")
        st.caption(f"**Groundwater Regime:** {res_a.gwt_case.value} | Factors: Nc={res_a.Nc:.2f}, Nq={res_a.Nq:.2f}, Ngamma={res_a.Ngamma:.2f}")

        render_plot(plot_general_bc_comparison(inp_a, res_a))
        render_report_panel(res_a.report, "Module_A_Bearing_Capacity.md", "tab_a")
    except Exception as exc:
        st.error(f"Input / Calculation Error: {exc}")


# ===========================================================================
# TAB 2: MODULE B.1 — SLOPE BEARING CAPACITY (DIGIT 7)
# ===========================================================================
with tabs[1]:
    st.subheader("Module B.1: Shallow Foundation on Top of a Soil Slope (ID Digit 7 — Das Sec. 4.6)")

    PRESETS_B1 = {
        "Das Example 4.7 (Cohesive Slope — Meyerhof 1957)": dict(
            method="Meyerhof (1957)", soil="Cohesive Clay (phi=0)", B=1.2, Df=1.2, b=0.8,
            H=6.2, beta=30.0, gamma=17.5, c=50.0, phi=0.0, fs=4.0,
        ),
        "Das Example 4.8 (Granular Slope — Meyerhof 1957)": dict(
            method="Meyerhof (1957)", soil="Granular Sand (c'=0)", B=1.5, Df=1.5, b=1.5,
            H=6.0, beta=30.0, gamma=16.8, c=0.0, phi=40.0, fs=3.0,
        ),
        "Das Example 4.9 (Granular Slope — Graham et al. 1988)": dict(
            method="Graham, Andrews & Shields (1988)", soil="Granular Sand (c'=0)", B=1.5, Df=1.5, b=1.5,
            H=6.0, beta=30.0, gamma=16.8, c=0.0, phi=40.0, fs=3.0,
        ),
    }

    def apply_preset_b1() -> None:
        sel = st.session_state["b1_preset"]
        if sel in PRESETS_B1:
            p = PRESETS_B1[sel]
            st.session_state["b1_method"] = p["method"]
            st.session_state["b1_soil"] = p["soil"]
            st.session_state["b1_B"] = p["B"]
            st.session_state["b1_Df"] = p["Df"]
            st.session_state["b1_b"] = p["b"]
            st.session_state["b1_H"] = p["H"]
            st.session_state["b1_beta"] = p["beta"]
            st.session_state["b1_gamma"] = p["gamma"]
            st.session_state["b1_c"] = p["c"]
            st.session_state["b1_phi"] = p["phi"]
            st.session_state["b1_fs"] = p["fs"]

    if "b1_method" not in st.session_state:
        st.session_state["b1_preset"] = "Das Example 4.7 (Cohesive Slope — Meyerhof 1957)"
        apply_preset_b1()
    st.selectbox(
        "Load Textbook Benchmark Preset",
        ["Custom"] + list(PRESETS_B1.keys()),
        key="b1_preset",
        on_change=apply_preset_b1,
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        b1_method_lbl = st.selectbox("Slope Method", ["Meyerhof (1957)", "Graham, Andrews & Shields (1988)"], key="b1_method")
        b1_soil = st.selectbox("Slope Soil Type (Note 11 Isolation)", ["Cohesive Clay (phi=0)", "Granular Sand (c'=0)"], key="b1_soil")
        b1_B = st.number_input("Continuous Width B (m)", min_value=0.1, step=0.1, format="%.3f", key="b1_B")
        b1_Df = st.number_input("Embedment Depth Df (m)", min_value=0.0, step=0.1, format="%.3f", key="b1_Df")
    with c2:
        b1_b = st.number_input("Setback Distance b (m)", min_value=0.0, step=0.1, format="%.3f", key="b1_b")
        b1_H = st.number_input("Slope Height H (m)", min_value=0.1, step=0.2, format="%.3f", key="b1_H")
        b1_beta = st.number_input("Slope Angle beta (deg)", min_value=0.0, max_value=90.0, step=1.0, format="%.2f", key="b1_beta")
        b1_gamma = st.number_input("Soil Unit Weight gamma (kN/m^3)", min_value=1.0, step=0.2, format="%.2f", key="b1_gamma")
    with c3:
        is_coh_b1 = b1_soil.startswith("Cohesive")
        b1_c = st.number_input("Undrained Cohesion c (kPa)", min_value=0.0, step=1.0, format="%.2f", key="b1_c", disabled=not is_coh_b1)
        b1_phi = st.number_input("Friction Angle phi' (deg)", min_value=0.0, max_value=45.0, step=0.5, format="%.2f", key="b1_phi", disabled=is_coh_b1)
        b1_fs = st.number_input("Factor of Safety FS", min_value=1.0, step=0.25, format="%.2f", key="b1_fs")

    try:
        inp_b1 = SlopeBearingInput(
            method=SlopeMethod.MEYERHOF_1957 if b1_method_lbl == "Meyerhof (1957)" else SlopeMethod.GRAHAM_1988,
            width_B=float(b1_B),
            depth_Df=float(b1_Df),
            setback_b=float(b1_b),
            slope_height_H=float(b1_H),
            slope_angle_beta_deg=float(b1_beta),
            gamma=float(b1_gamma),
            cohesion_c=float(b1_c) if is_coh_b1 else 0.0,
            phi_deg=0.0 if is_coh_b1 else float(b1_phi),
            factor_of_safety=float(b1_fs),
        )
        res_b1 = compute_slope_bearing_capacity(inp_b1)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric(f"Factor {res_b1.factor_name}", f"{res_b1.factor_value:.3f}")
        m2.metric("Ultimate q_u", f"{res_b1.q_u:.2f} kPa")
        m3.metric("Allowable q_all", f"{res_b1.q_all:.2f} kPa")
        m4.metric("Allowable Load Q_all", f"{res_b1.Q_all_per_m:.2f} kN/m")
        render_plot(plot_slope_sensitivity(inp_b1, res_b1))
        render_report_panel(res_b1.report, "Module_B1_Slope_Bearing_Capacity.md", "tab_b1")
    except Exception as exc:
        st.error(f"Input / Calculation Error: {exc}")


# ===========================================================================
# TAB 3: MODULE B.2 — UPLIFT CAPACITY (BONUS +10%)
# ===========================================================================
with tabs[2]:
    st.subheader("Module B.2: Uplift Capacity of Shallow Foundations (Bonus +10% — Das Sec. 4.10)")

    PRESETS_B2 = {
        "Das Example 4.12 (Circular in Sand)": dict(
            soil="granular", shape="circular", B=1.5, L=1.5, Df=1.5,
            gamma=17.4, phi=35.0, cu=0.0, curve="average", fs=3.0,
        ),
        "Das Example 4.13 (Rectangular in Saturated Clay)": dict(
            soil="cohesive", shape="rectangular", B=1.5, L=3.0, Df=1.8,
            gamma=18.9, phi=0.0, cu=52.0, curve="average", fs=3.0,
        ),
    }

    def apply_preset_b2() -> None:
        sel = st.session_state["b2_preset"]
        if sel in PRESETS_B2:
            p = PRESETS_B2[sel]
            st.session_state["b2_soil"] = p["soil"]
            st.session_state["b2_shape"] = p["shape"]
            st.session_state["b2_B"] = p["B"]
            st.session_state["b2_L"] = p["L"]
            st.session_state["b2_Df"] = p["Df"]
            st.session_state["b2_gamma"] = p["gamma"]
            st.session_state["b2_phi"] = p["phi"]
            st.session_state["b2_cu"] = p["cu"]
            st.session_state["b2_curve"] = p["curve"]
            st.session_state["b2_fs"] = p["fs"]

    if "b2_soil" not in st.session_state:
        st.session_state["b2_preset"] = "Das Example 4.12 (Circular in Sand)"
        apply_preset_b2()
    st.selectbox(
        "Load Textbook Benchmark Preset",
        ["Custom"] + list(PRESETS_B2.keys()),
        key="b2_preset",
        on_change=apply_preset_b2,
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        b2_soil = st.selectbox("Soil Type", ["granular", "cohesive"], key="b2_soil")
        b2_shape = st.selectbox("Foundation Shape", ["circular", "square", "rectangular"], key="b2_shape")
        b2_B = st.number_input("Width / Diameter B (m)", min_value=0.1, step=0.1, format="%.3f", key="b2_B")
        b2_L = st.number_input("Length L (m)", min_value=0.1, step=0.1, format="%.3f", key="b2_L", disabled=(b2_shape != "rectangular"))
    with c2:
        b2_Df = st.number_input("Embedment Depth Df (m)", min_value=0.05, step=0.1, format="%.3f", key="b2_Df")
        b2_gamma = st.number_input("Soil Unit Weight gamma (kN/m^3)", min_value=1.0, step=0.2, format="%.2f", key="b2_gamma")
        b2_fs = st.number_input("Factor of Safety FS", min_value=1.0, step=0.25, format="%.2f", key="b2_fs")
    with c3:
        b2_phi = st.number_input("Friction Angle phi' (deg)", min_value=15.0, max_value=45.0, step=0.5, format="%.2f", key="b2_phi", disabled=(b2_soil != "granular"))
        b2_cu = st.number_input("Undrained Cohesion cu (kPa)", min_value=0.0, step=1.0, format="%.2f", key="b2_cu", disabled=(b2_soil != "cohesive"))
        b2_curve = st.selectbox("Fig. 4.29 Cohesive Curve", ["average", "lower", "upper"], key="b2_curve", disabled=(b2_soil != "cohesive"))

    try:
        sh_b2 = FoundationShape(b2_shape)
        inp_b2 = UpliftInput(
            soil_type=UpliftSoilType(b2_soil),
            shape=sh_b2,
            width_B=float(b2_B),
            length_L=float(b2_L) if sh_b2 == FoundationShape.RECTANGULAR else None,
            depth_Df=float(b2_Df),
            gamma=float(b2_gamma),
            phi_deg=float(b2_phi),
            cohesion_cu=float(b2_cu),
            factor_of_safety=float(b2_fs),
            cohesive_curve=b2_curve,
        )
        res_b2 = compute_uplift_capacity(inp_b2)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Ultimate Uplift Q_u", f"{res_b2.Q_u:.2f} kN")
        m2.metric("Allowable Uplift Q_all", f"{res_b2.Q_all:.2f} kN")
        m3.metric("Breakout Factor", f"{res_b2.breakout_factor:.3f}")
        m4.metric("Embedment Regime", f"{'Deep' if res_b2.is_deep else 'Shallow'} (cr={res_b2.df_over_b_cr:.2f})")
        render_plot(plot_uplift_curve(inp_b2, res_b2))
        render_report_panel(res_b2.report, "Module_B2_Uplift_Capacity.md", "tab_b2")
    except Exception as exc:
        st.error(f"Input / Calculation Error: {exc}")


# ===========================================================================
# TAB 4: MODULE C — ELASTIC SETTLEMENT
# ===========================================================================
with tabs[3]:
    st.subheader("Module C: Elastic Settlement Analysis")
    c_method = st.radio(
        "Select Elastic Settlement Method",
        [
            "Mayne & Poulos (1999) — ID Digit 7",
            "Schmertmann et al. (1978) — Mandatory",
            "Burland & Burbidge (1985) — Bonus +10%",
        ],
        horizontal=True,
    )

    if c_method.startswith("Mayne"):
        PRESETS_MP = {
            "Das Example 5.6 (Rectangular on Silty Clay)": dict(
                shape="rectangular", B=1.52, L=3.05, Df=1.52, t=0.305,
                qo=239.6, Ef=15.87e6, Eo=9660.0, k=565.6, mu=0.3, H=3.66,
            ),
        }

        def apply_preset_mp() -> None:
            sel = st.session_state["mp_preset"]
            if sel in PRESETS_MP:
                p = PRESETS_MP[sel]
                st.session_state["mp_shape"] = p["shape"]
                st.session_state["mp_B"] = p["B"]
                st.session_state["mp_L"] = p["L"]
                st.session_state["mp_Df"] = p["Df"]
                st.session_state["mp_t"] = p["t"]
                st.session_state["mp_qo"] = p["qo"]
                st.session_state["mp_Ef"] = p["Ef"]
                st.session_state["mp_Eo"] = p["Eo"]
                st.session_state["mp_k"] = p["k"]
                st.session_state["mp_mu"] = p["mu"]
                st.session_state["mp_H"] = p["H"]

        if "mp_shape" not in st.session_state:
            st.session_state["mp_preset"] = "Das Example 5.6 (Rectangular on Silty Clay)"
            apply_preset_mp()
        st.selectbox("Preset", ["Custom"] + list(PRESETS_MP.keys()), key="mp_preset", on_change=apply_preset_mp)

        c1, c2, c3 = st.columns(3)
        with c1:
            mp_shape = st.selectbox("Shape", ["rectangular", "square", "circular"], key="mp_shape")
            mp_B = st.number_input("Width / Diameter B (m)", min_value=0.1, step=0.1, format="%.3f", key="mp_B")
            mp_L = st.number_input("Length L (m)", min_value=0.1, step=0.1, format="%.3f", key="mp_L", disabled=(mp_shape != "rectangular"))
            mp_Df = st.number_input("Embedment Depth Df (m)", min_value=0.0, step=0.1, format="%.3f", key="mp_Df")
        with c2:
            mp_t = st.number_input("Footing Thickness t (m)", min_value=0.05, step=0.05, format="%.3f", key="mp_t")
            mp_qo = st.number_input("Applied Pressure q_o (kPa)", min_value=0.0, step=10.0, format="%.2f", key="mp_qo")
            mp_Ef = st.number_input("Footing Modulus Ef (kPa)", min_value=1e4, step=1e6, format="%.0f", key="mp_Ef")
            mp_H = st.number_input("Compressible Thickness H (m)", min_value=0.1, step=0.2, format="%.3f", key="mp_H")
        with c3:
            mp_Eo = st.number_input("Surface Soil Modulus Eo (kPa)", min_value=10.0, step=500.0, format="%.1f", key="mp_Eo")
            mp_k = st.number_input("Modulus Gradient k (kPa/m)", min_value=1.0, step=50.0, format="%.1f", key="mp_k")
            mp_mu = st.number_input("Poisson's Ratio mu_s", min_value=0.0, max_value=0.5, step=0.05, format="%.2f", key="mp_mu")

        try:
            sh_mp = FoundationShape(mp_shape)
            inp_mp = MaynePoulosInput(
                shape=sh_mp,
                width_B=float(mp_B),
                length_L=float(mp_L) if sh_mp == FoundationShape.RECTANGULAR else None,
                depth_Df=float(mp_Df),
                thickness_t=float(mp_t),
                applied_pressure_qo=float(mp_qo),
                footing_modulus_Ef=float(mp_Ef),
                soil_modulus_Eo=float(mp_Eo),
                modulus_gradient_k=float(mp_k),
                poisson_ratio_mu=float(mp_mu),
                compressible_thickness_H=float(mp_H),
            )
            res_mp = compute_mayne_poulos_settlement(inp_mp)
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Elastic Settlement S_e", f"{res_mp.settlement_mm:.2f} mm")
            m2.metric("Equiv. Diameter Be", f"{res_mp.Be:.3f} m")
            m3.metric("Factor I_G", f"{res_mp.IG:.4f}")
            m4.metric("Rigidity I_F", f"{res_mp.IF:.4f}")
            m5.metric("Embedment I_E", f"{res_mp.IE:.4f}")
            render_plot(plot_mayne_poulos(inp_mp, res_mp))
            render_report_panel(res_mp.report, "Module_C1_Mayne_Poulos.md", "tab_mp")
        except Exception as exc:
            st.error(f"Input / Calculation Error: {exc}")

    elif c_method.startswith("Schmertmann"):
        DEFAULT_LAYERS = pd.DataFrame([
            {"z_top (m)": 0.0, "z_bottom (m)": 0.5, "qc (kPa)": 2250.0, "Es (kPa)": 0.0},
            {"z_top (m)": 0.5, "z_bottom (m)": 2.5, "qc (kPa)": 3430.0, "Es (kPa)": 0.0},
            {"z_top (m)": 2.5, "z_bottom (m)": 5.0, "qc (kPa)": 2950.0, "Es (kPa)": 0.0},
        ])
        if "sch_shape" not in st.session_state:
            st.session_state["sch_shape"] = "rectangular"
            st.session_state["sch_B"] = 2.0
            st.session_state["sch_L"] = 4.0
            st.session_state["sch_Df"] = 1.2
            st.session_state["sch_gamma"] = 17.5
            st.session_state["sch_qbar"] = 145.0
            st.session_state["sch_time"] = 10.0
            st.session_state["sch_mode"] = "Use qc (kPa) -> Eq. (5.56)"
            st.session_state["sch_gwt_on"] = False
            st.session_state["sch_gwt"] = 5.0
            st.session_state["sch_gamma_sat"] = 19.5

        if st.button("Reset to Das Example 5.7 Preset"):
            st.session_state["sch_shape"] = "rectangular"
            st.session_state["sch_B"] = 2.0
            st.session_state["sch_L"] = 4.0
            st.session_state["sch_Df"] = 1.2
            st.session_state["sch_gamma"] = 17.5
            st.session_state["sch_qbar"] = 145.0
            st.session_state["sch_time"] = 10.0
            st.session_state["sch_mode"] = "Use qc (kPa) -> Eq. (5.56)"
            st.session_state["sch_gwt_on"] = False

        c1, c2, c3 = st.columns(3)
        with c1:
            sch_shape = st.selectbox("Shape", ["rectangular", "square", "circular", "strip"], key="sch_shape")
            sch_B = st.number_input("Width / Diameter B (m)", min_value=0.1, step=0.1, format="%.3f", key="sch_B")
            sch_L = st.number_input("Length L (m)", min_value=0.1, step=0.1, format="%.3f", key="sch_L", disabled=(sch_shape != "rectangular"))
        with c2:
            sch_Df = st.number_input("Depth Df (m)", min_value=0.0, step=0.1, format="%.3f", key="sch_Df")
            sch_gamma = st.number_input("Unit Weight gamma (kN/m^3)", min_value=1.0, step=0.2, format="%.2f", key="sch_gamma")
            sch_qbar = st.number_input("Applied Pressure q_bar (kPa)", min_value=0.0, step=5.0, format="%.2f", key="sch_qbar")
        with c3:
            sch_time = st.number_input("Creep Time t (years)", min_value=0.1, step=1.0, format="%.2f", key="sch_time")
            sch_mode = st.selectbox("Layer Input Mode", ["Use qc (kPa) -> Eq. (5.56)", "Use Direct Es (kPa)"], key="sch_mode")
            sch_gwt_on = st.checkbox("Include GWT?", key="sch_gwt_on")
            if sch_gwt_on:
                sch_gwt = st.number_input("GWT Depth below GS (m)", min_value=0.0, step=0.2, key="sch_gwt")
                sch_gsat = st.number_input("Saturated gamma_sat (kN/m^3)", min_value=10.0, step=0.2, key="sch_gamma_sat")
            else:
                sch_gwt, sch_gsat = None, None

        st.markdown("**Soil Layer Profile Below Foundation Base ($z = 0$ at Base)**")
        edited_df = st.data_editor(DEFAULT_LAYERS, num_rows="dynamic", width="stretch", key="sch_layers_editor")

        try:
            layers_list: list[SchmertmannLayer] = []
            use_qc = sch_mode.startswith("Use qc")
            for _, row in edited_df.iterrows():
                zt = float(row["z_top (m)"])
                zb = float(row["z_bottom (m)"])
                if zb <= zt:
                    continue
                if use_qc:
                    layers_list.append(SchmertmannLayer(zt, zb, qc_kpa=float(row["qc (kPa)"])))
                else:
                    layers_list.append(SchmertmannLayer(zt, zb, Es_kpa=float(row["Es (kPa)"])))

            sh_sch = FoundationShape(sch_shape)
            inp_sch = SchmertmannInput(
                shape=sh_sch,
                width_B=float(sch_B),
                length_L=float(sch_L) if sh_sch == FoundationShape.RECTANGULAR else None,
                depth_Df=float(sch_Df),
                gamma=float(sch_gamma),
                applied_pressure_qbar=float(sch_qbar),
                layers=layers_list,
                creep_time_years=float(sch_time),
                gamma_sat=float(sch_gsat) if sch_gwt_on else None,
                gwt_depth_m=float(sch_gwt) if sch_gwt_on else None,
            )
            res_sch = compute_schmertmann_settlement(inp_sch)
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Elastic Settlement S_e", f"{res_sch.settlement_mm:.2f} mm")
            m2.metric("Peak Depth z1", f"{res_sch.z1:.3f} m")
            m3.metric("Influence Depth z2", f"{res_sch.z2:.3f} m")
            m4.metric("Peak Factor Iz(m)", f"{res_sch.Iz_peak:.4f}")
            m5.metric("(C1, C2)", f"({res_sch.C1:.3f}, {res_sch.C2:.3f})")

            st.dataframe(
                pd.DataFrame([
                    {
                        "Sub-layer": r.layer_index,
                        "z_top (m)": round(r.z_top, 3),
                        "z_bot (m)": round(r.z_bottom, 3),
                        "dz (m)": round(r.delta_z, 3),
                        "Es (kPa)": round(r.Es_kpa, 1),
                        "Iz_mid": round(r.Iz_mid, 4),
                        "Iz/Es * dz": f"{r.Iz_over_Es_dz:.3e}",
                    }
                    for r in res_sch.table_rows
                ]),
                hide_index=True,
                width="stretch",
            )
            render_plot(plot_schmertmann(inp_sch, res_sch))
            render_report_panel(res_sch.report, "Module_C2_Schmertmann.md", "tab_sch")
        except Exception as exc:
            st.error(f"Input / Calculation Error: {exc}")

    else:
        PRESETS_BB = {
            "Das Example 5.8 (Square on NC Sand)": dict(
                shape="square", B=1.75, L=1.75, Df=1.0, qnet=120.0, n60=10.0,
                state="normally_consolidated", sigma_c=100.0, trend="increasing",
                has_H=False, H=5.0, gravel=False, fine_gwt=False,
            ),
        }

        def apply_preset_bb() -> None:
            sel = st.session_state["bb_preset"]
            if sel in PRESETS_BB:
                p = PRESETS_BB[sel]
                st.session_state["bb_shape"] = p["shape"]
                st.session_state["bb_B"] = p["B"]
                st.session_state["bb_L"] = p["L"]
                st.session_state["bb_Df"] = p["Df"]
                st.session_state["bb_qnet"] = p["qnet"]
                st.session_state["bb_n60"] = p["n60"]
                st.session_state["bb_state"] = p["state"]
                st.session_state["bb_sc"] = p["sigma_c"]
                st.session_state["bb_trend"] = p["trend"]
                st.session_state["bb_has_H"] = p["has_H"]
                st.session_state["bb_H"] = p["H"]
                st.session_state["bb_gravel"] = p["gravel"]
                st.session_state["bb_fine"] = p["fine_gwt"]

        if "bb_shape" not in st.session_state:
            st.session_state["bb_preset"] = "Das Example 5.8 (Square on NC Sand)"
            apply_preset_bb()
        st.selectbox("Preset", ["Custom"] + list(PRESETS_BB.keys()), key="bb_preset", on_change=apply_preset_bb)

        c1, c2, c3 = st.columns(3)
        with c1:
            bb_shape = st.selectbox("Shape", ["square", "rectangular", "circular", "strip"], key="bb_shape")
            bb_B = st.number_input("Width B (m)", min_value=0.1, step=0.1, format="%.3f", key="bb_B")
            bb_L = st.number_input("Length L (m)", min_value=0.1, step=0.1, format="%.3f", key="bb_L", disabled=(bb_shape != "rectangular"))
            bb_Df = st.number_input("Embedment Depth Df (m)", min_value=0.0, step=0.1, format="%.3f", key="bb_Df")
        with c2:
            bb_qnet = st.number_input("Net Pressure q_net (kPa)", min_value=0.0, step=5.0, format="%.2f", key="bb_qnet")
            bb_n60 = st.number_input("Average Field N60", min_value=1.0, step=1.0, format="%.1f", key="bb_n60")
            bb_state = st.selectbox("Sand Stress History", ["normally_consolidated", "overconsolidated"], key="bb_state")
            bb_sc = st.number_input("Preconsolidation sigma'_c (kPa)", min_value=1.0, step=10.0, format="%.2f", key="bb_sc", disabled=(bb_state != "overconsolidated"))
        with c3:
            bb_trend = st.selectbox("N60 Variation with Depth", ["increasing", "constant", "decreasing"], key="bb_trend")
            bb_has_H = st.checkbox("Finite Compressible Layer Thickness H?", key="bb_has_H")
            bb_H = st.number_input("Layer Thickness H (m)", min_value=0.1, step=0.2, format="%.2f", key="bb_H", disabled=not bb_has_H)
            bb_gravel = st.checkbox("Gravel / Sandy Gravel (Eq. 5.63)", key="bb_gravel")
            bb_fine = st.checkbox("Fine / Silty Sand Below GWT (Eq. 5.64)", key="bb_fine")

        try:
            sh_bb = FoundationShape(bb_shape)
            inp_bb = BurlandBurbidgeInput(
                shape=sh_bb,
                width_B=float(bb_B),
                length_L=float(bb_L) if sh_bb == FoundationShape.RECTANGULAR else None,
                depth_Df=float(bb_Df),
                net_pressure_qnet=float(bb_qnet),
                N60_avg=float(bb_n60),
                sand_state=BurlandSandState(bb_state),
                preconsolidation_sigma_c=float(bb_sc) if bb_state == "overconsolidated" else None,
                N60_trend=BurlandN60Trend(bb_trend),
                compressible_thickness_H=float(bb_H) if bb_has_H else None,
                is_gravelly=bb_gravel,
                is_fine_silty_below_gwt=bb_fine,
            )
            res_bb = compute_burland_burbidge_settlement(inp_bb)
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Elastic Settlement S_e", f"{res_bb.settlement_mm:.2f} mm")
            m2.metric("Influence Depth z'", f"{res_bb.z_prime:.3f} m")
            m3.metric("Adjusted N60(a)", f"{res_bb.N60_adjusted:.2f}")
            m4.metric("(alpha1, alpha2, alpha3)", f"({res_bb.alpha1:.3f}, {res_bb.alpha2:.4f}, {res_bb.alpha3:.3f})")
            render_plot(plot_burland_burbidge(inp_bb, res_bb))
            render_report_panel(res_bb.report, "Module_C3_Burland_Burbidge.md", "tab_bb")
        except Exception as exc:
            st.error(f"Input / Calculation Error: {exc}")


# ===========================================================================
# TAB 5: MODULE D — PRIMARY CONSOLIDATION (SINGLE-LAYER CLAY)
# ===========================================================================
with tabs[4]:
    st.subheader("Module D: Single-Layer Primary Consolidation Settlement (Das Sec. 1.14 & 5.15)")

    if "d_Hc" not in st.session_state:
        st.session_state["d_Hc"] = 2.8
        st.session_state["d_e0"] = 0.92
        st.session_state["d_s0"] = 140.0
        st.session_state["d_is_oc"] = False
        st.session_state["d_sc"] = 200.0
        st.session_state["d_cc_mode"] = "From Lab (e, sigma') Points"
        st.session_state["d_cc"] = 0.333
        st.session_state["d_cs"] = 0.067
        st.session_state["d_e1"] = 0.92
        st.session_state["d_s1"] = 140.0
        st.session_state["d_e2"] = 0.86
        st.session_state["d_s2"] = 212.0
        st.session_state["d_ds_mode"] = "Direct delta_sigma'_av"
        st.session_state["d_ds_av"] = 72.0

    if st.button("Load Das Example 1.9 Preset"):
        st.session_state["d_Hc"] = 2.8
        st.session_state["d_e0"] = 0.92
        st.session_state["d_s0"] = 140.0
        st.session_state["d_is_oc"] = False
        st.session_state["d_cc_mode"] = "From Lab (e, sigma') Points"
        st.session_state["d_e1"] = 0.92
        st.session_state["d_s1"] = 140.0
        st.session_state["d_e2"] = 0.86
        st.session_state["d_s2"] = 212.0
        st.session_state["d_ds_mode"] = "Direct delta_sigma'_av"
        st.session_state["d_ds_av"] = 72.0

    c1, c2, c3 = st.columns(3)
    with c1:
        d_Hc = st.number_input("Clay Thickness Hc (m)", min_value=0.05, step=0.1, format="%.3f", key="d_Hc")
        d_e0 = st.number_input("Initial Void Ratio e_o", min_value=0.1, step=0.02, format="%.3f", key="d_e0")
        d_s0 = st.number_input("Initial Effective Stress sigma'_0 (kPa)", min_value=1.0, step=5.0, format="%.2f", key="d_s0")
        d_is_oc = st.checkbox("Overconsolidated Clay (specify sigma'_c)?", key="d_is_oc")
        d_sc = st.number_input("Preconsolidation Pressure sigma'_c (kPa)", min_value=1.0, step=5.0, format="%.2f", key="d_sc", disabled=not d_is_oc)
    with c2:
        d_cc_mode = st.selectbox("Compression Index Input", ["Direct Cc", "From Lab (e, sigma') Points"], key="d_cc_mode")
        if d_cc_mode == "Direct Cc":
            d_cc = st.number_input("Compression Index Cc", min_value=0.005, step=0.01, format="%.4f", key="d_cc")
        else:
            d_e1 = st.number_input("Lab e1", min_value=0.1, step=0.01, format="%.3f", key="d_e1")
            d_s1 = st.number_input("Lab sigma'_1 (kPa)", min_value=1.0, step=5.0, format="%.2f", key="d_s1")
            d_e2 = st.number_input("Lab e2", min_value=0.1, step=0.01, format="%.3f", key="d_e2")
            d_s2 = st.number_input("Lab sigma'_2 (kPa)", min_value=1.0, step=5.0, format="%.2f", key="d_s2")
        d_cs = st.number_input("Swelling Index Cs", min_value=0.001, step=0.005, format="%.4f", key="d_cs", disabled=not d_is_oc)
    with c3:
        d_ds_mode = st.selectbox("Stress Increase Input", ["Direct delta_sigma'_av", "Simpson's Rule (t, m, b)", "2:1 Footing Stress Distribution"], key="d_ds_mode")
        if d_ds_mode == "Direct delta_sigma'_av":
            d_ds_av = st.number_input("Average Stress Increase delta_sigma'_av (kPa)", min_value=0.0, step=5.0, format="%.2f", key="d_ds_av")
        elif d_ds_mode.startswith("Simpson"):
            d_dst = st.number_input("Top delta_sigma'_t (kPa)", min_value=0.0, value=90.0, step=5.0)
            d_dsm = st.number_input("Middle delta_sigma'_m (kPa)", min_value=0.0, value=65.0, step=5.0)
            d_dsb = st.number_input("Bottom delta_sigma'_b (kPa)", min_value=0.0, value=45.0, step=5.0)
        else:
            d_fshape = st.selectbox("Footing Shape", ["square", "rectangular", "circular", "strip"], key="d_fshape")
            d_fB = st.number_input("Footing Width B (m)", min_value=0.1, value=2.0, step=0.2)
            d_fL = st.number_input("Footing Length L (m)", min_value=0.1, value=3.0, step=0.2, disabled=(d_fshape != "rectangular"))
            d_fdq = st.number_input("Net Footing Pressure delta_q (kPa)", min_value=0.0, value=150.0, step=10.0)
            d_fz = st.number_input("Depth from Footing Base to Clay Top (m)", min_value=0.0, value=1.5, step=0.2)

    try:
        kwargs_d: dict = dict(
            clay_thickness_Hc=float(d_Hc),
            initial_void_ratio_e0=float(d_e0),
            initial_effective_stress_sigma0=float(d_s0),
            preconsolidation_stress_sigma_c=float(d_sc) if d_is_oc else None,
            Cs=float(d_cs) if d_is_oc else None,
        )
        if d_cc_mode == "Direct Cc":
            kwargs_d["Cc"] = float(d_cc)
        else:
            kwargs_d.update(lab_e1=float(d_e1), lab_sigma1=float(d_s1), lab_e2=float(d_e2), lab_sigma2=float(d_s2))

        if d_ds_mode == "Direct delta_sigma'_av":
            kwargs_d["delta_sigma_av"] = float(d_ds_av)
        elif d_ds_mode.startswith("Simpson"):
            kwargs_d.update(delta_sigma_top=float(d_dst), delta_sigma_mid=float(d_dsm), delta_sigma_bot=float(d_dsb))
        else:
            sh_d = FoundationShape(d_fshape)
            kwargs_d.update(
                footing_shape=sh_d,
                footing_B=float(d_fB),
                footing_L=float(d_fL) if sh_d == FoundationShape.RECTANGULAR else None,
                net_contact_pressure_dq=float(d_fdq),
                depth_base_to_clay_top=float(d_fz),
            )

        inp_d = ConsolidationInput(**kwargs_d)
        res_d = compute_consolidation_settlement(inp_d)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Consolidation Settlement S_c", f"{res_d.settlement_mm:.2f} mm")
        m2.metric("Void Ratio Change delta_e", f"{res_d.delta_e:.5f}")
        m3.metric("Avg Stress Increase", f"{res_d.delta_sigma_av_used:.2f} kPa")
        m4.metric("OCR", f"{res_d.ocr:.2f}")
        st.caption(f"**Classification:** {res_d.consolidation_case.value}")
        render_plot(plot_consolidation(inp_d, res_d))
        render_report_panel(res_d.report, "Module_D_Consolidation.md", "tab_d")
    except Exception as exc:
        st.error(f"Input / Calculation Error: {exc}")


# ===========================================================================
# TAB 6: MODULE E — ONE-WAY ECCENTRICITY
# ===========================================================================
with tabs[5]:
    st.subheader("Module E: One-Way Eccentricity & Contact Stress (Das Sec. 3.9–3.10)")

    PRESETS_E = {
        "Das Examples 3.5 & 3.7 (Strip on Sand, e=0.2 m)": dict(
            shape="strip", B=2.0, L=4.0, Df=1.5, gamma=16.5, c=0.0, phi=40.0,
            Q=1000.0, mode="Direct Eccentricity e (m)", M=200.0, e=0.2, dir="along_B", fs=3.0,
        ),
        "Lift-off Case (B/6 < e < B/2, Square Footing)": dict(
            shape="square", B=2.4, L=2.4, Df=1.2, gamma=18.0, c=10.0, phi=32.0,
            Q=650.0, mode="Moment M (kN*m)", M=390.0, e=0.6, dir="along_B", fs=3.0,
        ),
    }

    def apply_preset_e() -> None:
        sel = st.session_state["e_preset"]
        if sel in PRESETS_E:
            p = PRESETS_E[sel]
            st.session_state["e_shape"] = p["shape"]
            st.session_state["e_B"] = p["B"]
            st.session_state["e_L"] = p["L"]
            st.session_state["e_Df"] = p["Df"]
            st.session_state["e_gamma"] = p["gamma"]
            st.session_state["e_c"] = p["c"]
            st.session_state["e_phi"] = p["phi"]
            st.session_state["e_Q"] = p["Q"]
            st.session_state["e_mode"] = p["mode"]
            st.session_state["e_M"] = p["M"]
            st.session_state["e_e"] = p["e"]
            st.session_state["e_dir"] = p["dir"]
            st.session_state["e_fs"] = p["fs"]

    if "e_shape" not in st.session_state:
        st.session_state["e_preset"] = "Das Examples 3.5 & 3.7 (Strip on Sand, e=0.2 m)"
        apply_preset_e()
    st.selectbox("Preset", ["Custom"] + list(PRESETS_E.keys()), key="e_preset", on_change=apply_preset_e)

    c1, c2, c3 = st.columns(3)
    with c1:
        e_shape = st.selectbox("Shape", ["strip", "rectangular", "square"], key="e_shape")
        e_B = st.number_input("Width B (m)", min_value=0.1, step=0.1, format="%.3f", key="e_B")
        e_L = st.number_input("Length L (m)", min_value=0.1, step=0.1, format="%.3f", key="e_L", disabled=(e_shape != "rectangular"))
        e_Df = st.number_input("Depth Df (m)", min_value=0.0, step=0.1, format="%.3f", key="e_Df")
    with c2:
        e_Q = st.number_input("Vertical Load Q (kN or kN/m)", min_value=1.0, step=50.0, format="%.2f", key="e_Q")
        e_mode = st.selectbox("Eccentricity Specification", ["Direct Eccentricity e (m)", "Moment M (kN*m)"], key="e_mode")
        e_M = st.number_input("Moment M (kN*m or kN*m/m)", min_value=0.0, step=20.0, format="%.2f", key="e_M", disabled=not e_mode.startswith("Moment"))
        e_e = st.number_input("Eccentricity e (m)", min_value=0.0, step=0.05, format="%.3f", key="e_e", disabled=e_mode.startswith("Moment"))
    with c3:
        e_dir = st.selectbox("Eccentricity Direction", ["along_B", "along_L"], key="e_dir", disabled=(e_shape != "rectangular"))
        e_gamma = st.number_input("Unit Weight gamma (kN/m^3)", min_value=1.0, step=0.2, format="%.2f", key="e_gamma")
        e_c = st.number_input("Cohesion c' (kPa)", min_value=0.0, step=1.0, format="%.2f", key="e_c")
        e_phi = st.number_input("Friction Angle phi' (deg)", min_value=0.0, max_value=50.0, step=0.5, format="%.2f", key="e_phi")
        e_fs = st.number_input("Required FS", min_value=1.0, step=0.25, format="%.2f", key="e_fs")

    try:
        sh_e = FoundationShape(e_shape)
        inp_e = EccentricityInput(
            shape=sh_e,
            width_B=float(e_B),
            length_L=float(e_L) if sh_e == FoundationShape.RECTANGULAR else None,
            depth_Df=float(e_Df),
            gamma=float(e_gamma),
            cohesion_c=float(e_c),
            phi_deg=float(e_phi),
            vertical_load_Q=float(e_Q),
            moment_M=float(e_M) if e_mode.startswith("Moment") else None,
            eccentricity_e=None if e_mode.startswith("Moment") else float(e_e),
            direction=EccentricityDirection(e_dir) if sh_e == FoundationShape.RECTANGULAR else EccentricityDirection.ALONG_B,
            factor_of_safety=float(e_fs),
        )
        res_e = compute_one_way_eccentricity(inp_e)
        unit_ef = "kN/m" if sh_e == FoundationShape.STRIP else "kN"

        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Eccentricity e", f"{res_e.eccentricity_e:.4f} m")
        m2.metric("q_max", f"{res_e.q_max:.2f} kPa" if res_e.q_max is not None else "Unstable")
        m3.metric("q_min", f"{res_e.q_min:.2f} kPa" if res_e.q_min is not None else "Unstable")
        m4.metric("Eff. Area Q_ult", f"{res_e.Q_ult_effective_area:.1f} {unit_ef}" if res_e.Q_ult_effective_area else "N/A")
        m5.metric("Red. Factor Q_u", f"{res_e.Q_ult_reduction_method:.1f} kN/m" if res_e.Q_ult_reduction_method else "N/A (Strip Sand Only)")

        render_plot(plot_eccentricity(inp_e, res_e))
        render_report_panel(res_e.report, "Module_E_Eccentricity.md", "tab_e")
    except Exception as exc:
        st.error(f"Input / Calculation Error: {exc}")


# ===========================================================================
# TAB 7: MODULE F — ULTIMATE LOAD VS. ELASTIC SETTLEMENT CURVE
# ===========================================================================
with tabs[6]:
    st.subheader("Module F: Load / Pressure vs. Elastic Settlement Curve")
    st.caption("Couples Module A Bearing Capacity (q_u, q_all) with Module C Elastic Stiffness (k_0) via Kondner Hyperbolic Mobilization")

    if st.button("Load Coupled Benchmark Preset (Square Footing, Das General + Mayne & Poulos)", key="f_preset_btn"):
        st.session_state["f_bcm"] = "Das General (Sec. 3.6)"
        st.session_state["f_shape"] = "square"
        st.session_state["f_B"] = 2.0
        st.session_state["f_L"] = 3.0
        st.session_state["f_Df"] = 1.2
        st.session_state["f_gamma"] = 17.5
        st.session_state["f_c"] = 15.0
        st.session_state["f_phi"] = 30.0
        st.session_state["f_fs"] = 3.0
        st.session_state["f_rf"] = 0.85
        st.session_state["f_setm"] = "Mayne & Poulos (1999)"
        st.session_state["f_Eo"] = 18000.0
        st.session_state["f_k"] = 1500.0
        st.session_state["f_mu"] = 0.3
        st.session_state["f_H"] = 8.0
        st.session_state["f_t"] = 0.45
        st.session_state["f_Ef"] = 2.5e7

    c1, c2, c3 = st.columns(3)
    with c1:
        f_bc_method = st.selectbox("Bearing Capacity Method", ["Das General (Sec. 3.6)", "Meyerhof (1963)", "Hansen (1970)", "Terzaghi (1943)"], key="f_bcm")
        f_shape = st.selectbox("Foundation Shape", ["square", "rectangular", "circular"], key="f_shape")
        f_B = st.number_input("Width / Diameter B (m)", min_value=0.1, value=2.0, step=0.1, format="%.3f", key="f_B")
        f_L = st.number_input("Length L (m)", min_value=0.1, value=3.0, step=0.1, format="%.3f", key="f_L", disabled=(f_shape != "rectangular"))
        f_Df = st.number_input("Embedment Depth Df (m)", min_value=0.0, value=1.2, step=0.1, format="%.3f", key="f_Df")
    with c2:
        f_gamma = st.number_input("Unit Weight gamma (kN/m^3)", min_value=1.0, value=17.5, step=0.2, format="%.2f", key="f_gamma")
        f_c = st.number_input("Cohesion c' (kPa)", min_value=0.0, value=15.0, step=1.0, format="%.2f", key="f_c")
        f_phi = st.number_input("Friction Angle phi' (deg)", min_value=0.0, max_value=50.0, value=30.0, step=0.5, format="%.2f", key="f_phi")
        f_fs = st.number_input("Factor of Safety FS", min_value=1.0, value=3.0, step=0.25, format="%.2f", key="f_fs")
        f_rf = st.slider("Hyperbolic Failure Ratio R_f", min_value=0.50, max_value=0.98, value=0.85, step=0.05, key="f_rf")
    with c3:
        f_set_method = st.selectbox("Elastic Settlement Anchor Method", ["Mayne & Poulos (1999)", "Schmertmann et al. (1978)", "Burland & Burbidge (1985)"], key="f_setm")
        if f_set_method.startswith("Mayne"):
            f_Eo = st.number_input("Soil Surface Modulus Eo (kPa)", min_value=100.0, value=18000.0, step=1000.0, key="f_Eo")
            f_k = st.number_input("Modulus Gradient k (kPa/m)", min_value=1.0, value=1500.0, step=100.0, key="f_k")
            f_mu = st.number_input("Poisson's Ratio mu_s", min_value=0.0, max_value=0.5, value=0.3, step=0.05, key="f_mu")
            f_H = st.number_input("Compressible Thickness H (m)", min_value=0.5, value=8.0, step=0.5, key="f_H")
            f_t = st.number_input("Footing Thickness t (m)", min_value=0.1, value=0.45, step=0.05, key="f_t")
            f_Ef = st.number_input("Footing Modulus Ef (kPa)", min_value=1e5, value=2.5e7, step=1e6, format="%.0f", key="f_Ef")
        elif f_set_method.startswith("Schmertmann"):
            f_qc = st.number_input("Uniform Sand Cone Resistance qc (kPa)", min_value=500.0, value=4500.0, step=250.0, key="f_qc")
            f_creep = st.number_input("Creep Time (years)", min_value=0.1, value=10.0, step=1.0, key="f_creep")
        else:
            f_n60 = st.number_input("Average SPT N60", min_value=1.0, value=18.0, step=1.0, key="f_n60")

    try:
        sh_f = FoundationShape(f_shape)
        bcm_map = {
            "Terzaghi (1943)": BearingCapacityMethod.TERZAGHI,
            "Meyerhof (1963)": BearingCapacityMethod.MEYERHOF,
            "Hansen (1970)": BearingCapacityMethod.HANSEN,
            "Das General (Sec. 3.6)": BearingCapacityMethod.DAS_GENERAL,
        }
        bc_in_f = BearingCapacityInput(
            method=bcm_map[f_bc_method],
            shape=sh_f,
            width_B=float(f_B),
            length_L=float(f_L) if sh_f == FoundationShape.RECTANGULAR else None,
            depth_Df=float(f_Df),
            gamma=float(f_gamma),
            gamma_sat=None,
            cohesion_c=float(f_c),
            phi_deg=float(f_phi),
            factor_of_safety=float(f_fs),
        )
        if f_set_method.startswith("Mayne"):
            ls_in = LoadSettlementInput(
                bc_input=bc_in_f,
                settlement_method=ElasticSettlementMethod.MAYNE_POULOS,
                mayne_input=MaynePoulosInput(
                    shape=sh_f,
                    width_B=float(f_B),
                    length_L=float(f_L) if sh_f == FoundationShape.RECTANGULAR else None,
                    depth_Df=float(f_Df),
                    thickness_t=float(f_t),
                    applied_pressure_qo=100.0,
                    footing_modulus_Ef=float(f_Ef),
                    soil_modulus_Eo=float(f_Eo),
                    modulus_gradient_k=float(f_k),
                    poisson_ratio_mu=float(f_mu),
                    compressible_thickness_H=float(f_H),
                ),
                failure_ratio_Rf=float(f_rf),
            )
        elif f_set_method.startswith("Schmertmann"):
            ls_in = LoadSettlementInput(
                bc_input=bc_in_f,
                settlement_method=ElasticSettlementMethod.SCHMERTMANN,
                schmertmann_input=SchmertmannInput(
                    shape=sh_f,
                    width_B=float(f_B),
                    length_L=float(f_L) if sh_f == FoundationShape.RECTANGULAR else None,
                    depth_Df=float(f_Df),
                    gamma=float(f_gamma),
                    applied_pressure_qbar=100.0,
                    layers=[SchmertmannLayer(0.0, 5.0 * float(f_B), qc_kpa=float(f_qc))],
                    creep_time_years=float(f_creep),
                ),
                failure_ratio_Rf=float(f_rf),
            )
        else:
            ls_in = LoadSettlementInput(
                bc_input=bc_in_f,
                settlement_method=ElasticSettlementMethod.BURLAND_BURBIDGE,
                burland_input=BurlandBurbidgeInput(
                    shape=sh_f,
                    width_B=float(f_B),
                    length_L=float(f_L) if sh_f == FoundationShape.RECTANGULAR else None,
                    depth_Df=float(f_Df),
                    net_pressure_qnet=100.0,
                    N60_avg=float(f_n60),
                ),
                failure_ratio_Rf=float(f_rf),
            )

        res_ls = compute_load_settlement_curve(ls_in)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Ultimate Pressure q_u", f"{res_ls.q_u:.2f} kPa")
        m2.metric("Allowable q_all", f"{res_ls.q_all:.2f} kPa")
        m3.metric("S_e @ q_all (Hyperbolic)", f"{res_ls.S_e_at_qall_mm:.2f} mm")
        m4.metric("S_e @ q_u (Hyperbolic)", f"{res_ls.S_e_at_qu_mm:.2f} mm")

        render_plot(plot_load_settlement(res_ls, False))
        render_report_panel(res_ls.report, "Module_F_Load_Settlement.md", "tab_f")
    except Exception as exc:
        st.error(f"Input / Calculation Error: {exc}")


# ===========================================================================
# TAB 8: USER GUIDE & ENGINEERING NOTES (NOTE 12)
# ===========================================================================
with tabs[7]:
    st.info(
        "**Quick Start for Graders / Users:**\n"
        "1. **Select a Module Tab** above (Modules **A–F** + **B.2 Uplift** & **C.3 Burland–Burbidge** bonuses).\n"
        "2. **Use 1-Click Presets** at the top of any tab to load **Braja M. Das (SI 7th Ed.)** benchmark examples instantly, or enter custom parameters.\n"
        "3. **Strict SI Units Only:** `m`, `mm`, `kN`, `kPa`, `kN/m³`, `deg`, `years` (zero hardcoded inputs).\n"
        "4. **Download Calculation Report:** Expand **Step-by-Step Descriptive Analytical Solution (LaTeX — Module G)** on any tab and click **Download Calculation Report (.md)**."
    )
    ug_path = DOCS_DIR / "user_guide.md"
    ac_path = DOCS_DIR / "assumptions_and_conflicts.md"
    if ug_path.exists():
        st.markdown(ug_path.read_text(encoding="utf-8"))
    st.divider()
    if ac_path.exists():
        st.markdown(ac_path.read_text(encoding="utf-8"))
