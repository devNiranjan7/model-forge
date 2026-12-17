import pandas as pd
from pandas.api.types import is_object_dtype, is_string_dtype
from preprocessing import remove_duplicate_rows
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
)


def prepare_training_data(
    df,
    target_column,
    task_type,
    preprocessing_config,
):
    if target_column not in df.columns:
        raise ValueError(f"Target column '{target_column}' does not exist.")
    data, duplicates_removed = remove_duplicate_rows(
        df,
        preprocessing_config.duplicates,
    )
    if data.empty or len(data) < 10:
        raise ValueError(
            "At least 10 rows are required for training after preprocessing."
        )
    data = data.dropna(subset=[target_column]).copy()
    target = data[target_column]
    if task_type == "regression":
        target = pd.to_numeric(target, errors="coerce")
        valid_indices = target.notna()
        data = data.loc[valid_indices].copy()
        target = target.loc[valid_indices]
        if target.nunique() < 2:
            raise ValueError(
                "Regression requires at least two distinct numeric target values."
            )
    elif task_type == "classification":
        if target.nunique() < 2:
            raise ValueError("The target must contain at least two distinct values.")
        if target.nunique() > 50:
            raise ValueError(
                "Classification target has more than 50 classes. "
                "Choose a suitable target column."
            )
    else:
        raise ValueError("Task type must be classification or regression.")
    if len(data) < 10:
        raise ValueError(
            "At least 10 rows are required for training "
            "after removing missing or invalid target values."
        )
    features = data.drop(columns=[target_column])
    if features.empty:
        raise ValueError("At least one feature column is required.")
    for column in features.columns:
        column_dtype = features[column].dtype
        if not (is_object_dtype(column_dtype) or is_string_dtype(column_dtype)):
            continue
        converted = pd.to_numeric(features[column], errors="coerce")
        if converted.notna().sum() == features[column].notna().sum():
            features[column] = converted

    return features, target, duplicates_removed


def calculate_metrics(y_test, predictions, task_type):
    if task_type == "classification":
        return {
            "accuracy": round(float(accuracy_score(y_test, predictions)), 4),
            "precision_weighted": round(
                float(
                    precision_score(
                        y_test,
                        predictions,
                        average="weighted",
                        zero_division=0,
                    )
                ),
                4,
            ),
            "recall_weighted": round(
                float(
                    recall_score(
                        y_test,
                        predictions,
                        average="weighted",
                        zero_division=0,
                    )
                ),
                4,
            ),
            "f1_weighted": round(
                float(
                    f1_score(
                        y_test,
                        predictions,
                        average="weighted",
                        zero_division=0,
                    )
                ),
                4,
            ),
        }
    mse = mean_squared_error(y_test, predictions)

    return {
        "mae": round(float(mean_absolute_error(y_test, predictions)), 4),
        "rmse": round(float(mse**0.5), 4),
        "r2": round(float(r2_score(y_test, predictions)), 4),
    }


def get_feature_count(pipeline, X_train):
    cleaned_features = pipeline.named_steps["feature_cleaner"].transform(X_train)
    transformed_features = pipeline.named_steps["preprocessor"].transform(
        cleaned_features
    )
    feature_selector = pipeline.named_steps["feature_selection"]
    if feature_selector == "passthrough":
        return int(transformed_features.shape[1])

    return int(feature_selector.transform(transformed_features).shape[1])
