"""Textbook benchmark verification tests against Braja M. Das (SI 7th Ed.).

Verifies Examples:
- 1.9: Single-layer NC clay primary consolidation (Sc = 87.5 mm)
- 3.1: Terzaghi square footing bearing capacity (qu = 1078.29 kPa, Qall = 1438 kN)
- 3.2: Das General BC equation (qu = 1373.2 kPa, Qall = 1830.8 kN)
- 3.3: GWT Case I square footing sizing (SI-corrected Df/B vs textbook 4/B erratum)
- GWT Cases I, II, III analytical hand-calculation checks
- 3.5 & 3.7: One-way eccentric continuous footing (Effective Area & Reduction Factor)
- 4.7, 4.8, 4.9: Foundation on top of clay and sand slopes (Meyerhof & Graham et al.)
- 4.12 & 4.13: Granular and cohesive uplift capacity
- 5.6: Mayne & Poulos (1999) elastic settlement (IF = 0.785-0.789, Se = 27 mm)
- 5.7: Schmertmann et al. (1978) multi-layer elastic settlement (Se = 27.83 mm)
- 5.8: Burland & Burbidge (1985) sand settlement (z' = 1.58 m, Se = 11.8 mm)
"""

from __future__ import annotations

import math
import pytest

from src.bearing_capacity import (
    compute_general_bearing_capacity,
    compute_slope_bearing_capacity,
    compute_uplift_capacity,
    solve_square_footing_width_for_load,
)
from src.eccentricity import compute_one_way_eccentricity
from src.models import (
    BearingCapacityInput,
    BearingCapacityMethod,
    BurlandBurbidgeInput,
    BurlandN60Trend,
    BurlandSandState,
    ConsolidationInput,
    EccentricityInput,
    FoundationShape,
    GWTCase,
    MaynePoulosInput,
    SchmertmannInput,
    SchmertmannLayer,
    SlopeBearingInput,
    SlopeMethod,
    UpliftInput,
    UpliftSoilType,
)
from src.settlement import (
    compute_burland_burbidge_settlement,
    compute_consolidation_settlement,
    compute_mayne_poulos_settlement,
    compute_schmertmann_settlement,
)


def test_example_3_1_terzaghi_square() -> None:
    res = compute_general_bearing_capacity(
        BearingCapacityInput(
            method=BearingCapacityMethod.TERZAGHI,
            shape=FoundationShape.SQUARE,
            width_B=2.0,
            length_L=2.0,
            depth_Df=1.5,
            gamma=16.5,
            gamma_sat=None,
            cohesion_c=20.0,
            phi_deg=25.0,
            factor_of_safety=3.0,
        )
    )
    assert res.Nc == pytest.approx(25.13, abs=1e-2)
    assert res.Nq == pytest.approx(12.72, abs=1e-2)
    assert res.Ngamma == pytest.approx(8.34, abs=1e-2)
    assert res.q_u == pytest.approx(1078.29, abs=0.05)
    assert res.Q_all == pytest.approx(1437.72, abs=0.5)


def test_example_3_2_das_general_square() -> None:
    res = compute_general_bearing_capacity(
        BearingCapacityInput(
            method=BearingCapacityMethod.DAS_GENERAL,
            shape=FoundationShape.SQUARE,
            width_B=2.0,
            length_L=2.0,
            depth_Df=1.5,
            gamma=16.5,
            gamma_sat=None,
            cohesion_c=20.0,
            phi_deg=25.0,
            factor_of_safety=3.0,
        )
    )
    assert res.Nc == pytest.approx(20.72, abs=0.02)
    assert res.Nq == pytest.approx(10.66, abs=0.02)
    assert res.Ngamma == pytest.approx(10.88, abs=0.02)
    # Textbook rounds intermediate factors giving 1373.2; unrounded analytical gives 1374.0
    assert res.q_u == pytest.approx(1373.2, rel=0.002)
    assert res.Q_all == pytest.approx(1830.8, rel=0.002)


def test_example_3_3_gwt_case1_si_corrected_vs_erratum() -> None:
    # Exact SI equation uses Df/B = 1.22/B (NOT Das's 4/B US-ft typo)
    b_si = solve_square_footing_width_for_load(
        target_Q_all_kN=667.2,
        depth_Df=1.22,
        gamma=16.5,
        gamma_sat=18.55,
        cohesion_c=0.0,
        phi_deg=34.0,
        factor_of_safety=3.0,
        gwt_depth_m=0.61,
        method=BearingCapacityMethod.DAS_GENERAL,
    )
    assert b_si == pytest.approx(1.3589, abs=0.002)
    # Verify Case I q_eff = 0.61*16.5 + 0.61*(18.55 - 9.81) = 15.3964 kPa
    res = compute_general_bearing_capacity(
        BearingCapacityInput(
            method=BearingCapacityMethod.DAS_GENERAL,
            shape=FoundationShape.SQUARE,
            width_B=b_si,
            length_L=b_si,
            depth_Df=1.22,
            gamma=16.5,
            gamma_sat=18.55,
            cohesion_c=0.0,
            phi_deg=34.0,
            factor_of_safety=3.0,
            gwt_depth_m=0.61,
        )
    )
    assert res.gwt_case == GWTCase.CASE_I
    assert res.effective_q == pytest.approx(15.40, abs=0.01)
    assert res.effective_gamma == pytest.approx(8.74, abs=0.01)
    assert res.Q_all == pytest.approx(667.2, abs=0.1)


def test_gwt_cases_i_ii_iii_hand_verification() -> None:
    # Strip footing: B = 2.0 m, Df = 1.5 m, gamma = 17.0, gamma_sat = 19.81, c'=0, phi'=30 (Terzaghi: Nq=22.46, Ng=19.13)
    base_kwargs = dict(
        method=BearingCapacityMethod.TERZAGHI,
        shape=FoundationShape.STRIP,
        width_B=2.0,
        length_L=None,
        depth_Df=1.5,
        gamma=17.0,
        gamma_sat=19.81,
        cohesion_c=0.0,
        phi_deg=30.0,
        factor_of_safety=3.0,
        gamma_w=9.81,
    )
    # Case I: z_w = 0.5 m -> D1=0.5, D2=1.0, gamma'=10.0, q = 0.5*17 + 1.0*10 = 18.5
    r1 = compute_general_bearing_capacity(BearingCapacityInput(**base_kwargs, gwt_depth_m=0.5))
    assert r1.gwt_case == GWTCase.CASE_I
    assert r1.effective_q == pytest.approx(18.5, abs=1e-6)
    assert r1.effective_gamma == pytest.approx(10.0, abs=1e-6)
    assert r1.q_u == pytest.approx(18.5 * 22.46 + 0.5 * 10.0 * 2.0 * 19.13, abs=0.1)

    # Case II: z_w = 2.5 m -> d = 1.0 m < B=2.0 m -> q = 1.5*17 = 25.5, gamma_bar = 10 + (1/2)*(17 - 10) = 13.5
    r2 = compute_general_bearing_capacity(BearingCapacityInput(**base_kwargs, gwt_depth_m=2.5))
    assert r2.gwt_case == GWTCase.CASE_II
    assert r2.effective_q == pytest.approx(25.5, abs=1e-6)
    assert r2.effective_gamma == pytest.approx(13.5, abs=1e-6)
    assert r2.q_u == pytest.approx(25.5 * 22.46 + 0.5 * 13.5 * 2.0 * 19.13, abs=0.1)

    # Case III: z_w = 3.5 m -> d = 2.0 m >= B -> q = 25.5, gamma_eff = 17.0
    r3 = compute_general_bearing_capacity(BearingCapacityInput(**base_kwargs, gwt_depth_m=3.5))
    assert r3.gwt_case == GWTCase.CASE_III
    assert r3.effective_q == pytest.approx(25.5, abs=1e-6)
    assert r3.effective_gamma == pytest.approx(17.0, abs=1e-6)
    assert r3.q_u == pytest.approx(25.5 * 22.46 + 0.5 * 17.0 * 2.0 * 19.13, abs=0.1)
    assert r1.q_u < r2.q_u < r3.q_u


def test_examples_3_5_and_3_7_eccentricity() -> None:
    res = compute_one_way_eccentricity(
        EccentricityInput(
            shape=FoundationShape.STRIP,
            width_B=2.0,
            length_L=None,
            depth_Df=1.5,
            gamma=16.5,
            cohesion_c=0.0,
            phi_deg=40.0,
            vertical_load_Q=1000.0,
            eccentricity_e=0.2,
        )
    )
    assert res.B_eff == pytest.approx(1.6, abs=1e-6)
    assert res.q_u_effective_area == pytest.approx(3287.4, rel=0.002)
    assert res.Q_ult_effective_area == pytest.approx(5260.0, rel=0.002)
    # Ex 3.7: linear interp Table 3.7 gives a=1.787, k=0.844 -> Rk=0.256 -> Qu=5430.6 kN/m (Das rounded a=1.79,k=0.85 -> 5451)
    assert res.R_k == pytest.approx(0.256, abs=0.005)
    assert res.Q_ult_reduction_method == pytest.approx(5451.0, rel=0.005)


def test_example_4_7_slope_cohesive_meyerhof() -> None:
    res = compute_slope_bearing_capacity(
        SlopeBearingInput(
            method=SlopeMethod.MEYERHOF_1957,
            width_B=1.2,
            depth_Df=1.2,
            setback_b=0.8,
            slope_height_H=6.2,
            slope_angle_beta_deg=30.0,
            gamma=17.5,
            cohesion_c=50.0,
            phi_deg=0.0,
            factor_of_safety=4.0,
        )
    )
    assert res.stability_number_Ns == 0.0
    assert res.factor_value == pytest.approx(6.3, abs=0.05)
    assert res.q_u == pytest.approx(315.0, rel=0.005)
    assert res.q_all == pytest.approx(78.8, abs=0.2)


def test_example_4_8_slope_granular_meyerhof() -> None:
    res = compute_slope_bearing_capacity(
        SlopeBearingInput(
            method=SlopeMethod.MEYERHOF_1957,
            width_B=1.5,
            depth_Df=1.5,
            setback_b=1.5,
            slope_height_H=6.0,
            slope_angle_beta_deg=30.0,
            gamma=16.8,
            cohesion_c=0.0,
            phi_deg=40.0,
            factor_of_safety=3.0,
        )
    )
    assert res.factor_value == pytest.approx(118.4, abs=2.5)
    assert res.q_u == pytest.approx(1512.0, rel=0.02)


def test_example_4_9_slope_granular_graham() -> None:
    res = compute_slope_bearing_capacity(
        SlopeBearingInput(
            method=SlopeMethod.GRAHAM_1988,
            width_B=1.5,
            depth_Df=1.5,
            setback_b=1.5,
            slope_height_H=6.0,
            slope_angle_beta_deg=30.0,
            gamma=16.8,
            cohesion_c=0.0,
            phi_deg=40.0,
            factor_of_safety=3.0,
        )
    )
    # Exact printed curve in Fig. 4.20b passes through N_gamma_q = 130.1 at beta = 30 deg
    assert res.factor_value == pytest.approx(130.1, abs=1.0)
    assert res.q_u == pytest.approx(0.5 * 16.8 * 1.5 * 130.1, rel=0.01)


def test_example_4_12_uplift_granular() -> None:
    res = compute_uplift_capacity(
        UpliftInput(
            soil_type=UpliftSoilType.GRANULAR,
            shape=FoundationShape.CIRCULAR,
            width_B=1.5,
            length_L=None,
            depth_Df=1.5,
            gamma=17.4,
            phi_deg=35.0,
            factor_of_safety=3.0,
        )
    )
    assert not res.is_deep
    assert res.breakout_factor == pytest.approx(2.638, abs=0.005)
    assert res.Q_u == pytest.approx(121.7, abs=0.2)


def test_example_4_13_uplift_cohesive() -> None:
    res = compute_uplift_capacity(
        UpliftInput(
            soil_type=UpliftSoilType.COHESIVE,
            shape=FoundationShape.RECTANGULAR,
            width_B=1.5,
            length_L=3.0,
            depth_Df=1.8,
            gamma=18.9,
            cohesion_cu=52.0,
            factor_of_safety=3.0,
        )
    )
    assert not res.is_deep
    assert res.df_over_b_cr == pytest.approx(8.89, abs=0.01)
    assert res.extra_params["alpha_prime"] == pytest.approx(0.135, abs=0.002)
    # Digitized exact Fig. 4.29 curve gives beta' = 0.2136 (vs Das eyeball 0.20)
    assert res.extra_params["beta_prime"] == pytest.approx(0.2136, abs=0.005)
    assert res.Q_u == pytest.approx(540.6, rel=0.05)


def test_example_5_6_mayne_poulos() -> None:
    res = compute_mayne_poulos_settlement(
        MaynePoulosInput(
            shape=FoundationShape.RECTANGULAR,
            width_B=1.52,
            length_L=3.05,
            depth_Df=1.52,
            thickness_t=0.305,
            applied_pressure_qo=239.6,
            footing_modulus_Ef=15.87e6,
            soil_modulus_Eo=9660.0,
            modulus_gradient_k=565.6,
            poisson_ratio_mu=0.3,
            compressible_thickness_H=3.66,
        )
    )
    assert res.Be == pytest.approx(2.43, abs=0.01)
    assert res.beta == pytest.approx(7.02, abs=0.03)
    assert res.IG == pytest.approx(0.69, abs=0.01)
    assert res.IF == pytest.approx(0.785, abs=0.006)
    assert res.IE == pytest.approx(0.908, abs=0.002)
    assert res.settlement_mm == pytest.approx(27.0, abs=0.6)


def test_example_5_7_schmertmann() -> None:
    res = compute_schmertmann_settlement(
        SchmertmannInput(
            shape=FoundationShape.RECTANGULAR,
            width_B=2.0,
            length_L=4.0,
            depth_Df=1.2,
            gamma=17.5,
            applied_pressure_qbar=145.0,
            layers=[
                SchmertmannLayer(0.0, 0.5, qc_kpa=2250.0),
                SchmertmannLayer(0.5, 2.5, qc_kpa=3430.0),
                SchmertmannLayer(2.5, 5.0, qc_kpa=2950.0),
            ],
            creep_time_years=10.0,
        )
    )
    assert len(res.table_rows) == 4
    assert res.C1 == pytest.approx(0.915, abs=0.002)
    assert res.C2 == pytest.approx(1.40, abs=1e-4)
    assert res.settlement_mm == pytest.approx(27.83, abs=0.2)


def test_example_5_8_burland_burbidge() -> None:
    res = compute_burland_burbidge_settlement(
        BurlandBurbidgeInput(
            shape=FoundationShape.SQUARE,
            width_B=1.75,
            length_L=1.75,
            depth_Df=1.0,
            net_pressure_qnet=120.0,
            N60_avg=10.0,
            sand_state=BurlandSandState.NC,
            N60_trend=BurlandN60Trend.INCREASING,
        )
    )
    assert res.z_prime == pytest.approx(1.58, abs=0.01)
    assert res.alpha1 == pytest.approx(0.14, abs=1e-6)
    assert res.alpha2 == pytest.approx(0.06808, abs=1e-4)
    assert res.settlement_mm == pytest.approx(11.8, abs=0.1)


def test_example_1_9_consolidation_nc() -> None:
    res = compute_consolidation_settlement(
        ConsolidationInput(
            clay_thickness_Hc=2.8,
            initial_void_ratio_e0=0.92,
            initial_effective_stress_sigma0=140.0,
            delta_sigma_av=72.0,
            lab_e1=0.92,
            lab_sigma1=140.0,
            lab_e2=0.86,
            lab_sigma2=212.0,
        )
    )
    assert res.Cc_used == pytest.approx(0.333, abs=0.001)
    assert res.settlement_mm == pytest.approx(87.5, abs=0.1)
