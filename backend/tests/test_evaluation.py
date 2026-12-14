import numpy as np
import pandas as pd
import pytest
from evaluation import (
    calculate_feature_importance,
    evaluate_classification,
    evaluate_regression,
)
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def test_evaluate_classification_with_probabilities():
    holdout = {
        "y_test": pd.Series([0, 1, 0, 1]),
        "predictions": pd.Series([0, 1, 1, 1]),
        "prediction_probabilities": np.array(
            [[0.9, 0.1], [0.2, 0.8], [0.4, 0.6], [0.1, 0.9]]
        ),
        "class_labels": [0, 1],
    }

    result = evaluate_classification(holdout)

    assert result["confusion_matrix"]["values"] == [[1, 1], [0, 2]]
    assert result["roc_curve"] is not None
    assert result["precision_recall_curve"] is not None
    assert result["auc"] is not None
    assert "accuracy" in result["classification_report"]


def test_evaluate_classification_without_probabilities():
    holdout = {
        "y_test": pd.Series([0, 1, 0, 1]),
        "predictions": pd.Series([0, 1, 0, 0]),
        "class_labels": [0, 1],
    }

    result = evaluate_classification(holdout)

    assert result["roc_curve"] is None
    assert result["precision_recall_curve"] is None
    assert result["auc"] is None


def test_evaluate_regression():
    holdout = {
        "y_test": pd.Series([10, 20, 30]),
        "predictions": pd.Series([12, 18, 33]),
    }

    result = evaluate_regression(holdout)

    assert result["metrics"]["mae"] == pytest.approx(7 / 3)
    assert result["metrics"]["rmse"] == pytest.approx(np.sqrt(17 / 3))
    assert len(result["actual_vs_predicted"]["actual"]) == 3
    assert len(result["residuals"]["values"]) == 3
    assert len(result["prediction_errors"]) == 3


def test_calculate_feature_importance():
    X = pd.DataFrame(
        {
            "important": [1, 2, 3, 4, 5, 6, 7, 8],
            "noise": [3, 1, 4, 2, 5, 3, 6, 1],
        }
    )
    y = pd.Series([0, 0, 0, 0, 1, 1, 1, 1])

    pipeline = make_pipeline(
        StandardScaler(),
        LogisticRegression(random_state=42),
    )
    pipeline.fit(X, y)

    result = calculate_feature_importance(
        pipeline,
        X,
        y,
        "classification",
    )

    assert len(result) == 2
    assert all("feature" in item for item in result)
    assert all("importance_mean" in item for item in result)
    assert all("importance_std" in item for item in result)
    assert result[0]["importance_mean"] >= result[1]["importance_mean"]
