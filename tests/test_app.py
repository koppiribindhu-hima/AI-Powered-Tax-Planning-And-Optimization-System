"""Automated unit & integration tests for Tax Saving Assistant."""

import os
import tempfile
import unittest
from pathlib import Path

from config import Config
import database as db
from tax_engine import (
    calculate_hra_exemption,
    calculate_regime_tax,
    compare_regimes,
)


class TaxEngineTestCase(unittest.TestCase):
    def test_new_regime_zero_tax_up_to_1275000_salaried(self):
        for fy in ("2025-26", "2026-27"):
            res = calculate_regime_tax(
                income={"annual_salary": 1_275_000},
                deductions={},
                regime="new",
                financial_year=fy,
            )
            self.assertEqual(res["total_deductions"], 75_000)
            self.assertEqual(res["taxable_income"], 1_200_000)
            self.assertEqual(res["slab_tax"], 60_000)
            self.assertEqual(res["rebate_87a"], 60_000)
            self.assertEqual(res["final_tax_payable"], 0)

    def test_new_regime_marginal_relief_above_12l(self):
        # Gross 12,85,000 -> Taxable 12,10,000 (excess 10,000 over 12L)
        # Raw slab tax = 60,000 + 1,500 = 61,500 -> marginal relief caps at 10,000 + 4% cess = 10,400
        res = calculate_regime_tax(
            income={"annual_salary": 1_285_000},
            deductions={},
            regime="new",
            financial_year="2025-26",
        )
        self.assertEqual(res["taxable_income"], 1_210_000)
        self.assertEqual(res["rebate_marginal_relief"], 51_500)
        self.assertEqual(res["final_tax_payable"], 10_400)

    def test_new_regime_high_income_24l_plus_surcharge_cap(self):
        res = calculate_regime_tax(
            income={"annual_salary": 60_075_000},
            deductions={},
            regime="new",
            financial_year="2025-26",
        )
        self.assertEqual(res["surcharge_rate"], 0.25)

    def test_old_regime_senior_citizen_and_deduction_caps(self):
        res = calculate_regime_tax(
            income={"annual_salary": 1_200_000, "interest_income": 60_000},
            deductions={
                "section_80c": 250_000,  # should cap at 1,50,000
                "section_80d": 120_000,  # senior self 50k + senior parents 50k = 1,00,000
                "parents_senior": True,
                "section_80tta_80ttb": 60_000,  # should cap at 50,000
                "section_24b": 300_000,  # should cap at 2,00,000
            },
            regime="old",
            financial_year="2025-26",
            age_group="senior_60_80",
        )
        self.assertEqual(res["deduction_map"]["section_80c"], 150_000)
        self.assertEqual(res["deduction_map"]["section_80d"], 100_000)
        self.assertEqual(res["deduction_map"]["section_80tta_80ttb"], 50_000)
        self.assertEqual(res["deduction_map"]["section_24b"], 200_000)

    def test_hra_metro_expansion_fy_2026_27(self):
        hra_2526 = calculate_hra_exemption(
            basic_salary=1_000_000,
            hra_received=500_000,
            rent_paid=600_000,
            city="Bengaluru",
            financial_year="2025-26",
        )
        hra_2627 = calculate_hra_exemption(
            basic_salary=1_000_000,
            hra_received=500_000,
            rent_paid=600_000,
            city="Bengaluru",
            financial_year="2026-27",
        )
        self.assertFalse(hra_2526["is_metro"])
        self.assertEqual(hra_2526["exempt_hra"], 400_000)
        self.assertTrue(hra_2627["is_metro"])
        self.assertEqual(hra_2627["exempt_hra"], 500_000)

    def test_regime_comparison_favors_old_when_deductions_high(self):
        comp = compare_regimes(
            income={"annual_salary": 1_800_000},
            deductions={
                "section_80c": 150_000,
                "section_80d": 50_000,
                "section_24b": 200_000,
                "hra_exemption": 250_000,
                "section_80ccd1b": 50_000,
            },
            financial_year="2025-26",
        )
        self.assertEqual(comp["recommended_regime"], "old")
        self.assertGreater(comp["potential_savings"], 0)

    def test_equity_capital_gains_surcharge_capped_at_15_percent(self):
        # Salary 2.5Cr + LTCG 112A 50L -> overall bracket 25%, but LTCG surcharge capped at 15%
        res = calculate_regime_tax(
            income={
                "annual_salary": 25_075_000,
                "capital_gains": 5_000_000,
                "capital_gains_type": "ltcg_112a",
            },
            deductions={},
            regime="new",
            financial_year="2025-26",
        )
        expected_ltcg_tax = (5_000_000 - 125_000) * 0.125
        expected_normal_tax = res["slab_tax"]
        expected_surcharge = round(expected_normal_tax * 0.25 + expected_ltcg_tax * 0.15, 2)
        self.assertEqual(res["surcharge_rate"], 0.25)
        self.assertEqual(res["surcharge"], expected_surcharge)

    def test_section_80ccd2_private_10pct_old_vs_14pct_new(self):
        inc = {"annual_salary": 2_000_000}
        ded = {"basic_salary": 1_000_000, "section_80ccd2": 140_000}
        old_res = calculate_regime_tax(inc, ded, "old", "2025-26", employment_type="private")
        new_res = calculate_regime_tax(inc, ded, "new", "2025-26", employment_type="private")
        self.assertEqual(old_res["deduction_map"]["section_80ccd2"], 100_000)
        self.assertEqual(new_res["deduction_map"]["section_80ccd2"], 140_000)

    def test_old_regime_super_senior_slab(self):
        res = calculate_regime_tax(
            income={"annual_salary": 550_000},
            deductions={},
            regime="old",
            financial_year="2026-27",
            age_group="super_senior_80_plus",
        )
        # 550k - 50k std ded = 500k taxable -> 0 tax for 80+
        self.assertEqual(res["taxable_income"], 500_000)
        self.assertEqual(res["slab_tax"], 0)
        self.assertEqual(res["final_tax_payable"], 0)


class FlaskIntegrationTestCase(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self._orig_db = Config.DATABASE_PATH
        self._orig_reports = Config.REPORTS_DIR
        Config.DATABASE_PATH = Path(self.tmpdir.name) / "test_tax.db"
        Config.REPORTS_DIR = Path(self.tmpdir.name) / "reports"
        Config.ensure_directories()

        from app import create_app
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self):
        Config.DATABASE_PATH = self._orig_db
        Config.REPORTS_DIR = self._orig_reports
        self.tmpdir.cleanup()

    def _get_csrf(self, url="/register"):
        self.client.get(url)
        with self.client.session_transaction() as sess:
            return sess.get("_csrf_token", "")

    def test_full_user_workflow_and_pdf_download(self):
        # 1. Landing page loads
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Tax Saving Assistant", resp.data)

        # 2. Register user
        csrf = self._get_csrf("/register")
        resp = self.client.post(
            "/register",
            data={
                "csrf_token": csrf,
                "full_name": "Test Taxpayer",
                "email": "test@example.com",
                "password": "StrongPassword@1",
                "confirm_password": "StrongPassword@1",
                "age_group": "below_60",
                "employment_type": "private",
                "city": "Bengaluru",
                "preferred_fy": "2026-27",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Tax Planning Dashboard", resp.data)

        # 3. Save income
        csrf = self._get_csrf("/income")
        resp = self.client.post(
            "/income",
            data={
                "csrf_token": csrf,
                "annual_salary": "1600000",
                "annual_bonus": "200000",
                "house_property_income": "0",
                "business_income": "0",
                "capital_gains": "100000",
                "capital_gains_type": "ltcg_112a",
                "other_sources_income": "20000",
                "interest_income": "15000",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Income details saved", resp.data)

        # 4. Save deductions
        csrf = self._get_csrf("/deductions")
        resp = self.client.post(
            "/deductions",
            data={
                "csrf_token": csrf,
                "section_80c": "150000",
                "section_80d": "25000",
                "section_24b": "180000",
                "hra_exemption": "160000",
                "section_80ccd2": "50000",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Deductions updated", resp.data)

        # 5. Check all pages render cleanly
        for path in ("/calculator", "/comparison", "/assistant", "/reports", "/profile", "/api/dashboard-data"):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, f"Failed GET {path}")

        # 6. Chat API (rule-based fallback when GEMINI_API_KEY unset)
        csrf = self._get_csrf("/assistant")
        r = self.client.post(
            "/api/chat",
            json={"message": "Which tax regime is better for me?"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertIn("reply", data)

        # 7. Generate & download PDF report
        r = self.client.post(
            "/reports/generate",
            data={"csrf_token": csrf, "download_now": "1"},
            follow_redirects=True,
        )
        try:
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.mimetype, "application/pdf")
            self.assertTrue(r.data.startswith(b"%PDF"))
        finally:
            r.close()

        # 8. CSRF protection rejects missing token on POST
        bad = self.client.post("/api/chat", json={"message": "hello"})
        self.assertEqual(bad.status_code, 400)

        # 9. /api/hra-calculate and /api/calculate endpoints
        hra = self.client.post(
            "/api/hra-calculate",
            json={"basic_salary": 800000, "hra_received": 400000, "rent_paid": 480000, "city": "Bengaluru"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(hra.status_code, 200)
        self.assertEqual(hra.get_json()["exempt_hra"], 400000.0)

        calc = self.client.post(
            "/api/calculate",
            json={"financial_year": "2026-27"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(calc.status_code, 200)
        self.assertIn("recommended_regime", calc.get_json())

        # 10. Logout & verify protected route redirects
        self.client.get("/logout")
        unauth = self.client.get("/dashboard")
        self.assertEqual(unauth.status_code, 302)


if __name__ == "__main__":
    unittest.main()
