"""
predict_static.py — prédiction SANS scikit-learn (pour tourner dans Pyodide).

Reproduit exactement PhishingPredictor.predict() de src/predict.py :
    URL -> 52 features -> StandardScaler -> Random Forest (200 arbres) -> probabilité

Le Random Forest a été exporté sous forme de tableaux numpy (tools/build_static_space.py).
Prédire = parcourir chaque arbre de la racine à une feuille, puis faire la moyenne
des probabilités des feuilles.
"""

import io
import json

import numpy as np

from feature_extractor import extract_features


class StaticPredictor:
    def __init__(self, forest_bytes: bytes, feature_list_json: str):
        self.feature_order = json.loads(feature_list_json)
        d = np.load(io.BytesIO(forest_bytes))
        # .tolist() : des listes Python sont plus rapides que des arrays pour un parcours pas à pas
        self.feature = d["feature"].tolist()
        self.threshold = d["threshold"].tolist()
        self.left = d["left"].tolist()
        self.right = d["right"].tolist()
        self.pphish = d["pphish"].tolist()
        self.roots = d["roots"].tolist()
        self.mean = d["mean"]
        self.scale = d["scale"]
        if len(self.mean) != len(self.feature_order):
            raise ValueError("Incohérence entre le scaler et feature_list.json")

    def predict(self, url: str) -> dict:
        raw = extract_features(url, feature_order=self.feature_order)
        x = (np.asarray(raw, dtype=np.float64) - self.mean) / self.scale
        x = x.astype(np.float32).tolist()          # scikit-learn compare en float32

        feature, threshold, left, right = self.feature, self.threshold, self.left, self.right
        total = 0.0
        for node in self.roots:
            while left[node] != -1:
                node = left[node] if x[feature[node]] <= threshold[node] else right[node]
            total += self.pphish[node]

        p = total / len(self.roots)
        return {
            "url": url,
            "prediction": "phishing" if p > 0.5 else "legitimate",
            "probability_phishing": p,
        }
