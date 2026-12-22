"""Pure-Python Indian Income Tax calculation and regime comparison engine."""

import math
from typing import Any, Dict, List, Optional, Tuple
from tax_rules import format_inr, get_rules


def _to_float(value: Any) -> float:
    try:
        num = float(value or 0.0)
        if isinstance(value, bool) or not math.isfinite(num):
            return 0.0
        return max(0.0, num)
    except (TypeError, ValueError):
        return 0.0


def _to_signed_float(value: Any) -> float:
    try:
        num = float(value or 0.0)
        return num if not isinstance(value, bool) and math.isfinite(num) else 0.0
    except (TypeError, ValueError):
        return 0.0


def round_nearest_10(amount: float) -> float:
    """Round monetary amount to nearest multiple of ₹10 (Sections 288A / 288B)."""
    if amount <= 0:
        return 0.0
    return float(int((amount + 5) // 10) * 10)


def calculate_hra_exemption(
    basic_salary: float,
    hra_received: float,
    rent_paid: float,
    city: str,
    financial_year: str = "2025-26",
) -> Dict[str, Any]:
    """Compute eligible HRA exemption under statutory rules for the given FY."""
    rules = get_rules(financial_year)
    basic = _to_float(basic_salary)
    hra = _to_float(hra_received)
    rent = _to_float(rent_paid)

    metro_cities = [c.lower() for c in rules["hra_metro_cities"]]
    is_metro = city.strip().lower() in metro_cities
    pct = rules["hra_metro_rate"] if is_metro else rules["hra_non_metro_rate"]

    if basic <= 0 or hra <= 0 or rent <= 0:
        return {
            "exempt_hra": 0.0,
            "actual_hra": hra,
            "rent_minus_10_pct": 0.0,
            "city_pct_basic": 0.0,
            "is_metro": is_metro,
            "city_rate_pct": int(pct * 100),
            "metro_cities": rules["hra_metro_cities"],
        }

    rule_1 = hra
    rule_2 = max(0.0, rent - 0.10 * basic)
    rule_3 = pct * basic
    exempt = min(rule_1, rule_2, rule_3)
    return {
        "exempt_hra": round(exempt, 2),
        "actual_hra": round(rule_1, 2),
        "rent_minus_10_pct": round(rule_2, 2),
        "city_pct_basic": round(rule_3, 2),
        "is_metro": is_metro,
        "city_rate_pct": int(pct * 100),
        "metro_cities": rules["hra_metro_cities"],
    }


def compute_slab_tax(
    taxable_income: float, slabs: List[Tuple[Optional[float], float]]
) -> Tuple[float, List[Dict[str, Any]]]:
    """Apply progressive tax slabs and return (total_tax, step_breakdown)."""
    income = max(0.0, taxable_income)
    total_tax = 0.0
    lower = 0.0
    breakdown: List[Dict[str, Any]] = []

    for upper, rate in slabs:
        if upper is None:
            taxed_amount = max(0.0, income - lower)
            label = f"Above {format_inr(lower)}"
        else:
            taxed_amount = max(0.0, min(income, upper) - lower)
            label = f"{format_inr(lower)} – {format_inr(upper)}"

        slab_tax = round(taxed_amount * rate, 2)
        breakdown.append(
            {
                "range": label,
                "rate_pct": int(round(rate * 100)),
                "taxable_in_slab": round(taxed_amount, 2),
                "tax": slab_tax,
            }
        )
        total_tax += slab_tax
        if upper is not None:
            lower = upper
            if income <= upper:
                continue

    return round(total_tax, 2), breakdown


def compute_surcharge_with_marginal_relief(
    taxable_income: float,
    base_tax_after_rebate: float,
    surcharge_schedule: List[Tuple[Optional[float], float]],
    slabs: List[Tuple[Optional[float], float]],
    special_tax: float = 0.0,
    special_income: float = 0.0,
) -> Tuple[float, float, float]:
    """Compute surcharge rate, surcharge amount, and surcharge marginal relief.

    Enforces the statutory 15% surcharge cap on equity STCG u/s 111A and LTCG u/s 112A
    under both Old and New Tax Regimes.

    Returns (surcharge_rate, final_surcharge, marginal_relief_amount).
    """
    if base_tax_after_rebate <= 0:
        return 0.0, 0.0, 0.0

    # Determine applicable surcharge bracket and previous threshold
    applicable_rate = 0.0
    prev_threshold = 0.0
    prev_rate = 0.0
    for upper, rate in surcharge_schedule:
        if upper is None or taxable_income <= upper:
            applicable_rate = rate
            break
        prev_threshold = float(upper)
        prev_rate = rate

    if applicable_rate == 0.0:
        return 0.0, 0.0, 0.0

    normal_tax = max(0.0, base_tax_after_rebate - special_tax)
    special_rate = min(applicable_rate, 0.15)
    raw_surcharge = round(normal_tax * applicable_rate + special_tax * special_rate, 2)

    # Compute marginal relief vs exact previous threshold
    marginal_relief = 0.0
    if prev_threshold > 0 and taxable_income > prev_threshold:
        normal_at_threshold_income = max(0.0, prev_threshold - special_income)
        tax_at_threshold, _ = compute_slab_tax(normal_at_threshold_income, slabs)
        prev_special_rate = min(prev_rate, 0.15)
        tax_plus_surcharge_at_threshold = (
            tax_at_threshold * (1.0 + prev_rate)
            + special_tax * (1.0 + prev_special_rate)
        )
        excess_income = taxable_income - prev_threshold
        current_total = base_tax_after_rebate + raw_surcharge
        max_allowed_total = tax_plus_surcharge_at_threshold + excess_income
        if current_total > max_allowed_total:
            marginal_relief = round(current_total - max_allowed_total, 2)
            marginal_relief = min(marginal_relief, raw_surcharge)

    final_surcharge = max(0.0, round(raw_surcharge - marginal_relief, 2))
    return applicable_rate, final_surcharge, marginal_relief


def normalize_income(income: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize and total all income fields safely."""
    annual_salary = _to_float(income.get("annual_salary"))
    annual_bonus = _to_float(income.get("annual_bonus"))
    house_property = _to_signed_float(income.get("house_property_income"))
    business_income = _to_float(income.get("business_income"))
    capital_gains = _to_float(income.get("capital_gains"))
    capital_gains_type = str(income.get("capital_gains_type") or "slab").strip().lower()
    if capital_gains_type not in {"slab", "stcg_111a", "ltcg_112a"}:
        capital_gains_type = "slab"
    other_sources = _to_float(income.get("other_sources_income"))
    interest_income = _to_float(income.get("interest_income"))

    gross_salary_total = annual_salary + annual_bonus
    gross_total_income = max(
        0.0,
        gross_salary_total
        + house_property
        + business_income
        + capital_gains
        + other_sources
        + interest_income,
    )

    return {
        "annual_salary": round(annual_salary, 2),
        "annual_bonus": round(annual_bonus, 2),
        "gross_salary_total": round(gross_salary_total, 2),
        "house_property_income": round(house_property, 2),
        "business_income": round(business_income, 2),
        "capital_gains": round(capital_gains, 2),
        "capital_gains_type": capital_gains_type,
        "other_sources_income": round(other_sources, 2),
        "interest_income": round(interest_income, 2),
        "gross_total_income": round(gross_total_income, 2),
    }


def compute_eligible_deductions(
    income_norm: Dict[str, Any],
    deductions: Dict[str, Any],
    regime: str,
    financial_year: str,
    age_group: str = "below_60",
    employment_type: str = "private",
) -> Tuple[Dict[str, float], float, List[Dict[str, Any]]]:
    """Validate and cap all deductions for the specified regime and FY."""
    rules = get_rules(financial_year)
    regime_rule = rules["regimes"][regime]
    allowed = regime_rule["allowed_deductions"]

    is_senior = age_group in {"senior_60_80", "super_senior_80_plus"}
    parents_senior = bool(deductions.get("parents_senior", False))
    gross_salary = income_norm["gross_salary_total"]
    interest_income = income_norm["interest_income"]

    # Standard deduction applies to salaried individuals / pensioners, capped at salary+bonus
    std_deduction = (
        min(float(regime_rule["standard_deduction"]), gross_salary)
        if gross_salary > 0
        else 0.0
    )

    raw_80c = _to_float(deductions.get("section_80c"))
    raw_80d = _to_float(deductions.get("section_80d"))
    raw_80g = _to_float(deductions.get("section_80g"))
    raw_80e = _to_float(deductions.get("section_80e"))
    raw_80tta_ttb = _to_float(deductions.get("section_80tta_80ttb"))
    raw_24b = _to_float(deductions.get("section_24b"))
    raw_hra = _to_float(deductions.get("hra_exemption"))
    raw_80ccd1b = _to_float(deductions.get("section_80ccd1b"))
    raw_80ccd2 = _to_float(deductions.get("section_80ccd2"))
    raw_other = _to_float(deductions.get("other_deductions"))

    basic_salary_for_nps = _to_float(deductions.get("basic_salary")) or (gross_salary * 0.5)

    claimed: Dict[str, float] = {}
    details: List[Dict[str, Any]] = []

    def add_item(key: str, label: str, entered: float, eligible: float, cap_note: str) -> None:
        claimed[key] = round(eligible, 2)
        details.append(
            {
                "key": key,
                "label": label,
                "entered": round(entered, 2),
                "eligible": round(eligible, 2),
                "allowed": bool(allowed.get(key, {}).get("allowed", key == "standard_deduction")),
                "cap_note": cap_note,
            }
        )

    add_item(
        "standard_deduction",
        "Standard Deduction (Salary / Pension)",
        float(regime_rule["standard_deduction"]) if gross_salary > 0 else 0.0,
        std_deduction,
        f"Max {format_inr(regime_rule['standard_deduction'])} (for salaried)",
    )

    if allowed["section_80c"]["allowed"]:
        cap_80c = float(allowed["section_80c"]["max"])
        add_item("section_80c", "Section 80C", raw_80c, min(raw_80c, cap_80c), f"Max {format_inr(cap_80c)}")
    else:
        add_item("section_80c", "Section 80C", raw_80c, 0.0, "Not allowed in New Regime")

    if allowed["section_80d"]["allowed"]:
        self_cap = allowed["section_80d"]["max_self_senior"] if is_senior else allowed["section_80d"]["max_self_below_60"]
        parent_cap = allowed["section_80d"]["max_parents_senior"] if parents_senior else allowed["section_80d"]["max_parents_below_60"]
        cap_80d = float(self_cap + parent_cap)
        add_item(
            "section_80d",
            "Section 80D (Health Insurance)",
            raw_80d,
            min(raw_80d, cap_80d),
            f"Max {format_inr(cap_80d)} (self + parents)",
        )
    else:
        add_item("section_80d", "Section 80D (Health Insurance)", raw_80d, 0.0, "Not allowed in New Regime")

    if allowed["section_80g"]["allowed"]:
        add_item(
            "section_80g",
            "Section 80G (Eligible Donations)",
            raw_80g,
            raw_80g,
            "Qualifying amount (50%/100% rules apply)",
        )
    else:
        add_item("section_80g", "Section 80G (Eligible Donations)", raw_80g, 0.0, "Not allowed in New Regime")

    if allowed["section_80e"]["allowed"]:
        add_item(
            "section_80e",
            "Section 80E (Education Loan Interest)",
            raw_80e,
            raw_80e,
            "No monetary cap (up to 8 yrs)",
        )
    else:
        add_item("section_80e", "Section 80E (Education Loan Interest)", raw_80e, 0.0, "Not allowed in New Regime")

    if allowed["section_80tta_80ttb"]["allowed"]:
        cap_tt = (
            float(allowed["section_80tta_80ttb"]["max_80ttb"])
            if is_senior
            else float(allowed["section_80tta_80ttb"]["max_80tta"])
        )
        effective_tt = min(raw_80tta_ttb, cap_tt)
        if interest_income > 0:
            effective_tt = min(effective_tt, interest_income)
        tt_label = "Section 80TTB (Senior Deposit Interest)" if is_senior else "Section 80TTA (Savings Interest)"
        add_item(
            "section_80tta_80ttb",
            tt_label,
            raw_80tta_ttb,
            effective_tt,
            f"Max {format_inr(cap_tt)} (capped at interest income)",
        )
    else:
        add_item("section_80tta_80ttb", "Section 80TTA / 80TTB", raw_80tta_ttb, 0.0, "Not allowed in New Regime")

    if allowed["section_24b"]["allowed"]:
        cap_24b = float(allowed["section_24b"]["max"])
        add_item(
            "section_24b",
            "Section 24(b) (Home Loan Interest)",
            raw_24b,
            min(raw_24b, cap_24b),
            f"Max {format_inr(cap_24b)} (self-occupied)",
        )
    else:
        add_item("section_24b", "Section 24(b) (Home Loan Interest)", raw_24b, 0.0, "Not allowed for self-occupied in New Regime")

    if allowed["hra_exemption"]["allowed"]:
        hra_eligible = min(raw_hra, gross_salary) if gross_salary > 0 else 0.0
        add_item(
            "hra_exemption",
            "HRA Exemption",
            raw_hra,
            hra_eligible,
            "Least of statutory 3-rule formula",
        )
    else:
        add_item("hra_exemption", "HRA Exemption", raw_hra, 0.0, "Not allowed in New Regime")

    if allowed["section_80ccd1b"]["allowed"]:
        cap_1b = float(allowed["section_80ccd1b"]["max"])
        add_item(
            "section_80ccd1b",
            "Section 80CCD(1B) (Self NPS)",
            raw_80ccd1b,
            min(raw_80ccd1b, cap_1b),
            f"Max {format_inr(cap_1b)}",
        )
    else:
        add_item("section_80ccd1b", "Section 80CCD(1B) (Self NPS)", raw_80ccd1b, 0.0, "Not allowed in New Regime")

    if allowed["section_80ccd2"]["allowed"]:
        pct_key = "max_pct_govt" if employment_type == "govt" else "max_pct_private"
        pct = float(allowed["section_80ccd2"][pct_key])
        cap_2 = round(basic_salary_for_nps * pct, 2)
        add_item(
            "section_80ccd2",
            "Section 80CCD(2) (Employer NPS)",
            raw_80ccd2,
            min(raw_80ccd2, cap_2),
            f"Max {int(pct * 100)}% of Basic+DA ({format_inr(cap_2)})",
        )
    else:
        add_item("section_80ccd2", "Section 80CCD(2) (Employer NPS)", raw_80ccd2, 0.0, "Not allowed")

    if allowed["other_deductions"]["allowed"]:
        add_item(
            "other_deductions",
            "Other Applicable Deductions",
            raw_other,
            raw_other,
            "Subject to statutory eligibility",
        )
    else:
        add_item("other_deductions", "Other Applicable Deductions", raw_other, 0.0, "Not allowed in New Regime")

    total_eligible = round(sum(claimed.values()), 2)
    return claimed, total_eligible, details


def calculate_regime_tax(
    income: Dict[str, Any],
    deductions: Dict[str, Any],
    regime: str,
    financial_year: str = "2025-26",
    age_group: str = "below_60",
    employment_type: str = "private",
) -> Dict[str, Any]:
    """Compute complete tax liability for either 'new' or 'old' regime."""
    if regime not in {"new", "old"}:
        raise ValueError("Regime must be 'new' or 'old'.")
    if age_group not in {"below_60", "senior_60_80", "super_senior_80_plus"}:
        age_group = "below_60"

    rules = get_rules(financial_year)
    regime_rule = rules["regimes"][regime]
    income_norm = normalize_income(income)

    deduction_map, total_deductions, deduction_details = compute_eligible_deductions(
        income_norm, deductions, regime, financial_year, age_group, employment_type
    )

    gross_total_income = income_norm["gross_total_income"]
    cg_amount = income_norm["capital_gains"]
    cg_type = income_norm["capital_gains_type"]

    # Separate special-rate capital gains from normal slab income
    special_cg_income = cg_amount if cg_type in {"stcg_111a", "ltcg_112a"} else 0.0
    normal_gross_income = max(0.0, gross_total_income - special_cg_income)

    # Deductions cannot exceed normal gross income (Chapter VI-A not allowed against special-rate CG)
    effective_deductions = min(total_deductions, normal_gross_income)
    normal_taxable_income = round_nearest_10(max(0.0, normal_gross_income - effective_deductions))
    total_taxable_income = round_nearest_10(normal_taxable_income + special_cg_income)

    # 1. Slab tax on normal taxable income
    slabs = regime_rule["slabs"][age_group]
    slab_tax, slab_breakdown = compute_slab_tax(normal_taxable_income, slabs)

    # 2. Special-rate Capital Gains tax (if selected)
    special_cg_tax = 0.0
    special_cg_note = "Taxed at slab rate"
    if cg_type == "stcg_111a" and special_cg_income > 0:
        rate = rules["capital_gains"]["stcg_111a_rate"]
        special_cg_tax = round(special_cg_income * rate, 2)
        special_cg_note = f"STCG u/s 111A @ {int(rate * 100)}%"
    elif cg_type == "ltcg_112a" and special_cg_income > 0:
        rate = rules["capital_gains"]["ltcg_112a_rate"]
        exempt = rules["capital_gains"]["ltcg_112a_exemption"]
        taxable_ltcg = max(0.0, special_cg_income - exempt)
        special_cg_tax = round(taxable_ltcg * rate, 2)
        special_cg_note = f"LTCG u/s 112A @ {int(rate * 100)}% above {format_inr(exempt)}"

    # 3. Section 87A Rebate & Rebate Marginal Relief (applies to normal slab tax only)
    rebate_cfg = regime_rule["rebate_87a"]
    rebate_87a = 0.0
    rebate_marginal_relief = 0.0
    income_limit = float(rebate_cfg["income_limit"])
    max_rebate = float(rebate_cfg["max_rebate"])

    if normal_taxable_income <= income_limit:
        rebate_87a = min(slab_tax, max_rebate)
    elif rebate_cfg.get("marginal_relief"):
        excess_over_limit = normal_taxable_income - income_limit
        if slab_tax > excess_over_limit:
            rebate_marginal_relief = round(slab_tax - excess_over_limit, 2)

    normal_tax_after_rebate = max(0.0, round(slab_tax - rebate_87a - rebate_marginal_relief, 2))
    tax_after_rebate = round(normal_tax_after_rebate + special_cg_tax, 2)

    # 4. Surcharge & Surcharge Marginal Relief
    surcharge_rate, surcharge, surcharge_marginal_relief = compute_surcharge_with_marginal_relief(
        taxable_income=total_taxable_income,
        base_tax_after_rebate=tax_after_rebate,
        surcharge_schedule=regime_rule["surcharge"],
        slabs=slabs,
        special_tax=special_cg_tax,
        special_income=special_cg_income,
    )

    tax_before_cess = round(tax_after_rebate + surcharge, 2)
    cess = round(tax_before_cess * float(rules["cess_rate"]), 2)
    final_tax_payable = round_nearest_10(tax_before_cess + cess)

    effective_tax_rate = (
        round((final_tax_payable / gross_total_income) * 100, 2)
        if gross_total_income > 0
        else 0.0
    )

    steps = [
        {"label": "Gross Total Income", "amount": round(gross_total_income, 2)},
        {"label": "Less: Eligible Deductions & Exemptions", "amount": -round(effective_deductions, 2)},
        {"label": "Total Taxable Income (rounded u/s 288A)", "amount": total_taxable_income},
        {"label": "Income Tax at Slab Rates", "amount": slab_tax},
    ]
    if special_cg_tax > 0:
        steps.append({"label": f"Capital Gains Tax ({special_cg_note})", "amount": special_cg_tax})
    if rebate_87a > 0:
        steps.append({"label": "Less: Section 87A Rebate", "amount": -round(rebate_87a, 2)})
    if rebate_marginal_relief > 0:
        steps.append({"label": "Less: Marginal Relief (u/s 87A threshold)", "amount": -rebate_marginal_relief})
    if surcharge > 0 or surcharge_marginal_relief > 0:
        steps.append({"label": f"Add: Surcharge ({int(surcharge_rate * 100)}%)", "amount": surcharge})
    if surcharge_marginal_relief > 0:
        steps.append({"label": "Surcharge Marginal Relief Applied", "amount": -surcharge_marginal_relief})
    steps.append({"label": f"Add: Health & Education Cess ({int(rules['cess_rate'] * 100)}%)", "amount": cess})
    steps.append({"label": "Final Tax Payable (rounded u/s 288B)", "amount": final_tax_payable})

    return {
        "financial_year": financial_year,
        "assessment_year": rules["assessment_year"],
        "regime": regime,
        "regime_name": regime_rule["name"],
        "age_group": age_group,
        "employment_type": employment_type,
        "gross_total_income": round(gross_total_income, 2),
        "normal_gross_income": round(normal_gross_income, 2),
        "special_cg_income": round(special_cg_income, 2),
        "special_cg_tax": special_cg_tax,
        "special_cg_note": special_cg_note,
        "total_deductions": round(effective_deductions, 2),
        "raw_total_deductions": round(total_deductions, 2),
        "deduction_map": deduction_map,
        "deduction_details": deduction_details,
        "normal_taxable_income": normal_taxable_income,
        "taxable_income": total_taxable_income,
        "slab_tax": slab_tax,
        "slab_breakdown": slab_breakdown,
        "rebate_87a": round(rebate_87a, 2),
        "rebate_marginal_relief": rebate_marginal_relief,
        "tax_after_rebate": tax_after_rebate,
        "surcharge_rate": surcharge_rate,
        "surcharge": surcharge,
        "surcharge_marginal_relief": surcharge_marginal_relief,
        "cess": cess,
        "final_tax_payable": final_tax_payable,
        "effective_tax_rate": effective_tax_rate,
        "steps": steps,
    }


def compare_regimes(
    income: Dict[str, Any],
    deductions: Dict[str, Any],
    financial_year: str = "2025-26",
    age_group: str = "below_60",
    employment_type: str = "private",
) -> Dict[str, Any]:
    """Calculate and compare Old vs New Tax Regime side-by-side."""
    old_res = calculate_regime_tax(
        income, deductions, "old", financial_year, age_group, employment_type
    )
    new_res = calculate_regime_tax(
        income, deductions, "new", financial_year, age_group, employment_type
    )

    old_tax = old_res["final_tax_payable"]
    new_tax = new_res["final_tax_payable"]
    tax_difference = round(abs(old_tax - new_tax), 2)

    if new_tax < old_tax:
        recommended = "new"
        recommended_name = "New Tax Regime"
        reason = (
            f"The New Tax Regime results in {format_inr(tax_difference)} lower tax payable "
            f"for FY {financial_year} based on your entered income and eligible deductions."
        )
    elif old_tax < new_tax:
        recommended = "old"
        recommended_name = "Old Tax Regime"
        reason = (
            f"The Old Tax Regime results in {format_inr(tax_difference)} lower tax payable "
            f"for FY {financial_year} because your eligible deductions outweigh the lower slab rates of the New Regime."
        )
    else:
        recommended = "new"
        recommended_name = "Equal Tax (Default: New Tax Regime)"
        reason = (
            f"Both regimes produce the same tax payable ({format_inr(new_tax)}) for FY {financial_year}. "
            "The New Tax Regime is the default option and requires fewer deduction proofs."
        )

    # Compute break-even extra deductions needed under Old Regime if New is currently better
    breakeven_note = ""
    if new_tax < old_tax and old_res["taxable_income"] > 500_000:
        marginal_rate = 0.30 if old_res["taxable_income"] > 1_000_000 else 0.20
        approx_extra = round_nearest_10(tax_difference / (marginal_rate * 1.04))
        breakeven_note = (
            f"Under the Old Regime, you would need approximately {format_inr(approx_extra)} "
            f"in additional eligible deductions (estimate at {int(marginal_rate * 100)}% slab + 4% cess) "
            "just to match the New Regime tax liability."
        )

    return {
        "financial_year": financial_year,
        "assessment_year": old_res["assessment_year"],
        "old": old_res,
        "new": new_res,
        "tax_difference": tax_difference,
        "recommended_regime": recommended,
        "recommended_name": recommended_name,
        "potential_savings": tax_difference,
        "reason": reason,
        "breakeven_note": breakeven_note,
    }


def generate_rule_based_recommendations(
    comparison: Dict[str, Any],
    income: Dict[str, Any],
    deductions: Dict[str, Any],
    age_group: str = "below_60",
) -> List[Dict[str, Any]]:
    """Produce verified, conservative, personalised tax-planning recommendations."""
    fy = comparison["financial_year"]
    old_res = comparison["old"]
    new_res = comparison["new"]
    income_norm = normalize_income(income)
    rules = get_rules(fy)
    is_senior = age_group in {"senior_60_80", "super_senior_80_plus"}
    recs: List[Dict[str, Any]] = []

    # 1. Regime Recommendation
    recs.append(
        {
            "category": "Regime Selection",
            "title": f"Recommended: {comparison['recommended_name']}",
            "summary": comparison["reason"],
            "eligibility": (
                "Individuals with business/professional income have restrictions on switching back and forth "
                "between Old and New Regimes. Salaried individuals without business income can choose annually."
            ),
            "potential_impact": comparison["potential_savings"],
        }
    )

    # 2. Section 87A Zero-Tax / Marginal Relief Awareness
    if income_norm["gross_total_income"] > 0 and new_res["normal_taxable_income"] <= 1_200_000:
        recs.append(
            {
                "category": "Rebate u/s 87A",
                "title": "Eligible for Section 87A Rebate (New Regime)",
                "summary": (
                    f"Under the New Tax Regime for FY {fy}, your normal taxable income "
                    f"({format_inr(new_res['normal_taxable_income'])}) is within ₹12,00,000, so your slab tax "
                    "is fully offset by the Section 87A rebate (up to ₹60,000)."
                ),
                "eligibility": (
                    "Available to resident individuals only. Rebate does not apply against special-rate "
                    "capital gains tax (such as equity STCG u/s 111A or LTCG u/s 112A)."
                ),
                "potential_impact": new_res["rebate_87a"],
            }
        )
    elif 1_200_000 < new_res["normal_taxable_income"] <= 1_275_000:
        recs.append(
            {
                "category": "Marginal Relief",
                "title": "New Regime Marginal Relief Applies",
                "summary": (
                    f"Your taxable income ({format_inr(new_res['normal_taxable_income'])}) is just above ₹12,00,000. "
                    "Marginal relief caps your slab tax at the amount exceeding ₹12,00,000 before cess."
                ),
                "eligibility": "Applicable to resident individuals under the New Tax Regime for FY " + fy + ".",
                "potential_impact": new_res["rebate_marginal_relief"],
            }
        )

    # 3. Employer NPS u/s 80CCD(2) (available in BOTH regimes!)
    nps2_claimed = old_res["deduction_map"].get("section_80ccd2", 0.0)
    if income_norm["gross_salary_total"] > 0 and nps2_claimed <= 0:
        recs.append(
            {
                "category": "New & Old Regime Deduction",
                "title": "Review Employer NPS u/s 80CCD(2)",
                "summary": (
                    "If your employer offers a corporate NPS contribution option, Section 80CCD(2) is one of "
                    "the few deductions allowed under BOTH the New and Old Tax Regimes."
                ),
                "eligibility": (
                    "New Regime: up to 14% of Basic+DA (private & govt sectors). "
                    "Old Regime: up to 10% (private) or 14% (govt). Check with HR and evaluate liquidity/lock-in before opting."
                ),
                "potential_impact": 0.0,
            }
        )

    # 4. Old Regime unused deduction headroom
    c_used = old_res["deduction_map"].get("section_80c", 0.0)
    if c_used < 150_000 and income_norm["gross_total_income"] > 500_000:
        gap = 150_000 - c_used
        recs.append(
            {
                "category": "Old Regime Evaluation",
                "title": f"Section 80C Unused Limit: {format_inr(gap)}",
                "summary": (
                    f"You have claimed {format_inr(c_used)} of the ₹1,50,000 Section 80C ceiling. "
                    "If you already have eligible outgoings (EPF, children's tuition fees, home loan principal, PPF, etc.), "
                    "evaluate whether including them changes the Old vs New Regime comparison."
                ),
                "eligibility": (
                    "Available under the Old Tax Regime only. Do not lock funds purely for tax savings without "
                    "reviewing your liquidity, risk profile, and overall regime comparison."
                ),
                "potential_impact": 0.0,
            }
        )

    d_used = old_res["deduction_map"].get("section_80d", 0.0)
    self_d_cap = 50_000 if is_senior else 25_000
    if d_used < self_d_cap and income_norm["gross_total_income"] > 500_000:
        recs.append(
            {
                "category": "Old Regime Evaluation",
                "title": "Health Insurance Deduction u/s 80D",
                "summary": (
                    f"Under the Old Regime, eligible health insurance premiums and preventive check-ups "
                    f"can be claimed up to {format_inr(self_d_cap)} for self/family"
                    " (plus ₹25,000/₹50,000 for parents depending on their age)."
                ),
                "eligibility": "Non-cash payment mode required for insurance premiums. Old Tax Regime only.",
                "potential_impact": 0.0,
            }
        )

    # 5. Interest Income u/s 80TTA / 80TTB
    tt_used = old_res["deduction_map"].get("section_80tta_80ttb", 0.0)
    tt_cap = 50_000 if is_senior else 10_000
    tt_sec = "80TTB" if is_senior else "80TTA"
    if income_norm["interest_income"] > 0 and tt_used == 0:
        recs.append(
            {
                "category": "Interest Deduction",
                "title": f"Check Eligibility for Section {tt_sec}",
                "summary": (
                    f"You reported {format_inr(income_norm['interest_income'])} in interest income. "
                    f"Under the Old Tax Regime, eligible interest up to {format_inr(tt_cap)} may qualify u/s {tt_sec}."
                ),
                "eligibility": (
                    "80TTA covers savings account interest (below 60 yrs); 80TTB covers savings & FD interest (60+ yrs). "
                    "Old Tax Regime only."
                ),
                "potential_impact": 0.0,
            }
        )

    # 6. FY 2026-27 HRA expanded metros note
    if fy == "2026-27" and old_res["deduction_map"].get("hra_exemption", 0.0) > 0:
        recs.append(
            {
                "category": "FY 2026-27 Rule Update",
                "title": "Expanded 50% Metro HRA List",
                "summary": (
                    f"For FY 2026-27, the 50% metro HRA cap includes: {', '.join(rules['hra_metro_cities'])}."
                ),
                "eligibility": "Applicable only under the Old Tax Regime when paying rent for residential accommodation.",
                "potential_impact": 0.0,
            }
        )

    if comparison.get("breakeven_note"):
        recs.append(
            {
                "category": "Break-even Analysis",
                "title": "Deduction Break-even for Old Regime",
                "summary": comparison["breakeven_note"],
                "eligibility": "Approximate estimate assuming current slab bracket; exact tax depends on rebate and surcharge thresholds.",
                "potential_impact": 0.0,
            }
        )

    return recs
