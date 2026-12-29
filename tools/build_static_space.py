"""
tools/build_static_space.py

Génère le dossier static_space/ : une version du projet qui tourne ENTIÈREMENT
dans le navigateur (Python via Pyodide / WebAssembly), sans serveur.
C'est ce dossier qu'on publie sur un Space Hugging Face de type « Static »
(les Spaces Docker/Gradio sont payants).

Usage (depuis la racine du projet, venv activé) :
    python tools/build_static_space.py

Contenu produit :
    static_space/
      index.html, style.css, app.js     <- interface (copiée depuis front/)
      pyodide-backend.js                <- charge Pyodide et expose predict()
      py/feature_extractor.py, lexicons.py, validation.py, predict_static.py
      model/forest.b64                  <- Random Forest exporté (tableaux numpy .npz encodés en base64)
      model/feature_list.json
      README.md                         <- en-tête Hugging Face (sdk: static)
"""

import base64
import io
import json
import shutil
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static_space"


def export_forest(out_file: Path) -> None:
    """Écrit le modèle en TEXTE (base64) : Hugging Face refuse les fichiers binaires
    dans un Space sans stockage Xet/LFS."""
    model = joblib.load(ROOT / "models" / "best_model.joblib")
    scaler = joblib.load(ROOT / "models" / "scaler.joblib")
    le = joblib.load(ROOT / "models" / "label_encoder.joblib")

    classes = list(le.classes_)
    phishing_idx = classes.index("phishing")

    feature, threshold, left, right, pphish, roots = [], [], [], [], [], []
    offset = 0
    for est in model.estimators_:
        t = est.tree_
        roots.append(offset)
        feature.append(t.feature.astype(np.int16))
        threshold.append(t.threshold.astype(np.float64))
        lc = t.children_left.astype(np.int32)
        rc = t.children_right.astype(np.int32)
        leaf = lc == -1
        left.append(np.where(leaf, -1, lc + offset).astype(np.int32))
        right.append(np.where(leaf, -1, rc + offset).astype(np.int32))
        v = t.value[:, 0, :]
        pphish.append((v[:, phishing_idx] / v.sum(axis=1)).astype(np.float64))
        offset += t.node_count

    buffer = io.BytesIO()
    np.savez_compressed(
        buffer,
        feature=np.concatenate(feature),
        threshold=np.concatenate(threshold),
        left=np.concatenate(left),
        right=np.concatenate(right),
        pphish=np.concatenate(pphish),
        roots=np.array(roots, dtype=np.int32),
        mean=scaler.mean_.astype(np.float64),
        scale=scaler.scale_.astype(np.float64),
    )
    out_file.write_text(base64.b64encode(buffer.getvalue()).decode("ascii"), encoding="ascii")


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "py").mkdir(parents=True)
    (OUT / "model").mkdir()

    # 1. Modèle
    export_forest(OUT / "model" / "forest.b64")
    shutil.copy(ROOT / "models" / "feature_list.json", OUT / "model" / "feature_list.json")

    # 2. Code Python exécuté dans le navigateur
    for name in ("feature_extractor.py", "lexicons.py"):
        shutil.copy(ROOT / "src" / name, OUT / "py" / name)
    shutil.copy(ROOT / "api" / "validation.py", OUT / "py" / "validation.py")
    shutil.copy(ROOT / "static_src" / "predict_static.py", OUT / "py" / "predict_static.py")

    # 3. Interface
    for name in ("index.html", "style.css", "app.js"):
        shutil.copy(ROOT / "front" / name, OUT / name)
    shutil.copy(ROOT / "static_src" / "pyodide-backend.js", OUT / "pyodide-backend.js")
    html = (OUT / "index.html").read_text(encoding="utf-8")
    html = html.replace('<script src="app.js"></script>',
                        '<script src="pyodide-backend.js"></script>\n<script src="app.js"></script>')
    (OUT / "index.html").write_text(html, encoding="utf-8")

    # 4. En-tête Hugging Face (Space de type static)
    (OUT / "README.md").write_text(
        "---\n"
        "title: Phishing URL Detector\n"
        "emoji: 🛡️\n"
        "colorFrom: green\n"
        "colorTo: blue\n"
        "sdk: static\n"
        "pinned: false\n"
        "---\n\n"
        "# Phishing URL Detector\n\n"
        "Détection d'URL de phishing par Machine Learning (Random Forest, 52 features URL-only).\n"
        "Tout s'exécute dans le navigateur grâce à Pyodide (Python / WebAssembly) : "
        "aucune URL n'est envoyée à un serveur.\n\n"
        "Code source : https://github.com/REHARINAAngeSteven/phishing-url-detector\n",
        encoding="utf-8",
    )
    size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file())
    print(f"static_space/ généré ({size / 1e6:.1f} Mo)")


if __name__ == "__main__":
    sys.exit(main())
