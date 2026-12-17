import numpy as np
import pandas as pd

from dataset_analysis import inspect_dataframe


def test_inspect_dataframe_handles_infinity_values():
    df = pd.DataFrame(
        {
            "age": [20, 30, np.inf, 40, -np.inf],
            "salary": [30000, 40000, 50000, np.inf, 60000],
            "city": ["Delhi", "Mumbai", "Pune", "Delhi", "Mumbai"],
        }
    )

    result = inspect_dataframe(df)

    assert result["total_missing"] == 3
    assert result["missing_by_column"] == {
        "age": 2,
        "salary": 1,
        "city": 0,
    }

    assert result["numeric_stats"]["age"]["max"] == 40.0
    assert result["numeric_stats"]["salary"]["max"] == 60000.0

    assert df["age"].iloc[2] == np.inf
    assert df["age"].iloc[4] == -np.inf
    assert df["salary"].iloc[3] == np.inf
