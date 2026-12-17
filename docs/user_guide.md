# User Guide — Shallow Foundation Analysis Software (AFE05 Project 1, ID Digit 7)

## 1. Overview & Technical Scope
This application performs classical analytical and semi-empirical bearing capacity and settlement analyses of shallow foundations strictly in **SI units** (`m`, `mm`, `kN`, `kPa`, `kN/m³`, `deg`, `years`) based on **Braja M. Das, *Principles of Foundation Engineering*, SI 7th Edition**.

### Implemented Modules (Student ID Ending in `7` + All 3 Bonuses)
- **Module A — General Bearing Capacity:** Terzaghi (1943), Meyerhof (1963), Hansen (1970), and Das General Bearing Capacity Equation (Sec. 3.6), supporting Strip, Rectangular, Square, and Circular footings, $c'\text{--}\phi'$, $\phi=0$ clay, and $c'=0$ sand, general/local shear, and Groundwater Table Cases I, II, and III (Eqs. 3.16–3.18).
- **Module B.1 — Bearing Capacity on Top of a Soil Slope (ID Digit 7):** Meyerhof (1957) cohesive ($\phi=0$, Fig. 4.16) and granular ($c'=0$, Fig. 4.15) methods, plus Graham, Andrews & Shields (1988) granular stress-characteristics method (Figs. 4.18–4.20).
- **Module B.2 — Uplift Capacity of Shallow Foundations (Bonus +10%):** Meyerhof & Adams / Das & Seeley granular uplift (Table 4.3, Eqs. 4.52–4.55) and Das (1978/1980) cohesive uplift (Fig. 4.29, Eqs. 4.56–4.63).
- **Module C — Elastic Settlement:**
  - **Mayne & Poulos (1999) (ID Digit 7):** Sec. 5.11, Eqs. (5.43)–(5.48), digitized Fig. 5.18 $I_G$.
  - **Schmertmann et al. (1978):** Sec. 5.12, Eqs. (5.49)–(5.56) with Salgado (2008) $L/B$ interpolation, multi-layer $q_c$ or $E_s$ profiles, automatic sub-layer splitting at $z_1, z_2$ and layer interfaces, $C_1$ and $C_2$.
  - **Burland & Burbidge (1985) (Bonus +10%):** Sec. 5.13, Eqs. (5.63)–(5.66), Table 5.12 (NC & OC sand, gravel and fine-sand-below-GWT $N_{60}$ corrections, $z'$ Cases I–III).
- **Module D — Primary Consolidation Settlement:** Single-layer clay (Sec. 1.14 / Sec. 5.15), auto-classifying NC, OC Case 1, and OC Case 2, supporting direct $\Delta\sigma'_{\text{av}}$, Simpson's rule $(\Delta\sigma'_t + 4\Delta\sigma'_m + \Delta\sigma'_b)/6$, or 2:1 stress distribution from footing loads.
- **Module E — One-Way Eccentricity:** Sec. 3.9–3.10 contact pressure ($e \le B/6$, no-tension lift-off $B/6 < e < B/2$, overturning check $e \ge B/2$), Meyerhof Effective Area Method (Eqs. 3.40–3.41), and Purkayastha & Char Reduction Factor Method (Eqs. 3.47–3.51, Table 3.7).
- **Module F — Load / Pressure vs. Elastic Settlement Curve:** Kondner (1963) hyperbolic mobilization anchored to Module C initial elastic stiffness and Module A $q_u$, plotted against the linear elastic tangent with $q_{\text{all}}$ and $q_u$ markers.
- **Module G — Step-by-Step Descriptive LaTeX Solution (Bonus +20%):** Every module generates full intermediate formulas, chart lookups, numerical substitutions, warnings, and downloadable Markdown/LaTeX calculation reports.

---

## 2. How to Use the GUI
1. **Launch:** Run `streamlit run app.py` from the project root directory.
2. **Select Module Tab:** Choose the desired analysis tab across the top navigation bar.
3. **Textbook Presets (Optional):** Each module includes a **Load Preset** selector pre-populated with exact Das 7th Ed. worked examples (e.g., `Example 3.1`, `Example 4.7`, `Example 5.6`, etc.) for one-click verification, or choose `Custom Input` to enter your own soil, geometry, groundwater, load, and `FS` values.
4. **Inspect Outputs:** Review KPI metrics ($q_u, q_{\text{all}}, Q_u, Q_{\text{all}}, S_e, S_c$), warning banners for out-of-bounds chart clamping or lift-off/overturning, high-resolution engineering plots, and the expandable **Step-by-Step Descriptive Solution (LaTeX)** section.
5. **Download Report:** Click **Download Calculation Report (.md)** in any module tab to save a complete archival solution record.

---

## 3. Unit Conventions (Strict SI)
| Quantity | Unit | Notes |
|---|---|---|
| Dimensions ($B, L, D_f, H, b, z_w, t$) | $\text{m}$ | Always meters |
| Settlement ($S_e, S_c$) | $\text{mm}$ (and $\text{m}$) | Reported in both |
| Stress, Pressure, Cohesion, $E_s, q_c$ | $\text{kPa}$ ($\text{kN/m}^2$) | Note $1\,\text{MPa} = 1000\,\text{kPa}$ |
| Unit Weight ($\gamma, \gamma_{\text{sat}}$), Gradient ($k$) | $\text{kN/m}^3$ ($\text{kPa/m}$) | Default $\gamma_w = 9.81\,\text{kN/m}^3$ |
| Loads ($Q_u, Q_{\text{all}}$) | $\text{kN}$ ($\text{kN/m}$ for strip) | Strip footings use per-meter basis |
| Angles ($\phi', \beta$) | $\text{deg}$ | Degrees |
| Creep Time ($t$) | $\text{years}$ | Minimum $0.1\,\text{yr}$ in Schmertmann |
