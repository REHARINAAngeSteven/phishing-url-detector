# 🔌 API — Phishing URL Detector

API HTTP (FastAPI) qui expose le modèle de détection de phishing.
Elle reçoit une **URL** et renvoie une **prédiction** (`phishing` / `legitimate`)
avec un niveau de confiance.

> ⚠️ L'analyse est **locale** : aucune requête vers l'URL soumise, aucune
> dépendance à un service externe. Le modèle travaille uniquement sur la
> chaîne de caractères de l'URL (52 features URL-only).

---

## 🚀 Lancer l'API

Depuis la racine du projet :

```bash
# Windows
.venv\Scripts\activate

# Installer les dépendances (dont FastAPI)
pip install -r requirements.txt

# Lancer le serveur
python -m uvicorn api.main:app --reload
```

Serveur disponible sur : **http://127.0.0.1:8000**

> ⏱️ Le premier démarrage est lent (~30-60 s) : le modèle ML est chargé en
> mémoire **une seule fois**. Les appels suivants sont quasi instantanés.

---

## 📚 Documentation interactive

FastAPI génère la documentation automatiquement :

| URL | Description |
|-----|-------------|
| http://127.0.0.1:8000/docs | Swagger UI (tester les endpoints) |
| http://127.0.0.1:8000/redoc | ReDoc |
| http://127.0.0.1:8000/openapi.json | Spécification OpenAPI brute |

---

## 🔗 Endpoints

### `GET /`

Sert l'**interface web** (dossier `front/`).

### `GET /api`

Message de bienvenue + liens utiles (JSON).

**Réponse 200 :**
```json
{
  "message": "Phishing URL Detector API is running",
  "docs": "/docs",
  "health": "/health",
  "predict": "POST /predict"
}
```

---

### `GET /health`

Vérifie que l'API tourne et que le modèle est chargé.

**Réponse 200 :**
```json
{ "status": "ok", "model_loaded": true }
```

Si le modèle n'a pas pu être chargé : `"status": "degraded"`, `"model_loaded": false`.

---

### `POST /predict`

Analyse une URL.

**Corps de la requête :**
```json
{ "url": "http://paypal.com.secure-login.xyz" }
```

**Réponse 200 :**
```json
{
  "url": "http://paypal.com.secure-login.xyz",
  "prediction": "phishing",
  "confidence": 0.9323
}
```

- `prediction` : `"phishing"` ou `"legitimate"`
- `confidence` : probabilité de phishing entre `0.0` et `1.0`

---

## 🧪 Exemples d'appel

### PowerShell
```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/predict `
  -Method Post `
  -Body (ConvertTo-Json @{url="http://paypal.com.secure-login.xyz"}) `
  -ContentType "application/json"
```

### curl
```bash
curl -X POST http://127.0.0.1:8000/predict \
  -H "Content-Type: application/json" \
  -d "{\"url\": \"http://paypal.com.secure-login.xyz\"}"
```

### Python
```python
import requests

r = requests.post(
    "http://127.0.0.1:8000/predict",
    json={"url": "http://paypal.com.secure-login.xyz"},
)
print(r.json())
```

---

## ⚠️ Codes d'erreur

| Code | Signification | Cause |
|------|---------------|-------|
| 200 | OK | requête réussie |
| 400 | Bad Request | URL invalide : vide, sans `http://` ou `https://`, mal formée, avec des espaces, domaine invalide, plus de 2048 caractères (validation dans `api/validation.py`) |
| 422 | Unprocessable Entity | JSON invalide / champ `url` manquant (validation Pydantic) |
| 500 | Internal Server Error | erreur pendant l'extraction/prédiction |
| 503 | Service Unavailable | modèle non chargé |

---

## 🗂️ Structure des fichiers

```
api/
├── __init__.py    # package Python
├── schemas.py     # schémas Pydantic (URLRequest, URLResponse, HealthResponse)
├── validation.py  # validation de l'URL avant prédiction
├── main.py        # application FastAPI + endpoints
└── README.md      # ce fichier
```

L'API s'appuie sur le code existant :

- `src/predict.py` → `PhishingPredictor` (chargement du modèle + prédiction)
- `src/feature_extractor.py` → `extract_features` (URL → 52 features)
- `models/feature_list.json` → ordre des 52 features (contrat du modèle)

---

## 🧠 Fonctionnement

```
POST /predict {"url": "..."}
        │
        ▼
Pydantic valide l'entrée         (schemas.URLRequest)
        │
        ▼
check_url() valide l'URL         (validation.py → 400 si invalide)
        │
        ▼
PhishingPredictor.predict()      (src/predict.py)
        │
        ├─ extract_features()    → 52 features   (src/feature_extractor.py)
        ├─ scaler.transform()    → normalisation
        └─ model.predict_proba() → Random Forest
        │
        ▼
Pydantic valide la sortie        (schemas.URLResponse)
        │
        ▼
Réponse JSON
```

---

## 👤 Responsable

**Membre 3 — Backend/API** (branche `feature/api`).

---

## 🧪 Tests

```bash
pip install -r requirements-dev.txt
pytest -v
```
