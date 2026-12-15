import json

import pandas as pd
import pytest
from auth import require_auth
from fastapi import HTTPException
from fastapi.testclient import TestClient
from main import app
from preprocessing import (
    build_encoder,
    build_feature_selector,
    build_imputers,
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

client = TestClient(app)

app.dependency_overrides[require_auth] = lambda: "test-user-id"


@pytest.fixture(autouse=True)
def mock_dataset_storage(monkeypatch):
    monkeypatch.setattr(
        "routes.datasets.upload_file",
        lambda file_data, object_key, content_type="application/octet-stream": None,
    )
    monkeypatch.setattr("routes.datasets.save_dataset", lambda dataset: dataset)
    monkeypatch.setattr("routes.datasets.delete_file", lambda object_key: None)
    monkeypatch.setattr(
        "routes.models.download_file",
        lambda storage_key: (
            b"age,salary,purchased\n"
            + b"".join(
                f"{age},{30000 + (age - 20) * 1000},{age % 2}\n".encode()
                for age in range(20, 40)
            )
        ),
    )
    monkeypatch.setattr(
        "routes.models.get_user_dataset",
        lambda dataset_id, user_id: {
            "_id": dataset_id,
            "user_id": user_id,
            "filename": "customers.csv",
            "storage_key": f"users/{user_id}/dataset/{dataset_id}.csv",
        },
    )
    monkeypatch.setattr(
        "routes.datasets.get_user_dataset",
        lambda dataset_id, user_id: {
            "_id": dataset_id,
            "user_id": user_id,
            "filename": "customers.csv",
            "storage_key": f"users/{user_id}/dataset/{dataset_id}.csv",
        },
    )
    monkeypatch.setattr(
        "routes.datasets.download_file",
        lambda storage_key: (
            b"age,salary,purchased\n"
            + b"".join(
                f"{age},{30000 + (age - 20) * 1000},{age % 2}\n".encode()
                for age in range(20, 40)
            )
        ),
    )
    monkeypatch.setattr(
        "routes.models.upload_file",
        lambda file_data, object_key, content_type="application/octet-stream": None,
    )
    monkeypatch.setattr(
        "routes.models.delete_files",
        lambda object_keys: None,
    )


def test_health_check():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_upload_rejects_non_csv_file():
    response = client.post(
        "/api/datasets/upload",
        files={"file": ("sample.txt", b"hello", "text/plain")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Only CSV files are allowed."


def test_upload_rejects_empty_file():
    response = client.post(
        "/api/datasets/upload",
        files={"file": ("empty.csv", b"", "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "The uploaded file is empty."


def test_upload_rejects_duplicate_column_names():
    csv_content = b"name,age,name\nAlice,20,Ali\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("duplicates.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == ("Duplicate column names are not allowed.")


def test_upload_rejects_missing_headers():
    csv_content = b",,\nAlice,20,hello\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("missing_headers.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == ("The CSV file must contain column headers.")


def test_upload_rejects_empty_column_name():
    csv_content = b"name,,age\nAlice,hello,20\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("empty_column.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Column names cannot be empty."


def test_upload_rejects_headers_without_data():
    csv_content = b"name,age\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("headers_only.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "The CSV file must contain at least one data row."
    )


def test_upload_rejects_malformed_csv():
    csv_content = b'name,age\n"Alice,20\n'

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("malformed.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == ("The CSV file is malformed or unreadable.")


def test_upload_accepts_valid_csv():
    csv_content = b"name,age,salary\nAlice,20,50000\nBob,25,60000\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("valid.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    assert response.json()["message"] == "CSV file validated successfully."


def test_upload_returns_correct_dataset_shape():
    csv_content = b"name,age\nAlice,20\nBob,25\nCharlie,30\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("dataset.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["rows"] == 3
    assert data["columns"] == 2
    assert data["dataset_summary"]["rows"] == 3
    assert data["dataset_summary"]["columns"] == 2


def test_upload_reports_missing_values():
    csv_content = (
        b"name,age,salary\n" b"Alice,20,50000\n" b"Bob,,60000\n" b"Charlie,30,\n"
    )

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("missing.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["total_missing"] == 2
    assert data["missing_by_column"]["age"] == 1
    assert data["missing_by_column"]["salary"] == 1
    assert data["dataset_summary"]["columns_with_missing_values"] == 2


def test_upload_reports_duplicate_rows():
    csv_content = b"name,age\n" b"Alice,20\n" b"Bob,25\n" b"Bob,25\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("duplicates.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["duplicate_rows"] == 1
    assert data["duplicate_percentage"] == 33.33
    assert data["dataset_summary"]["duplicate_rows"] == 1


def test_upload_returns_numeric_statistics():
    csv_content = b"name,age\nAlice,20\nBob,30\nCharlie,40\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("numeric.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["numeric_columns"] == ["age"]
    assert data["numeric_stats"]["age"]["mean"] == 30.0
    assert data["numeric_stats"]["age"]["median"] == 30.0
    assert data["numeric_stats"]["age"]["min"] == 20.0
    assert data["numeric_stats"]["age"]["max"] == 40.0


def test_upload_returns_column_types():
    csv_content = b"name,age\nAlice,20\nBob,30\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("types.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200

    data = response.json()
    assert data["column_types"]["name"] in ("object", "str", "string")
    assert data["column_types"]["age"] in ("int64", "int32")
    assert data["numeric_columns"] == ["age"]
    assert data["non_numeric_columns"] == ["name"]


def test_upload_detects_constant_columns():
    csv_content = (
        b"name,country,age\n"
        b"Alice,India,20\n"
        b"Bob,India,25\n"
        b"Charlie,India,30\n"
    )

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("constant.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["constant_columns"] == ["country"]
    assert data["dataset_summary"]["constant_columns_count"] == 1


def test_upload_detects_possible_id_columns():
    csv_content = b"customer_id,age\nC101,20\nC102,25\nC103,30\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("ids.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["possible_id_columns"] == ["customer_id", "age"]
    assert data["dataset_summary"]["possible_id_columns_count"] == 2


def test_upload_reports_unique_values():
    csv_content = b"city\nDelhi\nDelhi\nKanpur\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("unique.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["unique_values_by_column"]["city"] == 2


def test_upload_reports_missing_percentages():
    csv_content = b"name,age\nAlice,20\nBob,\nCharlie,30\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("percentages.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["missing_percentage"]["age"] == 33.33
    assert data["missing_percentage"]["name"] == 0.0


def test_upload_detects_empty_columns():
    csv_content = b"name,score\nAlice,\nBob,\nCharlie,\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("empty_columns.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["empty_columns"] == ["score"]
    assert data["dataset_summary"]["empty_columns_count"] == 1
    assert "score" in data["high_missing_columns"]


def test_upload_detects_mixed_type_columns():
    csv_content = b"name,age\nAlice,20\nBob,unknown\nCharlie,30\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("mixed.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert "age" in data["mixed_type_columns"]
    assert any(
        "age" in warning and "numeric and non-numeric" in warning
        for warning in data["dataset_warnings"]
    )


def test_upload_detects_high_cardinality_columns():
    csv_content = (
        b"customer_id,age\n" b"C101,20\n" b"C102,25\n" b"C103,30\n" b"C104,35\n"
    )

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("cardinality.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["dataset_summary"]["high_cardinality_columns_count"] == 2
    assert any(
        "customer_id" in warning and "high cardinality" in warning
        for warning in data["dataset_warnings"]
    )


def test_upload_returns_memory_usage_and_file_size():
    csv_content = b"name,age\nAlice,20\nBob,25\n"

    response = client.post(
        "/api/datasets/upload",
        files={"file": ("memory.csv", csv_content, "text/csv")},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["size_bytes"] == len(csv_content)
    assert data["memory_usage_bytes"] > 0


def test_train_baseline_classification():
    df = pd.DataFrame(
        {
            "age": range(20, 40),
            "salary": range(30000, 50000, 1000),
            "purchased": [0, 1] * 10,
        }
    )

    result = train_baseline_model(
        df=df,
        target_column="purchased",
        task_type="classification",
    )

    assert result["task_type"] == "classification"
    assert result["model"] == "Logistic Regression"
    assert result["target_column"] == "purchased"
    assert result["train_rows"] + result["test_rows"] == 20
    assert "accuracy" in result["metrics"]
    assert "f1_weighted" in result["metrics"]


def test_train_baseline_regression():
    df = pd.DataFrame(
        {
            "size": range(1, 21),
            "bedrooms": [2, 3, 4, 2, 3] * 4,
            "price": [100, 150, 200, 120, 170] * 4,
        }
    )

    result = train_baseline_model(
        df=df,
        target_column="price",
        task_type="regression",
    )

    assert result["task_type"] == "regression"
    assert result["model"] == "Linear Regression"
    assert result["target_column"] == "price"
    assert "mae" in result["metrics"]
    assert "rmse" in result["metrics"]
    assert "r2" in result["metrics"]


def test_train_baseline_rejects_missing_target():
    df = pd.DataFrame(
        {
            "feature": range(10),
            "label": [0, 1] * 5,
        }
    )

    with pytest.raises(HTTPException) as exc:
        train_baseline_model(
            df=df,
            target_column="missing",
            task_type="classification",
        )

    assert exc.value.status_code == 400


def test_train_baseline_rejects_invalid_task():
    df = pd.DataFrame(
        {
            "feature": range(10),
            "label": [0, 1] * 5,
        }
    )

    with pytest.raises(HTTPException) as exc:
        train_baseline_model(
            df=df,
            target_column="label",
            task_type="clustering",
        )

    assert exc.value.status_code == 400


def test_train_endpoint_classification():
    "age,salary,purchased\n" + "".join(
        f"{age},{30000 + (age - 20) * 1000},{age % 2}\n" for age in range(20, 40)
    )

    response = client.post(
        "/api/models/train",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "test_size": "0.2",
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["model"] == "Logistic Regression"
    assert result["target_column"] == "purchased"
    assert "accuracy" in result["metrics"]


def test_train_endpoint_rejects_missing_target():
    "age,purchased\n" + "".join(f"{age},{age % 2}\n" for age in range(20))

    response = client.post(
        "/api/models/train",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "missing",
            "task_type": "classification",
        },
    )

    assert response.status_code == 400
    assert "does not exist" in response.json()["detail"]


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


def test_training_with_custom_preprocessing():
    from schemas.preprocessing import PreprocessingConfig
    from training import train_baseline_model

    df = pd.DataFrame(
        {
            "age": [20, 25, None, 30, 35, 40, 45, 50, 55, 60, 65, 70],
            "salary": [
                30000,
                40000,
                45000,
                None,
                60000,
                65000,
                70000,
                75000,
                80000,
                85000,
                90000,
                95000,
            ],
            "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
        }
    )

    config = PreprocessingConfig(
        missing_values={
            "numeric_strategy": "mean",
        },
        duplicates={
            "remove": False,
        },
    )

    result = train_baseline_model(
        df=df,
        target_column="target",
        task_type="classification",
        preprocessing_config=config,
    )

    assert result["task_type"] == "classification"
    assert result["duplicates_removed"] == 0
    assert "accuracy" in result["metrics"]


def test_training_removes_duplicates():
    from schemas.preprocessing import PreprocessingConfig
    from training import train_baseline_model

    df = pd.DataFrame(
        {
            "age": [20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 70],
            "salary": [
                30000,
                40000,
                45000,
                50000,
                60000,
                65000,
                70000,
                75000,
                80000,
                85000,
                90000,
                90000,
            ],
            "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 0],
        }
    )

    result = train_baseline_model(
        df=df,
        target_column="target",
        task_type="classification",
        preprocessing_config=PreprocessingConfig(),
    )

    assert result["duplicates_removed"] == 1
    assert (
        result["train_rows"] + result["test_rows"] == 12 - result["duplicates_removed"]
    )
    assert len(df) == 12


def test_build_one_hot_encoder():
    encoder = build_encoder(EncodingConfig(categorical_strategy="one_hot"))

    assert isinstance(encoder, OneHotEncoder)
    assert encoder.handle_unknown == "ignore"


def test_build_ordinal_encoder():
    encoder = build_encoder(EncodingConfig(categorical_strategy="ordinal"))

    assert isinstance(encoder, OrdinalEncoder)
    assert encoder.handle_unknown == "use_encoded_value"
    assert encoder.unknown_value == -1


def test_training_with_ordinal_encoding():
    from schemas.preprocessing import PreprocessingConfig
    from training import train_baseline_model

    df = pd.DataFrame(
        {
            "age": [20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75],
            "city": [
                "Delhi",
                "Mumbai",
                "Pune",
                "Delhi",
                "Mumbai",
                "Pune",
                "Delhi",
                "Mumbai",
                "Pune",
                "Delhi",
                "Mumbai",
                "Pune",
            ],
            "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
        }
    )

    config = PreprocessingConfig(
        duplicates={"remove": False},
        encoding={"categorical_strategy": "ordinal"},
    )

    result = train_baseline_model(
        df=df,
        target_column="target",
        task_type="classification",
        preprocessing_config=config,
    )

    assert result["task_type"] == "classification"
    assert "accuracy" in result["metrics"]


def test_build_standard_scaler():
    scaler = build_scaler(ScalingConfig(numeric_strategy="standard"))

    assert isinstance(scaler, StandardScaler)


def test_build_minmax_scaler():
    scaler = build_scaler(ScalingConfig(numeric_strategy="minmax"))

    assert isinstance(scaler, MinMaxScaler)


def test_build_no_scaler():
    scaler = build_scaler(ScalingConfig(numeric_strategy="none"))

    assert scaler == "passthrough"


def test_training_with_minmax_scaling():
    from schemas.preprocessing import PreprocessingConfig
    from training import train_baseline_model

    df = pd.DataFrame(
        {
            "age": [20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75],
            "salary": [
                20000,
                25000,
                30000,
                35000,
                40000,
                45000,
                50000,
                55000,
                60000,
                65000,
                70000,
                75000,
            ],
            "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
        }
    )

    config = PreprocessingConfig(
        duplicates={"remove": False},
        scaling={"numeric_strategy": "minmax"},
    )

    result = train_baseline_model(
        df=df,
        target_column="target",
        task_type="classification",
        preprocessing_config=config,
    )

    assert result["task_type"] == "classification"
    assert "accuracy" in result["metrics"]


import numpy as np
from preprocessing import IQRClipper


def test_iqr_clipper_caps_extreme_values():
    X = np.array([[1], [2], [3], [4], [5], [100]])

    clipper = IQRClipper(factor=1.5)
    clipper.fit(X)

    transformed = clipper.transform(np.array([[-100], [1000]]))

    assert transformed[0][0] == clipper.lower_bounds_[0]
    assert transformed[1][0] == clipper.upper_bounds_[0]


from preprocessing import build_outlier_handler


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


def test_train_endpoint_with_custom_preprocessing():
    preprocessing = {
        "missing_values": {
            "numeric_strategy": "mean",
            "categorical_strategy": "most_frequent",
        },
        "duplicates": {"remove": True},
        "encoding": {"categorical_strategy": "one_hot"},
        "scaling": {"numeric_strategy": "minmax"},
        "outliers": {"method": "iqr", "factor": 1.5},
        "feature_selection": {"method": "select_k_best", "k": 2},
    }

    response = client.post(
        "/api/models/train",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "test_size": "0.2",
            "preprocessing": json.dumps(preprocessing),
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["model"] == "Logistic Regression"
    assert "accuracy" in result["metrics"]


def test_train_endpoint_rejects_invalid_preprocessing():
    preprocessing = {
        "encoding": {
            "categorical_strategy": "invalid_strategy",
        }
    }

    response = client.post(
        "/api/models/train",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "preprocessing": json.dumps(preprocessing),
        },
    )

    assert response.status_code == 422


from datetime import UTC, datetime


def test_experiment_detail_returns_preprocessing_config(monkeypatch):
    class MockFeatureCleaner:
        columns_ = ["age", "income"]

    class MockPreprocessor:
        transformers_ = [
            ("numeric", None, ["age"]),
            ("categorical", None, ["income"]),
        ]

    class MockPipeline:
        named_steps = {
            "feature_cleaner": MockFeatureCleaner(),
            "preprocessor": MockPreprocessor(),
        }

    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: MockPipeline(),
    )
    preprocessing_config = {
        "missing_values": {
            "numeric_strategy": "mean",
            "categorical_strategy": "most_frequent",
            "numeric_fill_value": 0,
            "categorical_fill_value": "Unknown",
        },
        "duplicates": {"remove": True},
        "encoding": {"categorical_strategy": "one_hot"},
        "scaling": {"numeric_strategy": "minmax"},
        "outliers": {"method": "iqr", "factor": 1.5},
        "feature_selection": {"method": "select_k_best", "k": 2},
    }

    experiment = {
        "_id": "test-experiment-id",
        "dataset_id": "test-dataset-id",
        "dataset_filename": "customers.csv",
        "task_type": "classification",
        "model": "Logistic Regression",
        "target_column": "purchased",
        "test_size": 0.2,
        "random_state": 42,
        "train_rows": 16,
        "test_rows": 4,
        "feature_count": 2,
        "metrics": {"accuracy": 0.75},
        "preprocessing_config": preprocessing_config,
        "duplicates_removed": 2,
        "created_at": datetime.now(UTC),
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )

    response = client.get("/api/experiments/test-experiment-id")

    assert response.status_code == 200

    result = response.json()

    assert result["preprocessing_config"] == preprocessing_config
    assert result["duplicates_removed"] == 2

    assert response.json()["feature_schema"] == [
        {"name": "age", "type": "numeric"},
        {"name": "income", "type": "categorical"},
    ]


def test_train_endpoint_saves_preprocessing_config(monkeypatch):
    preprocessing = {
        "missing_values": {
            "numeric_strategy": "mean",
            "categorical_strategy": "most_frequent",
        },
        "duplicates": {"remove": True},
        "encoding": {"categorical_strategy": "one_hot"},
        "scaling": {"numeric_strategy": "minmax"},
        "outliers": {"method": "iqr", "factor": 1.5},
        "feature_selection": {"method": "select_k_best", "k": 2},
    }

    saved_experiment = {}

    monkeypatch.setattr(
        "routes.models.save_experiment",
        lambda experiment: saved_experiment.update(experiment),
    )

    response = client.post(
        "/api/models/train",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "test_size": "0.2",
            "preprocessing": json.dumps(preprocessing),
        },
    )

    assert response.status_code == 200
    assert saved_experiment["preprocessing_config"]["encoding"] == {
        "categorical_strategy": "one_hot"
    }
    assert saved_experiment["preprocessing_config"]["scaling"] == {
        "numeric_strategy": "minmax"
    }
    assert saved_experiment["preprocessing_config"]["feature_selection"] == {
        "method": "select_k_best",
        "k": 2,
    }
    assert "duplicates_removed" in saved_experiment

    assert "artifacts" in saved_experiment
    assert saved_experiment["artifacts"]["model_key"].endswith("/model.joblib")
    assert saved_experiment["artifacts"]["holdout_key"].endswith("/holdout.joblib")
    assert saved_experiment["artifacts"]["evaluation_key"].endswith("/evaluation.json")
    assert saved_experiment["artifacts"]["sklearn_version"]
    assert saved_experiment["artifacts"]["model_key"].startswith(
        f"users/{saved_experiment['user_id']}/experiments/{saved_experiment['_id']}/"
    )


def test_training_drops_all_null_and_constant_features():
    df = pd.DataFrame(
        {
            "age": list(range(20, 40)),
            "all_null": [None] * 20,
            "constant": [5] * 20,
            "purchased": [i % 2 for i in range(20)],
        }
    )

    result = train_baseline_model(
        df=df,
        target_column="purchased",
        task_type="classification",
        preprocessing_config=PreprocessingConfig(),
    )

    assert result["feature_count"] == 1
    assert result["train_rows"] + result["test_rows"] == 20


def test_training_handles_unseen_categories():
    df = pd.DataFrame(
        {
            "category": ["A"] * 15 + ["B"] * 4 + ["C"],
            "value": list(range(20)),
            "target": [i % 2 for i in range(20)],
        }
    )

    result = train_baseline_model(
        df=df,
        target_column="target",
        task_type="classification",
        preprocessing_config=PreprocessingConfig(),
    )

    assert result["train_rows"] + result["test_rows"] == 20
    assert result["feature_count"] > 0
    assert result["metrics"]["accuracy"] is not None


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


def test_training_preserves_duplicates_when_disabled():
    df = pd.DataFrame(
        {
            "age": [20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 30],
            "target": [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 0],
        }
    )

    config = PreprocessingConfig(duplicates=DuplicatesConfig(remove=False))

    result = train_baseline_model(
        df=df,
        target_column="target",
        task_type="classification",
        preprocessing_config=config,
    )

    assert result["duplicates_removed"] == 0
    assert result["train_rows"] + result["test_rows"] == 12


def test_tune_endpoint_grid_search_saves_experiment(monkeypatch):
    saved_experiment = {}

    monkeypatch.setattr(
        "routes.models.save_experiment",
        lambda experiment: saved_experiment.update(experiment),
    )

    tuning = {
        "model_type": "logistic_regression",
        "search_method": "grid",
        "param_grid": {
            "model__C": [0.1, 1.0, 10.0],
        },
        "cv": 3,
        "scoring": "accuracy",
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "test_size": "0.2",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["model"] == "Logistic Regression"
    assert result["search_method"] == "grid"
    assert result["cv"] == 3
    assert result["scoring"] == "accuracy"
    assert "model__C" in result["best_params"]
    assert isinstance(result["best_cv_score"], float)
    assert "accuracy" in result["metrics"]

    assert saved_experiment["model_type"] == "logistic_regression"
    assert saved_experiment["search_method"] == "grid"
    assert saved_experiment["best_params"] == result["best_params"]
    assert saved_experiment["best_cv_score"] == result["best_cv_score"]
    assert "preprocessing_config" in saved_experiment
    assert "tuning_config" in saved_experiment

    assert "artifacts" in saved_experiment
    assert saved_experiment["artifacts"]["model_key"].endswith("/model.joblib")
    assert saved_experiment["artifacts"]["holdout_key"].endswith("/holdout.joblib")
    assert saved_experiment["artifacts"]["evaluation_key"].endswith("/evaluation.json")
    assert saved_experiment["artifacts"]["sklearn_version"]
    assert saved_experiment["artifacts"]["model_key"].startswith(
        f"users/{saved_experiment['user_id']}/experiments/{saved_experiment['_id']}/"
    )


def test_tune_endpoint_randomized_search_regression(monkeypatch):
    monkeypatch.setattr(
        "routes.models.save_experiment",
        lambda experiment: None,
    )

    tuning = {
        "model_type": "random_forest_regressor",
        "search_method": "randomized",
        "param_grid": {
            "model__n_estimators": [10, 20],
            "model__max_depth": [None, 3, 5],
        },
        "cv": 3,
        "n_iter": 4,
        "scoring": "auto",
        "random_state": 42,
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "salary",
            "task_type": "regression",
            "test_size": "0.2",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["model"] == "Random Forest Regressor"
    assert result["search_method"] == "randomized"
    assert result["scoring"] == "neg_root_mean_squared_error"
    assert result["best_cv_score"] <= 0
    assert "mae" in result["metrics"]
    assert "rmse" in result["metrics"]
    assert "r2" in result["metrics"]


def test_tune_endpoint_rejects_incompatible_model():
    tuning = {
        "model_type": "random_forest_regressor",
        "search_method": "grid",
        "param_grid": {
            "model__n_estimators": [10, 20],
        },
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 400
    assert "not compatible" in response.json()["detail"]


def test_tune_endpoint_rejects_unsupported_hyperparameter():
    tuning = {
        "model_type": "logistic_regression",
        "search_method": "grid",
        "param_grid": {
            "model__n_estimators": [10, 20],
        },
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 400
    assert "not supported" in response.json()["detail"]


def test_tune_endpoint_rejects_invalid_cv():
    tuning = {
        "model_type": "logistic_regression",
        "search_method": "grid",
        "param_grid": {
            "model__C": [0.1, 1.0],
        },
        "cv": 6,
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 422


def test_tune_endpoint_rejects_oversized_search_space():
    tuning = {
        "model_type": "logistic_regression",
        "search_method": "grid",
        "param_grid": {
            "model__C": [value / 10 for value in range(1, 1002)],
        },
        "cv": 3,
    }

    response = client.post(
        "/api/models/tune",
        data={
            "dataset_id": "test-dataset-id",
            "target_column": "purchased",
            "task_type": "classification",
            "tuning": json.dumps(tuning),
        },
    )

    assert response.status_code == 400
    assert "too large" in response.json()["detail"]


def test_artifact_upload_failure_cleans_up(monkeypatch):
    from routes.models import save_experiment_with_artifacts

    uploaded_keys = []
    cleanup_calls = []

    monkeypatch.setattr(
        "routes.models.serialize_artifact",
        lambda data: b"artifact",
    )

    def mock_upload(data, key, content_type="application/octet-stream"):
        uploaded_keys.append(key)
        if len(uploaded_keys) == 2:
            raise RuntimeError("Upload failed")

    monkeypatch.setattr("routes.models.upload_file", mock_upload)
    monkeypatch.setattr(
        "routes.models.delete_files",
        lambda keys: cleanup_calls.extend(keys),
    )

    experiment = {"_id": "test-exp", "user_id": "test-user"}
    result = {
        "task_type": "classification",
        "model": "Logistic Regression",
        "target_column": "target",
        "feature_count": 3,
        "metrics": {"accuracy": 0.9},
        "fitted_pipeline": object(),
        "holdout_data": {},
    }

    with pytest.raises(RuntimeError, match="Upload failed"):
        save_experiment_with_artifacts(experiment, result)

    assert len(uploaded_keys) == 2
    assert len(cleanup_calls) == 3


def test_database_failure_cleans_up_artifacts(monkeypatch):
    from routes.models import save_experiment_with_artifacts

    uploaded_keys = []
    cleanup_calls = []

    monkeypatch.setattr(
        "routes.models.serialize_artifact",
        lambda data: b"artifact",
    )
    monkeypatch.setattr(
        "routes.models.upload_file",
        lambda data, key, content_type="application/octet-stream": (
            uploaded_keys.append(key)
        ),
    )
    monkeypatch.setattr(
        "routes.models.delete_files",
        lambda keys: cleanup_calls.extend(keys),
    )
    monkeypatch.setattr(
        "routes.models.save_experiment",
        lambda experiment: (_ for _ in ()).throw(RuntimeError("Database save failed")),
    )

    experiment = {"_id": "test-exp", "user_id": "test-user"}
    result = {
        "task_type": "classification",
        "model": "Logistic Regression",
        "target_column": "target",
        "feature_count": 3,
        "metrics": {"accuracy": 0.9},
        "fitted_pipeline": object(),
        "holdout_data": {},
    }

    with pytest.raises(RuntimeError, match="Database save failed"):
        save_experiment_with_artifacts(experiment, result)

    assert len(uploaded_keys) == 3
    assert len(cleanup_calls) == 3


def test_delete_experiment_cleans_up_artifacts(monkeypatch):
    experiment = {
        "_id": "test-experiment-id",
        "user_id": "test-user-id",
        "artifacts": {
            "model_key": "users/test-user-id/experiments/test-experiment-id/model.joblib",
            "holdout_key": "users/test-user-id/experiments/test-experiment-id/holdout.joblib",
            "evaluation_key": "users/test-user-id/experiments/test-experiment-id/evaluation.json",
        },
    }

    deleted_keys = []

    monkeypatch.setattr(
        "routes.experiments.delete_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.delete_files",
        lambda keys: deleted_keys.extend(keys),
    )

    response = client.delete("/api/experiments/test-experiment-id")

    assert response.status_code == 200
    assert response.json()["experiment_id"] == "test-experiment-id"
    assert len(deleted_keys) == 3
    assert all("test-experiment-id" in key for key in deleted_keys)


def test_delete_experiment_not_found(monkeypatch):
    monkeypatch.setattr(
        "routes.experiments.delete_user_experiment",
        lambda experiment_id, user_id: None,
    )

    response = client.delete("/api/experiments/missing-experiment")

    assert response.status_code == 404
    assert response.json()["detail"] == "Experiment not found."


def test_evaluate_classification_endpoint(monkeypatch):
    experiment = {
        "_id": "test-experiment-id",
        "user_id": "test-user-id",
        "task_type": "classification",
        "model": "Logistic Regression",
        "metrics": {"accuracy": 0.9},
        "artifacts": {
            "model_key": (
                "users/test-user-id/experiments/" "test-experiment-id/model.joblib"
            ),
            "holdout_key": (
                "users/test-user-id/experiments/" "test-experiment-id/holdout.joblib"
            ),
            "evaluation_key": (
                "users/test-user-id/experiments/" "test-experiment-id/evaluation.json"
            ),
        },
    }

    holdout = {"X_test": pd.DataFrame({"age": [20, 30]}), "y_test": pd.Series([0, 1])}
    pipeline = object()

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.download_file",
        lambda key: b"model" if key.endswith("model.joblib") else b"holdout",
    )
    monkeypatch.setattr(
        "routes.experiments.deserialize_artifact",
        lambda data: pipeline if data == b"model" else holdout,
    )
    monkeypatch.setattr(
        "routes.experiments.evaluate_classification",
        lambda data: {"confusion_matrix": {"values": [[1, 0], [0, 1]]}},
    )
    monkeypatch.setattr(
        "routes.experiments.calculate_feature_importance",
        lambda *args: [{"feature": "age", "importance_mean": 0.5}],
    )

    response = client.get("/api/experiments/test-experiment-id/evaluation")

    assert response.status_code == 200

    result = response.json()

    assert result["experiment_id"] == "test-experiment-id"
    assert result["task_type"] == "classification"
    assert result["model"] == "Logistic Regression"
    assert result["evaluation"]["confusion_matrix"]["values"] == [
        [1, 0],
        [0, 1],
    ]
    assert result["feature_importance"][0]["feature"] == "age"
    assert result["metrics"]["accuracy"] == 0.9


def test_evaluate_regression_endpoint(monkeypatch):
    experiment = {
        "_id": "test-experiment-id",
        "user_id": "test-user-id",
        "task_type": "regression",
        "model": "Linear Regression",
        "metrics": {"mae": 1.2, "rmse": 1.5, "r2": 0.9},
        "artifacts": {
            "model_key": (
                "users/test-user-id/experiments/" "test-experiment-id/model.joblib"
            ),
            "holdout_key": (
                "users/test-user-id/experiments/" "test-experiment-id/holdout.joblib"
            ),
            "evaluation_key": (
                "users/test-user-id/experiments/" "test-experiment-id/evaluation.json"
            ),
        },
    }

    holdout = {
        "X_test": pd.DataFrame({"area": [1000, 1500]}),
        "y_test": pd.Series([10.0, 15.0]),
    }
    pipeline = object()

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.download_file",
        lambda key: b"model" if key.endswith("model.joblib") else b"holdout",
    )
    monkeypatch.setattr(
        "routes.experiments.deserialize_artifact",
        lambda data: pipeline if data == b"model" else holdout,
    )
    monkeypatch.setattr(
        "routes.experiments.evaluate_regression",
        lambda data: {
            "actual_vs_predicted": {
                "actual": [10.0, 15.0],
                "predicted": [11.0, 14.0],
            }
        },
    )
    monkeypatch.setattr(
        "routes.experiments.calculate_feature_importance",
        lambda *args: [
            {"feature": "area", "importance_mean": 0.5},
        ],
    )

    response = client.get("/api/experiments/test-experiment-id/evaluation")

    assert response.status_code == 200

    result = response.json()

    assert result["task_type"] == "regression"
    assert result["model"] == "Linear Regression"
    assert result["evaluation"]["actual_vs_predicted"]["actual"] == [
        10.0,
        15.0,
    ]
    assert result["feature_importance"][0]["feature"] == "area"
    assert result["metrics"]["mae"] == 1.2


def test_evaluate_experiment_not_found(monkeypatch):
    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: None,
    )

    response = client.get("/api/experiments/nonexistent-id/evaluation")

    assert response.status_code == 404
    assert response.json()["detail"] == "Experiment not found."


def test_evaluate_experiment_without_artifacts(monkeypatch):
    experiment = {
        "_id": "test-experiment-id",
        "task_type": "classification",
        "model": "Logistic Regression",
        "metrics": {"accuracy": 0.9},
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )

    response = client.get("/api/experiments/test-experiment-id/evaluation")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Evaluation artifacts are not available for this experiment."
    )


def create_prediction_pipeline(task_type):
    if task_type == "classification":
        df = pd.DataFrame(
            {
                "age": range(20, 40),
                "salary": range(30000, 50000, 1000),
                "purchased": [0] * 10 + [1] * 10,
            }
        )
        result = train_baseline_model(
            df=df,
            target_column="purchased",
            task_type="classification",
        )
    else:
        df = pd.DataFrame(
            {
                "area": range(500, 2500, 100),
                "bedrooms": [2, 3, 4, 2, 3] * 4,
                "price": [100, 150, 200, 120, 170] * 4,
            }
        )
        result = train_baseline_model(
            df=df,
            target_column="price",
            task_type="regression",
        )

    return result["fitted_pipeline"]


def test_regression_prediction_endpoint(monkeypatch):
    pipeline = create_prediction_pipeline("regression")

    experiment = {
        "_id": "test-experiment-id",
        "task_type": "regression",
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict",
        json={
            "features": {
                "bedrooms": 3,
                "area": 1500,
            }
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["experiment_id"] == "test-experiment-id"
    assert result["task_type"] == "regression"
    assert isinstance(result["prediction"], (int, float))


def test_classification_prediction_endpoint(monkeypatch):
    pipeline = create_prediction_pipeline("classification")

    experiment = {
        "_id": "test-experiment-id",
        "task_type": "classification",
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict",
        json={
            "features": {
                "salary": 45000,
                "age": 35,
            }
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["experiment_id"] == "test-experiment-id"
    assert result["task_type"] == "classification"
    assert result["prediction"] in [0, 1]
    assert "prediction_probabilities" in result

    probabilities = result["prediction_probabilities"]

    assert len(probabilities) == 2
    assert sum(item["probability"] for item in probabilities) == pytest.approx(1.0)


def test_regression_batch_prediction_endpoint(monkeypatch):
    pipeline = create_prediction_pipeline("regression")

    experiment = {
        "_id": "test-experiment-id",
        "task_type": "regression",
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    csv_content = b"bedrooms,area\n" b"3,1500\n" b"4,2000\n"

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": ("input.csv", csv_content, "text/csv"),
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]

    result = pd.read_csv(pd.io.common.StringIO(response.text))

    assert list(result.columns) == [
        "area",
        "bedrooms",
        "prediction",
    ]
    assert len(result) == 2
    assert result["prediction"].notna().all()


def test_classification_batch_prediction_endpoint(monkeypatch):
    pipeline = create_prediction_pipeline("classification")

    experiment = {
        "_id": "test-experiment-id",
        "task_type": "classification",
    }

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: experiment,
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    csv_content = b"salary,age\n" b"45000,35\n" b"40000,30\n"

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": ("input.csv", csv_content, "text/csv"),
        },
    )

    assert response.status_code == 200

    result = pd.read_csv(pd.io.common.StringIO(response.text))

    assert len(result) == 2
    assert "prediction" in result.columns
    assert "probability_0" in result.columns
    assert "probability_1" in result.columns

    for _, row in result.iterrows():
        assert row["probability_0"] + row["probability_1"] == pytest.approx(1.0)


def test_batch_prediction_rejects_non_csv_file(monkeypatch):
    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={"file": ("input.txt", b"hello", "text/plain")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Please upload a CSV file."


def test_batch_prediction_rejects_missing_columns(monkeypatch):
    pipeline = create_prediction_pipeline("regression")

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={"file": ("input.csv", b"area\n1500\n", "text/csv")},
    )

    assert response.status_code == 422
    assert "bedrooms" in response.json()["detail"]["missing_features"]


def test_batch_prediction_rejects_unexpected_columns(monkeypatch):
    pipeline = create_prediction_pipeline("regression")

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": (
                "input.csv",
                b"area,bedrooms,extra\n1500,3,10\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 422
    assert "extra" in response.json()["detail"]["unexpected_features"]


def test_batch_prediction_rejects_duplicate_headers(monkeypatch):
    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": (
                "input.csv",
                b"area,bedrooms,area\n1500,3,1600\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == ("Duplicate column names are not allowed.")


def test_batch_prediction_rejects_empty_file(monkeypatch):
    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={"file": ("empty.csv", b"", "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "The uploaded CSV file is empty."


def test_batch_prediction_rejects_invalid_numeric_values(monkeypatch):
    pipeline = create_prediction_pipeline("regression")

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": (
                "input.csv",
                b"area,bedrooms\ninvalid,3\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 422
    assert "area" in response.json()["detail"]


def test_batch_prediction_experiment_not_found(monkeypatch):
    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: None,
    )

    response = client.post(
        "/api/experiments/missing-id/predict/batch",
        files={"file": ("input.csv", b"area,bedrooms\n1500,3\n", "text/csv")},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Experiment not found."


def test_batch_prediction_rejects_excessive_rows(monkeypatch):
    pipeline = create_prediction_pipeline("regression")

    monkeypatch.setattr(
        "routes.experiments.get_user_experiment",
        lambda experiment_id, user_id: {"_id": experiment_id},
    )
    monkeypatch.setattr(
        "routes.experiments.load_experiment_model",
        lambda experiment, user_id: pipeline,
    )
    monkeypatch.setattr("routes.experiments.MAX_BATCH_ROWS", 1)

    response = client.post(
        "/api/experiments/test-experiment-id/predict/batch",
        files={
            "file": (
                "input.csv",
                b"area,bedrooms\n1500,3\n2000,4\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 413
