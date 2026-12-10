"""Pruebas del modelo ML y su feedback loop (Fase 2.6)."""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.db import FraudReport
from app.services import ml_model


def _sesion():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def _crear(db, indice: int, estado: str):
    malicioso = estado == "verified"
    reporte = FraudReport(
        phone_number=f"+57300{indice:07d}" if not malicioso else None,
        domain=f"banco-falso-{indice}.xyz" if malicioso else f"tienda-{indice}.com",
        description=(
            "Phishing bancario: solicitan OTP urgente y credenciales de Bancolombia."
            if malicioso
            else "Consulta normal de soporte, sin enlaces ni solicitud de datos."
        ),
        risk_level="CRITICAL" if malicioso else "LOW",
        risk_score=90 if malicioso else 12,
        source="web",
        status=estado,
        report_count=3 if malicioso else 1,
    )
    db.add(reporte)
    db.commit()
    return reporte


def _poblar(db, cantidad: int = 20):
    for i in range(1, cantidad + 1):
        _crear(db, i, "verified" if i % 2 else "rejected")


def test_modelo_sin_etiquetas_suficientes_usa_fallback():
    db = _sesion()
    ml_model.invalidar_cache_modelo()
    estado = ml_model.estado_modelo(db, force=True)
    assert estado["trained"] is False
    assert estado["metrics"] is None
    assert "al menos" in estado["reason"]
    assert estado["labels"]["total"] == 0


def test_entrenamiento_y_metricas_con_feedback():
    db = _sesion()
    _poblar(db)
    ml_model.invalidar_cache_modelo()

    estado = ml_model.estado_modelo(db, force=True)
    assert estado["trained"] is True
    assert estado["algorithm"] == "logistic_regression"
    assert estado["labels"] == {"total": 20, "verified": 10, "rejected": 10}
    assert estado["metrics"]["evaluation"] in {"holdout", "in_sample"}
    assert 0.0 <= estado["metrics"]["accuracy"] <= 1.0
    assert estado["metrics"]["accuracy"] >= 0.7
    assert "false_positives" in estado["metrics"]
    assert "false_positive_rate" in estado["metrics"]
    assert len(estado["feature_importance"]) == len(ml_model.FEATURE_NAMES)
    assert estado["version"]

    # Feedback loop: un reporte rechazado pasa a verificado y el modelo lo ve.
    rechazado = db.query(FraudReport).filter(FraudReport.status == "rejected").first()
    rechazado.status = "verified"
    db.commit()

    ml_model.invalidar_cache_modelo()
    actualizado = ml_model.estado_modelo(db, force=True)
    assert actualizado["labels"]["verified"] == 11
    assert actualizado["labels"]["rejected"] == 9


def test_prediccion_ordena_fraude_sobre_benigno():
    db = _sesion()
    _poblar(db)
    ml_model.invalidar_cache_modelo()

    fraude = ml_model.predecir_reporte(
        db,
        {
            "description": "Phishing con OTP urgente de Bancolombia",
            "domain": "banco-falso-9.xyz",
            "phone_number": None,
            "bank_account": None,
            "risk_score": 92,
            "report_count": 4,
        },
    )
    benigno = ml_model.predecir_reporte(
        db,
        {
            "description": "Consulta normal de soporte, sin enlaces ni solicitud de datos.",
            "domain": "tienda-2.com",
            "phone_number": "+573001112233",
            "bank_account": None,
            "risk_score": 10,
            "report_count": 1,
        },
    )

    assert fraude["entrenado"] is True
    assert fraude["metodo"] == "logistic_regression"
    assert fraude["probabilidad"] > benigno["probabilidad"]
    assert fraude["probabilidad"] > 0.5
    assert benigno["probabilidad"] < 0.5


def test_prediccion_texto_expone_contrato_estable():
    db = _sesion()
    ml_model.invalidar_cache_modelo()
    prediccion = ml_model.predecir_texto(
        db,
        tipo="url",
        contenido="https://banco-falso.xyz/otp",
        risk_score=70,
    )
    assert set(prediccion) >= {"probabilidad", "nivel", "entrenado", "metodo", "modelo_version"}
    assert 0.0 <= prediccion["probabilidad"] <= 1.0
    assert prediccion["nivel"] in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
    assert prediccion["entrenado"] is False
    assert prediccion["metodo"] == "heuristic_fallback"
