"""Verified, configurable Indian Income Tax rules for FY 2025-26 and FY 2026-27.

Sources:
- FY 2025-26 (AY 2026-27): Income-tax Act, 1961 as amended by Finance Act, 2025.
- FY 2026-27 (AY 2027-28): Income-tax Act, 2025 (effective 1 April 2026) and Finance Act, 2026.

All monetary values are in Indian Rupees (INR).
Slabs are tuples of (upper_limit_or_None, rate_decimal).
"""

from typing import Any, Dict

# Common surcharge schedules
_NEW_REGIME_SURCHARGE = [
    (5_000_000, 0.00),
    (10_000_000, 0.10),
    (20_000_000, 0.15),
    (None, 0.25),  # Capped at 25% under New Regime
]

_OLD_REGIME_SURCHARGE = [
    (5_000_000, 0.00),
    (10_000_000, 0.10),
    (20_000_000, 0.15),
    (50_000_000, 0.25),
    (None, 0.37),
]

_NEW_REGIME_SLABS = [
    (400_000, 0.00),
    (800_000, 0.05),
    (1_200_000, 0.10),
    (1_600_000, 0.15),
    (2_000_000, 0.20),
    (2_400_000, 0.25),
    (None, 0.30),
]

_OLD_REGIME_SLABS_BY_AGE = {
    "below_60": [
        (250_000, 0.00),
        (500_000, 0.05),
        (1_000_000, 0.20),
        (None, 0.30),
    ],
    "senior_60_80": [
        (300_000, 0.00),
        (500_000, 0.05),
        (1_000_000, 0.20),
        (None, 0.30),
    ],
    "super_senior_80_plus": [
        (500_000, 0.00),
        (1_000_000, 0.20),
        (None, 0.30),
    ],
}

TAX_RULES: Dict[str, Dict[str, Any]] = {
    "2025-26": {
        "financial_year": "2025-26",
        "assessment_year": "2026-27",
        "governing_law": "Income-tax Act, 1961 (as amended by Finance Act, 2025)",
        "default_regime": "new",
        "cess_rate": 0.04,
        "notes": [
            "New Tax Regime is the default regime for FY 2025-26.",
            "Salaried individuals with gross salary up to ₹12,75,000 (₹12,00,000 taxable after ₹75,000 standard deduction) pay zero normal-slab tax under Section 87A rebate.",
            "HRA 50% metro city rate applies to Delhi, Mumbai, Kolkata, and Chennai (40% for other cities).",
            "Taxable income is rounded to the nearest ₹10 (Section 288A) and final tax payable is rounded to the nearest ₹10 (Section 288B).",
        ],
        "hra_metro_cities": ["Delhi", "Mumbai", "Kolkata", "Chennai"],
        "hra_metro_rate": 0.50,
        "hra_non_metro_rate": 0.40,
        "capital_gains": {
            "stcg_111a_rate": 0.20,
            "ltcg_112a_rate": 0.125,
            "ltcg_112a_exemption": 125_000,
        },
        "regimes": {
            "new": {
                "name": "New Tax Regime",
                "short_name": "New Regime",
                "standard_deduction": 75_000,
                "slabs": {
                    "below_60": _NEW_REGIME_SLABS,
                    "senior_60_80": _NEW_REGIME_SLABS,
                    "super_senior_80_plus": _NEW_REGIME_SLABS,
                },
                "rebate_87a": {
                    "income_limit": 1_200_000,
                    "max_rebate": 60_000,
                    "marginal_relief": True,
                },
                "surcharge": _NEW_REGIME_SURCHARGE,
                "allowed_deductions": {
                    "section_80c": {"allowed": False, "max": 0, "label": "Section 80C (PPF, ELSS, EPF, LIC, etc.)"},
                    "section_80d": {"allowed": False, "max": 0, "label": "Section 80D (Health Insurance)"},
                    "section_80g": {"allowed": False, "max": 0, "label": "Section 80G (Eligible Donations)"},
                    "section_80e": {"allowed": False, "max": 0, "label": "Section 80E (Education Loan Interest)"},
                    "section_80tta_80ttb": {"allowed": False, "max": 0, "label": "Section 80TTA / 80TTB (Savings/Deposit Interest)"},
                    "section_24b": {"allowed": False, "max": 0, "label": "Section 24(b) (Self-occupied Home Loan Interest)"},
                    "hra_exemption": {"allowed": False, "max": 0, "label": "HRA Exemption"},
                    "section_80ccd1b": {"allowed": False, "max": 0, "label": "Section 80CCD(1B) (Self NPS Contribution)"},
                    "section_80ccd2": {"allowed": True, "max_pct_private": 0.14, "max_pct_govt": 0.14, "label": "Section 80CCD(2) (Employer NPS Contribution)"},
                    "other_deductions": {"allowed": False, "max": 0, "label": "Other Applicable Deductions"},
                },
            },
            "old": {
                "name": "Old Tax Regime",
                "short_name": "Old Regime",
                "standard_deduction": 50_000,
                "slabs": _OLD_REGIME_SLABS_BY_AGE,
                "rebate_87a": {
                    "income_limit": 500_000,
                    "max_rebate": 12_500,
                    "marginal_relief": False,
                },
                "surcharge": _OLD_REGIME_SURCHARGE,
                "allowed_deductions": {
                    "section_80c": {"allowed": True, "max": 150_000, "label": "Section 80C (PPF, ELSS, EPF, LIC, etc.)"},
                    "section_80d": {
                        "allowed": True,
                        "max_self_below_60": 25_000,
                        "max_self_senior": 50_000,
                        "max_parents_below_60": 25_000,
                        "max_parents_senior": 50_000,
                        "max": 100_000,
                        "label": "Section 80D (Health Insurance)",
                    },
                    "section_80g": {"allowed": True, "max": None, "label": "Section 80G (Eligible Donations)"},
                    "section_80e": {"allowed": True, "max": None, "label": "Section 80E (Education Loan Interest - max 8 years)"},
                    "section_80tta_80ttb": {
                        "allowed": True,
                        "max_80tta": 10_000,
                        "max_80ttb": 50_000,
                        "label": "Section 80TTA (<60) / 80TTB (60+)",
                    },
                    "section_24b": {"allowed": True, "max": 200_000, "label": "Section 24(b) (Self-occupied Home Loan Interest)"},
                    "hra_exemption": {"allowed": True, "max": None, "label": "HRA Exemption"},
                    "section_80ccd1b": {"allowed": True, "max": 50_000, "label": "Section 80CCD(1B) (Additional Self NPS)"},
                    "section_80ccd2": {"allowed": True, "max_pct_private": 0.10, "max_pct_govt": 0.14, "label": "Section 80CCD(2) (Employer NPS Contribution)"},
                    "other_deductions": {"allowed": True, "max": None, "label": "Other Applicable Deductions"},
                },
            },
        },
    },
    "2026-27": {
        "financial_year": "2026-27",
        "assessment_year": "2027-28",
        "governing_law": "Income-tax Act, 2025 (effective 1 April 2026) & Finance Act, 2026",
        "default_regime": "new",
        "cess_rate": 0.04,
        "notes": [
            "Core income tax slabs, standard deduction, Section 87A rebate, surcharge, and 4% cess remain unchanged from FY 2025-26.",
            "New Tax Regime remains the default regime.",
            "From FY 2026-27, the 50% metro city HRA exemption tier expands to include Bengaluru, Hyderabad, Pune, and Ahmedabad alongside Delhi, Mumbai, Kolkata, and Chennai.",
            "Salaried individuals with gross salary up to ₹12,75,000 pay zero normal-slab tax under the New Tax Regime (₹75,000 standard deduction + ₹60,000 rebate u/s 87A).",
            "Under the Income-tax Act, 2025, statutory numbering is reorganised for simplicity; traditional section labels (80C, 80D, HRA, etc.) are shown alongside for taxpayer familiarity.",
        ],
        "hra_metro_cities": [
            "Delhi",
            "Mumbai",
            "Kolkata",
            "Chennai",
            "Bengaluru",
            "Hyderabad",
            "Pune",
            "Ahmedabad",
        ],
        "hra_metro_rate": 0.50,
        "hra_non_metro_rate": 0.40,
        "capital_gains": {
            "stcg_111a_rate": 0.20,
            "ltcg_112a_rate": 0.125,
            "ltcg_112a_exemption": 125_000,
        },
        "regimes": {
            "new": {
                "name": "New Tax Regime",
                "short_name": "New Regime",
                "standard_deduction": 75_000,
                "slabs": {
                    "below_60": _NEW_REGIME_SLABS,
                    "senior_60_80": _NEW_REGIME_SLABS,
                    "super_senior_80_plus": _NEW_REGIME_SLABS,
                },
                "rebate_87a": {
                    "income_limit": 1_200_000,
                    "max_rebate": 60_000,
                    "marginal_relief": True,
                },
                "surcharge": _NEW_REGIME_SURCHARGE,
                "allowed_deductions": {
                    "section_80c": {"allowed": False, "max": 0, "label": "Section 80C (PPF, ELSS, EPF, LIC, etc.)"},
                    "section_80d": {"allowed": False, "max": 0, "label": "Section 80D (Health Insurance)"},
                    "section_80g": {"allowed": False, "max": 0, "label": "Section 80G (Eligible Donations)"},
                    "section_80e": {"allowed": False, "max": 0, "label": "Section 80E (Education Loan Interest)"},
                    "section_80tta_80ttb": {"allowed": False, "max": 0, "label": "Section 80TTA / 80TTB (Savings/Deposit Interest)"},
                    "section_24b": {"allowed": False, "max": 0, "label": "Section 24(b) (Self-occupied Home Loan Interest)"},
                    "hra_exemption": {"allowed": False, "max": 0, "label": "HRA Exemption"},
                    "section_80ccd1b": {"allowed": False, "max": 0, "label": "Section 80CCD(1B) (Self NPS Contribution)"},
                    "section_80ccd2": {"allowed": True, "max_pct_private": 0.14, "max_pct_govt": 0.14, "label": "Section 80CCD(2) (Employer NPS Contribution)"},
                    "other_deductions": {"allowed": False, "max": 0, "label": "Other Applicable Deductions"},
                },
            },
            "old": {
                "name": "Old Tax Regime",
                "short_name": "Old Regime",
                "standard_deduction": 50_000,
                "slabs": _OLD_REGIME_SLABS_BY_AGE,
                "rebate_87a": {
                    "income_limit": 500_000,
                    "max_rebate": 12_500,
                    "marginal_relief": False,
                },
                "surcharge": _OLD_REGIME_SURCHARGE,
                "allowed_deductions": {
                    "section_80c": {"allowed": True, "max": 150_000, "label": "Section 80C (PPF, ELSS, EPF, LIC, etc.)"},
                    "section_80d": {
                        "allowed": True,
                        "max_self_below_60": 25_000,
                        "max_self_senior": 50_000,
                        "max_parents_below_60": 25_000,
                        "max_parents_senior": 50_000,
                        "max": 100_000,
                        "label": "Section 80D (Health Insurance)",
                    },
                    "section_80g": {"allowed": True, "max": None, "label": "Section 80G (Eligible Donations)"},
                    "section_80e": {"allowed": True, "max": None, "label": "Section 80E (Education Loan Interest - max 8 years)"},
                    "section_80tta_80ttb": {
                        "allowed": True,
                        "max_80tta": 10_000,
                        "max_80ttb": 50_000,
                        "label": "Section 80TTA (<60) / 80TTB (60+)",
                    },
                    "section_24b": {"allowed": True, "max": 200_000, "label": "Section 24(b) (Self-occupied Home Loan Interest)"},
                    "hra_exemption": {"allowed": True, "max": None, "label": "HRA Exemption"},
                    "section_80ccd1b": {"allowed": True, "max": 50_000, "label": "Section 80CCD(1B) (Additional Self NPS)"},
                    "section_80ccd2": {"allowed": True, "max_pct_private": 0.10, "max_pct_govt": 0.14, "label": "Section 80CCD(2) (Employer NPS Contribution)"},
                    "other_deductions": {"allowed": True, "max": None, "label": "Other Applicable Deductions"},
                },
            },
        },
    },
}


def get_rules(financial_year: str) -> Dict[str, Any]:
    """Return verified tax rule dictionary for the given financial year."""
    if financial_year not in TAX_RULES:
        raise ValueError(
            f"Unsupported financial year '{financial_year}'. Supported: {', '.join(TAX_RULES.keys())}"
        )
    return TAX_RULES[financial_year]


def format_inr(amount: float) -> str:
    """Format a number in standard Indian Rupee grouping (e.g., ₹12,75,000)."""
    sign = "-" if amount < 0 else ""
    value = abs(round(amount))
    s = str(value)
    if len(s) <= 3:
        return f"{sign}₹{s}"
    last3 = s[-3:]
    rest = s[:-3]
    groups = []
    while len(rest) > 2:
        groups.insert(0, rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.insert(0, rest)
    return f"{sign}₹{','.join(groups)},{last3}"


def summarize_rules_for_prompt(financial_year: str) -> str:
    """Build a compact, verified rule sheet for grounding the Gemini AI assistant."""
    rules = get_rules(financial_year)
    lines = [
        f"VERIFIED INDIAN INCOME TAX RULES — FY {rules['financial_year']} (AY {rules['assessment_year']})",
        f"Governing Law: {rules['governing_law']}",
        f"Default Regime: New Tax Regime",
        f"Health & Education Cess: {int(rules['cess_rate'] * 100)}% on (Income Tax + Surcharge)",
        "",
        "NEW TAX REGIME:",
        f"- Standard Deduction (salaried/pensioners): {format_inr(rules['regimes']['new']['standard_deduction'])}",
        "- Slabs (all ages): Up to ₹4,00,000: 0% | ₹4,00,001–₹8,00,000: 5% | ₹8,00,001–₹12,00,000: 10% | ₹12,00,001–₹16,00,000: 15% | ₹16,00,001–₹20,00,000: 20% | ₹20,00,001–₹24,00,000: 25% | Above ₹24,00,000: 30%",
        "- Section 87A Rebate: Up to ₹60,000 if normal taxable income <= ₹12,00,000 (with marginal relief just above ₹12,00,000; effective zero tax for salaried up to ₹12,75,000).",
        "- Surcharge: Up to ₹50L: 0% | ₹50L–₹1Cr: 10% | ₹1Cr–₹2Cr: 15% | Above ₹2Cr: 25% (capped at 25%). Marginal relief applies at thresholds.",
        "- Allowed Deductions: Standard Deduction (₹75,000) and Employer NPS u/s 80CCD(2) (up to 14% of Basic+DA for private & govt). Section 80C, 80D, 80E, 80G, 80TTA/80TTB, 24(b) self-occupied, HRA, and 80CCD(1B) are NOT allowed.",
        "",
        "OLD TAX REGIME:",
        f"- Standard Deduction (salaried/pensioners): {format_inr(rules['regimes']['old']['standard_deduction'])}",
        "- Slabs (Below 60): Up to ₹2,50,000: 0% | ₹2,50,001–₹5,00,000: 5% | ₹5,00,001–₹10,00,000: 20% | Above ₹10,00,000: 30%",
        "- Slabs (Senior 60–79): Up to ₹3,00,000: 0% | ₹3,00,001–₹5,00,000: 5% | ₹5,00,001–₹10,00,000: 20% | Above ₹10,00,000: 30%",
        "- Slabs (Super Senior 80+): Up to ₹5,00,000: 0% | ₹5,00,001–₹10,00,000: 20% | Above ₹10,00,000: 30%",
        "- Section 87A Rebate: Up to ₹12,500 if taxable income <= ₹5,00,000 (no marginal relief on rebate).",
        "- Surcharge: Up to ₹50L: 0% | ₹50L–₹1Cr: 10% | ₹1Cr–₹2Cr: 15% | ₹2Cr–₹5Cr: 25% | Above ₹5Cr: 37%. Marginal relief applies at thresholds.",
        "- Major Deduction Caps (Old Regime):",
        "  * Section 80C: ₹1,50,000",
        "  * Section 80CCD(1B) (self NPS): ₹50,000",
        "  * Section 80CCD(2) (employer NPS): 10% of Basic+DA (private) / 14% (govt)",
        "  * Section 80D (Health Insurance): ₹25,000 self/family (<60) or ₹50,000 (60+); parents ₹25,000 (<60) or ₹50,000 (60+); combined max ₹1,00,000",
        "  * Section 80E (Education Loan Interest): No monetary cap (up to 8 years)",
        "  * Section 80G (Eligible Donations): 50%/100% subject to statutory qualifying limits; cash > ₹2,000 not eligible",
        "  * Section 80TTA (<60): ₹10,000 on savings interest | Section 80TTB (60+): ₹50,000 on deposit interest",
        "  * Section 24(b) (Self-occupied Home Loan Interest): ₹2,00,000",
        f"  * HRA Exemption: min(actual HRA, rent paid - 10% of Basic, 50% metro / 40% non-metro). Metro cities for FY {financial_year}: {', '.join(rules['hra_metro_cities'])}.",
        "",
        "CAPITAL GAINS (SPECIAL RATES WHEN APPLICABLE):",
        "- Equity STCG u/s 111A: 20% (surcharge capped at 15%)",
        "- Equity LTCG u/s 112A: 12.5% on gains exceeding ₹1,25,000 (surcharge capped at 15%)",
        "- Section 87A rebate does not offset equity special-rate LTCG/STCG tax.",
        "",
        "IMPORTANT: Rounding to nearest ₹10 under Sections 288A/288B applies.",
    ]
    return "\n".join(lines)
