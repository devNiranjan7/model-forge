from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MissingValuesConfig(StrictSchema):
    numeric_strategy: Literal["mean", "median", "most_frequent", "constant"] = "median"

    categorical_strategy: Literal["most_frequent", "constant"] = "most_frequent"

    numeric_fill_value: float = 0
    categorical_fill_value: str = "Unknown"


class DuplicatesConfig(StrictSchema):
    remove: bool = True


class EncodingConfig(StrictSchema):
    categorical_strategy: Literal["one_hot", "ordinal"] = "one_hot"


class ScalingConfig(StrictSchema):
    numeric_strategy: Literal["standard", "minmax", "none"] = "standard"


class OutliersConfig(StrictSchema):
    method: Literal["none", "iqr"] = "none"

    factor: float = Field(default=1.5, gt=0)


class FeatureSelectionConfig(StrictSchema):
    method: Literal["none", "variance", "select_k_best"] = "none"

    k: int = Field(default=10, ge=1)


class PreprocessingConfig(StrictSchema):
    missing_values: MissingValuesConfig = Field(default_factory=MissingValuesConfig)

    duplicates: DuplicatesConfig = Field(default_factory=DuplicatesConfig)

    encoding: EncodingConfig = Field(default_factory=EncodingConfig)

    scaling: ScalingConfig = Field(default_factory=ScalingConfig)

    outliers: OutliersConfig = Field(default_factory=OutliersConfig)

    feature_selection: FeatureSelectionConfig = Field(
        default_factory=FeatureSelectionConfig
    )
