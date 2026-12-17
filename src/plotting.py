"""High-resolution Matplotlib visualizations for Modules A-F."""

from __future__ import annotations

import math
from dataclasses import replace

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np

from src.bearing_capacity import (
    compute_general_bearing_capacity,
    compute_slope_bearing_capacity,
    compute_uplift_capacity,
)
from src.chart_data import FIG_5_18_DATA
from src.models import (
    BearingCapacityInput,
    BearingCapacityMethod,
    BearingCapacityResult,
    BurlandBurbidgeInput,
    BurlandBurbidgeResult,
    BurlandSandState,
    ConsolidationInput,
    ConsolidationResult,
    EccentricityDirection,
    EccentricityInput,
    EccentricityResult,
    FoundationShape,
    LoadSettlementResult,
    MaynePoulosInput,
    MaynePoulosResult,
    SchmertmannInput,
    SchmertmannResult,
    SlopeBearingInput,
    SlopeBearingResult,
    UpliftInput,
    UpliftResult,
    resolve_plan_dimensions,
)
from src.settlement import compute_burland_burbidge_settlement

# Consistent professional styling
plt.rcParams.update({
    "axes.edgecolor": "#334155",
    "axes.linewidth": 0.9,
    "grid.color": "#cbd5e1",
    "grid.linestyle": "--",
    "grid.linewidth": 0.6,
    "font.size": 9.5,
})

BLUE = "#0284c7"
DARK_BLUE = "#0f172a"
TEAL = "#0d9488"
AMBER = "#d97706"
RED = "#dc2626"
SLATE = "#64748b"


def plot_general_bc_comparison(
    inp: BearingCapacityInput,
    res: BearingCapacityResult,
) -> plt.Figure:
    """Plot footing + GWT schematic alongside 4-method bearing capacity comparison."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=160)

    B = inp.width_B
    Df = inp.depth_Df
    y_max = max(Df + 1.4 * B, 2.5)

    # Left panel: Foundation & GWT schematic
    ax1.add_patch(patches.Rectangle((-1.2 * B, 0.0), 2.4 * B, y_max, color="#f8fafc", zorder=0))
    ax1.axhline(0.0, color="#475569", lw=1.4, label="Ground Surface")

    # Failure wedge zone depth B below base
    ax1.add_patch(
        patches.Rectangle(
            (-0.9 * B, Df), 1.8 * B, B,
            facecolor="#fef3c7", edgecolor=AMBER, ls="--", lw=1.0, alpha=0.55,
            label="Failure Wedge Zone (B)"
        )
    )
    # Footing
    footing_h = max(0.25, 0.18 * Df if Df > 0 else 0.3)
    ax1.add_patch(
        patches.Rectangle(
            (-0.5 * B, Df - footing_h), B, footing_h,
            facecolor="#94a3b8", edgecolor="#1e293b", lw=1.4, zorder=3
        )
    )
    ax1.add_patch(
        patches.Rectangle(
            (-0.15 * B, 0.0), 0.3 * B, max(0.0, Df - footing_h),
            facecolor="#cbd5e1", edgecolor="#1e293b", lw=1.2, zorder=3
        )
    )

    # Load arrow (inclined if beta > 0)
    beta_rad = math.radians(inp.load_inclination_beta_deg)
    arrow_len = 0.42 * B
    dx = arrow_len * math.sin(beta_rad)
    dy = arrow_len * math.cos(beta_rad)
    y_col_top = max(0.0, Df - footing_h) if Df > footing_h else Df - footing_h
    ax1.annotate(
        "", xy=(0.0, y_col_top), xytext=(-dx, -dy),
        arrowprops=dict(arrowstyle="-|>", lw=2.0, color=RED), zorder=5
    )
    lbl_q = f"Q_all={res.Q_all:.1f} {'kN/m' if res.is_per_unit_length else 'kN'}"
    if inp.load_inclination_beta_deg > 0:
        lbl_q += f" (beta={inp.load_inclination_beta_deg:.0f} deg)"
    ax1.text(0.0, -dy - 0.08 * B, lbl_q, ha="center", va="bottom", color=RED, fontweight="bold", fontsize=8.5)

    if inp.gwt_depth_m is not None and inp.gwt_depth_m <= y_max:
        zw = inp.gwt_depth_m
        ax1.axhline(zw, color=BLUE, ls="-.", lw=1.8, label=f"GWT (z_w={zw:.2f} m)")
        ax1.text(0.88 * B, zw - 0.06 * y_max, "GWT", color=BLUE, fontweight="bold", fontsize=8.5, ha="right")

    ax1.text(0.0, Df + 0.5 * B, f"B = {B:.2f} m, Df = {Df:.2f} m\n{res.gwt_case.name}",
             ha="center", va="center", fontsize=8.5, color="#334155")
    ax1.set_xlim(-1.15 * B, 1.15 * B)
    ax1.set_ylim(y_max, -0.90 * B)
    ax1.set_xlabel("Horizontal Distance (m)")
    ax1.set_ylabel("Depth Below Ground Surface (m)")
    ax1.set_title("Footing Geometry & Groundwater Table")
    ax1.legend(loc="lower right", fontsize=7.5, framealpha=0.92)
    ax1.grid(True, alpha=0.4)

    # Right panel: 4-Method comparison
    methods = [
        (BearingCapacityMethod.TERZAGHI, "Terzaghi\n(1943)"),
        (BearingCapacityMethod.MEYERHOF, "Meyerhof\n(1963)"),
        (BearingCapacityMethod.HANSEN, "Hansen\n(1970)"),
        (BearingCapacityMethod.DAS_GENERAL, "Das General\n(Sec. 3.6)"),
    ]
    labels, qu_vals, qall_vals = [], [], []
    for m_enum, m_lbl in methods:
        labels.append(m_lbl)
        if m_enum == inp.method:
            qu_vals.append(res.q_u)
            qall_vals.append(res.q_all)
        else:
            r_other = compute_general_bearing_capacity(replace(inp, method=m_enum))
            qu_vals.append(r_other.q_u)
            qall_vals.append(r_other.q_all)

    x = np.arange(len(labels))
    w = 0.36
    bars1 = ax2.bar(x - w / 2, qu_vals, width=w, color=BLUE, alpha=0.85, label="q_u (Ultimate)")
    bars2 = ax2.bar(x + w / 2, qall_vals, width=w, color=TEAL, alpha=0.85, label=f"q_all (FS={inp.factor_of_safety:.1f})")

    sel_idx = [m[0] for m in methods].index(inp.method)
    bars1[sel_idx].set_edgecolor(DARK_BLUE)
    bars1[sel_idx].set_linewidth(2.0)
    bars2[sel_idx].set_edgecolor(DARK_BLUE)
    bars2[sel_idx].set_linewidth(2.0)

    for b in list(bars1) + list(bars2):
        h = b.get_height()
        ax2.text(b.get_x() + b.get_width() / 2, h, f"{h:.0f}", ha="center", va="bottom", fontsize=7.5)

    ax2.set_ylim(0, max(qu_vals) * 1.15)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels)
    ax2.set_ylabel("Bearing Pressure (kPa)")
    ax2.set_title("Cross-Method Comparison (Selected Method Highlighted)")
    ax2.legend(fontsize=8)
    ax2.grid(True, axis="y", alpha=0.5)

    fig.tight_layout()
    return fig


def plot_slope_sensitivity(
    inp: SlopeBearingInput,
    res: SlopeBearingResult,
) -> plt.Figure:
    """Plot slope-foundation geometry and q_u sensitivity vs setback ratio."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3), dpi=160)

    B = inp.width_B
    H = inp.slope_height_H
    b = inp.setback_b
    Df = inp.depth_Df
    beta_rad = math.radians(max(1.0, min(89.0, inp.slope_angle_beta_deg)))
    slope_run = H / math.tan(beta_rad) if inp.slope_angle_beta_deg > 0 else 2.0 * H

    # Slope profile coordinates (crest at x = 0, y = 0; toe at x = -slope_run, y = -H)
    sx = [-slope_run - 1.5 * B, -slope_run, 0.0, b + 2.5 * B]
    sy = [-H, -H, 0.0, 0.0]
    ax1.plot(sx, sy, color="#334155", lw=2.0)
    ax1.fill_between(sx, sy, -H - 0.5 * B, color="#f1f5f9", zorder=0)

    # Footing
    fh = max(0.25, 0.25 * Df if Df > 0 else 0.3)
    ax1.add_patch(patches.Rectangle((b, -Df), B, fh, facecolor="#94a3b8", edgecolor="#0f172a", lw=1.4, zorder=3))
    ax1.annotate("", xy=(b + 0.5 * B, -Df + fh), xytext=(b + 0.5 * B, -Df + fh + 0.8),
                 arrowprops=dict(arrowstyle="<|-", lw=2.0, color=RED))
    ax1.text(b + 0.5 * B, -Df + fh + 0.9, f"q_u={res.q_u:.0f} kPa", ha="center", color=RED, fontweight="bold", fontsize=8.5)
    ax1.text(b + 0.5 * B, -Df - 0.25, f"B={B:.2f}m, b={b:.2f}m\nDf={Df:.2f}m", ha="center", va="top", fontsize=8)
    ax1.text(
        -0.35 * slope_run,
        -0.68 * H,
        f"H={H:.1f}m\nbeta={inp.slope_angle_beta_deg:.0f} deg",
        fontsize=8,
        ha="center",
        va="top",
    )
    ax1.set_xlim(min(sx), max(sx))
    ax1.set_ylim(-H - 0.4 * B, max(1.5, Df + 1.5))
    ax1.set_xlabel("Horizontal Distance from Crest (m)")
    ax1.set_ylabel("Elevation Relative to Crest (m)")
    ax1.set_title("Foundation on Top of Slope (Das Fig. 4.14)")
    ax1.grid(True, alpha=0.4)

    # Right panel: sensitivity to setback b/B
    max_bb = 2.0 if inp.method.value == "graham_1988" else 5.0
    bb_vals = np.linspace(0.0, max_bb, 30)
    qu_curve = []
    for bb in bb_vals:
        r_tmp = compute_slope_bearing_capacity(replace(inp, setback_b=float(bb * B)))
        qu_curve.append(r_tmp.q_u)

    ax2.plot(bb_vals, qu_curve, color=BLUE, lw=2.2, label="Ultimate Capacity q_u(b/B)")
    cur_bb = b / B
    ax2.scatter([cur_bb], [res.q_u], color=RED, s=65, zorder=5, label=f"Design Point (b/B={cur_bb:.2f}, q_u={res.q_u:.1f} kPa)")
    ax2.axhline(res.q_all, color=TEAL, ls="--", lw=1.4, label=f"Allowable q_all = {res.q_all:.1f} kPa")
    ax2.set_xlabel("Setback Ratio b / B")
    ax2.set_ylabel("Bearing Capacity (kPa)")
    ax2.set_title("Setback Distance Sensitivity")
    ax2.legend(fontsize=8)
    ax2.grid(True, alpha=0.5)

    fig.tight_layout()
    return fig


def plot_uplift_curve(inp: UpliftInput, res: UpliftResult) -> plt.Figure:
    """Plot uplift foundation schematic and breakout factor vs Df/B curve."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.2), dpi=160)

    B = inp.width_B
    Df = inp.depth_Df
    ax1.axhline(0.0, color="#475569", lw=1.5)
    ax1.add_patch(patches.Rectangle((-1.3 * B, 0.0), 2.6 * B, Df + 0.7 * B, color="#f8fafc", zorder=0))
    fh = max(0.2, 0.15 * B)
    ax1.add_patch(patches.Rectangle((-0.5 * B, Df - fh), B, fh, facecolor="#94a3b8", edgecolor="#0f172a", lw=1.4, zorder=3))
    ax1.add_patch(patches.Rectangle((-0.14 * B, 0.0), 0.28 * B, max(0.0, Df - fh), facecolor="#cbd5e1", edgecolor="#0f172a", lw=1.2, zorder=3))
    ax1.annotate("", xy=(0.0, -0.55 * B), xytext=(0.0, 0.0),
                 arrowprops=dict(arrowstyle="-|>", lw=2.2, color=RED), zorder=5)
    ax1.text(0.0, -0.62 * B, f"Q_u = {res.Q_u:.1f} kN\nQ_all = {res.Q_all:.1f} kN",
             ha="center", va="bottom", color=RED, fontweight="bold", fontsize=8.5)
    ax1.text(0.0, Df + 0.35 * B, f"Df/B = {res.df_over_b:.2f} ({'Deep' if res.is_deep else 'Shallow'})\n(Df/B)cr = {res.df_over_b_cr:.2f}",
             ha="center", va="center", fontsize=8.5)
    ax1.set_xlim(-1.25 * B, 1.25 * B)
    ax1.set_ylim(Df + 0.6 * B, -1.15 * B)
    ax1.set_xlabel("Horizontal Distance (m)")
    ax1.set_ylabel("Depth (m)")
    ax1.set_title("Foundation Uplift Schematic")
    ax1.grid(True, alpha=0.4)

    max_df_b = max(res.df_over_b_cr * 1.35, res.df_over_b * 1.25, 2.0)
    ratios = np.linspace(0.2, max_df_b, 35)
    bf_vals = []
    for r in ratios:
        r_tmp = compute_uplift_capacity(replace(inp, depth_Df=float(r * B)))
        bf_vals.append(r_tmp.breakout_factor)

    lbl_bf = "F_q" if inp.soil_type.value == "granular" else "F_c"
    ax2.plot(ratios, bf_vals, color=BLUE, lw=2.2, label=f"Breakout Factor {lbl_bf}(Df/B)")
    ax2.axvline(res.df_over_b_cr, color=AMBER, ls="--", lw=1.4, label=f"(Df/B)_cr = {res.df_over_b_cr:.2f}")
    ax2.scatter([res.df_over_b], [res.breakout_factor], color=RED, s=65, zorder=5,
                label=f"Design Point ({res.df_over_b:.2f}, {res.breakout_factor:.2f})")
    ax2.set_xlabel("Embedment Ratio Df / B")
    ax2.set_ylabel(f"Breakout Factor {lbl_bf}")
    ax2.set_title("Breakout Factor Transition (Shallow to Deep)")
    ax2.legend(fontsize=8)
    ax2.grid(True, alpha=0.5)

    fig.tight_layout()
    return fig


def plot_mayne_poulos(inp: MaynePoulosInput, res: MaynePoulosResult) -> plt.Figure:
    """Plot Es(z) profile and Fig. 5.18 I_G curve position for Mayne & Poulos."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.2), dpi=160)

    zs = np.linspace(0.0, inp.compressible_thickness_H, 40)
    es_vals = inp.soil_modulus_Eo + inp.modulus_gradient_k * zs
    ax1.plot(es_vals, zs, color=TEAL, lw=2.2, label="E_s(z) = E_o + k z")
    ax1.fill_betweenx(zs, 0, es_vals, color=TEAL, alpha=0.12)
    ax1.axhline(inp.compressible_thickness_H, color=DARK_BLUE, lw=2.0, ls="--", label="Rigid Base (z = H)")
    ax1.invert_yaxis()
    ax1.set_xlabel("Soil Modulus E_s (kPa)")
    ax1.set_ylabel("Depth Below Foundation Base z (m)")
    ax1.set_title("Linear Modulus Profile (Das Fig. 5.17)")
    ax1.legend(fontsize=8)
    ax1.grid(True, alpha=0.5)

    for h_ratio, (lbs, igs) in sorted(FIG_5_18_DATA.items()):
        betas = 10.0 ** np.asarray(lbs)
        lbl = ">30" if h_ratio == 30.0 else f"H/Be={h_ratio:g}"
        ax2.semilogx(betas, igs, lw=1.4, label=lbl)
    ax2.scatter([min(max(res.beta, 0.01), 100.0)], [res.IG], color=RED, s=75, marker="*", zorder=6,
                label=f"Design (beta={res.beta:.2f}, I_G={res.IG:.3f})")
    ax2.set_xlabel("Normalized Modulus Ratio beta = E_o / (k B_e)")
    ax2.set_ylabel("Influence Factor I_G")
    ax2.set_title("Digitized Fig. 5.18 & Lookup Point")
    ax2.legend(fontsize=7.2, ncol=2, loc="upper left")
    ax2.grid(True, which="both", alpha=0.45)

    fig.tight_layout()
    return fig


def plot_schmertmann(inp: SchmertmannInput, res: SchmertmannResult) -> plt.Figure:
    """Plot Es(z) step profile and Schmertmann Iz(z) strain influence diagram (Das Fig. 5.23)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=160, sharey=True)

    # Left: Es(z) stepped profile across sub-layers
    for row in res.table_rows:
        ax1.fill_betweenx([row.z_top, row.z_bottom], 0, row.Es_kpa, color=TEAL, alpha=0.2, edgecolor=TEAL, lw=1.5)
        ax1.text(row.Es_kpa * 0.5, row.z_mid, f"Es={row.Es_kpa:.0f}", ha="center", va="center", fontsize=7.5)
    ax1.invert_yaxis()
    ax1.set_xlabel("Soil Modulus E_s (kPa)")
    ax1.set_ylabel("Depth Below Foundation Base z (m)")
    ax1.set_title("Layered Soil Modulus Profile")
    ax1.grid(True, alpha=0.5)

    # Right: Iz(z) diagram
    z_pts = [0.0, res.z1, res.z2]
    iz_pts = [res.Iz0, res.Iz_peak, 0.0]
    ax2.plot(iz_pts, z_pts, color=BLUE, lw=2.4, label="Strain Influence Factor I_z(z)")
    ax2.fill_betweenx(z_pts, 0, iz_pts, color=BLUE, alpha=0.14)
    for row in res.table_rows:
        ax2.axhline(row.z_bottom, color=SLATE, ls=":", lw=0.9)
        ax2.scatter([row.Iz_mid], [row.z_mid], color=RED, s=28, zorder=5)
        ax2.text(row.Iz_mid + 0.02, row.z_mid, f"#{row.layer_index}: Iz={row.Iz_mid:.3f}", va="center", fontsize=7.5)

    ax2.set_xlim(0.0, max(iz_pts) * 1.35)
    ax2.set_xlabel("Strain Influence Factor I_z")
    ax2.set_title(f"Schmertmann I_z Diagram (z1={res.z1:.2f}m, z2={res.z2:.2f}m)")
    ax2.legend(fontsize=8, loc="lower right")
    ax2.grid(True, alpha=0.5)

    fig.tight_layout()
    return fig


def plot_burland_burbidge(inp: BurlandBurbidgeInput, res: BurlandBurbidgeResult) -> plt.Figure:
    """Plot Burland & Burbidge pressure-settlement sensitivity curve."""
    fig, ax = plt.subplots(figsize=(7.2, 4.0), dpi=160)

    q_max_plot = max(inp.net_pressure_qnet * 1.6, (inp.preconsolidation_sigma_c or 0.0) * 1.5, 50.0)
    qs = np.linspace(0.0, q_max_plot, 50)
    ses = [
        compute_burland_burbidge_settlement(replace(inp, net_pressure_qnet=float(q))).settlement_mm
        for q in qs
    ]
    ax.plot(qs, ses, color=BLUE, lw=2.2, label="S_e(q_net)")
    if inp.sand_state == BurlandSandState.OC and inp.preconsolidation_sigma_c is not None:
        ax.axvline(inp.preconsolidation_sigma_c, color=AMBER, ls="--", lw=1.4,
                   label=f"sigma'_c = {inp.preconsolidation_sigma_c:.1f} kPa")
    ax.scatter([inp.net_pressure_qnet], [res.settlement_mm], color=RED, s=65, zorder=5,
               label=f"Design ({inp.net_pressure_qnet:.1f} kPa, {res.settlement_mm:.2f} mm)")
    ax.set_xlabel("Net Bearing Pressure q_net (kPa)")
    ax.set_ylabel("Elastic Settlement S_e (mm)")
    ax.set_title("Burland & Burbidge (1985) Settlement vs. Net Pressure")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.5)
    fig.tight_layout()
    return fig


def plot_consolidation(inp: ConsolidationInput, res: ConsolidationResult) -> plt.Figure:
    """Plot e vs. log10(sigma') consolidation path for single-layer clay."""
    fig, ax = plt.subplots(figsize=(7.5, 4.2), dpi=160)

    s0 = inp.initial_effective_stress_sigma0
    sc = res.sigma_c_used
    sf = s0 + res.delta_sigma_av_used
    e0 = inp.initial_void_ratio_e0
    ef = e0 - res.delta_e

    if sc > s0 * (1.0 + 1e-6):
        cs = res.Cs_used or (res.Cc_used / 5.0)
        ec = e0 - cs * math.log10(sc / s0)
        # Recompression line from s0*0.5 to sc, then virgin curve to max(sf, sc)*1.5
        s_re = np.linspace(0.6 * s0, sc, 20)
        e_re = e0 - cs * np.log10(s_re / s0)
        s_vir = np.linspace(sc, max(sf, sc) * 1.4, 25)
        e_vir = ec - res.Cc_used * np.log10(s_vir / sc)
        ax.semilogx(s_re, e_re, color=TEAL, lw=2.2, label=f"Recompression Slope C_s={cs:.3f}")
        ax.semilogx(s_vir, e_vir, color=BLUE, lw=2.2, label=f"Virgin Compression Slope C_c={res.Cc_used:.3f}")
        ax.scatter([sc], [ec], color=AMBER, s=60, zorder=5, label=f"sigma'_c = {sc:.1f} kPa")
    else:
        s_vir = np.linspace(0.6 * s0, max(sf, s0) * 1.4, 30)
        e_vir = e0 - res.Cc_used * np.log10(s_vir / s0)
        ax.semilogx(s_vir, e_vir, color=BLUE, lw=2.2, label=f"Virgin Compression Slope C_c={res.Cc_used:.3f}")

    ax.scatter([s0, sf], [e0, ef], color=RED, s=65, zorder=6)
    ax.annotate(f"Initial\n({s0:.1f} kPa, e0={e0:.3f})", (s0, e0), xytext=(10, 8), textcoords="offset points", fontsize=8)
    ax.annotate(f"Final\n({sf:.1f} kPa, e={ef:.3f})", (sf, ef), xytext=(-65, -26), textcoords="offset points", fontsize=8, color=RED)
    ax.set_xlabel("Effective Vertical Stress sigma' (kPa) [log scale]")
    ax.set_ylabel("Void Ratio e")
    ax.set_title(f"1D Consolidation Path — S_c = {res.settlement_mm:.2f} mm")
    ax.legend(fontsize=8)
    ax.grid(True, which="both", alpha=0.45)
    fig.tight_layout()
    return fig


def plot_eccentricity(inp: EccentricityInput, res: EccentricityResult) -> plt.Figure:
    """Plot one-way eccentric footing cross-section and contact stress distribution."""
    fig, (ax_top, ax_bot) = plt.subplots(
        2, 1, figsize=(8.2, 5.4), dpi=160, gridspec_kw={"height_ratios": [1.0, 1.35]}
    )

    B, L_eff, _, is_strip = resolve_plan_dimensions(inp.shape, inp.width_B, inp.length_L)
    dim = B if inp.direction == EccentricityDirection.ALONG_B else L_eff
    dim_lbl = "B" if inp.direction == EccentricityDirection.ALONG_B else "L"
    e = res.eccentricity_e

    # Top panel: footing & eccentric load
    ax_top.add_patch(patches.Rectangle((0.0, 0.0), dim, 0.35, facecolor="#94a3b8", edgecolor="#0f172a", lw=1.6))
    ax_top.axvline(0.5 * dim, color=SLATE, ls="--", lw=1.0, label="Centerline")
    ax_top.axvspan(dim / 3.0, 2.0 * dim / 3.0, color="#dcfce7", alpha=0.65, label="Middle Third (Kern)")

    load_x = min(dim, 0.5 * dim + e)
    ax_top.annotate("", xy=(load_x, 0.35), xytext=(load_x, 0.95),
                    arrowprops=dict(arrowstyle="-|>", lw=2.4, color=RED))
    ax_top.text(load_x, 0.98, f"Q={inp.vertical_load_Q:.1f} {'kN/m' if is_strip else 'kN'} (e={e:.3f} m)",
                ha="center", va="bottom", color=RED, fontweight="bold", fontsize=8.5)
    if not res.overturning_unstable:
        b_prime = dim - 2.0 * e
        ax_top.plot([dim - b_prime, dim], [-0.12, -0.12], color=BLUE, lw=3.0)
        ax_top.text(dim - 0.5 * b_prime, -0.22, f"{dim_lbl}' = {b_prime:.3f} m (Effective Width)",
                    ha="center", va="top", color=BLUE, fontsize=8.5, fontweight="bold")
    ax_top.set_xlim(-0.12 * dim, 1.12 * dim)
    ax_top.set_ylim(-0.4, 1.25)
    ax_top.set_yticks([])
    ax_top.set_title(f"One-Way Eccentricity Along {dim_lbl} ({dim_lbl} = {dim:.2f} m)")
    ax_top.legend(loc="upper left", fontsize=7.5)

    # Bottom panel: Contact stress diagram (upward reactions shown downward/positive magnitude)
    xs = np.asarray(res.x_profile)
    qs = np.asarray(res.q_profile)
    if res.overturning_unstable:
        ax_bot.text(0.5 * dim, 0.5, "OVERTURNING UNSTABLE (e >= B/2)\nNo Equilibrium Contact Stress",
                    ha="center", va="center", color=RED, fontsize=11, fontweight="bold")
        ax_bot.set_xlim(-0.12 * dim, 1.12 * dim)
        ax_bot.set_ylim(0, 1)
    else:
        ax_bot.plot(xs, qs, color=BLUE, lw=2.3)
        ax_bot.fill_between(xs, 0.0, qs, color=BLUE, alpha=0.2)
        if not res.in_middle_third:
            lift_x = xs[1]
            ax_bot.axvspan(0.0, lift_x, color="#fee2e2", alpha=0.5, label=f"Lift-off / Separation ({lift_x:.3f} m)")
        ax_bot.scatter([xs[-1]], [res.q_max], color=RED, zorder=5)
        ax_bot.text(
            xs[-1] - 0.03 * dim,
            res.q_max * 1.07,
            f"q_max = {res.q_max:.2f} kPa",
            ha="right",
            va="top",
            color=RED,
            fontweight="bold",
            fontsize=8.5,
        )
        q_min_val = max(0.0, res.q_min or 0.0)
        if q_min_val >= 0.08 * res.q_max:
            ax_bot.text(
                xs[0] + 0.03 * dim,
                q_min_val - 0.04 * res.q_max,
                f"q_min = {res.q_min:.2f} kPa",
                ha="left",
                va="bottom",
                color=DARK_BLUE,
                fontsize=8.5,
            )
        else:
            q_min_x = xs[1] if (not res.in_middle_third and len(xs) > 1) else xs[0]
            ax_bot.text(
                q_min_x + 0.03 * dim,
                0.05 * res.q_max,
                f"q_min = {res.q_min:.2f} kPa",
                ha="left",
                va="top",
                color=DARK_BLUE,
                fontsize=8.5,
            )
        ax_bot.set_xlim(-0.12 * dim, 1.12 * dim)
        ax_bot.set_ylim(0.0, res.q_max * 1.22)
        ax_bot.invert_yaxis()
        ax_bot.set_xlabel(f"Position Across {dim_lbl} (m)")
        ax_bot.set_ylabel("Contact Pressure q (kPa)")
        ax_bot.grid(True, alpha=0.5)
        if not res.in_middle_third:
            ax_bot.legend(loc="lower left", fontsize=8)

    fig.tight_layout()
    return fig


def plot_load_settlement(res: LoadSettlementResult, is_strip: bool) -> plt.Figure:
    """Plot Ultimate Load / Pressure vs. Elastic Settlement curve (Module F)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.5), dpi=160)

    s_hyp = res.settlement_hyperbolic_mm
    s_lin = res.settlement_linear_mm
    q_vals = res.pressure_kpa
    Q_vals = res.load_kN
    unit_f = "kN/m" if is_strip else "kN"

    # Left: Pressure q vs S_e
    ax1.plot(s_hyp, q_vals, color=BLUE, lw=2.4, label="Hyperbolic Mobilization (Kondner)")
    ax1.plot(s_lin, q_vals, color=SLATE, ls="--", lw=1.5, label=f"Linear Elastic Tangent (k_0={res.initial_stiffness_k0:.1f} kPa/mm)")
    ax1.axhline(res.q_all, color=TEAL, ls=":", lw=1.4)
    ax1.axhline(res.q_u, color=RED, ls=":", lw=1.4)
    ax1.scatter([res.S_e_at_qall_mm], [res.q_all], color=TEAL, s=65, zorder=6,
                label=f"q_all={res.q_all:.1f} kPa @ {res.S_e_at_qall_mm:.2f} mm")
    ax1.scatter([res.S_e_at_qu_mm], [res.q_u], color=RED, s=75, marker="D", zorder=6,
                label=f"q_u={res.q_u:.1f} kPa @ {res.S_e_at_qu_mm:.2f} mm")
    ax1.invert_yaxis()
    ax1.set_xlabel("Elastic Settlement S_e (mm)")
    ax1.set_ylabel("Bearing Pressure q (kPa)")
    ax1.set_title("Bearing Pressure vs. Elastic Settlement")
    ax1.legend(fontsize=7.6, loc="upper right", framealpha=0.92)
    ax1.grid(True, alpha=0.5)

    # Right: Load Q vs S_e
    ax2.plot(s_hyp, Q_vals, color=BLUE, lw=2.4, label="Total Load Q(S_e)")
    ax2.plot(s_lin, Q_vals, color=SLATE, ls="--", lw=1.5, label="Linear Tangent Load")
    ax2.axhline(res.Q_all, color=TEAL, ls=":", lw=1.4)
    ax2.axhline(res.Q_u, color=RED, ls=":", lw=1.4)
    ax2.scatter([res.S_e_at_qall_mm], [res.Q_all], color=TEAL, s=65, zorder=6,
                label=f"Q_all={res.Q_all:.1f} {unit_f}")
    ax2.scatter([res.S_e_at_qu_mm], [res.Q_u], color=RED, s=75, marker="D", zorder=6,
                label=f"Q_u={res.Q_u:.1f} {unit_f}")
    ax2.invert_yaxis()
    ax2.set_xlabel("Elastic Settlement S_e (mm)")
    ax2.set_ylabel(f"Total Applied Load Q ({unit_f})")
    ax2.set_title("Applied Load vs. Elastic Settlement")
    ax2.legend(fontsize=7.6, loc="upper right", framealpha=0.92)
    ax2.grid(True, alpha=0.5)

    fig.tight_layout()
    return fig
