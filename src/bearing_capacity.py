"""Bearing capacity solvers for Module A (General), Module B.1 (Slope), and Module B.2 (Uplift).

Strict adherence to Braja M. Das, Principles of Foundation Engineering (SI 7th Ed.):
- Sec. 3.3: Terzaghi (1943) general & local shear (Tables 3.1 & 3.2, Eqs. 3.3-3.11)
- Sec. 3.4: Factor of safety & net bearing capacity (Eqs. 3.12-3.15)
- Sec. 3.5: Groundwater table Cases I, II, III (Eqs. 3.16-3.18)
- Sec. 3.6: Meyerhof (1963), Hansen (1970), and Das General BC (Eqs. 3.19-3.22, Tables 3.3-3.4)
- Sec. 4.6: Foundations on top of a slope - Meyerhof (1957) & Graham et al. (1988) (Eqs. 4.37-4.40)
- Sec. 4.10: Uplift capacity in granular & cohesive soils (Eqs. 4.52-4.63, Table 4.3, Fig. 4.29)
"""

from __future__ import annotations

import math

from scipy.optimize import brentq

from src.chart_data import (
    lookup_graham_slope_nyq,
    lookup_meyerhof_slope_ncq,
    lookup_meyerhof_slope_nyq,
    lookup_terzaghi_factors,
    lookup_uplift_beta_prime,
    lookup_uplift_granular_params,
)
from src.explanations import StepBuilder
from src.models import (
    BearingCapacityInput,
    BearingCapacityMethod,
    BearingCapacityResult,
    FoundationShape,
    GWTCase,
    ShearMode,
    SlopeBearingInput,
    SlopeBearingResult,
    SlopeMethod,
    UpliftInput,
    UpliftResult,
    UpliftSoilType,
    resolve_plan_dimensions,
    validate_non_negative,
    validate_positive,
)


# ---------------------------------------------------------------------------
# Shared Helpers
# ---------------------------------------------------------------------------

def compute_gwt_adjustments(
    depth_Df: float,
    width_B: float,
    gamma: float,
    gamma_sat: float | None,
    gwt_depth_m: float | None,
    gamma_w: float = 9.81,
) -> tuple[GWTCase, float, float, str]:
    """Classify GWT case (Das Sec. 3.5, Eqs. 3.16-3.18) and return (case, q_eff, gamma_eff, note)."""
    validate_non_negative("Foundation depth Df", depth_Df)
    validate_positive("Width B", width_B)
    validate_positive("Soil unit weight gamma", gamma)

    if gwt_depth_m is None:
        return (
            GWTCase.CASE_III,
            gamma * depth_Df,
            gamma,
            "No shallow groundwater table specified (deep water table assumed).",
        )

    validate_non_negative("Groundwater depth z_w", gwt_depth_m)

    if gwt_depth_m <= depth_Df:
        if gamma_sat is None:
            raise ValueError("Saturated unit weight gamma_sat is required for GWT Case I (z_w <= Df).")
        if gamma_sat <= gamma_w:
            raise ValueError(f"gamma_sat ({gamma_sat}) must exceed gamma_w ({gamma_w}).")
        d1 = gwt_depth_m
        d2 = depth_Df - gwt_depth_m
        gamma_sub = gamma_sat - gamma_w
        q_eff = d1 * gamma + d2 * gamma_sub
        note = (
            f"GWT Case I (0 <= D1={d1:.3f} m <= Df={depth_Df:.3f} m, D2={d2:.3f} m): "
            f"q = D1*gamma + D2*(gamma_sat - gamma_w), gamma' = {gamma_sub:.3f} kN/m^3."
        )
        return GWTCase.CASE_I, q_eff, gamma_sub, note

    d_below = gwt_depth_m - depth_Df
    if d_below < width_B:
        if gamma_sat is None:
            raise ValueError("Saturated unit weight gamma_sat is required for GWT Case II (0 < d < B).")
        if gamma_sat <= gamma_w:
            raise ValueError(f"gamma_sat ({gamma_sat}) must exceed gamma_w ({gamma_w}).")
        gamma_sub = gamma_sat - gamma_w
        gamma_eff = gamma_sub + (d_below / width_B) * (gamma - gamma_sub)
        q_eff = gamma * depth_Df
        note = (
            f"GWT Case II (0 < d={d_below:.3f} m < B={width_B:.3f} m): "
            f"q = gamma*Df, gamma_bar = gamma' + (d/B)*(gamma - gamma') = {gamma_eff:.3f} kN/m^3."
        )
        return GWTCase.CASE_II, q_eff, gamma_eff, note

    return (
        GWTCase.CASE_III,
        gamma * depth_Df,
        gamma,
        f"GWT Case III (d = {d_below:.3f} m >= B = {width_B:.3f} m): no water-table reduction.",
    )


def _prandtl_reissner_nc_nq(phi_deg: float) -> tuple[float, float]:
    """Compute Reissner (1924) Nq and Prandtl (1921) Nc (Eqs. 3.20-3.21)."""
    if phi_deg <= 0.0:
        return math.pi + 2.0, 1.0
    phi_rad = math.radians(phi_deg)
    tan_p = math.tan(phi_rad)
    nq = (math.tan(math.radians(45.0 + 0.5 * phi_deg)) ** 2) * math.exp(math.pi * tan_p)
    nc = (nq - 1.0) / tan_p
    return nc, nq


def _hansen_depth_k(depth_Df: float, width_B: float) -> float:
    """Return Hansen (1970) depth parameter k = Df/B if Df/B <= 1 else atan(Df/B) [rad]."""
    ratio = depth_Df / width_B
    return ratio if ratio <= 1.0 else math.atan(ratio)


# ---------------------------------------------------------------------------
# Module A: General Bearing Capacity
# ---------------------------------------------------------------------------

def compute_general_bearing_capacity(inp: BearingCapacityInput) -> BearingCapacityResult:
    """Evaluate general shallow foundation bearing capacity (Module A)."""
    validate_non_negative("Cohesion c'", inp.cohesion_c)
    validate_non_negative("Friction angle phi'", inp.phi_deg)
    validate_positive("Factor of safety FS", inp.factor_of_safety)
    if inp.phi_deg > 50.0:
        raise ValueError(f"Friction angle phi' ({inp.phi_deg} deg) exceeds realistic range [0, 50] deg.")
    if not (0.0 <= inp.load_inclination_beta_deg < 90.0):
        raise ValueError("Load inclination beta must satisfy 0 <= beta < 90 deg.")

    B, L_eff, area, is_strip = resolve_plan_dimensions(inp.shape, inp.width_B, inp.length_L)
    b_over_l = 0.0 if math.isinf(L_eff) else (B / L_eff)

    gwt_case, q_eff, gamma_eff, gwt_note = compute_gwt_adjustments(
        inp.depth_Df, B, inp.gamma, inp.gamma_sat, inp.gwt_depth_m, inp.gamma_w
    )

    method_labels = {
        BearingCapacityMethod.TERZAGHI: "Terzaghi (1943) Bearing Capacity Theory (Das Sec. 3.3)",
        BearingCapacityMethod.MEYERHOF: "Meyerhof (1963) Bearing Capacity Theory",
        BearingCapacityMethod.HANSEN: "Brinch Hansen (1970) Bearing Capacity Theory",
        BearingCapacityMethod.DAS_GENERAL: "Das General Bearing Capacity Equation (Sec. 3.6)",
    }

    sb = StepBuilder(
        module_name="Module A: General Shallow Foundation Bearing Capacity",
        method_name=method_labels[inp.method],
        inputs_summary={
            "Method": inp.method.value,
            "Foundation Shape": inp.shape.value,
            "Width / Diameter B": f"{B:.3f} m",
            "Length L": "Infinite (strip)" if math.isinf(L_eff) else f"{L_eff:.3f} m",
            "Embedment Depth Df": f"{inp.depth_Df:.3f} m",
            "Soil Unit Weight gamma": f"{inp.gamma:.3f} kN/m^3",
            "Saturated Unit Weight gamma_sat": (
                f"{inp.gamma_sat:.3f} kN/m^3" if inp.gamma_sat is not None else "Not specified"
            ),
            "GWT Depth z_w": f"{inp.gwt_depth_m:.3f} m" if inp.gwt_depth_m is not None else "Deep (None)",
            "Cohesion c'": f"{inp.cohesion_c:.3f} kPa",
            "Friction Angle phi'": f"{inp.phi_deg:.2f} deg",
            "Shear Mode": inp.shear_mode.value,
            "Load Inclination beta": f"{inp.load_inclination_beta_deg:.2f} deg",
            "Factor of Safety FS": f"{inp.factor_of_safety:.2f}",
        },
    )

    warnings: list[str] = []

    # Step 1: Plan geometry & GWT
    sb.add_step(
        title="Plan Geometry & Effective Overburden / Unit Weight (GWT Effects)",
        formula_latex=(
            r"q = \begin{cases} D_1 \gamma + D_2(\gamma_{\text{sat}}-\gamma_w) & \text{Case I} \\ "
            r"\gamma D_f & \text{Case II / III} \end{cases}, \quad "
            r"\bar{\gamma} = \gamma' + \frac{d}{B}(\gamma - \gamma')"
        ),
        substitution_latex=(
            rf"B = {B:.3f}\,\text{{m}},\ B/L = {b_over_l:.4f},\ A = {area:.3f}\,\text{{m}}^2"
            + (r"/\text{m}" if is_strip else "")
            + rf",\ q = {q_eff:.3f}\,\text{{kPa}},\ \gamma_{{\text{{eff}}}} = {gamma_eff:.3f}\,\text{{kN/m}}^3"
        ),
        result_text=f"{gwt_case.value}; q = {q_eff:.3f} kPa, gamma_eff = {gamma_eff:.3f} kN/m^3",
        explanation=gwt_note,
    )

    is_local = inp.shear_mode == ShearMode.LOCAL

    if inp.method == BearingCapacityMethod.TERZAGHI:
        if inp.load_inclination_beta_deg > 0.0:
            warnings.append(
                "Terzaghi (1943) assumes vertical concentric loading (beta = 0). Inclination factors are not "
                "defined in Terzaghi's formulation; switch to Meyerhof, Hansen, or Das General for inclined loads."
            )
        nc, nq, ng, tbl_warn = lookup_terzaghi_factors(inp.phi_deg, local_shear=is_local)
        warnings.extend(tbl_warn)
        c_eff = (2.0 / 3.0) * inp.cohesion_c if is_local else inp.cohesion_c

        if inp.shape == FoundationShape.STRIP:
            sc_coef = (2.0 / 3.0) if is_local else 1.0
            sg_coef = 0.5
        elif inp.shape == FoundationShape.SQUARE:
            sc_coef = 0.867 if is_local else 1.3
            sg_coef = 0.4
        elif inp.shape == FoundationShape.CIRCULAR:
            sc_coef = 0.867 if is_local else 1.3
            sg_coef = 0.3
        else:
            # Rectangular assumption per Note 9: interpolate strip (B/L=0) -> square (B/L=1)
            base_sc = 1.0 + 0.3 * b_over_l
            sc_coef = (2.0 / 3.0) * base_sc if is_local else base_sc
            sg_coef = 0.5 - 0.1 * b_over_l
            msg = (
                f"Terzaghi (1943) only provides explicit factors for strip, square, and circular footings; "
                f"for rectangular B/L = {b_over_l:.3f}, interpolated coefficients sc = {sc_coef:.3f}, "
                f"lambda_gamma = {sg_coef:.3f} are applied (Note 9)."
            )
            warnings.append(msg)
            sb.add_assumption(msg)

        shape_factors = (sc_coef / ((2.0 / 3.0) if is_local else 1.0), 1.0, sg_coef / 0.5)
        depth_factors = (1.0, 1.0, 1.0)
        incl_factors = (1.0, 1.0, 1.0)

        term_c = sc_coef * (inp.cohesion_c if is_strip and is_local else (inp.cohesion_c if not is_local else inp.cohesion_c)) * nc
        # Note: for square/circular local shear Eq. (3.10-3.11) already has 0.867 = (2/3)*1.3!
        term_c = sc_coef * inp.cohesion_c * nc
        term_q = q_eff * nq
        term_g = sg_coef * gamma_eff * B * ng
        q_u = term_c + term_q + term_g

        tbl_name = "Table 3.2 (Local Shear)" if is_local else "Table 3.1 (General Shear)"
        sb.add_step(
            title=f"Terzaghi Bearing Capacity Factors ({tbl_name})",
            formula_latex=(
                r"N_q = \frac{e^{2(3\pi/4 - \phi'/2)\tan\phi'}}{2\cos^2(45^\circ + \phi'/2)},\quad "
                r"N_c = \cot\phi'(N_q - 1)"
            ),
            substitution_latex=(
                rf"\phi' = {inp.phi_deg:.2f}^\circ \Rightarrow "
                + (rf"N'_c = {nc:.2f},\ N'_q = {nq:.2f},\ N'_\gamma = {ng:.2f}" if is_local
                   else rf"N_c = {nc:.2f},\ N_q = {nq:.2f},\ N_\gamma = {ng:.2f}")
            ),
            result_text=f"Nc = {nc:.2f}, Nq = {nq:.2f}, Ngamma = {ng:.2f}",
        )
        sb.add_step(
            title="Terzaghi Ultimate Bearing Capacity",
            formula_latex=r"q_u = \alpha_c c' N_c + q N_q + \alpha_\gamma \gamma_{\text{eff}} B N_\gamma",
            substitution_latex=(
                rf"q_u = ({sc_coef:.3f})({inp.cohesion_c:.2f})({nc:.2f}) + ({q_eff:.3f})({nq:.2f}) + "
                rf"({sg_coef:.3f})({gamma_eff:.3f})({B:.3f})({ng:.2f}) = {term_c:.2f} + {term_q:.2f} + {term_g:.2f}"
            ),
            result_text=f"q_u = {q_u:.2f} kPa",
        )
        sb.add_reference("Braja M. Das (SI 7th Ed.), Sec. 3.3, Tables 3.1-3.2, Eqs. (3.3)-(3.11)")

    else:
        # Local shear adjustment for general BC equations (Note 9)
        if is_local:
            c_used = (2.0 / 3.0) * inp.cohesion_c
            phi_used = math.degrees(math.atan((2.0 / 3.0) * math.tan(math.radians(inp.phi_deg))))
            msg = (
                f"Local shear mode selected: reduced cohesion c* = (2/3)c' = {c_used:.3f} kPa and "
                f"phi* = arctan((2/3)tan phi') = {phi_used:.2f} deg used in {inp.method.value} factors."
            )
            warnings.append(msg)
            sb.add_assumption(msg)
        else:
            c_used = inp.cohesion_c
            phi_used = inp.phi_deg

        phi_rad = math.radians(phi_used)
        tan_p = math.tan(phi_rad)
        sin_p = math.sin(phi_rad)
        nc, nq = _prandtl_reissner_nc_nq(phi_used)
        # Note Table 3.3 uses 5.14 at phi=0 for Das General; exact pi+2=5.14159 for Meyerhof/Hansen
        if inp.method == BearingCapacityMethod.DAS_GENERAL and phi_used == 0.0:
            nc = 5.14

        if inp.method == BearingCapacityMethod.MEYERHOF:
            ng = 0.0 if phi_used == 0.0 else (nq - 1.0) * math.tan(1.4 * phi_rad)
            kp = math.tan(math.radians(45.0 + 0.5 * phi_used)) ** 2
            sqrt_kp = math.sqrt(kp)

            fcs = 1.0 + 0.2 * kp * b_over_l
            fqs = 1.0 + 0.1 * kp * b_over_l if phi_used > 10.0 else 1.0
            fgs = fqs

            fcd = 1.0 + 0.2 * sqrt_kp * (inp.depth_Df / B)
            fqd = 1.0 + 0.1 * sqrt_kp * (inp.depth_Df / B) if phi_used > 10.0 else 1.0
            fgd = fqd

            beta = inp.load_inclination_beta_deg
            fci = (1.0 - beta / 90.0) ** 2
            fqi = fci
            if beta == 0.0 or phi_used == 0.0:
                fgi = 1.0
            elif beta >= phi_used:
                fgi = 0.0
                warnings.append(
                    f"Load inclination beta ({beta:.1f} deg) >= phi ({phi_used:.1f} deg); Meyerhof i_gamma = 0."
                )
            else:
                fgi = (1.0 - beta / phi_used) ** 2

            shape_factors = (fcs, fqs, fgs)
            depth_factors = (fcd, fqd, fgd)
            incl_factors = (fci, fqi, fgi)

            term_c = c_used * nc * fcs * fcd * fci
            term_q = q_eff * nq * fqs * fqd * fqi
            term_g = 0.5 * gamma_eff * B * ng * fgs * fgd * fgi
            q_u = term_c + term_q + term_g

            sb.add_step(
                title="Meyerhof (1963) Bearing Capacity Factors",
                formula_latex=(
                    r"N_q = \tan^2\!\left(45^\circ + \frac{\phi'}{2}\right)e^{\pi\tan\phi'},\ "
                    r"N_c = (N_q - 1)\cot\phi',\ "
                    r"N_\gamma = (N_q - 1)\tan(1.4\phi')"
                ),
                substitution_latex=rf"N_c = {nc:.2f},\ N_q = {nq:.2f},\ N_\gamma = {ng:.2f},\ K_p = {kp:.3f}",
                result_text=f"Nc = {nc:.2f}, Nq = {nq:.2f}, Ngamma = {ng:.2f}",
            )
            sb.add_step(
                title="Meyerhof (1963) Shape, Depth & Inclination Factors",
                formula_latex=(
                    r"s_c = 1+0.2K_p\frac{B}{L},\ s_q=s_\gamma=1+0.1K_p\frac{B}{L}\ (\phi'>10^\circ),\ "
                    r"d_c = 1+0.2\sqrt{K_p}\frac{D_f}{B},\ "
                    r"i_c=i_q=\left(1-\frac{\beta}{90^\circ}\right)^2,\ i_\gamma=\left(1-\frac{\beta}{\phi'}\right)^2"
                ),
                substitution_latex=(
                    rf"s_c={fcs:.3f},\ s_q=s_\gamma={fqs:.3f},\ "
                    rf"d_c={fcd:.3f},\ d_q=d_\gamma={fqd:.3f},\ "
                    rf"i_c=i_q={fci:.3f},\ i_\gamma={fgi:.3f}"
                ),
                result_text=f"Shape=({fcs:.3f}, {fqs:.3f}, {fgs:.3f}), Depth=({fcd:.3f}, {fqd:.3f}, {fgd:.3f}), Incl=({fci:.3f}, {fqi:.3f}, {fgi:.3f})",
            )
            sb.add_reference("Meyerhof, G. G. (1963), Canadian Geotechnical Journal, 1(1), 16-26")

        elif inp.method == BearingCapacityMethod.HANSEN:
            ng = 0.0 if phi_used == 0.0 else 1.5 * (nq - 1.0) * tan_p
            k_depth = _hansen_depth_k(inp.depth_Df, B)
            beta = inp.load_inclination_beta_deg

            if phi_used == 0.0:
                sc_prime = 0.2 * b_over_l
                dc_prime = 0.4 * k_depth
                if beta == 0.0:
                    ic_prime = 0.0
                elif inp.vertical_load_kN is not None and inp.vertical_load_kN > 0.0:
                    horiz = inp.vertical_load_kN * math.tan(math.radians(beta))
                    ratio_h = horiz / (area * max(c_used, 1e-12))
                    if ratio_h >= 1.0:
                        ic_prime = 0.5
                        warnings.append(
                            f"Horizontal load H={horiz:.2f} kN >= A*c_u ({area*c_used:.2f} kN); sliding governs."
                        )
                    else:
                        ic_prime = 0.5 * (1.0 - math.sqrt(1.0 - ratio_h))
                else:
                    # Fallback when V is not supplied for undrained Hansen i'_c
                    ic_prime = 1.0 - (1.0 - beta / 90.0) ** 2
                    warnings.append(
                        "Hansen (1970) phi=0 inclination factor i'_c depends on H/(A*c_u). Because vertical load V "
                        "was not specified, Meyerhof-equivalent reduction was used for i'_c."
                    )
                shape_factors = (1.0 + sc_prime, 1.0, 1.0)
                depth_factors = (1.0 + dc_prime, 1.0, 1.0)
                incl_factors = (1.0 - ic_prime, 1.0, 1.0)
                additive_factor = max(0.0, 1.0 + sc_prime + dc_prime - ic_prime)
                term_c = c_used * nc * additive_factor
                term_q = q_eff
                term_g = 0.0
                q_u = term_c + term_q

                sb.add_step(
                    title="Hansen (1970) Undrained (phi = 0) Factors",
                    formula_latex=(
                        r"N_c = \pi + 2 \approx 5.14,\quad "
                        r"s'_c = 0.2\frac{B}{L},\quad d'_c = 0.4 k,\quad "
                        r"q_u = c_u (\pi+2)(1 + s'_c + d'_c - i'_c) + q"
                    ),
                    substitution_latex=(
                        rf"s'_c={sc_prime:.3f},\ d'_c={dc_prime:.3f},\ i'_c={ic_prime:.3f} \Rightarrow "
                        rf"q_u = ({c_used:.2f})({nc:.3f})({additive_factor:.3f}) + {q_eff:.3f}"
                    ),
                    result_text=f"q_u = {q_u:.2f} kPa",
                )
            else:
                fcs = 1.0 + b_over_l * (nq / nc)
                fqs = 1.0 + b_over_l * sin_p
                fgs = 1.0 - 0.4 * b_over_l

                fqd = 1.0 + 2.0 * tan_p * ((1.0 - sin_p) ** 2) * k_depth
                fcd = fqd - (1.0 - fqd) / (nc * tan_p)
                fgd = 1.0

                if beta == 0.0:
                    fci = fqi = fgi = 1.0
                else:
                    tan_b = math.tan(math.radians(beta))
                    if inp.vertical_load_kN is not None and inp.vertical_load_kN > 0.0 and c_used > 0.0:
                        horiz = inp.vertical_load_kN * tan_b
                        hv_eff = horiz / (inp.vertical_load_kN + area * c_used / tan_p)
                    else:
                        hv_eff = tan_b
                    fqi = max(0.0, 1.0 - 0.5 * hv_eff) ** 5
                    fgi = max(0.0, 1.0 - 0.7 * hv_eff) ** 5
                    fci = max(0.0, fqi - (1.0 - fqi) / (nc * tan_p))

                shape_factors = (fcs, fqs, fgs)
                depth_factors = (fcd, fqd, fgd)
                incl_factors = (fci, fqi, fgi)

                term_c = c_used * nc * fcs * fcd * fci
                term_q = q_eff * nq * fqs * fqd * fqi
                term_g = 0.5 * gamma_eff * B * ng * fgs * fgd * fgi
                q_u = term_c + term_q + term_g

                sb.add_step(
                    title="Hansen (1970) Bearing Capacity Factors",
                    formula_latex=(
                        r"N_q = \tan^2\!\left(45^\circ+\frac{\phi'}{2}\right)e^{\pi\tan\phi'},\ "
                        r"N_c = (N_q - 1)\cot\phi',\ N_\gamma = 1.5(N_q - 1)\tan\phi'"
                    ),
                    substitution_latex=rf"N_c={nc:.2f},\ N_q={nq:.2f},\ N_\gamma={ng:.2f}",
                    result_text=f"Nc = {nc:.2f}, Nq = {nq:.2f}, Ngamma = {ng:.2f}",
                )
                sb.add_step(
                    title="Hansen (1970) Shape, Depth & Inclination Factors",
                    formula_latex=(
                        r"s_c = 1+\frac{N_q}{N_c}\frac{B}{L},\ s_q = 1+\frac{B}{L}\sin\phi',\ "
                        r"s_\gamma = 1-0.4\frac{B}{L},\ "
                        r"d_q = 1+2\tan\phi'(1-\sin\phi')^2 k,\ "
                        r"i_q = (1-0.5\tan\beta)^5,\ i_\gamma = (1-0.7\tan\beta)^5"
                    ),
                    substitution_latex=(
                        rf"s_c={fcs:.3f},\ s_q={fqs:.3f},\ s_\gamma={fgs:.3f},\ "
                        rf"d_c={fcd:.3f},\ d_q={fqd:.3f},\ d_\gamma=1.000,\ "
                        rf"i_c={fci:.3f},\ i_q={fqi:.3f},\ i_\gamma={fgi:.3f}"
                    ),
                    result_text=f"Shape=({fcs:.3f}, {fqs:.3f}, {fgs:.3f}), Depth=({fcd:.3f}, {fqd:.3f}, 1.000), Incl=({fci:.3f}, {fqi:.3f}, {fgi:.3f})",
                )
            sb.add_reference("Brinch Hansen, J. (1970), Danish Geotechnical Institute Bulletin No. 28")

        else:  # BearingCapacityMethod.DAS_GENERAL
            ng = 0.0 if phi_used == 0.0 else 2.0 * (nq + 1.0) * tan_p
            k_depth = _hansen_depth_k(inp.depth_Df, B)
            beta = inp.load_inclination_beta_deg

            fcs = 1.0 + b_over_l * (nq / nc)
            fqs = 1.0 + b_over_l * tan_p
            fgs = 1.0 - 0.4 * b_over_l

            if phi_used == 0.0:
                fcd = 1.0 + 0.4 * k_depth
                fqd = 1.0
                fgd = 1.0
            else:
                fqd = 1.0 + 2.0 * tan_p * ((1.0 - sin_p) ** 2) * k_depth
                fcd = fqd - (1.0 - fqd) / (nc * tan_p)
                fgd = 1.0

            fci = (1.0 - beta / 90.0) ** 2
            fqi = fci
            if beta == 0.0 or phi_used == 0.0:
                fgi = 1.0
            elif beta >= phi_used:
                fgi = 0.0
                warnings.append(
                    f"Load inclination beta ({beta:.1f} deg) >= phi ({phi_used:.1f} deg); Table 3.4 F_gamma_i clamped to 0."
                )
            else:
                # Exact printed Das 7th Ed. Table 3.4 equation (p. 145)
                fgi = 1.0 - (beta / phi_used)

            shape_factors = (fcs, fqs, fgs)
            depth_factors = (fcd, fqd, fgd)
            incl_factors = (fci, fqi, fgi)

            term_c = c_used * nc * fcs * fcd * fci
            term_q = q_eff * nq * fqs * fqd * fqi
            term_g = 0.5 * gamma_eff * B * ng * fgs * fgd * fgi
            q_u = term_c + term_q + term_g

            sb.add_step(
                title="Das General Bearing Capacity Factors (Eqs. 3.20-3.22, Table 3.3)",
                formula_latex=(
                    r"N_q = \tan^2\!\left(45^\circ+\frac{\phi'}{2}\right)e^{\pi\tan\phi'},\quad "
                    r"N_c = (N_q - 1)\cot\phi',\quad N_\gamma = 2(N_q + 1)\tan\phi'"
                ),
                substitution_latex=rf"N_c = {nc:.2f},\ N_q = {nq:.2f},\ N_\gamma = {ng:.2f}",
                result_text=f"Nc = {nc:.2f}, Nq = {nq:.2f}, Ngamma = {ng:.2f}",
            )
            sb.add_step(
                title="Shape, Depth & Inclination Factors (Table 3.4)",
                formula_latex=(
                    r"F_{cs}=1+\frac{B}{L}\frac{N_q}{N_c},\ F_{qs}=1+\frac{B}{L}\tan\phi',\ "
                    r"F_{\gamma s}=1-0.4\frac{B}{L},\ F_{qd}=1+2\tan\phi'(1-\sin\phi')^2 k,\ "
                    r"F_{cd}=F_{qd}-\frac{1-F_{qd}}{N_c\tan\phi'},\ "
                    r"F_{ci}=F_{qi}=\left(1-\frac{\beta^\circ}{90^\circ}\right)^2,\ "
                    r"F_{\gamma i}=1-\frac{\beta}{\phi'}"
                ),
                substitution_latex=(
                    rf"F_{{cs}}={fcs:.3f},\ F_{{qs}}={fqs:.3f},\ F_{{\gamma s}}={fgs:.3f},\ "
                    rf"F_{{cd}}={fcd:.3f},\ F_{{qd}}={fqd:.3f},\ F_{{\gamma d}}=1.000,\ "
                    rf"F_{{ci}}=F_{{qi}}={fci:.3f},\ F_{{\gamma i}}={fgi:.3f}"
                ),
                result_text=f"Shape=({fcs:.3f}, {fqs:.3f}, {fgs:.3f}), Depth=({fcd:.3f}, {fqd:.3f}, 1.000), Incl=({fci:.3f}, {fqi:.3f}, {fgi:.3f})",
            )
            sb.add_reference("Braja M. Das (SI 7th Ed.), Sec. 3.6, Eqs. (3.19)-(3.22), Tables 3.3-3.4")

        if not (inp.method == BearingCapacityMethod.HANSEN and phi_used == 0.0):
            sb.add_step(
                title="Ultimate Bearing Capacity q_u",
                formula_latex=(
                    r"q_u = c' N_c F_{cs} F_{cd} F_{ci} + q N_q F_{qs} F_{qd} F_{qi} + "
                    r"\frac{1}{2}\gamma_{\text{eff}} B N_\gamma F_{\gamma s} F_{\gamma d} F_{\gamma i}"
                ),
                substitution_latex=(
                    rf"q_u = {term_c:.2f} + {term_q:.2f} + {term_g:.2f} = {q_u:.2f}\,\text{{kPa}}"
                ),
                result_text=f"q_u = {q_u:.2f} kPa",
            )

    # Final allowable & force outputs (Das Sec. 3.4 Eqs. 3.12-3.15)
    q_net_u = max(0.0, q_u - q_eff)
    q_all = q_u / inp.factor_of_safety
    q_all_net = q_net_u / inp.factor_of_safety
    Q_u = q_u * area
    Q_all = q_all * area
    unit_suffix = "kN/m" if is_strip else "kN"

    sb.add_step(
        title="Net Ultimate, Allowable Pressures & Total Loads (Sec. 3.4)",
        formula_latex=(
            r"q_{\text{net}(u)} = q_u - q,\quad q_{\text{all}} = \frac{q_u}{\text{FS}},\quad "
            r"q_{\text{all(net)}} = \frac{q_u - q}{\text{FS}},\quad Q_{\text{all}} = q_{\text{all}} A"
        ),
        substitution_latex=(
            rf"q_{{\text{{net}}(u)}} = {q_u:.2f} - {q_eff:.2f} = {q_net_u:.2f}\,\text{{kPa}},\ "
            rf"q_{{\text{{all}}}} = \frac{{{q_u:.2f}}}{{{inp.factor_of_safety:.2f}}} = {q_all:.2f}\,\text{{kPa}},\ "
            rf"Q_{{\text{{all}}}} = ({q_all:.2f})({area:.3f}) = {Q_all:.2f}\,\text{{{unit_suffix}}}"
        ),
        result_text=f"q_all = {q_all:.2f} kPa, Q_all = {Q_all:.2f} {unit_suffix}",
    )

    sb.add_result("Gross Ultimate Bearing Capacity (q_u)", f"{q_u:.2f} kPa")
    sb.add_result("Net Ultimate Bearing Capacity (q_net(u))", f"{q_net_u:.2f} kPa")
    sb.add_result("Gross Allowable Bearing Capacity (q_all)", f"{q_all:.2f} kPa")
    sb.add_result("Net Allowable Bearing Capacity (q_all(net))", f"{q_all_net:.2f} kPa")
    sb.add_result("Ultimate Load Capacity (Q_u)", f"{Q_u:.2f} {unit_suffix}")
    sb.add_result("Allowable Load Capacity (Q_all)", f"{Q_all:.2f} {unit_suffix}")
    sb.add_warnings(warnings)

    return BearingCapacityResult(
        q_u=q_u,
        q_net_u=q_net_u,
        q_all=q_all,
        q_all_net=q_all_net,
        Q_u=Q_u,
        Q_all=Q_all,
        is_per_unit_length=is_strip,
        area=area,
        effective_q=q_eff,
        effective_gamma=gamma_eff,
        gwt_case=gwt_case,
        Nc=nc,
        Nq=nq,
        Ngamma=ng,
        shape_factors=shape_factors,
        depth_factors=depth_factors,
        inclination_factors=incl_factors,
        warnings=warnings,
        report=sb.build(),
    )


def solve_square_footing_width_for_load(
    target_Q_all_kN: float,
    depth_Df: float,
    gamma: float,
    gamma_sat: float | None,
    cohesion_c: float,
    phi_deg: float,
    factor_of_safety: float = 3.0,
    gwt_depth_m: float | None = None,
    method: BearingCapacityMethod = BearingCapacityMethod.DAS_GENERAL,
) -> float:
    """Solve for square footing width B (m) such that Q_all(B) = target_Q_all_kN (e.g., Ex. 3.3)."""
    validate_positive("Target allowable load Q_all", target_Q_all_kN)

    def residual(b_val: float) -> float:
        res = compute_general_bearing_capacity(
            BearingCapacityInput(
                method=method,
                shape=FoundationShape.SQUARE,
                width_B=b_val,
                length_L=b_val,
                depth_Df=depth_Df,
                gamma=gamma,
                gamma_sat=gamma_sat,
                cohesion_c=cohesion_c,
                phi_deg=phi_deg,
                factor_of_safety=factor_of_safety,
                gwt_depth_m=gwt_depth_m,
            )
        )
        return res.Q_all - target_Q_all_kN

    return float(brentq(residual, 0.1, 30.0, xtol=1e-5))


# ---------------------------------------------------------------------------
# Module B.1: Shallow Foundation on Top of a Slope (Digit 7, Das Sec. 4.6)
# ---------------------------------------------------------------------------

def compute_slope_bearing_capacity(inp: SlopeBearingInput) -> SlopeBearingResult:
    """Compute ultimate and allowable bearing capacity of a strip footing on top of a slope."""
    validate_positive("Foundation width B", inp.width_B)
    validate_non_negative("Embedment depth Df", inp.depth_Df)
    validate_non_negative("Setback distance b", inp.setback_b)
    validate_positive("Slope height H", inp.slope_height_H)
    validate_non_negative("Slope angle beta", inp.slope_angle_beta_deg)
    validate_positive("Soil unit weight gamma", inp.gamma)
    validate_non_negative("Cohesion c", inp.cohesion_c)
    validate_non_negative("Friction angle phi'", inp.phi_deg)
    validate_positive("Factor of safety FS", inp.factor_of_safety)

    is_cohesive = inp.phi_deg == 0.0 and inp.cohesion_c > 0.0
    is_granular = inp.cohesion_c == 0.0 and inp.phi_deg > 0.0
    if not (is_cohesive or is_granular):
        raise ValueError(
            "Conflict Isolation (Note 11 / Das Sec. 4.6): Slope bearing capacity charts are strictly "
            "formulated for EITHER purely cohesive clay (phi = 0, c > 0 -> Fig. 4.16) OR purely granular sand "
            "(c' = 0, phi' > 0 -> Fig. 4.15 / Figs. 4.18-4.20). General c-phi slope interpolation is excluded."
        )

    if inp.method == SlopeMethod.GRAHAM_1988 and is_cohesive:
        raise ValueError(
            "Graham, Andrews & Shields (1988) stress-characteristics charts (Figs. 4.18-4.20) apply strictly "
            "to granular soils (c' = 0, phi' > 0). Select Meyerhof (1957) for cohesive clay slopes."
        )

    df_over_b = inp.depth_Df / inp.width_B
    b_over_B = inp.setback_b / inp.width_B

    method_name = (
        "Meyerhof (1957) Slope Bearing Capacity (Das Sec. 4.6)"
        if inp.method == SlopeMethod.MEYERHOF_1957
        else "Graham, Andrews & Shields (1988) Stress Characteristics (Das Sec. 4.6)"
    )

    sb = StepBuilder(
        module_name="Module B.1: Bearing Capacity of Foundation on Top of a Slope",
        method_name=method_name,
        inputs_summary={
            "Method": inp.method.value,
            "Soil Type": "Cohesive clay (phi=0)" if is_cohesive else "Granular sand (c'=0)",
            "Continuous Footing Width B": f"{inp.width_B:.3f} m",
            "Embedment Depth Df": f"{inp.depth_Df:.3f} m (Df/B = {df_over_b:.3f})",
            "Setback Distance b": f"{inp.setback_b:.3f} m (b/B = {b_over_B:.3f})",
            "Slope Height H": f"{inp.slope_height_H:.3f} m",
            "Slope Angle beta": f"{inp.slope_angle_beta_deg:.2f} deg",
            "Unit Weight gamma": f"{inp.gamma:.3f} kN/m^3",
            "Cohesion c": f"{inp.cohesion_c:.2f} kPa",
            "Friction Angle phi'": f"{inp.phi_deg:.2f} deg",
            "Factor of Safety FS": f"{inp.factor_of_safety:.2f}",
        },
    )

    warnings: list[str] = []
    ns_val: float | None = None

    if is_cohesive:
        if inp.width_B < inp.slope_height_H:
            ns_val = 0.0
            b_ref = b_over_B
            b_ref_label = "b/B"
            ns_note = f"Since B ({inp.width_B:.3f} m) < H ({inp.slope_height_H:.3f} m), Das Sec. 4.6 sets Ns = 0 and uses b/B."
        else:
            ns_val = (inp.gamma * inp.slope_height_H) / inp.cohesion_c
            b_ref = inp.setback_b / inp.slope_height_H
            b_ref_label = "b/H"
            ns_note = (
                f"Since B ({inp.width_B:.3f} m) >= H ({inp.slope_height_H:.3f} m), "
                f"Ns = gamma*H/c = {ns_val:.3f} and b/H = {b_ref:.3f}."
            )

        ncq, chart_w = lookup_meyerhof_slope_ncq(ns_val, inp.slope_angle_beta_deg, df_over_b, b_ref)
        warnings.extend(chart_w)
        factor_name = "N_cq"
        factor_val = ncq
        q_u = inp.cohesion_c * ncq

        sb.add_step(
            title="Stability Number Ns & Chart Ratio (Das Eq. 4.40)",
            formula_latex=r"N_s = \frac{\gamma H}{c}\ \text{if } B \ge H,\ \text{else } N_s = 0",
            substitution_latex=rf"N_s = {ns_val:.3f},\quad \frac{{D_f}}{{B}} = {df_over_b:.3f},\quad {b_ref_label} = {b_ref:.3f}",
            result_text=f"Ns = {ns_val:.3f}, {b_ref_label} = {b_ref:.3f}",
            explanation=ns_note,
        )
        sb.add_step(
            title="Meyerhof Cohesive Slope Factor N_cq (Digitized Fig. 4.16) & q_u (Eq. 4.39)",
            formula_latex=r"q_u = c \, N_{cq}",
            substitution_latex=rf"N_{{cq}} = {ncq:.3f} \Rightarrow q_u = ({inp.cohesion_c:.2f})({ncq:.3f}) = {q_u:.2f}\,\text{{kPa}}",
            result_text=f"N_cq = {ncq:.3f}, q_u = {q_u:.2f} kPa",
        )
        sb.add_reference("Braja M. Das (SI 7th Ed.), Sec. 4.6, Eqs. (4.39)-(4.40), Fig. 4.16")

    else:
        if inp.method == SlopeMethod.MEYERHOF_1957:
            nyq, chart_w = lookup_meyerhof_slope_nyq(
                inp.phi_deg, inp.slope_angle_beta_deg, df_over_b, b_over_B
            )
            fig_ref = "Fig. 4.15"
            sb.add_reference("Braja M. Das (SI 7th Ed.), Sec. 4.6, Eq. (4.38), Fig. 4.15")
        else:
            nyq, chart_w = lookup_graham_slope_nyq(
                inp.phi_deg, inp.slope_angle_beta_deg, df_over_b, b_over_B
            )
            fig_ref = "Figs. 4.18-4.20"
            sb.add_reference("Graham, Andrews & Shields (1988); Das Sec. 4.6, Eq. (4.38), Figs. 4.18-4.20")

        warnings.extend(chart_w)
        factor_name = "N_gamma_q"
        factor_val = nyq
        q_u = 0.5 * inp.gamma * inp.width_B * nyq

        sb.add_step(
            title=f"Granular Slope Factor N_gamma_q (Digitized {fig_ref}) & q_u (Eq. 4.38)",
            formula_latex=r"q_u = \frac{1}{2}\gamma B N_{\gamma q}",
            substitution_latex=(
                rf"\frac{{D_f}}{{B}}={df_over_b:.3f},\ \frac{{b}}{{B}}={b_over_B:.3f},\ "
                rf"N_{{\gamma q}} = {nyq:.2f} \Rightarrow "
                rf"q_u = 0.5({inp.gamma:.2f})({inp.width_B:.3f})({nyq:.2f}) = {q_u:.2f}\,\text{{kPa}}"
            ),
            result_text=f"N_gamma_q = {nyq:.2f}, q_u = {q_u:.2f} kPa",
        )

    q_all = q_u / inp.factor_of_safety
    Q_u_per_m = q_u * inp.width_B
    Q_all_per_m = q_all * inp.width_B

    sb.add_step(
        title="Allowable Bearing Pressure & Load per Unit Length",
        formula_latex=r"q_{\text{all}} = \frac{q_u}{\text{FS}},\quad Q_{\text{all}} = q_{\text{all}} B",
        substitution_latex=(
            rf"q_{{\text{{all}}}} = \frac{{{q_u:.2f}}}{{{inp.factor_of_safety:.2f}}} = {q_all:.2f}\,\text{{kPa}},\quad "
            rf"Q_{{\text{{all}}}} = ({q_all:.2f})({inp.width_B:.3f}) = {Q_all_per_m:.2f}\,\text{{kN/m}}"
        ),
        result_text=f"q_all = {q_all:.2f} kPa, Q_all = {Q_all_per_m:.2f} kN/m",
    )

    sb.add_assumption(
        "Das Sec. 4.6 slope formulations apply to continuous (strip) foundations under vertical concentric load without GWT seepage."
    )
    sb.add_result(f"Slope Factor ({factor_name})", f"{factor_val:.3f}")
    sb.add_result("Ultimate Bearing Capacity (q_u)", f"{q_u:.2f} kPa")
    sb.add_result("Allowable Bearing Capacity (q_all)", f"{q_all:.2f} kPa")
    sb.add_result("Ultimate Load per Unit Length (Q_u)", f"{Q_u_per_m:.2f} kN/m")
    sb.add_result("Allowable Load per Unit Length (Q_all)", f"{Q_all_per_m:.2f} kN/m")
    sb.add_warnings(warnings)

    return SlopeBearingResult(
        q_u=q_u,
        q_all=q_all,
        Q_u_per_m=Q_u_per_m,
        Q_all_per_m=Q_all_per_m,
        factor_name=factor_name,
        factor_value=factor_val,
        stability_number_Ns=ns_val,
        warnings=warnings,
        report=sb.build(),
    )


# ---------------------------------------------------------------------------
# Module B.2: Uplift Capacity of Shallow Foundations (Bonus +10%, Das Sec. 4.10)
# ---------------------------------------------------------------------------

def compute_uplift_capacity(inp: UpliftInput) -> UpliftResult:
    """Compute ultimate and allowable uplift capacity in granular or cohesive soils."""
    if inp.shape == FoundationShape.STRIP:
        raise ValueError(
            "Das Sec. 4.10 uplift equations (4.53)-(4.63) are formulated for circular, square, and rectangular foundations."
        )
    validate_positive("Foundation width/diameter B", inp.width_B)
    validate_positive("Embedment depth Df", inp.depth_Df)
    validate_positive("Unit weight gamma", inp.gamma)
    validate_positive("Factor of safety FS", inp.factor_of_safety)

    B, L_eff, area, _ = resolve_plan_dimensions(inp.shape, inp.width_B, inp.length_L)
    df_over_b = inp.depth_Df / B

    sb = StepBuilder(
        module_name="Module B.2: Uplift Capacity of Shallow Foundations (Bonus +10%)",
        method_name=(
            "Meyerhof & Adams (1968) / Das & Seeley (1975) Granular Uplift"
            if inp.soil_type == UpliftSoilType.GRANULAR
            else "Das (1978/1980) Cohesive Uplift Method"
        ),
        inputs_summary={
            "Soil Type": inp.soil_type.value,
            "Shape": inp.shape.value,
            "Width / Diameter B": f"{B:.3f} m",
            "Length L": f"{L_eff:.3f} m",
            "Plan Area A": f"{area:.3f} m^2",
            "Embedment Depth Df": f"{inp.depth_Df:.3f} m (Df/B = {df_over_b:.3f})",
            "Soil Unit Weight gamma": f"{inp.gamma:.3f} kN/m^3",
            "Friction Angle phi'": f"{inp.phi_deg:.2f} deg" if inp.soil_type == UpliftSoilType.GRANULAR else "0 deg (undrained)",
            "Undrained Cohesion cu": f"{inp.cohesion_cu:.2f} kPa" if inp.soil_type == UpliftSoilType.COHESIVE else "0 kPa",
            "Factor of Safety FS": f"{inp.factor_of_safety:.2f}",
        },
    )
    warnings: list[str] = []
    extra: dict[str, float] = {}

    if inp.soil_type == UpliftSoilType.GRANULAR:
        validate_positive("Friction angle phi' (granular uplift)", inp.phi_deg)
        ku, m_coef, df_cr_sq, tbl_w = lookup_uplift_granular_params(inp.phi_deg)
        warnings.extend(tbl_w)

        if inp.shape in (FoundationShape.CIRCULAR, FoundationShape.SQUARE):
            df_cr = df_cr_sq
        else:
            df_cr = df_cr_sq * min(0.133 * (L_eff / B) + 0.867, 1.4)

        is_deep = df_over_b > df_cr
        df_b_eff = min(df_over_b, df_cr)
        tan_p = math.tan(math.radians(inp.phi_deg))

        if inp.shape in (FoundationShape.CIRCULAR, FoundationShape.SQUARE):
            fq = 1.0 + 2.0 * (1.0 + m_coef * df_b_eff) * df_b_eff * ku * tan_p
            eq_tex = r"F_q = 1 + 2\left[1 + m\left(\frac{D_f}{B}\right)_{\text{eff}}\right]\left(\frac{D_f}{B}\right)_{\text{eff}} K_u \tan\phi'"
        else:
            fq = 1.0 + ((1.0 + 2.0 * m_coef * df_b_eff) * (B / L_eff) + 1.0) * df_b_eff * ku * tan_p
            eq_tex = r"F_q = 1 + \left\{\left[1 + 2m\left(\frac{D_f}{B}\right)_{\text{eff}}\right]\left(\frac{B}{L}\right) + 1\right\}\left(\frac{D_f}{B}\right)_{\text{eff}} K_u \tan\phi'"

        Q_u = fq * area * inp.gamma * inp.depth_Df
        breakout = fq
        extra = {"Ku": ku, "m": m_coef, "Df_B_cr_square": df_cr_sq, "Df_B_eff": df_b_eff}

        sb.add_step(
            title="Table 4.3 Parameters & Critical Embedment Check (Eq. 4.55)",
            formula_latex=r"\left(\frac{D_f}{B}\right)_{\text{cr-rect}} = \left(\frac{D_f}{B}\right)_{\text{cr-sq}}\min\!\left(0.133\frac{L}{B}+0.867,\,1.4\right)",
            substitution_latex=(
                rf"K_u={ku:.3f},\ m={m_coef:.3f},\ (D_f/B)_{{\text{{cr}}}}={df_cr:.3f},\ "
                rf"D_f/B={df_over_b:.3f} \Rightarrow \text{{{'Deep' if is_deep else 'Shallow'} foundation}}"
            ),
            result_text=f"Ku = {ku:.3f}, m = {m_coef:.3f}, (Df/B)cr = {df_cr:.3f}",
        )
        sb.add_step(
            title="Breakout Factor F_q & Ultimate Uplift Capacity Q_u (Eqs. 4.52-4.54)",
            formula_latex=eq_tex + r",\quad Q_u = F_q A \gamma D_f",
            substitution_latex=(
                rf"F_q = {fq:.3f} \Rightarrow "
                rf"Q_u = ({fq:.3f})({area:.3f})({inp.gamma:.2f})({inp.depth_Df:.3f}) = {Q_u:.2f}\,\text{{kN}}"
            ),
            result_text=f"F_q = {fq:.3f}, Q_u = {Q_u:.2f} kN",
        )
        sb.add_reference("Braja M. Das (SI 7th Ed.), Sec. 4.10, Eqs. (4.52)-(4.55), Table 4.3")

    else:
        validate_positive("Undrained cohesion cu (cohesive uplift)", inp.cohesion_cu)
        df_cr_sq = min(0.107 * inp.cohesion_cu + 2.5, 7.0)
        if inp.shape in (FoundationShape.CIRCULAR, FoundationShape.SQUARE):
            df_cr = df_cr_sq
        else:
            df_cr = df_cr_sq * min(0.73 + 0.27 * (L_eff / B), 1.55)

        fc_star = 7.56 + 1.44 * (B / L_eff)
        is_deep = df_over_b > df_cr

        if is_deep:
            alpha_p = 1.0
            beta_p = 1.0
            fc = fc_star
            Q_u = area * (fc_star * inp.cohesion_cu + inp.gamma * inp.depth_Df)
        else:
            alpha_p = df_over_b / df_cr
            beta_p, fig_w = lookup_uplift_beta_prime(alpha_p, curve=inp.cohesive_curve)
            warnings.extend(fig_w)
            fc = beta_p * fc_star
            Q_u = area * (fc * inp.cohesion_cu + inp.gamma * inp.depth_Df)

        breakout = fc
        extra = {"Df_B_cr_square": df_cr_sq, "Fc_star": fc_star, "alpha_prime": alpha_p, "beta_prime": beta_p}

        sb.add_step(
            title="Critical Embedment Ratio (Eqs. 4.57-4.58) & Deep Breakout Factor $F_c^*$ (Eq. 4.61)",
            formula_latex=(
                r"\left(\frac{D_f}{B}\right)_{\text{cr-sq}} = \min(0.107 c_u + 2.5,\,7),\quad "
                r"F_c^* = 7.56 + 1.44\left(\frac{B}{L}\right)"
            ),
            substitution_latex=(
                rf"(D_f/B)_{{\text{{cr-sq}}}}={df_cr_sq:.3f},\ (D_f/B)_{{\text{{cr}}}}={df_cr:.3f},\ "
                rf"F_c^*={fc_star:.3f},\ D_f/B={df_over_b:.3f}"
            ),
            result_text=f"(Df/B)cr = {df_cr:.3f}, Fc* = {fc_star:.3f} ({'Deep' if is_deep else 'Shallow'})",
        )
        sb.add_step(
            title="Breakout Factor F_c & Ultimate Uplift Capacity Q_u (Eqs. 4.59-4.63, Fig. 4.29)",
            formula_latex=r"\alpha'=\frac{D_f/B}{(D_f/B)_{\text{cr}}},\ \beta'=\frac{F_c}{F_c^*},\ Q_u = A\left(\beta' F_c^* c_u + \gamma D_f\right)",
            substitution_latex=(
                rf"\alpha'={alpha_p:.4f},\ \beta'={beta_p:.4f} \Rightarrow F_c={fc:.3f},\ "
                rf"Q_u = ({area:.3f})[({fc:.3f})({inp.cohesion_cu:.2f}) + ({inp.gamma:.2f})({inp.depth_Df:.3f})] = {Q_u:.2f}\,\text{{kN}}"
            ),
            result_text=f"F_c = {fc:.3f}, Q_u = {Q_u:.2f} kN",
        )
        sb.add_reference("Braja M. Das (SI 7th Ed.), Sec. 4.10, Eqs. (4.56)-(4.63), Fig. 4.29")

    Q_all = Q_u / inp.factor_of_safety
    q_u_equiv = Q_u / area
    q_all_equiv = Q_all / area

    sb.add_step(
        title="Allowable Uplift Capacity",
        formula_latex=r"Q_{\text{all}} = \frac{Q_u}{\text{FS}}",
        substitution_latex=rf"Q_{{\text{{all}}}} = \frac{{{Q_u:.2f}}}{{{inp.factor_of_safety:.2f}}} = {Q_all:.2f}\,\text{{kN}}",
        result_text=f"Q_all = {Q_all:.2f} kN",
    )

    sb.add_result("Ultimate Uplift Capacity (Q_u)", f"{Q_u:.2f} kN")
    sb.add_result("Allowable Uplift Capacity (Q_all)", f"{Q_all:.2f} kN")
    sb.add_result("Equivalent Uplift Stress (q_u = Q_u/A)", f"{q_u_equiv:.2f} kPa")
    sb.add_result("Allowable Equivalent Uplift Stress (q_all)", f"{q_all_equiv:.2f} kPa")
    sb.add_warnings(warnings)

    return UpliftResult(
        Q_u=Q_u,
        Q_all=Q_all,
        q_u_equiv=q_u_equiv,
        q_all_equiv=q_all_equiv,
        area=area,
        df_over_b=df_over_b,
        df_over_b_cr=df_cr,
        is_deep=is_deep,
        breakout_factor=breakout,
        extra_params=extra,
        warnings=warnings,
        report=sb.build(),
    )
