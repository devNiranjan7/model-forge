import csv
import io
import json
import logging
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from artifacts import deserialize_artifact
from auth import require_auth
from database import (
    finalize_experiment_deletion,
    get_user_experiment,
    get_user_experiments,
    mark_experiment_deletion_pending,
)
from evaluation import (
    calculate_feature_importance,
    evaluate_classification,
    evaluate_regression,
)
from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from schemas.prediction import PredictionRequest
from storage import delete_files, download_file, upload_file

EXPORT_SUPPORT_DIR = Path(__file__).resolve().parents[1] / "export_support"


def build_model_export_package(model_data: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("model.joblib", model_data)
        for filename in ("preprocessing.py", "requirements.txt", "README.md"):
            file_path = EXPORT_SUPPORT_DIR / filename
            archive.write(file_path, arcname=filename)
    buffer.seek(0)
    return buffer.getvalue()


router = APIRouter(prefix="/api/experiments", tags=["experiments"])

logger = logging.getLogger(__name__)

MAX_BATCH_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
MAX_BATCH_ROWS = 10_000


def load_experiment_artifacts(experiment: dict, user_id: str):
    artifacts = experiment.get("artifacts")
    if not artifacts:
        raise HTTPException(
            status_code=409,
            detail="Evaluation artifacts are not available for this experiment.",
        )
    expected_prefix = f"users/{user_id}/experiments/{experiment['_id']}"
    expected_keys = {
        "model": f"{expected_prefix}/model.joblib",
        "holdout": f"{expected_prefix}/holdout.joblib",
        "evaluation": f"{expected_prefix}/evaluation.json",
    }
    artifact_keys = {
        "model": artifacts.get("model_key"),
        "holdout": artifacts.get("holdout_key"),
        "evaluation": artifacts.get("evaluation_key"),
    }
    if artifact_keys != expected_keys:
        logger.error(
            "Invalid artifact configuration for experiment %s",
            experiment["_id"],
        )
        raise HTTPException(
            status_code=500,
            detail="Invalid experiment artifact configuration.",
        )
    try:
        model_data = download_file(artifact_keys["model"])
        holdout_data = download_file(artifact_keys["holdout"])
    except Exception:
        logger.exception(
            "Failed to download artifacts for experiment %s",
            experiment["_id"],
        )
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve experiment artifacts.",
        ) from None
    try:
        model = deserialize_artifact(model_data)
        holdout = deserialize_artifact(holdout_data)
    except Exception:
        logger.exception(
            "Failed to deserialize artifacts for experiment %s",
            experiment["_id"],
        )
        raise HTTPException(
            status_code=500,
            detail="Unable to load experiment artifacts.",
        ) from None
    return model, holdout


def load_evaluation_cache(experiment: dict, user_id: str):
    artifacts = experiment.get("artifacts", {})
    if not artifacts:
        raise HTTPException(
            status_code=409,
            detail="Evaluation artifacts are not available for this experiment.",
        )
    expected_key = f"users/{user_id}/experiments/{experiment['_id']}/evaluation.json"
    if artifacts.get("evaluation_key") != expected_key:
        raise HTTPException(
            status_code=500,
            detail="Invalid evaluation artifact configuration.",
        )

    try:
        data = download_file(expected_key)
        return json.loads(data)
    except Exception:
        logger.exception(
            "Failed to load evaluation cache for experiment %s",
            experiment["_id"],
        )
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve evaluation data.",
        ) from None


def load_experiment_model(experiment: dict, user_id: str):
    artifacts = experiment.get("artifacts")
    if not artifacts or not artifacts.get("model_key"):
        raise HTTPException(
            status_code=409,
            detail="Model artifact is not available for prediction.",
        )

    expected_key = f"users/{user_id}/experiments/{experiment['_id']}/model.joblib"
    if artifacts["model_key"] != expected_key:
        raise HTTPException(
            status_code=500,
            detail="Invalid model artifact configuration.",
        )
    try:
        model_data = download_file(expected_key)
    except Exception:
        logger.exception(
            "Failed to download model artifact for experiment %s",
            experiment["_id"],
        )
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve model artifact.",
        ) from None

    try:
        return deserialize_artifact(model_data)
    except Exception:
        logger.exception(
            "Failed to deserialize model artifact for experiment %s",
            experiment["_id"],
        )
        raise HTTPException(
            status_code=500,
            detail="Unable to load model artifact.",
        ) from None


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
def evaluate_experiment(
    experiment_id: str,
    user_id: str = Depends(require_auth),
):
    experiment = get_user_experiment(experiment_id, user_id)
    if experiment and experiment.get("deletion_pending"):
        raise HTTPException(
            status_code=409,
            detail="Experiment is currently being deleted.",
        )
    if not experiment:
        raise HTTPException(
            status_code=404,
            detail="Experiment not found.",
        )
    task_type = experiment["task_type"]
    if task_type not in {"classification", "regression"}:
        raise HTTPException(
            status_code=400,
            detail="Unsupported experiment task type.",
        )
    cached_data = load_evaluation_cache(experiment, user_id)
    if "evaluation" in cached_data and "feature_importance" in cached_data:
        return {
            "experiment_id": experiment["_id"],
            "task_type": task_type,
            "model": experiment["model"],
            "metrics": experiment["metrics"],
            "evaluation": cached_data["evaluation"],
            "feature_importance": cached_data["feature_importance"],
        }

    pipeline, holdout = load_experiment_artifacts(experiment, user_id)
    if task_type == "classification":
        evaluation = evaluate_classification(holdout)
    else:
        evaluation = evaluate_regression(holdout)
    feature_importance = calculate_feature_importance(
        pipeline,
        holdout["X_test"],
        holdout["y_test"],
        task_type,
    )
    cached_data["evaluation"] = evaluation
    cached_data["feature_importance"] = feature_importance
    try:
        expected_key = f"users/{user_id}/experiments/{experiment_id}/evaluation.json"
        upload_file(
            json.dumps(cached_data).encode("utf-8"),
            expected_key,
            content_type="application/json",
        )
    except Exception:
        logger.exception(
            "Unable to cache evaluation for experiment %s",
            experiment_id,
        )

    return {
        "experiment_id": experiment["_id"],
        "task_type": task_type,
        "model": experiment["model"],
        "metrics": experiment["metrics"],
        "evaluation": evaluation,
        "feature_importance": feature_importance,
    }


@router.get("/{experiment_id}/export")
async def export_experiment_model(
    experiment_id: str,
    user_id: str = Depends(require_auth),
):
    experiment = get_user_experiment(experiment_id, user_id)
    if experiment and experiment.get("deletion_pending"):
        raise HTTPException(
            status_code=409,
            detail="Experiment is currently being deleted.",
        )
    if not experiment:
        raise HTTPException(
            status_code=404,
            detail="Experiment not found.",
        )
    artifacts = experiment.get("artifacts")
    if not artifacts or not artifacts.get("model_key"):
        raise HTTPException(
            status_code=409,
            detail="Model artifact is not available for export.",
        )
    expected_key = f"users/{user_id}/experiments/{experiment_id}/model.joblib"
    if artifacts["model_key"] != expected_key:
        raise HTTPException(
            status_code=500,
            detail="Invalid model artifact configuration.",
        )
    try:
        model_data = download_file(expected_key)
    except Exception:
        logger.exception(
            "Failed to export model artifact for experiment %s",
            experiment_id,
        )
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve model artifact.",
        ) from None
    model_name = str(experiment.get("model_type") or "model").lower()
    safe_model_name = re.sub(r"[^a-z0-9_-]", "-", model_name)
    safe_model_name = safe_model_name.strip("-_") or "model"
    filename = f"{safe_model_name}.zip"
    package_data = build_model_export_package(model_data)

    return Response(
        content=package_data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/{experiment_id}/predict")
async def predict_experiment(
    experiment_id: str,
    request: PredictionRequest,
    user_id: str = Depends(require_auth),
):
    experiment = get_user_experiment(experiment_id, user_id)
    if experiment and experiment.get("deletion_pending"):
        raise HTTPException(
            status_code=409,
            detail="Experiment is currently being deleted.",
        )
    if not experiment:
        raise HTTPException(
            status_code=404,
            detail="Experiment not found.",
        )
    pipeline = load_experiment_model(experiment, user_id)
    expected_columns = pipeline.named_steps["feature_cleaner"].columns_
    supplied_columns = set(request.features)
    required_columns = set(expected_columns)
    missing_columns = required_columns - supplied_columns
    extra_columns = supplied_columns - required_columns
    if missing_columns or extra_columns:
        raise HTTPException(
            status_code=422,
            detail={
                "missing_features": sorted(missing_columns),
                "unexpected_features": sorted(extra_columns),
            },
        )
    preprocessor = pipeline.named_steps["preprocessor"]
    numeric_columns = set(preprocessor.transformers_[0][2])
    categorical_columns = set(preprocessor.transformers_[1][2])
    feature_values = {}
    for column in expected_columns:
        value = request.features[column]
        if column in numeric_columns:
            if value is not None:
                converted = pd.to_numeric(
                    pd.Series([value]),
                    errors="coerce",
                ).iloc[0]
                if pd.isna(converted) or not np.isfinite(converted):
                    raise HTTPException(
                        status_code=422,
                        detail=f"Feature '{column}' must contain a valid numeric value.",
                    )
                value = converted
        elif column in categorical_columns and value is not None:
            value = str(value)

        feature_values[column] = value
    input_data = pd.DataFrame(
        [feature_values],
        columns=expected_columns,
    )
    try:
        prediction = pipeline.predict(input_data)[0]
        if isinstance(prediction, np.generic):
            prediction = prediction.item()
        response = {
            "experiment_id": experiment_id,
            "task_type": experiment["task_type"],
            "prediction": prediction,
        }
        if experiment["task_type"] == "classification" and hasattr(
            pipeline, "predict_proba"
        ):
            probabilities = pipeline.predict_proba(input_data)[0]
            classes = pipeline.classes_
            response["prediction_probabilities"] = [
                {
                    "class": (label.item() if isinstance(label, np.generic) else label),
                    "probability": float(probability),
                }
                for label, probability in zip(classes, probabilities)
            ]

        return response
    except (ValueError, TypeError, KeyError):
        logger.exception(
            "Failed to generate prediction for experiment %s", experiment_id
        )
        raise HTTPException(
            status_code=400,
            detail="Unable to generate prediction. Please check the input values.",
        ) from None


@router.post("/{experiment_id}/predict/batch")
async def predict_experiment_batch(
    experiment_id: str,
    file: UploadFile = File(...),  # noqa: B008
    user_id: str = Depends(require_auth),
):
    experiment = get_user_experiment(experiment_id, user_id)
    if experiment and experiment.get("deletion_pending"):
        raise HTTPException(
            status_code=409,
            detail="Experiment is currently being deleted.",
        )
    if not experiment:
        raise HTTPException(
            status_code=404,
            detail="Experiment not found.",
        )
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a CSV file.",
        )
    if file.size is not None and file.size > MAX_BATCH_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 10 MB limit.",
        )
    try:
        file_data = await file.read(MAX_BATCH_FILE_SIZE + 1)
        if len(file_data) > MAX_BATCH_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size exceeds the 10 MB limit.",
            )
        if not file_data:
            raise HTTPException(
                status_code=400,
                detail="The uploaded CSV file is empty.",
            )
        decoded_data = file_data.decode("utf-8-sig")
        reader = csv.reader(io.StringIO(decoded_data))
        headers = next(reader, None)
        if not headers:
            raise HTTPException(
                status_code=400,
                detail="The CSV file must contain column headers.",
            )
        if any(not header.strip() for header in headers):
            raise HTTPException(
                status_code=400,
                detail="CSV column names cannot be empty.",
            )
        if len(headers) != len(set(headers)):
            raise HTTPException(
                status_code=400,
                detail="Duplicate column names are not allowed.",
            )
        for row in reader:
            if row and len(row) != len(headers):
                raise HTTPException(
                    status_code=400,
                    detail="All CSV rows must have the same number of columns as the header.",
                )
        pipeline = load_experiment_model(experiment, user_id)
        expected_columns = pipeline.named_steps["feature_cleaner"].columns_
        supplied_columns = set(headers)
        required_columns = set(expected_columns)
        missing_columns = required_columns - supplied_columns
        extra_columns = supplied_columns - required_columns
        if missing_columns or extra_columns:
            raise HTTPException(
                status_code=422,
                detail={
                    "missing_features": sorted(missing_columns),
                    "unexpected_features": sorted(extra_columns),
                },
            )
        try:
            input_data = pd.read_csv(io.BytesIO(file_data))
        except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError):
            raise HTTPException(
                status_code=400,
                detail="Invalid CSV file. Please upload a valid CSV.",
            ) from None
        if input_data.empty:
            raise HTTPException(
                status_code=400,
                detail="The CSV file contains no prediction rows.",
            )
        if len(input_data) > MAX_BATCH_ROWS:
            raise HTTPException(
                status_code=413,
                detail=f"A maximum of {MAX_BATCH_ROWS} rows is allowed.",
            )
        input_data = input_data[expected_columns]
        preprocessor = pipeline.named_steps["preprocessor"]
        numeric_columns = set(preprocessor.transformers_[0][2])
        categorical_columns = set(preprocessor.transformers_[1][2])
        for column in expected_columns:
            if column in numeric_columns:
                converted = pd.to_numeric(
                    input_data[column],
                    errors="coerce",
                )
                invalid_values = input_data[column].notna() & (
                    converted.isna() | ~np.isfinite(converted)
                )
                if invalid_values.any():
                    raise HTTPException(
                        status_code=422,
                        detail=f"Feature '{column}' must contain valid numeric values.",
                    )
                input_data[column] = converted
            elif column in categorical_columns:
                input_data[column] = input_data[column].map(
                    lambda value: str(value) if pd.notna(value) else np.nan
                )
        predictions = pipeline.predict(input_data)
        result = input_data.copy()
        if "prediction" in result.columns:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Cannot generate prediction output because "
                    "a feature is already named 'prediction'."
                ),
            )
        result["prediction"] = predictions
        if experiment["task_type"] == "classification" and hasattr(
            pipeline, "predict_proba"
        ):
            probabilities = pipeline.predict_proba(input_data)
            for index, class_label in enumerate(pipeline.classes_):
                column_name = f"probability_{class_label}"
                if column_name in result.columns:
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            f"Cannot generate prediction output because "
                            f"column '{column_name}' already exists."
                        ),
                    )
                result[column_name] = probabilities[:, index]

        output = io.StringIO()
        result.to_csv(output, index=False)
        filename = f"{experiment_id}_predictions.csv"
        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except HTTPException:
        raise
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="The CSV file must use UTF-8 encoding.",
        ) from None
    except pd.errors.EmptyDataError:
        raise HTTPException(
            status_code=400,
            detail="The uploaded CSV file is empty.",
        ) from None
    except (ValueError, TypeError, KeyError):
        logger.exception(
            "Failed to generate batch predictions for experiment %s",
            experiment_id,
        )
        raise HTTPException(
            status_code=400,
            detail="Unable to generate batch predictions. Please check the CSV data.",
        ) from None
    except Exception:
        logger.exception(
            "Unexpected error during batch prediction for experiment %s",
            experiment_id,
        )
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred during batch prediction.",
        ) from None
    finally:
        await file.close()


@router.get("/{experiment_id}")
async def get_experiment(experiment_id: str, user_id: str = Depends(require_auth)):
    experiment = get_user_experiment(experiment_id, user_id)
    if experiment and experiment.get("deletion_pending"):
        raise HTTPException(
            status_code=409,
            detail="Experiment is currently being deleted.",
        )
    if not experiment:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    pipeline = load_experiment_model(experiment, user_id)
    expected_columns = pipeline.named_steps["feature_cleaner"].columns_
    preprocessor = pipeline.named_steps["preprocessor"]
    numeric_columns = set(preprocessor.transformers_[0][2])
    feature_schema = [
        {
            "name": column,
            "type": ("numeric" if column in numeric_columns else "categorical"),
        }
        for column in expected_columns
    ]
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
        "feature_schema": feature_schema,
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
async def delete_experiment(
    experiment_id: str,
    user_id: str = Depends(require_auth),
):
    experiment = mark_experiment_deletion_pending(experiment_id, user_id)
    if not experiment:
        raise HTTPException(
            status_code=404,
            detail="Experiment not found.",
        )
    artifacts = experiment.get("artifacts", {})
    artifact_keys = [
        artifacts.get("model_key"),
        artifacts.get("holdout_key"),
        artifacts.get("evaluation_key"),
    ]
    expected_keys = [
        f"users/{user_id}/experiments/{experiment_id}/model.joblib",
        f"users/{user_id}/experiments/{experiment_id}/holdout.joblib",
        f"users/{user_id}/experiments/{experiment_id}/evaluation.json",
    ]
    if any(
        key is not None and key != expected
        for key, expected in zip(artifact_keys, expected_keys)
    ):
        logger.error(
            "Invalid artifact configuration during deletion of experiment %s",
            experiment_id,
        )
        raise HTTPException(
            status_code=500,
            detail="Invalid experiment artifact configuration.",
        )
    try:
        delete_files(artifact_keys)
    except Exception:
        logger.exception(
            "Failed to delete artifacts for experiment %s",
            experiment_id,
        )
        raise HTTPException(
            status_code=502,
            detail=(
                "Unable to delete experiment artifacts. "
                "The experiment is retained so deletion can be retried."
            ),
        ) from None
    try:
        result = finalize_experiment_deletion(experiment_id, user_id)
    except Exception:
        logger.exception(
            "Failed to finalize deletion for experiment %s",
            experiment_id,
        )
        raise HTTPException(
            status_code=500,
            detail=(
                "Artifacts were deleted, but experiment metadata "
                "could not be finalized. Please retry deletion."
            ),
        ) from None
    if result.deleted_count == 0 and get_user_experiment(experiment_id, user_id):
        raise HTTPException(
            status_code=409,
            detail="Experiment deletion could not be finalized.",
        )
    return {
        "message": "Experiment deleted successfully.",
        "experiment_id": experiment_id,
    }
