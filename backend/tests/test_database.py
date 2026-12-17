from uuid import uuid4

import pytest

from database import (
    datasets_collection,
    delete_user_dataset,
    delete_user_experiment,
    finalize_dataset_deletion,
    finalize_experiment_deletion,
    get_user_dataset,
    get_user_datasets,
    get_user_experiment,
    get_user_experiments,
    mark_dataset_deletion_pending,
    mark_experiment_deletion_pending,
    save_dataset,
    save_experiment,
)

pytestmark = pytest.mark.integration


def test_dataset_operations():
    user_id = "test_user_123"
    dataset_id = str(uuid4())

    dataset = {
        "_id": dataset_id,
        "user_id": user_id,
        "filename": "test.csv",
        "rows": 10,
        "columns": 3,
        "file_size": 1024,
    }

    try:
        save_dataset(dataset)

        result = get_user_dataset(dataset_id, user_id)

        direct_result = datasets_collection.find_one(
            {"_id": dataset_id, "user_id": user_id}
        )

        assert result is not None, "get_user_dataset returned None"
        assert result["filename"] == "test.csv"
        assert direct_result is not None

        results = get_user_datasets(user_id)

        assert any(item["_id"] == dataset_id for item in results)

        wrong_user = get_user_dataset(dataset_id, "another_user")

        assert wrong_user is None

        wrong_user_pending = mark_dataset_deletion_pending(
            dataset_id,
            "another_user",
        )
        assert wrong_user_pending is None

        wrong_user_finalization = finalize_dataset_deletion(
            dataset_id,
            "another_user",
        )
        assert wrong_user_finalization.deleted_count == 0

        pending_dataset = mark_dataset_deletion_pending(dataset_id, user_id)

        assert pending_dataset is not None
        assert pending_dataset["deletion_pending"] is True

        results = get_user_datasets(user_id)
        assert not any(item["_id"] == dataset_id for item in results)

        deletion_result = finalize_dataset_deletion(dataset_id, user_id)
        assert deletion_result.deleted_count == 1

        assert get_user_dataset(dataset_id, user_id) is None
    finally:
        delete_user_dataset(dataset_id, user_id)


def test_experiment_deletion_operations():
    user_id = "test_user_123"
    experiment_id = str(uuid4())

    experiment = {
        "_id": experiment_id,
        "user_id": user_id,
        "model_type": "Logistic Regression",
        "task_type": "classification",
    }

    try:
        save_experiment(experiment)

        # Verify retrieval and ownership
        result = get_user_experiment(experiment_id, user_id)
        assert result is not None

        wrong_user = get_user_experiment(experiment_id, "another_user")
        assert wrong_user is None

        # Another user cannot mark or finalize deletion
        wrong_user_pending = mark_experiment_deletion_pending(
            experiment_id,
            "another_user",
        )
        assert wrong_user_pending is None

        wrong_user_finalization = finalize_experiment_deletion(
            experiment_id,
            "another_user",
        )
        assert wrong_user_finalization.deleted_count == 0

        # Owner marks experiment for deletion
        pending_experiment = mark_experiment_deletion_pending(
            experiment_id,
            user_id,
        )
        assert pending_experiment is not None
        assert pending_experiment["deletion_pending"] is True

        # Pending experiments should be hidden from listings
        results = get_user_experiments(user_id)
        assert not any(item["_id"] == experiment_id for item in results)

        # Owner finalizes deletion
        deletion_result = finalize_experiment_deletion(
            experiment_id,
            user_id,
        )
        assert deletion_result.deleted_count == 1

        assert get_user_experiment(experiment_id, user_id) is None

    finally:
        delete_user_experiment(experiment_id, user_id)
