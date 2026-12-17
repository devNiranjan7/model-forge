from math import prod
from time import perf_counter

import numpy as np
import pandas as pd
from model_factory import build_model, get_model_config, get_model_task_type
from preprocessing import remove_duplicate_rows
from schemas.preprocessing import PreprocessingConfig
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
)
from sklearn.model_selection import (
    GridSearchCV,
    KFold,
    RandomizedSearchCV,
    StratifiedKFold,
    train_test_split,
)
from training import build_holdout_artifact, build_training_pipeline


def get_scoring_method(scoring: str, task_type: str) -> str:
    if scoring == "auto":
        return (
            "f1_weighted"
            if task_type == "classification"
            else "neg_root_mean_squared_error"
        )

    classification_scores = {"accuracy", "f1_weighted"}
    regression_scores = {"neg_root_mean_squared_error", "neg_mean_absolute_error", "r2"}
    allowed_scores = (
        classification_scores if task_type == "classification" else regression_scores
    )

    if scoring not in allowed_scores:
        raise ValueError(f"Scoring method '{scoring}' is not valid for {task_type}.")

    return scoring


def validate_search_space(
    model_type: str,
    param_grid: dict,
    search_method: str,
) -> int:
    allowed_params = get_model_config(model_type)["allowed_params"]
    if not param_grid:
        raise ValueError("Atleast one hyperparameter is required.")

    for parameter, values in param_grid.items():
        if parameter not in allowed_params:
            raise ValueError(
                f"Hyperparameter '{parameter}' is not supported for {model_type}."
            )

        if not isinstance(values, list) or not values:
            raise ValueError(
                f"Hyperparameter '{parameter}' must have a non-empty list of values."
            )

    combinations = prod(len(values) for values in param_grid.values())
    if search_method == "grid" and combinations > 100:
        raise ValueError(
            "Grid search space is too large. Maximum 100 combinations allowed."
        )

    return combinations


def calculate_metrics(y_test, predictions, task_type: str) -> dict:
    if task_type == "classification":
        return {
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

    mse = mean_squared_error(y_test, predictions)
    return {
        "mae": round(float(mean_absolute_error(y_test, predictions)), 4),
        "rmse": round(float(np.sqrt(mse)), 4),
        "r2": round(float(r2_score(y_test, predictions)), 4),
    }


def tune_model(
    df: pd.DataFrame,
    target_column: str,
    task_type: str,
    test_size: float,
    preprocessing_config: PreprocessingConfig,
    model_type: str,
    search_method: str,
    param_grid: dict,
    cv: int = 5,
    n_iter: int = 20,
    scoring: str = "auto",
    random_state: int = 42,
) -> dict:
    if target_column not in df.columns:
        raise ValueError(f"Target column '{target_column}' does not exist.")

    if task_type not in {"classification", "regression"}:
        raise ValueError("Invalid task type.")

    if get_model_task_type(model_type) != task_type:
        raise ValueError(f"Model '{model_type}' is not compatible with {task_type}.")

    if not 0.1 <= test_size <= 0.4:
        raise ValueError("Test size must be between 0.1 and 0.4.")

    if not 2 <= cv <= 5:
        raise ValueError("Cross-validation folds must be between 2 and 5.")

    if search_method not in {"grid", "randomized"}:
        raise ValueError("Search method must be 'grid' or 'randomized'.")

    if not 1 <= n_iter <= 30:
        raise ValueError("Randomized search iterations must be between 1 and 30.")

    combinations = validate_search_space(model_type, param_grid, search_method)

    config = preprocessing_config or PreprocessingConfig()
    data, duplicates_removed = remove_duplicate_rows(df, config.duplicates)
    data = data.dropna(subset=[target_column]).copy()

    if task_type == "regression":
        target = pd.to_numeric(data[target_column], errors="coerce")
        data = data.loc[target.notna()].copy()
        target = target.loc[target.notna()]

        if target.nunique() < 2:
            raise ValueError(
                "Regression requires at least two distinct numeric target values."
            )

    else:
        target = data[target_column]
        if target.nunique() < 2:
            raise ValueError("Classification requires at least two target classes.")

        if target.nunique() > 50:
            raise ValueError("Classification target has more than 50 classes.")

    if len(data) < 10:
        raise ValueError("At least 10 rows are required for training.")

    features = data.drop(columns=[target_column])

    if features.empty:
        raise ValueError("At least one feature column is required.")

    for column in features.columns:
        if features[column].dtype == "object":
            converted = pd.to_numeric(features[column], errors="coerce")

            if converted.notna().sum() == features[column].notna().sum():
                features[column] = converted

    stratify = None

    if task_type == "classification" and target.value_counts().min() >= 2:
        stratify = target

    try:
        X_train, X_test, y_train, y_test = train_test_split(
            features,
            target,
            test_size=test_size,
            random_state=random_state,
            stratify=stratify,
        )
    except ValueError as error:
        raise ValueError(f"Unable to split dataset: {error}") from error

    if task_type == "classification":
        if y_train.value_counts().min() < cv:
            raise ValueError(
                "Each target class needs at least as many training samples "
                "as the number of CV folds."
            )

        cross_validator = StratifiedKFold(
            n_splits=cv, shuffle=True, random_state=random_state
        )

    else:
        if len(X_train) < cv:
            raise ValueError("Not enough training rows for cross-validation.")

        cross_validator = KFold(n_splits=cv, shuffle=True, random_state=random_state)

    scoring_method = get_scoring_method(scoring, task_type)

    pipeline = build_training_pipeline(
        config=config, task_type=task_type, model=build_model(model_type)
    )

    if search_method == "grid":
        search = GridSearchCV(
            estimator=pipeline,
            param_grid=param_grid,
            scoring=scoring_method,
            cv=cross_validator,
            refit=True,
            n_jobs=-1,
            error_score="raise",
        )

    else:
        search = RandomizedSearchCV(
            estimator=pipeline,
            param_distributions=param_grid,
            n_iter=min(n_iter, combinations),
            scoring=scoring_method,
            cv=cross_validator,
            refit=True,
            random_state=random_state,
            n_jobs=-1,
            error_score="raise",
        )

    start_time = perf_counter()

    try:
        search.fit(X_train, y_train)
        predictions = search.best_estimator_.predict(X_test)
    except ValueError as error:
        raise ValueError(
            f"Unable to complete hyperparameter search: {error}"
        ) from error

    search_duration = round(perf_counter() - start_time, 3)
    best_pipeline = search.best_estimator_
    cleaned_features = best_pipeline.named_steps["feature_cleaner"].transform(X_train)
    transformed_features = best_pipeline.named_steps["preprocessor"].transform(
        cleaned_features
    )
    feature_selector = best_pipeline.named_steps["feature_selection"]

    if feature_selector == "passthrough":
        feature_count = int(transformed_features.shape[1])

    else:
        feature_count = int(feature_selector.transform(transformed_features).shape[1])

    model_names = {
        "logistic_regression": "Logistic Regression",
        "decision_tree_classifier": "Decision Tree Classifier",
        "random_forest_classifier": "Random Forest Classifier",
        "linear_regression": "Linear Regression",
        "ridge": "Ridge Regression",
        "decision_tree_regressor": "Decision Tree Regressor",
        "random_forest_regressor": "Random Forest Regressor",
    }

    return {
        "task_type": task_type,
        "model": model_names[model_type],
        "model_type": model_type,
        "fitted_pipeline": best_pipeline,
        "holdout_data": build_holdout_artifact(
            best_pipeline,
            X_test,
            y_test,
            predictions,
            task_type,
        ),
        "search_method": search_method,
        "cv": cv,
        "scoring": scoring_method,
        "best_params": search.best_params_,
        "best_cv_score": round(float(search.best_score_), 6),
        "search_duration": search_duration,
        "target_column": target_column,
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "feature_count": feature_count,
        "duplicates_removed": duplicates_removed,
        "metrics": calculate_metrics(y_test, predictions, task_type),
    }
