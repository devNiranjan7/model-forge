"use client";

import { useState } from "react";
import { predictExperimentBatch } from "../../../lib/api.js";

const MAX_FILE_SIZE = 10 * 1024 * 1024;

export default function BatchPredictionPanel({ experimentId, getToken }) {
    const [file, setFile] = useState(null);
    const [error, setError] = useState("");
    const [isPredicting, setIsPredicting] = useState(false);
    const [isDownloaded, setIsDownloaded] = useState(false);

    function handleFileChange(event) {
        const selectedFile = event.target.files?.[0];
        setError("");
        setIsDownloaded(false);
        if (!selectedFile) {
            setFile(null);
            return;
        }
        if (!selectedFile.name.toLowerCase().endsWith(".csv")) {
            setError("Please select a CSV file.");
            setFile(null);
            event.target.value = "";
            return;
        }
        if (selectedFile.size > MAX_FILE_SIZE) {
            setError("File size must not exceed 10 MB.");
            setFile(null);
            event.target.value = "";
            return;
        }
        setFile(selectedFile);
    }

    async function handleBatchPrediction() {
        if (!file) {
            setError("Please select a CSV file first.");
            return;
        }
        setError("");
        setIsDownloaded(false);
        try {
            setIsPredicting(true);
            const blob = await predictExperimentBatch(
                getToken,
                experimentId,
                file,
            );
            const downloadUrl = window.URL.createObjectURL(blob);
            const link = document.createElement("a");
            link.href = downloadUrl;
            link.download = `${experimentId}_predictions.csv`;
            document.body.appendChild(link);
            link.click();
            link.remove();
            window.URL.revokeObjectURL(downloadUrl);
            setIsDownloaded(true);
        } catch (err) {
            setError(err.message || "Unable to generate batch predictions.");
        } finally {
            setIsPredicting(false);
        }
    }

    return (
        <section className="mt-8 border-t border-gray-200 pt-6">
            <div className="mb-4">
                <h3 className="text-sm font-semibold text-gray-700">
                    Batch Prediction
                </h3>
                <p className="mt-1 text-xs text-gray-500">
                    Upload a CSV containing the required feature columns to
                    generate predictions for multiple rows.
                </p>
            </div>
            <div className="space-y-4">
                <div>
                    <label
                        htmlFor="batch-prediction-file"
                        className="mb-2 block text-xs font-medium text-gray-700"
                    >
                        Upload CSV file
                    </label>
                    <input
                        id="batch-prediction-file"
                        type="file"
                        accept=".csv,text/csv"
                        aria-describedby="batch-prediction-help"
                        onChange={handleFileChange}
                        disabled={isPredicting}
                        className="block w-full cursor-pointer rounded-lg border border-gray-200 bg-white text-sm text-gray-600 file:mr-4 file:border-0 file:bg-gray-100 file:px-4 file:py-2.5 file:text-sm file:font-medium file:text-gray-700 hover:file:bg-gray-200 disabled:cursor-not-allowed disabled:opacity-60 disabled:bg-gray-100 disabled:file:cursor-not-allowed"
                    />
                </div>
                <div
                    id="batch-prediction-help"
                    className="rounded-lg bg-gray-50 p-3"
                >
                    <p className="text-xs text-gray-600">
                        Maximum file size: <strong>10 MB</strong>
                    </p>
                    <p className="mt-1 text-xs text-gray-600">
                        Maximum rows: <strong>10,000</strong>
                    </p>
                    <p className="mt-1 text-xs text-gray-600">
                        CSV must contain exactly the feature columns used during
                        training.
                    </p>
                </div>
                {file && (
                    <div
                        role="status"
                        aria-live="polite"
                        className="flex items-center justify-between gap-3 rounded-lg border border-gray-200 p-3"
                    >
                        <div className="min-w-0">
                            <p className="truncate text-sm font-medium text-gray-800">
                                {file.name}
                            </p>
                            <p className="text-xs text-gray-500">
                                {(file.size / (1024 * 1024)).toFixed(2)} MB
                            </p>
                        </div>
                        <button
                            type="button"
                            disabled={isPredicting}
                            onClick={() => {
                                setFile(null);
                                setError("");
                                setIsDownloaded(false);
                                const input = document.getElementById(
                                    "batch-prediction-file",
                                );
                                if (input) input.value = "";
                            }}
                            className="shrink-0 text-xs font-medium text-red-600 hover:text-red-700 disabled:opacity-50"
                        >
                            Remove
                        </button>
                    </div>
                )}
                {error && (
                    <div
                        role="alert"
                        className="rounded-xl border border-red-200 bg-red-50 p-3"
                    >
                        <p className="text-sm text-red-700">{error}</p>
                    </div>
                )}
                {isDownloaded && (
                    <div
                        role="status"
                        aria-live="polite"
                        className="rounded-xl border border-green-200 bg-green-50 p-3"
                    >
                        <p className="text-sm font-medium text-green-800">
                            Batch predictions generated and downloaded
                            successfully.
                        </p>
                    </div>
                )}
                <button
                    type="button"
                    onClick={handleBatchPrediction}
                    disabled={!file || isPredicting}
                    className="rounded-lg bg-green-800 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-green-900 disabled:cursor-not-allowed disabled:opacity-60"
                >
                    {isPredicting
                        ? "Generating predictions..."
                        : "Generate & Download CSV"}
                </button>
            </div>
        </section>
    );
}
