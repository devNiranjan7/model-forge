import io
import json
import logging
from datetime import UTC, datetime
from threading import Event, Thread
from uuid import uuid4

import pandas as pd
import sklearn
from artifacts import serialize_artifact
from auth import require_auth
from database import (
    begin_dataset_training,
    end_dataset_training,
    get_user_dataset,
    renew_dataset_training,
    save_experiment,
)
from fastapi import APIRouter, Depends, Form, HTTPException
from pydantic import ValidationError
from schemas.preprocessing import PreprocessingConfig
from schemas.tuning import TuningConfig
from storage import delete_files, download_file, upload_file
from training import train_baseline_model
from tuning import tune_model

router = APIRouter(prefix="/api/models", tags=["models"])
logger = logging.getLogger(__name__)


def acquire_dataset_training(
    dataset_id: str = Form(...),
    user_id: str = Depends(require_auth),
):
    training = begin_dataset_training(dataset_id, user_id)
    if not training:
        existing_dataset = get_user_dataset(dataset_id, user_id)
        if not existing_dataset:
            raise HTTPException(
                status_code=404,
                detail="Dataset not found.",
            )
        raise HTTPException(
            status_code=409,
            detail="Dataset is being deleted or training cannot start.",
        )
    dataset = training["dataset"]
    lease_id = training["lease_id"]
    stop_event = Event()
    lease_lost_event = Event()

    def renew_lease():
        while not stop_event.wait(300):
            try:
                result = renew_dataset_training(
                    dataset_id,
                    user_id,
                    lease_id,
                )
                if result.matched_count != 1:
                    logger.error(
                        "Training lease lost for dataset %s.",
                        dataset_id,
                    )
                    lease_lost_event.set()
                    return
            except Exception:
                logger.exception(
                    "Unable to renew training lease for dataset %s.",
                    dataset_id,
                )
                lease_lost_event.set()
                return

    dataset["_lease_lost_event"] = lease_lost_event
    heartbeat = Thread(target=renew_lease, daemon=True)
    heartbeat.start()
    try:
        yield dataset
    finally:
        stop_event.set()
        heartbeat.join()
        end_dataset_training(dataset_id, user_id, lease_id)


@router.post("/train")
def train_model(
    target_column: str = Form(...),
    task_type: str = Form(...),
    test_size: float = Form(0.2),
    preprocessing: str | None = Form(None),
    dataset: dict = Depends(acquire_dataset_training),  # noqa: B008
    user_id: str = Depends(require_auth),
):
    dataset_id = dataset["_id"]
    try:
        preprocessing_config = (
            PreprocessingConfig.model_validate_json(preprocessing)
            if preprocessing
            else PreprocessingConfig()
        )
    except ValidationError as error:
        raise HTTPException(
            status_code=422,
            detail=error.errors(),
        ) from error

    try:
        content = download_file(dataset["storage_key"])
        df = pd.read_csv(io.BytesIO(content))
    except Exception as error:
        raise HTTPException(
            status_code=500, detail="Unable to retrieve dataset file."
        ) from error

    result = train_baseline_model(
        df=df,
        target_column=target_column,
        task_type=task_type,
        test_size=test_size,
        preprocessing_config=preprocessing_config,
    )

    experiment_id = str(uuid4())
    created_at = datetime.now(UTC)
    experiment = {
        "_id": experiment_id,
        "user_id": user_id,
        "dataset_id": dataset_id,
        "dataset_filename": dataset["filename"],
        "task_type": result["task_type"],
        "model": result["model"],
        "target_column": result["target_column"],
        "test_size": test_size,
        "random_state": 42,
        "train_rows": result["train_rows"],
        "test_rows": result["test_rows"],
        "feature_count": result["feature_count"],
        "preprocessing_config": preprocessing_config.model_dump(),
        "duplicates_removed": result["duplicates_removed"],
        "metrics": result["metrics"],
        "created_at": created_at,
    }

    if dataset["_lease_lost_event"].is_set():
        raise HTTPException(
            status_code=409,
            detail="Training lease was lost. Please retry training.",
        )

    try:
        save_experiment_with_artifacts(experiment, result)
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Model trained, but unable to save experiment and artifacts.",
        ) from error

    response_result = {
        key: value
        for key, value in result.items()
        if key not in {"fitted_pipeline", "holdout_data"}
    }

    return {
        "message": "Model trained successfully",
        "experiment_id": experiment["_id"],
        "created_at": experiment["created_at"],
        **response_result,
    }


@router.post("/tune")
def tune_model_endpoint(
    target_column: str = Form(...),
    task_type: str = Form(...),
    test_size: float = Form(0.2),
    preprocessing: str | None = Form(None),
    tuning: str = Form(...),
    dataset: dict = Depends(acquire_dataset_training),  # noqa: B008
    user_id: str = Depends(require_auth),
):
    dataset_id = dataset["_id"]
    try:
        preprocessing_config = (
            PreprocessingConfig.model_validate_json(preprocessing)
            if preprocessing
            else PreprocessingConfig()
        )
        tuning_config = TuningConfig.model_validate_json(tuning)
    except ValidationError as error:
        raise HTTPException(
            status_code=422,
            detail=error.errors(),
        ) from error

    try:
        content = download_file(dataset["storage_key"])
        df = pd.read_csv(io.BytesIO(content))
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve dataset file.",
        ) from error

    try:
        result = tune_model(
            df=df,
            target_column=target_column,
            task_type=task_type,
            test_size=test_size,
            preprocessing_config=preprocessing_config,
            **tuning_config.model_dump(),
        )
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        ) from error

    experiment_id = str(uuid4())
    created_at = datetime.now(UTC)

    experiment = {
        "_id": experiment_id,
        "user_id": user_id,
        "dataset_id": dataset_id,
        "dataset_filename": dataset["filename"],
        "task_type": result["task_type"],
        "model": result["model"],
        "model_type": result["model_type"],
        "target_column": result["target_column"],
        "test_size": test_size,
        "random_state": tuning_config.random_state,
        "train_rows": result["train_rows"],
        "test_rows": result["test_rows"],
        "feature_count": result["feature_count"],
        "preprocessing_config": preprocessing_config.model_dump(),
        "duplicates_removed": result["duplicates_removed"],
        "search_method": result["search_method"],
        "cv": result["cv"],
        "scoring": result["scoring"],
        "best_params": result["best_params"],
        "best_cv_score": result["best_cv_score"],
        "search_duration": result["search_duration"],
        "tuning_config": tuning_config.model_dump(),
        "metrics": result["metrics"],
        "created_at": created_at,
    }

    if dataset["_lease_lost_event"].is_set():
        raise HTTPException(
            status_code=409,
            detail="Training lease was lost. Please retry training.",
        )

    try:
        save_experiment_with_artifacts(experiment, result)
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Model trained, but unable to save experiment and artifacts.",
        ) from error

    response_result = {
        key: value
        for key, value in result.items()
        if key not in {"fitted_pipeline", "holdout_data"}
    }

    return {
        "message": "Model trained successfully",
        "experiment_id": experiment["_id"],
        "created_at": experiment["created_at"],
        **response_result,
    }


def save_experiment_with_artifacts(experiment, result):
    user_id = experiment["user_id"]
    experiment_id = experiment["_id"]
    artifact_prefix = f"users/{user_id}/experiments/{experiment_id}"
    artifact_keys = {
        "model_key": f"{artifact_prefix}/model.joblib",
        "holdout_key": f"{artifact_prefix}/holdout.joblib",
        "evaluation_key": f"{artifact_prefix}/evaluation.json",
    }

    artifacts = list(artifact_keys.values())
    evaluation = {
        "experiment_id": experiment_id,
        "task_type": result["task_type"],
        "model": result["model"],
        "target_column": result["target_column"],
        "feature_count": result["feature_count"],
        "metrics": result["metrics"],
        "sklearn_version": sklearn.__version__,
    }

    if "model_type" in result:
        evaluation["model_type"] = result["model_type"]

    try:
        upload_file(
            serialize_artifact(result["fitted_pipeline"]),
            artifact_keys["model_key"],
        )
        upload_file(
            serialize_artifact(result["holdout_data"]),
            artifact_keys["holdout_key"],
        )
        upload_file(
            json.dumps(evaluation).encode("utf-8"),
            artifact_keys["evaluation_key"],
            content_type="application/json",
        )
        experiment["artifacts"] = {
            **artifact_keys,
            "sklearn_version": sklearn.__version__,
        }
        save_experiment(experiment)
    except Exception:
        try:
            delete_files(artifacts)
        except Exception:
            logger.warning(
                "Failed to clean up artifacts for experiment %s.",
                experiment_id,
                exc_info=True,
            )
        raise
