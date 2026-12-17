import io
import zipfile

import joblib
import pandas as pd
import pytest
from training import train_baseline_model

from tests.support import client


def create_prediction_pipeline(task_type):
    if task_type == "classification":
        df = pd.DataFrame(
            {
                "age": range(20, 40),
                "salary": range(30000, 50000, 1000),
                "purchased": [0] * 10 + [1] * 10,
            }
        )
        result = train_baseline_model(
            df=df,
            target_column="purchased",
            task_type="classification",
        )
    else:
        df = pd.DataFrame(
            {
                "area": range(500, 2500, 100),
                "bedrooms": [2, 3, 4, 2, 3] * 4,
                "price": [100, 150, 200, 120, 170] * 4,
            }
        )
        result = train_baseline_model(
            df=df,
            target_column="price",
            task_type="regression",
        )

    return result["fitted_pipeline"]


def test_regression_prediction_endpoint(monkeypatch):
    pipeline = create_prediction_pipeline("regression")

    experiment = {
        "_id": "test-experiment-id",
        "task_type": "regression",
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict",
        json={
            "features": {
                "bedrooms": 3,
                "area": 1500,
            }
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["experiment_id"] == "test-experiment-id"
    assert result["task_type"] == "regression"
    assert isinstance(result["prediction"], (int, float))


def test_classification_prediction_endpoint(monkeypatch):
    pipeline = create_prediction_pipeline("classification")

    experiment = {
        "_id": "test-experiment-id",
        "task_type": "classification",
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict",
        json={
            "features": {
                "salary": 45000,
                "age": 35,
            }
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["experiment_id"] == "test-experiment-id"
    assert result["task_type"] == "classification"
    assert result["prediction"] in [0, 1]
    assert "prediction_probabilities" in result

    probabilities = result["prediction_probabilities"]

    assert len(probabilities) == 2
    assert sum(item["probability"] for item in probabilities) == pytest.approx(1.0)


def test_regression_batch_prediction_endpoint(monkeypatch):
    pipeline = create_prediction_pipeline("regression")

    experiment = {
        "_id": "test-experiment-id",
        "task_type": "regression",
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    csv_content = b"bedrooms,area\n" b"3,1500\n" b"4,2000\n"

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": ("input.csv", csv_content, "text/csv"),
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]

    result = pd.read_csv(pd.io.common.StringIO(response.text))

    assert list(result.columns) == [
        "area",
        "bedrooms",
        "prediction",
    ]
    assert len(result) == 2
    assert result["prediction"].notna().all()


def test_classification_batch_prediction_endpoint(monkeypatch):
    pipeline = create_prediction_pipeline("classification")

    experiment = {
        "_id": "test-experiment-id",
        "task_type": "classification",
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    csv_content = b"salary,age\n" b"45000,35\n" b"40000,30\n"

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": ("input.csv", csv_content, "text/csv"),
        },
    )

    assert response.status_code == 200

    result = pd.read_csv(pd.io.common.StringIO(response.text))

    assert len(result) == 2
    assert "prediction" in result.columns
    assert "probability_0" in result.columns
    assert "probability_1" in result.columns

    for _, row in result.iterrows():
        assert row["probability_0"] + row["probability_1"] == pytest.approx(1.0)


def test_classification_batch_prediction_rejects_probability_column_collision(
    monkeypatch,
):
    df = pd.DataFrame(
        {
            "probability_0": range(20),
            "salary": range(30000, 50000, 1000),
            "purchased": [0] * 10 + [1] * 10,
        }
    )

    result = train_baseline_model(
        df=df,
        target_column="purchased",
        task_type="classification",
    )
    pipeline = result["fitted_pipeline"]

    experiment = {
        "_id": "test-experiment-id",
        "task_type": "classification",
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    csv_content = b"probability_0,salary\n" b"5,45000\n" b"10,40000\n"

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": ("input.csv", csv_content, "text/csv"),
        },
    )

    assert response.status_code == 409
    assert "probability_0" in response.json()["detail"]


def test_batch_prediction_rejects_non_csv_file(monkeypatch):
    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={"file": ("input.txt", b"hello", "text/plain")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Please upload a CSV file."


def test_batch_prediction_rejects_missing_columns(monkeypatch):
    pipeline = create_prediction_pipeline("regression")

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={"file": ("input.csv", b"area\n1500\n", "text/csv")},
    )

    assert response.status_code == 422
    assert "bedrooms" in response.json()["detail"]["missing_features"]


def test_batch_prediction_rejects_unexpected_columns(monkeypatch):
    pipeline = create_prediction_pipeline("regression")

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": (
                "input.csv",
                b"area,bedrooms,extra\n1500,3,10\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 422
    assert "extra" in response.json()["detail"]["unexpected_features"]


def test_batch_prediction_rejects_duplicate_headers(monkeypatch):
    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": (
                "input.csv",
                b"area,bedrooms,area\n1500,3,1600\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == ("Duplicate column names are not allowed.")


def test_batch_prediction_rejects_empty_file(monkeypatch):
    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={"file": ("empty.csv", b"", "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "The uploaded CSV file is empty."


def test_batch_prediction_rejects_invalid_numeric_values(monkeypatch):
    pipeline = create_prediction_pipeline("regression")

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": (
                "input.csv",
                b"area,bedrooms\ninvalid,3\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 422
    assert "area" in response.json()["detail"]


def test_batch_prediction_experiment_not_found(monkeypatch):
    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: None,
    )

    response = client.post(
        "/api/experiments/missing-id/predict/batch",
        files={"file": ("input.csv", b"area,bedrooms\n1500,3\n", "text/csv")},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Experiment not found."


def test_batch_prediction_rejects_excessive_rows(monkeypatch):
    pipeline = create_prediction_pipeline("regression")

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )
    monkeypatch.setattr("routes.experiments.MAX_BATCH_ROWS", 1)

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": (
                "input.csv",
                b"area,bedrooms\n1500,3\n2000,4\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 413


def test_batch_prediction_rejects_malformed_csv(monkeypatch):
    pipeline = create_prediction_pipeline("regression")

    experiment = {
        "_id": "test-experiment-id",
        "task_type": "regression",
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    csv_content = b"area,bedrooms\n" b"1500,3\n" b'"2000,4\n'

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": ("input.csv", csv_content, "text/csv"),
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] in (
        "Invalid CSV file. Please upload a valid CSV.",
        "All CSV rows must have the same number of columns as the header.",
    )


def test_export_model_packages_loadable_model_and_sanitizes_filename(monkeypatch):
    pipeline = create_prediction_pipeline("classification")

    model_buffer = io.BytesIO()
    joblib.dump(pipeline, model_buffer)
    model_data = model_buffer.getvalue()

    experiment = {
        "_id": "test-experiment-id",
        "model_type": 'Random Forest/"Classifier',
        "artifacts": {
            "model_key": (
                "users/test-user-id/experiments/" "test-experiment-id/model.joblib"
            ),
        },
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.download_file",
        lambda object_key: model_data,
    )

    response = client.get("/api/experiments/test-experiment-id/export")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert response.headers["content-disposition"] == (
        'attachment; filename="random-forest--classifier.zip"'
    )

    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert set(archive.namelist()) == {
            "model.joblib",
            "preprocessing.py",
            "requirements.txt",
            "README.md",
        }

        assert archive.read("preprocessing.py")
        assert archive.read("requirements.txt")
        assert archive.read("README.md")

        exported_model = joblib.load(io.BytesIO(archive.read("model.joblib")))

        predictions = exported_model.predict(
            pd.DataFrame(
                {
                    "age": [35],
                    "salary": [45000],
                }
            )
        )

        assert len(predictions) == 1
        assert predictions[0] in [0, 1]
