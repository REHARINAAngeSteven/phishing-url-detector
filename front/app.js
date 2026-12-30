// Interface PhishGuard : conserve le contrat commun aux backends API et Pyodide.

const $ = (id) => document.getElementById(id);

const input = $("url");
const btn = $("analyze-btn");
const errorBox = $("error");
const statusBadge = $("status");

const STORAGE_KEY = "phishguard_v1";
const MAX_HISTORY = 20;
const PREVIEW_ROWS = 5;

let showAll = false;
let state = loadState();

const pages = {
    dashboard: {
        title: "Vue d’ensemble",
        description: "Retrouvez en un coup d’œil l’activité de vos analyses.",
    },
    scan: {
        title: "Analyser une URL",
        description: "Vérifiez un lien avant de l’ouvrir.",
    },
    history: {
        title: "Historique",
        description: "Consultez les URL récemment vérifiées sur cet appareil.",
    },
    about: {
        title: "À propos",
        description: "Découvrez le fonctionnement et les limites de PhishGuard.",
    },
};

const legacyPages = {
    detection: "scan",
    historique: "history",
    apropos: "about",
};

// ---------- Stockage local (compteurs + historique, dans le navigateur) ----------

function loadState() {
    try {
        const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
        if (saved && Array.isArray(saved.history)) return saved;
    } catch (e) { /* stockage indisponible : on repart de zéro */ }
    return { total: 0, safe: 0, phishing: 0, history: [] };
}

function saveState() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch (e) { /* ignoré */ }
}

// ---------- Navigation entre les vues ----------

function updatePage() {
    const hash = window.location.hash.slice(1);
    const requestedPage = legacyPages[hash] || hash;
    const currentPage = Object.prototype.hasOwnProperty.call(pages, requestedPage)
        ? requestedPage
        : "dashboard";

    document.querySelectorAll(".page-view").forEach((view) => {
        view.hidden = view.dataset.page !== currentPage;
    });

    document.querySelectorAll("[data-page-link]").forEach((link) => {
        const isCurrent = link.dataset.pageLink === currentPage;
        link.classList.toggle("active", isCurrent);
        if (isCurrent) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
    });

    $("page-title").textContent = pages[currentPage].title;
    $("page-description").textContent = pages[currentPage].description;
    document.title = `${pages[currentPage].title} | PhishGuard`;
}

// ---------- Affichage ----------

function renderStats() {
    $("stat-total").textContent = state.total.toLocaleString("fr-FR");
    $("stat-safe").textContent = state.safe.toLocaleString("fr-FR");
    $("stat-phishing").textContent = state.phishing.toLocaleString("fr-FR");
}

function pct(x) {
    return (x * 100).toFixed(1).replace(".", ",") + " %";
}

function renderDashboardActivity() {
    const latest = state.history[0];
    $("latest-empty").hidden = Boolean(latest);
    $("latest-activity").hidden = !latest;
    if (!latest) return;

    const isPhishing = latest.prediction === "phishing";
    $("latest-url").textContent = latest.url;
    $("latest-date").textContent = latest.date;
    $("latest-indicator").textContent = isPhishing ? "!" : "✓";
    $("latest-indicator").className = `latest-indicator ${isPhishing ? "is-danger" : "is-safe"}`;
    $("latest-status").textContent = isPhishing ? "Suspecte" : "Légitime";
    $("latest-status").className = `result-tag ${isPhishing ? "tag-danger" : "tag-safe"}`;
}

function renderHistory() {
    const body = $("history-body");
    body.replaceChildren();

    const rows = showAll ? state.history : state.history.slice(0, PREVIEW_ROWS);
    $("history-empty").hidden = state.history.length > 0;
    $("view-all").hidden = state.history.length <= PREVIEW_ROWS;
    $("view-all").textContent = showAll ? "Voir moins ↑" : "Voir tout ↓";

    for (const item of rows) {
        const tr = document.createElement("tr");

        const tdUrl = document.createElement("td");
        tdUrl.className = "url-cell";
        tdUrl.textContent = item.url;

        const tdDate = document.createElement("td");
        tdDate.textContent = item.date;

        const tdConf = document.createElement("td");
        tdConf.textContent = pct(item.confidence);

        const tdStatus = document.createElement("td");
        const badge = document.createElement("span");
        const isPhishing = item.prediction === "phishing";
        badge.className = `result-tag ${isPhishing ? "tag-danger" : "tag-safe"}`;
        badge.textContent = isPhishing ? "Phishing" : "Légitime";
        tdStatus.appendChild(badge);

        tr.append(tdUrl, tdDate, tdConf, tdStatus);
        body.appendChild(tr);
    }
}

// La réponse indique le risque de phishing ; le verdict du modèle est la plus
// grande des probabilités phishing et légitime.
function modelConfidence(pPhishing) {
    return Math.max(pPhishing, 1 - pPhishing);
}

function showResult(data) {
    const isPhishing = data.prediction === "phishing";
    const card = $("result-card");

    $("result-empty").hidden = true;
    card.hidden = false;
    card.className = `result-card ${isPhishing ? "danger-card" : "safe-card"}`;

    $("result-icon").textContent = isPhishing ? "!" : "✓";
    $("result-title").textContent = isPhishing ? "URL suspecte (phishing probable)" : "URL légitime";
    $("result-url").textContent = data.url;
    $("result-message").textContent =
        `Risque de phishing estimé : ${pct(data.confidence)} · ` +
        `confiance du modèle : ${pct(modelConfidence(data.confidence))}. ` +
        "Le modèle donne une estimation, pas une certitude.";

    const badge = $("result-badge");
    badge.className = `result-tag ${isPhishing ? "tag-danger" : "tag-safe"}`;
    badge.textContent = isPhishing ? "PHISHING" : "LÉGITIME";
}

function showError(message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
}

// ---------- Accès au modèle ----------
// Deux backends partagent le contrat {url, prediction, confidence} :
// API FastAPI (/predict) ou navigateur via window.PHISH_BACKEND (Pyodide).

const httpBackend = {
    async health() {
        try {
            const response = await fetch("/health");
            const data = await response.json();
            return response.ok && data.model_loaded
                ? { ok: true }
                : { ok: false, message: "● Modèle indisponible" };
        } catch (e) {
            return { ok: false, message: "● Serveur injoignable" };
        }
    },
    async predict(url) {
        const response = await fetch("/predict", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url }),
        });
        const data = await response.json();
        if (!response.ok) {
            const err = new Error(typeof data.detail === "string" ? data.detail : "Requête invalide.");
            err.userError = true;
            throw err;
        }
        return data;
    },
    loadingLabel: "● Vérification…",
};

const backend = window.PHISH_BACKEND || httpBackend;

async function analyze() {
    errorBox.hidden = true;
    const url = input.value.trim();
    if (!url) {
        showError("Veuillez entrer une URL.");
        input.focus();
        return;
    }

    btn.disabled = true;
    btn.textContent = "Analyse en cours…";

    try {
        const data = await backend.predict(url);
        showResult(data);

        state.total += 1;
        if (data.prediction === "phishing") state.phishing += 1;
        else state.safe += 1;
        state.history.unshift({
            url: data.url,
            prediction: data.prediction,
            confidence: modelConfidence(data.confidence),
            date: new Date().toLocaleDateString("fr-FR"),
        });
        state.history = state.history.slice(0, MAX_HISTORY);
        saveState();
        renderStats();
        renderDashboardActivity();
        renderHistory();
    } catch (e) {
        showError(e.userError ? e.message : "Impossible de joindre le modèle. Réessayez dans un instant.");
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<span aria-hidden="true">⌕</span> Analyser l’URL';
    }
}

async function checkHealth() {
    statusBadge.textContent = backend.loadingLabel;
    const result = await backend.health();
    statusBadge.textContent = result.ok ? "● Système prêt" : (result.message || "● Indisponible");
    statusBadge.classList.toggle("is-offline", !result.ok);
}

// ---------- Démarrage ----------

btn.addEventListener("click", analyze);
input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") analyze();
});
$("view-all").addEventListener("click", (e) => {
    e.preventDefault();
    showAll = !showAll;
    renderHistory();
});
window.addEventListener("hashchange", updatePage);

updatePage();
renderStats();
renderDashboardActivity();
renderHistory();
checkHealth();
