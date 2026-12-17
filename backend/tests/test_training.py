import json
from datetime import UTC, datetime

import pandas as pd
import pytest
from fastapi import HTTPException
from schemas.preprocessing import DuplicatesConfig, PreprocessingConfig
from training import train_baseline_model

from tests.support import client


def test_train_baseline_classification():
    df = pd.DataFrame(
        {
            "age": range(20, 40),
            "salary": range(30000, 50000, 1000),
            "purchased": [0, 1] * 10,
        }
    )

    result = train_baseline_model(
        df=df,
        target_column="purchased",
        task_type="classification",
    )

    assert result["task_type"] == "classification"
    assert result["model"] == "Logistic Regression"
    assert result["target_column"] == "purchased"
    assert result["train_rows"] + result["test_rows"] == 20
    assert "accuracy" in result["metrics"]
    assert "f1_weighted" in result["metrics"]


def test_train_baseline_regression():
    df = pd.DataFrame(
        {
            "size": range(1, 21),
            "bedrooms": [2, 3, 4, 2, 3] * 4,
            "price": [100, 150, 200, 120, 170] * 4,
        }
    )

    result = train_baseline_model(
        df=df,
        target_column="price",
        task_type="regression",
    )

    assert result["task_type"] == "regression"
    assert result["model"] == "Linear Regression"
    assert result["target_column"] == "price"
    assert "mae" in result["metrics"]
    assert "rmse" in result["metrics"]
    assert "r2" in result["metrics"]


def test_train_baseline_rejects_missing_target():
    df = pd.DataFrame(
        {
            "feature": range(10),
            "label": [0, 1] * 5,
        }
    )

    with pytest.raises(HTTPException) as exc:
        train_baseline_model(
            df=df,
            target_column="missing",
            task_type="classification",
        )

    assert exc.value.status_code == 400


def test_train_baseline_rejects_invalid_task():
    df = pd.DataFrame(
        {
            "feature": range(10),
            "label": [0, 1] * 5,
        }
    )

    with pytest.raises(HTTPException) as exc:
        train_baseline_model(
            df=df,
            target_column="label",
            task_type="clustering",
        )

    assert exc.value.status_code == 400


def test_train_endpoint_classification():
    "age,salary,purchased\n" + "".join(
        f"{age},{30000 + (age - 20) * 1000},{age % 2}\n" for age in range(20, 40)
    )

    response = client.post(
        "/api/models/train",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "test_size": "0.2",
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["model"] == "Logistic Regression"
    assert result["target_column"] == "purchased"
    assert "accuracy" in result["metrics"]


def test_train_endpoint_rejects_missing_target():
    "age,purchased\n" + "".join(f"{age},{age % 2}\n" for age in range(20))

    response = client.post(
        "/api/models/train",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "missing",
            "task_type": "classification",
        },
    )

    assert response.status_code == 400
    assert "does not exist" in response.json()["detail"]


def test_training_with_custom_preprocessing():
    from schemas.preprocessing import PreprocessingConfig
    from training import train_baseline_model

    df = pd.DataFrame(
        {
            "age": [20, 25, None, 30, 35, 40, 45, 50, 55, 60, 65, 70],
            "salary": [
                30000,
                40000,
                45000,
                None,
                60000,
                65000,
                70000,
                75000,
                80000,
                85000,
                90000,
                95000,
            ],
            "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
        }
    )

    config = PreprocessingConfig(
        missing_values={
            "numeric_strategy": "mean",
        },
        duplicates={
            "remove": False,
        },
    )

    result = train_baseline_model(
        df=df,
        target_column="target",
        task_type="classification",
        preprocessing_config=config,
    )

    assert result["task_type"] == "classification"
    assert result["duplicates_removed"] == 0
    assert "accuracy" in result["metrics"]


def test_training_removes_duplicates():
    from schemas.preprocessing import PreprocessingConfig
    from training import train_baseline_model

    df = pd.DataFrame(
        {
            "age": [20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 70],
            "salary": [
                30000,
                40000,
                45000,
                50000,
                60000,
                65000,
                70000,
                75000,
                80000,
                85000,
                90000,
                90000,
            ],
            "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 0],
        }
    )

    result = train_baseline_model(
        df=df,
        target_column="target",
        task_type="classification",
        preprocessing_config=PreprocessingConfig(),
    )

    assert result["duplicates_removed"] == 1
    assert (
        result["train_rows"] + result["test_rows"] == 12 - result["duplicates_removed"]
    )
    assert len(df) == 12


def test_training_with_ordinal_encoding():
    from schemas.preprocessing import PreprocessingConfig
    from training import train_baseline_model

    df = pd.DataFrame(
        {
            "age": [20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75],
            "city": [
                "Delhi",
                "Mumbai",
                "Pune",
                "Delhi",
                "Mumbai",
                "Pune",
                "Delhi",
                "Mumbai",
                "Pune",
                "Delhi",
                "Mumbai",
                "Pune",
            ],
            "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
        }
    )

    config = PreprocessingConfig(
        duplicates={"remove": False},
        encoding={"categorical_strategy": "ordinal"},
    )

    result = train_baseline_model(
        df=df,
        target_column="target",
        task_type="classification",
        preprocessing_config=config,
    )

    assert result["task_type"] == "classification"
    assert "accuracy" in result["metrics"]


def test_training_with_minmax_scaling():
    from schemas.preprocessing import PreprocessingConfig
    from training import train_baseline_model

    df = pd.DataFrame(
        {
            "age": [20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75],
            "salary": [
                20000,
                25000,
                30000,
                35000,
                40000,
                45000,
                50000,
                55000,
                60000,
                65000,
                70000,
                75000,
            ],
            "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
        }
    )

    config = PreprocessingConfig(
        duplicates={"remove": False},
        scaling={"numeric_strategy": "minmax"},
    )

    result = train_baseline_model(
        df=df,
        target_column="target",
        task_type="classification",
        preprocessing_config=config,
    )

    assert result["task_type"] == "classification"
    assert "accuracy" in result["metrics"]


def test_train_endpoint_with_custom_preprocessing():
    preprocessing = {
        "missing_values": {
            "numeric_strategy": "mean",
            "categorical_strategy": "most_frequent",
        },
        "duplicates": {"remove": True},
        "encoding": {"categorical_strategy": "one_hot"},
        "scaling": {"numeric_strategy": "minmax"},
        "outliers": {"method": "iqr", "factor": 1.5},
        "feature_selection": {"method": "select_k_best", "k": 2},
    }

    response = client.post(
        "/api/models/train",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "test_size": "0.2",
            "preprocessing": json.dumps(preprocessing),
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["model"] == "Logistic Regression"
    assert "accuracy" in result["metrics"]


def test_train_endpoint_rejects_invalid_preprocessing():
    preprocessing = {
        "encoding": {
            "categorical_strategy": "invalid_strategy",
        }
    }

    response = client.post(
        "/api/models/train",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "preprocessing": json.dumps(preprocessing),
        },
    )

    assert response.status_code == 422


def test_experiment_detail_returns_preprocessing_config(monkeypatch):
    class MockFeatureCleaner:
        columns_ = ["age", "income"]  # noqa: RUF012

    class MockPreprocessor:
        transformers_ = [  # noqa: RUF012
            ("numeric", None, ["age"]),
            ("categorical", None, ["income"]),
        ]

    class MockPipeline:
        named_steps = {  # noqa: RUF012
            "feature_cleaner": MockFeatureCleaner(),
            "preprocessor": MockPreprocessor(),
        }

    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: MockPipeline(),
    )
    preprocessing_config = {
        "missing_values": {
            "numeric_strategy": "mean",
            "categorical_strategy": "most_frequent",
            "numeric_fill_value": 0,
            "categorical_fill_value": "Unknown",
        },
        "duplicates": {"remove": True},
        "encoding": {"categorical_strategy": "one_hot"},
        "scaling": {"numeric_strategy": "minmax"},
        "outliers": {"method": "iqr", "factor": 1.5},
        "feature_selection": {"method": "select_k_best", "k": 2},
    }

    experiment = {
        "_id": "test-experiment-id",
        "dataset_id": "test-dataset-id",
        "dataset_filename": "customers.csv",
        "task_type": "classification",
        "model": "Logistic Regression",
        "target_column": "purchased",
        "test_size": 0.2,
        "random_state": 42,
        "train_rows": 16,
        "test_rows": 4,
        "feature_count": 2,
        "metrics": {"accuracy": 0.75},
        "preprocessing_config": preprocessing_config,
        "duplicates_removed": 2,
        "created_at": datetime.now(UTC),
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )

    response = client.get("/api/experiments/test-experiment-id")

    assert response.status_code == 200

    result = response.json()

    assert result["preprocessing_config"] == preprocessing_config
    assert result["duplicates_removed"] == 2

    assert response.json()["feature_schema"] == [
        {"name": "age", "type": "numeric"},
        {"name": "income", "type": "categorical"},
    ]


def test_train_endpoint_saves_preprocessing_config(monkeypatch):
    preprocessing = {
        "missing_values": {
            "numeric_strategy": "mean",
            "categorical_strategy": "most_frequent",
        },
        "duplicates": {"remove": True},
        "encoding": {"categorical_strategy": "one_hot"},
        "scaling": {"numeric_strategy": "minmax"},
        "outliers": {"method": "iqr", "factor": 1.5},
        "feature_selection": {"method": "select_k_best", "k": 2},
    }

    saved_experiment = {}

    monkeypatch.setattr(
        "routes.models.save_experiment",
        lambda experiment: saved_experiment.update(experiment),
    )

    response = client.post(
        "/api/models/train",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "test_size": "0.2",
            "preprocessing": json.dumps(preprocessing),
        },
    )

    assert response.status_code == 200
    assert saved_experiment["preprocessing_config"]["encoding"] == {
        "categorical_strategy": "one_hot"
    }
    assert saved_experiment["preprocessing_config"]["scaling"] == {
        "numeric_strategy": "minmax"
    }
    assert saved_experiment["preprocessing_config"]["feature_selection"] == {
        "method": "select_k_best",
        "k": 2,
    }
    assert "duplicates_removed" in saved_experiment

    assert "artifacts" in saved_experiment
    assert saved_experiment["artifacts"]["model_key"].endswith("/model.joblib")
    assert saved_experiment["artifacts"]["holdout_key"].endswith("/holdout.joblib")
    assert saved_experiment["artifacts"]["evaluation_key"].endswith("/evaluation.json")
    assert saved_experiment["artifacts"]["sklearn_version"]
    assert saved_experiment["artifacts"]["model_key"].startswith(
        f"users/{saved_experiment['user_id']}/experiments/{saved_experiment['_id']}/"
    )


def test_training_drops_all_null_and_constant_features():
    df = pd.DataFrame(
        {
            "age": list(range(20, 40)),
            "all_null": [None] * 20,
            "constant": [5] * 20,
            "purchased": [i % 2 for i in range(20)],
        }
    )

    result = train_baseline_model(
        df=df,
        target_column="purchased",
        task_type="classification",
        preprocessing_config=PreprocessingConfig(),
    )

    assert result["feature_count"] == 1
    assert result["train_rows"] + result["test_rows"] == 20


def test_training_handles_unseen_categories():
    df = pd.DataFrame(
        {
            "category": ["A"] * 15 + ["B"] * 4 + ["C"],
            "value": list(range(20)),
            "target": [i % 2 for i in range(20)],
        }
    )

    result = train_baseline_model(
        df=df,
        target_column="target",
        task_type="classification",
        preprocessing_config=PreprocessingConfig(),
    )

    assert result["train_rows"] + result["test_rows"] == 20
    assert result["feature_count"] > 0
    assert result["metrics"]["accuracy"] is not None


def test_training_preserves_duplicates_when_disabled():
    df = pd.DataFrame(
        {
            "age": [20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 30],
            "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 0],
        }
    )

    config = PreprocessingConfig(duplicates=DuplicatesConfig(remove=False))

    result = train_baseline_model(
        df=df,
        target_column="target",
        task_type="classification",
        preprocessing_config=config,
    )

    assert result["duplicates_removed"] == 0
    assert result["train_rows"] + result["test_rows"] == 12


def test_training_handles_boolean_features_with_missing_values():
    df = pd.DataFrame(
        {
            "is_member": pd.Series(
                [True, False, pd.NA, True, False] * 4,
                dtype="boolean",
            ),
            "age": list(range(20, 40)),
            "target": [0, 1] * 10,
        }
    )

    result = train_baseline_model(
        df=df,
        target_column="target",
        task_type="classification",
        preprocessing_config=PreprocessingConfig(),
    )

    assert result["task_type"] == "classification"
    assert result["feature_count"] == 2
    assert result["train_rows"] + result["test_rows"] == 20
    assert "accuracy" in result["metrics"]
