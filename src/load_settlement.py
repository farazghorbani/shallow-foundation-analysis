"""Load / Pressure vs. Elastic Settlement Curve Generator (Module F).

Couples Module A ultimate bearing capacity (q_u, q_all) with Module C initial
elastic stiffness k_0 = q_ref / S_e(q_ref) using Kondner's (1963) hyperbolic
mobilization law:
    S_e(q) = q / [ k_0 * (1 - R_f * (q / q_u)) ]
with failure ratio R_f in (0, 1) (default 0.85), alongside the linear elastic tangent
S_lin(q) = q / k_0 for comparison.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from src.bearing_capacity import compute_general_bearing_capacity
from src.explanations import StepBuilder
from src.models import (
    ElasticSettlementMethod,
    LoadSettlementInput,
    LoadSettlementResult,
    validate_positive,
)
from src.settlement import (
    compute_burland_burbidge_settlement,
    compute_mayne_poulos_settlement,
    compute_schmertmann_settlement,
)


def _evaluate_elastic_settlement_at_pressure(
    inp: LoadSettlementInput,
    q_gross: float,
    q_overburden: float,
) -> tuple[float, str, list[str]]:
    """Evaluate elastic settlement (mm) at gross pressure q_gross using selected Module C solver."""
    if inp.settlement_method == ElasticSettlementMethod.MAYNE_POULOS:
        if inp.mayne_input is None:
            raise ValueError("mayne_input is required when settlement_method is MAYNE_POULOS.")
        mp_in = replace(inp.mayne_input, applied_pressure_qo=q_gross)
        res = compute_mayne_poulos_settlement(mp_in)
        return res.settlement_mm, "Mayne & Poulos (1999)", res.warnings

    if inp.settlement_method == ElasticSettlementMethod.SCHMERTMANN:
        if inp.schmertmann_input is None:
            raise ValueError("schmertmann_input is required when settlement_method is SCHMERTMANN.")
        sc_in = replace(inp.schmertmann_input, applied_pressure_qbar=q_gross)
        res = compute_schmertmann_settlement(sc_in)
        return res.settlement_mm, "Schmertmann et al. (1978)", res.warnings

    if inp.burland_input is None:
        raise ValueError("burland_input is required when settlement_method is BURLAND_BURBIDGE.")
    q_net = max(1e-3, q_gross - q_overburden)
    bb_in = replace(inp.burland_input, net_pressure_qnet=q_net)
    res = compute_burland_burbidge_settlement(bb_in)
    return res.settlement_mm, "Burland & Burbidge (1985)", res.warnings


def compute_load_settlement_curve(inp: LoadSettlementInput) -> LoadSettlementResult:
    """Compute pressure/load vs. elastic settlement curve from q = 0 up to q = q_u."""
    if not (0.1 <= inp.failure_ratio_Rf < 1.0):
        raise ValueError(f"Hyperbolic failure ratio Rf must satisfy 0.1 <= Rf < 1.0; got {inp.failure_ratio_Rf}.")
    if inp.n_points < 10:
        raise ValueError("n_points must be >= 10.")

    bc_res = compute_general_bearing_capacity(inp.bc_input)
    q_u = bc_res.q_u
    q_all = bc_res.q_all
    validate_positive("Ultimate bearing capacity q_u", q_u)

    # Choose reference pressure q_ref for initial elastic stiffness calibration
    # Ensure q_ref exceeds overburden q_eff for net-stress methods (Schmertmann, Burland)
    q_ref = q_all
    if inp.settlement_method in (ElasticSettlementMethod.SCHMERTMANN, ElasticSettlementMethod.BURLAND_BURBIDGE):
        if q_ref <= bc_res.effective_q * 1.05:
            q_ref = max(q_u * 0.5, bc_res.effective_q * 1.25)
            q_ref = min(q_ref, q_u)

    se_ref_mm, method_label, se_warnings = _evaluate_elastic_settlement_at_pressure(
        inp, q_ref, bc_res.effective_q
    )
    if se_ref_mm <= 1e-9:
        raise ValueError("Reference elastic settlement is zero; check applied pressure > overburden and soil stiffness.")

    k0 = q_ref / se_ref_mm  # kPa / mm

    pressures = np.linspace(0.0, q_u, inp.n_points)
    loads = pressures * bc_res.area
    rf = inp.failure_ratio_Rf

    se_lin = pressures / k0
    se_hyp = pressures / (k0 * (1.0 - rf * (pressures / q_u)))

    se_all_lin = q_all / k0
    se_all_hyp = q_all / (k0 * (1.0 - rf * (q_all / q_u)))
    se_qu_lin = q_u / k0
    se_qu_hyp = q_u / (k0 * (1.0 - rf))

    warnings = list(dict.fromkeys(bc_res.warnings + se_warnings))
    unit_f = "kN/m" if bc_res.is_per_unit_length else "kN"

    sb = StepBuilder(
        module_name="Module F: Load / Pressure vs. Elastic Settlement Curve",
        method_name=f"Kondner (1963) Hyperbolic Mobilization ({bc_res.report.method_name} + {method_label})",
        inputs_summary={
            "Bearing Capacity Method": inp.bc_input.method.value,
            "Elastic Settlement Method": method_label,
            "Ultimate Bearing Capacity q_u": f"{q_u:.2f} kPa",
            "Factor of Safety FS": f"{inp.bc_input.factor_of_safety:.2f}",
            "Allowable Bearing Pressure q_all": f"{q_all:.2f} kPa",
            "Reference Calibration Pressure q_ref": f"{q_ref:.2f} kPa",
            "Hyperbolic Failure Ratio R_f": f"{rf:.2f}",
        },
    )

    sb.add_step(
        title="Ultimate & Allowable Capacities from Module A",
        formula_latex=r"q_{\text{all}} = \frac{q_u}{\text{FS}},\quad Q = q \cdot A",
        substitution_latex=(
            rf"q_u = {q_u:.2f}\,\text{{kPa}},\ q_{{\text{{all}}}} = {q_all:.2f}\,\text{{kPa}},\ "
            rf"Q_u = {bc_res.Q_u:.2f}\,\text{{{unit_f}}},\ Q_{{\text{{all}}}} = {bc_res.Q_all:.2f}\,\text{{{unit_f}}}"
        ),
        result_text=f"q_u = {q_u:.2f} kPa, q_all = {q_all:.2f} kPa",
    )
    sb.add_step(
        title="Initial Elastic Stiffness k_0 from Module C",
        formula_latex=r"k_0 = \frac{q_{\text{ref}}}{S_{e,\text{ref}}}",
        substitution_latex=(
            rf"q_{{\text{{ref}}}} = {q_ref:.2f}\,\text{{kPa}},\ S_{{e,\text{{ref}}}} = {se_ref_mm:.2f}\,\text{{mm}} "
            rf"\Rightarrow k_0 = {k0:.3f}\,\text{{kPa/mm}}"
        ),
        result_text=f"k_0 = {k0:.3f} kPa/mm",
    )
    sb.add_step(
        title="Kondner Hyperbolic Load-Settlement Curve",
        formula_latex=(
            r"S_{\text{lin}}(q) = \frac{q}{k_0},\qquad "
            r"S_{\text{hyp}}(q) = \frac{q}{k_0 \left(1 - R_f \frac{q}{q_u}\right)}"
        ),
        substitution_latex=(
            rf"\text{{At }} q_{{\text{{all}}}} = {q_all:.2f}\,\text{{kPa}}:\ "
            rf"S_{{\text{{lin}}}} = {se_all_lin:.2f}\,\text{{mm}},\ S_{{\text{{hyp}}}} = {se_all_hyp:.2f}\,\text{{mm}};"
            rf"\quad \text{{At }} q_u = {q_u:.2f}\,\text{{kPa}}:\ "
            rf"S_{{\text{{hyp}}}}(q_u) = {se_qu_hyp:.2f}\,\text{{mm}}"
        ),
        result_text=f"S_hyp(q_all) = {se_all_hyp:.2f} mm, S_hyp(q_u) = {se_qu_hyp:.2f} mm",
    )

    sb.add_assumption(
        f"Nonlinear soil mobilization follows Kondner's (1963) hyperbolic model anchored to initial elastic stiffness "
        f"k_0 = {k0:.3f} kPa/mm ({method_label}) and failure asymptote q_u / R_f with R_f = {rf:.2f} (Note 9)."
    )
    sb.add_result("Ultimate Pressure (q_u)", f"{q_u:.2f} kPa")
    sb.add_result("Allowable Pressure (q_all)", f"{q_all:.2f} kPa")
    sb.add_result("Initial Tangent Stiffness (k_0)", f"{k0:.3f} kPa/mm")
    sb.add_result("Hyperbolic Settlement at q_all", f"{se_all_hyp:.2f} mm")
    sb.add_result("Hyperbolic Settlement at q_u", f"{se_qu_hyp:.2f} mm")
    sb.add_warnings(warnings)
    sb.add_reference("Kondner, R. L. (1963), ASCE JSMFD; anchored to Das Ch. 3 & Ch. 5 solvers")

    return LoadSettlementResult(
        q_u=q_u,
        q_all=q_all,
        Q_u=bc_res.Q_u,
        Q_all=bc_res.Q_all,
        initial_stiffness_k0=k0,
        S_e_at_qall_mm=float(se_all_hyp),
        S_e_linear_at_qall_mm=float(se_all_lin),
        S_e_at_qu_mm=float(se_qu_hyp),
        S_e_linear_at_qu_mm=float(se_qu_lin),
        pressure_kpa=[float(v) for v in pressures],
        load_kN=[float(v) for v in loads],
        settlement_hyperbolic_mm=[float(v) for v in se_hyp],
        settlement_linear_mm=[float(v) for v in se_lin],
        warnings=warnings,
        report=sb.build(),
    )
