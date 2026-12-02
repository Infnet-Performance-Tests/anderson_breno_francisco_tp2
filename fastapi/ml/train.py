"""Treino, busca de hiperparâmetros e avaliação do classificador de intenção (TP4).

Tarefa 1: pipeline TF-IDF + Regressão Logística (definido no TP3), avaliado com matriz de
confusão, precision, recall e F1 por classe e ROC-AUC, contra baselines simples.
Tarefa 3: GridSearchCV com 3 hiperparâmetros x 3 valores, otimizando macro-F1.

Uso (a partir de fastapi/):
    python -m ml.train

Gera:
    ml/artifacts/intent_classifier.joblib   pipeline treinado (servido pela API)
    ml/artifacts/intent_classifier.json     versão, classes e SHA-256 do artefato
    ml/reports/metrics.json                 todas as métricas do relatório
    ml/reports/classification_report.txt    precision/recall/F1 por classe (teste)
    ml/reports/confusion_matrix.png         matriz de confusão (teste)
"""

import json
import platform
import time
from datetime import UTC, datetime

import joblib
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import sklearn  # noqa: E402
from sklearn.base import clone  # noqa: E402
from sklearn.dummy import DummyClassifier  # noqa: E402
from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    ConfusionMatrixDisplay,
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    roc_auc_score,
)
from sklearn.model_selection import (  # noqa: E402
    GridSearchCV,
    StratifiedKFold,
    cross_val_score,
    train_test_split,
)
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.preprocessing import label_binarize  # noqa: E402
from sklearn.svm import LinearSVC  # noqa: E402

from ml.classifier import file_sha256  # noqa: E402
from ml.constants import (  # noqa: E402
    ARTIFACT_PATH,
    ARTIFACTS_DIR,
    BITEXT_CSV,
    EXCLUDED_INTENTS,
    INTENT_MAP,
    KAGGLE_CSV,
    METADATA_PATH,
    MODEL_VERSION,
    RANDOM_STATE,
    REPORTS_DIR,
)

PARAM_GRID = {
    "tfidf__ngram_range": [(1, 1), (1, 2), (1, 3)],
    "tfidf__min_df": [1, 2, 5],
    "clf__C": [0.1, 1.0, 10.0],
}
# Frases escritas pela equipe, fora da Bitext: mostram como o modelo generaliza.
HANDWRITTEN_EXAMPLES = [
    ("I want my money back", "refund_request"),
    ("please cancel my subscription", "cancellation_request"),
    ("I need a copy of my invoice", "billing_inquiry"),
    ("I was charged twice for my last order", "billing_inquiry"),
    ("I cannot log in, the password reset link is broken", "technical_issue"),
    ("the app crashes every time I open it", "technical_issue"),
    ("do you ship to Portugal?", "product_inquiry"),
    ("is this camera compatible with my laptop?", "product_inquiry"),
]
# Configuração "de fábrica" do TP3, usada para medir o ganho da busca.
DEFAULT_PARAMS = {"tfidf__ngram_range": (1, 1), "tfidf__min_df": 1, "clf__C": 1.0}


def build_pipeline() -> Pipeline:
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(lowercase=True)),
            # class_weight="balanced": technical_issue tem metade dos exemplos das outras classes.
            ("clf", LogisticRegression(max_iter=2000, class_weight="balanced")),
        ]
    )


def load_bitext() -> tuple[pd.Series, pd.Series]:
    df = pd.read_csv(BITEXT_CSV)
    unknown = set(df["intent"]) - set(INTENT_MAP) - set(EXCLUDED_INTENTS)
    if unknown:
        raise ValueError(f"Intenções da Bitext sem decisão de mapeamento: {sorted(unknown)}")
    df = df[df["intent"].isin(INTENT_MAP)]
    return df["instruction"].astype(str), df["intent"].map(INTENT_MAP)


def load_kaggle() -> tuple[pd.Series, pd.Series]:
    df = pd.read_csv(KAGGLE_CSV)
    y = df["Ticket Type"].str.lower().str.replace(" ", "_")
    return df["Ticket Description"].astype(str), y


def _scores(model, X) -> np.ndarray:
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X)
    return model.decision_function(X)


def evaluate(model, X_test, y_test, classes: list[str]) -> dict:
    y_pred = model.predict(X_test)
    y_true_bin = label_binarize(y_test, classes=classes)
    return {
        "accuracy": accuracy_score(y_test, y_pred),
        "f1_macro": f1_score(y_test, y_pred, average="macro"),
        # ROC-AUC one-vs-rest, média macro sobre as 5 classes.
        "roc_auc_ovr_macro": roc_auc_score(y_true_bin, _scores(model, X_test), average="macro"),
    }


def save_confusion_matrix(y_test, y_pred, classes: list[str]) -> None:
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    ConfusionMatrixDisplay.from_predictions(
        y_test, y_pred, labels=classes, ax=ax, cmap="Blues", xticks_rotation=30, colorbar=False
    )
    ax.set_title("Matriz de confusão — TF-IDF + Regressão Logística (teste)")
    fig.tight_layout()
    fig.savefig(REPORTS_DIR / "confusion_matrix.png", dpi=130)
    plt.close(fig)


def main() -> None:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    X, y = load_bitext()
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=RANDOM_STATE
    )
    classes = sorted(y.unique())
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    print(f"Bitext mapeada: {len(X)} mensagens | treino {len(X_train)} | teste {len(X_test)}")

    # --- Baselines ---------------------------------------------------------------------------
    baselines = {}
    for strategy in ("most_frequent", "stratified"):
        dummy = DummyClassifier(strategy=strategy, random_state=RANDOM_STATE)
        dummy.fit(X_train, y_train)
        baselines[strategy] = evaluate(dummy, X_test, y_test, classes)

    # --- Configuração padrão (antes da busca) ------------------------------------------------
    default_model = build_pipeline().set_params(**DEFAULT_PARAMS).fit(X_train, y_train)
    default_test = evaluate(default_model, X_test, y_test, classes)

    # --- GridSearchCV ------------------------------------------------------------------------
    search = GridSearchCV(build_pipeline(), PARAM_GRID, scoring="f1_macro", cv=cv, n_jobs=-1)
    start = time.perf_counter()
    search.fit(X_train, y_train)
    search_seconds = time.perf_counter() - start

    results = pd.DataFrame(search.cv_results_)
    is_default = np.ones(len(results), dtype=bool)
    for param, value in DEFAULT_PARAMS.items():
        is_default &= results[f"param_{param}"].apply(lambda v, value=value: v == value)
    default_cv = results.loc[is_default].iloc[0]
    grid_table = [
        {
            "ngram_range": list(row["param_tfidf__ngram_range"]),
            "min_df": int(row["param_tfidf__min_df"]),
            "C": float(row["param_clf__C"]),
            "cv_f1_macro_mean": float(row["mean_test_score"]),
            "cv_f1_macro_std": float(row["std_test_score"]),
            "rank": int(row["rank_test_score"]),
        }
        for _, row in results.sort_values("rank_test_score").iterrows()
    ]

    best = search.best_estimator_
    y_pred = best.predict(X_test)
    tuned_test = evaluate(best, X_test, y_test, classes)
    report_dict = classification_report(y_test, y_pred, labels=classes, output_dict=True)
    report_txt = classification_report(y_test, y_pred, labels=classes, digits=4)
    cm = confusion_matrix(y_test, y_pred, labels=classes)
    save_confusion_matrix(y_test, y_pred, classes)

    # --- Comparação: SVM linear com o mesmo TF-IDF -------------------------------------------
    svm = clone(best).set_params(clf=LinearSVC(C=1.0, class_weight="balanced"))
    svm_test = evaluate(svm.fit(X_train, y_train), X_test, y_test, classes)

    # --- Referência: o mesmo pipeline no dataset do Kaggle (TP1-TP3) -------------------------
    Xk, yk = load_kaggle()
    kaggle = {
        "pipeline_cv_f1_macro": float(
            cross_val_score(clone(best), Xk, yk, cv=cv, scoring="f1_macro").mean()
        ),
        "stratified_dummy_cv_f1_macro": float(
            cross_val_score(
                DummyClassifier(strategy="stratified", random_state=RANDOM_STATE),
                Xk,
                yk,
                cv=cv,
                scoring="f1_macro",
            ).mean()
        ),
    }

    texts = [text for text, _ in HANDWRITTEN_EXAMPLES]
    handwritten = [
        {"text": text, "expected": expected, "predicted": str(pred), "confidence": float(p.max())}
        for (text, expected), pred, p in zip(
            HANDWRITTEN_EXAMPLES, best.predict(texts), best.predict_proba(texts), strict=True
        )
    ]

    # --- Artefato e metadados ----------------------------------------------------------------
    joblib.dump(best, ARTIFACT_PATH, compress=3)
    best_params = {
        k: list(v) if isinstance(v, tuple) else v for k, v in search.best_params_.items()
    }
    metadata = {
        "model_version": MODEL_VERSION,
        "classes": classes,
        "sha256": file_sha256(ARTIFACT_PATH),
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "python_version": platform.python_version(),
        "dataset": "Bitext customer support (27 intenções -> 5 classes do projeto)",
        "best_params": best_params,
        "test_f1_macro": tuned_test["f1_macro"],
    }
    METADATA_PATH.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    metrics = {
        "dataset": {
            "rows_after_mapping": len(X),
            "train": len(X_train),
            "test": len(X_test),
            "class_counts": {k: int(v) for k, v in y.value_counts().sort_index().items()},
        },
        "baselines_test": baselines,
        "default_params": {
            k: list(v) if isinstance(v, tuple) else v for k, v in DEFAULT_PARAMS.items()
        },
        "default_cv_f1_macro": float(default_cv["mean_test_score"]),
        "default_test": default_test,
        "grid_search": {
            "param_grid": {
                k: [list(v) if isinstance(v, tuple) else v for v in vs]
                for k, vs in PARAM_GRID.items()
            },
            "folds": cv.get_n_splits(),
            "combinations": len(results),
            "seconds": round(search_seconds, 1),
            "best_params": best_params,
            "best_cv_f1_macro": float(search.best_score_),
            "table": grid_table,
        },
        "tuned_test": tuned_test,
        "per_class_test": {c: report_dict[c] for c in classes},
        "confusion_matrix_test": {"labels": classes, "matrix": cm.tolist()},
        "linear_svc_test": svm_test,
        "kaggle_reference": kaggle,
        "handwritten_examples": handwritten,
    }
    (REPORTS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", "utf-8")
    (REPORTS_DIR / "classification_report.txt").write_text(report_txt, encoding="utf-8")

    most_frequent_f1 = baselines["most_frequent"]["f1_macro"]
    print(f"Baseline (classe mais frequente) F1 macro: {most_frequent_f1:.4f}")
    print(f"Padrão TF-IDF+LogReg            F1 macro: {default_test['f1_macro']:.4f}")
    print(f"Melhores parâmetros: {best_params} (CV F1 macro {search.best_score_:.4f})")
    print(
        f"Ajustado                        F1 macro: {tuned_test['f1_macro']:.4f}"
        f" | ROC-AUC {tuned_test['roc_auc_ovr_macro']:.4f}"
    )
    print(f"LinearSVC                       F1 macro: {svm_test['f1_macro']:.4f}")
    print(
        f"Kaggle (CV) pipeline {kaggle['pipeline_cv_f1_macro']:.4f}"
        f" x aleatório {kaggle['stratified_dummy_cv_f1_macro']:.4f}"
    )
    print(report_txt)
    for row in handwritten:
        mark = "ok  " if row["predicted"] == row["expected"] else "ERRO"
        print(f"{mark} {row['confidence']:.2f} {row['predicted']:<22} {row['text']}")


if __name__ == "__main__":
    main()
