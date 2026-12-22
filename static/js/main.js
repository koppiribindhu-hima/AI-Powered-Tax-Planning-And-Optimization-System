/**
 * Shared frontend helpers for Tax Saving Assistant
 */

function formatINR(value) {
    const num = Number(value) || 0;
    const sign = num < 0 ? "-" : "";
    const abs = Math.round(Math.abs(num));
    return sign + "₹" + abs.toLocaleString("en-IN");
}

function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
}

/**
 * Live Income Total calculator on /income page
 */
function initIncomeLiveTotal() {
    const form = document.getElementById("incomeForm");
    if (!form) return;

    const totalEl = document.getElementById("liveTotalIncome");
    const salaryEl = document.getElementById("liveSalaryTotal");
    const fields = form.querySelectorAll("[data-income-field]");

    function recalc() {
        let total = 0;
        let salarySum = 0;
        fields.forEach((input) => {
            const val = parseFloat(input.value) || 0;
            const key = input.dataset.incomeField;
            if (key === "annual_salary" || key === "annual_bonus") {
                salarySum += Math.max(0, val);
                total += Math.max(0, val);
            } else if (key === "house_property_income") {
                total += val;
            } else {
                total += Math.max(0, val);
            }
        });
        total = Math.max(0, total);
        if (totalEl) totalEl.textContent = formatINR(total);
        if (salaryEl) salaryEl.textContent = formatINR(salarySum);
    }

    fields.forEach((input) => input.addEventListener("input", recalc));
    recalc();
}

/**
 * Interactive HRA calculator on /deductions page
 */
function initHraCalculator() {
    const btn = document.getElementById("calcHraBtn");
    if (!btn) return;

    btn.addEventListener("click", async () => {
        const basic = document.getElementById("basic_salary")?.value || 0;
        const hra = document.getElementById("hra_received")?.value || 0;
        const rent = document.getElementById("rent_paid")?.value || 0;
        const city = document.getElementById("hra_city")?.value || "";
        const resultEl = document.getElementById("hraCalcResult");
        const targetEl = document.getElementById("hra_exemption");

        btn.disabled = true;
        try {
            const res = await fetch("/api/hra-calculate", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRF-Token": getCsrfToken(),
                },
                body: JSON.stringify({
                    basic_salary: basic,
                    hra_received: hra,
                    rent_paid: rent,
                    city: city,
                }),
            });
            const data = await res.json();
            if (res.ok && targetEl) {
                targetEl.value = data.exempt_hra;
                if (resultEl) {
                    const tier = data.is_metro ? `Metro (${data.city_rate_pct}%)` : `Non-Metro (${data.city_rate_pct}%)`;
                    resultEl.innerHTML =
                        `<div class="alert alert-info py-2 px-3 small mb-0 mt-2">` +
                        `<strong>Eligible HRA: ${formatINR(data.exempt_hra)}</strong> (${tier}) — ` +
                        `min of Actual HRA (${formatINR(data.actual_hra)}), ` +
                        `Rent − 10% Basic (${formatINR(data.rent_minus_10_pct)}), ` +
                        `${data.city_rate_pct}% Basic (${formatINR(data.city_pct_basic)}).` +
                        `</div>`;
                }
            }
        } catch (_err) {
            if (resultEl) {
                resultEl.innerHTML = `<div class="text-danger small mt-2">Could not calculate HRA right now.</div>`;
            }
        } finally {
            btn.disabled = false;
        }
    });
}

document.addEventListener("DOMContentLoaded", () => {
    initIncomeLiveTotal();
    initHraCalculator();
});
