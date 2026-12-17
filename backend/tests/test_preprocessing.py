import numpy as np
import pandas as pd
from preprocessing import (
    IQRClipper,
    build_encoder,
    build_feature_selector,
    build_imputers,
    build_outlier_handler,
    build_scaler,
    remove_duplicate_rows,
)
from schemas.preprocessing import (
    DuplicatesConfig,
    EncodingConfig,
    FeatureSelectionConfig,
    MissingValuesConfig,
    OutliersConfig,
    PreprocessingConfig,
    ScalingConfig,
)
from sklearn.preprocessing import (
    MinMaxScaler,
    OneHotEncoder,
    OrdinalEncoder,
    StandardScaler,
)
from training import train_baseline_model


def test_remove_duplicate_rows():
    df = pd.DataFrame(
        {
            "age": [20, 25, 25, 30],
            "salary": [30000, 40000, 40000, 50000],
        }
    )

    result, removed = remove_duplicate_rows(
        df,
        DuplicatesConfig(remove=True),
    )

    assert len(result) == 3
    assert removed == 1
    assert len(df) == 4


def test_keep_duplicate_rows():
    df = pd.DataFrame(
        {
            "age": [20, 25, 25, 30],
            "salary": [30000, 40000, 40000, 50000],
        }
    )

    result, removed = remove_duplicate_rows(
        df,
        DuplicatesConfig(remove=False),
    )

    assert len(result) == 4
    assert removed == 0


def test_build_default_imputers():
    imputers = build_imputers(MissingValuesConfig())

    assert imputers["numeric"].strategy == "median"
    assert imputers["categorical"].strategy == "most_frequent"


def test_build_mean_imputer():
    config = MissingValuesConfig(numeric_strategy="mean")

    imputers = build_imputers(config)

    assert imputers["numeric"].strategy == "mean"


def test_build_constant_imputers():
    config = MissingValuesConfig(
        numeric_strategy="constant",
        categorical_strategy="constant",
        numeric_fill_value=0,
        categorical_fill_value="Unknown",
    )

    imputers = build_imputers(config)

    assert imputers["numeric"].fill_value == 0
    assert imputers["categorical"].fill_value == "Unknown"


def test_build_one_hot_encoder():
    encoder = build_encoder(EncodingConfig(categorical_strategy="one_hot"))

    assert isinstance(encoder, OneHotEncoder)
    assert encoder.handle_unknown == "ignore"


def test_build_ordinal_encoder():
    encoder = build_encoder(EncodingConfig(categorical_strategy="ordinal"))

    assert isinstance(encoder, OrdinalEncoder)
    assert encoder.handle_unknown == "use_encoded_value"
    assert encoder.unknown_value == -1


def test_build_standard_scaler():
    scaler = build_scaler(ScalingConfig(numeric_strategy="standard"))

    assert isinstance(scaler, StandardScaler)


def test_build_minmax_scaler():
    scaler = build_scaler(ScalingConfig(numeric_strategy="minmax"))

    assert isinstance(scaler, MinMaxScaler)


def test_build_no_scaler():
    scaler = build_scaler(ScalingConfig(numeric_strategy="none"))

    assert scaler == "passthrough"


def test_iqr_clipper_caps_extreme_values():
    X = np.array([[1], [2], [3], [4], [5], [100]])

    clipper = IQRClipper(factor=1.5)
    clipper.fit(X)

    transformed = clipper.transform(np.array([[-100], [1000]]))

    assert transformed[0][0] == clipper.lower_bounds_[0]
    assert transformed[1][0] == clipper.upper_bounds_[0]


def test_outlier_handler_uses_iqr():
    config = OutliersConfig(method="iqr", factor=2.0)

    handler = build_outlier_handler(config)

    assert isinstance(handler, IQRClipper)
    assert handler.factor == 2.0


def test_outlier_handler_disabled():
    config = OutliersConfig(method="none")

    handler = build_outlier_handler(config)

    assert handler == "passthrough"


def test_select_k_best_classification():
    config = FeatureSelectionConfig(method="select_k_best", k=2)

    selector = build_feature_selector(config, "classification")

    X = np.array(
        [
            [1, 10, 5],
            [2, 20, 5],
            [3, 30, 5],
            [4, 40, 5],
            [5, 50, 5],
            [6, 60, 5],
        ]
    )
    y = np.array([0, 0, 0, 1, 1, 1])

    selector.fit(X, y)
    transformed = selector.transform(X)

    assert transformed.shape[1] == 2


def test_select_k_best_regression():
    config = FeatureSelectionConfig(method="select_k_best", k=2)

    selector = build_feature_selector(config, "regression")

    X = np.array(
        [
            [1, 10, 5],
            [2, 20, 5],
            [3, 30, 5],
            [4, 40, 5],
            [5, 50, 5],
            [6, 60, 5],
        ]
    )
    y = np.array([2, 4, 6, 8, 10, 12])

    selector.fit(X, y)
    transformed = selector.transform(X)

    assert transformed.shape[1] == 2


def test_select_k_best_caps_k_to_available_features():
    config = FeatureSelectionConfig(method="select_k_best", k=10)

    selector = build_feature_selector(config, "classification")

    X = np.array(
        [
            [1, 10],
            [2, 20],
            [3, 30],
            [4, 40],
            [5, 50],
            [6, 60],
        ]
    )
    y = np.array([0, 0, 0, 1, 1, 1])

    selector.fit(X, y)
    transformed = selector.transform(X)

    assert transformed.shape[1] == 2


def test_variance_feature_selection_removes_constant_features():
    config = FeatureSelectionConfig(method="variance")

    selector = build_feature_selector(config, "classification")

    X = np.array(
        [
            [1, 10, 5],
            [2, 20, 5],
            [3, 30, 5],
            [4, 40, 5],
            [5, 50, 5],
        ]
    )

    selector.fit(X)
    transformed = selector.transform(X)

    assert transformed.shape[1] == 2


def test_train_with_combined_preprocessing():
    df = pd.DataFrame(
        {
            "age": [
                20,
                21,
                22,
                23,
                24,
                25,
                26,
                27,
                28,
                29,
                30,
                31,
                32,
                33,
                34,
                35,
                36,
                37,
                38,
                39,
            ],
            "salary": [
                30000,
                32000,
                34000,
                36000,
                38000,
                40000,
                42000,
                44000,
                46000,
                48000,
                50000,
                52000,
                54000,
                56000,
                58000,
                60000,
                62000,
                64000,
                66000,
                1000000,
            ],
            "city": ["A", "B", "A", "C", "B"] * 4,
            "purchased": [0, 1] * 10,
        }
    )

    df.loc[0, "age"] = np.nan
    df.loc[1, "city"] = np.nan

    config = PreprocessingConfig(
        missing_values=MissingValuesConfig(
            numeric_strategy="median",
            categorical_strategy="most_frequent",
        ),
        duplicates=DuplicatesConfig(remove=True),
        encoding=EncodingConfig(categorical_strategy="one_hot"),
        scaling=ScalingConfig(numeric_strategy="minmax"),
        outliers=OutliersConfig(method="iqr", factor=1.5),
        feature_selection=FeatureSelectionConfig(
            method="select_k_best",
            k=2,
        ),
    )

    result = train_baseline_model(
        df=df,
        target_column="purchased",
        task_type="classification",
        preprocessing_config=config,
    )

    assert result["task_type"] == "classification"
    assert result["train_rows"] + result["test_rows"] == 20
    assert "accuracy" in result["metrics"]
    assert result["duplicates_removed"] == 0


def test_iqr_clipper_handles_zero_iqr():
    from preprocessing import IQRClipper

    X = np.array(
        [
            [5],
            [5],
            [5],
            [5],
            [5],
            [100],
        ]
    )

    clipper = IQRClipper(factor=1.5)
    clipper.fit(X)
    transformed = clipper.transform(X)

    assert np.isfinite(transformed).all()
    assert transformed.shape == X.shape
