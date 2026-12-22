"""Flask web application for Tax Saving Assistant."""

import functools
import math
import re
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict

from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

import database as db
from ai_assistant import (
    ask_tax_assistant,
    generate_ai_summary_recommendation,
    is_gemini_configured,
)
from config import Config
from pdf_generator import generate_tax_report_pdf
from tax_engine import (
    calculate_hra_exemption,
    compare_regimes,
    generate_rule_based_recommendations,
    normalize_income,
)
from tax_rules import format_inr, get_rules


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    Config.ensure_directories()
    db.init_db()

    # Register Jinja helpers
    app.jinja_env.filters["inr"] = format_inr

    # ---------- Security & Request Context ----------

    def _get_csrf_token() -> str:
        token = session.get("_csrf_token")
        if not token:
            token = secrets.token_hex(24)
            session["_csrf_token"] = token
        return token

    def _validate_csrf() -> bool:
        expected = session.get("_csrf_token")
        if not expected:
            return False
        provided = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
        return bool(provided and secrets.compare_digest(expected, provided))

    @app.context_processor
    def inject_globals() -> Dict[str, Any]:
        fy = session.get("financial_year", Config.DEFAULT_FINANCIAL_YEAR)
        if fy not in Config.SUPPORTED_FINANCIAL_YEARS:
            fy = Config.DEFAULT_FINANCIAL_YEAR
        return {
            "app_name": Config.APP_NAME,
            "current_user": getattr(g, "user", None),
            "active_fy": fy,
            "supported_fys": Config.SUPPORTED_FINANCIAL_YEARS,
            "csrf_token": _get_csrf_token,
            "gemini_enabled": is_gemini_configured(),
        }

    @app.before_request
    def load_current_user() -> None:
        user_id = session.get("user_id")
        g.user = db.get_user_by_id(user_id) if user_id else None
        if g.user and "financial_year" not in session:
            session["financial_year"] = g.user.get("preferred_fy", Config.DEFAULT_FINANCIAL_YEAR)

        # Enforce CSRF on state-changing browser requests (skip static)
        if request.method in ("POST", "PUT", "DELETE") and request.endpoint != "static":
            if not _validate_csrf():
                if request.is_json:
                    return jsonify({"error": "Invalid or missing CSRF token. Please refresh the page."}), 400
                flash("Security token expired. Please try again.", "warning")
                return redirect(request.referrer or url_for("index"))

    @app.after_request
    def apply_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    def login_required(view: Callable) -> Callable:
        @functools.wraps(view)
        def wrapped(*args, **kwargs):
            if not g.user:
                if request.is_json:
                    return jsonify({"error": "Authentication required."}), 401
                flash("Please log in to access this page.", "info")
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)

        return wrapped

    def _active_fy() -> str:
        fy = session.get("financial_year", Config.DEFAULT_FINANCIAL_YEAR)
        return fy if fy in Config.SUPPORTED_FINANCIAL_YEARS else Config.DEFAULT_FINANCIAL_YEAR

    def _parse_float(value: Any, allow_negative: bool = False) -> float:
        try:
            num = float(str(value or "0").replace(",", "").strip())
            if not math.isfinite(num):
                return 0.0
            if not allow_negative and num < 0:
                return 0.0
            return round(num, 2)
        except (TypeError, ValueError):
            return 0.0

    def _get_user_context(user: Dict[str, Any], fy: str) -> Dict[str, Any]:
        income = db.get_income(user["id"], fy)
        deductions = db.get_deductions(user["id"], fy)
        comparison = compare_regimes(
            income,
            deductions,
            financial_year=fy,
            age_group=user.get("age_group", "below_60"),
            employment_type=user.get("employment_type", "private"),
        )
        recommendations = generate_rule_based_recommendations(
            comparison, income, deductions, age_group=user.get("age_group", "below_60")
        )
        return {
            "income": income,
            "deductions": deductions,
            "comparison": comparison,
            "recommendations": recommendations,
            "rules": get_rules(fy),
        }

    # ---------- Public & Auth Routes ----------

    @app.route("/")
    def index():
        rules_2526 = get_rules("2025-26")
        rules_2627 = get_rules("2026-27")
        return render_template("index.html", rules_2526=rules_2526, rules_2627=rules_2627)

    @app.route("/set-fy", methods=["POST"])
    def set_fy():
        fy = request.form.get("financial_year", "").strip()
        if fy in Config.SUPPORTED_FINANCIAL_YEARS:
            session["financial_year"] = fy
            flash(f"Active financial year switched to FY {fy}.", "success")
        return redirect(request.referrer or url_for("dashboard" if g.user else "index"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if g.user:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            full_name = request.form.get("full_name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")
            age_group = request.form.get("age_group", "below_60")
            employment_type = request.form.get("employment_type", "private")
            city = request.form.get("city", "Bengaluru").strip() or "Bengaluru"
            preferred_fy = request.form.get("preferred_fy", Config.DEFAULT_FINANCIAL_YEAR)

            if len(full_name) < 2:
                flash("Please enter your full name (at least 2 characters).", "danger")
                return render_template("register.html")
            if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                flash("Please enter a valid email address.", "danger")
                return render_template("register.html")
            if len(password) < 8:
                flash("Password must be at least 8 characters long.", "danger")
                return render_template("register.html")
            if password != confirm_password:
                flash("Passwords do not match.", "danger")
                return render_template("register.html")
            if age_group not in ("below_60", "senior_60_80", "super_senior_80_plus"):
                age_group = "below_60"
            if employment_type not in ("private", "govt", "self_employed"):
                employment_type = "private"
            if preferred_fy not in Config.SUPPORTED_FINANCIAL_YEARS:
                preferred_fy = Config.DEFAULT_FINANCIAL_YEAR

            if db.get_user_by_email(email):
                flash("An account with this email already exists. Please log in.", "warning")
                return redirect(url_for("login"))

            password_hash = generate_password_hash(password)
            user_id = db.create_user(
                full_name=full_name,
                email=email,
                password_hash=password_hash,
                age_group=age_group,
                employment_type=employment_type,
                city=city,
                preferred_fy=preferred_fy,
            )
            session.clear()
            session["user_id"] = user_id
            session["financial_year"] = preferred_fy
            session["_csrf_token"] = secrets.token_hex(24)
            flash("Account created successfully! Start by entering your income details.", "success")
            return redirect(url_for("dashboard"))

        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            user = db.get_user_by_email(email)
            if not user or not check_password_hash(user["password_hash"], password):
                flash("Invalid email or password.", "danger")
                return render_template("login.html")

            session.clear()
            session["user_id"] = user["id"]
            session["financial_year"] = user.get("preferred_fy", Config.DEFAULT_FINANCIAL_YEAR)
            session["_csrf_token"] = secrets.token_hex(24)
            flash(f"Welcome back, {user['full_name']}!", "success")

            next_url = request.args.get("next", "")
            if next_url and next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)
            return redirect(url_for("dashboard"))

        return render_template("login.html")

    @app.route("/logout", methods=["GET", "POST"])
    def logout():
        session.clear()
        flash("You have been logged out securely.", "info")
        return redirect(url_for("index"))

    # ---------- Module 8: Dashboard ----------

    @app.route("/dashboard")
    @login_required
    def dashboard():
        fy = _active_fy()
        ctx = _get_user_context(g.user, fy)
        history = db.get_calculation_history(g.user["id"], limit=5)
        reports_count = len(db.get_user_reports(g.user["id"]))
        return render_template(
            "dashboard.html",
            income=ctx["income"],
            deductions=ctx["deductions"],
            comparison=ctx["comparison"],
            recommendations=ctx["recommendations"][:3],
            rules=ctx["rules"],
            history=history,
            reports_count=reports_count,
        )

    # ---------- Module 2: Income Details ----------

    @app.route("/income", methods=["GET", "POST"])
    @login_required
    def income():
        fy = _active_fy()
        if request.method == "POST":
            data = {
                "annual_salary": _parse_float(request.form.get("annual_salary")),
                "house_property_income": _parse_float(request.form.get("house_property_income"), allow_negative=True),
                "business_income": _parse_float(request.form.get("business_income")),
                "capital_gains": _parse_float(request.form.get("capital_gains")),
                "capital_gains_type": request.form.get("capital_gains_type", "slab"),
                "other_sources_income": _parse_float(request.form.get("other_sources_income")),
                "annual_bonus": _parse_float(request.form.get("annual_bonus")),
                "interest_income": _parse_float(request.form.get("interest_income")),
            }
            norm = normalize_income(data)
            db.upsert_income(g.user["id"], fy, norm, norm["gross_total_income"])

            # Persist updated calculation snapshot
            ctx = _get_user_context(g.user, fy)
            db.save_calculation_snapshot(g.user["id"], ctx["comparison"])

            flash(
                f"Income details saved for FY {fy}. Gross Total Income: {format_inr(norm['gross_total_income'])}.",
                "success",
            )
            action = request.form.get("after_save", "stay")
            if action == "deductions":
                return redirect(url_for("deductions"))
            return redirect(url_for("income"))

        inc = db.get_income(g.user["id"], fy)
        return render_template("income.html", income=inc, rules=get_rules(fy))

    # ---------- Module 3: Deductions ----------

    @app.route("/deductions", methods=["GET", "POST"])
    @login_required
    def deductions():
        fy = _active_fy()
        rules = get_rules(fy)
        if request.method == "POST":
            data = {
                "section_80c": _parse_float(request.form.get("section_80c")),
                "section_80d": _parse_float(request.form.get("section_80d")),
                "parents_senior": 1 if request.form.get("parents_senior") == "on" else 0,
                "section_80g": _parse_float(request.form.get("section_80g")),
                "section_80e": _parse_float(request.form.get("section_80e")),
                "section_80tta_80ttb": _parse_float(request.form.get("section_80tta_80ttb")),
                "section_24b": _parse_float(request.form.get("section_24b")),
                "hra_exemption": _parse_float(request.form.get("hra_exemption")),
                "section_80ccd1b": _parse_float(request.form.get("section_80ccd1b")),
                "section_80ccd2": _parse_float(request.form.get("section_80ccd2")),
                "basic_salary": _parse_float(request.form.get("basic_salary")),
                "hra_received": _parse_float(request.form.get("hra_received")),
                "rent_paid": _parse_float(request.form.get("rent_paid")),
                "other_deductions": _parse_float(request.form.get("other_deductions")),
            }
            db.upsert_deductions(g.user["id"], fy, data)

            ctx = _get_user_context(g.user, fy)
            db.save_calculation_snapshot(g.user["id"], ctx["comparison"])

            flash(
                f"Deductions updated for FY {fy}. Eligible Old Regime deductions: "
                f"{format_inr(ctx['comparison']['old']['total_deductions'])} | "
                f"New Regime: {format_inr(ctx['comparison']['new']['total_deductions'])}.",
                "success",
            )
            action = request.form.get("after_save", "stay")
            if action == "calculator":
                return redirect(url_for("calculator"))
            return redirect(url_for("deductions"))

        ctx = _get_user_context(g.user, fy)
        return render_template(
            "deductions.html",
            deductions=ctx["deductions"],
            income=ctx["income"],
            comparison=ctx["comparison"],
            rules=rules,
            user=g.user,
        )

    # ---------- Module 4: Income Tax Calculator ----------

    @app.route("/calculator", methods=["GET", "POST"])
    @login_required
    def calculator():
        fy = _active_fy()
        ctx = _get_user_context(g.user, fy)
        if request.method == "POST":
            db.save_calculation_snapshot(g.user["id"], ctx["comparison"])
            flash(f"Tax calculation for FY {fy} saved to your history.", "success")
        return render_template(
            "calculator.html",
            income=ctx["income"],
            deductions=ctx["deductions"],
            comparison=ctx["comparison"],
            rules=ctx["rules"],
        )

    # ---------- Module 5: Old vs New Regime Comparison ----------

    @app.route("/comparison")
    @login_required
    def comparison():
        fy = _active_fy()
        ctx = _get_user_context(g.user, fy)
        return render_template(
            "comparison.html",
            income=ctx["income"],
            deductions=ctx["deductions"],
            comparison=ctx["comparison"],
            recommendations=ctx["recommendations"],
            rules=ctx["rules"],
        )

    # ---------- Module 6 & 7: AI Tax Assistant & Recommendations ----------

    @app.route("/assistant")
    @login_required
    def assistant():
        fy = _active_fy()
        ctx = _get_user_context(g.user, fy)
        saved_recs = db.get_latest_recommendations(g.user["id"], fy, limit=3)
        chat_history = session.get(f"chat_history_{fy}", [])
        return render_template(
            "assistant.html",
            comparison=ctx["comparison"],
            recommendations=ctx["recommendations"],
            saved_recs=saved_recs,
            chat_history=chat_history,
            rules=ctx["rules"],
        )

    @app.route("/api/chat", methods=["POST"])
    @login_required
    def api_chat():
        payload = request.get_json(silent=True) or {}
        question = str(payload.get("message", "")).strip()
        if not question:
            return jsonify({"error": "Please enter a question."}), 400
        if len(question) > 1000:
            return jsonify({"error": "Question is too long (maximum 1000 characters)."}), 400

        fy = _active_fy()
        ctx = _get_user_context(g.user, fy)
        hist_key = f"chat_history_{fy}"
        history = session.get(hist_key, [])

        reply, source = ask_tax_assistant(
            question=question,
            financial_year=fy,
            comparison=ctx["comparison"],
            age_group=g.user.get("age_group", "below_60"),
            chat_history=history,
        )

        history.append({"role": "user", "text": question})
        history.append({"role": "assistant", "text": reply, "source": source})
        session[hist_key] = history[-16:]

        return jsonify({"reply": reply, "source": source, "financial_year": fy})

    @app.route("/api/chat/clear", methods=["POST"])
    @login_required
    def api_chat_clear():
        fy = _active_fy()
        session.pop(f"chat_history_{fy}", None)
        return jsonify({"status": "cleared"})

    @app.route("/api/recommendations/refresh", methods=["POST"])
    @login_required
    def api_refresh_recommendations():
        fy = _active_fy()
        ctx = _get_user_context(g.user, fy)
        summary_text, source = generate_ai_summary_recommendation(
            financial_year=fy,
            comparison=ctx["comparison"],
            rule_recs=ctx["recommendations"],
            age_group=g.user.get("age_group", "below_60"),
        )
        db.save_recommendation(
            g.user["id"], fy, source, summary_text, ctx["recommendations"]
        )
        return jsonify(
            {
                "summary": summary_text,
                "source": source,
                "recommendations": ctx["recommendations"],
            }
        )

    # ---------- Module 9: Tax Reports (PDF) ----------

    @app.route("/reports")
    @login_required
    def reports():
        fy = _active_fy()
        ctx = _get_user_context(g.user, fy)
        report_list = db.get_user_reports(g.user["id"])
        return render_template(
            "reports.html",
            reports=report_list,
            comparison=ctx["comparison"],
            income=ctx["income"],
        )

    @app.route("/reports/generate", methods=["POST"])
    @login_required
    def generate_report():
        fy = _active_fy()
        ctx = _get_user_context(g.user, fy)
        db.save_calculation_snapshot(g.user["id"], ctx["comparison"])

        ai_summary, source = generate_ai_summary_recommendation(
            financial_year=fy,
            comparison=ctx["comparison"],
            rule_recs=ctx["recommendations"],
            age_group=g.user.get("age_group", "below_60"),
        )
        db.save_recommendation(
            g.user["id"], fy, source, ai_summary, ctx["recommendations"]
        )

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_name = f"tax_report_FY{fy}_{g.user['id']}_{timestamp}.pdf"
        out_path = Config.REPORTS_DIR / file_name

        generate_tax_report_pdf(
            output_path=out_path,
            user=g.user,
            income=ctx["income"],
            deductions=ctx["deductions"],
            comparison=ctx["comparison"],
            recommendations=ctx["recommendations"],
            ai_summary=ai_summary,
        )

        report_id = db.save_report_record(
            user_id=g.user["id"],
            financial_year=fy,
            file_name=file_name,
            recommended_regime=ctx["comparison"]["recommended_regime"],
            old_tax_payable=ctx["comparison"]["old"]["final_tax_payable"],
            new_tax_payable=ctx["comparison"]["new"]["final_tax_payable"],
            potential_savings=ctx["comparison"]["potential_savings"],
        )
        flash("Your PDF tax planning report has been generated.", "success")
        if request.form.get("download_now") == "1":
            return redirect(url_for("download_report", report_id=report_id))
        return redirect(url_for("reports"))

    @app.route("/reports/download/<int:report_id>")
    @login_required
    def download_report(report_id: int):
        record = db.get_report_by_id(report_id, g.user["id"])
        if not record:
            abort(404)
        # Prevent path traversal by using basename only
        safe_name = Path(record["file_name"]).name
        file_path = (Config.REPORTS_DIR / safe_name).resolve()
        if not file_path.exists() or file_path.parent != Config.REPORTS_DIR.resolve():
            flash("Report file not found. Please regenerate it.", "warning")
            return redirect(url_for("reports"))
        return send_file(
            file_path,
            as_attachment=True,
            download_name=safe_name,
            mimetype="application/pdf",
        )

    # ---------- Profile & History ----------

    @app.route("/profile", methods=["GET", "POST"])
    @login_required
    def profile():
        if request.method == "POST":
            full_name = request.form.get("full_name", "").strip()
            age_group = request.form.get("age_group", "below_60")
            employment_type = request.form.get("employment_type", "private")
            city = request.form.get("city", "Bengaluru").strip() or "Bengaluru"
            preferred_fy = request.form.get("preferred_fy", Config.DEFAULT_FINANCIAL_YEAR)

            if len(full_name) < 2:
                flash("Full name must be at least 2 characters.", "danger")
                return redirect(url_for("profile"))
            if age_group not in ("below_60", "senior_60_80", "super_senior_80_plus"):
                age_group = "below_60"
            if employment_type not in ("private", "govt", "self_employed"):
                employment_type = "private"
            if preferred_fy not in Config.SUPPORTED_FINANCIAL_YEARS:
                preferred_fy = Config.DEFAULT_FINANCIAL_YEAR

            db.update_user_profile(g.user["id"], full_name, age_group, employment_type, city, preferred_fy)
            session["financial_year"] = preferred_fy
            flash("Profile updated successfully.", "success")
            return redirect(url_for("profile"))

        history = db.get_calculation_history(g.user["id"], limit=15)
        return render_template("profile.html", user=g.user, history=history)

    # ---------- REST APIs for Charts, HRA & Live Calculation ----------

    @app.route("/api/dashboard-data")
    @login_required
    def api_dashboard_data():
        fy = _active_fy()
        ctx = _get_user_context(g.user, fy)
        inc = ctx["income"]
        cmp_data = ctx["comparison"]

        income_breakdown = {
            "labels": [
                "Annual Salary",
                "Annual Bonus",
                "House Property",
                "Business Income",
                "Capital Gains",
                "Other Sources",
                "Interest Income",
            ],
            "values": [
                max(0, inc["annual_salary"]),
                max(0, inc["annual_bonus"]),
                max(0, inc["house_property_income"]),
                max(0, inc["business_income"]),
                max(0, inc["capital_gains"]),
                max(0, inc["other_sources_income"]),
                max(0, inc["interest_income"]),
            ],
        }

        deduction_items = [
            d for d in cmp_data["old"]["deduction_details"] if d["eligible"] > 0
        ]
        deduction_breakdown = {
            "labels": [d["label"].replace(" (Salary / Pension)", "") for d in deduction_items],
            "values": [d["eligible"] for d in deduction_items],
        }

        return jsonify(
            {
                "financial_year": fy,
                "income_breakdown": income_breakdown,
                "regime_comparison": {
                    "labels": ["Taxable Income", "Deductions", "Final Tax Payable"],
                    "old": [
                        cmp_data["old"]["taxable_income"],
                        cmp_data["old"]["total_deductions"],
                        cmp_data["old"]["final_tax_payable"],
                    ],
                    "new": [
                        cmp_data["new"]["taxable_income"],
                        cmp_data["new"]["total_deductions"],
                        cmp_data["new"]["final_tax_payable"],
                    ],
                },
                "deduction_breakdown": deduction_breakdown,
                "tax_saving_analysis": {
                    "old_tax": cmp_data["old"]["final_tax_payable"],
                    "new_tax": cmp_data["new"]["final_tax_payable"],
                    "potential_savings": cmp_data["potential_savings"],
                    "recommended": cmp_data["recommended_regime"],
                    "effective_rate_old": cmp_data["old"]["effective_tax_rate"],
                    "effective_rate_new": cmp_data["new"]["effective_tax_rate"],
                },
            }
        )

    @app.route("/api/hra-calculate", methods=["POST"])
    @login_required
    def api_hra_calculate():
        payload = request.get_json(silent=True) or {}
        fy = _active_fy()
        res = calculate_hra_exemption(
            basic_salary=_parse_float(payload.get("basic_salary")),
            hra_received=_parse_float(payload.get("hra_received")),
            rent_paid=_parse_float(payload.get("rent_paid")),
            city=str(payload.get("city", g.user.get("city", ""))),
            financial_year=fy,
        )
        return jsonify(res)

    @app.route("/api/calculate", methods=["POST"])
    @login_required
    def api_calculate():
        """JSON REST endpoint for programmatic tax comparison."""
        payload = request.get_json(silent=True) or {}
        fy = str(payload.get("financial_year", _active_fy()))
        if fy not in Config.SUPPORTED_FINANCIAL_YEARS:
            return jsonify({"error": f"Unsupported financial year: {fy}"}), 400
        inc = payload.get("income") or db.get_income(g.user["id"], fy)
        ded = payload.get("deductions") or db.get_deductions(g.user["id"], fy)
        age = str(payload.get("age_group", g.user.get("age_group", "below_60")))
        emp = str(payload.get("employment_type", g.user.get("employment_type", "private")))
        res = compare_regimes(inc, ded, fy, age, emp)
        return jsonify(res)

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("base.html", error_message="The page you requested was not found."), 404

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=Config.DEBUG, host="127.0.0.1", port=5000)
