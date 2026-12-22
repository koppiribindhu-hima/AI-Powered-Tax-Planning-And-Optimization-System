"""Seed script to populate sample demo data for testing Tax Saving Assistant."""

from werkzeug.security import generate_password_hash
import database as db
from tax_engine import compare_regimes, generate_rule_based_recommendations, normalize_income


def seed_demo_user() -> None:
    db.init_db()
    email = "demo@taxassistant.in"
    existing = db.get_user_by_email(email)
    if existing:
        print(f"Demo user already exists: {email}")
        return

    user_id = db.create_user(
        full_name="Aarav Sharma",
        email=email,
        password_hash=generate_password_hash("DemoPass@123"),
        age_group="below_60",
        employment_type="private",
        city="Bengaluru",
        preferred_fy="2025-26",
    )

    sample_income = {
        "annual_salary": 16_50_000,
        "house_property_income": 0,
        "business_income": 1_20_000,
        "capital_gains": 80_000,
        "capital_gains_type": "ltcg_112a",
        "other_sources_income": 35_000,
        "annual_bonus": 1_50_000,
        "interest_income": 28_000,
    }
    sample_deductions = {
        "section_80c": 1_50_000,
        "section_80d": 42_000,
        "parents_senior": 1,
        "section_80g": 15_000,
        "section_80e": 0,
        "section_80tta_80ttb": 10_000,
        "section_24b": 1_60_000,
        "hra_exemption": 1_80_000,
        "section_80ccd1b": 50_000,
        "section_80ccd2": 60_000,
        "basic_salary": 8_25_000,
        "hra_received": 3_30_000,
        "rent_paid": 3_00_000,
        "other_deductions": 0,
    }

    norm = normalize_income(sample_income)
    for fy in ("2025-26", "2026-27"):
        db.upsert_income(user_id, fy, sample_income, norm["gross_total_income"])
        db.upsert_deductions(user_id, fy, sample_deductions)
        comp = compare_regimes(sample_income, sample_deductions, fy, "below_60", "private")
        db.save_calculation_snapshot(user_id, comp)
        recs = generate_rule_based_recommendations(comp, sample_income, sample_deductions, "below_60")
        db.save_recommendation(
            user_id,
            fy,
            "rule_engine",
            f"Recommended {comp['recommended_name']} for FY {fy}. Potential tax savings: ₹{comp['tax_difference']:,.0f}.",
            recs,
        )

    print("Seeded demo user successfully!")
    print("  Email:    demo@taxassistant.in")
    print("  Password: DemoPass@123")


if __name__ == "__main__":
    seed_demo_user()
