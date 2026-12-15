export const TUNING_MODELS = {
    classification: [
        { value: "logistic_regression", label: "Logistic Regression" },
        {
            value: "decision_tree_classifier",
            label: "Decision Tree Classifier",
        },
        {
            value: "random_forest_classifier",
            label: "Random Forest Classifier",
        },
    ],
    regression: [
        { value: "linear_regression", label: "Linear Regression" },
        { value: "ridge", label: "Ridge Regression" },
        { value: "decision_tree_regressor", label: "Decision Tree Regressor" },
        { value: "random_forest_regressor", label: "Random Forest Regressor" },
    ],
};

export const DEFAULT_PARAM_GRIDS = {
    logistic_regression: {
        model__C: [0.1, 1, 10],
        model__class_weight: [null, "balanced"],
    },
    decision_tree_classifier: {
        model__criterion: ["gini", "entropy"],
        model__max_depth: [null, 5, 10],
    },
    random_forest_classifier: {
        model__n_estimators: [100, 200],
        model__max_depth: [null, 10, 20],
    },
    linear_regression: {
        model__fit_intercept: [true, false],
        model__positive: [true, false],
    },
    ridge: {
        model__alpha: [0.1, 1, 10, 100],
    },
    decision_tree_regressor: {
        model__criterion: ["squared_error", "absolute_error"],
        model__max_depth: [null, 5, 10],
    },
    random_forest_regressor: {
        model__n_estimators: [100, 200],
        model__max_depth: [null, 10, 20],
    },
};
