import numpy as np
import pandas as pd
from artifacts import deserialize_artifact, serialize_artifact


def test_artifact_serialization():
    original = {
        "features": pd.DataFrame({"age": [20, 25, 30]}),
        "target": pd.Series([0, 1, 0]),
        "predictions": np.array([0, 1, 0]),
    }

    serialized = serialize_artifact(original)
    restored = deserialize_artifact(serialized)

    pd.testing.assert_frame_equal(
        restored["features"],
        original["features"],
    )
    pd.testing.assert_series_equal(
        restored["target"],
        original["target"],
    )
    np.testing.assert_array_equal(
        restored["predictions"],
        original["predictions"],
    )
