import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_curve,
    r2_score,
    roc_auc_score,
    roc_curve,
)


def evaluate_classification(holdout: dict) -> dict:
    y_test = holdout["y_test"]
    predictions = holdout["predictions"]
    labels = holdout.get("class_labels")
    if labels is None:
        labels = sorted(pd.Series(y_test).unique().tolist())

    matrix = confusion_matrix(
        y_test,
        predictions,
        labels=labels,
    )
    report = classification_report(
        y_test,
        predictions,
        labels=labels,
        output_dict=True,
        zero_division=0,
    )
    result = {
        "confusion_matrix": {
            "labels": [str(label) for label in labels],
            "values": matrix.tolist(),
        },
        "classification_report": report,
        "roc_curve": None,
        "precision_recall_curve": None,
        "auc": None,
    }
    probabilities = holdout.get("prediction_probabilities")
    if probabilities is not None and len(labels) == 2:
        positive_probabilities = probabilities[:, 1]
        positive_label = labels[1]
        binary_targets = (np.asarray(y_test) == positive_label).astype(int)
        if len(np.unique(binary_targets)) == 2:
            fpr, tpr, thresholds = roc_curve(
                binary_targets,
                positive_probabilities,
            )
            precision, recall, pr_thresholds = precision_recall_curve(
                binary_targets,
                positive_probabilities,
            )
            result["roc_curve"] = {
                "fpr": fpr.tolist(),
                "tpr": tpr.tolist(),
            }
            result["precision_recall_curve"] = {
                "precision": precision.tolist(),
                "recall": recall.tolist(),
            }
            result["auc"] = float(roc_auc_score(binary_targets, positive_probabilities))

    return result


def evaluate_regression(holdout: dict) -> dict:
    y_test = np.asarray(holdout["y_test"], dtype=float)
    predictions = np.asarray(holdout["predictions"], dtype=float)
    residuals = y_test - predictions
    absolute_errors = np.abs(residuals)
    error_indices = np.argsort(absolute_errors)[::-1]

    return {
        "actual_vs_predicted": {
            "actual": y_test.tolist(),
            "predicted": predictions.tolist(),
        },
        "residuals": {
            "values": residuals.tolist(),
            "mean": float(np.mean(residuals)),
            "std": float(np.std(residuals)),
        },
        "residual_vs_predicted": {
            "predicted": predictions.tolist(),
            "residuals": residuals.tolist(),
        },
        "prediction_errors": [
            {
                "actual": float(y_test[index]),
                "predicted": float(predictions[index]),
                "residual": float(residuals[index]),
                "absolute_error": float(absolute_errors[index]),
            }
            for index in error_indices[:20]
        ],
        "metrics": {
            "mae": float(mean_absolute_error(y_test, predictions)),
            "rmse": float(np.sqrt(mean_squared_error(y_test, predictions))),
            "r2": float(r2_score(y_test, predictions)),
        },
    }


def calculate_feature_importance(
    pipeline,
    X_test,
    y_test,
    task_type: str,
    random_state: int = 42,
) -> list:
    scoring = "f1_weighted" if task_type == "classification" else "r2"
    result = permutation_importance(
        pipeline,
        X_test,
        y_test,
        scoring=scoring,
        n_repeats=5,
        random_state=random_state,
        n_jobs=-1,
    )
    importance = [
        {
            "feature": str(feature),
            "importance_mean": float(mean),
            "importance_std": float(std),
        }
        for feature, mean, std in zip(
            X_test.columns,
            result.importances_mean,
            result.importances_std,
            strict=True,
        )
    ]
    return sorted(
        importance,
        key=lambda item: item["importance_mean"],
        reverse=True,
    )
