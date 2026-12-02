from domain.prediction import Intent, Prediction
from ml.classifier import get_model


class PredictionFacade:
    """Application boundary for intent prediction.

    TP4: o stub (`stub-v0`) foi trocado pelo classificador treinado em `ml/train.py`
    (TF-IDF + Regressão Logística), sem mudar o contrato HTTP de `/predict`.
    """

    def predict(self, text: str) -> Prediction:
        model = get_model()
        probabilities = {Intent(label): p for label, p in model.predict_proba(text).items()}
        intent = max(probabilities, key=probabilities.__getitem__)
        return Prediction(
            intent=intent,
            confidence=probabilities[intent],
            model_version=model.version,
            probabilities=probabilities,
        )


prediction_facade = PredictionFacade()
