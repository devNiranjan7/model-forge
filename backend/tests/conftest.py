import os

import pytest


@pytest.fixture(autouse=True)
def mock_dataset_storage(monkeypatch):
    sample_csv = b"age,salary,purchased\n" + b"".join(
        f"{age},{30000 + (age - 20) * 1000},{age % 2}\n".encode()
        for age in range(20, 40)
    )
    dataset = {
        "_id": "test-dataset-id",
        "user_id": "test-user-id",
        "filename": "customers.csv",
        "storage_key": "users/test-user-id/dataset/test-dataset-id.csv",
    }

    monkeypatch.setattr(
        "routes.datasets.upload_file",
        lambda file_data, object_key, content_type="application/octet-stream": None,
    )
    monkeypatch.setattr("routes.datasets.save_dataset", lambda dataset: dataset)
    monkeypatch.setattr("routes.datasets.delete_file", lambda object_key: None)
    monkeypatch.setattr("routes.models.download_file", lambda storage_key: sample_csv)
    monkeypatch.setattr(
        "routes.models.get_user_dataset",
        lambda dataset_id, user_id: {**dataset, "_id": dataset_id, "user_id": user_id},
    )
    monkeypatch.setattr(
        "routes.datasets.get_user_dataset",
        lambda dataset_id, user_id: {**dataset, "_id": dataset_id, "user_id": user_id},
    )
    monkeypatch.setattr(
        "routes.datasets.download_file",
        lambda storage_key: sample_csv,
    )
    monkeypatch.setattr(
        "routes.models.upload_file",
        lambda file_data, object_key, content_type="application/octet-stream": None,
    )
    monkeypatch.setattr("routes.models.delete_files", lambda object_keys: None)

    monkeypatch.setattr(
        "routes.models.begin_dataset_training",
        lambda dataset_id, user_id: {
            "dataset": {
                **dataset,
                "_id": dataset_id,
                "user_id": user_id,
            },
            "lease_id": "test-training-lease",
        },
    )

    monkeypatch.setattr(
        "routes.models.end_dataset_training",
        lambda dataset_id, user_id, lease_id: None,
    )

    monkeypatch.setattr(
        "routes.models.renew_dataset_training",
        lambda dataset_id, user_id, lease_id: type(
            "UpdateResult",
            (),
            {"matched_count": 1},
        )(),
    )


def pytest_collection_modifyitems(config, items):
    if os.getenv("RUN_INTEGRATION_TESTS") == "1":
        return

    skip_integration = pytest.mark.skip(
        reason="Set RUN_INTEGRATION_TESTS=1 to run tests that access real services."
    )
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip_integration)
