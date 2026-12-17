from types import SimpleNamespace

from tests.support import client


def test_health_check():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_upload_rejects_non_csv_file():
    response = client.post(
        "/api/datasets/upload",
        files={"file": ("sample.txt", b"hello", "text/plain")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Only CSV files are allowed."


def test_upload_rejects_empty_file():
    response = client.post(
        "/api/datasets/upload",
        files={"file": ("empty.csv", b"", "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "The uploaded file is empty."


def test_upload_rejects_duplicate_column_names():
    csv_content = b"name,age,name\nAlice,20,Ali\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("duplicates.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == ("Duplicate column names are not allowed.")


def test_upload_rejects_missing_headers():
    csv_content = b",,\nAlice,20,hello\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("missing_headers.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == ("The CSV file must contain column headers.")


def test_upload_rejects_empty_column_name():
    csv_content = b"name,,age\nAlice,hello,20\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("empty_column.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Column names cannot be empty."


def test_upload_rejects_headers_without_data():
    csv_content = b"name,age\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("headers_only.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "The CSV file must contain at least one data row."
    )


def test_upload_rejects_malformed_csv():
    csv_content = b'name,age\n"Alice,20\n'

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("malformed.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == ("The CSV file is malformed or unreadable.")


def test_upload_accepts_valid_csv():
    csv_content = b"name,age,salary\nAlice,20,50000\nBob,25,60000\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("valid.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    assert response.json()["message"] == "CSV file validated successfully."


def test_upload_returns_correct_dataset_shape():
    csv_content = b"name,age\nAlice,20\nBob,25\nCharlie,30\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("dataset.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["rows"] == 3
    assert data["columns"] == 2
    assert data["dataset_summary"]["rows"] == 3
    assert data["dataset_summary"]["columns"] == 2


def test_upload_reports_missing_values():
    csv_content = (
        b"name,age,salary\n" b"Alice,20,50000\n" b"Bob,,60000\n" b"Charlie,30,\n"
    )

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("missing.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["total_missing"] == 2
    assert data["missing_by_column"]["age"] == 1
    assert data["missing_by_column"]["salary"] == 1
    assert data["dataset_summary"]["columns_with_missing_values"] == 2


def test_upload_reports_duplicate_rows():
    csv_content = b"name,age\n" b"Alice,20\n" b"Bob,25\n" b"Bob,25\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("duplicates.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["duplicate_rows"] == 1
    assert data["duplicate_percentage"] == 33.33
    assert data["dataset_summary"]["duplicate_rows"] == 1


def test_upload_returns_numeric_statistics():
    csv_content = b"name,age\nAlice,20\nBob,30\nCharlie,40\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("numeric.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["numeric_columns"] == ["age"]
    assert data["numeric_stats"]["age"]["mean"] == 30.0
    assert data["numeric_stats"]["age"]["median"] == 30.0
    assert data["numeric_stats"]["age"]["min"] == 20.0
    assert data["numeric_stats"]["age"]["max"] == 40.0


def test_upload_returns_column_types():
    csv_content = b"name,age\nAlice,20\nBob,30\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("types.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["column_types"]["name"] in ("object", "str", "string")
    assert data["column_types"]["age"] in ("int64", "int32")
    assert data["numeric_columns"] == ["age"]
    assert data["non_numeric_columns"] == ["name"]


def test_upload_detects_constant_columns():
    csv_content = (
        b"name,country,age\n"
        b"Alice,India,20\n"
        b"Bob,India,25\n"
        b"Charlie,India,30\n"
    )

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("constant.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["constant_columns"] == ["country"]
    assert data["dataset_summary"]["constant_columns_count"] == 1


def test_upload_detects_possible_id_columns():
    csv_content = b"customer_id,age\nC101,20\nC102,25\nC103,30\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("ids.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["possible_id_columns"] == ["customer_id", "age"]
    assert data["dataset_summary"]["possible_id_columns_count"] == 2


def test_upload_reports_unique_values():
    csv_content = b"city\nDelhi\nDelhi\nKanpur\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("unique.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["unique_values_by_column"]["city"] == 2


def test_upload_reports_missing_percentages():
    csv_content = b"name,age\nAlice,20\nBob,\nCharlie,30\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("percentages.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["missing_percentage"]["age"] == 33.33
    assert data["missing_percentage"]["name"] == 0.0


def test_upload_detects_empty_columns():
    csv_content = b"name,score\nAlice,\nBob,\nCharlie,\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("empty_columns.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["empty_columns"] == ["score"]
    assert data["dataset_summary"]["empty_columns_count"] == 1
    assert "score" in data["high_missing_columns"]


def test_upload_detects_mixed_type_columns():
    csv_content = b"name,age\nAlice,20\nBob,unknown\nCharlie,30\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("mixed.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert "age" in data["mixed_type_columns"]
    assert any(
        "age" in warning and "numeric and non-numeric" in warning
        for warning in data["dataset_warnings"]
    )


def test_upload_detects_high_cardinality_columns():
    csv_content = (
        b"customer_id,age\n" b"C101,20\n" b"C102,25\n" b"C103,30\n" b"C104,35\n"
    )

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("cardinality.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["dataset_summary"]["high_cardinality_columns_count"] == 2
    assert any(
        "customer_id" in warning and "high cardinality" in warning
        for warning in data["dataset_warnings"]
    )


def test_upload_returns_memory_usage_and_file_size():
    csv_content = b"name,age\nAlice,20\nBob,25\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("memory.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["size_bytes"] == len(csv_content)
    assert data["memory_usage_bytes"] > 0


def test_delete_dataset_also_deletes_associated_experiments(monkeypatch):
    from routes import datasets

    dataset = {
        "_id": "test-dataset-id",
        "user_id": "test-user-id",
        "storage_key": "users/test-user-id/dataset/test-dataset-id.csv",
    }

    experiment = {
        "_id": "test-experiment-id",
        "user_id": "test-user-id",
        "artifacts": {
            "model_key": "users/test-user-id/experiments/test-experiment-id/model.joblib",
            "holdout_key": "users/test-user-id/experiments/test-experiment-id/holdout.joblib",
            "evaluation_key": "users/test-user-id/experiments/test-experiment-id/evaluation.json",
        },
    }

    deleted_artifacts = []

    monkeypatch.setattr(
        datasets,
        "mark_dataset_deletion_pending",
        lambda dataset_id, user_id: dataset,
    )
    monkeypatch.setattr(
        datasets,
        "get_user_dataset_experiments",
        lambda dataset_id, user_id: [experiment],
    )
    monkeypatch.setattr(
        datasets,
        "mark_experiment_deletion_pending",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        datasets,
        "delete_files",
        lambda keys: deleted_artifacts.extend(keys),
    )
    monkeypatch.setattr(
        datasets,
        "finalize_experiment_deletion",
        lambda experiment_id, user_id: SimpleNamespace(deleted_count=1),
    )
    monkeypatch.setattr(
        datasets,
        "get_user_experiment",
        lambda experiment_id, user_id: None,
    )
    monkeypatch.setattr(
        datasets,
        "finalize_dataset_deletion",
        lambda dataset_id, user_id: SimpleNamespace(deleted_count=1),
    )

    response = client.delete("/api/datasets/test-dataset-id")

    assert response.status_code == 200
    assert response.json()["deleted_experiments"] == 1
    assert len(deleted_artifacts) == 3


def test_delete_dataset_preserves_dataset_when_experiment_artifact_deletion_fails(
    monkeypatch,
):
    from routes import datasets

    dataset = {
        "_id": "test-dataset-id",
        "user_id": "test-user-id",
        "storage_key": "users/test-user-id/dataset/test-dataset-id.csv",
    }

    experiment = {
        "_id": "test-experiment-id",
        "user_id": "test-user-id",
        "artifacts": {
            "model_key": "users/test-user-id/experiments/test-experiment-id/model.joblib",
            "holdout_key": "users/test-user-id/experiments/test-experiment-id/holdout.joblib",
            "evaluation_key": "users/test-user-id/experiments/test-experiment-id/evaluation.json",
        },
    }

    dataset_file_deleted = False
    experiment_finalized = False

    monkeypatch.setattr(
        datasets,
        "mark_dataset_deletion_pending",
        lambda dataset_id, user_id: dataset,
    )
    monkeypatch.setattr(
        datasets,
        "get_user_dataset_experiments",
        lambda dataset_id, user_id: [experiment],
    )
    monkeypatch.setattr(
        datasets,
        "mark_experiment_deletion_pending",
        lambda experiment_id, user_id: experiment,
    )

    def fail_artifact_deletion(keys):
        raise RuntimeError("R2 deletion failed")

    monkeypatch.setattr(datasets, "delete_files", fail_artifact_deletion)

    def delete_dataset_file(key):
        nonlocal dataset_file_deleted
        dataset_file_deleted = True

    monkeypatch.setattr(datasets, "delete_file", delete_dataset_file)

    def finalize_experiment(experiment_id, user_id):
        nonlocal experiment_finalized
        experiment_finalized = True
        return SimpleNamespace(deleted_count=1)

    monkeypatch.setattr(
        datasets,
        "finalize_experiment_deletion",
        finalize_experiment,
    )

    response = client.delete("/api/datasets/test-dataset-id")

    assert response.status_code == 502
    assert dataset_file_deleted is False
    assert experiment_finalized is False


def test_delete_dataset_preserves_dataset_when_experiment_finalization_fails(
    monkeypatch,
):
    from routes import datasets

    dataset = {
        "_id": "test-dataset-id",
        "user_id": "test-user-id",
        "storage_key": "users/test-user-id/dataset/test-dataset-id.csv",
    }

    experiment = {
        "_id": "test-experiment-id",
        "user_id": "test-user-id",
        "artifacts": {
            "model_key": "users/test-user-id/experiments/test-experiment-id/model.joblib",
            "holdout_key": "users/test-user-id/experiments/test-experiment-id/holdout.joblib",
            "evaluation_key": "users/test-user-id/experiments/test-experiment-id/evaluation.json",
        },
    }

    dataset_file_deleted = False

    monkeypatch.setattr(
        datasets,
        "mark_dataset_deletion_pending",
        lambda dataset_id, user_id: dataset,
    )
    monkeypatch.setattr(
        datasets,
        "get_user_dataset_experiments",
        lambda dataset_id, user_id: [experiment],
    )
    monkeypatch.setattr(
        datasets,
        "mark_experiment_deletion_pending",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(datasets, "delete_files", lambda keys: None)

    def fail_finalization(experiment_id, user_id):
        raise RuntimeError("MongoDB finalization failed")

    monkeypatch.setattr(
        datasets,
        "finalize_experiment_deletion",
        fail_finalization,
    )

    def delete_dataset_file(key):
        nonlocal dataset_file_deleted
        dataset_file_deleted = True

    monkeypatch.setattr(datasets, "delete_file", delete_dataset_file)

    response = client.delete("/api/datasets/test-dataset-id")

    assert response.status_code == 500
    assert dataset_file_deleted is False


def test_delete_dataset_can_be_retried_after_artifact_deletion_failure(
    monkeypatch,
):
    from routes import datasets

    dataset = {
        "_id": "test-dataset-id",
        "user_id": "test-user-id",
        "storage_key": "users/test-user-id/dataset/test-dataset-id.csv",
    }

    experiment = {
        "_id": "test-experiment-id",
        "user_id": "test-user-id",
        "artifacts": {
            "model_key": "users/test-user-id/experiments/test-experiment-id/model.joblib",
            "holdout_key": "users/test-user-id/experiments/test-experiment-id/holdout.joblib",
            "evaluation_key": "users/test-user-id/experiments/test-experiment-id/evaluation.json",
        },
    }

    artifact_attempts = 0
    experiment_exists = True
    dataset_file_deleted = False

    monkeypatch.setattr(
        datasets,
        "mark_dataset_deletion_pending",
        lambda dataset_id, user_id: dataset,
    )
    monkeypatch.setattr(
        datasets,
        "get_user_dataset_experiments",
        lambda dataset_id, user_id: [experiment] if experiment_exists else [],
    )
    monkeypatch.setattr(
        datasets,
        "mark_experiment_deletion_pending",
        lambda experiment_id, user_id: experiment if experiment_exists else None,
    )
    monkeypatch.setattr(
        datasets,
        "get_user_experiment",
        lambda experiment_id, user_id: experiment if experiment_exists else None,
    )

    def delete_artifacts(keys):
        nonlocal artifact_attempts
        artifact_attempts += 1

        if artifact_attempts == 1:
            raise RuntimeError("Temporary R2 failure")

    monkeypatch.setattr(datasets, "delete_files", delete_artifacts)

    def finalize_experiment(experiment_id, user_id):
        nonlocal experiment_exists
        experiment_exists = False
        return SimpleNamespace(deleted_count=1)

    monkeypatch.setattr(
        datasets,
        "finalize_experiment_deletion",
        finalize_experiment,
    )

    def delete_dataset_file(key):
        nonlocal dataset_file_deleted
        dataset_file_deleted = True

    monkeypatch.setattr(datasets, "delete_file", delete_dataset_file)
    monkeypatch.setattr(
        datasets,
        "finalize_dataset_deletion",
        lambda dataset_id, user_id: SimpleNamespace(deleted_count=1),
    )

    first_response = client.delete("/api/datasets/test-dataset-id")

    assert first_response.status_code == 502
    assert dataset_file_deleted is False

    second_response = client.delete("/api/datasets/test-dataset-id")

    assert second_response.status_code == 200
    assert second_response.json()["deleted_experiments"] == 1
    assert artifact_attempts == 2
    assert dataset_file_deleted is True
