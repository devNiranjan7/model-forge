"use client";

import { useState } from "react";
import { predictExperiment } from "../../../lib/api.js";

export default function PredictionPanel({
    experimentId,
    featureSchema,
    taskType,
    getToken,
}) {
    const [featureValues, setFeatureValues] = useState({});
    const [prediction, setPrediction] = useState(null);
    const [error, setError] = useState("");
    const [isPredicting, setIsPredicting] = useState(false);

    function handleChange(name, value) {
        setFeatureValues((current) => ({
            ...current,
            [name]: value,
        }));
        setPrediction(null);
        setError("");
    }

    async function handlePredict(event) {
        event.preventDefault();
        setError("");
        setPrediction(null);
        const features = {};
        for (const feature of featureSchema) {
            const value = featureValues[feature.name];
            if (value === undefined || value.trim() === "") {
                features[feature.name] = null;
                continue;
            }
            if (
                feature.type === "numeric" &&
                !/^-?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(value.trim())
            ) {
                setError(`Please enter a valid number for ${feature.name}.`);
                return;
            }
            if (feature.type === "numeric") {
                const numericValue = Number(value);
                if (!Number.isFinite(numericValue)) {
                    setError(
                        `Please enter a valid number for ${feature.name}.`,
                    );
                    return;
                }
                features[feature.name] = numericValue;
            } else {
                features[feature.name] = value;
            }
        }
        try {
            setIsPredicting(true);
            const result = await predictExperiment(
                getToken,
                experimentId,
                features,
            );
            setPrediction(result);
        } catch (err) {
            setError(err.message || "Unable to generate prediction.");
        } finally {
            setIsPredicting(false);
        }
    }

    return (
        <section className="mt-8 border-t border-gray-200 pt-6">
            <div className="mb-4">
                <h3 className="text-sm font-semibold text-gray-700">
                    Make a Prediction
                </h3>
                <p className="mt-1 text-xs text-gray-500">
                    Enter feature values to generate a prediction using this
                    trained model.
                </p>
            </div>
            {!featureSchema?.length ? (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
                    <p className="text-sm text-amber-800">
                        Feature information is unavailable for this experiment.
                    </p>
                </div>
            ) : (
                <form onSubmit={handlePredict} className="space-y-5">
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                        {featureSchema.map((feature) => (
                            <div key={feature.name}>
                                <label
                                    htmlFor={`prediction-${feature.name}`}
                                    className="mb-1.5 block text-xs font-medium text-gray-700"
                                >
                                    {feature.name}
                                    <span className="ml-1 text-gray-400">
                                        ({feature.type})
                                    </span>
                                </label>
                                <input
                                    id={`prediction-${feature.name}`}
                                    disabled={isPredicting}
                                    type={
                                        feature.type === "numeric"
                                            ? "number"
                                            : "text"
                                    }
                                    step={
                                        feature.type === "numeric"
                                            ? "any"
                                            : undefined
                                    }
                                    value={featureValues[feature.name] ?? ""}
                                    onChange={(event) =>
                                        handleChange(
                                            feature.name,
                                            event.target.value,
                                        )
                                    }
                                    placeholder={`Enter ${feature.name}`}
                                    className="w-full rounded-lg border border-gray-200 bg-white px-3 py-2.5 text-sm text-gray-700 outline-none transition focus:border-green-700 focus:ring-2 focus:ring-green-700/10 disabled:cursor-not-allowed disabled:bg-gray-100 disabled:opacity-70"
                                />
                            </div>
                        ))}
                    </div>
                    {error && (
                        <div
                            role="alert"
                            className="rounded-xl border border-red-200 bg-red-50 p-3"
                        >
                            <p className="text-sm text-red-700">{error}</p>
                        </div>
                    )}
                    <button
                        type="submit"
                        disabled={isPredicting}
                        className="rounded-lg bg-green-800 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-green-900 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                        {isPredicting ? "Generating prediction..." : "Predict"}
                    </button>
                    {prediction && (
                        <div
                            role="status"
                            aria-live="polite"
                            className="rounded-xl border border-green-200 bg-green-50 p-4"
                        >
                            <h4 className="text-sm font-semibold text-green-900">
                                Prediction Result
                            </h4>
                            <p className="mt-2 text-2xl font-semibold text-green-800">
                                {String(prediction.prediction)}
                            </p>
                            {taskType === "classification" &&
                                prediction.prediction_probabilities?.length >
                                    0 && (
                                    <div className="mt-4 border-t border-green-200 pt-4">
                                        <p className="mb-3 text-xs font-semibold text-green-900">
                                            Class Probabilities
                                        </p>
                                        <div className="space-y-3">
                                            {prediction.prediction_probabilities.map(
                                                (item, index) => (
                                                    <div key={index}>
                                                        <div className="mb-1 flex justify-between text-xs text-green-900">
                                                            <span>
                                                                {String(
                                                                    item.class,
                                                                )}
                                                            </span>
                                                            <span>
                                                                {(
                                                                    item.probability *
                                                                    100
                                                                ).toFixed(2)}
                                                                %
                                                            </span>
                                                        </div>
                                                        <div className="h-2 overflow-hidden rounded-full bg-green-200">
                                                            <div
                                                                role="progressbar"
                                                                aria-label={`${String(item.class)} probability`}
                                                                aria-valuemin={
                                                                    0
                                                                }
                                                                aria-valuemax={
                                                                    100
                                                                }
                                                                aria-valuenow={Number(
                                                                    (
                                                                        item.probability *
                                                                        100
                                                                    ).toFixed(
                                                                        2,
                                                                    ),
                                                                )}
                                                                className="h-full rounded-full bg-green-700"
                                                                style={{
                                                                    width: `${item.probability * 100}%`,
                                                                }}
                                                            />
                                                        </div>
                                                    </div>
                                                ),
                                            )}
                                        </div>
                                    </div>
                                )}
                        </div>
                    )}
                </form>
            )}
        </section>
    );
}
