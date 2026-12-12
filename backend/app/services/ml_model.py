"""Modelo ML propio con feedback loop (Fase 2.6).

El modelo es una regresión logística implementada en Python puro (sin nuevas
dependencias) que aprende de las decisiones de moderación:

- ``verified``  -> etiqueta 1 (fraude confirmado)
- ``rejected``  -> etiqueta 0 (falso positivo / descartado)

Cada vez que un administrador modera un reporte, la siguiente re-entrenamiento
incorpora esa etiqueta. Las métricas se calculan sobre una partición holdout
determinista y se exponen en ``GET /api/v1/ml/modelo``.

No requiere tabla nueva ni migración: las etiquetas viven en ``fraud_reports``.
"""
from __future__ import annotations

import hashlib
import math
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.db import FraudReport
from app.services.domain_verification import DomainVerificationService
from app.services.risk_engine import (
    FRAUD_PATTERNS,
    IndicatorOfCompromise,
    RiskHeuristicEngine,
    coincide_keyword,
)

FEATURE_NAMES = [
    "tiene_dominio",
    "tiene_telefono",
    "tiene_cuenta",
    "longitud_descripcion",
    "tld_sospechoso",
    "suplantacion_marca",
    "patrones_fraude",
    "riesgo_heuristico",
    "duplicado",
    "volumen_reportes",
]

UMBRAL = 0.5
_CACHE: dict[str, Any] = {"expires_at": 0.0, "signature": None, "model": None, "metrics": None, "labels": None}


# ─────────────────────────────────────────────────────────────────────────────
# Modelo
# ─────────────────────────────────────────────────────────────────────────────
def _sigmoid(z: float) -> float:
    if z >= 0:
        exp = math.exp(-min(z, 60))
        return 1.0 / (1.0 + exp)
    exp = math.exp(max(z, -60))
    return exp / (1.0 + exp)


@dataclass
class LogisticModel:
    weights: list[float] = field(default_factory=lambda: [0.0] * len(FEATURE_NAMES))
    bias: float = 0.0
    version: str = ""

    def predict_proba(self, features: list[float]) -> float:
        z = self.bias + sum(w * x for w, x in zip(self.weights, features))
        return _sigmoid(z)

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "bias": round(self.bias, 6),
            "weights": [round(w, 6) for w in self.weights],
        }


# ─────────────────────────────────────────────────────────────────────────────
# Features
# ─────────────────────────────────────────────────────────────────────────────
def _get(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _normalizar_texto(valor: str) -> str:
    texto = (valor or "").lower()
    reemplazos = str.maketrans("áéíóúüñ", "aeiouun")
    return texto.translate(reemplazos)


def _extraer_dominio(contenido: str, tipo: Optional[str] = None) -> Optional[str]:
    texto = (contenido or "").strip()
    if not texto:
        return None
    if tipo and tipo != "url":
        return None
    if "://" not in texto and not re.search(r"\.[a-z]{2,}", texto, re.IGNORECASE):
        return None
    host = texto.lower()
    host = re.sub(r"^[a-z]+://", "", host).split("/")[0].split("?")[0].split("#")[0]
    if "@" in host:
        host = host.split("@")[-1]
    host = host.split(":")[0].strip(".")
    return host or None


def extraer_features(reporte: Any) -> list[float]:
    """Convierte un reporte (ORM o dict) en el vector de features del modelo."""
    descripcion = str(_get(reporte, "description", "") or "")
    dominio = _get(reporte, "domain")
    telefono = _get(reporte, "phone_number")
    cuenta = _get(reporte, "bank_account")
    risk_score = _get(reporte, "risk_score") or 0
    report_count = _get(reporte, "report_count") or 1

    domain_verifier = DomainVerificationService()
    veredicto = domain_verifier.verificar(str(dominio)) if dominio else {}
    suplantacion = 1.0 if veredicto.get("es_real") is False else 0.0
    tld_sospechoso = 0.0
    if dominio:
        from app.services.known_brands import SUSPICIOUS_TLDS

        host = str(dominio).lower().strip()
        tld_sospechoso = 1.0 if any(host.endswith(tld) for tld in SUSPICIOUS_TLDS) else 0.0

    texto = _normalizar_texto(descripcion)
    patrones = 0
    for regla in FRAUD_PATTERNS.values():
        if any(coincide_keyword(texto, keyword) for keyword in regla["keywords"]):
            patrones += 1

    return [
        1.0 if dominio else 0.0,
        1.0 if telefono else 0.0,
        1.0 if cuenta else 0.0,
        min(len(descripcion), 500) / 500.0,
        tld_sospechoso,
        suplantacion,
        patrones / len(FRAUD_PATTERNS),
        max(0, min(int(risk_score), 100)) / 100.0,
        1.0 if int(report_count) > 1 else 0.0,
        min(int(report_count), 10) / 10.0,
    ]


# ─────────────────────────────────────────────────────────────────────────────
# Entrenamiento
# ─────────────────────────────────────────────────────────────────────────────
def _firma_dataset(filas: Iterable[tuple[int, str]]) -> str:
    material = "|".join(f"{fila_id}:{estado}" for fila_id, estado in sorted(filas))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:16]


def _entrenar(
    X: list[list[float]],
    y: list[int],
    *,
    epochs: int = 350,
    learning_rate: float = 0.35,
    l2: float = 0.01,
) -> LogisticModel:
    n = len(X)
    dimension = len(FEATURE_NAMES)
    weights = [0.0] * dimension
    bias = 0.0

    positivos = sum(y)
    negativos = n - positivos
    peso_pos = n / (2.0 * positivos) if positivos else 1.0
    peso_neg = n / (2.0 * negativos) if negativos else 1.0

    for _ in range(epochs):
        grad_w = [0.0] * dimension
        grad_b = 0.0
        for features, etiqueta in zip(X, y):
            probabilidad = _sigmoid(bias + sum(w * x for w, x in zip(weights, features)))
            peso = peso_pos if etiqueta == 1 else peso_neg
            error = (probabilidad - etiqueta) * peso
            for i in range(dimension):
                grad_w[i] += error * features[i]
            grad_b += error
        for i in range(dimension):
            weights[i] -= learning_rate * ((grad_w[i] / n) + (l2 * weights[i]))
        bias -= learning_rate * (grad_b / n)

    version = hashlib.sha256(
        (",".join(f"{w:.6f}" for w in weights) + f"|{bias:.6f}").encode("utf-8")
    ).hexdigest()[:12]
    return LogisticModel(weights=weights, bias=bias, version=version)


def _matriz_confusion(probabilidades: list[float], y: list[int]) -> dict:
    tp = fp = tn = fn = 0
    for prob, real in zip(probabilidades, y):
        pred = 1 if prob >= UMBRAL else 0
        if pred == 1 and real == 1:
            tp += 1
        elif pred == 1 and real == 0:
            fp += 1
        elif pred == 0 and real == 0:
            tn += 1
        else:
            fn += 1

    def _ratio(num: int, den: int) -> float:
        return round(num / den, 4) if den else 0.0

    return {
        "accuracy": _ratio(tp + tn, tp + tn + fp + fn),
        "precision": _ratio(tp, tp + fp),
        "recall": _ratio(tp, tp + fn),
        "false_positive_rate": _ratio(fp, fp + tn),
        "true_positives": tp,
        "false_positives": fp,
        "true_negatives": tn,
        "false_negatives": fn,
        "total": tp + tn + fp + fn,
    }


# El backfill histórico marcó reportes como "verified" sin revisión humana. No
# son etiquetas válidas para entrenar: incluirlos contaminaría el modelo.
ETIQUETAS_NO_HUMANAS = ("migracion_2.3",)


def _etiquetas(db: Session) -> tuple[list[tuple[int, str]], list[FraudReport]]:
    reportes = (
        db.query(FraudReport)
        .filter(
            FraudReport.status.in_(["verified", "rejected"]),
            or_(
                FraudReport.verified_by.is_(None),
                FraudReport.verified_by.notin_(ETIQUETAS_NO_HUMANAS),
            ),
        )
        .order_by(FraudReport.id.asc())
        .all()
    )
    pares = [(int(reporte.id), str(reporte.status)) for reporte in reportes]
    return pares, reportes


def _entrenar_desde_db(db: Session) -> dict:
    pares, reportes = _etiquetas(db)
    total = len(pares)
    verificados = sum(1 for _, estado in pares if estado == "verified")
    rechazados = total - verificados
    etiquetas_info = {"total": total, "verified": verificados, "rejected": rechazados}

    minimo = max(4, int(settings.ML_MIN_LABELS))
    if total < minimo or verificados == 0 or rechazados == 0:
        return {
            "trained": False,
            "reason": (
                f"Se necesitan al menos {minimo} reportes moderados con ambas clases "
                f"(verificados={verificados}, rechazados={rechazados})."
            ),
            "labels": etiquetas_info,
            "metrics": None,
            "model": None,
            "signature": _firma_dataset(pares),
        }

    X = [extraer_features(reporte) for reporte in reportes]
    y = [1 if reporte.status == "verified" else 0 for reporte in reportes]

    # Holdout estratificado determinista: garantiza que ambas clases estén
    # representadas en entrenamiento y evaluación, incluso con datasets pequeños.
    train_idx: list[int] = []
    test_idx: list[int] = []
    por_clase: dict[int, list[int]] = {0: [], 1: []}
    for i, etiqueta in enumerate(y):
        por_clase[etiqueta].append(i)
    for indices in por_clase.values():
        for posicion, i in enumerate(indices):
            if len(indices) >= 2 and posicion % 5 == 4:
                test_idx.append(i)
            else:
                train_idx.append(i)

    train_y = [y[i] for i in train_idx]
    test_y = [y[i] for i in test_idx]
    holdout_valido = (
        len(test_idx) >= 2 and len(set(train_y)) == 2 and len(set(test_y)) == 2
    )

    if holdout_valido:
        modelo = _entrenar([X[i] for i in train_idx], train_y)
        evaluacion = [_sigmoid(modelo.bias + sum(w * x for w, x in zip(modelo.weights, X[i]))) for i in test_idx]
        metricas = _matriz_confusion(evaluacion, test_y)
        metricas["evaluation"] = "holdout"
        metricas["holdout_size"] = len(test_idx)
    else:
        modelo = _entrenar(X, y)
        evaluacion = [modelo.predict_proba(features) for features in X]
        metricas = _matriz_confusion(evaluacion, y)
        metricas["evaluation"] = "in_sample"
        metricas["holdout_size"] = 0

    return {
        "trained": True,
        "reason": None,
        "labels": etiquetas_info,
        "metrics": metricas,
        "model": modelo,
        "signature": _firma_dataset(pares),
    }


def _obtener_modelo(db: Session, *, force: bool = False) -> dict:
    ahora = time.monotonic()
    ttl = max(1, int(settings.ML_CACHE_TTL_SECONDS))
    if not force and _CACHE["expires_at"] > ahora:
        return _CACHE

    resultado = _entrenar_desde_db(db)
    _CACHE.update(
        {
            "expires_at": ahora + ttl,
            "signature": resultado["signature"],
            "model": resultado["model"],
            "trained": resultado["trained"],
            "reason": resultado["reason"],
            "metrics": resultado["metrics"],
            "labels": resultado["labels"],
        }
    )
    return _CACHE


def estado_modelo(db: Session, *, force: bool = False) -> dict:
    cache = _obtener_modelo(db, force=force)
    modelo: Optional[LogisticModel] = cache.get("model")
    importancia = []
    if modelo is not None:
        pares = sorted(
            zip(FEATURE_NAMES, modelo.weights),
            key=lambda par: abs(par[1]),
            reverse=True,
        )
        importancia = [
            {"feature": nombre, "weight": round(peso, 6)} for nombre, peso in pares
        ]
    return {
        "trained": bool(cache.get("trained")),
        "reason": cache.get("reason"),
        "version": modelo.version if modelo else None,
        "algorithm": "logistic_regression",
        "threshold": UMBRAL,
        "min_labels": max(4, int(settings.ML_MIN_LABELS)),
        "labels": cache.get("labels"),
        "metrics": cache.get("metrics"),
        "feature_importance": importancia,
        "cache_ttl_seconds": int(settings.ML_CACHE_TTL_SECONDS),
        "feedback_loop": "verified=1, rejected=0; se re-entrena al vencer la caché.",
    }


def predecir_reporte(db: Session, reporte: Any) -> dict:
    """Probabilidad de fraude para un reporte ya construido."""
    cache = _obtener_modelo(db)
    modelo: Optional[LogisticModel] = cache.get("model")
    features = extraer_features(reporte)
    prior = max(0, min(int(_get(reporte, "risk_score") or 0), 100)) / 100.0

    if modelo is None:
        return {
            "probabilidad": round(prior, 4),
            "nivel": _nivel(prior * 100),
            "entrenado": False,
            "metodo": "heuristic_fallback",
            "modelo_version": None,
            "motivo": cache.get("reason"),
        }

    probabilidad = modelo.predict_proba(features)
    return {
        "probabilidad": round(probabilidad, 4),
        "nivel": _nivel(probabilidad * 100),
        "entrenado": True,
        "metodo": "logistic_regression",
        "modelo_version": modelo.version,
    }


def predecir_texto(
    db: Session,
    *,
    tipo: str,
    contenido: str,
    risk_score: Optional[int] = None,
) -> dict:
    """Predicción para el analizador público a partir del texto escaneado."""
    dominio = _extraer_dominio(contenido, tipo)
    if risk_score is None:
        assessment = RiskHeuristicEngine().evaluate(
            IndicatorOfCompromise(
                domain=dominio,
                phone_number=None,
                description=contenido,
                fraud_type=None,
            )
        )
        risk_score = assessment.score

    pseudo_reporte = {
        "description": contenido,
        "domain": dominio,
        "phone_number": None,
        "bank_account": None,
        "risk_score": risk_score,
        "report_count": 1,
    }
    return predecir_reporte(db, pseudo_reporte)


def _nivel(score: float) -> str:
    if score <= 25:
        return "LOW"
    if score <= 50:
        return "MEDIUM"
    if score <= 75:
        return "HIGH"
    return "CRITICAL"


def invalidar_cache_modelo() -> None:
    _CACHE.update({"expires_at": 0.0, "model": None, "metrics": None, "labels": None})


def ahora_utc() -> datetime:
    return datetime.now(timezone.utc)
