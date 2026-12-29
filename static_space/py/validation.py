"""Validation de l'URL reçue (le modèle accepte n'importe quel texte, l'API non)."""

import ipaddress
from urllib.parse import urlparse

MAX_URL_LENGTH = 2048
ALLOWED_SCHEMES = {"http", "https"}


def check_url(raw: str) -> str:
    """Nettoie et valide l'URL. Retourne l'URL propre ou lève ValueError
    avec un message lisible pour l'utilisateur."""
    url = (raw or "").strip()

    if not url:
        raise ValueError("L'URL ne peut pas être vide.")
    if len(url) > MAX_URL_LENGTH:
        raise ValueError(f"L'URL est trop longue (maximum {MAX_URL_LENGTH} caractères).")
    if any(c.isspace() for c in url):
        raise ValueError("L'URL ne doit pas contenir d'espaces.")

    try:
        parsed = urlparse(url)
        host = parsed.hostname
        parsed.port  # lève ValueError si le port est invalide
    except ValueError:
        raise ValueError("L'URL est mal formée.")

    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise ValueError("L'URL doit commencer par http:// ou https://")
    if not host:
        raise ValueError("L'URL ne contient pas de nom de domaine.")

    # Un nom de domaine doit contenir un point (ex. google.com), sauf une adresse IP
    if "." not in host:
        try:
            ipaddress.ip_address(host)
        except ValueError:
            raise ValueError("Le nom de domaine n'est pas valide (ex. exemple.com).")

    return url
