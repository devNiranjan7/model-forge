"use client";

import {
    CartesianGrid,
    Line,
    LineChart,
    ResponsiveContainer,
    Tooltip,
    XAxis,
    YAxis,
    ReferenceLine,
    Scatter,
    ScatterChart,
    Bar,
    BarChart,
} from "recharts";

function ConfusionMatrix({ data }) {
    if (!data?.labels?.length || !data?.values?.length) {
        return null;
    }

    const maxValue = Math.max(...data.values.flat(), 1);

    return (
        <div className="overflow-x-auto">
            <table className="w-full border-separate border-spacing-1 text-center text-xs">
                <thead>
                    <tr>
                        <th scope="col" className="p-2 text-gray-500">
                            Actual / Predicted
                        </th>
                        {data.labels.map((label) => (
                            <th
                                key={label}
                                scope="col"
                                className="p-2 font-semibold text-gray-700"
                            >
                                {label}
                            </th>
                        ))}
                    </tr>
                </thead>
                <tbody>
                    {data.values.map((row, rowIndex) => (
                        <tr key={data.labels[rowIndex]}>
                            <th
                                scope="row"
                                className="p-2 font-semibold text-gray-700"
                            >
                                {data.labels[rowIndex]}
                            </th>
                            {row.map((value, columnIndex) => {
                                const intensity = value / maxValue;
                                return (
                                    <td
                                        key={`${rowIndex}-${columnIndex}`}
                                        className="rounded-lg p-3 font-semibold"
                                        style={{
                                            backgroundColor: `rgba(22, 101, 52, ${0.08 + intensity * 0.75})`,
                                            color:
                                                intensity > 0.5
                                                    ? "white"
                                                    : "#14532d",
                                        }}
                                    >
                                        {value}
                                    </td>
                                );
                            })}
                        </tr>
                    ))}
                </tbody>
            </table>
            <p className="mt-3 text-xs text-gray-500">
                Rows represent actual classes; columns represent predicted
                classes.
            </p>
        </div>
    );
}

function ClassificationReport({ data }) {
    if (!data) return null;
    const rows = Object.entries(data).filter(
        ([, values]) =>
            typeof values === "object" &&
            values !== null &&
            "precision" in values,
    );
    if (rows.length === 0) {
        return (
            <p className="text-sm text-gray-500">
                Classification report data is unavailable.
            </p>
        );
    }

    return (
        <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
                <thead>
                    <tr className="border-b border-gray-200 text-gray-500">
                        <th scope="col" className="p-3">
                            Class
                        </th>
                        <th scope="col" className="p-3">
                            Precision
                        </th>
                        <th scope="col" className="p-3">
                            Recall
                        </th>
                        <th scope="col" className="p-3">
                            F1-score
                        </th>
                        <th scope="col" className="p-3">
                            Support
                        </th>
                    </tr>
                </thead>
                <tbody>
                    {rows.map(([label, values]) => (
                        <tr key={label} className="border-b border-gray-100">
                            <td className="p-3 font-medium text-gray-700">
                                {label}
                            </td>
                            <td className="p-3 text-gray-600">
                                {values.precision.toFixed(3)}
                            </td>
                            <td className="p-3 text-gray-600">
                                {values.recall.toFixed(3)}
                            </td>
                            <td className="p-3 text-gray-600">
                                {values["f1-score"].toFixed(3)}
                            </td>
                            <td className="p-3 text-gray-600">
                                {values.support}
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    );
}

function CurveChart({ data, xKey, yKey, xLabel, yLabel }) {
    if (
        !data?.[xKey]?.length ||
        !data?.[yKey]?.length ||
        data[xKey].length !== data[yKey].length
    ) {
        return (
            <p className="text-sm text-gray-500">
                Curve data is unavailable for this experiment.
            </p>
        );
    }

    const chartData = data[xKey].map((value, index) => ({
        x: value,
        y: data[yKey][index],
    }));

    return (
        <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
                <LineChart
                    accessibilityLayer
                    data={chartData}
                    margin={{ top: 10, right: 20, left: 0, bottom: 10 }}
                >
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis
                        dataKey="x"
                        type="number"
                        domain={[0, 1]}
                        tick={{ fontSize: 11 }}
                        label={{
                            value: xLabel,
                            position: "insideBottom",
                            offset: -5,
                            fontSize: 11,
                        }}
                    />
                    <YAxis
                        type="number"
                        domain={[0, 1]}
                        tick={{ fontSize: 11 }}
                        label={{
                            value: yLabel,
                            angle: -90,
                            position: "insideLeft",
                            fontSize: 11,
                        }}
                    />
                    <Tooltip formatter={(value) => Number(value).toFixed(3)} />
                    <Line
                        type="linear"
                        dataKey="y"
                        stroke="#166534"
                        strokeWidth={2}
                        dot={false}
                        isAnimationActive={false}
                    />
                </LineChart>
            </ResponsiveContainer>
        </div>
    );
}

function RegressionScatterChart({
    data,
    xKey,
    yKey,
    xLabel,
    yLabel,
    referenceLine,
}) {
    if (
        !data?.[xKey]?.length ||
        !data?.[yKey]?.length ||
        data[xKey].length !== data[yKey].length
    ) {
        return (
            <p className="text-sm text-gray-500">Chart data is unavailable.</p>
        );
    }

    const chartData = data[xKey].map((value, index) => ({
        x: value,
        y: data[yKey][index],
    }));

    return (
        <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
                <ScatterChart
                    accessibilityLayer
                    margin={{ top: 10, right: 20, bottom: 20, left: 10 }}
                >
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis
                        type="number"
                        dataKey="x"
                        name={xLabel}
                        tick={{ fontSize: 11 }}
                        label={{
                            value: xLabel,
                            position: "insideBottom",
                            offset: -10,
                            fontSize: 11,
                        }}
                    />
                    <YAxis
                        type="number"
                        dataKey="y"
                        name={yLabel}
                        tick={{ fontSize: 11 }}
                    />
                    <Tooltip
                        cursor={{ strokeDasharray: "3 3" }}
                        formatter={(value) => Number(value).toFixed(3)}
                    />
                    {referenceLine === 0 && (
                        <ReferenceLine y={0} stroke="#9ca3af" />
                    )}
                    <Scatter data={chartData} fill="#166534" />
                </ScatterChart>
            </ResponsiveContainer>
        </div>
    );
}

function ResidualDistribution({ residuals }) {
    if (!residuals?.length) {
        return (
            <p className="text-sm text-gray-500">
                Residual data is unavailable.
            </p>
        );
    }

    const min = Math.min(...residuals);
    const max = Math.max(...residuals);
    const binCount = Math.min(12, residuals.length);
    const range = max - min;
    const binWidth = range === 0 ? 1 : range / binCount;
    const bins = Array.from({ length: binCount }, (_, index) => ({
        range:
            range === 0
                ? "All values"
                : `${(min + index * binWidth).toFixed(2)} to ${(min + (index + 1) * binWidth).toFixed(2)}`,
        count: 0,
    }));

    residuals.forEach((value) => {
        const index =
            range === 0
                ? 0
                : Math.min(Math.floor((value - min) / binWidth), binCount - 1);

        bins[index].count += 1;
    });

    return (
        <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
                <BarChart
                    accessibilityLayer
                    data={bins}
                    margin={{ top: 10, right: 10, bottom: 35, left: 0 }}
                >
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis
                        dataKey="range"
                        angle={-35}
                        textAnchor="end"
                        interval={0}
                        tick={{ fontSize: 9 }}
                    />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar
                        dataKey="count"
                        name="Frequency"
                        fill="#166534"
                        radius={[4, 4, 0, 0]}
                    />
                </BarChart>
            </ResponsiveContainer>
        </div>
    );
}

function PredictionErrorTable({ errors }) {
    if (!errors?.length) {
        return (
            <p className="text-sm text-gray-500">
                Prediction error data is unavailable.
            </p>
        );
    }

    return (
        <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
                <thead>
                    <tr className="border-b border-gray-200 text-gray-500">
                        <th scope="col" className="p-3">
                            #
                        </th>
                        <th scope="col" className="p-3">
                            Actual
                        </th>
                        <th scope="col" className="p-3">
                            Predicted
                        </th>
                        <th scope="col" className="p-3">
                            Residual
                        </th>
                        <th scope="col" className="p-3">
                            Absolute Error
                        </th>
                    </tr>
                </thead>
                <tbody>
                    {errors.map((item, index) => (
                        <tr key={index} className="border-b border-gray-100">
                            <td className="p-3 font-medium text-gray-700">
                                {index + 1}
                            </td>
                            <td className="p-3 text-gray-600">
                                {item.actual.toFixed(3)}
                            </td>
                            <td className="p-3 text-gray-600">
                                {item.predicted.toFixed(3)}
                            </td>
                            <td className="p-3 text-gray-600">
                                {item.residual.toFixed(3)}
                            </td>
                            <td className="p-3 font-medium text-red-600">
                                {item.absolute_error.toFixed(3)}
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    );
}

function FeatureImportance({ data }) {
    if (!data?.length) {
        return (
            <p className="text-sm text-gray-500">
                Feature importance data is unavailable.
            </p>
        );
    }

    const chartData = [...data]
        .sort((a, b) => b.importance_mean - a.importance_mean)
        .slice(0, 10)
        .map((item) => ({
            feature: item.feature,
            importance: item.importance_mean,
            std: item.importance_std,
        }));

    return (
        <div>
            <p className="mb-4 text-xs text-gray-500">
                Top 10 features ranked by mean permutation importance. Higher
                values indicate greater influence on model performance.
            </p>
            <div className="h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                        accessibilityLayer
                        data={chartData}
                        layout="vertical"
                        margin={{ top: 5, right: 25, bottom: 5, left: 20 }}
                    >
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis type="number" tick={{ fontSize: 11 }} />
                        <YAxis
                            type="category"
                            dataKey="feature"
                            width={120}
                            tick={{ fontSize: 11 }}
                        />
                        <Tooltip
                            formatter={(value, name, item) => [
                                `${Number(value).toFixed(4)} ± ${Number(item.payload.std).toFixed(4)}`,
                                "Mean importance ± std",
                            ]}
                        />
                        <Bar
                            dataKey="importance"
                            name="Mean Importance"
                            fill="#166534"
                            radius={[0, 4, 4, 0]}
                        />
                    </BarChart>
                </ResponsiveContainer>
            </div>
        </div>
    );
}

export default function EvaluationPanel({
    evaluation,
    isLoading,
    error,
    taskType,
}) {
    return (
        <section className="mt-8 border-t border-gray-200 pt-6">
            <div className="mb-4">
                <h3 className="text-sm font-semibold text-gray-700">
                    Advanced Model Evaluation
                </h3>
                <p className="mt-1 text-xs text-gray-500">
                    Detailed performance analysis using the saved test data.
                </p>
            </div>
            {isLoading && (
                <div
                    role="status"
                    aria-live="polite"
                    className="rounded-xl bg-gray-50 p-6 text-center"
                >
                    <p className="text-sm text-gray-500">
                        Loading evaluation results...
                    </p>
                </div>
            )}
            {!isLoading && error && (
                <div
                    role="alert"
                    className="rounded-xl border border-amber-200 bg-amber-50 p-4"
                >
                    <p className="text-sm font-medium text-amber-800">
                        Advanced evaluation unavailable
                    </p>
                    <p className="mt-1 text-sm text-amber-700">{error}</p>
                </div>
            )}
            {!isLoading && !error && evaluation && (
                <div className="space-y-6">
                    <div className="rounded-xl border border-gray-200 p-4">
                        <p className="text-sm font-medium text-gray-800">
                            {taskType === "classification"
                                ? "Classification analysis"
                                : "Regression analysis"}
                        </p>
                        <p className="mt-1 text-xs text-gray-500">
                            Evaluation results loaded successfully.
                        </p>
                    </div>
                    {taskType === "classification" && (
                        <>
                            <div className="rounded-xl border border-gray-200 p-4">
                                <h4 className="mb-4 text-sm font-semibold text-gray-800">
                                    Confusion Matrix
                                </h4>
                                <ConfusionMatrix
                                    data={
                                        evaluation.evaluation?.confusion_matrix
                                    }
                                />
                            </div>
                            <div className="rounded-xl border border-gray-200 p-4">
                                <h4 className="mb-4 text-sm font-semibold text-gray-800">
                                    Classification Report
                                </h4>
                                <ClassificationReport
                                    data={
                                        evaluation.evaluation
                                            ?.classification_report
                                    }
                                />
                            </div>
                            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                                <div className="rounded-xl border border-gray-200 p-4">
                                    <div className="mb-4">
                                        <h4 className="text-sm font-semibold text-gray-800">
                                            ROC Curve
                                        </h4>
                                        <p className="mt-1 text-xs text-gray-500">
                                            AUC:{" "}
                                            {evaluation.evaluation?.auc != null
                                                ? evaluation.evaluation.auc.toFixed(
                                                      3,
                                                  )
                                                : "N/A"}
                                        </p>
                                    </div>
                                    <CurveChart
                                        data={evaluation.evaluation?.roc_curve}
                                        xKey="fpr"
                                        yKey="tpr"
                                        xLabel="False Positive Rate"
                                        yLabel="True Positive Rate"
                                    />
                                </div>
                                <div className="rounded-xl border border-gray-200 p-4">
                                    <div className="mb-4">
                                        <h4 className="text-sm font-semibold text-gray-800">
                                            Precision-Recall Curve
                                        </h4>
                                        <p className="mt-1 text-xs text-gray-500">
                                            Shows the trade-off between
                                            precision and recall.
                                        </p>
                                    </div>
                                    <CurveChart
                                        data={
                                            evaluation.evaluation
                                                ?.precision_recall_curve
                                        }
                                        xKey="recall"
                                        yKey="precision"
                                        xLabel="Recall"
                                        yLabel="Precision"
                                    />
                                </div>
                            </div>
                        </>
                    )}
                    {taskType === "regression" && (
                        <>
                            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                                <div className="rounded-xl border border-gray-200 p-4">
                                    <h4 className="mb-4 text-sm font-semibold text-gray-800">
                                        Actual vs. Predicted
                                    </h4>
                                    <RegressionScatterChart
                                        data={
                                            evaluation.evaluation
                                                ?.actual_vs_predicted
                                        }
                                        xKey="actual"
                                        yKey="predicted"
                                        xLabel="Actual Values"
                                        yLabel="Predicted Values"
                                    />
                                </div>
                                <div className="rounded-xl border border-gray-200 p-4">
                                    <h4 className="mb-4 text-sm font-semibold text-gray-800">
                                        Residuals vs. Predicted
                                    </h4>
                                    <RegressionScatterChart
                                        data={
                                            evaluation.evaluation
                                                ?.residual_vs_predicted
                                        }
                                        xKey="predicted"
                                        yKey="residuals"
                                        xLabel="Predicted Values"
                                        yLabel="Residuals"
                                        referenceLine={0}
                                    />
                                </div>
                            </div>
                            <div className="rounded-xl border border-gray-200 p-4">
                                <h4 className="mb-4 text-sm font-semibold text-gray-800">
                                    Residual Distribution
                                </h4>
                                <ResidualDistribution
                                    residuals={
                                        evaluation.evaluation?.residuals?.values
                                    }
                                />
                            </div>
                            <div className="rounded-xl border border-gray-200 p-4">
                                <h4 className="mb-4 text-sm font-semibold text-gray-800">
                                    Largest Prediction Errors
                                </h4>
                                <p className="mb-4 text-xs text-gray-500">
                                    The 20 predictions with the highest absolute
                                    error.
                                </p>
                                <PredictionErrorTable
                                    errors={
                                        evaluation.evaluation?.prediction_errors
                                    }
                                />
                            </div>
                        </>
                    )}
                    <div className="rounded-xl border border-gray-200 p-4">
                        <h4 className="mb-4 text-sm font-semibold text-gray-800">
                            Feature Importance
                        </h4>
                        <FeatureImportance
                            data={evaluation.feature_importance}
                        />
                    </div>
                </div>
            )}
            {!isLoading && !error && !evaluation && (
                <div className="rounded-xl bg-gray-50 p-6 text-center">
                    <p className="text-sm text-gray-500">
                        Evaluation results are not available yet.
                    </p>
                </div>
            )}
        </section>
    );
}
