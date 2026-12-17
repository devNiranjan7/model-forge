import { DEFAULT_PARAM_GRIDS, TUNING_MODELS } from "../../../lib/tuning.js";
import { useEffect, useState } from "react";

export default function TuningPanel({
    taskType,
    tuningConfig,
    onTuningConfigChange,
    isTuning,
    tuningError,
    tuningResult,
    onTune,
}) {
    function updateConfig(key, value) {
        onTuningConfigChange((current) => ({
            ...current,
            [key]: value,
        }));
    }

    function handleModelChange(modelType) {
        onTuningConfigChange((current) => ({
            ...current,
            model_type: modelType,
            param_grid: DEFAULT_PARAM_GRIDS[modelType],
        }));
    }

    const models = TUNING_MODELS[taskType];

    const [parameterInputs, setParameterInputs] = useState({});
    const [parameterError, setParameterError] = useState("");

    useEffect(() => {
        setParameterInputs(
            Object.fromEntries(
                Object.entries(tuningConfig.param_grid).map(
                    ([parameter, values]) => [
                        parameter,
                        values
                            .map((value) =>
                                value === null ? "null" : String(value),
                            )
                            .join(", "),
                    ],
                ),
            ),
        );
    }, [tuningConfig.model_type]);

    function parseParameterValues(value) {
        return value
            .split(",")
            .map((item) => item.trim())
            .filter((item) => item !== "")
            .map((trimmed) => {
                if (trimmed === "null") return null;
                if (trimmed === "true") return true;
                if (trimmed === "false") return false;
                if (!Number.isNaN(Number(trimmed))) {
                    return Number(trimmed);
                }
                return trimmed;
            });
    }

    function updateParameterGrid(parameter, value) {
        setParameterInputs((current) => ({
            ...current,
            [parameter]: value,
        }));

        const entries = value.split(",").map((item) => item.trim());
        if (entries.some((item) => item === "")) {
            setParameterError(
                "Remove empty values between commas in the hyperparameter search space.",
            );
            return;
        }
        const parsedValues = parseParameterValues(value);

        onTuningConfigChange((current) => ({
            ...current,
            param_grid: {
                ...current.param_grid,
                [parameter]: parsedValues,
            },
        }));

        setParameterError("");
    }

    function handleTuneClick() {
        if (parameterError) {
            return;
        }
        const hasEmptyParameter = Object.entries(tuningConfig.param_grid).some(
            ([parameter, values]) => {
                const inputValue = parameterInputs[parameter] ?? "";

                return (
                    !inputValue.trim() ||
                    !Array.isArray(values) ||
                    values.length === 0
                );
            },
        );

        if (
            Object.keys(tuningConfig.param_grid).length === 0 ||
            hasEmptyParameter
        ) {
            setParameterError(
                "Please provide at least one valid value for every hyperparameter.",
            );
            return;
        }

        setParameterError("");
        onTune();
    }

    return (
        <section
            id="tuning"
            className="mt-8 rounded-2xl border border-gray-200 bg-white p-6"
        >
            <div className="mb-6">
                <h2 className="text-xl font-semibold text-gray-900">
                    Hyperparameter Optimization
                </h2>
                <p className="mt-1 text-sm text-gray-500">
                    Find better model configurations using cross-validation and
                    automated hyperparameter search.
                </p>
            </div>
            <div className="grid gap-5 sm:grid-cols-2">
                <div>
                    <label
                        htmlFor="tuning-model"
                        className="mb-2 block text-sm font-medium text-gray-700"
                    >
                        Model
                    </label>
                    <select
                        id="tuning-model"
                        value={tuningConfig.model_type}
                        onChange={(event) =>
                            handleModelChange(event.target.value)
                        }
                        disabled={isTuning}
                        className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
                    >
                        {models.map((model) => (
                            <option key={model.value} value={model.value}>
                                {model.label}
                            </option>
                        ))}
                    </select>
                </div>
                <div>
                    <label
                        htmlFor="tuning-search-method"
                        className="mb-2 block text-sm font-medium text-gray-700"
                    >
                        Search Method
                    </label>
                    <select
                        id="tuning-search-method"
                        value={tuningConfig.search_method}
                        onChange={(event) =>
                            updateConfig("search_method", event.target.value)
                        }
                        disabled={isTuning}
                        className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
                    >
                        <option value="grid">Grid Search</option>
                        <option value="randomized">Randomized Search</option>
                    </select>
                </div>
                <div>
                    <label
                        htmlFor="tuning-cv"
                        className="mb-2 block text-sm font-medium text-gray-700"
                    >
                        Cross-Validation Folds
                    </label>
                    <select
                        id="tuning-cv"
                        value={tuningConfig.cv}
                        onChange={(event) =>
                            updateConfig("cv", Number(event.target.value))
                        }
                        disabled={isTuning}
                        className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
                    >
                        {[2, 3, 4, 5].map((value) => (
                            <option key={value} value={value}>
                                {value} folds
                            </option>
                        ))}
                    </select>
                </div>
                {tuningConfig.search_method === "randomized" && (
                    <div>
                        <label
                            htmlFor="tuning-iterations"
                            className="mb-2 block text-sm font-medium text-gray-700"
                        >
                            Number of Iterations
                        </label>
                        <select
                            id="tuning-iterations"
                            value={tuningConfig.n_iter}
                            onChange={(event) =>
                                updateConfig(
                                    "n_iter",
                                    Number(event.target.value),
                                )
                            }
                            disabled={isTuning}
                            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
                        >
                            {[5, 10, 20, 30].map((value) => (
                                <option key={value} value={value}>
                                    {value} iterations
                                </option>
                            ))}
                        </select>
                    </div>
                )}
            </div>
            <div className="mt-5">
                <label
                    htmlFor="tuning-scoring"
                    className="mb-2 block text-sm font-medium text-gray-700"
                >
                    Optimization Metric
                </label>
                <select
                    id="tuning-scoring"
                    value={tuningConfig.scoring}
                    onChange={(event) =>
                        updateConfig("scoring", event.target.value)
                    }
                    disabled={isTuning}
                    className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm sm:max-w-md"
                >
                    {taskType === "classification" ? (
                        <>
                            <option value="auto">
                                F1 Weighted (Recommended)
                            </option>
                            <option value="accuracy">Accuracy</option>
                            <option value="f1_weighted">F1 Weighted</option>
                        </>
                    ) : (
                        <>
                            <option value="auto">RMSE (Recommended)</option>
                            <option value="neg_root_mean_squared_error">
                                RMSE
                            </option>
                            <option value="neg_mean_absolute_error">MAE</option>
                            <option value="r2">R² Score</option>
                        </>
                    )}
                </select>
                <p className="mt-1 text-xs text-gray-500">
                    The search selects the model that performs best on this
                    metric during cross-validation.
                </p>
            </div>
            <div className="mt-6 border-t border-gray-100 pt-5">
                <h3 className="text-sm font-semibold text-gray-900">
                    Hyperparameter Search Space
                </h3>
                <p className="mt-1 text-xs text-gray-500">
                    Edit the candidate values for each parameter. Separate
                    values with commas. Use null for unlimited/default values.
                </p>
                <div className="mt-4 grid gap-4 sm:grid-cols-2">
                    {Object.entries(tuningConfig.param_grid).map(
                        ([parameter, values]) => (
                            <div key={parameter}>
                                <label className="mb-2 block text-sm font-medium text-gray-700">
                                    {parameter.replace("model__", "")}
                                </label>
                                <input
                                    type="text"
                                    value={parameterInputs[parameter] ?? ""}
                                    onChange={(event) =>
                                        updateParameterGrid(
                                            parameter,
                                            event.target.value,
                                        )
                                    }
                                    disabled={isTuning}
                                    className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
                                    placeholder="Enter comma-separated values"
                                    aria-invalid={Boolean(parameterError)}
                                    aria-describedby={
                                        parameterError
                                            ? "parameter-error"
                                            : undefined
                                    }
                                />
                            </div>
                        ),
                    )}
                </div>
            </div>
            {parameterError && (
                <div
                    id="parameter-error"
                    role="alert"
                    className="mt-5 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"
                >
                    {parameterError}
                </div>
            )}
            {tuningError && (
                <div className="mt-5 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                    {tuningError}
                </div>
            )}
            <button
                type="button"
                onClick={handleTuneClick}
                disabled={isTuning}
                className="mt-6 w-full rounded-lg bg-green-700 px-5 py-3 text-sm font-semibold text-white transition hover:bg-green-800 disabled:cursor-not-allowed disabled:opacity-60 sm:w-auto"
            >
                {isTuning
                    ? "Optimizing Model..."
                    : "Start Hyperparameter Tuning"}
            </button>
            {tuningResult && (
                <div className="mt-8 border-t border-gray-200 pt-6">
                    <div className="mb-5">
                        <h3 className="text-lg font-semibold text-gray-900">
                            Optimization Results
                        </h3>
                        <p className="mt-1 text-sm text-gray-500">
                            Best configuration found through cross-validation.
                        </p>
                    </div>
                    <div className="grid gap-4 sm:grid-cols-3">
                        <div className="rounded-xl bg-gray-50 p-4">
                            <p className="text-xs text-gray-500">Best Model</p>
                            <p className="mt-1 font-semibold text-gray-900">
                                {tuningResult.model}
                            </p>
                        </div>
                        <div className="rounded-xl bg-gray-50 p-4">
                            <p className="text-xs text-gray-500">
                                {tuningConfig.scoring === "r2"
                                    ? "CV R² Score"
                                    : tuningConfig.scoring ===
                                        "neg_mean_absolute_error"
                                      ? "CV MAE"
                                      : taskType === "regression"
                                        ? "CV RMSE"
                                        : "CV F1 Weighted"}
                            </p>
                            <p className="mt-1 font-semibold text-gray-900">
                                {Number(
                                    tuningResult.scoring?.startsWith("neg_")
                                        ? Math.abs(tuningResult.best_cv_score)
                                        : tuningResult.best_cv_score,
                                ).toFixed(4)}
                            </p>
                        </div>
                        <div className="rounded-xl bg-gray-50 p-4">
                            <p className="text-xs text-gray-500">
                                Search Duration
                            </p>
                            <p className="mt-1 font-semibold text-gray-900">
                                {Number(tuningResult.search_duration).toFixed(
                                    2,
                                )}{" "}
                                seconds
                            </p>
                        </div>
                    </div>
                    <div className="mt-6">
                        <h4 className="mb-3 text-sm font-semibold text-gray-900">
                            Best Hyperparameters
                        </h4>
                        <div className="overflow-x-auto rounded-xl border border-gray-200">
                            <table className="w-full text-sm">
                                <tbody>
                                    {Object.entries(
                                        tuningResult.best_params || {},
                                    ).map(([parameter, value]) => (
                                        <tr
                                            key={parameter}
                                            className="border-b border-gray-100 last:border-0"
                                        >
                                            <td className="px-4 py-3 font-medium text-gray-700">
                                                {parameter.replace(
                                                    "model__",
                                                    "",
                                                )}
                                            </td>
                                            <td className="px-4 py-3 text-gray-600">
                                                {value === null
                                                    ? "null"
                                                    : String(value)}
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </div>
                    <div className="mt-6">
                        <h4 className="mb-3 text-sm font-semibold text-gray-900">
                            Holdout Test Metrics
                        </h4>
                        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                            {Object.entries(tuningResult.metrics || {}).map(
                                ([metric, value]) => (
                                    <div
                                        key={metric}
                                        className="rounded-xl border border-gray-200 p-4"
                                    >
                                        <p className="text-xs uppercase text-gray-500">
                                            {metric.replaceAll("_", " ")}
                                        </p>
                                        <p className="mt-1 text-lg font-semibold text-gray-900">
                                            {Number(value).toFixed(4)}
                                        </p>
                                    </div>
                                ),
                            )}
                        </div>
                    </div>
                    <div className="mt-5 text-xs text-gray-500">
                        Training rows: {tuningResult.train_rows} · Test rows:{" "}
                        {tuningResult.test_rows} · Features:{" "}
                        {tuningResult.feature_count}
                    </div>
                </div>
            )}
        </section>
    );
}
