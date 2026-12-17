import json

from tests.support import client


def test_tune_endpoint_grid_search_saves_experiment(monkeypatch):
    saved_experiment = {}

    monkeypatch.setattr(
        "routes.models.save_experiment",
        lambda experiment: saved_experiment.update(experiment),
    )

    tuning = {
        "model_type": "logistic_regression",
        "search_method": "grid",
        "param_grid": {
            "model__C": [0.1, 1.0, 10.0],
        },
        "cv": 3,
        "scoring": "accuracy",
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "test_size": "0.2",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["model"] == "Logistic Regression"
    assert result["search_method"] == "grid"
    assert result["cv"] == 3
    assert result["scoring"] == "accuracy"
    assert "model__C" in result["best_params"]
    assert isinstance(result["best_cv_score"], float)
    assert "accuracy" in result["metrics"]

    assert saved_experiment["model_type"] == "logistic_regression"
    assert saved_experiment["search_method"] == "grid"
    assert saved_experiment["best_params"] == result["best_params"]
    assert saved_experiment["best_cv_score"] == result["best_cv_score"]
    assert "preprocessing_config" in saved_experiment
    assert "tuning_config" in saved_experiment

    assert "artifacts" in saved_experiment
    assert saved_experiment["artifacts"]["model_key"].endswith("/model.joblib")
    assert saved_experiment["artifacts"]["holdout_key"].endswith("/holdout.joblib")
    assert saved_experiment["artifacts"]["evaluation_key"].endswith("/evaluation.json")
    assert saved_experiment["artifacts"]["sklearn_version"]
    assert saved_experiment["artifacts"]["model_key"].startswith(
        f"users/{saved_experiment['user_id']}/experiments/{saved_experiment['_id']}/"
    )


def test_tune_endpoint_randomized_search_regression(monkeypatch):
    monkeypatch.setattr(
        "routes.models.save_experiment",
        lambda experiment: None,
    )

    tuning = {
        "model_type": "random_forest_regressor",
        "search_method": "randomized",
        "param_grid": {
            "model__n_estimators": [10, 20],
            "model__max_depth": [None, 3, 5],
        },
        "cv": 3,
        "n_iter": 4,
        "scoring": "auto",
        "random_state": 42,
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "salary",
            "task_type": "regression",
            "test_size": "0.2",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["model"] == "Random Forest Regressor"
    assert result["search_method"] == "randomized"
    assert result["scoring"] == "neg_root_mean_squared_error"
    assert result["best_cv_score"] <= 0
    assert "mae" in result["metrics"]
    assert "rmse" in result["metrics"]
    assert "r2" in result["metrics"]


def test_tune_endpoint_rejects_incompatible_model():
    tuning = {
        "model_type": "random_forest_regressor",
        "search_method": "grid",
        "param_grid": {
            "model__n_estimators": [10, 20],
        },
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 400
    assert "not compatible" in response.json()["detail"]


def test_tune_endpoint_rejects_unsupported_hyperparameter():
    tuning = {
        "model_type": "logistic_regression",
        "search_method": "grid",
        "param_grid": {
            "model__n_estimators": [10, 20],
        },
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 400
    assert "not supported" in response.json()["detail"]


def test_tune_endpoint_rejects_invalid_cv():
    tuning = {
        "model_type": "logistic_regression",
        "search_method": "grid",
        "param_grid": {
            "model__C": [0.1, 1.0],
        },
        "cv": 6,
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 422


def test_tune_endpoint_rejects_oversized_search_space():
    tuning = {
        "model_type": "logistic_regression",
        "search_method": "grid",
        "param_grid": {
            "model__C": [value / 10 for value in range(1, 1002)],
        },
        "cv": 3,
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 400
    assert "too large" in response.json()["detail"]


def test_tune_endpoint_handles_boolean_features_with_missing_values(monkeypatch):
    monkeypatch.setattr(
        "routes.models.save_experiment",
        lambda experiment: None,
    )

    tuning = {
        "model_type": "logistic_regression",
        "search_method": "grid",
        "param_grid": {
            "model__C": [0.1, 1.0],
        },
        "cv": 3,
        "scoring": "accuracy",
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "test_size": "0.2",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 200
    result = response.json()

    assert result["model"] == "Logistic Regression"
    assert result["search_method"] == "grid"
    assert "accuracy" in result["metrics"]


def test_tune_endpoint_handles_boolean_features(monkeypatch):
    sample_csv = b"is_member,age,purchased\n" + b"".join(
        f"{str(i % 2 == 0)},{20 + i},{i % 2}\n".encode() for i in range(30)
    )

    monkeypatch.setattr(
        "routes.models.download_file",
        lambda storage_key: sample_csv,
    )
    monkeypatch.setattr(
        "routes.models.save_experiment",
        lambda experiment: None,
    )

    tuning = {
        "model_type": "logistic_regression",
        "search_method": "grid",
        "param_grid": {
            "model__C": [0.1, 1.0],
        },
        "cv": 3,
        "scoring": "accuracy",
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "test_size": "0.2",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 200
    result = response.json()

    assert result["model"] == "Logistic Regression"
    assert result["search_method"] == "grid"
    assert "accuracy" in result["metrics"]
