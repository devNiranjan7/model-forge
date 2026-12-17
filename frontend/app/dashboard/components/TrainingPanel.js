export default function TrainingPanel({
    dataset,
    activeDatasetId,
    targetColumn,
    taskType,
    testSize,
    preprocessingConfig,
    onPreprocessingConfigChange,
    isTraining,
    trainingError,
    trainingResult,
    onTargetColumnChange,
    onTaskTypeChange,
    onTestSizeChange,
    onTrain,
}) {
    function updatePreprocessingConfig(section, key, value) {
        onPreprocessingConfigChange((current) => ({
            ...current,
            [section]: {
                ...current[section],
                [key]: value,
            },
        }));
    }

    return (
        <>
            {dataset && activeDatasetId && (
                <section
                    id="training"
                    className="mt-8 rounded-2xl border border-(--border) bg-white p-6 sm:p-8"
                >
                    <div className="mb-6">
                        <h2 className="text-xl font-semibold">
                            Baseline Model Training
                        </h2>
                        <p className="mt-2 text-sm text-(--muted)">
                            Train a baseline model and evaluate its performance
                            on unseen data.
                        </p>
                    </div>
                    <form onSubmit={onTrain} className="space-y-5">
                        <div>
                            <label
                                htmlFor="target-column"
                                className="mb-2 block text-sm font-medium"
                            >
                                Target Column
                            </label>
                            <select
                                id="target-column"
                                value={targetColumn}
                                onChange={(event) =>
                                    onTargetColumnChange(event.target.value)
                                }
                                required
                                className="w-full rounded-lg border border-(--border) bg-white p-3 text-sm"
                            >
                                <option value="">Select target column</option>
                                {Object.keys(dataset.column_types || {}).map(
                                    (column) => (
                                        <option key={column} value={column}>
                                            {column}
                                        </option>
                                    ),
                                )}
                            </select>
                            <p className="mt-1 text-xs text-(--muted)">
                                Choose the column you want to predict.
                            </p>
                        </div>
                        <div className="grid gap-5 sm:grid-cols-2">
                            <div>
                                <label
                                    htmlFor="task-type"
                                    className="mb-2 block text-sm font-medium"
                                >
                                    Machine Learning Task
                                </label>
                                <select
                                    id="task-type"
                                    value={taskType}
                                    onChange={(event) =>
                                        onTaskTypeChange(event.target.value)
                                    }
                                    className="w-full rounded-lg border border-(--border) bg-white p-3 text-sm"
                                >
                                    <option value="classification">
                                        Classification
                                    </option>
                                    <option value="regression">
                                        Regression
                                    </option>
                                </select>
                            </div>
                            <div>
                                <label
                                    htmlFor="test-size"
                                    className="mb-2 block text-sm font-medium"
                                >
                                    Test Data Split
                                </label>
                                <select
                                    id="test-size"
                                    value={testSize}
                                    onChange={(event) =>
                                        onTestSizeChange(event.target.value)
                                    }
                                    className="w-full rounded-lg border border-(--border) bg-white p-3 text-sm"
                                >
                                    <option value="0.1">10%</option>
                                    <option value="0.2">20%</option>
                                    <option value="0.3">30%</option>
                                    <option value="0.4">40%</option>
                                </select>
                            </div>
                        </div>
                        <details className="rounded-xl border border-(--border) p-4">
                            <summary className="cursor-pointer font-semibold">
                                Advanced Preprocessing
                                <p className="mt-1 text-xs font-normal text-(--muted)">
                                    Customize how your dataset is prepared
                                    before model training.
                                </p>
                            </summary>
                            <div className="mt-6 space-y-6">
                                <div>
                                    <h3 className="mb-3 text-sm font-semibold">
                                        Missing Value Handling
                                    </h3>
                                    <div className="grid gap-4 sm:grid-cols-2">
                                        <div>
                                            <label className="mb-2 block text-sm">
                                                Numeric Columns
                                            </label>
                                            <select
                                                value={
                                                    preprocessingConfig
                                                        .missing_values
                                                        .numeric_strategy
                                                }
                                                onChange={(event) =>
                                                    updatePreprocessingConfig(
                                                        "missing_values",
                                                        "numeric_strategy",
                                                        event.target.value,
                                                    )
                                                }
                                                className="w-full rounded-lg border border-(--border) bg-white p-3 text-sm"
                                            >
                                                <option value="mean">
                                                    Mean
                                                </option>
                                                <option value="median">
                                                    Median
                                                </option>
                                                <option value="most_frequent">
                                                    Most Frequent
                                                </option>
                                                <option value="constant">
                                                    Constant
                                                </option>
                                            </select>
                                        </div>
                                        <div>
                                            <label className="mb-2 block text-sm">
                                                Categorical Columns
                                            </label>
                                            <select
                                                value={
                                                    preprocessingConfig
                                                        .missing_values
                                                        .categorical_strategy
                                                }
                                                onChange={(event) =>
                                                    updatePreprocessingConfig(
                                                        "missing_values",
                                                        "categorical_strategy",
                                                        event.target.value,
                                                    )
                                                }
                                                className="w-full rounded-lg border border-(--border) bg-white p-3 text-sm"
                                            >
                                                <option value="most_frequent">
                                                    Most Frequent
                                                </option>
                                                <option value="constant">
                                                    Constant
                                                </option>
                                            </select>
                                        </div>
                                    </div>
                                    {preprocessingConfig.missing_values
                                        .numeric_strategy === "constant" && (
                                        <div className="mt-4">
                                            <label className="mb-2 block text-sm">
                                                Numeric Fill Value
                                            </label>
                                            <input
                                                type="number"
                                                value={
                                                    preprocessingConfig
                                                        .missing_values
                                                        .numeric_fill_value
                                                }
                                                onChange={(event) => {
                                                    const value =
                                                        event.target.value;
                                                    updatePreprocessingConfig(
                                                        "missing_values",
                                                        "numeric_fill_value",
                                                        value === ""
                                                            ? ""
                                                            : Number(value),
                                                    );
                                                }}
                                                required
                                                className="w-full rounded-lg border border-(--border) bg-white p-3 text-sm"
                                            />
                                        </div>
                                    )}
                                    {preprocessingConfig.missing_values
                                        .categorical_strategy ===
                                        "constant" && (
                                        <div className="mt-4">
                                            <label className="mb-2 block text-sm">
                                                Categorical Fill Value
                                            </label>
                                            <input
                                                type="text"
                                                value={
                                                    preprocessingConfig
                                                        .missing_values
                                                        .categorical_fill_value
                                                }
                                                onChange={(event) =>
                                                    updatePreprocessingConfig(
                                                        "missing_values",
                                                        "categorical_fill_value",
                                                        event.target.value,
                                                    )
                                                }
                                                className="w-full rounded-lg border border-(--border) bg-white p-3 text-sm"
                                            />
                                        </div>
                                    )}
                                </div>
                                <div className="border-t border-(--border) pt-5">
                                    <h3 className="mb-3 text-sm font-semibold">
                                        Duplicate Rows
                                    </h3>
                                    <label className="flex items-center gap-3 text-sm">
                                        <input
                                            type="checkbox"
                                            checked={
                                                preprocessingConfig.duplicates
                                                    .remove
                                            }
                                            onChange={(event) =>
                                                updatePreprocessingConfig(
                                                    "duplicates",
                                                    "remove",
                                                    event.target.checked,
                                                )
                                            }
                                            className="h-4 w-4 accent-(--forest)"
                                        />
                                        Remove duplicate rows before training
                                    </label>
                                    <p className="mt-1 text-xs text-(--muted)">
                                        Exact duplicate rows will be removed
                                        from the dataset.
                                    </p>
                                </div>
                                <div className="border-t border-(--border) pt-5">
                                    <h3 className="mb-3 text-sm font-semibold">
                                        Categorical Encoding
                                    </h3>
                                    <label
                                        htmlFor="encoding-strategy"
                                        className="mb-2 block text-sm"
                                    >
                                        Encoding Strategy
                                    </label>
                                    <select
                                        id="encoding-strategy"
                                        value={
                                            preprocessingConfig.encoding
                                                .categorical_strategy
                                        }
                                        onChange={(event) =>
                                            updatePreprocessingConfig(
                                                "encoding",
                                                "categorical_strategy",
                                                event.target.value,
                                            )
                                        }
                                        className="w-full rounded-lg border border-(--border) bg-white p-3 text-sm"
                                    >
                                        <option value="one_hot">
                                            One-Hot Encoding
                                        </option>
                                        <option value="ordinal">
                                            Ordinal Encoding
                                        </option>
                                    </select>
                                    <p className="mt-1 text-xs text-(--muted)">
                                        Ordinal encoding assigns numeric values
                                        to categories. Use it when categories
                                        have a meaningful natural order.
                                    </p>
                                </div>
                                <div className="border-t border-(--border) pt-5">
                                    <h3 className="mb-3 text-sm font-semibold">
                                        Feature Scaling
                                    </h3>
                                    <label
                                        htmlFor="scaling-strategy"
                                        className="mb-2 block text-sm"
                                    >
                                        Scaling Strategy
                                    </label>
                                    <select
                                        id="scaling-strategy"
                                        value={
                                            preprocessingConfig.scaling
                                                .numeric_strategy
                                        }
                                        onChange={(event) =>
                                            updatePreprocessingConfig(
                                                "scaling",
                                                "numeric_strategy",
                                                event.target.value,
                                            )
                                        }
                                        className="w-full rounded-lg border border-(--border) bg-white p-3 text-sm"
                                    >
                                        <option value="standard">
                                            Standard Scaling
                                        </option>
                                        <option value="minmax">
                                            Min-Max Scaling
                                        </option>
                                        <option value="none">No Scaling</option>
                                    </select>
                                    <p className="mt-1 text-xs text-(--muted)">
                                        Standard scaling centers values around
                                        zero. Min-Max scales values to a range
                                        between 0 and 1.
                                    </p>
                                </div>
                                <div className="border-t border-(--border) pt-5">
                                    <h3 className="mb-3 text-sm font-semibold">
                                        Outlier Handling
                                    </h3>
                                    <label
                                        htmlFor="outlier-method"
                                        className="mb-2 block text-sm"
                                    >
                                        Outlier Strategy
                                    </label>
                                    <select
                                        id="outlier-method"
                                        value={
                                            preprocessingConfig.outliers.method
                                        }
                                        onChange={(event) =>
                                            updatePreprocessingConfig(
                                                "outliers",
                                                "method",
                                                event.target.value,
                                            )
                                        }
                                        className="w-full rounded-lg border border-(--border) bg-white p-3 text-sm"
                                    >
                                        <option value="none">None</option>
                                        <option value="iqr">
                                            IQR Clipping
                                        </option>
                                    </select>
                                    {preprocessingConfig.outliers.method ===
                                        "iqr" && (
                                        <div className="mt-4">
                                            <label
                                                htmlFor="iqr-factor"
                                                className="mb-2 block text-sm"
                                            >
                                                IQR Factor
                                            </label>
                                            <input
                                                id="iqr-factor"
                                                type="number"
                                                min="0.1"
                                                step="0.1"
                                                value={
                                                    preprocessingConfig.outliers
                                                        .factor
                                                }
                                                required
                                                onChange={(event) => {
                                                    const value =
                                                        event.target.value;
                                                    updatePreprocessingConfig(
                                                        "outliers",
                                                        "factor",
                                                        value === ""
                                                            ? ""
                                                            : Number(value),
                                                    );
                                                }}
                                                className="w-full rounded-lg border border-(--border) bg-white p-3 text-sm"
                                            />
                                            <p className="mt-1 text-xs text-(--muted)">
                                                Controls how far values can
                                                extend beyond the IQR bounds.
                                                The default is 1.5.
                                            </p>
                                        </div>
                                    )}
                                </div>
                                <div className="border-t border-(--border) pt-5">
                                    <h3 className="mb-3 text-sm font-semibold">
                                        Feature Selection
                                    </h3>
                                    <label
                                        htmlFor="feature-selection-method"
                                        className="mb-2 block text-sm"
                                    >
                                        Selection Strategy
                                    </label>
                                    <select
                                        id="feature-selection-method"
                                        value={
                                            preprocessingConfig
                                                .feature_selection.method
                                        }
                                        onChange={(event) =>
                                            updatePreprocessingConfig(
                                                "feature_selection",
                                                "method",
                                                event.target.value,
                                            )
                                        }
                                        className="w-full rounded-lg border border-(--border) bg-white p-3 text-sm"
                                    >
                                        <option value="none">None</option>
                                        <option value="variance">
                                            Variance Threshold
                                        </option>
                                        <option value="select_k_best">
                                            Select K Best
                                        </option>
                                    </select>
                                    {preprocessingConfig.feature_selection
                                        .method === "select_k_best" && (
                                        <div className="mt-4">
                                            <label
                                                htmlFor="feature-selection-k"
                                                className="mb-2 block text-sm"
                                            >
                                                Number of Features (K)
                                            </label>
                                            <input
                                                id="feature-selection-k"
                                                type="number"
                                                min="1"
                                                step="1"
                                                value={
                                                    preprocessingConfig
                                                        .feature_selection.k
                                                }
                                                onChange={(event) => {
                                                    const value =
                                                        event.target.value;
                                                    updatePreprocessingConfig(
                                                        "feature_selection",
                                                        "k",
                                                        value === ""
                                                            ? ""
                                                            : Number(value),
                                                    );
                                                }}
                                                required
                                                className="w-full rounded-lg border border-(--border) bg-white p-3 text-sm"
                                            />
                                            <p className="mt-1 text-xs text-(--muted)">
                                                Selects the K most relevant
                                                features based on the training
                                                data.
                                            </p>
                                        </div>
                                    )}
                                </div>
                            </div>
                        </details>
                        {trainingError && (
                            <p
                                role="alert"
                                className="rounded-lg bg-red-50 p-3 text-sm text-red-700"
                            >
                                {trainingError}
                            </p>
                        )}
                        <button
                            type="submit"
                            disabled={isTraining || !targetColumn}
                            className="rounded-lg bg-(--forest) px-5 py-3 text-sm font-medium text-white transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                            {isTraining
                                ? "Training Model..."
                                : "Train Baseline Model"}
                        </button>
                    </form>
                </section>
            )}
            {trainingResult && (
                <section className="mt-6 rounded-2xl border border-(--border) bg-white p-6 sm:p-8">
                    <div className="mb-6">
                        <h2 className="text-xl font-semibold">
                            Training Results
                        </h2>
                        <p className="mt-2 text-sm text-(--muted)">
                            {trainingResult.model} · {trainingResult.task_type}
                        </p>
                    </div>
                    <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-3">
                        {[
                            {
                                label: "Training Rows",
                                value: trainingResult.train_rows,
                            },
                            {
                                label: "Testing Rows",
                                value: trainingResult.test_rows,
                            },
                            {
                                label: "Features Used",
                                value: trainingResult.feature_count,
                            },
                        ].map((item) => (
                            <div
                                key={item.label}
                                className="rounded-xl bg-background p-4"
                            >
                                <p className="text-sm text-(--muted)">
                                    {item.label}
                                </p>
                                <p className="mt-2 text-2xl font-semibold">
                                    {Number(item.value).toLocaleString()}
                                </p>
                            </div>
                        ))}
                    </div>
                    <h3 className="mb-4 font-semibold">Evaluation Metrics</h3>
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                        {Object.entries(trainingResult.metrics || {}).map(
                            ([metric, value]) => (
                                <div
                                    key={metric}
                                    className="rounded-xl border border-(--border) p-4"
                                >
                                    <p className="text-sm capitalize text-(--muted)">
                                        {metric.replaceAll("_", " ")}
                                    </p>
                                    <p className="mt-2 text-2xl font-semibold">
                                        {value == null
                                            ? "—"
                                            : Number(value).toLocaleString(
                                                  undefined,
                                                  {
                                                      maximumFractionDigits: 4,
                                                  },
                                              )}
                                    </p>
                                </div>
                            ),
                        )}
                    </div>
                </section>
            )}
        </>
    );
}
