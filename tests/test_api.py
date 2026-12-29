"""Tests de l'API. Lancer : pytest -v   (depuis la racine du projet)"""

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.validation import check_url

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok", "model_loaded": True}


def test_predict_legitimate():
    r = client.post("/predict", json={"url": "https://www.wikipedia.org"})
    assert r.status_code == 200
    body = r.json()
    assert body["prediction"] == "legitimate"
    assert body["confidence"] < 0.5          # confidence = probabilité de phishing


def test_predict_phishing():
    r = client.post("/predict", json={"url": "http://paypal.com.secure-login.xyz"})
    assert r.status_code == 200
    body = r.json()
    assert body["prediction"] == "phishing"
    assert body["confidence"] > 0.5


def test_spaces_around_url_are_stripped():
    r = client.post("/predict", json={"url": "  https://www.google.com  "})
    assert r.status_code == 200
    assert r.json()["url"] == "https://www.google.com"


def test_ip_address_is_accepted():
    assert client.post("/predict", json={"url": "http://192.168.1.1/login"}).status_code == 200


@pytest.mark.parametrize("bad", [
    "", "   ", "bonjour",
    "google.com",                 # pas de schéma
    "ftp://example.com",          # schéma non autorisé
    "http://[abc",                # IPv6 mal formée (donnait 500 avant)
    "http://",                    # pas de domaine
    "http://localhost",           # pas de point dans le domaine
    "http://exemple.com:99999",   # port invalide
    "https://exemple .com",       # espace
    "https://" + "a" * 3000 + ".com",
])
def test_invalid_urls_return_400(bad):
    r = client.post("/predict", json={"url": bad})
    assert r.status_code == 400
    assert isinstance(r.json()["detail"], str)


def test_missing_url_field_returns_422():
    assert client.post("/predict", json={}).status_code == 422


def test_check_url_ok():
    assert check_url("https://github.com/") == "https://github.com/"


# --- Interface web ------------------------------------------------------------

def test_front_is_served_and_api_routes_still_work():
    r = client.get("/")
    assert r.status_code == 200 and "PhishGuard" in r.text
    assert client.get("/app.js").status_code == 200
    assert client.get("/style.css").status_code == 200
    assert client.get("/api").json()["docs"] == "/docs"
    assert client.get("/docs").status_code == 200
