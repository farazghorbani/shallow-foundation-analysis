"""Elastic and primary consolidation settlement solvers (Modules C & D).

Strict adherence to Braja M. Das, Principles of Foundation Engineering (SI 7th Ed.):
- Sec. 1.14 & Sec. 5.15: Single-layer primary consolidation settlement (Eqs. 1.59-1.65, 5.81-5.84)
- Sec. 5.11: Mayne & Poulos (1999) elastic settlement (Eqs. 5.43-5.48, digitized Fig. 5.18,
  with corrected Eq. 5.47 denominator constant 4.6 instead of 46)
- Sec. 5.12: Schmertmann et al. (1978) strain influence factor method (Eqs. 5.49-5.56)
- Sec. 5.13: Burland & Burbidge (1985) settlement on sand (Eqs. 5.63-5.66, Table 5.12,
  with original B&B 1985 single 1/3 OC reduction convention documented)
"""

from __future__ import annotations

import math

from src.chart_data import lookup_mayne_poulos_ig
from src.explanations import StepBuilder
from src.models import (
    BurlandBurbidgeInput,
    BurlandBurbidgeResult,
    BurlandN60Trend,
    BurlandSandState,
    ConsolidationCase,
    ConsolidationInput,
    ConsolidationResult,
    FoundationShape,
    MaynePoulosInput,
    MaynePoulosResult,
    SchmertmannInput,
    SchmertmannLayer,
    SchmertmannResult,
    SchmertmannSublayerRow,
    resolve_plan_dimensions,
    validate_non_negative,
    validate_positive,
)


# ---------------------------------------------------------------------------
# Module C.1: Mayne & Poulos (1999) Improved Elastic Settlement (Digit 7)
# ---------------------------------------------------------------------------

def compute_mayne_poulos_settlement(inp: MaynePoulosInput) -> MaynePoulosResult:
    """Compute elastic settlement below center of foundation via Mayne & Poulos (1999)."""
    if inp.shape == FoundationShape.STRIP:
        raise ValueError(
            "Mayne & Poulos (1999) uses equivalent diameter Be = sqrt(4*B*L/pi) (Eq. 5.43) and requires "
            "finite footing length L. Use Schmertmann or Burland & Burbidge for continuous strip footings."
        )

    validate_positive("Width / Diameter B", inp.width_B)
    validate_non_negative("Embedment depth Df", inp.depth_Df)
    validate_positive("Foundation thickness t", inp.thickness_t)
    validate_non_negative("Applied pressure q_o", inp.applied_pressure_qo)
    validate_positive("Foundation modulus Ef", inp.footing_modulus_Ef)
    validate_positive("Soil surface modulus Eo", inp.soil_modulus_Eo)
    validate_positive("Modulus gradient k", inp.modulus_gradient_k)
    validate_positive("Compressible layer thickness H", inp.compressible_thickness_H)
    if not (0.0 <= inp.poisson_ratio_mu <= 0.5):
        raise ValueError(f"Poisson's ratio mu_s must lie in [0, 0.5]; got {inp.poisson_ratio_mu}.")

    B, L_eff, _, _ = resolve_plan_dimensions(inp.shape, inp.width_B, inp.length_L)
    if inp.shape == FoundationShape.CIRCULAR:
        be = B
        be_formula = r"B_e = B"
        be_sub = rf"B_e = {B:.3f}\,\text{{m}}"
    else:
        be = math.sqrt((4.0 * B * L_eff) / math.pi)
        be_formula = r"B_e = \sqrt{\frac{4BL}{\pi}}"
        be_sub = rf"B_e = \sqrt{{\frac{{4({B:.3f})({L_eff:.3f})}}{{\pi}}}} = {be:.4f}\,\text{{m}}"

    beta = inp.soil_modulus_Eo / (inp.modulus_gradient_k * be)
    h_over_be = inp.compressible_thickness_H / be

    warnings: list[str] = []
    ig, fig_w = lookup_mayne_poulos_ig(beta, h_over_be)
    warnings.extend(fig_w)

    # Eq. (5.47): Flexibility factor K_F and rigidity correction I_F (4.6 denominator constant!)
    kf = (inp.footing_modulus_Ef / (inp.soil_modulus_Eo + 0.5 * be * inp.modulus_gradient_k)) * (
        (2.0 * inp.thickness_t / be) ** 3
    )
    i_f = (math.pi / 4.0) + 1.0 / (4.6 + 10.0 * kf)

    # Eq. (5.48): Embedment correction I_E
    if inp.depth_Df == 0.0:
        i_e = 1.0
    else:
        i_e = 1.0 - 1.0 / (
            3.5 * math.exp(1.22 * inp.poisson_ratio_mu - 0.4) * ((be / inp.depth_Df) + 1.6)
        )

    # Eq. (5.46): Elastic settlement S_e (m -> mm)
    se_m = ((inp.applied_pressure_qo * be * ig * i_f * i_e) / inp.soil_modulus_Eo) * (
        1.0 - inp.poisson_ratio_mu ** 2
    )
    se_mm = se_m * 1000.0

    sb = StepBuilder(
        module_name="Module C.1: Elastic Settlement — Mayne & Poulos (1999)",
        method_name="Mayne & Poulos (1999) Improved Equation (Das Sec. 5.11)",
        inputs_summary={
            "Shape": inp.shape.value,
            "Width / Diameter B": f"{B:.3f} m",
            "Length L": f"{L_eff:.3f} m",
            "Depth Df": f"{inp.depth_Df:.3f} m",
            "Footing Thickness t": f"{inp.thickness_t:.3f} m",
            "Applied Pressure q_o": f"{inp.applied_pressure_qo:.2f} kPa",
            "Footing Modulus Ef": f"{inp.footing_modulus_Ef:.2e} kPa",
            "Soil Modulus Eo": f"{inp.soil_modulus_Eo:.2f} kPa",
            "Modulus Gradient k": f"{inp.modulus_gradient_k:.2f} kPa/m",
            "Poisson's Ratio mu_s": f"{inp.poisson_ratio_mu:.3f}",
            "Compressible Thickness H": f"{inp.compressible_thickness_H:.3f} m",
        },
    )

    sb.add_step(
        title="Equivalent Diameter B_e & Dimensionless Ratios (Eqs. 5.43-5.45)",
        formula_latex=be_formula + r",\quad \beta = \frac{E_o}{k B_e},\quad \frac{H}{B_e}",
        substitution_latex=(
            be_sub
            + rf",\quad \beta = \frac{{{inp.soil_modulus_Eo:.2f}}}{{({inp.modulus_gradient_k:.2f})({be:.3f})}} = {beta:.3f}"
            + rf",\quad \frac{{H}}{{B_e}} = \frac{{{inp.compressible_thickness_H:.3f}}}{{{be:.3f}}} = {h_over_be:.3f}"
        ),
        result_text=f"Be = {be:.3f} m, beta = {beta:.3f}, H/Be = {h_over_be:.3f}",
    )
    sb.add_step(
        title="Modulus Depth Factor I_G (Digitized Fig. 5.18)",
        formula_latex=r"I_G = f\!\left(\beta = \frac{E_o}{k B_e},\, \frac{H}{B_e}\right)",
        substitution_latex=rf"I_G(\beta={beta:.3f},\ H/B_e={h_over_be:.3f}) = {ig:.4f}",
        result_text=f"I_G = {ig:.4f}",
    )
    sb.add_step(
        title="Rigidity Correction Factor I_F (Eq. 5.47, corrected constant 4.6)",
        formula_latex=(
            r"K_F = \left(\frac{E_f}{E_o + \frac{B_e}{2}k}\right)\left(\frac{2t}{B_e}\right)^3,\quad "
            r"I_F = \frac{\pi}{4} + \frac{1}{4.6 + 10 K_F}"
        ),
        substitution_latex=rf"K_F = {kf:.4f} \Rightarrow I_F = \frac{{\pi}}{{4}} + \frac{{1}}{{4.6 + 10({kf:.4f})}} = {i_f:.4f}",
        result_text=f"K_F = {kf:.4f}, I_F = {i_f:.4f}",
    )
    sb.add_step(
        title="Embedment Correction Factor I_E (Eq. 5.48)",
        formula_latex=r"I_E = 1 - \frac{1}{3.5\exp(1.22\mu_s - 0.4)\left(\frac{B_e}{D_f} + 1.6\right)}",
        substitution_latex=(
            rf"I_E = {i_e:.4f}"
            if inp.depth_Df == 0.0
            else rf"I_E = 1 - \frac{{1}}{{3.5\exp(1.22({inp.poisson_ratio_mu:.3f})-0.4)\left(\frac{{{be:.3f}}}{{{inp.depth_Df:.3f}}}+1.6\right)}} = {i_e:.4f}"
        ),
        result_text=f"I_E = {i_e:.4f}",
    )
    sb.add_step(
        title="Elastic Settlement S_e (Eq. 5.46)",
        formula_latex=r"S_e = \frac{q_o B_e I_G I_F I_E}{E_o}(1 - \mu_s^2)",
        substitution_latex=(
            rf"S_e = \frac{{({inp.applied_pressure_qo:.2f})({be:.3f})({ig:.4f})({i_f:.4f})({i_e:.4f})}}{{{inp.soil_modulus_Eo:.2f}}}"
            rf"(1 - {inp.poisson_ratio_mu:.3f}^2) = {se_m:.5f}\,\text{{m}} = {se_mm:.2f}\,\text{{mm}}"
        ),
        result_text=f"S_e = {se_mm:.2f} mm ({se_m:.5f} m)",
    )

    sb.add_assumption("Eq. (5.47) uses the physically exact Mayne & Poulos constant 4.6 (not 46 OCR misprint).")
    sb.add_result("Equivalent Diameter (Be)", f"{be:.3f} m")
    sb.add_result("Modulus Ratio (beta)", f"{beta:.3f}")
    sb.add_result("Influence Factor (I_G)", f"{ig:.4f}")
    sb.add_result("Rigidity Factor (I_F)", f"{i_f:.4f}")
    sb.add_result("Embedment Factor (I_E)", f"{i_e:.4f}")
    sb.add_result("Elastic Settlement (S_e)", f"{se_mm:.2f} mm")
    sb.add_warnings(warnings)
    sb.add_reference("Braja M. Das (SI 7th Ed.), Sec. 5.11, Eqs. (5.43)-(5.48), Fig. 5.18")

    return MaynePoulosResult(
        settlement_m=se_m,
        settlement_mm=se_mm,
        Be=be,
        beta=beta,
        H_over_Be=h_over_be,
        IG=ig,
        KF=kf,
        IF=i_f,
        IE=i_e,
        warnings=warnings,
        report=sb.build(),
    )


# ---------------------------------------------------------------------------
# Module C.2: Schmertmann et al. (1978) Strain Influence Factor Method
# ---------------------------------------------------------------------------

def _effective_vertical_stress(
    depth_below_gs: float,
    gamma: float,
    gamma_sat: float | None,
    gwt_depth_m: float | None,
    gamma_w: float,
) -> float:
    """Compute effective vertical stress sigma'_v at depth_below_gs (m)."""
    if gwt_depth_m is None or depth_below_gs <= gwt_depth_m:
        return gamma * depth_below_gs
    if gamma_sat is None:
        raise ValueError("Saturated unit weight gamma_sat is required when GWT lies above z1.")
    if gamma_sat <= gamma_w:
        raise ValueError(f"gamma_sat ({gamma_sat}) must exceed gamma_w ({gamma_w}).")
    gamma_sub = gamma_sat - gamma_w
    return gamma * gwt_depth_m + gamma_sub * (depth_below_gs - gwt_depth_m)


def _layer_es_value(layer: SchmertmannLayer, l_over_b: float) -> float:
    """Resolve layer Es (kPa) from direct Es_kpa or cone resistance qc_kpa (Eqs. 5.54-5.56)."""
    if layer.Es_kpa is not None:
        validate_positive("Layer modulus Es", layer.Es_kpa)
        return layer.Es_kpa
    if layer.qc_kpa is not None:
        validate_positive("Layer cone resistance qc", layer.qc_kpa)
        # Eq. (5.56): Terzaghi et al. (1996), capped at L/B = 10 -> 3.5*qc (Eq. 5.55)
        lb_capped = min(max(l_over_b, 1.0), 10.0)
        multiplier = 2.5 * (1.0 + 0.4 * math.log10(lb_capped))
        return multiplier * layer.qc_kpa
    raise ValueError("Each SchmertmannLayer must provide either Es_kpa or qc_kpa.")


def compute_schmertmann_settlement(inp: SchmertmannInput) -> SchmertmannResult:
    """Compute elastic settlement on granular soil via Schmertmann et al. (1978)."""
    validate_positive("Width B", inp.width_B)
    validate_non_negative("Embedment depth Df", inp.depth_Df)
    validate_positive("Unit weight gamma", inp.gamma)
    validate_non_negative("Applied pressure q_bar", inp.applied_pressure_qbar)
    if inp.creep_time_years <= 0.0:
        raise ValueError("Creep time (years) must be positive (> 0).")
    if not inp.layers:
        raise ValueError("At least one soil layer must be provided for Schmertmann settlement.")

    B, L_eff, _, is_strip = resolve_plan_dimensions(inp.shape, inp.width_B, inp.length_L)
    l_over_b = 10.0 if is_strip else min(L_eff / B, 10.0)
    lb_clamped = max(1.0, l_over_b)

    # Salgado (2008) interpolation Eqs. (5.51)-(5.53)
    iz0 = min(0.2, 0.1 + 0.0111 * (lb_clamped - 1.0))
    z1 = B * min(1.0, 0.5 + 0.0555 * (lb_clamped - 1.0))
    z2 = B * min(4.0, 2.0 + 0.222 * (lb_clamped - 1.0))

    q_overburden = _effective_vertical_stress(
        inp.depth_Df, inp.gamma, inp.gamma_sat, inp.gwt_depth_m, inp.gamma_w
    )
    qz1_eff = _effective_vertical_stress(
        inp.depth_Df + z1, inp.gamma, inp.gamma_sat, inp.gwt_depth_m, inp.gamma_w
    )
    q_net = inp.applied_pressure_qbar - q_overburden

    warnings: list[str] = []
    if inp.creep_time_years < 0.1:
        warnings.append(
            f"Creep time t = {inp.creep_time_years:.3f} yr < 0.1 yr; C2 clamped to 1.0 (t = 0.1 yr)."
        )
        c2 = 1.0
    else:
        c2 = 1.0 + 0.2 * math.log10(inp.creep_time_years / 0.1)

    # Validate sorted contiguous layers covering [0, z2]
    sorted_layers = sorted(inp.layers, key=lambda lyr: lyr.z_top)
    if sorted_layers[0].z_top > 1e-6:
        raise ValueError(f"Schmertmann soil profile must start at z = 0 m; first layer starts at {sorted_layers[0].z_top} m.")
    for i in range(len(sorted_layers) - 1):
        if abs(sorted_layers[i].z_bottom - sorted_layers[i + 1].z_top) > 1e-6:
            raise ValueError(
                f"Discontinuity/gap between Schmertmann layers {i+1} (z_bottom={sorted_layers[i].z_bottom}) "
                f"and {i+2} (z_top={sorted_layers[i+1].z_top})."
            )
    if sorted_layers[-1].z_bottom + 1e-6 < z2:
        raise ValueError(
            f"Schmertmann layers end at z = {sorted_layers[-1].z_bottom:.3f} m, which is shallower than "
            f"influence depth z2 = {z2:.3f} m."
        )

    sb = StepBuilder(
        module_name="Module C.2: Elastic Settlement — Schmertmann et al. (1978)",
        method_name="Schmertmann et al. (1978) Strain Influence Factor Method (Das Sec. 5.12)",
        inputs_summary={
            "Shape": inp.shape.value,
            "Width B": f"{B:.3f} m",
            "Length L": "Infinite (strip, L/B>=10)" if is_strip else f"{L_eff:.3f} m (L/B={L_eff/B:.2f})",
            "Depth Df": f"{inp.depth_Df:.3f} m",
            "Unit Weight gamma": f"{inp.gamma:.2f} kN/m^3",
            "Applied Pressure q_bar": f"{inp.applied_pressure_qbar:.2f} kPa",
            "Creep Time t": f"{inp.creep_time_years:.2f} years",
            "Number of Soil Layers": str(len(sorted_layers)),
        },
    )

    if q_net <= 0.0:
        warnings.append(
            f"Applied gross pressure q_bar ({inp.applied_pressure_qbar:.2f} kPa) <= effective overburden "
            f"q ({q_overburden:.2f} kPa); net stress increase <= 0, elastic settlement is 0 mm."
        )
        sb.add_warnings(warnings)
        sb.add_result("Elastic Settlement (S_e)", "0.00 mm")
        return SchmertmannResult(
            settlement_m=0.0,
            settlement_mm=0.0,
            z1=z1,
            z2=z2,
            Iz0=iz0,
            Iz_peak=iz0,
            q_overburden=q_overburden,
            q_net=q_net,
            qz1_eff=qz1_eff,
            C1=1.0,
            C2=c2,
            sum_Iz_Es_dz=0.0,
            table_rows=[],
            warnings=warnings,
            report=sb.build(),
        )

    iz_peak = 0.5 + 0.1 * math.sqrt(q_net / qz1_eff)
    c1_raw = 1.0 - 0.5 * (q_overburden / q_net)
    if c1_raw < 0.5:
        warnings.append(f"Embedment correction C1 = {c1_raw:.3f} < 0.50; clamped to minimum 0.50 per Schmertmann (1978).")
        c1 = 0.5
    else:
        c1 = c1_raw

    # Collect all breakpoints inside [0, z2]
    bps = {0.0, round(z1, 8), round(z2, 8)}
    for lyr in sorted_layers:
        if 0.0 < lyr.z_top < z2:
            bps.add(round(lyr.z_top, 8))
        if 0.0 < lyr.z_bottom < z2:
            bps.add(round(lyr.z_bottom, 8))
    sorted_bps = sorted(bps)

    def eval_iz(z: float) -> float:
        if z <= z1:
            return iz0 + (iz_peak - iz0) * (z / z1)
        return iz_peak * max(0.0, (z2 - z) / (z2 - z1))

    def eval_es(z_mid: float) -> float:
        for lyr in sorted_layers:
            if lyr.z_top - 1e-8 <= z_mid <= lyr.z_bottom + 1e-8:
                return _layer_es_value(lyr, l_over_b)
        raise RuntimeError(f"Failed to locate layer for midpoint depth z={z_mid:.4f} m.")

    rows: list[SchmertmannSublayerRow] = []
    sum_term = 0.0
    for idx in range(len(sorted_bps) - 1):
        za, zb = sorted_bps[idx], sorted_bps[idx + 1]
        dz = zb - za
        if dz <= 1e-9:
            continue
        z_mid = 0.5 * (za + zb)
        es_val = eval_es(z_mid)
        iz_mid = eval_iz(z_mid)
        contrib = (iz_mid / es_val) * dz
        sum_term += contrib
        rows.append(
            SchmertmannSublayerRow(
                layer_index=len(rows) + 1,
                z_top=za,
                z_bottom=zb,
                delta_z=dz,
                z_mid=z_mid,
                Es_kpa=es_val,
                Iz_mid=iz_mid,
                Iz_over_Es_dz=contrib,
            )
        )

    se_m = c1 * c2 * q_net * sum_term
    se_mm = se_m * 1000.0

    sb.add_step(
        title="Strain Influence Diagram Key Depths & Ordinates (Eqs. 5.50-5.53)",
        formula_latex=(
            r"I_{z(0)} = 0.1 + 0.0111\left(\frac{L}{B}-1\right),\quad "
            r"\frac{z_1}{B} = 0.5 + 0.0555\left(\frac{L}{B}-1\right),\quad "
            r"\frac{z_2}{B} = 2 + 0.222\left(\frac{L}{B}-1\right),\quad "
            r"I_{z(m)} = 0.5 + 0.1\sqrt{\frac{\bar{q}-q}{q'_{z(1)}}}"
        ),
        substitution_latex=(
            rf"I_{{z(0)}}={iz0:.4f},\ z_1={z1:.3f}\,\text{{m}},\ z_2={z2:.3f}\,\text{{m}},\ "
            rf"q={q_overburden:.2f}\,\text{{kPa}},\ q'_{{{{z(1)}}}}={qz1_eff:.2f}\,\text{{kPa}} \Rightarrow "
            rf"I_{{z(m)}} = 0.5 + 0.1\sqrt{{\frac{{{q_net:.2f}}}{{{qz1_eff:.2f}}}}} = {iz_peak:.4f}"
        ),
        result_text=f"Iz(0) = {iz0:.4f}, z1 = {z1:.3f} m, z2 = {z2:.3f} m, Iz(m) = {iz_peak:.4f}",
    )
    sb.add_step(
        title="Sub-layer Numerical Integration (Table 5.11)",
        formula_latex=r"\sum_{i=1}^{n} \frac{I_{z(i)}}{E_{s(i)}} \Delta z_i",
        substitution_latex=(
            rf"\text{{{len(rows)} sub-layers split at }} z_1={z1:.3f}\,\text{{m, }} z_2={z2:.3f}\,\text{{m, and soil interfaces}} "
            rf"\Rightarrow \sum \frac{{I_z}}{{E_s}}\Delta z = {sum_term:.6e}\,\text{{m}}^3/\text{{kN}}"
        ),
        result_text=f"Sum(Iz/Es * dz) = {sum_term:.6e} m/kPa",
    )
    sb.add_step(
        title="Depth & Creep Correction Factors C1, C2 and Settlement S_e (Eq. 5.49)",
        formula_latex=r"C_1 = 1 - 0.5\left(\frac{q}{\bar{q}-q}\right),\quad C_2 = 1 + 0.2\log\!\left(\frac{t}{0.1}\right),\quad S_e = C_1 C_2 (\bar{q}-q)\sum \frac{I_z}{E_s}\Delta z",
        substitution_latex=(
            rf"C_1={c1:.4f},\ C_2={c2:.4f} \Rightarrow "
            rf"S_e = ({c1:.4f})({c2:.4f})({q_net:.2f})({sum_term:.6e}) = {se_m:.5f}\,\text{{m}} = {se_mm:.2f}\,\text{{mm}}"
        ),
        result_text=f"S_e = {se_mm:.2f} mm ({se_m:.5f} m)",
    )

    sb.add_result("Peak Depth z1", f"{z1:.3f} m")
    sb.add_result("Influence Depth z2", f"{z2:.3f} m")
    sb.add_result("Peak Strain Influence Factor Iz(m)", f"{iz_peak:.4f}")
    sb.add_result("Correction Factors (C1, C2)", f"({c1:.4f}, {c2:.4f})")
    sb.add_result("Elastic Settlement (S_e)", f"{se_mm:.2f} mm")
    sb.add_warnings(warnings)
    sb.add_reference("Braja M. Das (SI 7th Ed.), Sec. 5.12, Eqs. (5.49)-(5.56), Table 5.11")

    return SchmertmannResult(
        settlement_m=se_m,
        settlement_mm=se_mm,
        z1=z1,
        z2=z2,
        Iz0=iz0,
        Iz_peak=iz_peak,
        q_overburden=q_overburden,
        q_net=q_net,
        qz1_eff=qz1_eff,
        C1=c1,
        C2=c2,
        sum_Iz_Es_dz=sum_term,
        table_rows=rows,
        warnings=warnings,
        report=sb.build(),
    )


# ---------------------------------------------------------------------------
# Module C.3: Burland & Burbidge (1985) Settlement (Bonus +10%)
# ---------------------------------------------------------------------------

def compute_burland_burbidge_settlement(inp: BurlandBurbidgeInput) -> BurlandBurbidgeResult:
    """Compute elastic settlement on sand via Burland & Burbidge (1985) (Das Sec. 5.13)."""
    validate_positive("Width B", inp.width_B)
    validate_non_negative("Embedment depth Df", inp.depth_Df)
    validate_non_negative("Net pressure q_net", inp.net_pressure_qnet)
    validate_positive("Average N60", inp.N60_avg)

    B, L_eff, _, is_strip = resolve_plan_dimensions(inp.shape, inp.width_B, inp.length_L)
    b_ref = 0.3  # m
    p_a = 100.0  # kPa
    warnings: list[str] = []

    # Step 1: N60 adjustments (Eqs. 5.63-5.64)
    n60_adj = inp.N60_avg
    if inp.is_gravelly and inp.is_fine_silty_below_gwt:
        warnings.append(
            "Both gravelly (Eq. 5.63) and fine/silty below GWT (Eq. 5.64) adjustments checked; "
            "applying gravel multiplier first then fine-sand GWT correction."
        )
    if inp.is_gravelly:
        n60_adj = 1.25 * n60_adj
    if inp.is_fine_silty_below_gwt and n60_adj > 15.0:
        n60_adj = 15.0 + 0.5 * (n60_adj - 15.0)

    # Step 2: Depth of stress influence z' (Cases I, II, III)
    if inp.N60_trend in (BurlandN60Trend.CONSTANT, BurlandN60Trend.INCREASING):
        z_prime = 1.4 * b_ref * ((B / b_ref) ** 0.75)
    else:
        if inp.compressible_thickness_H is not None:
            z_prime = min(2.0 * B, inp.compressible_thickness_H)
        else:
            z_prime = 2.0 * B

    # Step 3: alpha_3 correction for finite compressible thickness H <= z'
    if inp.compressible_thickness_H is not None:
        validate_positive("Compressible layer thickness H", inp.compressible_thickness_H)
        if inp.compressible_thickness_H <= z_prime:
            h_ratio = inp.compressible_thickness_H / z_prime
            alpha3 = h_ratio * (2.0 - h_ratio)
        else:
            alpha3 = 1.0
    else:
        alpha3 = 1.0

    # Step 4: alpha_1, alpha_2, q' (Table 5.12 + original B&B 1985 erratum handling)
    if inp.sand_state == BurlandSandState.NC:
        q_prime = inp.net_pressure_qnet
        alpha1 = 0.14
        alpha2 = 1.71 / (n60_adj ** 1.4)
        oc_note = "Normally consolidated sand (Table 5.12)."
    else:
        if inp.preconsolidation_sigma_c is None or inp.preconsolidation_sigma_c <= 0.0:
            raise ValueError("Preconsolidation pressure sigma'_c (> 0 kPa) is required for overconsolidated sand.")
        sigma_c = inp.preconsolidation_sigma_c
        if inp.apply_das_double_reduction_typo:
            if inp.net_pressure_qnet <= sigma_c:
                q_prime = inp.net_pressure_qnet
                alpha1 = 0.047
                alpha2 = 0.57 / (n60_adj ** 1.4)
            else:
                q_prime = inp.net_pressure_qnet - 0.67 * sigma_c
                alpha1 = 0.14
                alpha2 = 0.57 / (n60_adj ** 1.4)
            oc_note = "Das 7th Ed. Table 5.12 literal coefficients used (contains 1/9 double-reduction erratum)."
            warnings.append(oc_note)
        else:
            # Original Burland & Burbidge (1985) convention: single 1/3 reduction
            if inp.net_pressure_qnet <= sigma_c:
                q_prime = inp.net_pressure_qnet
                alpha1 = 0.14
                alpha2 = 0.57 / (n60_adj ** 1.4)
            else:
                q_prime = inp.net_pressure_qnet - (2.0 / 3.0) * sigma_c
                alpha1 = 0.14
                alpha2 = 1.71 / (n60_adj ** 1.4)
            oc_note = (
                "Original Burland & Burbidge (1985) single 1/3 OC reduction applied (corrects Das 7th Ed. "
                "Table 5.12 double-reduction typo where alpha1=0.047 and alpha2=0.57/N^1.4 multiply to 1/9)."
            )

    # Shape factor [1.25(L/B) / (0.25 + L/B)]^2
    if is_strip:
        shape_term = 1.25 ** 2
    else:
        l_b = L_eff / B
        shape_term = ((1.25 * l_b) / (0.25 + l_b)) ** 2

    se_m = b_ref * alpha1 * alpha2 * alpha3 * shape_term * ((B / b_ref) ** 0.7) * (q_prime / p_a)

    # Optional creep time factor if user supplies creep_time_years >= 3
    if inp.creep_time_years is not None and inp.creep_time_years > 3.0:
        f_t = 1.0 + 0.3 + 0.2 * math.log10(inp.creep_time_years / 3.0)
        se_m *= f_t
        warnings.append(f"Long-term creep factor f_t = {f_t:.3f} (t = {inp.creep_time_years:.1f} yr) applied.")

    se_mm = se_m * 1000.0

    sb = StepBuilder(
        module_name="Module C.3: Elastic Settlement — Burland & Burbidge (1985) (Bonus +10%)",
        method_name="Burland & Burbidge (1985) SPT Settlement Method (Das Sec. 5.13)",
        inputs_summary={
            "Shape": inp.shape.value,
            "Width B": f"{B:.3f} m",
            "Length L": "Infinite (strip)" if is_strip else f"{L_eff:.3f} m",
            "Depth Df": f"{inp.depth_Df:.3f} m",
            "Net Bearing Pressure q_net": f"{inp.net_pressure_qnet:.2f} kPa",
            "Field Average N60": f"{inp.N60_avg:.2f}",
            "Adjusted N60(a)": f"{n60_adj:.2f}",
            "Sand State": inp.sand_state.value,
            "N60 Depth Trend": inp.N60_trend.value,
        },
    )

    sb.add_step(
        title="SPT N60 Adjustment & Depth of Influence z' (Eqs. 5.63-5.65)",
        formula_latex=r"\frac{z'}{B_R} = 1.4\left(\frac{B}{B_R}\right)^{0.75},\quad B_R = 0.3\,\text{m}",
        substitution_latex=(
            rf"N_{{60(a)}} = {n60_adj:.2f},\quad "
            rf"z' = 1.4(0.3)\left(\frac{{{B:.3f}}}{{0.3}}\right)^{{0.75}} = {z_prime:.3f}\,\text{{m}}"
            if inp.N60_trend != BurlandN60Trend.DECREASING
            else rf"N_{{60(a)}} = {n60_adj:.2f},\quad z' = {z_prime:.3f}\,\text{{m (Case III)}}"
        ),
        result_text=f"N60(a) = {n60_adj:.2f}, z' = {z_prime:.3f} m",
    )
    sb.add_step(
        title="Compressibility Parameters alpha_1, alpha_2, alpha_3, q' (Table 5.12)",
        formula_latex=r"\alpha_2 = \frac{1.71}{\bar{N}_{60}^{1.4}}\ \text{(NC)},\quad \alpha_3 = \frac{H}{z'}\left(2 - \frac{H}{z'}\right)\ (\text{if } H \le z')",
        substitution_latex=rf"\alpha_1={alpha1:.3f},\ \alpha_2={alpha2:.5f},\ \alpha_3={alpha3:.4f},\ q'={q_prime:.2f}\,\text{{kPa}}",
        result_text=f"alpha1={alpha1:.3f}, alpha2={alpha2:.5f}, alpha3={alpha3:.4f}, q'={q_prime:.2f} kPa",
        explanation=oc_note,
    )
    sb.add_step(
        title="Elastic Settlement S_e (Eq. 5.66)",
        formula_latex=(
            r"\frac{S_e}{B_R} = \alpha_1 \alpha_2 \alpha_3 \left[\frac{1.25(L/B)}{0.25 + (L/B)}\right]^2 "
            r"\left(\frac{B}{B_R}\right)^{0.7}\left(\frac{q'}{p_a}\right)"
        ),
        substitution_latex=(
            rf"S_e = (0.3)({alpha1:.3f})({alpha2:.5f})({alpha3:.4f})({shape_term:.4f})"
            rf"\left(\frac{{{B:.3f}}}{{0.3}}\right)^{{0.7}}\left(\frac{{{q_prime:.2f}}}{{100}}\right) = "
            rf"{se_m:.5f}\,\text{{m}} = {se_mm:.2f}\,\text{{mm}}"
        ),
        result_text=f"S_e = {se_mm:.2f} mm ({se_m:.5f} m)",
    )

    sb.add_assumption(oc_note)
    sb.add_result("Depth of Stress Influence (z')", f"{z_prime:.3f} m")
    sb.add_result("Adjusted N60(a)", f"{n60_adj:.2f}")
    sb.add_result("Elastic Settlement (S_e)", f"{se_mm:.2f} mm")
    sb.add_warnings(warnings)
    sb.add_reference("Braja M. Das (SI 7th Ed.), Sec. 5.13, Eqs. (5.63)-(5.66), Table 5.12")

    return BurlandBurbidgeResult(
        settlement_m=se_m,
        settlement_mm=se_mm,
        z_prime=z_prime,
        N60_adjusted=n60_adj,
        alpha1=alpha1,
        alpha2=alpha2,
        alpha3=alpha3,
        q_prime=q_prime,
        shape_factor_term=shape_term,
        warnings=warnings,
        report=sb.build(),
    )


# ---------------------------------------------------------------------------
# Module D: Primary Consolidation Settlement of Single Clay Layer
# ---------------------------------------------------------------------------

def _stress_2_to_1(
    shape: FoundationShape,
    B: float,
    L_eff: float,
    dq: float,
    z: float,
) -> float:
    """Approximate 2:1 stress distribution delta_sigma'(z) below footing base."""
    if z < 0.0:
        raise ValueError("Depth z below footing base must be >= 0.")
    if shape == FoundationShape.STRIP:
        return dq * B / (B + z)
    if shape == FoundationShape.CIRCULAR:
        # Circular area equivalent: A_z = pi/4 * (B + z)^2
        return dq * (B ** 2) / ((B + z) ** 2)
    return dq * (B * L_eff) / ((B + z) * (L_eff + z))


def compute_consolidation_settlement(inp: ConsolidationInput) -> ConsolidationResult:
    """Compute single-layer primary consolidation settlement (Das Sec. 1.14 / 5.15)."""
    validate_positive("Clay layer thickness Hc", inp.clay_thickness_Hc)
    validate_non_negative("Initial void ratio e0", inp.initial_void_ratio_e0)
    validate_positive("Initial effective stress sigma'_0", inp.initial_effective_stress_sigma0)

    warnings: list[str] = []

    # 1. Compression index Cc
    if inp.Cc is not None:
        validate_positive("Compression index Cc", inp.Cc)
        cc_used = inp.Cc
        cc_note = f"Direct user input Cc = {cc_used:.4f}."
    elif (
        inp.lab_e1 is not None
        and inp.lab_sigma1 is not None
        and inp.lab_e2 is not None
        and inp.lab_sigma2 is not None
    ):
        validate_positive("Lab stress sigma'_1", inp.lab_sigma1)
        validate_positive("Lab stress sigma'_2", inp.lab_sigma2)
        if inp.lab_sigma2 <= inp.lab_sigma1:
            raise ValueError("Lab stress sigma'_2 must exceed sigma'_1.")
        cc_used = (inp.lab_e1 - inp.lab_e2) / math.log10(inp.lab_sigma2 / inp.lab_sigma1)
        validate_positive("Computed Cc from lab data", cc_used)
        cc_note = (
            f"Derived from lab e-log(sigma') curve: ({inp.lab_e1:.3f} - {inp.lab_e2:.3f}) / "
            f"log10({inp.lab_sigma2:.2f}/{inp.lab_sigma1:.2f}) = {cc_used:.4f}."
        )
    else:
        raise ValueError("Provide either Cc directly OR lab consolidation pairs (e1, sigma1, e2, sigma2).")

    # 2. Average effective stress increase delta_sigma'_av
    tmb_tuple: tuple[float, float, float] | None = None
    if inp.delta_sigma_av is not None:
        validate_non_negative("Average stress increase delta_sigma'_av", inp.delta_sigma_av)
        ds_av = inp.delta_sigma_av
        ds_note = f"Direct user input delta_sigma'_av = {ds_av:.2f} kPa."
    elif (
        inp.delta_sigma_top is not None
        and inp.delta_sigma_mid is not None
        and inp.delta_sigma_bot is not None
    ):
        validate_non_negative("delta_sigma'_t", inp.delta_sigma_top)
        validate_non_negative("delta_sigma'_m", inp.delta_sigma_mid)
        validate_non_negative("delta_sigma'_b", inp.delta_sigma_bot)
        ds_av = (inp.delta_sigma_top + 4.0 * inp.delta_sigma_mid + inp.delta_sigma_bot) / 6.0
        tmb_tuple = (inp.delta_sigma_top, inp.delta_sigma_mid, inp.delta_sigma_bot)
        ds_note = (
            f"Simpson's rule (Eq. 5.84): ({inp.delta_sigma_top:.2f} + 4*{inp.delta_sigma_mid:.2f} + "
            f"{inp.delta_sigma_bot:.2f}) / 6 = {ds_av:.3f} kPa."
        )
    elif (
        inp.footing_shape is not None
        and inp.footing_B is not None
        and inp.net_contact_pressure_dq is not None
        and inp.depth_base_to_clay_top is not None
    ):
        B_f, L_f, _, _ = resolve_plan_dimensions(inp.footing_shape, inp.footing_B, inp.footing_L)
        zt = inp.depth_base_to_clay_top
        zm = zt + 0.5 * inp.clay_thickness_Hc
        zb = zt + inp.clay_thickness_Hc
        dt = _stress_2_to_1(inp.footing_shape, B_f, L_f, inp.net_contact_pressure_dq, zt)
        dm = _stress_2_to_1(inp.footing_shape, B_f, L_f, inp.net_contact_pressure_dq, zm)
        db = _stress_2_to_1(inp.footing_shape, B_f, L_f, inp.net_contact_pressure_dq, zb)
        tmb_tuple = (dt, dm, db)
        ds_av = (dt + 4.0 * dm + db) / 6.0
        ds_note = (
            f"2:1 stress distribution at z_top={zt:.2f}, z_mid={zm:.2f}, z_bot={zb:.2f} m -> "
            f"({dt:.2f}, {dm:.2f}, {db:.2f}) kPa; Simpson's average = {ds_av:.3f} kPa."
        )
    else:
        raise ValueError(
            "Provide delta_sigma_av, OR (delta_sigma_top, delta_sigma_mid, delta_sigma_bot), "
            "OR 2:1 footing stress distribution parameters."
        )

    # 3. Classify NC vs OC Case 1 vs OC Case 2
    sigma0 = inp.initial_effective_stress_sigma0
    sigma_c = sigma0 if inp.preconsolidation_stress_sigma_c is None else inp.preconsolidation_stress_sigma_c
    validate_positive("Preconsolidation pressure sigma'_c", sigma_c)
    if sigma_c < sigma0 * (1.0 - 1e-6):
        warnings.append(
            f"Preconsolidation pressure sigma'_c ({sigma_c:.2f} kPa) < sigma'_0 ({sigma0:.2f} kPa); "
            f"soil treated as normally consolidated with sigma'_c = sigma'_0."
        )
        sigma_c = sigma0

    ocr = sigma_c / sigma0
    sigma_final = sigma0 + ds_av

    if sigma_c <= sigma0 * (1.0 + 1e-6):
        case = ConsolidationCase.NC
        cs_used = None
        delta_e = cc_used * math.log10(sigma_final / sigma0) if ds_av > 0.0 else 0.0
        eq_tex = r"S_c = \frac{C_c H_c}{1 + e_o}\log\!\left(\frac{\sigma'_o + \Delta\sigma'_{\text{av}}}{\sigma'_o}\right)"
        sub_tex = (
            rf"S_c = \frac{{({cc_used:.4f})({inp.clay_thickness_Hc:.3f})}}{{1 + {inp.initial_void_ratio_e0:.3f}}}"
            rf"\log\!\left(\frac{{{sigma_final:.2f}}}{{{sigma0:.2f}}}\right)"
        )
    else:
        if inp.Cs is not None:
            validate_positive("Swelling index Cs", inp.Cs)
            cs_used = inp.Cs
        else:
            cs_used = cc_used / 5.0
            warnings.append(f"Swelling index Cs not provided; estimated via Eq. (1.58): Cs = Cc/5 = {cs_used:.4f}.")

        if sigma_final <= sigma_c:
            case = ConsolidationCase.OC_CASE_1
            delta_e = cs_used * math.log10(sigma_final / sigma0) if ds_av > 0.0 else 0.0
            eq_tex = r"S_c = \frac{C_s H_c}{1 + e_o}\log\!\left(\frac{\sigma'_o + \Delta\sigma'_{\text{av}}}{\sigma'_o}\right)"
            sub_tex = (
                rf"S_c = \frac{{({cs_used:.4f})({inp.clay_thickness_Hc:.3f})}}{{1 + {inp.initial_void_ratio_e0:.3f}}}"
                rf"\log\!\left(\frac{{{sigma_final:.2f}}}{{{sigma0:.2f}}}\right)"
            )
        else:
            case = ConsolidationCase.OC_CASE_2
            delta_e = cs_used * math.log10(sigma_c / sigma0) + cc_used * math.log10(sigma_final / sigma_c)
            eq_tex = (
                r"S_c = \frac{C_s H_c}{1 + e_o}\log\!\left(\frac{\sigma'_c}{\sigma'_o}\right) + "
                r"\frac{C_c H_c}{1 + e_o}\log\!\left(\frac{\sigma'_o + \Delta\sigma'_{\text{av}}}{\sigma'_c}\right)"
            )
            sub_tex = (
                rf"S_c = \frac{{({cs_used:.4f})({inp.clay_thickness_Hc:.3f})}}{{1 + {inp.initial_void_ratio_e0:.3f}}}"
                rf"\log\!\left(\frac{{{sigma_c:.2f}}}{{{sigma0:.2f}}}\right) + "
                rf"\frac{{({cc_used:.4f})({inp.clay_thickness_Hc:.3f})}}{{1 + {inp.initial_void_ratio_e0:.3f}}}"
                rf"\log\!\left(\frac{{{sigma_final:.2f}}}{{{sigma_c:.2f}}}\right)"
            )

    sc_m = (delta_e / (1.0 + inp.initial_void_ratio_e0)) * inp.clay_thickness_Hc
    sc_mm = sc_m * 1000.0

    sb = StepBuilder(
        module_name="Module D: Single-Layer Primary Consolidation Settlement",
        method_name="1D Primary Consolidation (Das Sec. 1.14 & Sec. 5.15)",
        inputs_summary={
            "Clay Layer Thickness Hc": f"{inp.clay_thickness_Hc:.3f} m",
            "Initial Void Ratio e_o": f"{inp.initial_void_ratio_e0:.3f}",
            "Initial Effective Stress sigma'_0": f"{sigma0:.2f} kPa",
            "Preconsolidation Pressure sigma'_c": f"{sigma_c:.2f} kPa (OCR = {ocr:.2f})",
            "Average Stress Increase delta_sigma'_av": f"{ds_av:.2f} kPa",
            "Compression Index Cc": f"{cc_used:.4f}",
            "Swelling Index Cs": f"{cs_used:.4f}" if cs_used is not None else "N/A (NC)",
        },
    )

    sb.add_step(
        title="Compression Parameters & Average Stress Increase",
        formula_latex=r"\Delta\sigma'_{\text{av}} = \frac{1}{6}\left(\Delta\sigma'_t + 4\Delta\sigma'_m + \Delta\sigma'_b\right)",
        substitution_latex=rf"C_c = {cc_used:.4f},\quad \Delta\sigma'_{{\text{{av}}}} = {ds_av:.3f}\,\text{{kPa}}",
        result_text=f"Cc = {cc_used:.4f}, delta_sigma'_av = {ds_av:.3f} kPa",
        explanation=f"{cc_note} {ds_note}",
    )
    sb.add_step(
        title="Consolidation State Classification (NC vs. OC Case 1 / Case 2)",
        formula_latex=r"\text{OCR} = \frac{\sigma'_c}{\sigma'_o},\quad \sigma'_f = \sigma'_o + \Delta\sigma'_{\text{av}}",
        substitution_latex=rf"\sigma'_o={sigma0:.2f}\,\text{{kPa}},\ \sigma'_c={sigma_c:.2f}\,\text{{kPa}},\ \sigma'_f={sigma_final:.2f}\,\text{{kPa}}",
        result_text=case.value,
    )
    sb.add_step(
        title="Primary Consolidation Settlement S_c (Eqs. 1.61-1.65 / 5.81-5.83)",
        formula_latex=eq_tex,
        substitution_latex=sub_tex + rf" = {sc_m:.5f}\,\text{{m}} = {sc_mm:.2f}\,\text{{mm}}",
        result_text=f"S_c = {sc_mm:.2f} mm ({sc_m:.5f} m), delta_e = {delta_e:.5f}",
    )

    sb.add_result("Consolidation State", case.value)
    sb.add_result("OCR", f"{ocr:.2f}")
    sb.add_result("Void Ratio Change (delta_e)", f"{delta_e:.5f}")
    sb.add_result("Primary Consolidation Settlement (S_c)", f"{sc_mm:.2f} mm")
    sb.add_warnings(warnings)
    sb.add_reference("Braja M. Das (SI 7th Ed.), Sec. 1.14 Eqs. (1.59)-(1.65) & Sec. 5.15 Eqs. (5.80)-(5.84)")

    return ConsolidationResult(
        settlement_m=sc_m,
        settlement_mm=sc_mm,
        consolidation_case=case,
        Cc_used=cc_used,
        Cs_used=cs_used,
        sigma_c_used=sigma_c,
        delta_sigma_av_used=ds_av,
        delta_sigma_t_m_b=tmb_tuple,
        delta_e=delta_e,
        ocr=ocr,
        warnings=warnings,
        report=sb.build(),
    )
