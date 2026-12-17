from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression, Ridge
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from sklearn.base import clone

MODEL_CONFIGS = {
    "logistic_regression": {
        "task_type": "classification",
        "model": LogisticRegression(max_iter=1000),
        "allowed_params": {
            "model__C",
            "model__class_weight",
            "model__max_iter",
        },
    },
    "decision_tree_classifier": {
        "task_type": "classification",
        "model": DecisionTreeClassifier(random_state=42),
        "allowed_params": {
            "model__criterion",
            "model__max_depth",
            "model__min_samples_split",
            "model__min_samples_leaf",
            "model__class_weight",
        },
    },
    "random_forest_classifier": {
        "task_type": "classification",
        "model": RandomForestClassifier(random_state=42, n_jobs=1),
        "allowed_params": {
            "model__n_estimators",
            "model__criterion",
            "model__max_depth",
            "model__min_samples_split",
            "model__min_samples_leaf",
            "model__max_features",
            "model__class_weight",
        },
    },
    "linear_regression": {
        "task_type": "regression",
        "model": LinearRegression(),
        "allowed_params": {
            "model__fit_intercept",
            "model__positive",
        },
    },
    "ridge": {
        "task_type": "regression",
        "model": Ridge(),
        "allowed_params": {
            "model__alpha",
            "model__fit_intercept",
            "model__positive",
        },
    },
    "decision_tree_regressor": {
        "task_type": "regression",
        "model": DecisionTreeRegressor(random_state=42),
        "allowed_params": {
            "model__criterion",
            "model__max_depth",
            "model__min_samples_split",
            "model__min_samples_leaf",
            "model__max_features",
        },
    },
    "random_forest_regressor": {
        "task_type": "regression",
        "model": RandomForestRegressor(random_state=42, n_jobs=1),
        "allowed_params": {
            "model__n_estimators",
            "model__criterion",
            "model__max_depth",
            "model__min_samples_split",
            "model__min_samples_leaf",
            "model__max_features",
        },
    },
}


def get_model_config(model_type: str) -> dict:
    config = MODEL_CONFIGS.get(model_type)
    if config is None:
        raise ValueError(f"Unsupported model type: {model_type}")

    return config


def build_model(model_type: str):
    return clone(get_model_config(model_type)["model"])


def get_allowed_params(model_type: str) -> set[str]:
    return get_model_config(model_type)["allowed_params"]


def get_model_task_type(model_type: str) -> str:
    return get_model_config(model_type)["task_type"]
