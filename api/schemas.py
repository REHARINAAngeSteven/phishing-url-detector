"""Schémas Pydantic pour l'API Phishing URL Detector."""

from pydantic import BaseModel, Field


class URLRequest(BaseModel):
    url: str = Field(..., description="URL à analyser", examples=["http://example.com/login"])


class URLResponse(BaseModel):
    url: str
    prediction: str = Field(..., description="'phishing' ou 'legitimate'")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Probabilité que l'URL soit du phishing")


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
