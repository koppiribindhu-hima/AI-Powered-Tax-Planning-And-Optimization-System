/**
 * Chart.js visualizations for the Tax Saving Assistant Dashboard
 */

const NAVY_PALETTE = [
    "#0B2545",
    "#134074",
    "#1E5694",
    "#2F75B5",
    "#0F766E",
    "#38BDF8",
    "#64748B",
];

function emptyChartNote(canvasId, message) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const parent = canvas.parentElement;
    canvas.style.display = "none";
    const note = document.createElement("div");
    note.className = "d-flex align-items-center justify-content-center h-100 text-muted small text-center px-3";
    note.textContent = message;
    parent.appendChild(note);
}

async function initDashboardCharts() {
    if (!document.getElementById("incomePieChart")) return;

    try {
        const res = await fetch("/api/dashboard-data");
        if (!res.ok) return;
        const data = await res.json();

        // 1. Income Distribution Pie Chart
        const incFiltered = data.income_breakdown.labels
            .map((label, i) => ({ label, value: data.income_breakdown.values[i] }))
            .filter((x) => x.value > 0);

        if (incFiltered.length === 0) {
            emptyChartNote("incomePieChart", "Add your income details to view income distribution.");
        } else {
            new Chart(document.getElementById("incomePieChart"), {
                type: "pie",
                data: {
                    labels: incFiltered.map((x) => x.label),
                    datasets: [
                        {
                            data: incFiltered.map((x) => x.value),
                            backgroundColor: NAVY_PALETTE,
                            borderColor: "#ffffff",
                            borderWidth: 2,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } },
                        tooltip: {
                            callbacks: {
                                label: (ctx) => ` ${ctx.label}: ${formatINR(ctx.raw)}`,
                            },
                        },
                    },
                },
            });
        }

        // 2. Old vs New Tax Regime Bar Chart
        new Chart(document.getElementById("regimeBarChart"), {
            type: "bar",
            data: {
                labels: data.regime_comparison.labels,
                datasets: [
                    {
                        label: "Old Tax Regime",
                        data: data.regime_comparison.old,
                        backgroundColor: "#64748B",
                        borderRadius: 6,
                    },
                    {
                        label: "New Tax Regime",
                        data: data.regime_comparison.new,
                        backgroundColor: "#0B2545",
                        borderRadius: 6,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => ` ${ctx.dataset.label}: ${formatINR(ctx.raw)}`,
                        },
                    },
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            callback: (v) => "₹" + (v / 100000).toFixed(v >= 100000 ? 1 : 0) + "L",
                            font: { size: 11 },
                        },
                    },
                },
            },
        });

        // 3. Deduction Breakdown Doughnut Chart
        if (!data.deduction_breakdown.values.length) {
            emptyChartNote("deductionChart", "Add eligible deductions to visualize your deduction breakdown.");
        } else {
            new Chart(document.getElementById("deductionChart"), {
                type: "doughnut",
                data: {
                    labels: data.deduction_breakdown.labels,
                    datasets: [
                        {
                            data: data.deduction_breakdown.values,
                            backgroundColor: NAVY_PALETTE,
                            borderColor: "#ffffff",
                            borderWidth: 2,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: "58%",
                    plugins: {
                        legend: { position: "bottom", labels: { boxWidth: 12, font: { size: 11 } } },
                        tooltip: {
                            callbacks: {
                                label: (ctx) => ` ${ctx.label}: ${formatINR(ctx.raw)}`,
                            },
                        },
                    },
                },
            });
        }

        // 4. Tax-Saving Analysis Bar Chart
        const ts = data.tax_saving_analysis;
        new Chart(document.getElementById("savingsAnalysisChart"), {
            type: "bar",
            data: {
                labels: ["Old Regime Tax", "New Regime Tax", "Potential Savings"],
                datasets: [
                    {
                        label: "Amount (INR)",
                        data: [ts.old_tax, ts.new_tax, ts.potential_savings],
                        backgroundColor: [
                            ts.recommended === "old" ? "#0F766E" : "#1E5694",
                            ts.recommended === "new" ? "#0F766E" : "#0B2545",
                            "#0EA5E9",
                        ],
                        borderRadius: 7,
                        barThickness: 44,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => ` ${formatINR(ctx.raw)}`,
                        },
                    },
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            callback: (v) => formatINR(v),
                            font: { size: 11 },
                        },
                    },
                },
            },
        });
    } catch (_err) {
        // Silent failure in UI if offline
    }
}

document.addEventListener("DOMContentLoaded", initDashboardCharts);
