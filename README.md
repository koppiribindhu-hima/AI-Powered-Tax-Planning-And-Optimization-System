# Tax Saving Assistant — AI-Powered Indian Income Tax Planning & Optimisation System

A full-stack web application built with **Python (Flask)**, **SQLite**, **Bootstrap 5**, **Chart.js**, **ReportLab**, and **Google Gemini API** to help Indian taxpayers automate income tax calculations, compare the **Old and New Tax Regimes**, manage eligible deductions, get personalised tax-saving insights, and export downloadable PDF reports.

Supports configurable financial years: **FY 2025–26 (AY 2026–27)** and **FY 2026–27 (AY 2027–28)**.

---

## Features & Modules

1. **User Registration, Login & Profile Management** — Secure email/password authentication with Werkzeug password hashing, session security (`HttpOnly`, `SameSite=Lax`), CSRF protection, and taxpayer profile preferences (age group, employment type, city, preferred FY).
2. **Income Details** — Annual salary, annual bonus, house property income, business/professional income, capital gains (slab rate / equity STCG u/s 111A / LTCG u/s 112A), other sources, and interest income with live INR total calculation.
3. **Deduction Management** — Section 80C, 80D (with senior parent toggle), 80G, 80E, 80TTA/80TTB, 24(b), 80CCD(1B), 80CCD(2), HRA exemption (with interactive statutory HRA calculator), and other deductions—displaying verified FY limits and regime applicability.
4. **Income Tax Calculator** — Pure-Python automated calculation engine with slab breakdowns, Standard Deduction, Section 87A rebate, marginal relief (rebate & surcharge thresholds), surcharge caps, 4% Health & Education Cess, and rounding per Sections 288A/288B.
5. **Old vs New Tax Regime Comparison** — Side-by-side matrix highlighting the lower-tax regime, exact savings difference, break-even deduction estimate, and deduction availability table.
6. **AI Tax-Saving Assistant (Google Gemini API)** — Chatbot grounded strictly in verified `tax_rules.py` data. Sends only anonymized numeric summaries (never personal identifiers). Includes a verified rule-based fallback if `GEMINI_API_KEY` is not yet configured.
7. **Personalised Tax Recommendations** — Actionable, conservative guidance highlighting eligible provisions, unused headroom, and statutory eligibility conditions (without promising guaranteed investment returns).
8. **Interactive Dashboard & Visualisations (Chart.js)** — 6 KPI summary cards plus 4 responsive charts: Income Distribution (Pie), Old vs New Regime Comparison (Bar), Deduction Breakdown (Doughnut), and Tax-Saving Analysis (Bar).
9. **Downloadable PDF Tax Reports (ReportLab)** — Executive PDF containing income details, deductions, both regime calculations, slab breakdowns, comparison matrix, AI summary, recommendations, and disclaimer.

---

## Project Folder Structure

```text
AI_Tax_Planning_System/
├── app.py                   # Flask application, routes, CSRF/auth & REST APIs
├── config.py                # Environment configuration & directory management
├── database.py              # SQLite schema (7 core tables) & parameterized CRUD
├── tax_rules.py             # Verified tax rules for FY 2025-26 & FY 2026-27
├── tax_engine.py            # Automated tax calculation & comparison engine
├── ai_assistant.py          # Google Gemini API integration + verified fallback
├── pdf_generator.py         # ReportLab PDF tax planning report generator
├── seed_data.py             # Demo user & sample financial data seeder
├── requirements.txt         # Python package dependencies
├── .env.example             # Sample environment variables
├── .gitignore
├── README.md
├── tests/
│   └── test_app.py          # Automated unit & integration tests
├── static/
│   ├── css/style.css        # Clean white & navy-blue responsive theme
│   └── js/
│       ├── main.js          # INR formatting, live income total, HRA helper
│       ├── dashboard.js     # Chart.js dashboard charts
│       └── chat.js          # AI chatbot & recommendation summary client
└── templates/               # Jinja2 HTML5 templates (all 10 nav pages)
```

---

## Database Schema (SQLite)

Initialized automatically in `instance/tax_assistant.db` on startup:

1. `Users` — Account credentials (hashed), age category, employment type, city, preferred FY.
2. `Income_Details` — Per-user, per-FY income heads and total income.
3. `Deductions` — Per-user, per-FY deduction claims and HRA inputs.
4. `Tax_Calculations` — Saved step-by-step Old and New Regime calculation snapshots.
5. `Tax_Regime_Comparison` — Saved side-by-side comparison summaries.
6. `AI_Recommendations` — Generated AI/rule-engine recommendation summaries.
7. `Tax_Reports` — Archive metadata for generated PDF reports.

---

## Verified Tax Rules Summary

- **FY 2025–26 (AY 2026–27):** Income-tax Act, 1961 (as amended by Finance Act, 2025).
- **FY 2026–27 (AY 2027–28):** Income-tax Act, 2025 (effective 1 April 2026) & Finance Act, 2026.
  - Core tax slabs, standard deduction (₹75,000 New / ₹50,000 Old), Section 87A rebate (₹60,000 New up to ₹12L taxable / ₹12,500 Old up to ₹5L), surcharge, and 4% cess remain unchanged.
  - **50% Metro HRA Expansion (FY 2026–27):** Adds **Bengaluru, Hyderabad, Pune, and Ahmedabad** alongside Delhi, Mumbai, Kolkata, and Chennai.

---

## Installation & Setup (Windows PowerShell)

1. **Create and activate a virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   *(If `python` points to the Microsoft Store alias, use your full Python 3.13 path or `py -3.13 -m venv .venv`.)*

2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   Copy `.env.example` to `.env` and fill in your values:
   ```powershell
   Copy-Item .env.example .env
   ```
   - Set a strong random `SECRET_KEY`.
   - Set `GEMINI_API_KEY` from [Google AI Studio](https://aistudio.google.com/) to enable live Google Gemini responses (optional — without it, the app uses the verified rule-based assistant automatically).

4. **Seed sample demo data (optional):**
   ```powershell
   python seed_data.py
   ```
   Demo login credentials:
   - **Email:** `demo@taxassistant.in`
   - **Password:** `DemoPass@123`

5. **Run the application:**
   ```powershell
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser.

---

## Running Automated Tests

```powershell
python -m unittest discover -s tests -v
```

The test suite (10 automated tests) verifies:
- Zero-tax New Regime calculation for salaried ₹12,75,000 (FY 2025–26 & FY 2026–27)
- New Regime Section 87A marginal relief above ₹12,00,000
- Surcharge cap (25% overall in New Regime; 15% cap on equity STCG u/s 111A and LTCG u/s 112A in both regimes)
- Section 80CCD(2) employer NPS cap difference for private sector (10% Old vs 14% New)
- Senior (60–79) and super senior (80+) slabs & deduction caps (80C, 80D, 80TTB, 24(b))
- FY 2026–27 metro HRA city expansion (Bengaluru, Hyderabad, Pune, Ahmedabad: 40% → 50%)
- Full authenticated web workflow (Register → Income → Deductions → All pages → Chat API → CSRF rejection → HRA & calculate REST APIs → PDF generation & download → Logout)

### Security Notes
- A local `.env` file (gitignored) stores `SECRET_KEY` and optional `GEMINI_API_KEY`.
- The AI assistant never transmits personal identifiers (name, email, user ID, password) to Google Gemini—only anonymized numeric calculation totals and verified tax rules for the selected FY.
- When `GEMINI_API_KEY` is unset, the assistant operates cleanly in verified rule-based fallback mode.

---

## REST API Endpoints

| Endpoint | Method | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `/api/dashboard-data` | `GET` | Required | JSON payload for all 4 Chart.js dashboard charts |
| `/api/hra-calculate` | `POST` | Required | Statutory HRA exemption calculator for active FY |
| `/api/calculate` | `POST` | Required | Programmatic Old vs New tax calculation engine |
| `/api/chat` | `POST` | Required | AI Tax Assistant chat endpoint (Gemini + fallback) |
| `/api/chat/clear` | `POST` | Required | Clear current FY chat session history |
| `/api/recommendations/refresh` | `POST` | Required | Generate and save updated AI summary recommendation |

---

## Disclaimer

This application is designed for educational and personal tax-planning assistance using verified statutory rules. It does not constitute formal tax, legal, or investment advice. Always verify supporting documents and consult a qualified Chartered Accountant before filing returns.
