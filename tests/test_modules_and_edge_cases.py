"""Comprehensive unit, edge-case, conflict-isolation, and plotting tests."""

from __future__ import annotations

import matplotlib.pyplot as plt
import pytest

from src.bearing_capacity import (
    compute_general_bearing_capacity,
    compute_slope_bearing_capacity,
    compute_uplift_capacity,
)
from src.chart_data import (
    lookup_graham_slope_nyq,
    lookup_mayne_poulos_ig,
    lookup_meyerhof_slope_ncq,
    lookup_meyerhof_slope_nyq,
    lookup_uplift_beta_prime,
)
from src.eccentricity import compute_one_way_eccentricity
from src.explanations import format_report_markdown
from src.load_settlement import compute_load_settlement_curve
from src.models import (
    BearingCapacityInput,
    BearingCapacityMethod,
    BurlandBurbidgeInput,
    BurlandN60Trend,
    BurlandSandState,
    ConsolidationCase,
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


def test_module_a_all_methods_all_shapes_and_soil_types() -> None:
    shapes = [
        (FoundationShape.STRIP, None),
        (FoundationShape.RECTANGULAR, 3.5),
        (FoundationShape.SQUARE, 2.0),
        (FoundationShape.CIRCULAR, None),
    ]
    soils = [(80.0, 0.0), (0.0, 32.0), (25.0, 28.0)]
    for method in BearingCapacityMethod:
        for shape, L_val in shapes:
            for c_val, phi_val in soils:
                res = compute_general_bearing_capacity(
                    BearingCapacityInput(
                        method=method,
                        shape=shape,
                        width_B=2.0,
                        length_L=L_val,
                        depth_Df=1.2,
                        gamma=17.5,
                        gamma_sat=19.8,
                        cohesion_c=c_val,
                        phi_deg=phi_val,
                        factor_of_safety=3.0,
                        load_inclination_beta_deg=0.0,
                        gwt_depth_m=2.0,
                    )
                )
                assert res.q_u > 0.0
                assert res.q_all == pytest.approx(res.q_u / 3.0)
                assert len(res.report.steps) >= 3
                md = format_report_markdown(res.report)
                assert "Step-by-Step" in md


def test_module_a_local_shear_and_inclined_load() -> None:
    inp_gen = BearingCapacityInput(
        method=BearingCapacityMethod.MEYERHOF,
        shape=FoundationShape.RECTANGULAR,
        width_B=2.0,
        length_L=4.0,
        depth_Df=1.0,
        gamma=18.0,
        gamma_sat=None,
        cohesion_c=30.0,
        phi_deg=30.0,
        factor_of_safety=3.0,
        load_inclination_beta_deg=10.0,
        shear_mode=ShearMode.GENERAL,
    )
    inp_loc = BearingCapacityInput(**{**inp_gen.__dict__, "shear_mode": ShearMode.LOCAL})
    r_gen = compute_general_bearing_capacity(inp_gen)
    r_loc = compute_general_bearing_capacity(inp_loc)
    assert r_loc.q_u < r_gen.q_u

    # Hansen phi=0 with and without explicit V
    r_han_0 = compute_general_bearing_capacity(
        BearingCapacityInput(
            method=BearingCapacityMethod.HANSEN,
            shape=FoundationShape.SQUARE,
            width_B=2.0,
            length_L=2.0,
            depth_Df=1.0,
            gamma=18.0,
            gamma_sat=None,
            cohesion_c=50.0,
            phi_deg=0.0,
            load_inclination_beta_deg=10.0,
            vertical_load_kN=400.0,
        )
    )
    assert r_han_0.q_u > 200.0


def test_module_b1_slope_conflict_isolation_and_ns_positive() -> None:
    # Mixed c-phi must raise conflict isolation error
    with pytest.raises(ValueError, match="Conflict Isolation"):
        compute_slope_bearing_capacity(
            SlopeBearingInput(
                method=SlopeMethod.MEYERHOF_1957,
                width_B=2.0,
                depth_Df=0.0,
                setback_b=1.0,
                slope_height_H=3.0,
                slope_angle_beta_deg=30.0,
                gamma=18.0,
                cohesion_c=20.0,
                phi_deg=25.0,
            )
        )
    # Cohesive clay with B >= H uses Ns = gamma*H/c > 0
    res_ns = compute_slope_bearing_capacity(
        SlopeBearingInput(
            method=SlopeMethod.MEYERHOF_1957,
            width_B=4.0,
            depth_Df=0.5,
            setback_b=3.0,
            slope_height_H=3.0,
            slope_angle_beta_deg=30.0,
            gamma=18.0,
            cohesion_c=27.0,
            phi_deg=0.0,
        )
    )
    assert res_ns.stability_number_Ns == pytest.approx(2.0, abs=1e-6)
    assert res_ns.q_u > 0.0
    assert any("Df/B = 0" in w for w in res_ns.warnings)


def test_module_b2_uplift_deep_foundation_capping() -> None:
    # Deep granular uplift: Df/B > (Df/B)cr
    r_deep_g = compute_uplift_capacity(
        UpliftInput(
            soil_type=UpliftSoilType.GRANULAR,
            shape=FoundationShape.SQUARE,
            width_B=1.0,
            length_L=None,
            depth_Df=6.0,
            gamma=17.0,
            phi_deg=30.0,
        )
    )
    assert r_deep_g.is_deep
    assert r_deep_g.df_over_b_cr == pytest.approx(4.0)

    # Deep cohesive uplift: Df/B > (Df/B)cr
    r_deep_c = compute_uplift_capacity(
        UpliftInput(
            soil_type=UpliftSoilType.COHESIVE,
            shape=FoundationShape.SQUARE,
            width_B=1.0,
            length_L=None,
            depth_Df=8.0,
            gamma=18.0,
            cohesion_cu=30.0,
        )
    )
    assert r_deep_c.is_deep
    assert r_deep_c.breakout_factor == pytest.approx(9.0, abs=1e-6)  # 7.56 + 1.44 = 9.0


def test_chart_bounds_warnings() -> None:
    _, w1 = lookup_meyerhof_slope_nyq(25.0, 20.0, 1.5, 8.0)
    assert len(w1) == 3
    _, w2 = lookup_meyerhof_slope_ncq(5.0, 30.0, 0.0, 6.0)
    assert len(w2) >= 2
    _, w3 = lookup_graham_slope_nyq(30.0, 35.0, 0.0, 3.0)
    assert len(w3) >= 2
    _, w4 = lookup_uplift_beta_prime(1.2)
    assert len(w4) == 1
    _, w5 = lookup_mayne_poulos_ig(200.0, 0.1)
    assert len(w5) == 2


def test_burland_oc_erratum_and_adjustments() -> None:
    # Verify single 1/3 reduction continuity at q_net = sigma_c
    r_below = compute_burland_burbidge_settlement(
        BurlandBurbidgeInput(
            shape=FoundationShape.SQUARE,
            width_B=2.0,
            length_L=None,
            depth_Df=1.0,
            net_pressure_qnet=150.0,
            N60_avg=20.0,
            sand_state=BurlandSandState.OC,
            preconsolidation_sigma_c=150.0,
            is_fine_silty_below_gwt=True,
        )
    )
    r_above = compute_burland_burbidge_settlement(
        BurlandBurbidgeInput(
            shape=FoundationShape.SQUARE,
            width_B=2.0,
            length_L=None,
            depth_Df=1.0,
            net_pressure_qnet=150.01,
            N60_avg=20.0,
            sand_state=BurlandSandState.OC,
            preconsolidation_sigma_c=150.0,
            is_fine_silty_below_gwt=True,
        )
    )
    assert r_below.N60_adjusted == pytest.approx(17.5, abs=1e-6)
    assert r_above.settlement_mm == pytest.approx(r_below.settlement_mm, abs=0.02)

    # Gravelly & Case III finite H
    r_gravel = compute_burland_burbidge_settlement(
        BurlandBurbidgeInput(
            shape=FoundationShape.STRIP,
            width_B=2.0,
            length_L=None,
            depth_Df=1.0,
            net_pressure_qnet=100.0,
            N60_avg=16.0,
            N60_trend=BurlandN60Trend.DECREASING,
            compressible_thickness_H=3.0,
            is_gravelly=True,
        )
    )
    assert r_gravel.N60_adjusted == pytest.approx(20.0)
    assert r_gravel.z_prime == pytest.approx(3.0)
    assert r_gravel.alpha3 == pytest.approx(1.0)


def test_consolidation_oc_cases_simpson_and_2to1() -> None:
    # OC Case 1 (sigma0 + ds <= sigma_c)
    r_oc1 = compute_consolidation_settlement(
        ConsolidationInput(
            clay_thickness_Hc=3.0,
            initial_void_ratio_e0=0.85,
            initial_effective_stress_sigma0=100.0,
            preconsolidation_stress_sigma_c=220.0,
            Cc=0.30,
            Cs=0.06,
            delta_sigma_top=90.0,
            delta_sigma_mid=60.0,
            delta_sigma_bot=30.0,
        )
    )
    assert r_oc1.consolidation_case == ConsolidationCase.OC_CASE_1
    assert r_oc1.delta_sigma_av_used == pytest.approx(60.0)

    # OC Case 2 (sigma0 < sigma_c < sigma0 + ds) with 2:1 stress distribution
    r_oc2 = compute_consolidation_settlement(
        ConsolidationInput(
            clay_thickness_Hc=3.0,
            initial_void_ratio_e0=0.85,
            initial_effective_stress_sigma0=100.0,
            preconsolidation_stress_sigma_c=130.0,
            Cc=0.30,
            Cs=None,  # tests Cc/5 fallback
            footing_shape=FoundationShape.SQUARE,
            footing_B=2.5,
            net_contact_pressure_dq=200.0,
            depth_base_to_clay_top=1.0,
        )
    )
    assert r_oc2.consolidation_case == ConsolidationCase.OC_CASE_2
    assert r_oc2.Cs_used == pytest.approx(0.06)
    assert r_oc2.settlement_mm > 0.0


def test_eccentricity_liftoff_overturning_and_along_l() -> None:
    # Lift-off B/6 < e < B/2
    r_lift = compute_one_way_eccentricity(
        EccentricityInput(
            shape=FoundationShape.RECTANGULAR,
            width_B=2.0,
            length_L=4.0,
            depth_Df=1.0,
            gamma=18.0,
            cohesion_c=0.0,
            phi_deg=35.0,
            vertical_load_Q=800.0,
            moment_M=400.0,  # e = 0.5 > B/6=0.333
            direction=EccentricityDirection.ALONG_B,
        )
    )
    assert not r_lift.in_middle_third
    assert not r_lift.overturning_unstable
    assert r_lift.q_min == 0.0
    assert r_lift.q_max == pytest.approx(4 * 800 / (3 * 4 * (2 - 1)), abs=1e-6)

    # Overturning e >= B/2
    r_over = compute_one_way_eccentricity(
        EccentricityInput(
            shape=FoundationShape.SQUARE,
            width_B=2.0,
            length_L=None,
            depth_Df=1.0,
            gamma=18.0,
            cohesion_c=0.0,
            phi_deg=35.0,
            vertical_load_Q=500.0,
            eccentricity_e=1.05,
        )
    )
    assert r_over.overturning_unstable
    assert r_over.q_max is None

    # Along L direction
    r_along_l = compute_one_way_eccentricity(
        EccentricityInput(
            shape=FoundationShape.RECTANGULAR,
            width_B=2.0,
            length_L=4.0,
            depth_Df=1.0,
            gamma=18.0,
            cohesion_c=10.0,
            phi_deg=30.0,
            vertical_load_Q=900.0,
            eccentricity_e=0.4,
            direction=EccentricityDirection.ALONG_L,
        )
    )
    assert r_along_l.in_middle_third
    assert r_along_l.B_eff == pytest.approx(2.0)
    assert r_along_l.L_eff == pytest.approx(3.2)


def test_module_f_load_settlement_and_all_plots() -> None:
    bc_in = BearingCapacityInput(
        method=BearingCapacityMethod.DAS_GENERAL,
        shape=FoundationShape.SQUARE,
        width_B=2.0,
        length_L=2.0,
        depth_Df=1.2,
        gamma=17.5,
        gamma_sat=None,
        cohesion_c=15.0,
        phi_deg=30.0,
        factor_of_safety=3.0,
    )
    for sem in ElasticSettlementMethod:
        ls_in = LoadSettlementInput(
            bc_input=bc_in,
            settlement_method=sem,
            mayne_input=MaynePoulosInput(FoundationShape.SQUARE, 2.0, None, 1.2, 0.4, 100.0, 2e7, 15000.0, 1200.0, 0.3, 6.0),
            schmertmann_input=SchmertmannInput(FoundationShape.SQUARE, 2.0, None, 1.2, 17.5, 100.0, [SchmertmannLayer(0.0, 6.0, qc_kpa=4000.0)]),
            burland_input=BurlandBurbidgeInput(FoundationShape.SQUARE, 2.0, None, 1.2, 100.0, 18.0),
        )
        res_ls = compute_load_settlement_curve(ls_in)
        assert res_ls.settlement_hyperbolic_mm[0] == 0.0
        assert res_ls.pressure_kpa[-1] == pytest.approx(res_ls.q_u)
        assert res_ls.S_e_at_qu_mm > res_ls.S_e_at_qall_mm > 0.0
        fig_ls = plot_load_settlement(res_ls, False)
        plt.close(fig_ls)

    # Smoke-test every plotting helper
    r_bc = compute_general_bearing_capacity(bc_in)
    plt.close(plot_general_bc_comparison(bc_in, r_bc))

    s_in = SlopeBearingInput(SlopeMethod.MEYERHOF_1957, 1.5, 1.5, 1.5, 6.0, 30.0, 16.8, 0.0, 40.0)
    plt.close(plot_slope_sensitivity(s_in, compute_slope_bearing_capacity(s_in)))

    u_in = UpliftInput(UpliftSoilType.GRANULAR, FoundationShape.CIRCULAR, 1.5, None, 1.5, 17.4, phi_deg=35.0)
    plt.close(plot_uplift_curve(u_in, compute_uplift_capacity(u_in)))

    mp_in = MaynePoulosInput(FoundationShape.SQUARE, 2.0, None, 1.2, 0.4, 150.0, 2e7, 15000.0, 1200.0, 0.3, 6.0)
    plt.close(plot_mayne_poulos(mp_in, compute_mayne_poulos_settlement(mp_in)))

    sc_in = SchmertmannInput(FoundationShape.SQUARE, 2.0, None, 1.2, 17.5, 150.0, [SchmertmannLayer(0.0, 6.0, qc_kpa=4000.0)])
    plt.close(plot_schmertmann(sc_in, compute_schmertmann_settlement(sc_in)))

    bb_in = BurlandBurbidgeInput(FoundationShape.SQUARE, 2.0, None, 1.2, 120.0, 12.0)
    plt.close(plot_burland_burbidge(bb_in, compute_burland_burbidge_settlement(bb_in)))

    co_in = ConsolidationInput(2.8, 0.92, 140.0, Cc=0.333, delta_sigma_av=72.0)
    plt.close(plot_consolidation(co_in, compute_consolidation_settlement(co_in)))

    ec_in = EccentricityInput(FoundationShape.STRIP, 2.0, None, 1.5, 16.5, 0.0, 40.0, 1000.0, eccentricity_e=0.2)
    plt.close(plot_eccentricity(ec_in, compute_one_way_eccentricity(ec_in)))
