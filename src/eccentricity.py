"""One-way eccentric footing pressure distribution and bearing capacity (Module E).

Implements Braja M. Das (SI 7th Ed.), Sec. 3.9-3.10:
- Contact pressure distribution: e <= B/6 (Eqs. 3.36-3.37), B/6 < e < B/2 no-tension lift-off
  (Eq. 3.38), and overturning check for e >= B/2.
- Meyerhof's Effective Area Method (1953) (Eqs. 3.40-3.41, Table 3.4 with B' in shape and B in depth).
- Purkayastha & Char's Reduction Factor Method (1977) (Eqs. 3.47-3.51, Table 3.7) for strip footings on sand.
"""

from __future__ import annotations

import math

from src.bearing_capacity import _hansen_depth_k, _prandtl_reissner_nc_nq, compute_gwt_adjustments
from src.chart_data import lookup_eccentric_reduction_params
from src.explanations import StepBuilder
from src.models import (
    EccentricityDirection,
    EccentricityInput,
    EccentricityResult,
    FoundationShape,
    resolve_plan_dimensions,
    validate_non_negative,
    validate_positive,
)


def compute_one_way_eccentricity(inp: EccentricityInput) -> EccentricityResult:
    """Evaluate one-way eccentric contact stress and ultimate bearing capacity."""
    if inp.shape == FoundationShape.CIRCULAR:
        raise ValueError(
            "Das Sec. 3.9-3.10 one-way eccentricity equations (3.33)-(3.51) apply to strip, square, "
            "and rectangular foundations."
        )
    if inp.shape == FoundationShape.STRIP and inp.direction == EccentricityDirection.ALONG_L:
        raise ValueError("Strip foundations are infinite in length L; eccentricity must be along width B.")

    validate_positive("Vertical load Q", inp.vertical_load_Q)
    validate_non_negative("Embedment depth Df", inp.depth_Df)
    validate_positive("Soil unit weight gamma", inp.gamma)
    validate_non_negative("Cohesion c'", inp.cohesion_c)
    validate_non_negative("Friction angle phi'", inp.phi_deg)
    validate_positive("Factor of safety FS", inp.factor_of_safety)

    B, L_eff, _, is_strip = resolve_plan_dimensions(inp.shape, inp.width_B, inp.length_L)
    L_calc = 1.0 if is_strip else L_eff  # per unit length (1 m) for strip

    # Resolve eccentricity e and moment M
    if inp.moment_M is not None and inp.eccentricity_e is not None:
        raise ValueError("Provide either moment_M OR eccentricity_e, not both.")
    if inp.moment_M is not None:
        e = abs(inp.moment_M) / inp.vertical_load_Q
        moment_M = abs(inp.moment_M)
    elif inp.eccentricity_e is not None:
        validate_non_negative("Eccentricity e", inp.eccentricity_e)
        e = inp.eccentricity_e
        moment_M = inp.vertical_load_Q * e
    else:
        raise ValueError("Provide either moment_M or eccentricity_e.")

    if inp.direction == EccentricityDirection.ALONG_B:
        dim_ecc = B
        dim_orth = L_calc
        b_prime_raw = B - 2.0 * e
        l_prime_raw = L_eff
    else:
        dim_ecc = L_calc
        dim_orth = B
        b_prime_raw = B
        l_prime_raw = L_eff - 2.0 * e

    e_over_dim = e / dim_ecc
    unit_f = "kN/m" if is_strip else "kN"
    unit_m = "kN*m/m" if is_strip else "kN*m"
    warnings: list[str] = []

    sb = StepBuilder(
        module_name="Module E: One-Way Eccentrically Loaded Foundation",
        method_name="Das Sec. 3.9-3.10 (Contact Stress, Effective Area & Reduction Factor Methods)",
        inputs_summary={
            "Shape": inp.shape.value,
            "Width B": f"{B:.3f} m",
            "Length L": "Infinite (strip, 1 m unit)" if is_strip else f"{L_eff:.3f} m",
            "Embedment Depth Df": f"{inp.depth_Df:.3f} m",
            "Eccentricity Direction": inp.direction.value,
            "Vertical Load Q": f"{inp.vertical_load_Q:.2f} {unit_f}",
            "Moment M": f"{moment_M:.2f} {unit_m}",
            "Eccentricity e": f"{e:.4f} m (e/{'B' if inp.direction == EccentricityDirection.ALONG_B else 'L'} = {e_over_dim:.4f})",
            "Soil (gamma, c', phi')": f"({inp.gamma:.2f} kN/m^3, {inp.cohesion_c:.2f} kPa, {inp.phi_deg:.2f} deg)",
        },
    )

    # Check overturning (e >= D/2)
    if e >= 0.5 * dim_ecc - 1e-12:
        warnings.append(
            f"OVERTURNING INSTABILITY: e ({e:.4f} m) >= {0.5 * dim_ecc:.4f} m (half footing dimension). "
            "Resultant load falls outside the footing footprint; redesign footing width or reduce moment."
        )
        sb.add_step(
            title="Eccentricity & Overturning Stability Check",
            formula_latex=r"e = \frac{M}{Q} < \frac{B_{\text{ecc}}}{2}",
            substitution_latex=rf"e = \frac{{{moment_M:.2f}}}{{{inp.vertical_load_Q:.2f}}} = {e:.4f}\,\text{{m}} \ge \frac{{{dim_ecc:.3f}}}{{2}} = {0.5*dim_ecc:.3f}\,\text{{m}}",
            result_text="UNSTABLE: Overturning failure (e >= B_ecc / 2)",
        )
        sb.add_warnings(warnings)
        sb.add_result("Stability Status", "OVERTURNING UNSTABLE (e >= B/2)")
        return EccentricityResult(
            eccentricity_e=e,
            moment_M=moment_M,
            e_over_dim=e_over_dim,
            in_middle_third=False,
            overturning_unstable=True,
            q_max=None,
            q_min=None,
            contact_length=0.0,
            B_eff=0.0,
            L_eff=0.0,
            q_u_effective_area=None,
            Q_ult_effective_area=None,
            FS_effective_area=None,
            R_k=None,
            q_u_reduction_method=None,
            Q_ult_reduction_method=None,
            FS_reduction_method=None,
            x_profile=[0.0, dim_ecc],
            q_profile=[0.0, 0.0],
            warnings=warnings,
            report=sb.build(),
        )

    # Contact pressure distribution (Eqs. 3.36-3.38)
    in_middle_third = e <= (dim_ecc / 6.0) + 1e-12
    if in_middle_third:
        q_avg = inp.vertical_load_Q / (dim_ecc * dim_orth)
        q_max = q_avg * (1.0 + 6.0 * e / dim_ecc)
        q_min = max(0.0, q_avg * (1.0 - 6.0 * e / dim_ecc))
        contact_len = dim_ecc
        x_prof = [0.0, dim_ecc]
        q_prof = [q_min, q_max]
        p_formula = r"q_{\max} = \frac{Q}{BL}\left(1 + \frac{6e}{B}\right),\quad q_{\min} = \frac{Q}{BL}\left(1 - \frac{6e}{B}\right)"
        p_sub = (
            rf"e = {e:.4f}\,\text{{m}} \le \frac{{{dim_ecc:.3f}}}{{6}} = {dim_ecc/6:.4f}\,\text{{m}} \Rightarrow "
            rf"q_{{\max}} = {q_max:.2f}\,\text{{kPa}},\ q_{{\min}} = {q_min:.2f}\,\text{{kPa}}"
        )
    else:
        contact_len = 1.5 * (dim_ecc - 2.0 * e)
        q_max = (4.0 * inp.vertical_load_Q) / (3.0 * dim_orth * (dim_ecc - 2.0 * e))
        q_min = 0.0
        liftoff_x = max(0.0, dim_ecc - contact_len)
        x_prof = [0.0, liftoff_x, dim_ecc]
        q_prof = [0.0, 0.0, q_max]
        warnings.append(
            f"NO-TENSION LIFT-OFF: e ({e:.4f} m) > B/6 ({dim_ecc/6:.4f} m). "
            f"Separation occurs over {liftoff_x:.3f} m; active bearing contact length is {contact_len:.3f} m."
        )
        p_formula = r"q_{\max} = \frac{4Q}{3L(B - 2e)},\quad q_{\min} = 0,\quad B_{\text{contact}} = \frac{3}{2}(B - 2e)"
        p_sub = (
            rf"e = {e:.4f}\,\text{{m}} > \frac{{{dim_ecc:.3f}}}{{6}} = {dim_ecc/6:.4f}\,\text{{m}} \Rightarrow "
            rf"q_{{\max}} = {q_max:.2f}\,\text{{kPa}},\ B_{{\text{{contact}}}} = {contact_len:.3f}\,\text{{m}}"
        )

    sb.add_step(
        title="Eccentricity & Contact Pressure Distribution (Eqs. 3.35-3.38)",
        formula_latex=p_formula,
        substitution_latex=p_sub,
        result_text=f"q_max = {q_max:.2f} kPa, q_min = {q_min:.2f} kPa",
    )

    # Effective Area Method (Meyerhof 1953, Eqs. 3.40-3.41)
    if is_strip:
        b_eff = b_prime_raw
        l_eff_dim = math.inf
        b_over_l_eff = 0.0
        area_prime = b_eff * 1.0
    else:
        b_eff = min(b_prime_raw, l_prime_raw)
        l_eff_dim = max(b_prime_raw, l_prime_raw)
        b_over_l_eff = b_eff / l_eff_dim
        area_prime = b_eff * l_eff_dim

    _, q_eff, gamma_eff, gwt_note = compute_gwt_adjustments(
        inp.depth_Df, b_eff, inp.gamma, inp.gamma_sat, inp.gwt_depth_m, inp.gamma_w
    )
    phi_rad = math.radians(inp.phi_deg)
    tan_p = math.tan(phi_rad)
    sin_p = math.sin(phi_rad)
    nc, nq = _prandtl_reissner_nc_nq(inp.phi_deg)
    if inp.phi_deg == 0.0:
        nc = 5.14
    ng = 0.0 if inp.phi_deg == 0.0 else 2.0 * (nq + 1.0) * tan_p

    # Shape factors use effective dimensions (B_eff / L_eff); Depth factors use ORIGINAL B!
    fcs = 1.0 + b_over_l_eff * (nq / nc)
    fqs = 1.0 + b_over_l_eff * tan_p
    fgs = 1.0 - 0.4 * b_over_l_eff

    k_depth = _hansen_depth_k(inp.depth_Df, B)  # Uses original B per Das p. 159!
    if inp.phi_deg == 0.0:
        fcd = 1.0 + 0.4 * k_depth
        fqd = 1.0
        fgd = 1.0
    else:
        fqd = 1.0 + 2.0 * tan_p * ((1.0 - sin_p) ** 2) * k_depth
        fcd = fqd - (1.0 - fqd) / (nc * tan_p)
        fgd = 1.0

    q_u_eff = inp.cohesion_c * nc * fcs * fcd + q_eff * nq * fqs * fqd + 0.5 * gamma_eff * b_eff * ng * fgs * fgd
    Q_ult_eff = q_u_eff * area_prime
    fs_eff = Q_ult_eff / inp.vertical_load_Q

    sb.add_step(
        title="Meyerhof Effective Area Method (Eqs. 3.40-3.41)",
        formula_latex=(
            r"B' = B - 2e,\quad A' = B' L',\quad "
            r"q'_u = c' N_c F_{cs} F_{cd} + q N_q F_{qs} F_{qd} + \frac{1}{2}\gamma B' N_\gamma F_{\gamma s} F_{\gamma d},\quad "
            r"Q_{\text{ult}} = q'_u A'"
        ),
        substitution_latex=(
            rf"B_{{\text{{eff}}}}={b_eff:.3f}\,\text{{m}},\ A'={area_prime:.3f}\,\text{{m}}^2,\ "
            rf"F_{{qs}}={fqs:.3f},\ F_{{\gamma s}}={fgs:.3f},\ F_{{qd}}(\text{{with }} B={B:.3f})={fqd:.3f} \Rightarrow "
            rf"q'_u={q_u_eff:.2f}\,\text{{kPa}},\ Q_{{\text{{ult}}}}={Q_ult_eff:.2f}\,\text{{{unit_f}}},\ "
            rf"\text{{FS}}={fs_eff:.2f}"
        ),
        result_text=f"q'_u = {q_u_eff:.2f} kPa, Q_ult = {Q_ult_eff:.2f} {unit_f}, FS = {fs_eff:.2f}",
        explanation=f"{gwt_note} Shape factors use B'/L'; depth factors use original B = {B:.3f} m per Das p. 159.",
    )

    # Purkayastha & Char (1977) Reduction Factor Method (strip on sand c'=0)
    r_k: float | None = None
    q_u_red: float | None = None
    Q_ult_red: float | None = None
    fs_red: float | None = None

    if is_strip and inp.cohesion_c == 0.0:
        a_coef, k_exp, tbl_w = lookup_eccentric_reduction_params(inp.depth_Df / B)
        warnings.extend(tbl_w)
        r_k = a_coef * ((e / B) ** k_exp)
        if r_k >= 1.0:
            r_k = 1.0
            warnings.append("Reduction factor R_k >= 1.0; eccentric capacity reduced to zero.")
        _, q_eff_c, gamma_eff_c, _ = compute_gwt_adjustments(
            inp.depth_Df, B, inp.gamma, inp.gamma_sat, inp.gwt_depth_m, inp.gamma_w
        )
        q_u_centric = q_eff_c * nq * fqd + 0.5 * gamma_eff_c * B * ng * fgd
        q_u_red = q_u_centric * (1.0 - r_k)
        Q_ult_red = B * q_u_red
        fs_red = Q_ult_red / inp.vertical_load_Q

        sb.add_step(
            title="Purkayastha & Char Reduction Factor Method (Eqs. 3.47-3.51, Table 3.7)",
            formula_latex=(
                r"q_{u(\text{centric})} = q N_q F_{qd} + \frac{1}{2}\gamma B N_\gamma F_{\gamma d},\quad "
                r"R_k = a\left(\frac{e}{B}\right)^k,\quad Q_u = B \, q_{u(\text{centric})}(1 - R_k)"
            ),
            substitution_latex=(
                rf"a={a_coef:.3f},\ k={k_exp:.3f} \Rightarrow R_k={r_k:.4f},\ "
                rf"q_{{u(\text{{centric}})}}={q_u_centric:.2f}\,\text{{kPa}} \Rightarrow "
                rf"q_{{u(\text{{ecc}})}}={q_u_red:.2f}\,\text{{kPa}},\ Q_u={Q_ult_red:.2f}\,\text{{kN/m}},\ "
                rf"\text{{FS}}={fs_red:.2f}"
            ),
            result_text=f"R_k = {r_k:.4f}, Q_u = {Q_ult_red:.2f} kN/m, FS = {fs_red:.2f}",
        )
    else:
        note = (
            "Purkayastha & Char Reduction Factor Method (Table 3.7, Eqs. 3.47-3.51) is formulated strictly "
            "for continuous (strip) footings on cohesionless sand (c' = 0); omitted for current configuration."
        )
        sb.add_assumption(note)

    if fs_eff < inp.factor_of_safety:
        warnings.append(
            f"Bearing capacity safety check: Effective Area FS ({fs_eff:.2f}) < required FS ({inp.factor_of_safety:.2f})."
        )

    sb.add_result("Eccentricity (e)", f"{e:.4f} m")
    sb.add_result("Maximum Contact Stress (q_max)", f"{q_max:.2f} kPa")
    sb.add_result("Minimum Contact Stress (q_min)", f"{q_min:.2f} kPa")
    sb.add_result("Active Contact Length", f"{contact_len:.3f} m")
    sb.add_result("Effective Area Ultimate Load (Q_ult)", f"{Q_ult_eff:.2f} {unit_f}")
    sb.add_result("Effective Area Factor of Safety", f"{fs_eff:.2f}")
    if Q_ult_red is not None:
        sb.add_result("Reduction Factor Ultimate Load (Q_u)", f"{Q_ult_red:.2f} kN/m")
    sb.add_warnings(warnings)
    sb.add_reference("Braja M. Das (SI 7th Ed.), Sec. 3.9-3.10, Eqs. (3.33)-(3.51), Table 3.7")

    return EccentricityResult(
        eccentricity_e=e,
        moment_M=moment_M,
        e_over_dim=e_over_dim,
        in_middle_third=in_middle_third,
        overturning_unstable=False,
        q_max=q_max,
        q_min=q_min,
        contact_length=contact_len,
        B_eff=b_eff,
        L_eff=l_eff_dim,
        q_u_effective_area=q_u_eff,
        Q_ult_effective_area=Q_ult_eff,
        FS_effective_area=fs_eff,
        R_k=r_k,
        q_u_reduction_method=q_u_red,
        Q_ult_reduction_method=Q_ult_red,
        FS_reduction_method=fs_red,
        x_profile=x_prof,
        q_profile=q_prof,
        warnings=warnings,
        report=sb.build(),
    )
