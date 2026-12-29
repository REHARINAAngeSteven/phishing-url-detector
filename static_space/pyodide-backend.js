// pyodide-backend.js — exécute le modèle DANS le navigateur (Python via WebAssembly).
// Fournit à app.js le même service que l'API FastAPI : predict(url) et health().
// Chargé AVANT app.js ; app.js l'utilise s'il existe (window.PHISH_BACKEND).

(function () {
    // Version testée en premier ; les suivantes servent de secours si le CDN ne la propose pas
    const PYODIDE_VERSIONS = ["314.0.8", "314.0.3", "314.0.0"];
    const cdn = (v) => `https://cdn.jsdelivr.net/pyodide/v${v}/full/`;
    const PY_FILES = ["feature_extractor.py", "lexicons.py", "validation.py", "predict_static.py"];

    let pyodide = null;
    let readyPromise = null;

    function loadScript(src) {
        return new Promise((resolve, reject) => {
            const s = document.createElement("script");
            s.src = src;
            s.onload = resolve;
            s.onerror = () => reject(new Error("Chargement de Pyodide impossible (connexion ?)"));
            document.head.appendChild(s);
        });
    }

    async function fetchBytes(path) {
        const r = await fetch(path);
        if (!r.ok) throw new Error("Fichier introuvable : " + path);
        return new Uint8Array(await r.arrayBuffer());
    }

    async function init() {
        let indexURL = null;
        for (const v of PYODIDE_VERSIONS) {
            try {
                await loadScript(cdn(v) + "pyodide.js");
                indexURL = cdn(v);
                break;
            } catch (e) { /* on essaie la version suivante */ }
        }
        if (!indexURL) throw new Error("Chargement de Pyodide impossible (connexion ?)");
        pyodide = await loadPyodide({ indexURL });

        // Bibliothèques nécessaires au code d'extraction des features
        await pyodide.loadPackage(["numpy", "micropip", "requests", "beautifulsoup4"]);
        await pyodide.runPythonAsync("import micropip; await micropip.install('tldextract')");

        // Code Python du projet + modèle
        pyodide.FS.mkdirTree("/app/py");
        for (const name of PY_FILES) {
            pyodide.FS.writeFile("/app/py/" + name, await fetchBytes("py/" + name));
        }
        pyodide.FS.writeFile("/app/forest.b64", await fetchBytes("model/forest.b64"));
        pyodide.FS.writeFile("/app/feature_list.json", await fetchBytes("model/feature_list.json"));

        await pyodide.runPythonAsync(`
import sys, json, base64
sys.path.insert(0, "/app/py")
from predict_static import StaticPredictor
from validation import check_url

predictor = StaticPredictor(
    base64.b64decode(open("/app/forest.b64", encoding="ascii").read()),
    open("/app/feature_list.json", encoding="utf-8").read(),
)

def run(url):
    try:
        clean = check_url(url)
    except ValueError as e:
        return json.dumps({"error": str(e)})
    r = predictor.predict(clean)
    return json.dumps({
        "url": clean,
        "prediction": r["prediction"],
        "confidence": r["probability_phishing"],   # même contrat que l'API : probabilité de phishing
    })
`);
    }

    function ready() {
        if (!readyPromise) readyPromise = init();
        return readyPromise;
    }

    window.PHISH_BACKEND = {
        // Retourne {ok: bool, message?: string} — appelé au chargement de la page
        async health() {
            try {
                await ready();
                return { ok: true };
            } catch (e) {
                return { ok: false, message: e.message };
            }
        },
        // Retourne {url, prediction, confidence} ou lève une Error avec userError = true
        async predict(url) {
            await ready();
            const out = JSON.parse(pyodide.globals.get("run")(url));
            if (out.error) {
                const err = new Error(out.error);
                err.userError = true;
                throw err;
            }
            return out;
        },
        loadingLabel: "● Chargement du modèle…",
    };
})();
