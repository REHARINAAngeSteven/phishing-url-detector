"""
api/main.py — API FastAPI du Phishing URL Detector.

Endpoints :
    POST /predict : {"url": "..."} -> {"url", "prediction", "confidence"}
    GET  /health  : état de l'API et du modèle

Lancer en local :
    uvicorn api.main:app --reload
"""

import os
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

# Ajouter src/ au path pour importer le pipeline de prédiction existant
SRC_DIR = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC_DIR))

from predict import PhishingPredictor  # noqa: E402

from api.schemas import HealthResponse, URLRequest, URLResponse  # noqa: E402

app = FastAPI(
    title="Phishing URL Detector API",
    description="Détection d'URLs de phishing par Machine Learning (52 features URL-only).",
    version="1.0.0",
)

# --- CORS ---
# Autorise les interfaces web (ex. Gradio sur un autre port) à appeler l'API
# depuis le navigateur. La variable d'environnement ALLOWED_ORIGINS permet de
# restreindre les origines en production (séparées par des virgules).
# Exemple : ALLOWED_ORIGINS="http://localhost:7860,https://mon-app.hf.space"
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Charger le modèle UNE SEULE FOIS au démarrage (pas à chaque requête)
try:
    predictor = PhishingPredictor()
    MODEL_LOADED = True
except Exception as exc:  # le modèle est peut-être absent / corrompu
    predictor = None
    MODEL_LOADED = False
    _LOAD_ERROR = str(exc)


@app.get("/", tags=["root"])
def root():
    return {
        "message": "Phishing URL Detector API is running",
        "docs": "/docs",
        "health": "/health",
        "predict": "POST /predict",
    }


@app.post("/predict", response_model=URLResponse)
def predict(req: URLRequest):
    if not MODEL_LOADED:
        raise HTTPException(status_code=503, detail=f"Modèle indisponible : {_LOAD_ERROR}")
    if not req.url or not req.url.strip():
        raise HTTPException(status_code=400, detail="L'URL ne peut pas être vide.")
    try:
        result = predictor.predict(req.url.strip())
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Erreur d'extraction/prédiction : {exc}")
    return URLResponse(
        url=result["url"],
        prediction=result["prediction"],
        confidence=float(result["probability_phishing"]) if result["probability_phishing"] is not None else 0.0,
    )


@app.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse(status="ok" if MODEL_LOADED else "degraded", model_loaded=MODEL_LOADED)
