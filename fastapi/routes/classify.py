from fastapi import APIRouter, status

from application.prediction_facade import prediction_facade
from models.classify import ClassifyRequest, ClassifyResponse
from routes.responses import UNAUTHORIZED
from security.dependencies import CurrentUser

router = APIRouter(tags=["classification"])


@router.post(
    "/classify",
    response_model=ClassifyResponse,
    summary="Classificar a intenção com o modelo treinado",
    description=(
        "**Requer autenticação** (`Authorization: Bearer <token>`).\n\n"
        "Passa o texto pelo classificador treinado (TF-IDF + Regressão Logística, "
        "`tfidf-logreg-v1`) e devolve a intenção prevista, a probabilidade dela e a "
        "probabilidade de cada uma das 5 classes. O modelo foi treinado com mensagens em "
        "inglês.\n\n"
        "Diferente de `POST /predict`, **nada é gravado**: o texto não fica no banco. É a rota "
        "usada como ferramenta pelo agente de atendimento (`agent/`).\n\n"
        "O body aceita **somente** o campo `text`; qualquer campo extra devolve `422`."
    ),
    responses={
        **UNAUTHORIZED,
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "description": "Texto vazio, maior que 5.000 caracteres ou campo extra no body."
        },
    },
)
async def classify_intent(request: ClassifyRequest, current_user: CurrentUser) -> ClassifyResponse:
    _ = current_user  # a dependência já autenticou; a rota não usa o usuário.
    prediction = prediction_facade.predict(request.text)
    return ClassifyResponse(
        intent=prediction.intent,
        confidence=prediction.confidence,
        probabilities=dict(prediction.probabilities),
        model_version=prediction.model_version,
    )
