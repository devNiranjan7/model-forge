from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ModelType = Literal[
    "logistic_regression",
    "decision_tree_classifier",
    "random_forest_classifier",
    "linear_regression",
    "ridge",
    "decision_tree_regressor",
    "random_forest_regressor",
]

SearchMethod = Literal["grid", "randomized"]

ScoringMethod = Literal[
    "auto",
    "accuracy",
    "f1_weighted",
    "neg_root_mean_squared_error",
    "neg_mean_absolute_error",
    "r2",
]


class TuningConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model_type: ModelType
    search_method: SearchMethod = "randomized"
    param_grid: dict[str, list] = Field(min_length=1)
    cv: int = Field(default=5, ge=2, le=5)
    n_iter: int = Field(default=20, ge=1, le=30)
    scoring: ScoringMethod = "auto"
    random_state: int = Field(default=42, ge=0)
