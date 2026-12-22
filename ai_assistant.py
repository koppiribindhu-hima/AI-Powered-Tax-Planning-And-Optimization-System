"""Google Gemini AI Tax-Saving Assistant with verified rule grounding.

Privacy note:
- Never sends personal identifiers (name, email, user ID, password) to the LLM.
- Only sends anonymized numeric summary values and verified tax rules for the selected FY.
- Falls back cleanly to a deterministic, rule-based explainer if GEMINI_API_KEY is unset
  or the API is unreachable.
"""

from typing import Any, Dict, List, Optional, Tuple
from config import Config
from tax_rules import format_inr, get_rules, summarize_rules_for_prompt

try:
    from google import genai
    from google.genai import types as genai_types
    HAS_GENAI = True
except ImportError:
    genai = None
    genai_types = None
    HAS_GENAI = False


SYSTEM_INSTRUCTION = """You are "Tax Saving Assistant", a helpful, accurate, and conservative Indian Income Tax Planning AI assistant.

STRICT RULES:
1. Rely ONLY on the VERIFIED INDIAN INCOME TAX RULES provided in the context for the selected financial year.
2. NEVER invent tax rules, slab rates, deduction limits, section numbers, or guaranteed tax benefits.
3. Do NOT recommend specific investments, stocks, mutual funds, insurance policies, or products as guaranteed tax-saving solutions. Explain eligible tax provisions objectively and note eligibility conditions.
4. Keep explanations simple, structured, and easy to understand for Indian taxpayers. Use ₹ (INR) with Indian numbering (e.g., ₹12,75,000).
5. When asked about the user's tax calculation, explain it step by step using the anonymized calculation summary provided.
6. Include a brief reminder that this is informational tax planning assistance and not formal tax or legal advice when giving personalized strategies.
"""


def _build_anonymized_context(
    financial_year: str,
    comparison: Optional[Dict[str, Any]] = None,
    age_group: str = "below_60",
) -> str:
    rules_text = summarize_rules_for_prompt(financial_year)
    parts = [rules_text, ""]

    age_label = {
        "below_60": "Below 60 years",
        "senior_60_80": "Senior Citizen (60–79 years)",
        "super_senior_80_plus": "Super Senior Citizen (80+ years)",
    }.get(age_group, "Below 60 years")

    if comparison:
        old_r = comparison["old"]
        new_r = comparison["new"]
        parts.extend(
            [
                "ANONYMIZED TAXPAYER CALCULATION SUMMARY (no personal identifiers included):",
                f"- Financial Year: FY {financial_year} (AY {comparison['assessment_year']})",
                f"- Age Category: {age_label}",
                f"- Gross Total Income: {format_inr(old_r['gross_total_income'])}",
                f"- Old Regime Eligible Deductions: {format_inr(old_r['total_deductions'])}",
                f"- Old Regime Taxable Income: {format_inr(old_r['taxable_income'])}",
                f"- Old Regime Slab Tax: {format_inr(old_r['slab_tax'])} | 87A Rebate: {format_inr(old_r['rebate_87a'])} | Surcharge: {format_inr(old_r['surcharge'])} | Cess: {format_inr(old_r['cess'])}",
                f"- Old Regime Final Tax Payable: {format_inr(old_r['final_tax_payable'])}",
                f"- New Regime Eligible Deductions: {format_inr(new_r['total_deductions'])}",
                f"- New Regime Taxable Income: {format_inr(new_r['taxable_income'])}",
                f"- New Regime Slab Tax: {format_inr(new_r['slab_tax'])} | 87A Rebate: {format_inr(new_r['rebate_87a'])} | Marginal Relief: {format_inr(new_r['rebate_marginal_relief'])} | Surcharge: {format_inr(new_r['surcharge'])} | Cess: {format_inr(new_r['cess'])}",
                f"- New Regime Final Tax Payable: {format_inr(new_r['final_tax_payable'])}",
                f"- Recommended Regime (lower tax): {comparison['recommended_name']}",
                f"- Tax Difference: {format_inr(comparison['tax_difference'])}",
            ]
        )
    else:
        parts.append(f"No calculation figures entered yet. Age Category: {age_label}.")

    return "\n".join(parts)


def is_gemini_configured() -> bool:
    return bool(HAS_GENAI and Config.GEMINI_API_KEY and Config.GEMINI_API_KEY != "your-gemini-api-key-here")


def _fallback_chat_reply(
    question: str,
    financial_year: str,
    comparison: Optional[Dict[str, Any]] = None,
) -> str:
    """Verified rule-based fallback response when Gemini API key is not configured."""
    q = question.lower()
    rules = get_rules(financial_year)
    ay = rules["assessment_year"]

    if any(k in q for k in ("which regime", "compare", "old vs new", "better", "recommended", "save")):
        if comparison and comparison["old"]["gross_total_income"] > 0:
            o = comparison["old"]
            n = comparison["new"]
            extra = f"\n\n{comparison['breakeven_note']}" if comparison.get("breakeven_note") else ""
            return (
                f"**Old vs New Tax Regime Comparison (FY {financial_year} / AY {ay})**\n\n"
                f"- **Gross Total Income:** {format_inr(o['gross_total_income'])}\n"
                f"- **Old Regime:** Deductions {format_inr(o['total_deductions'])} → Taxable {format_inr(o['taxable_income'])} → **Final Tax {format_inr(o['final_tax_payable'])}**\n"
                f"- **New Regime:** Deductions {format_inr(n['total_deductions'])} → Taxable {format_inr(n['taxable_income'])} → **Final Tax {format_inr(n['final_tax_payable'])}**\n\n"
                f"**Result:** {comparison['reason']}{extra}\n\n"
                "_Note: Calculated from verified tax rules. Connect a `GEMINI_API_KEY` for deeper conversational explanations._"
            )
        return (
            f"For **FY {financial_year}**, the **New Tax Regime** is the default option with lower slab rates, a ₹75,000 standard deduction, "
            "and a Section 87A rebate up to ₹60,000 (making normal taxable income up to ₹12,00,000 tax-free). "
            "The **Old Tax Regime** offers a ₹50,000 standard deduction plus deductions like 80C, 80D, HRA, and 24(b). "
            "Enter your income and deductions first to get a personalised side-by-side comparison."
        )

    if any(k in q for k in ("80c", "80d", "80e", "80g", "80tta", "80ttb", "24b", "24(b)", "hra", "deduction", "80ccd")):
        metros = ", ".join(rules["hra_metro_cities"])
        return (
            f"**Key Deduction Limits — FY {financial_year} (Old Regime unless noted)**\n\n"
            "- **Standard Deduction:** ₹75,000 (New Regime) / ₹50,000 (Old Regime) for salaried/pensioners.\n"
            "- **Section 80C:** Up to ₹1,50,000 (Old Regime only).\n"
            "- **Section 80CCD(1B):** Up to ₹50,000 additional self NPS (Old Regime only).\n"
            "- **Section 80CCD(2):** Employer NPS — up to 14% of Basic+DA under New Regime (private & govt); 10% (private) / 14% (govt) under Old Regime.\n"
            "- **Section 80D:** Up to ₹25,000 self/family (<60) or ₹50,000 (60+), plus ₹25,000/₹50,000 for parents (Old Regime only).\n"
            "- **Section 24(b):** Up to ₹2,00,000 self-occupied home loan interest (Old Regime only).\n"
            "- **Section 80E:** Full education loan interest, no monetary cap, up to 8 years (Old Regime only).\n"
            "- **Section 80G:** Eligible donations per statutory 50%/100% rules; cash above ₹2,000 not eligible.\n"
            "- **Section 80TTA / 80TTB:** ₹10,000 (<60 savings interest) / ₹50,000 (60+ deposit interest) (Old Regime only).\n"
            f"- **HRA Exemption:** Least of actual HRA, rent − 10% Basic, or 50% metro / 40% non-metro. Metro cities for FY {financial_year}: {metros}."
        )

    if any(k in q for k in ("slab", "rate", "rebate", "87a", "cess", "surcharge", "step")):
        return (
            f"**Income Tax Slabs & Rebate — FY {financial_year} (AY {ay})**\n\n"
            "**New Tax Regime (Default):**\n"
            "- Up to ₹4,00,000: Nil | ₹4L–₹8L: 5% | ₹8L–₹12L: 10% | ₹12L–₹16L: 15% | ₹16L–₹20L: 20% | ₹20L–₹24L: 25% | Above ₹24L: 30%\n"
            "- **Rebate u/s 87A:** Up to ₹60,000 if taxable income ≤ ₹12,00,000 (marginal relief applies just above ₹12L).\n"
            "- **Surcharge:** 10% (>₹50L), 15% (>₹1Cr), 25% (>₹2Cr, capped at 25%).\n\n"
            "**Old Tax Regime (Below 60):**\n"
            "- Up to ₹2,50,000: Nil (₹3L for 60–79; ₹5L for 80+) | ₹2.5L–₹5L: 5% | ₹5L–₹10L: 20% | Above ₹10L: 30%\n"
            "- **Rebate u/s 87A:** Up to ₹12,500 if taxable income ≤ ₹5,00,000.\n"
            "- **Surcharge:** 10% (>₹50L), 15% (>₹1Cr), 25% (>₹2Cr), 37% (>₹5Cr).\n\n"
            "**Health & Education Cess:** 4% on (Tax after rebate + Surcharge) under both regimes."
        )

    if any(k in q for k in ("2026-27", "new act", "metro", "change", "difference between fy")):
        return (
            "**FY 2025–26 vs FY 2026–27 Key Verified Points**\n\n"
            "- Core tax slabs, standard deduction (₹75,000 New / ₹50,000 Old), Section 87A rebate, surcharge, and 4% cess remain unchanged.\n"
            "- **Income-tax Act, 2025** takes effect from 1 April 2026 (FY 2026–27).\n"
            "- **HRA Expansion in FY 2026–27:** The 50% metro exemption tier expands to include **Bengaluru, Hyderabad, Pune, and Ahmedabad** alongside Delhi, Mumbai, Kolkata, and Chennai."
        )

    if comparison and comparison["old"]["gross_total_income"] > 0:
        n = comparison["new"]
        o = comparison["old"]
        return (
            f"Based on your **FY {financial_year}** calculation (Gross Income {format_inr(o['gross_total_income'])}), "
            f"the **{comparison['recommended_name']}** currently yields the lower tax: "
            f"**{format_inr(min(o['final_tax_payable'], n['final_tax_payable']))}** "
            f"(saving {format_inr(comparison['tax_difference'])} compared to the other regime).\n\n"
            "You can ask me about:\n"
            "- Step-by-step comparison of Old vs New Regime\n"
            "- Deduction limits (80C, 80D, 80CCD(2), 80E, 80G, 80TTA/TTB, 24(b), HRA)\n"
            "- Tax slabs, Section 87A rebate, surcharge, and cess\n"
            "- Key differences between FY 2025–26 and FY 2026–27\n\n"
            "_Running in verified rule-based mode (set `GEMINI_API_KEY` in `.env` to enable live Google Gemini responses)._"
        )

    return (
        f"I can help explain **FY {financial_year}** Indian income tax rules, slabs, deductions (80C, 80D, HRA, 24(b), 80CCD(2)), "
        "and compare the Old vs New Tax Regimes. Try entering your income and deductions first, then ask a question!\n\n"
        "_Running in verified rule-based mode (set `GEMINI_API_KEY` in `.env` to enable live Google Gemini responses)._"
    )


def ask_tax_assistant(
    question: str,
    financial_year: str,
    comparison: Optional[Dict[str, Any]] = None,
    age_group: str = "below_60",
    chat_history: Optional[List[Dict[str, str]]] = None,
) -> Tuple[str, str]:
    """Answer a user's tax planning question.

    Returns (reply_text, source) where source is 'gemini' or 'rule_engine'.
    """
    question = (question or "").strip()
    if not question:
        return "Please enter a tax-related question so I can assist you.", "rule_engine"

    if not is_gemini_configured():
        return _fallback_chat_reply(question, financial_year, comparison), "rule_engine"

    context = _build_anonymized_context(financial_year, comparison, age_group)
    history_lines = []
    for msg in (chat_history or [])[-6:]:
        role = "User" if msg.get("role") == "user" else "Assistant"
        history_lines.append(f"{role}: {msg.get('text', '')[:500]}")
    history_block = "\n".join(history_lines)

    prompt = (
        f"{context}\n\n"
        + (f"RECENT CONVERSATION:\n{history_block}\n\n" if history_block else "")
        + f"USER QUESTION:\n{question}\n\n"
        "Respond clearly and concisely using only the verified rules above."
    )

    try:
        client = genai.Client(api_key=Config.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=Config.GEMINI_MODEL,
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.25,
                max_output_tokens=900,
            ),
        )
        text = getattr(response, "text", None)
        if text and text.strip():
            return text.strip(), "gemini"
    except Exception:
        # Never expose API keys or raw internal tracebacks to the user
        pass

    fallback = _fallback_chat_reply(question, financial_year, comparison)
    return fallback, "rule_engine"


def generate_ai_summary_recommendation(
    financial_year: str,
    comparison: Dict[str, Any],
    rule_recs: List[Dict[str, Any]],
    age_group: str = "below_60",
) -> Tuple[str, str]:
    """Generate a concise personalised tax-saving summary via Gemini (or verified fallback)."""
    if is_gemini_configured():
        context = _build_anonymized_context(financial_year, comparison, age_group)
        rec_titles = "; ".join(r["title"] for r in rule_recs[:5])
        prompt = (
            f"{context}\n\n"
            f"RULE-ENGINE OBSERVATIONS: {rec_titles}\n\n"
            "Write a concise, personalised 4-6 bullet tax-planning summary explaining:\n"
            "1. Which regime gives the lower tax and by how much.\n"
            "2. Key eligible deductions to review (with conditions).\n"
            "3. Important cautions (do not recommend specific investments as guaranteed tax savers).\n"
            "4. A short reminder to verify proofs before filing."
        )
        try:
            client = genai.Client(api_key=Config.GEMINI_API_KEY)
            response = client.models.generate_content(
                model=Config.GEMINI_MODEL,
                contents=prompt,
                config=genai_types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.2,
                    max_output_tokens=600,
                ),
            )
            text = getattr(response, "text", None)
            if text and text.strip():
                return text.strip(), "gemini"
        except Exception:
            pass

    lines = [
        f"Summary for FY {financial_year} (AY {comparison['assessment_year']}):",
        f"• Recommended Regime: {comparison['recommended_name']} (saves {format_inr(comparison['tax_difference'])}).",
    ]
    for rec in rule_recs[1:4]:
        lines.append(f"• {rec['title']}: {rec['summary']}")
    lines.append(
        "• Reminder: Evaluate eligibility conditions carefully and keep supporting proofs. "
        "This report provides informational planning guidance, not formal tax advice."
    )
    return "\n".join(lines), "rule_engine"
