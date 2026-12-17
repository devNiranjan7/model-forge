import numpy as np
import pandas as pd
from fastapi import HTTPException
from preprocessing import (
    FeatureCleaner,
    build_encoder,
    build_feature_selector,
    build_imputers,
    build_outlier_handler,
    build_scaler,
)
from schemas.preprocessing import PreprocessingConfig
from sklearn.compose import ColumnTransformer, make_column_selector
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from training_utils import calculate_metrics, get_feature_count, prepare_training_data


def build_training_pipeline(
    config: PreprocessingConfig,
    task_type: str,
    model,
) -> Pipeline:
    imputers = build_imputers(config.missing_values)
    numeric_pipeline = Pipeline(
        [
            ("imputer", imputers["numeric"]),
            ("outlier_handler", build_outlier_handler(config.outliers)),
            ("scaler", build_scaler(config.scaling)),
        ]
    )

    categorical_pipeline = Pipeline(
        [
            ("imputer", imputers["categorical"]),
            ("encoder", build_encoder(config.encoding)),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "numeric",
                numeric_pipeline,
                make_column_selector(dtype_include=np.number),
            ),
            (
                "categorical",
                categorical_pipeline,
                make_column_selector(dtype_exclude=np.number),
            ),
        ]
    )

    return Pipeline(
        [
            ("feature_cleaner", FeatureCleaner()),
            ("preprocessor", preprocessor),
            (
                "feature_selection",
                build_feature_selector(config.feature_selection, task_type),
            ),
            ("model", model),
        ]
    )


def build_holdout_artifact(
    pipeline, X_test, y_test, predictions, task_type: str
) -> dict:
    holdout = {
        "X_test": X_test,
        "y_test": y_test,
        "predictions": pd.Series(predictions, index=y_test.index, name="prediction"),
    }

    if task_type == "classification" and hasattr(pipeline, "predict_proba"):
        try:
            holdout["prediction_probabilities"] = pipeline.predict_proba(X_test)
            holdout["class_labels"] = pipeline.classes_.tolist()
        except (AttributeError, ValueError):
            pass

    return holdout


def train_baseline_model(
    df: pd.DataFrame,
    target_column: str,
    task_type: str,
    test_size: float = 0.2,
    random_state: int = 42,
    preprocessing_config: PreprocessingConfig | None = None,
) -> dict:
    if target_column not in df.columns:
        raise HTTPException(
            status_code=400,
            detail=f"Target column '{target_column}' does not exist.",
        )
    if task_type not in {"classification", "regression"}:
        raise HTTPException(
            status_code=400,
            detail="Task type must be 'classification' or 'regression'.",
        )
    if not 0.1 <= test_size <= 0.4:
        raise HTTPException(
            status_code=400,
            detail="Test size must be between 0.1 and 0.4.",
        )
    config = preprocessing_config or PreprocessingConfig()
    try:
        features, target, duplicates_removed = prepare_training_data(
            df=df,
            target_column=target_column,
            task_type=task_type,
            preprocessing_config=config,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc
    model = (
        LogisticRegression(max_iter=1000)
        if task_type == "classification"
        else LinearRegression()
    )
    pipeline = build_training_pipeline(
        config=config,
        task_type=task_type,
        model=model,
    )
    stratify = None
    if task_type == "classification":
        class_counts = target.value_counts()
        if class_counts.min() >= 2:
            stratify = target
    try:
        X_train, X_test, y_train, y_test = train_test_split(
            features,
            target,
            test_size=test_size,
            random_state=random_state,
            stratify=stratify,
        )
        pipeline.fit(X_train, y_train)
        predictions = pipeline.predict(X_test)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Unable to train the model: {exc}",
        ) from exc
    metrics = calculate_metrics(y_test, predictions, task_type)
    feature_count = get_feature_count(pipeline, X_train)

    return {
        "task_type": task_type,
        "model": (
            "Logistic Regression"
            if task_type == "classification"
            else "Linear Regression"
        ),
        "target_column": target_column,
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "feature_count": feature_count,
        "metrics": metrics,
        "duplicates_removed": duplicates_removed,
        "fitted_pipeline": pipeline,
        "holdout_data": build_holdout_artifact(
            pipeline,
            X_test,
            y_test,
            predictions,
            task_type,
        ),
    }
