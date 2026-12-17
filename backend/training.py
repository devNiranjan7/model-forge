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
    remove_duplicate_rows,
)
from schemas.preprocessing import PreprocessingConfig
from sklearn.compose import ColumnTransformer, make_column_selector
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline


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
            status_code=400, detail=f"Target column '{target_column}' does not exist."
        )

    config = preprocessing_config or PreprocessingConfig()
    data, duplicates_removed = remove_duplicate_rows(
        df,
        config.duplicates,
    )

    if task_type not in {"classification", "regression"}:
        raise HTTPException(
            status_code=400,
            detail="Task type must be 'classification' or 'regression'.",
        )
    if not 0.1 <= test_size <= 0.4:
        raise HTTPException(
            status_code=400, detail="Test size must be between 0.1 and 0.4."
        )
    if data.empty or len(data) < 10:
        raise HTTPException(
            status_code=400,
            detail="At least 10 rows are required for training after preprocessing.",
        )

    data = data.dropna(subset=[target_column]).copy()
    if data[target_column].nunique() < 2:
        raise HTTPException(
            status_code=400,
            detail="The target must contain at least two distinct values.",
        )

    if task_type == "regression":
        target = pd.to_numeric(data[target_column], errors="coerce")
        data = data.loc[target.notna()].copy()
        target = target.loc[target.notna()]
        if target.nunique() < 2:
            raise HTTPException(
                status_code=400,
                detail="Regression requires at least two distinct numeric target values.",
            )
    else:
        target = data[target_column]
        if target.nunique() > 50:
            raise HTTPException(
                status_code=400,
                detail="Classification target has more than 50 classes. Choose a suitable target column.",
            )
    if len(data) < 10:
        raise HTTPException(
            status_code=400,
            detail=(
                "At least 10 rows are required for training "
                "after removing missing or invalid target values."
            ),
        )
    features = data.drop(columns=[target_column])
    if features.empty:
        raise HTTPException(
            status_code=400, detail="At least one feature column is required."
        )

    for column in features.columns:
        if features[column].dtype == "object":
            converted = pd.to_numeric(features[column], errors="coerce")
            if converted.notna().sum() == features[column].notna().sum():
                features[column] = converted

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
            status_code=400, detail=f"Unable to train the model: {exc}"
        ) from exc

    if task_type == "classification":
        metrics = {
            "accuracy": round(float(accuracy_score(y_test, predictions)), 4),
            "precision_weighted": round(
                float(
                    precision_score(
                        y_test, predictions, average="weighted", zero_division=0
                    )
                ),
                4,
            ),
            "recall_weighted": round(
                float(
                    recall_score(
                        y_test, predictions, average="weighted", zero_division=0
                    )
                ),
                4,
            ),
            "f1_weighted": round(
                float(
                    f1_score(y_test, predictions, average="weighted", zero_division=0)
                ),
                4,
            ),
        }
    else:
        mse = mean_squared_error(y_test, predictions)
        metrics = {
            "mae": round(float(mean_absolute_error(y_test, predictions)), 4),
            "rmse": round(float(mse**0.5), 4),
            "r2": round(float(r2_score(y_test, predictions)), 4),
        }

    transformed_features = pipeline.named_steps["preprocessor"].transform(
        pipeline.named_steps["feature_cleaner"].transform(X_train)
    )
    feature_selector = pipeline.named_steps["feature_selection"]
    if feature_selector == "passthrough":
        feature_count = int(transformed_features.shape[1])
    else:
        feature_count = int(feature_selector.transform(transformed_features).shape[1])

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
