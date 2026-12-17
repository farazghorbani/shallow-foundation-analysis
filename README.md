# Shallow Foundation Bearing Capacity & Settlement Suite (AFE05 Project 1 — ID Digit 7)

Production-grade Python engineering software implementing classical analytical and semi-empirical shallow foundation bearing capacity and settlement methods strictly from **Braja M. Das, *Principles of Foundation Engineering*, SI 7th Edition**.

- **Repository:** https://github.com/farazghorbani/shallow-foundation-analysis *(kept **Private** until after course grading per Note 16)*

## Scope (Student ID Ending in `7` + All 3 Bonuses)
- **Module A (General Bearing Capacity):** Terzaghi (1943), Meyerhof (1963), Hansen (1970), Das General BC (Sec. 3.6); Strip, Rectangular, Square, Circular; $c'\text{--}\phi'$, $\phi=0$, $c'=0$; General/Local shear; Groundwater Table Cases I, II, III.
- **Module B.1 (Slope Bearing Capacity — ID Digit 7):** Meyerhof (1957) cohesive ($\phi=0$, Fig. 4.16) & granular ($c'=0$, Fig. 4.15), plus Graham, Andrews & Shields (1988) granular slopes (Figs. 4.18–4.20).
- **Module B.2 (Uplift Capacity — Bonus +10%):** Granular (Table 4.3, Eqs. 4.52–4.55) & Cohesive $\phi=0$ (Fig. 4.29, Eqs. 4.56–4.63).
- **Module C (Elastic Settlement):**
  - Mayne & Poulos (1999) [ID Digit 7] (Eqs. 5.43–5.48, digitized Fig. 5.18, corrected `4.6` denominator in Eq. 5.47).
  - Schmertmann et al. (1978) (Eqs. 5.49–5.56, Salgado 2008 $L/B$ interpolation, multi-layer $q_c$ / $E_s$, auto sub-layer splitting).
  - Burland & Burbidge (1985) [Bonus +10%] (Eqs. 5.63–5.66, Table 5.12 with original single $1/3$ OC reduction convention).
- **Module D (Consolidation):** Single-layer primary consolidation (NC, OC Case 1, OC Case 2; direct $\Delta\sigma'_{\text{av}}$, Simpson's rule, or 2:1 stress distribution).
- **Module E (One-Way Eccentricity):** Contact stress ($e \le B/6$, lift-off $B/6 < e < B/2$, overturning $e \ge B/2$), Meyerhof Effective Area Method, and Purkayastha & Char Reduction Factor Method.
- **Module F (Load vs. Elastic Settlement Curve):** Kondner hyperbolic mobilization anchored to Module C stiffness and Module A $q_u$.
- **Module G (Step-by-Step LaTeX Engine — Bonus +20%):** Full governing equations, intermediate lookups, numerical substitutions, and downloadable Markdown/LaTeX reports.

## Quick Start / راهنمای اجرای سریع

### Method 1 — One-Click Turnkey Launcher (Recommended / روش پیشنهادی)
- **Windows:** Double-click **`Run_App.bat`** in the extracted project folder. It automatically detects Python 3.10+, creates a local `.venv`, installs dependencies on first run, picks an available port (`8501` or free fallback), and opens the GUI in your browser.
- **Linux / macOS:** Open a terminal in the extracted folder and run:
  ```bash
  chmod +x run_app.sh
  ./run_app.sh
  ```
- **ویندوز (اجرای خودکار تک‌کلیکی):** کافی است روی فایل **`Run_App.bat`** دوبار کلیک کنید. برنامه به‌صورت خودکار پایتون ۳.۱۰+ را شناسایی، محیط مجازی `.venv` را ایجاد، پیش‌نیازها را در اجرای نخست نصب و رابط کاربری را در مرورگر باز می‌کند.
- **لینوکس / مک:** در ترمینال داخل پوشه پروژه دستور `./run_app.sh` را اجرا نمایید.

### Method 2 — Manual Environment / اجرای دستی
```bash
pip install -r requirements.txt
streamlit run app.py
pytest -v
python scripts/export_source_txt.py
```

### Troubleshooting / رفع اشکال سریع
- **Python not found / خطای نبود پایتون:** Install Python 3.10+ from python.org and check **"Add Python to PATH"** during setup.
- **Firewall or Windows SmartScreen prompt:** Choose *More info → Run anyway* (or allow local network access for `streamlit`).
- **Port `8501` busy / اشغال‌بودن پورت ۸۵۰۱:** `Run_App.bat` and `run_app.sh` automatically switch to a free port; for manual runs use `streamlit run app.py --server.port 8502`.

## Project Layout
- `Run_App.bat` / `run_app.sh` — Turnkey one-click launchers with automatic `.venv` setup
- `.streamlit/config.toml` — Pre-configured clean light theme & telemetry-free startup
- `src/` — Core geotechnical solvers, digitized chart tables, Matplotlib visualizers, and LaTeX explanation builder
- `app.py` — Interactive Streamlit GUI with 1-click textbook presets, plots, downloadable reports, and in-app User Guide
- `tests/` — Automated unit, edge-case, and Das 7th Ed. textbook benchmark tests (`23 passed`)
- `docs/` — Final Sharif Word report, User Guide, Assumptions & Conflict Isolation notes, Textbook Verification report, and UI screenshots
- `scripts/export_source_txt.py` — Standalone `All_Source_Code.txt` generator (Note 14)
