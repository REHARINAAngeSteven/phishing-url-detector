FROM python:3.12-slim

# Hugging Face Spaces exécute le conteneur avec l'utilisateur 1000
RUN useradd -m -u 1000 user
USER user
ENV PATH="/home/user/.local/bin:$PATH"
WORKDIR /home/user/app

COPY --chown=user requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt

# Code + interface + modèle (models/*.joblib et feature_list.json doivent être présents)
COPY --chown=user src ./src
COPY --chown=user api ./api
COPY --chown=user front ./front
COPY --chown=user models ./models

# Hugging Face attend le port 7860
EXPOSE 7860
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "7860"]
