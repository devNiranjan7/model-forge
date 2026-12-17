import json
from types import SimpleNamespace

import pandas as pd
import pytest

from tests.support import client


def test_artifact_upload_failure_cleans_up(monkeypatch):
    from routes.models import save_experiment_with_artifacts

    uploaded_keys = []
    cleanup_calls = []

    monkeypatch.setattr(
        "routes.models.serialize_artifact",
        lambda data: b"artifact",
    )

    def mock_upload(data, key, content_type="application/octet-stream"):
        uploaded_keys.append(key)
        if len(uploaded_keys) == 2:
            raise RuntimeError("Upload failed")

    monkeypatch.setattr("routes.models.upload_file", mock_upload)
    monkeypatch.setattr(
        "routes.models.delete_files",
        lambda keys: cleanup_calls.extend(keys),
    )

    experiment = {"_id": "test-exp", "user_id": "test-user"}
    result = {
        "task_type": "classification",
        "model": "Logistic Regression",
        "target_column": "target",
        "feature_count": 3,
        "metrics": {"accuracy": 0.9},
        "fitted_pipeline": object(),
        "holdout_data": {},
    }

    with pytest.raises(RuntimeError, match="Upload failed"):
        save_experiment_with_artifacts(experiment, result)

    assert len(uploaded_keys) == 2
    assert len(cleanup_calls) == 3


def test_database_failure_cleans_up_artifacts(monkeypatch):
    from routes.models import save_experiment_with_artifacts

    uploaded_keys = []
    cleanup_calls = []

    monkeypatch.setattr(
        "routes.models.serialize_artifact",
        lambda data: b"artifact",
    )
    monkeypatch.setattr(
        "routes.models.upload_file",
        lambda data, key, content_type="application/octet-stream": (
            uploaded_keys.append(key)
        ),
    )
    monkeypatch.setattr(
        "routes.models.delete_files",
        lambda keys: cleanup_calls.extend(keys),
    )
    monkeypatch.setattr(
        "routes.models.save_experiment",
        lambda experiment: (_ for _ in ()).throw(RuntimeError("Database save failed")),
    )

    experiment = {"_id": "test-exp", "user_id": "test-user"}
    result = {
        "task_type": "classification",
        "model": "Logistic Regression",
        "target_column": "target",
        "feature_count": 3,
        "metrics": {"accuracy": 0.9},
        "fitted_pipeline": object(),
        "holdout_data": {},
    }

    with pytest.raises(RuntimeError, match="Database save failed"):
        save_experiment_with_artifacts(experiment, result)

    assert len(uploaded_keys) == 3
    assert len(cleanup_calls) == 3


def test_delete_experiment_cleans_up_artifacts(monkeypatch):
    experiment = {
        "_id": "test-experiment-id",
        "user_id": "test-user-id",
        "artifacts": {
            "model_key": "users/test-user-id/experiments/test-experiment-id/model.joblib",
            "holdout_key": "users/test-user-id/experiments/test-experiment-id/holdout.joblib",
            "evaluation_key": "users/test-user-id/experiments/test-experiment-id/evaluation.json",
        },
    }

    deleted_keys = []

    monkeypatch.setattr(
        "routes.experiments.mark_experiment_deletion_pending",
        lambda experiment_id, user_id: experiment,
    )

    monkeypatch.setattr(
        "routes.experiments.delete_files",
        lambda keys: deleted_keys.extend(keys),
    )

    monkeypatch.setattr(
        "routes.experiments.finalize_experiment_deletion",
        lambda experiment_id, user_id: SimpleNamespace(deleted_count=1),
    )

    response = client.delete("/api/experiments/test-experiment-id")

    assert response.status_code == 200
    assert response.json()["message"] == "Experiment deleted successfully."
    assert len(deleted_keys) == 3
    assert "model.joblib" in deleted_keys[0]
    assert "holdout.joblib" in deleted_keys[1]
    assert "evaluation.json" in deleted_keys[2]


def test_delete_experiment_not_found(monkeypatch):
    monkeypatch.setattr(
        "routes.experiments.mark_experiment_deletion_pending",
        lambda experiment_id, user_id: None,
    )

    response = client.delete("/api/experiments/nonexistent-id")

    assert response.status_code == 404
    assert response.json()["detail"] == "Experiment not found."


def test_evaluate_classification_endpoint(monkeypatch):
    experiment = {
        "_id": "test-experiment-id",
        "user_id": "test-user-id",
        "task_type": "classification",
        "model": "Logistic Regression",
        "metrics": {"accuracy": 0.9},
        "artifacts": {
            "model_key": (
                "users/test-user-id/experiments/" "test-experiment-id/model.joblib"
            ),
            "holdout_key": (
                "users/test-user-id/experiments/" "test-experiment-id/holdout.joblib"
            ),
            "evaluation_key": (
                "users/test-user-id/experiments/" "test-experiment-id/evaluation.json"
            ),
        },
    }

    holdout = {"X_test": pd.DataFrame({"age": [20, 30]}), "y_test": pd.Series([0, 1])}
    pipeline = object()
    cached_data = {
        "experiment_id": "test-experiment-id",
        "task_type": "classification",
        "metrics": {"accuracy": 0.9},
        "sklearn_version": "1.9.1",
    }
    uploaded_data = {}

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.download_file",
        lambda key: (
            b'{"experiment_id":"test-experiment-id",'
            b'"task_type":"classification",'
            b'"metrics":{"accuracy":0.9},'
            b'"sklearn_version":"1.9.1"}'
            if key.endswith("evaluation.json")
            else b"model" if key.endswith("model.joblib") else b"holdout"
        ),
    )
    monkeypatch.setattr(
        "routes.experiments.deserialize_artifact",
        lambda data: pipeline if data == b"model" else holdout,
    )
    monkeypatch.setattr(
        "routes.experiments.evaluate_classification",
        lambda data: {"confusion_matrix": {"values": [[1, 0], [0, 1]]}},
    )
    monkeypatch.setattr(
        "routes.experiments.calculate_feature_importance",
        lambda *args: [{"feature": "age", "importance_mean": 0.5}],
    )

    def mock_upload(data, key, content_type="application/octet-stream"):
        uploaded_data["key"] = key
        uploaded_data["content_type"] = content_type
        uploaded_data["data"] = data

    monkeypatch.setattr("routes.experiments.upload_file", mock_upload)

    response = client.get("/api/experiments/test-experiment-id/evaluation")

    assert response.status_code == 200

    result = response.json()

    assert result["experiment_id"] == "test-experiment-id"
    assert result["task_type"] == "classification"
    assert result["model"] == "Logistic Regression"
    assert result["evaluation"]["confusion_matrix"]["values"] == [
        [1, 0],
        [0, 1],
    ]
    assert result["feature_importance"][0]["feature"] == "age"
    assert result["metrics"]["accuracy"] == 0.9

    assert uploaded_data["key"].endswith("evaluation.json")
    assert uploaded_data["content_type"] == "application/json"

    saved_cache = json.loads(uploaded_data["data"])
    assert saved_cache["evaluation"]["confusion_matrix"]["values"] == [
        [1, 0],
        [0, 1],
    ]
    assert saved_cache["feature_importance"][0]["feature"] == "age"
    assert saved_cache["sklearn_version"] == "1.9.1"


def test_evaluate_regression_endpoint(monkeypatch):
    experiment = {
        "_id": "test-experiment-id",
        "task_type": "regression",
        "model": "Linear Regression",
        "metrics": {"r2": 0.95},
        "artifacts": {
            "model_key": "users/test-user-id/experiments/test-experiment-id/model.joblib",
            "holdout_key": "users/test-user-id/experiments/test-experiment-id/holdout.joblib",
            "evaluation_key": "users/test-user-id/experiments/test-experiment-id/evaluation.json",
        },
    }

    holdout = {
        "X_test": pd.DataFrame({"area": [1000, 1200, 1500]}),
        "y_test": pd.Series([200000, 240000, 300000]),
    }
    pipeline = object()
    uploaded_data = {}

    cached_data = {
        "experiment_id": "test-experiment-id",
        "task_type": "regression",
        "model": "Linear Regression",
        "target_column": "price",
        "feature_count": 1,
        "metrics": {"r2": 0.95},
        "sklearn_version": "1.9.1",
    }

    evaluation = {
        "actual_vs_predicted": [
            {"actual": 200000, "predicted": 205000},
            {"actual": 240000, "predicted": 238000},
        ],
        "residuals": [5000, -2000],
    }

    feature_importance = [{"feature": "area", "importance": 0.95}]

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )

    monkeypatch.setattr(
        "routes.experiments.download_file",
        lambda key: (
            json.dumps(cached_data).encode("utf-8")
            if key.endswith("evaluation.json")
            else b"model" if key.endswith("model.joblib") else b"holdout"
        ),
    )

    monkeypatch.setattr(
        "routes.experiments.deserialize_artifact",
        lambda data: pipeline if data == b"model" else holdout,
    )

    monkeypatch.setattr(
        "routes.experiments.evaluate_regression",
        lambda data: evaluation,
    )

    monkeypatch.setattr(
        "routes.experiments.calculate_feature_importance",
        lambda *args, **kwargs: feature_importance,
    )

    def mock_upload(data, key, content_type="application/octet-stream"):
        uploaded_data["key"] = key
        uploaded_data["content_type"] = content_type
        uploaded_data["data"] = data

    monkeypatch.setattr(
        "routes.experiments.upload_file",
        mock_upload,
    )

    response = client.get("/api/experiments/test-experiment-id/evaluation")

    assert response.status_code == 200

    result = response.json()

    assert result["experiment_id"] == "test-experiment-id"
    assert result["task_type"] == "regression"
    assert result["model"] == "Linear Regression"
    assert result["metrics"] == {"r2": 0.95}
    assert result["evaluation"] == evaluation
    assert result["feature_importance"] == feature_importance

    assert uploaded_data["key"].endswith("evaluation.json")
    assert uploaded_data["content_type"] == "application/json"

    saved_cache = json.loads(uploaded_data["data"])

    assert saved_cache["evaluation"] == evaluation
    assert saved_cache["feature_importance"] == feature_importance
    assert saved_cache["sklearn_version"] == "1.9.1"


def test_evaluate_experiment_not_found(monkeypatch):
    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: None,
    )

    response = client.get("/api/experiments/nonexistent-id/evaluation")

    assert response.status_code == 404
    assert response.json()["detail"] == "Experiment not found."


def test_evaluate_experiment_without_artifacts(monkeypatch):
    experiment = {
        "_id": "test-experiment-id",
        "task_type": "classification",
        "model": "Logistic Regression",
        "metrics": {"accuracy": 0.9},
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )

    response = client.get("/api/experiments/test-experiment-id/evaluation")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Evaluation artifacts are not available for this experiment."
    )


def test_evaluate_experiment_uses_cached_results(monkeypatch):
    experiment = {
        "_id": "test-experiment-id",
        "task_type": "classification",
        "model": "Logistic Regression",
        "metrics": {"accuracy": 0.95},
        "artifacts": {
            "model_key": "users/test-user-id/experiments/test-experiment-id/model.joblib",
            "holdout_key": "users/test-user-id/experiments/test-experiment-id/holdout.joblib",
            "evaluation_key": "users/test-user-id/experiments/test-experiment-id/evaluation.json",
        },
    }

    cached_data = {
        "experiment_id": "test-experiment-id",
        "task_type": "classification",
        "metrics": {"accuracy": 0.95},
        "sklearn_version": "1.9.1",
        "evaluation": {
            "confusion_matrix": {
                "labels": [0, 1],
                "values": [[10, 1], [2, 12]],
            }
        },
        "feature_importance": [{"feature": "age", "importance": 0.85}],
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )

    monkeypatch.setattr(
        "routes.experiments.download_file",
        lambda key: json.dumps(cached_data).encode("utf-8"),
    )

    def unexpected_call(*args, **kwargs):
        pytest.fail("Cached evaluation should not recalculate or reload artifacts.")

    monkeypatch.setattr(
        "routes.experiments.load_experiment_artifacts",
        unexpected_call,
    )
    monkeypatch.setattr(
        "routes.experiments.evaluate_classification",
        unexpected_call,
    )
    monkeypatch.setattr(
        "routes.experiments.calculate_feature_importance",
        unexpected_call,
    )
    monkeypatch.setattr(
        "routes.experiments.upload_file",
        unexpected_call,
    )

    response = client.get("/api/experiments/test-experiment-id/evaluation")

    assert response.status_code == 200

    result = response.json()

    assert result["evaluation"] == cached_data["evaluation"]
    assert result["feature_importance"] == cached_data["feature_importance"]
    assert result["metrics"] == {"accuracy": 0.95}
