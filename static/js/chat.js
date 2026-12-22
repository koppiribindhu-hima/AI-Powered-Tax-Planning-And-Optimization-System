/**
 * AI Tax Assistant interactive chat client
 */

function escapeHtml(text) {
    return String(text || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

function renderSimpleMarkdown(raw) {
    const safe = escapeHtml(raw);
    const lines = safe.split("\n");
    let html = "";
    let inList = false;

    for (const line of lines) {
        const trimmed = line.trim();
        if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
            if (!inList) {
                html += "<ul>";
                inList = true;
            }
            html += `<li>${formatInline(trimmed.slice(2))}</li>`;
        } else {
            if (inList) {
                html += "</ul>";
                inList = false;
            }
            if (trimmed) {
                html += `<p class="mb-1">${formatInline(trimmed)}</p>`;
            }
        }
    }
    if (inList) html += "</ul>";
    return html || formatInline(safe);
}

function formatInline(s) {
    const codeSpans = [];
    const protectedStr = s.replace(/`([^`]+)`/g, (_m, code) => {
        const idx = codeSpans.push(code) - 1;
        return `\x00CODE${idx}\x00`;
    });
    return protectedStr
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/(?<![a-zA-Z0-9])_([^_]+)_(?![a-zA-Z0-9])/g, "<em>$1</em>")
        .replace(/\x00CODE(\d+)\x00/g, (_m, i) => `<code>${codeSpans[Number(i)]}</code>`);
}

function appendMessage(container, role, text, source) {
    const div = document.createElement("div");
    div.className = `chat-bubble ${role}`;
    if (role === "user") {
        div.textContent = text;
    } else {
        const badge =
            source === "gemini"
                ? `<div class="small text-success fw-semibold mb-1"><i class="bi bi-stars me-1"></i>Google Gemini AI</div>`
                : `<div class="small text-muted fw-semibold mb-1"><i class="bi bi-shield-check me-1"></i>Verified Tax Rules Assistant</div>`;
        div.innerHTML = badge + renderSimpleMarkdown(text);
    }
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
}

document.addEventListener("DOMContentLoaded", () => {
    const chatWindow = document.getElementById("chatWindow");
    const chatForm = document.getElementById("chatForm");
    const chatInput = document.getElementById("chatInput");
    const sendBtn = document.getElementById("chatSendBtn");
    const clearBtn = document.getElementById("clearChatBtn");
    const refreshBtn = document.getElementById("refreshRecsBtn");

    if (chatWindow) {
        chatWindow.scrollTop = chatWindow.scrollHeight;
    }

    // Format pre-rendered assistant history bubbles safely
    document.querySelectorAll("[data-md-raw]").forEach((el) => {
        el.innerHTML = renderSimpleMarkdown(el.dataset.mdRaw || "");
    });

    async function sendQuestion(question) {
        if (!question || !chatWindow) return;
        appendMessage(chatWindow, "user", question);
        if (chatInput) chatInput.value = "";
        if (sendBtn) sendBtn.disabled = true;

        const typing = document.createElement("div");
        typing.className = "chat-bubble assistant text-muted";
        typing.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Analyzing verified tax rules...`;
        chatWindow.appendChild(typing);
        chatWindow.scrollTop = chatWindow.scrollHeight;

        try {
            const res = await fetch("/api/chat", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRF-Token": getCsrfToken(),
                },
                body: JSON.stringify({ message: question }),
            });
            const data = await res.json();
            typing.remove();
            if (res.ok) {
                appendMessage(chatWindow, "assistant", data.reply, data.source);
            } else {
                appendMessage(chatWindow, "assistant", data.error || "Unable to respond right now.", "rule_engine");
            }
        } catch (_err) {
            typing.remove();
            appendMessage(chatWindow, "assistant", "Network error while contacting the AI assistant.", "rule_engine");
        } finally {
            if (sendBtn) sendBtn.disabled = false;
            if (chatInput) chatInput.focus();
        }
    }

    if (chatForm && chatInput) {
        chatForm.addEventListener("submit", (e) => {
            e.preventDefault();
            sendQuestion(chatInput.value.trim());
        });
    }

    document.querySelectorAll(".chat-chip").forEach((chip) => {
        chip.addEventListener("click", () => {
            sendQuestion(chip.dataset.question || chip.textContent.trim());
        });
    });

    if (clearBtn && chatWindow) {
        clearBtn.addEventListener("click", async () => {
            await fetch("/api/chat/clear", {
                method: "POST",
                headers: { "X-CSRF-Token": getCsrfToken() },
            });
            chatWindow.innerHTML = `<div class="text-center text-muted small py-4">Conversation cleared. Ask a new question about Indian income tax planning.</div>`;
        });
    }

    if (refreshBtn) {
        refreshBtn.addEventListener("click", async () => {
            const box = document.getElementById("aiSummaryBox");
            refreshBtn.disabled = true;
            refreshBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-1"></span>Generating...`;
            try {
                const res = await fetch("/api/recommendations/refresh", {
                    method: "POST",
                    headers: { "X-CSRF-Token": getCsrfToken() },
                });
                const data = await res.json();
                if (res.ok && box) {
                    const label = data.source === "gemini" ? "Google Gemini AI Summary" : "Verified Rule-Engine Summary";
                    box.innerHTML =
                        `<div class="small fw-semibold text-primary mb-1"><i class="bi bi-stars me-1"></i>${label}</div>` +
                        renderSimpleMarkdown(data.summary);
                }
            } finally {
                refreshBtn.disabled = false;
                refreshBtn.innerHTML = `<i class="bi bi-arrow-clockwise me-1"></i>Generate AI Summary`;
            }
        });
    }
});
