from pydantic import BaseModel, ConfigDict, Field

from domain.prediction import Intent
from models.prediction import TicketText
from models.requests import StrictRequest


class ClassifyRequest(StrictRequest):
    model_config = ConfigDict(
        json_schema_extra={"examples": [{"text": "I want my money back for order 123"}]}
    )

    text: TicketText = Field(
        description="Mensagem do cliente, em inglês (1 a 5.000 caracteres, sem campos extras).",
    )


class ClassifyResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "intent": "refund_request",
                    "confidence": 0.98,
                    "probabilities": {
                        "billing_inquiry": 0.005,
                        "cancellation_request": 0.004,
                        "product_inquiry": 0.006,
                        "refund_request": 0.98,
                        "technical_issue": 0.005,
                    },
                    "model_version": "tfidf-logreg-v1",
                }
            ]
        }
    )

    intent: Intent = Field(description="Intenção prevista (classe com maior probabilidade).")
    confidence: float = Field(ge=0.0, le=1.0, description="Probabilidade da intenção prevista.")
    probabilities: dict[Intent, float] = Field(
        description="Probabilidade de cada uma das 5 classes (somam 1)."
    )
    model_version: str = Field(description="Versão do artefato do modelo que respondeu.")
