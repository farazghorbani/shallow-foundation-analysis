"""Domain models, enumerations, validation helpers, and calculation report structures.

All quantities strictly use SI units:
- Length / depth / width: meters (m)
- Settlement: millimeters (mm) and meters (m)
- Stress / pressure / modulus / cohesion: kPa (kN/m^2)
- Unit weight / modulus gradient: kN/m^3 (or kPa/m)
- Force / load: kN (or kN/m for continuous/strip footings)
- Moment: kN*m (or kN*m/m for strip footings)
- Angles: degrees (deg)
- Time: years (yr)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


GAMMA_WATER_DEFAULT: float = 9.81  # kN/m^3


class FoundationShape(str, Enum):
    """Supported shallow foundation plan shapes (Note 4)."""

    STRIP = "strip"
    RECTANGULAR = "rectangular"
    SQUARE = "square"
    CIRCULAR = "circular"


class BearingCapacityMethod(str, Enum):
    """Module A general bearing capacity formulations."""

    TERZAGHI = "terzaghi"
    MEYERHOF = "meyerhof"
    HANSEN = "hansen"
    DAS_GENERAL = "das_general"


class ShearMode(str, Enum):
    """Soil shear failure mode for bearing capacity."""

    GENERAL = "general"
    LOCAL = "local"


class GWTCase(str, Enum):
    """Groundwater table effect classification per Das Sec. 3.5."""

    CASE_I = "Case I (GWT above/at foundation base: 0 <= z_w <= D_f)"
    CASE_II = "Case II (GWT within failure wedge: 0 < d < B)"
    CASE_III = "Case III (Deep GWT: d >= B, no effect)"


class SlopeMethod(str, Enum):
    """Module B.1 slope bearing capacity methods (Das Sec. 4.6)."""

    MEYERHOF_1957 = "meyerhof_1957"
    GRAHAM_1988 = "graham_1988"


class UpliftSoilType(str, Enum):
    """Module B.2 uplift soil classification (Das Sec. 4.10)."""

    GRANULAR = "granular"
    COHESIVE = "cohesive"


class ElasticSettlementMethod(str, Enum):
    """Module C elastic settlement methods."""

    MAYNE_POULOS = "mayne_poulos"
    SCHMERTMANN = "schmertmann"
    BURLAND_BURBIDGE = "burland_burbidge"


class BurlandSandState(str, Enum):
    """Overconsolidation state for Burland & Burbidge (1985) sand settlement."""

    NC = "normally_consolidated"
    OC = "overconsolidated"


class BurlandN60Trend(str, Enum):
    """Variation of N60 with depth in Burland & Burbidge (1985)."""

    CONSTANT = "constant"
    INCREASING = "increasing"
    DECREASING = "decreasing"


class EccentricityDirection(str, Enum):
    """Direction of one-way load eccentricity."""

    ALONG_B = "along_B"
    ALONG_L = "along_L"


class ConsolidationCase(str, Enum):
    """Classification of single-layer clay consolidation state (Das Sec. 1.14 / 5.15)."""

    NC = "Normally Consolidated (sigma'_0 = sigma'_c)"
    OC_CASE_1 = "Overconsolidated Case 1 (sigma'_0 + delta_sigma' <= sigma'_c)"
    OC_CASE_2 = "Overconsolidated Case 2 (sigma'_0 < sigma'_c < sigma'_0 + delta_sigma')"


@dataclass(frozen=True)
class StepRecord:
    """Single step in a descriptive step-by-step analytical solution (Module G)."""

    step_number: int
    title: str
    formula_latex: str
    substitution_latex: str
    result_text: str
    explanation: str = ""


@dataclass
class CalculationReport:
    """Complete structured engineering calculation report for any module."""

    module_name: str
    method_name: str
    inputs_summary: dict[str, str]
    steps: list[StepRecord] = field(default_factory=list)
    final_results: dict[str, str] = field(default_factory=dict)
    assumptions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Input & Result Dataclasses
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class BearingCapacityInput:
    """User inputs for Module A general bearing capacity."""

    method: BearingCapacityMethod
    shape: FoundationShape
    width_B: float  # m (diameter for circular)
    length_L: float | None  # m (ignored for strip/square/circular)
    depth_Df: float  # m
    gamma: float  # kN/m^3 (moist unit weight above GWT / bulk)
    gamma_sat: float | None  # kN/m^3 (required for GWT Case I or II)
    cohesion_c: float  # kPa
    phi_deg: float  # degrees
    factor_of_safety: float = 3.0
    load_inclination_beta_deg: float = 0.0  # degrees from vertical
    gwt_depth_m: float | None = None  # m below ground surface (None => deep/no GWT)
    shear_mode: ShearMode = ShearMode.GENERAL
    gamma_w: float = GAMMA_WATER_DEFAULT
    vertical_load_kN: float | None = None  # optional V for Hansen phi=0 inclined load


@dataclass
class BearingCapacityResult:
    """Computed outputs for Module A general bearing capacity."""

    q_u: float  # kPa (gross ultimate)
    q_net_u: float  # kPa (net ultimate)
    q_all: float  # kPa (gross allowable)
    q_all_net: float  # kPa (net allowable)
    Q_u: float  # kN (or kN/m for strip)
    Q_all: float  # kN (or kN/m for strip)
    is_per_unit_length: bool
    area: float  # m^2 (or B*1 m^2/m for strip)
    effective_q: float  # kPa
    effective_gamma: float  # kN/m^3
    gwt_case: GWTCase
    Nc: float
    Nq: float
    Ngamma: float
    shape_factors: tuple[float, float, float]  # (Fcs/sc, Fqs/sq, Fgs/sg)
    depth_factors: tuple[float, float, float]  # (Fcd/dc, Fqd/dq, Fgd/dg)
    inclination_factors: tuple[float, float, float]  # (Fci/ic, Fqi/iq, Fgi/ig)
    warnings: list[str]
    report: CalculationReport


@dataclass(frozen=True)
class SlopeBearingInput:
    """User inputs for Module B.1 shallow foundation on top of a slope (Das Sec. 4.6)."""

    method: SlopeMethod
    width_B: float  # m (continuous foundation width)
    depth_Df: float  # m
    setback_b: float  # m (distance from footing edge to slope crest)
    slope_height_H: float  # m
    slope_angle_beta_deg: float  # degrees
    gamma: float  # kN/m^3
    cohesion_c: float  # kPa (must be > 0 for cohesive phi=0, 0 for granular)
    phi_deg: float  # degrees (0 for cohesive, >0 for granular)
    factor_of_safety: float = 3.0


@dataclass
class SlopeBearingResult:
    """Computed outputs for Module B.1 slope bearing capacity."""

    q_u: float  # kPa
    q_all: float  # kPa
    Q_u_per_m: float  # kN/m
    Q_all_per_m: float  # kN/m
    factor_name: str  # "N_cq" or "N_gamma_q"
    factor_value: float
    stability_number_Ns: float | None
    warnings: list[str]
    report: CalculationReport


@dataclass(frozen=True)
class UpliftInput:
    """User inputs for Module B.2 uplift capacity of shallow foundations (Das Sec. 4.10)."""

    soil_type: UpliftSoilType
    shape: FoundationShape  # circular, square, or rectangular
    width_B: float  # m (diameter if circular)
    length_L: float | None  # m (only rectangular)
    depth_Df: float  # m
    gamma: float  # kN/m^3
    phi_deg: float = 0.0  # degrees (for granular)
    cohesion_cu: float = 0.0  # kPa (for cohesive phi=0)
    factor_of_safety: float = 3.0
    cohesive_curve: str = "average"  # "average", "lower", or "upper"


@dataclass
class UpliftResult:
    """Computed outputs for Module B.2 uplift capacity."""

    Q_u: float  # kN
    Q_all: float  # kN
    q_u_equiv: float  # kPa (Q_u / A)
    q_all_equiv: float  # kPa
    area: float  # m^2
    df_over_b: float
    df_over_b_cr: float
    is_deep: bool
    breakout_factor: float  # F_q or F_c
    extra_params: dict[str, float]
    warnings: list[str]
    report: CalculationReport


@dataclass(frozen=True)
class MaynePoulosInput:
    """User inputs for Module C.1 Mayne & Poulos (1999) elastic settlement."""

    shape: FoundationShape  # rectangular, square, or circular
    width_B: float  # m (diameter for circular)
    length_L: float | None  # m
    depth_Df: float  # m
    thickness_t: float  # m (footing thickness)
    applied_pressure_qo: float  # kPa
    footing_modulus_Ef: float  # kPa
    soil_modulus_Eo: float  # kPa (at foundation base level)
    modulus_gradient_k: float  # kPa/m
    poisson_ratio_mu: float  # dimensionless (0..0.5)
    compressible_thickness_H: float  # m (depth from base to rigid layer)


@dataclass
class MaynePoulosResult:
    """Computed outputs for Module C.1 Mayne & Poulos elastic settlement."""

    settlement_m: float
    settlement_mm: float
    Be: float  # m
    beta: float
    H_over_Be: float
    IG: float
    KF: float
    IF: float
    IE: float
    warnings: list[str]
    report: CalculationReport


@dataclass(frozen=True)
class SchmertmannLayer:
    """Subsurface layer property below foundation base for Schmertmann (1978)."""

    z_top: float  # m below foundation base
    z_bottom: float  # m below foundation base
    qc_kpa: float | None = None  # cone tip resistance in kPa
    Es_kpa: float | None = None  # direct soil modulus in kPa


@dataclass(frozen=True)
class SchmertmannInput:
    """User inputs for Module C.2 Schmertmann et al. (1978) elastic settlement."""

    shape: FoundationShape  # square, circular, rectangular, or strip
    width_B: float  # m
    length_L: float | None  # m
    depth_Df: float  # m
    gamma: float  # kN/m^3 (bulk unit weight)
    applied_pressure_qbar: float  # kPa (gross pressure at foundation base)
    layers: list[SchmertmannLayer]
    creep_time_years: float = 10.0  # >= 0.1 yr
    gamma_sat: float | None = None
    gwt_depth_m: float | None = None  # m below ground surface
    gamma_w: float = GAMMA_WATER_DEFAULT


@dataclass
class SchmertmannSublayerRow:
    """Calculated row for Table 5.11 in Schmertmann method."""

    layer_index: int
    z_top: float
    z_bottom: float
    delta_z: float
    z_mid: float
    Es_kpa: float
    Iz_mid: float
    Iz_over_Es_dz: float


@dataclass
class SchmertmannResult:
    """Computed outputs for Module C.2 Schmertmann elastic settlement."""

    settlement_m: float
    settlement_mm: float
    z1: float  # m
    z2: float  # m
    Iz0: float
    Iz_peak: float
    q_overburden: float  # kPa at base
    q_net: float  # kPa (qbar - q)
    qz1_eff: float  # kPa at depth Df + z1
    C1: float
    C2: float
    sum_Iz_Es_dz: float  # m^3/kN = m/kPa
    table_rows: list[SchmertmannSublayerRow]
    warnings: list[str]
    report: CalculationReport


@dataclass(frozen=True)
class BurlandBurbidgeInput:
    """User inputs for Module C.3 Burland & Burbidge (1985) sand settlement."""

    shape: FoundationShape  # square, circular, rectangular, or strip
    width_B: float  # m
    length_L: float | None  # m
    depth_Df: float  # m
    net_pressure_qnet: float  # kPa
    N60_avg: float  # field average N60 inside influence zone (before gravel/GWT adj.)
    sand_state: BurlandSandState = BurlandSandState.NC
    preconsolidation_sigma_c: float | None = None  # kPa (required if OC)
    N60_trend: BurlandN60Trend = BurlandN60Trend.INCREASING
    compressible_thickness_H: float | None = None  # m (for alpha_3 & Case III)
    is_gravelly: bool = False
    is_fine_silty_below_gwt: bool = False
    apply_das_double_reduction_typo: bool = False  # default False => original B&B (1985)
    creep_time_years: float | None = None  # optional time factor f_t if > 3 yr


@dataclass
class BurlandBurbidgeResult:
    """Computed outputs for Module C.3 Burland & Burbidge settlement."""

    settlement_m: float
    settlement_mm: float
    z_prime: float  # m (depth of stress influence)
    N60_adjusted: float
    alpha1: float
    alpha2: float
    alpha3: float
    q_prime: float  # kPa
    shape_factor_term: float
    warnings: list[str]
    report: CalculationReport


@dataclass(frozen=True)
class ConsolidationInput:
    """User inputs for Module D single-layer primary consolidation settlement."""

    clay_thickness_Hc: float  # m
    initial_void_ratio_e0: float
    initial_effective_stress_sigma0: float  # kPa (average before load)
    preconsolidation_stress_sigma_c: float | None = None  # kPa (None => NC clay)
    Cc: float | None = None  # compression index (or derived from lab points)
    Cs: float | None = None  # swelling index (defaults to Cc/5 if OC and omitted)
    delta_sigma_av: float | None = None  # kPa direct average stress increase
    delta_sigma_top: float | None = None  # kPa (Simpson's rule)
    delta_sigma_mid: float | None = None
    delta_sigma_bot: float | None = None
    # Optional 2:1 stress distribution inputs (used if delta_sigma_av and Simpson are None)
    footing_shape: FoundationShape | None = None
    footing_B: float | None = None
    footing_L: float | None = None
    net_contact_pressure_dq: float | None = None  # kPa at footing base
    depth_base_to_clay_top: float | None = None  # m
    # Optional lab points to derive Cc
    lab_e1: float | None = None
    lab_sigma1: float | None = None
    lab_e2: float | None = None
    lab_sigma2: float | None = None


@dataclass
class ConsolidationResult:
    """Computed outputs for Module D primary consolidation settlement."""

    settlement_m: float
    settlement_mm: float
    consolidation_case: ConsolidationCase
    Cc_used: float
    Cs_used: float | None
    sigma_c_used: float
    delta_sigma_av_used: float
    delta_sigma_t_m_b: tuple[float, float, float] | None
    delta_e: float
    ocr: float
    warnings: list[str]
    report: CalculationReport


@dataclass(frozen=True)
class EccentricityInput:
    """User inputs for Module E one-way eccentric footing analysis (Das Sec. 3.9-3.10)."""

    shape: FoundationShape  # strip, rectangular, or square
    width_B: float  # m
    length_L: float | None  # m
    depth_Df: float  # m
    gamma: float  # kN/m^3
    cohesion_c: float  # kPa
    phi_deg: float  # deg
    vertical_load_Q: float  # kN (or kN/m for strip)
    moment_M: float | None = None  # kN*m (or kN*m/m)
    eccentricity_e: float | None = None  # m (direct input if M is None)
    direction: EccentricityDirection = EccentricityDirection.ALONG_B
    factor_of_safety: float = 3.0
    gamma_sat: float | None = None
    gwt_depth_m: float | None = None
    gamma_w: float = GAMMA_WATER_DEFAULT


@dataclass
class EccentricityResult:
    """Computed outputs for Module E one-way eccentricity."""

    eccentricity_e: float  # m
    moment_M: float  # kN*m (or kN*m/m)
    e_over_dim: float
    in_middle_third: bool
    overturning_unstable: bool
    q_max: float | None  # kPa (None if e >= B/2)
    q_min: float | None  # kPa (0 if B/6 < e < B/2, None if e >= B/2)
    contact_length: float  # m
    B_eff: float  # m
    L_eff: float  # m
    # Effective Area Method (Meyerhof 1953)
    q_u_effective_area: float | None  # kPa on A'
    Q_ult_effective_area: float | None  # kN (or kN/m)
    FS_effective_area: float | None
    # Reduction Factor Method (Purkayastha & Char 1977)
    R_k: float | None
    q_u_reduction_method: float | None
    Q_ult_reduction_method: float | None
    FS_reduction_method: float | None
    # Plotting coordinates along eccentric axis [0, dim]
    x_profile: list[float]
    q_profile: list[float]
    warnings: list[str]
    report: CalculationReport


@dataclass(frozen=True)
class LoadSettlementInput:
    """Inputs for Module F load vs. elastic settlement curve."""

    bc_input: BearingCapacityInput
    settlement_method: ElasticSettlementMethod
    # Method-specific parameters
    mayne_input: MaynePoulosInput | None = None
    schmertmann_input: SchmertmannInput | None = None
    burland_input: BurlandBurbidgeInput | None = None
    failure_ratio_Rf: float = 0.85  # Kondner hyperbolic failure ratio (0 < Rf < 1)
    n_points: int = 80


@dataclass
class LoadSettlementResult:
    """Outputs for Module F load vs. elastic settlement curve."""

    q_u: float  # kPa
    q_all: float  # kPa
    Q_u: float  # kN (or kN/m)
    Q_all: float  # kN (or kN/m)
    initial_stiffness_k0: float  # kPa/mm
    S_e_at_qall_mm: float
    S_e_linear_at_qall_mm: float
    S_e_at_qu_mm: float
    S_e_linear_at_qu_mm: float
    pressure_kpa: list[float]
    load_kN: list[float]
    settlement_hyperbolic_mm: list[float]
    settlement_linear_mm: list[float]
    warnings: list[str]
    report: CalculationReport


# ---------------------------------------------------------------------------
# Validation Helpers
# ---------------------------------------------------------------------------

def validate_positive(name: str, value: float) -> None:
    """Ensure a physical parameter is strictly positive (> 0)."""
    if value <= 0.0:
        raise ValueError(f"{name} must be strictly positive (> 0); got {value}.")


def validate_non_negative(name: str, value: float) -> None:
    """Ensure a physical parameter is non-negative (>= 0)."""
    if value < 0.0:
        raise ValueError(f"{name} must be non-negative (>= 0); got {value}.")


def resolve_plan_dimensions(
    shape: FoundationShape,
    width_B: float,
    length_L: float | None,
) -> tuple[float, float, float, bool]:
    """Return normalized (B, L_effective, area, is_per_unit_length) for any foundation shape."""
    import math

    validate_positive("Foundation width/diameter B", width_B)
    if shape == FoundationShape.STRIP:
        return width_B, math.inf, width_B * 1.0, True
    if shape == FoundationShape.SQUARE:
        return width_B, width_B, width_B * width_B, False
    if shape == FoundationShape.CIRCULAR:
        area = 0.25 * math.pi * (width_B ** 2)
        return width_B, width_B, area, False
    # Rectangular
    if length_L is None:
        raise ValueError("Rectangular foundation requires length_L.")
    validate_positive("Foundation length L", length_L)
    if length_L < width_B:
        raise ValueError(
            f"Foundation length L ({length_L:.3f} m) must be >= width B ({width_B:.3f} m)."
        )
    return width_B, length_L, width_B * length_L, False
