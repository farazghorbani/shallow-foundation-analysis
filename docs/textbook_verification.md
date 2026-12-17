# Textbook Verification Report — Braja M. Das (SI 7th Edition)

All computational solvers were verified against the exact worked examples and governing equations in **Braja M. Das, *Principles of Foundation Engineering* (SI 7th Edition)** (`pytest tests/test_textbook_benchmarks.py`). Every value below was computed in strict SI units (`m`, `mm`, `kN`, `kPa`, `kN/m³`, `deg`) with zero hardcoded results.

---

## 1. Benchmark Summary Table

| Module | Textbook Reference | Governing Quantity | Textbook Printed Value | Computed Code Value | Relative Diff | Status & Notes |
|---|---|---|---|---|---|---|
| **A** | **Example 3.1** (p. 141–142) | Terzaghi Square ($q_u$, $Q_{\text{all}}$) | $1078.29\text{ kPa}$, $1438\text{ kN}$ | $1078.29\text{ kPa}$, $1437.72\text{ kN}$ | $0.00\%$ / $0.02\%$ | Exact Table 3.1 lookup; textbook rounds $1078.29/3 \approx 359.5$ |
| **A** | **Example 3.2** (p. 146) | Das General Square ($q_u$, $Q_{\text{all}}$) | $1373.2\text{ kPa}$, $1830.8\text{ kN}$ | $1374.00\text{ kPa}$, $1832.00\text{ kN}$ | $0.06\%$ | Textbook rounds intermediate factors (`1.514`, `1.233`, etc.) |
| **A** | **Example 3.3** (p. 147–148) | Square Footing Sizing, GWT Case I ($B$) | $B \approx 1.30\text{ m}$ *(with `4/B` typo)* | $B = 1.3589\text{ m}$ *(SI `1.22/B`)* | Erratum corrected | See Erratum Note 1 below |
| **A** | **Sec. 3.5** (Eqs. 3.16–3.18) | GWT Case I, II, III ($q_{\text{eff}}, \gamma_{\text{eff}}$) | Hand-calc exact | Exact match ($<10^{-6}$) | $0.00\%$ | Verified across Case I ($z_w \le D_f$), II ($0<d<B$), III ($d \ge B$) |
| **E** | **Example 3.5** (p. 163) | Effective Area Method ($q'_u$, $Q_{\text{ult}}$) | $3287.39\text{ kPa}$, $5260\text{ kN/m}$ | $3288.22\text{ kPa}$, $5261.16\text{ kN/m}$ | $0.02\%$ | Unrounded $F_{qd} = 1.1604$ vs textbook rounded `1.16` |
| **E** | **Example 3.7** (p. 164) | Reduction Factor Method ($R_k$, $Q_u$) | $0.253$, $5451\text{ kN/m}$ | $0.256$, $5430.6\text{ kN/m}$ | $0.37\%$ | Linear Table 3.7 interp gives $a=1.787, k=0.844$ vs rounded `1.79, 0.85` |
| **B.1** | **Example 4.7** (p. 207–208) | Slope Cohesive Clay ($N_{cq}, q_u, q_{\text{all}}$) | $6.3$, $315\text{ kPa}$, $78.8\text{ kPa}$ | $6.307$, $315.37\text{ kPa}$, $78.84\text{ kPa}$ | $0.12\%$ | Digitized Fig. 4.16 vector curve |
| **B.1** | **Example 4.8** (p. 208) | Slope Granular Meyerhof ($N_{\gamma q}, q_u$) | $\approx 120$, $1512\text{ kPa}$ | $118.43$, $1492.22\text{ kPa}$ | $1.31\%$ | Digitized Fig. 4.15 vector curve ($\beta=30^\circ$ midpoint) |
| **B.1** | **Example 4.9** (p. 208) | Slope Granular Graham ($N_{\gamma q}, q_u$) | $\approx 110$, $1386\text{ kPa}$ | $130.14$, $1639.72\text{ kPa}$ | $+18.3\%$ | Log-scale Fig. 4.20b $\phi'=40^\circ$ lies above $100$ near $130$ at $\beta=30^\circ$ (see Note 4) |
| **B.2** | **Example 4.12** (p. 218) | Uplift Granular Circular ($F_q, Q_u$) | $2.638$, $121.7\text{ kN}$ | $2.638$, $121.69\text{ kN}$ | $0.01\%$ | Exact Table 4.3 & Eq. (4.53) |
| **B.2** | **Example 4.13** (p. 219) | Uplift Cohesive Rectangular ($\beta', Q_u$) | $\beta'=0.20$, $540.6\text{ kN}$ | $\beta'=0.2136$, $566.95\text{ kN}$ | $4.87\%$ | Exact digitized Fig. 4.29 curve gives $0.2136$ vs eyeball `0.2` |
| **C.1** | **Example 5.6** (p. 256–258) | Mayne & Poulos ($I_G, I_F, I_E, S_e$) | $0.69, 0.785, 0.908, 27\text{ mm}$ | $0.696, 0.789, 0.908, 27.35\text{ mm}$ | $1.3\%$ | Uses corrected Eq. (5.47) constant `4.6`; rounds to `27 mm` |
| **C.2** | **Example 5.7** (p. 261–263) | Schmertmann Multi-Layer ($C_1, C_2, S_e$) | $0.915, 1.4, 27.83\text{ mm}$ | $0.915, 1.400, 27.89\text{ mm}$ | $0.21\%$ | Unrounded Salgado $z_1, z_2, I_{z0}$ & Eq. (5.56) `2.801 qc` |
| **C.3** | **Example 5.8** (p. 266) | Burland & Burbidge NC Sand ($z', S_e$) | $1.58\text{ m}$, $11.8\text{ mm}$ | $1.576\text{ m}$, $11.79\text{ mm}$ | $0.08\%$ | Exact match |
| **D** | **Example 1.9** (p. 43–44) | Single-Layer NC Clay ($C_c, S_c$) | $0.333$, $87.5\text{ mm}$ | $0.3329$, $87.50\text{ mm}$ | $0.00\%$ | Exact match |

---

## 2. Detailed Errata & Chart Verification Notes

### Erratum 1: Example 3.3 (`4/B` US-Customary Typo in SI Edition)
On p. 147, Das defines $D_f = 1.22\text{ m}$ ($4\text{ ft}$) and $D_1 = 0.61\text{ m}$ ($2\text{ ft}$), yet in the depth factor calculation writes:
$$F_{qd} = 1 + 2\tan 34^\circ(1 - \sin 34^\circ)^2 \frac{D_f}{B} = 1 + 2\tan 34^\circ(1 - \sin 34^\circ)^2 \mathbf{\left(\frac{4}{B}\right)} = 1 + \frac{1.05}{B}$$
substituting `4` (ft) instead of `1.22` (m), which yields $B \approx 1.30\text{ m}$. Using the physically correct SI depth ratio $1.22 / B$ gives $F_{qd} = 1 + 0.3204 / B$ and design width **$B = 1.3589\text{ m}$**. Our solver implements exact SI $D_f / B$.

### Erratum 2: Eq. (5.47) Mayne & Poulos $I_F$ Constant (`4.6` vs `46`)
In Eq. (5.47) (p. 255), the denominator constant is **`4.6`** (not `46`). Notice in Example 5.6 (p. 257), with $K_F = 24.24$, $\frac{\pi}{4} + \frac{1}{4.6 + 10(24.24)} = 0.7854 + 0.00405 = 0.7894$ (Das prints `0.785`), giving $S_e = 27.35\text{ mm} \approx 27\text{ mm}$.

### Erratum 3: Table 5.12 Burland & Burbidge (1985) OC Sand Double-Reduction Typo
In Table 5.12 (p. 265), Das applies the $1/3$ overconsolidation reduction twice:
- For $q_{\text{net}} \le \sigma'_c$: $\alpha_1 = 0.047 \approx 0.14/3$ AND $\alpha_2 = 0.57/\bar{N}_{60}^{1.4} \approx 1.71/(3\bar{N}_{60}^{1.4})$, multiplying to $1/9$ of the NC compressibility.
- For $q_{\text{net}} > \sigma'_c$: $q' = q_{\text{net}} - 0.67\sigma'_c$, $\alpha_1 = 0.14$, AND $\alpha_2 = 0.57/\bar{N}_{60}^{1.4}$.

Our default implementation follows the **original Burland & Burbidge (1985)** single $1/3$ reduction convention, ensuring physical consistency and continuity at $q_{\text{net}} = \sigma'_c$:
- $q_{\text{net}} \le \sigma'_c$: $\alpha_1 = 0.14,\ \alpha_2 = 0.57/\bar{N}_{60}^{1.4},\ q' = q_{\text{net}}$.
- $q_{\text{net}} > \sigma'_c$: $\alpha_1 = 0.14,\ \alpha_2 = 1.71/\bar{N}_{60}^{1.4},\ q' = q_{\text{net}} - \frac{2}{3}\sigma'_c$.

### Chart Note 4: Example 4.9 vs. Printed Fig. 4.20b Curve
Visual and vector inspection of **Fig. 4.20b** ($D_f/B = 1,\ b/B = 1,\ \phi' = 40^\circ$) shows that the solid $40^\circ$ curve crosses $\beta = 30^\circ$ distinctly above the `100` major tick at **$N_{\gamma q} = 130.1$** (roughly $38\%$ of the log interval between `100` and the next tick `200`, since $\log_{10}(1.3)/\log_{10}(2) = 0.378$). In Example 4.9 (p. 208), Das visually estimates `N_γq ≈ 110`, yielding `1386 kPa`, whereas the exact printed curve yields $q_u = \frac{1}{2}(16.8)(1.5)(130.14) = 1639.7\text{ kPa}$.
