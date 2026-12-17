import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_selection import SelectKBest, f_classif, f_regression


class FeatureCleaner(BaseEstimator, TransformerMixin):
    def fit(self, X, y=None):
        if not isinstance(X, pd.DataFrame):
            raise TypeError("FeatureCleaner requires a pandas DataFrame.")
        non_empty_columns = X.columns[X.notna().any()]
        self.columns_ = [
            column for column in non_empty_columns if X[column].nunique(dropna=True) > 1
        ]
        if not self.columns_:
            raise ValueError("No usable feature column remain.")
        return self

    def transform(self, X):
        data = X.loc[:, self.columns_].copy()
        for column in data.columns:
            if pd.api.types.is_bool_dtype(data[column].dtype):
                data[column] = data[column].astype("float64")
        return data


class IQRClipper(BaseEstimator, TransformerMixin):
    def __init__(self, factor: float = 1.5):
        self.factor = factor

    def fit(self, X, y=None):
        X = np.asarray(X, dtype=float)
        q1 = np.nanpercentile(X, 25, axis=0)
        q3 = np.nanpercentile(X, 75, axis=0)
        iqr = q3 - q1
        self.lower_bounds_ = q1 - self.factor * iqr
        self.upper_bounds_ = q3 + self.factor * iqr
        return self

    def transform(self, X):
        X = np.asarray(X, dtype=float)
        return np.clip(X, self.lower_bounds_, self.upper_bounds_)


class AdaptiveSelectKBest(BaseEstimator, TransformerMixin):
    def __init__(self, k: int = 10, task_type: str = "classification"):
        self.k = k
        self.task_type = task_type

    def fit(self, X, y):
        score_func = f_classif if self.task_type == "classification" else f_regression
        selected_k = min(self.k, X.shape[1])
        self.selector_ = SelectKBest(score_func=score_func, k=selected_k)
        self.selector_.fit(X, y)
        return self

    def transform(self, X):
        return self.selector_.transform(X)
