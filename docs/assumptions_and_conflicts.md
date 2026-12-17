# Engineering Assumptions, Conflict Isolation, Chart Digitization & Textbook Errata

This document fulfills **Notes 9, 10, and 11** of the AFE05 Project 1 specification and documents all known **Braja M. Das (SI 7th Ed.)** errata handled in the codebase.

---

## 1. Conflict Isolation Rationale (Note 11)
Mutually incompatible geotechnical loading or boundary models are deliberately isolated into separate tabs/solvers rather than blindly superimposed:

1. **Slope Proximity vs. General Bearing Capacity / GWT / Eccentricity / Inclined Load:**
   - **Das Sec. 4.6** (`Fig. 4.15`, `Fig. 4.16`, `Figs. 4.18–4.20`) applies strictly to **continuous (strip) footings** under **vertical concentric load** on dry/uniform slopes with **either** $\phi=0$ clay **or** $c'=0$ sand. Combining slope charts with 3D shape factors, load inclination, one-way eccentricity, or GWT Case I/II seepage would invalidate the underlying Meyerhof (1957) and Graham et al. (1988) limit-equilibrium / stress-characteristic failure zones.
   - Furthermore, attempting to input general $c'\text{--}\phi'$ into Module B.1 triggers an explicit conflict-isolation error because Das Sec. 4.6 provides no $c'\text{--}\phi'$ chart.
2. **One-Way Eccentricity (Module E) vs. Slopes / Inclined Loads / Uplift:**
   - Meyerhof's Effective Area Method (Eqs. 3.40–3.41) and Purkayastha & Char's Reduction Factor Method (Eqs. 3.47–3.51, Table 3.7) assume **level ground** and vertical eccentric load $Q$ (with Table 3.7 restricted strictly to continuous footings on sand $c'=0$).
3. **Uplift Capacity (Module B.2) vs. Compression Bearing Capacity:**
   - Uplift failure develops upward breakout wedges/cylinders in circular, square, and rectangular foundations (`Das Sec. 4.10`) and is isolated from downward compression bearing and settlement modules.
4. **Elastic Settlement vs. Consolidation Settlement:**
   - Elastic settlement (`Module C`: Mayne & Poulos, Schmertmann, Burland & Burbidge) represents immediate distortion under working loads, whereas primary consolidation (`Module D`) applies to saturated fine-grained clay layers undergoing time-dependent pore-pressure dissipation.
5. **Terzaghi Load Inclination:**
   - Terzaghi (1943) does not include load inclination factors; when $\beta > 0^\circ$, users are warned to use Meyerhof (1963), Hansen (1970), or Das General (Sec. 3.6).

---

## 2. Simplifying Assumptions (Note 9)
- **Terzaghi (1943) Rectangular Footing ($0 < B/L < 1$):** Das Sec. 3.3 only defines equations for strip ($B/L=0$), square ($B/L=1$), and circular footings. For rectangular footings under Terzaghi, coefficients are smoothly interpolated between strip and square: $\alpha_c = 1 + 0.3(B/L)$ (scaled by $2/3$ for local shear) and $\alpha_\gamma = 0.5 - 0.1(B/L)$.
- **Local Shear in Meyerhof / Hansen / Das General:** When `ShearMode.LOCAL` is selected outside Terzaghi, Terzaghi's reduced parameters $c^* = \frac{2}{3} c'$ and $\phi^* = \arctan(\frac{2}{3}\tan\phi')$ are applied uniformly across bearing, shape, depth, and inclination factors.
- **Hansen (1970) Inclination Factors:** When horizontal load $H = V\tan\beta$ is evaluated without an explicit vertical force $V$, $H/(V + A c'\cot\phi')$ uses the conservative cohesionless ratio $\tan\beta$ for $\phi'>0$, and falls back to Meyerhof's $(1-\beta/90^\circ)^2$ for $\phi'=0$ with an explicit warning.
- **Schmertmann et al. (1978) Strip & Embedment Limits:** For strip footings ($L/B \ge 10$), $L/B$ is capped at $10$ in Eqs. (5.51)–(5.53) and Eq. (5.56), recovering $I_{z0}=0.2$, $z_1=B$, $z_2=4B$, and $E_s=3.5 q_c$. The embedment factor $C_1$ is bounded below by $0.50$.
- **Consolidation Swelling Index:** If $C_s$ is omitted for overconsolidated clay, Das Eq. (1.58) $C_s \approx C_c / 5$ is used with a warning.
- **Load vs. Elastic Settlement Curve (Module F):** Mobilization from $0$ to $q_u$ uses Kondner's (1963) hyperbolic model $S(q) = \frac{q}{k_0 (1 - R_f q/q_u)}$ anchored to the initial elastic tangent stiffness $k_0 = q_{\text{ref}} / S_{e,\text{ref}}$ from Module C and ultimate capacity $q_u$ from Module A, with default failure ratio $R_f = 0.85 \in (0, 1)$.

---

## 3. Nonlinear Chart Digitization Methodology (Note 10)
All seven nonlinear charts were rendered from **Braja M. Das (SI 7th Ed.)** at 300 DPI and visually inspected. Because the textbook figures preserve exact vector cubic Bézier paths and axis tick marks, curves were extracted directly from vector geometry, calibrated against exact axis tick marks, visually verified, and interpolated in `src/chart_data.py` via `scipy.interpolate.PchipInterpolator`:

1. **Fig. 4.15 ($N_{\gamma q}$ vs $b/B$):** Calibrated against all 10 nonlinear y-ticks ($0, 1, 5, 10, 25, 50, 100, 200, 300, 400$); PCHIP along $b/B \in [0, 6]$, linear across $\beta$ and $D_f/B \in [0, 1]$, log-linear across $\phi' \in [30^\circ, 40^\circ]$.
2. **Fig. 4.16 ($N_{cq}$ vs $b/B$ or $b/H$):** PCHIP along $b/B$ or $b/H \in [0, 5]$, linear across $\beta \in [0^\circ, 90^\circ]$ and $N_s \in [0, 4]$. Note that Das only plots $D_f/B = 1$ curves for $N_s = 0$; for $N_s > 0$, $D_f/B = 0$ curves are used conservatively with a warning.
3. **Figs. 4.18–4.20 (Graham et al. $N_{\gamma q}$ vs $\beta$):** Log10 y-axis calibrated against ticks $(10, 20, 40, 60, 80, 100, 200, 400, 600, 800, 1000)$; PCHIP along $\beta$, log-linear across $\phi' \in \{30^\circ, 35^\circ, 40^\circ, 45^\circ\}$, linear across $b/B \in \{0, 0.5, 1, 2\}$ and $D_f/B \in \{0, 0.5, 1\}$.
4. **Fig. 4.29 (Das 1980 uplift $\beta'$ vs $\alpha'$):** PCHIP across $\alpha' \in [0, 1]$ for `lower`, `average` (default), and `upper` curves.
5. **Fig. 5.18 (Mayne & Poulos $I_G$ vs $\beta$):** Log10 x-axis calibrated across all 21 decade ticks $\beta \in [0.01, 100]$; PCHIP in $\log_{10}(\beta)$ and monotonic log-linear interpolation in $H/B_e \in \{0.2, 0.5, 1, 2, 5, 10, \ge 30\}$.

---

## 4. Known Das 7th Ed. SI Errata Handled Explicitly
1. **Example 3.3 (`4/B` US-customary leftover typo):** On p. 147, Das specifies $D_f = 1.22\text{ m}$ ($4\text{ ft}$) but evaluates $F_{qd} = 1 + 2\tan 34^\circ (1 - \sin 34^\circ)^2 \mathbf{(4/B)} = 1 + 1.05/B$ instead of $(1.22/B)$, obtaining $B \approx 1.30\text{ m}$. Our solver always evaluates exact SI $D_f / B$ (`1.22/B`), yielding $B = 1.359\text{ m}$.
2. **Eq. (5.47) Mayne & Poulos $I_F$ constant:** The denominator constant is **`4.6`** (not `46`), matching Example 5.6 ($I_F \approx 0.785\text{--}0.789$, $S_e = 27\text{ mm}$).
3. **Table 5.12 Burland & Burbidge (1985) OC double-reduction typo:** In Table 5.12 (p. 265), Das lists $\alpha_1 = 0.047$ ($\approx 0.14/3$) AND $\alpha_2 = 0.57/\bar{N}_{60}^{1.4}$ ($\approx 1.71/(3\bar{N}_{60}^{1.4})$) for $q_{\text{net}} \le \sigma'_c$, and $\alpha_2 = 0.57/\bar{N}_{60}^{1.4}$ with $q' = q_{\text{net}} - 0.67\sigma'_c$ for $q_{\text{net}} > \sigma'_c$ — applying the $1/3$ OC reduction twice ($1/9$ total) and creating a discontinuity if corrected in only one row. Our implementation defaults to the **original Burland & Burbidge (1985) single $1/3$ reduction convention**:
   - $q_{\text{net}} \le \sigma'_c$: $\alpha_1 = 0.14,\ \alpha_2 = 0.57 / \bar{N}_{60}^{1.4},\ q' = q_{\text{net}}$.
   - $q_{\text{net}} > \sigma'_c$: $\alpha_1 = 0.14,\ \alpha_2 = 1.71 / \bar{N}_{60}^{1.4},\ q' = q_{\text{net}} - \frac{2}{3}\sigma'_c$.
   (Both rows are continuous at $q_{\text{net}} = \sigma'_c$.)
4. **Table 3.4 $F_{\gamma i}$ vs. Meyerhof (1963) $i_\gamma$:** Das Table 3.4 (p. 145) prints $F_{\gamma i} = 1 - \beta/\phi'$ (linear), whereas Meyerhof (1963) defines $i_\gamma = (1 - \beta/\phi')^2$ (squared). Module A implements each method's exact stated formula (`Das General` uses Table 3.4's linear form; `Meyerhof (1963)` uses the squared form).
5. **Minor Textbook Chart Eyeball / Intermediate Rounding Differences:** Documented in detail in `docs/textbook_verification.md` (specifically Ex. 3.7 `R_k`, Ex. 4.9 `Fig. 4.20b` log-scale reading `130.1` vs `110`, Ex. 4.13 `Fig. 4.29` `0.214` vs `0.20`, and Ex. 5.6 `I_F` rounding).
