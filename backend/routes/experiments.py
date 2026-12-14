from pathlib import PurePosixPath

from artifacts import deserialize_artifact
from auth import require_auth
from database import (
    delete_user_experiment,
    get_user_experiment,
    get_user_experiments,
)
from evaluation import (
    calculate_feature_importance,
    evaluate_classification,
    evaluate_regression,
)
from fastapi import APIRouter, Depends, HTTPException
from storage import delete_files, download_file

router = APIRouter(prefix="/api/experiments", tags=["experiments"])


def load_experiment_artifacts(experiment: dict, user_id: str):
    artifacts = experiment.get("artifacts")
    if not artifacts:
        raise HTTPException(
            status_code=409,
            detail="Evaluation artifacts are not available for this experiment.",
        )
    expected_prefix = f"users/{user_id}/experiments/{experiment['_id']}/"
    artifact_keys = {
        "model": artifacts.get("model_key"),
        "holdout": artifacts.get("holdout_key"),
        "evaluation": artifacts.get("evaluation_key"),
    }

    if any(
        not key
        or not key.startswith(expected_prefix)
        or PurePosixPath(key).name
        not in {
            "model.joblib",
            "holdout.joblib",
            "evaluation.json",
        }
        for key in artifact_keys.values()
    ):
        raise HTTPException(
            status_code=500,
            detail="Invalid experiment artifact configuration.",
        )

    try:
        model = deserialize_artifact(download_file(artifact_keys["model"]))
        holdout = deserialize_artifact(download_file(artifact_keys["holdout"]))
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve experiment artifacts.",
        ) from None

    return model, holdout


@router.get("")
async def list_experiments(user_id: str = Depends(require_auth)):
    experiments = get_user_experiments(user_id)
    return {
        "experiments": [
            {
                "experiment_id": experiment["_id"],
                "dataset_id": experiment["dataset_id"],
                "dataset_filename": experiment["dataset_filename"],
                "task_type": experiment["task_type"],
                "model": experiment["model"],
                "model_type": experiment.get("model_type"),
                "search_method": experiment.get("search_method"),
                "cv": experiment.get("cv"),
                "scoring": experiment.get("scoring"),
                "best_cv_score": experiment.get("best_cv_score"),
                "search_duration": experiment.get("search_duration"),
                "target_column": experiment["target_column"],
                "test_size": experiment["test_size"],
                "random_state": experiment["random_state"],
                "train_rows": experiment["train_rows"],
                "test_rows": experiment["test_rows"],
                "feature_count": experiment["feature_count"],
                "metrics": experiment["metrics"],
                "created_at": (
                    experiment["created_at"].isoformat()
                    if experiment.get("created_at")
                    else None
                ),
            }
            for experiment in experiments
        ]
    }


@router.get("/{experiment_id}/evaluation")
async def evaluate_experiment(
    experiment_id: str,
    user_id: str = Depends(require_auth),
):
    experiment = get_user_experiment(experiment_id, user_id)
    if not experiment:
        raise HTTPException(
            status_code=404,
            detail="Experiment not found.",
        )
    pipeline, holdout = load_experiment_artifacts(experiment, user_id)
    task_type = experiment["task_type"]
    if task_type == "classification":
        evaluation = evaluate_classification(holdout)
    elif task_type == "regression":
        evaluation = evaluate_regression(holdout)
    else:
        raise HTTPException(
            status_code=400,
            detail="Unsupported experiment task type.",
        )
    feature_importance = calculate_feature_importance(
        pipeline,
        holdout["X_test"],
        holdout["y_test"],
        task_type,
    )

    return {
        "experiment_id": experiment_id,
        "task_type": task_type,
        "model": experiment["model"],
        "metrics": experiment["metrics"],
        "evaluation": evaluation,
        "feature_importance": feature_importance,
    }


@router.get("/{experiment_id}")
async def get_experiment(experiment_id: str, user_id: str = Depends(require_auth)):
    experiment = get_user_experiment(experiment_id, user_id)
    if not experiment:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    return {
        "experiment_id": experiment["_id"],
        "dataset_id": experiment["dataset_id"],
        "dataset_filename": experiment["dataset_filename"],
        "task_type": experiment["task_type"],
        "model": experiment["model"],
        "model_type": experiment.get("model_type"),
        "search_method": experiment.get("search_method"),
        "cv": experiment.get("cv"),
        "scoring": experiment.get("scoring"),
        "best_params": experiment.get("best_params"),
        "best_cv_score": experiment.get("best_cv_score"),
        "search_duration": experiment.get("search_duration"),
        "tuning_config": experiment.get("tuning_config"),
        "target_column": experiment["target_column"],
        "test_size": experiment["test_size"],
        "random_state": experiment["random_state"],
        "train_rows": experiment["train_rows"],
        "test_rows": experiment["test_rows"],
        "feature_count": experiment["feature_count"],
        "preprocessing_config": experiment.get("preprocessing_config"),
        "duplicates_removed": experiment.get("duplicates_removed", 0),
        "metrics": experiment["metrics"],
        "created_at": (
            experiment["created_at"].isoformat()
            if experiment.get("created_at")
            else None
        ),
    }


@router.delete("/{experiment_id}")
async def delete_experiment(experiment_id: str, user_id: str = Depends(require_auth)):
    experiment = delete_user_experiment(experiment_id, user_id)
    if not experiment:
        raise HTTPException(status_code=404, detail="Experiment not found.")

    artifacts = experiment.get("artifacts", {})
    artifact_keys = [
        artifacts.get("model_key"),
        artifacts.get("holdout_key"),
        artifacts.get("evaluation_key"),
    ]
    delete_files(artifact_keys)
    return {
        "message": "Experiment deleted successfully.",
        "experiment_id": experiment_id,
    }
