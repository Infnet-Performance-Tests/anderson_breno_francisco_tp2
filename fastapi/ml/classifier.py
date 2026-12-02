"""Inferência do classificador de intenção usado por `POST /classify` e `POST /predict`.

O artefato (`artifacts/intent_classifier.joblib`) é o pipeline TF-IDF + Regressão Logística
gerado por `python -m ml.train`. Antes de desserializá-lo, o SHA-256 do arquivo é comparado com
o registrado em `artifacts/intent_classifier.json`: a API só serve o artefato aprovado no treino
(requisito de integridade do P5 em others/dfd-and-cia.md). O joblib usa pickle, então o
caminho é fixo no código e nunca vem de entrada do usuário.
"""

import hashlib
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib

from ml.constants import ARTIFACT_PATH, METADATA_PATH


class ModelIntegrityError(RuntimeError):
    """O artefato do modelo não confere com os metadados gerados no treino."""


@dataclass(frozen=True, slots=True)
class IntentModel:
    pipeline: Any
    version: str
    classes: tuple[str, ...]

    def predict_proba(self, text: str) -> dict[str, float]:
        """Probabilidade de cada classe para um texto (somam 1)."""
        probabilities = self.pipeline.predict_proba([text])[0]
        return {label: float(p) for label, p in zip(self.classes, probabilities, strict=True)}


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_model(
    artifact_path: Path = ARTIFACT_PATH, metadata_path: Path = METADATA_PATH
) -> IntentModel:
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if file_sha256(artifact_path) != metadata["sha256"]:
        raise ModelIntegrityError(
            f"SHA-256 de {artifact_path.name} difere do registrado em {metadata_path.name}. "
            "Gere o modelo de novo com `python -m ml.train`."
        )

    pipeline = joblib.load(artifact_path)
    classes = tuple(str(c) for c in pipeline.classes_)
    if list(classes) != metadata["classes"]:
        raise ModelIntegrityError("As classes do artefato diferem das registradas nos metadados.")
    return IntentModel(pipeline=pipeline, version=metadata["model_version"], classes=classes)


@lru_cache(maxsize=1)
def get_model() -> IntentModel:
    """Carrega o modelo uma única vez por processo (a leitura do disco é a parte lenta)."""
    return load_model()
