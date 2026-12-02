"""TP4 — POST /classify: autenticação, contrato de entrada/saída e o modelo treinado."""

import json
import shutil

import pytest

from domain.prediction import Intent
from ml.classifier import ModelIntegrityError, load_model
from ml.constants import ARTIFACT_PATH, METADATA_PATH

INTENTS = {i.value for i in Intent}


def test_classify_devolve_intencao_e_probabilidades(client, alice_headers):
    resp = client.post("/classify", json={"text": "I want my money back"}, headers=alice_headers)

    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"intent", "confidence", "probabilities", "model_version"}
    assert body["model_version"] == "tfidf-logreg-v1"
    assert set(body["probabilities"]) == INTENTS
    assert sum(body["probabilities"].values()) == pytest.approx(1.0)
    # A intenção é a classe mais provável, e a confiança é a probabilidade dela.
    assert body["intent"] == max(body["probabilities"], key=body["probabilities"].get)
    assert body["confidence"] == pytest.approx(body["probabilities"][body["intent"]])


@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("I want my money back", "refund_request"),
        ("please cancel my order", "cancellation_request"),
        ("I need a copy of my invoice", "billing_inquiry"),
        ("I forgot my password and cannot log in", "technical_issue"),
        ("how long does delivery take?", "product_inquiry"),
    ],
)
def test_modelo_acerta_frases_claras(client, alice_headers, text, intent):
    resp = client.post("/classify", json={"text": text}, headers=alice_headers)

    assert resp.json()["intent"] == intent


def test_classify_nao_grava_o_texto(client, bob_headers):
    antes = client.get("/predictions", headers=bob_headers).json()

    client.post("/classify", json={"text": "cancel my account"}, headers=bob_headers)

    assert client.get("/predictions", headers=bob_headers).json() == antes


@pytest.mark.parametrize(
    "body",
    [
        {"text": "refund", "owner_id": 1},
        {"text": "refund", "model": "outro.joblib"},
        {"text": "   "},
        {"text": "x" * 5_001},
        {"text": ["refund"]},
        {},
    ],
    ids=["owner_id", "campo-model", "em-branco", "longo-demais", "lista", "vazio"],
)
def test_classify_rejeita_body_invalido(client, alice_headers, body):
    resp = client.post("/classify", json=body, headers=alice_headers)

    assert resp.status_code == 422


def test_predict_usa_o_mesmo_modelo(client, alice_headers):
    texto = {"text": "I need a copy of my invoice"}
    classify = client.post("/classify", json=texto, headers=alice_headers).json()
    predict = client.post("/predict", json=texto, headers=alice_headers).json()

    assert predict["intent"] == classify["intent"]
    assert predict["confidence"] == pytest.approx(classify["confidence"])
    assert predict["model_version"] == classify["model_version"]


def test_artefato_adulterado_nao_e_carregado(tmp_path):
    """Integridade do artefato: um .joblib diferente do registrado no treino é recusado."""
    artefato = tmp_path / "intent_classifier.joblib"
    shutil.copy(ARTIFACT_PATH, artefato)
    with artefato.open("ab") as handle:
        handle.write(b"\x00")

    with pytest.raises(ModelIntegrityError):
        load_model(artefato, METADATA_PATH)


def test_metadados_conferem_com_o_artefato():
    metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    model = load_model()

    assert set(metadata["classes"]) == INTENTS
    assert model.version == metadata["model_version"]
