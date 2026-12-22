"""SQLite database layer for Tax Saving Assistant.

Core tables required by specification:
1. Users
2. Income_Details
3. Deductions
4. Tax_Calculations
5. Tax_Regime_Comparison
6. AI_Recommendations
7. Tax_Reports
"""

import json
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional
from config import Config


def get_db_path() -> str:
    Config.ensure_directories()
    return str(Config.DATABASE_PATH)


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create all database tables if they do not exist."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS Users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                age_group TEXT NOT NULL DEFAULT 'below_60',
                employment_type TEXT NOT NULL DEFAULT 'private',
                city TEXT NOT NULL DEFAULT 'Bengaluru',
                preferred_fy TEXT NOT NULL DEFAULT '2025-26',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS Income_Details (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                financial_year TEXT NOT NULL,
                annual_salary REAL NOT NULL DEFAULT 0,
                house_property_income REAL NOT NULL DEFAULT 0,
                business_income REAL NOT NULL DEFAULT 0,
                capital_gains REAL NOT NULL DEFAULT 0,
                capital_gains_type TEXT NOT NULL DEFAULT 'slab',
                other_sources_income REAL NOT NULL DEFAULT 0,
                annual_bonus REAL NOT NULL DEFAULT 0,
                interest_income REAL NOT NULL DEFAULT 0,
                total_income REAL NOT NULL DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, financial_year),
                FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS Deductions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                financial_year TEXT NOT NULL,
                section_80c REAL NOT NULL DEFAULT 0,
                section_80d REAL NOT NULL DEFAULT 0,
                parents_senior INTEGER NOT NULL DEFAULT 0,
                section_80g REAL NOT NULL DEFAULT 0,
                section_80e REAL NOT NULL DEFAULT 0,
                section_80tta_80ttb REAL NOT NULL DEFAULT 0,
                section_24b REAL NOT NULL DEFAULT 0,
                hra_exemption REAL NOT NULL DEFAULT 0,
                section_80ccd1b REAL NOT NULL DEFAULT 0,
                section_80ccd2 REAL NOT NULL DEFAULT 0,
                basic_salary REAL NOT NULL DEFAULT 0,
                hra_received REAL NOT NULL DEFAULT 0,
                rent_paid REAL NOT NULL DEFAULT 0,
                other_deductions REAL NOT NULL DEFAULT 0,
                total_claimed REAL NOT NULL DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, financial_year),
                FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS Tax_Calculations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                financial_year TEXT NOT NULL,
                regime TEXT NOT NULL,
                gross_income REAL NOT NULL,
                total_deductions REAL NOT NULL,
                taxable_income REAL NOT NULL,
                slab_tax REAL NOT NULL,
                special_cg_tax REAL NOT NULL DEFAULT 0,
                rebate_87a REAL NOT NULL DEFAULT 0,
                marginal_relief REAL NOT NULL DEFAULT 0,
                surcharge REAL NOT NULL DEFAULT 0,
                cess REAL NOT NULL DEFAULT 0,
                final_tax_payable REAL NOT NULL,
                effective_rate REAL NOT NULL DEFAULT 0,
                breakdown_json TEXT,
                calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS Tax_Regime_Comparison (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                financial_year TEXT NOT NULL,
                old_taxable_income REAL NOT NULL,
                new_taxable_income REAL NOT NULL,
                old_deductions REAL NOT NULL,
                new_deductions REAL NOT NULL,
                old_tax_payable REAL NOT NULL,
                new_tax_payable REAL NOT NULL,
                tax_difference REAL NOT NULL,
                recommended_regime TEXT NOT NULL,
                summary TEXT,
                compared_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS AI_Recommendations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                financial_year TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'rule_engine',
                recommendation_text TEXT NOT NULL,
                structured_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS Tax_Reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                financial_year TEXT NOT NULL,
                file_name TEXT NOT NULL,
                recommended_regime TEXT NOT NULL,
                old_tax_payable REAL NOT NULL,
                new_tax_payable REAL NOT NULL,
                potential_savings REAL NOT NULL,
                generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE
            );
            """
        )


# ---------- User helpers ----------

def create_user(
    full_name: str,
    email: str,
    password_hash: str,
    age_group: str = "below_60",
    employment_type: str = "private",
    city: str = "Bengaluru",
    preferred_fy: str = "2025-26",
) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO Users (full_name, email, password_hash, age_group, employment_type, city, preferred_fy)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (full_name.strip(), email.strip().lower(), password_hash, age_group, employment_type, city.strip(), preferred_fy),
        )
        return int(cur.lastrowid)


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM Users WHERE email = ?", (email.strip().lower(),)).fetchone()
        return dict(row) if row else None


def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM Users WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None


def update_user_profile(
    user_id: int,
    full_name: str,
    age_group: str,
    employment_type: str,
    city: str,
    preferred_fy: str,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE Users
            SET full_name = ?, age_group = ?, employment_type = ?, city = ?, preferred_fy = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (full_name.strip(), age_group, employment_type, city.strip(), preferred_fy, user_id),
        )


# ---------- Income helpers ----------

def upsert_income(user_id: int, financial_year: str, data: Dict[str, Any], total_income: float) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO Income_Details (
                user_id, financial_year, annual_salary, house_property_income, business_income,
                capital_gains, capital_gains_type, other_sources_income, annual_bonus,
                interest_income, total_income, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id, financial_year) DO UPDATE SET
                annual_salary = excluded.annual_salary,
                house_property_income = excluded.house_property_income,
                business_income = excluded.business_income,
                capital_gains = excluded.capital_gains,
                capital_gains_type = excluded.capital_gains_type,
                other_sources_income = excluded.other_sources_income,
                annual_bonus = excluded.annual_bonus,
                interest_income = excluded.interest_income,
                total_income = excluded.total_income,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                user_id,
                financial_year,
                float(data.get("annual_salary", 0)),
                float(data.get("house_property_income", 0)),
                float(data.get("business_income", 0)),
                float(data.get("capital_gains", 0)),
                str(data.get("capital_gains_type", "slab")),
                float(data.get("other_sources_income", 0)),
                float(data.get("annual_bonus", 0)),
                float(data.get("interest_income", 0)),
                float(total_income),
            ),
        )


def get_income(user_id: int, financial_year: str) -> Dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM Income_Details WHERE user_id = ? AND financial_year = ?",
            (user_id, financial_year),
        ).fetchone()
        if row:
            return dict(row)
    return {
        "financial_year": financial_year,
        "annual_salary": 0.0,
        "house_property_income": 0.0,
        "business_income": 0.0,
        "capital_gains": 0.0,
        "capital_gains_type": "slab",
        "other_sources_income": 0.0,
        "annual_bonus": 0.0,
        "interest_income": 0.0,
        "total_income": 0.0,
    }


# ---------- Deductions helpers ----------

def upsert_deductions(user_id: int, financial_year: str, data: Dict[str, Any]) -> None:
    total_claimed = sum(
        float(data.get(k, 0) or 0)
        for k in (
            "section_80c",
            "section_80d",
            "section_80g",
            "section_80e",
            "section_80tta_80ttb",
            "section_24b",
            "hra_exemption",
            "section_80ccd1b",
            "section_80ccd2",
            "other_deductions",
        )
    )
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO Deductions (
                user_id, financial_year, section_80c, section_80d, parents_senior,
                section_80g, section_80e, section_80tta_80ttb, section_24b,
                hra_exemption, section_80ccd1b, section_80ccd2, basic_salary,
                hra_received, rent_paid, other_deductions, total_claimed, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id, financial_year) DO UPDATE SET
                section_80c = excluded.section_80c,
                section_80d = excluded.section_80d,
                parents_senior = excluded.parents_senior,
                section_80g = excluded.section_80g,
                section_80e = excluded.section_80e,
                section_80tta_80ttb = excluded.section_80tta_80ttb,
                section_24b = excluded.section_24b,
                hra_exemption = excluded.hra_exemption,
                section_80ccd1b = excluded.section_80ccd1b,
                section_80ccd2 = excluded.section_80ccd2,
                basic_salary = excluded.basic_salary,
                hra_received = excluded.hra_received,
                rent_paid = excluded.rent_paid,
                other_deductions = excluded.other_deductions,
                total_claimed = excluded.total_claimed,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                user_id,
                financial_year,
                float(data.get("section_80c", 0)),
                float(data.get("section_80d", 0)),
                1 if data.get("parents_senior") else 0,
                float(data.get("section_80g", 0)),
                float(data.get("section_80e", 0)),
                float(data.get("section_80tta_80ttb", 0)),
                float(data.get("section_24b", 0)),
                float(data.get("hra_exemption", 0)),
                float(data.get("section_80ccd1b", 0)),
                float(data.get("section_80ccd2", 0)),
                float(data.get("basic_salary", 0)),
                float(data.get("hra_received", 0)),
                float(data.get("rent_paid", 0)),
                float(data.get("other_deductions", 0)),
                total_claimed,
            ),
        )


def get_deductions(user_id: int, financial_year: str) -> Dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM Deductions WHERE user_id = ? AND financial_year = ?",
            (user_id, financial_year),
        ).fetchone()
        if row:
            return dict(row)
    return {
        "financial_year": financial_year,
        "section_80c": 0.0,
        "section_80d": 0.0,
        "parents_senior": 0,
        "section_80g": 0.0,
        "section_80e": 0.0,
        "section_80tta_80ttb": 0.0,
        "section_24b": 0.0,
        "hra_exemption": 0.0,
        "section_80ccd1b": 0.0,
        "section_80ccd2": 0.0,
        "basic_salary": 0.0,
        "hra_received": 0.0,
        "rent_paid": 0.0,
        "other_deductions": 0.0,
        "total_claimed": 0.0,
    }


# ---------- Calculation & Comparison logs ----------

def save_calculation_snapshot(user_id: int, comparison: Dict[str, Any]) -> None:
    fy = comparison["financial_year"]
    with get_connection() as conn:
        for key in ("old", "new"):
            res = comparison[key]
            conn.execute(
                """
                INSERT INTO Tax_Calculations (
                    user_id, financial_year, regime, gross_income, total_deductions,
                    taxable_income, slab_tax, special_cg_tax, rebate_87a, marginal_relief,
                    surcharge, cess, final_tax_payable, effective_rate, breakdown_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    fy,
                    res["regime"],
                    res["gross_total_income"],
                    res["total_deductions"],
                    res["taxable_income"],
                    res["slab_tax"],
                    res["special_cg_tax"],
                    res["rebate_87a"],
                    res["rebate_marginal_relief"] + res["surcharge_marginal_relief"],
                    res["surcharge"],
                    res["cess"],
                    res["final_tax_payable"],
                    res["effective_tax_rate"],
                    json.dumps(res["steps"]),
                ),
            )

        conn.execute(
            """
            INSERT INTO Tax_Regime_Comparison (
                user_id, financial_year, old_taxable_income, new_taxable_income,
                old_deductions, new_deductions, old_tax_payable, new_tax_payable,
                tax_difference, recommended_regime, summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                fy,
                comparison["old"]["taxable_income"],
                comparison["new"]["taxable_income"],
                comparison["old"]["total_deductions"],
                comparison["new"]["total_deductions"],
                comparison["old"]["final_tax_payable"],
                comparison["new"]["final_tax_payable"],
                comparison["tax_difference"],
                comparison["recommended_regime"],
                comparison["reason"],
            ),
        )


def get_calculation_history(user_id: int, limit: int = 12) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM Tax_Regime_Comparison
            WHERE user_id = ?
            ORDER BY compared_at DESC, id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]


# ---------- AI Recommendations ----------

def save_recommendation(
    user_id: int,
    financial_year: str,
    source: str,
    recommendation_text: str,
    structured: Optional[List[Dict[str, Any]]] = None,
) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO AI_Recommendations (user_id, financial_year, source, recommendation_text, structured_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, financial_year, source, recommendation_text, json.dumps(structured or [])),
        )
        return int(cur.lastrowid)


def get_latest_recommendations(user_id: int, financial_year: str, limit: int = 5) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM AI_Recommendations
            WHERE user_id = ? AND financial_year = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (user_id, financial_year, limit),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["structured"] = json.loads(d["structured_json"]) if d.get("structured_json") else []
            except json.JSONDecodeError:
                d["structured"] = []
            out.append(d)
        return out


# ---------- Tax Reports ----------

def save_report_record(
    user_id: int,
    financial_year: str,
    file_name: str,
    recommended_regime: str,
    old_tax_payable: float,
    new_tax_payable: float,
    potential_savings: float,
) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO Tax_Reports (
                user_id, financial_year, file_name, recommended_regime,
                old_tax_payable, new_tax_payable, potential_savings
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                financial_year,
                file_name,
                recommended_regime,
                old_tax_payable,
                new_tax_payable,
                potential_savings,
            ),
        )
        return int(cur.lastrowid)


def get_user_reports(user_id: int) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM Tax_Reports
            WHERE user_id = ?
            ORDER BY generated_at DESC, id DESC
            """,
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_report_by_id(report_id: int, user_id: int) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM Tax_Reports WHERE id = ? AND user_id = ?",
            (report_id, user_id),
        ).fetchone()
        return dict(row) if row else None
