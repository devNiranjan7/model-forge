import numpy as np
import pandas as pd
import pytest
from schemas.preprocessing import DuplicatesConfig, PreprocessingConfig
from sklearn.dummy import DummyClassifier
from training import build_training_pipeline
from training_utils import calculate_metrics, get_feature_count, prepare_training_data


def test_prepare_training_data_removes_duplicates():
    df = pd.DataFrame(
        {
            "age": [20, 21, 21, 22, 23, 24, 25, 26, 27, 28, 29],
            "salary": [
                30000,
                31000,
                31000,
                32000,
                33000,
                34000,
                35000,
                36000,
                37000,
                38000,
                39000,
            ],
            "purchased": [0, 1, 1, 0, 1, 0, 1, 0, 1, 0, 1],
        }
    )

    features, target, duplicates_removed = prepare_training_data(
        df,
        "purchased",
        "classification",
        PreprocessingConfig(),
    )

    assert duplicates_removed == 1
    assert len(features) == 10
    assert len(target) == 10


def test_prepare_training_data_does_not_remove_duplicates_when_disabled():
    df = pd.DataFrame(
        {
            "age": [20, 21, 21, 22, 23, 24, 25, 26, 27, 28],
            "purchased": [0, 1, 1, 0, 1, 0, 1, 0, 1, 0],
        }
    )

    config = PreprocessingConfig(duplicates=DuplicatesConfig(remove=False))

    features, target, duplicates_removed = prepare_training_data(
        df,
        "purchased",
        "classification",
        config,
    )

    assert duplicates_removed == 0
    assert len(features) == 10
    assert len(target) == 10


def test_prepare_training_data_removes_missing_targets():
    df = pd.DataFrame(
        {
            "age": list(range(20, 31)),
            "purchased": [0, 1, 0, 1, None, 0, 1, 0, 1, 0, 1],
        }
    )

    features, target, _ = prepare_training_data(
        df,
        "purchased",
        "classification",
        PreprocessingConfig(),
    )

    assert len(features) == 10
    assert len(target) == 10
    assert target.isna().sum() == 0


def test_prepare_training_data_converts_numeric_object_features():
    df = pd.DataFrame(
        {
            "age": [str(value) for value in range(20, 31)],
            "purchased": [0, 1] * 5 + [0],
        }
    )

    features, _, _ = prepare_training_data(
        df,
        "purchased",
        "classification",
        PreprocessingConfig(),
    )

    assert pd.api.types.is_numeric_dtype(features["age"].dtype)


def test_prepare_training_data_converts_regression_target():
    df = pd.DataFrame(
        {
            "age": list(range(20, 31)),
            "salary": [str(30000 + value * 1000) for value in range(11)],
        }
    )

    features, target, _ = prepare_training_data(
        df,
        "salary",
        "regression",
        PreprocessingConfig(),
    )

    assert len(features) == 11
    assert pd.api.types.is_numeric_dtype(target.dtype)


def test_prepare_training_data_rejects_missing_target_column():
    df = pd.DataFrame(
        {
            "age": list(range(20, 31)),
            "purchased": [0, 1] * 5 + [0],
        }
    )

    with pytest.raises(ValueError, match="Target column"):
        prepare_training_data(
            df,
            "missing",
            "classification",
            PreprocessingConfig(),
        )


def test_prepare_training_data_rejects_insufficient_rows():
    df = pd.DataFrame(
        {
            "age": list(range(9)),
            "purchased": [0, 1] * 4 + [0],
        }
    )

    with pytest.raises(ValueError, match="10 rows"):
        prepare_training_data(
            df,
            "purchased",
            "classification",
            PreprocessingConfig(),
        )


def test_prepare_training_data_rejects_single_class():
    df = pd.DataFrame(
        {
            "age": list(range(20, 31)),
            "purchased": [1] * 11,
        }
    )

    with pytest.raises(ValueError, match="two distinct values"):
        prepare_training_data(
            df,
            "purchased",
            "classification",
            PreprocessingConfig(),
        )


def test_prepare_training_data_rejects_too_many_classes():
    df = pd.DataFrame(
        {
            "age": list(range(51)),
            "target": list(range(51)),
        }
    )

    with pytest.raises(ValueError, match="50 classes"):
        prepare_training_data(
            df,
            "target",
            "classification",
            PreprocessingConfig(),
        )


def test_prepare_training_data_rejects_non_numeric_regression_target():
    df = pd.DataFrame(
        {
            "age": list(range(20, 31)),
            "salary": ["invalid"] * 11,
        }
    )

    with pytest.raises(ValueError, match="distinct numeric"):
        prepare_training_data(
            df,
            "salary",
            "regression",
            PreprocessingConfig(),
        )


def test_calculate_metrics_classification():
    y_test = pd.Series([0, 1, 1, 0])
    predictions = np.array([0, 1, 0, 0])

    metrics = calculate_metrics(y_test, predictions, "classification")

    assert metrics == {
        "accuracy": 0.75,
        "precision_weighted": 0.8333,
        "recall_weighted": 0.75,
        "f1_weighted": 0.7333,
    }


def test_calculate_metrics_regression():
    y_test = pd.Series([10.0, 20.0, 30.0, 40.0])
    predictions = np.array([12.0, 18.0, 33.0, 37.0])

    metrics = calculate_metrics(y_test, predictions, "regression")

    assert metrics["mae"] == 2.5
    assert metrics["rmse"] == 2.5495
    assert isinstance(metrics["r2"], float)


def test_get_feature_count_without_feature_selection():
    df = pd.DataFrame(
        {
            "age": [20, 21, 22, 23, 24, 25],
            "salary": [30000, 31000, 32000, 33000, 34000, 35000],
            "city": ["A", "B", "A", "B", "A", "B"],
        }
    )

    pipeline = build_training_pipeline(
        config=PreprocessingConfig(),
        task_type="classification",
        model=DummyClassifier(strategy="most_frequent"),
    )

    pipeline.fit(df, pd.Series([0, 1, 0, 1, 0, 1]))

    feature_count = get_feature_count(pipeline, df)

    assert feature_count == 4


def test_get_feature_count_with_variance_selection():
    config = PreprocessingConfig(feature_selection={"method": "variance"})

    df = pd.DataFrame(
        {
            "age": [20, 21, 22, 23, 24, 25],
            "constant": [1, 1, 1, 1, 1, 1],
            "city": ["A", "B", "A", "B", "A", "B"],
        }
    )

    pipeline = build_training_pipeline(
        config=config,
        task_type="classification",
        model=DummyClassifier(strategy="most_frequent"),
    )

    pipeline.fit(df, pd.Series([0, 1, 0, 1, 0, 1]))

    feature_count = get_feature_count(pipeline, df)

    assert feature_count == 3
