"""Caminhos, versão do modelo e mapeamento de rótulos, compartilhados por treino e inferência.

Este módulo não importa pandas nem scikit-learn: a API o carrega a cada inicialização.
"""

from pathlib import Path

ML_DIR = Path(__file__).resolve().parent
REPO_ROOT = ML_DIR.parents[1]

ARTIFACTS_DIR = ML_DIR / "artifacts"
ARTIFACT_PATH = ARTIFACTS_DIR / "intent_classifier.joblib"
METADATA_PATH = ARTIFACTS_DIR / "intent_classifier.json"
REPORTS_DIR = ML_DIR / "reports"

BITEXT_CSV = REPO_ROOT / "data" / "bitext_customer_support.csv"
KAGGLE_CSV = REPO_ROOT / "data" / "customer_support_tickets.csv"

MODEL_VERSION = "tfidf-logreg-v1"
RANDOM_STATE = 42

# Opção C do planejamento do TP3 (others/planejamento_tp3.md, seção 3): o texto do dataset
# do Kaggle não prevê o `Ticket Type` (macro-F1 ≈ acaso), então o classificador é treinado no
# dataset público de intenções da Bitext, com as intenções dele agrupadas nas 5 classes do
# projeto. Só entram intenções que têm correspondência clara; as demais ficam de fora.
INTENT_MAP: dict[str, str] = {
    # dinheiro de volta
    "get_refund": "refund_request",
    "track_refund": "refund_request",
    "check_refund_policy": "refund_request",
    # cancelar pedido ou conta
    "cancel_order": "cancellation_request",
    "check_cancellation_fee": "cancellation_request",
    "delete_account": "cancellation_request",
    # cobrança, fatura e pagamento
    "check_invoice": "billing_inquiry",
    "get_invoice": "billing_inquiry",
    "payment_issue": "billing_inquiry",
    "check_payment_methods": "billing_inquiry",
    # falhas de acesso e de cadastro
    "recover_password": "technical_issue",
    "registration_problems": "technical_issue",
    # dúvidas antes da compra
    "place_order": "product_inquiry",
    "delivery_options": "product_inquiry",
    "delivery_period": "product_inquiry",
}

# Intenções da Bitext sem classe correspondente no projeto (não entram no treino).
EXCLUDED_INTENTS: tuple[str, ...] = (
    "change_order",
    "track_order",
    "change_shipping_address",
    "set_up_shipping_address",
    "create_account",
    "edit_account",
    "switch_account",
    "newsletter_subscription",
    "complaint",
    "review",
    "contact_customer_service",
    "contact_human_agent",
)
