"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import DatasetUploader from "../components/DatasetUploader.js";
import Sidebar from "./components/Sidebar.js";
import OverviewCard from "./components/OverviewCard.js";
import DashboardHeader from "./components/DashboardHeader.js";
import SavedDatasets from "./components/SavedDatasets.js";
import TrainingPanel from "./components/TrainingPanel.js";
import DashboardModals from "./components/DashboardModals.js";
import {
    deleteDataset,
    deleteExperiment,
    getDataset,
    getExperiment,
    getExperimentEvaluation,
    listDatasets,
    listExperiments,
    trainModel,
    tuneModel,
} from "../../lib/api.js";
import { useAuth } from "@clerk/nextjs";
import TuningPanel from "./components/TuningPanel.js";
import { DEFAULT_PARAM_GRIDS, TUNING_MODELS } from "../../lib/tuning.js";

import dynamic from "next/dynamic";

const DatasetAnalysis = dynamic(
    () => import("./components/DatasetAnalysis.js"),
    {
        loading: () => (
            <div className="py-8 text-center text-sm text-gray-500">
                Loading dataset analysis...
            </div>
        ),
    },
);
const ExperimentWorkspace = dynamic(
    () => import("./components/ExperimentWorkspace.js"),
    {
        loading: () => (
            <div className="py-8 text-center text-sm text-gray-500">
                Loading experiment workspace...
            </div>
        ),
    },
);

export default function Home() {
    const { getToken, isLoaded, isSignedIn } = useAuth();
    const [dataset, setDataset] = useState(null);
    const [trainingResult, setTrainingResult] = useState(null);
    const [selectedHistogram, setSelectedHistogram] = useState("");
    const [selectedCategory, setSelectedCategory] = useState("");
    const [taskType, setTaskType] = useState("classification");
    const [targetColumn, setTargetColumn] = useState("");
    const [testSize, setTestSize] = useState("0.2");
    const [preprocessingConfig, setPreprocessingConfig] = useState({
        missing_values: {
            numeric_strategy: "median",
            categorical_strategy: "most_frequent",
            numeric_fill_value: 0,
            categorical_fill_value: "Unknown",
        },
        duplicates: {
            remove: true,
        },
        encoding: {
            categorical_strategy: "one_hot",
        },
        scaling: {
            numeric_strategy: "standard",
        },
        outliers: {
            method: "none",
            factor: 1.5,
        },
        feature_selection: {
            method: "none",
            k: 10,
        },
    });
    const [isTraining, setIsTraining] = useState(false);
    const [trainingError, setTrainingError] = useState("");
    const [savedDatasets, setSavedDatasets] = useState([]);
    const [isLoadingDatasets, setIsLoadingDatasets] = useState(false);
    const [datasetsError, setDatasetsError] = useState("");
    const [loadingDatasetId, setLoadingDatasetId] = useState(null);
    const [activeDatasetId, setActiveDatasetId] = useState(null);
    const [deletingDatasetId, setDeletingDatasetId] = useState(null);
    const [experiments, setExperiments] = useState([]);
    const [isLoadingExperiments, setIsLoadingExperiments] = useState(false);
    const [experimentsError, setExperimentsError] = useState("");
    const [experimentSelectionError, setExperimentSelectionError] =
        useState("");
    const [selectedExperiment, setSelectedExperiment] = useState(null);
    const [isLoadingExperimentDetails, setIsLoadingExperimentDetails] =
        useState(false);
    const [experimentDetailsError, setExperimentDetailsError] = useState("");
    const [deletingExperimentId, setDeletingExperimentId] = useState(null);
    const [selectedExperimentIds, setSelectedExperimentIds] = useState([]);
    const [isComparisonActive, setIsComparisonActive] = useState(false);
    const [selectedComparisonMetric, setSelectedComparisonMetric] =
        useState("auto");
    const [experimentSort, setExperimentSort] = useState("newest");
    const [isFilterModalOpen, setIsFilterModalOpen] = useState(false);
    const [experimentModelFilter, setExperimentModelFilter] = useState("all");
    const [experimentTargetFilter, setExperimentTargetFilter] = useState("all");
    const [experimentTaskFilter, setExperimentTaskFilter] = useState("all");
    const [draftModelFilter, setDraftModelFilter] = useState("all");
    const [draftTargetFilter, setDraftTargetFilter] = useState("all");
    const [draftTaskFilter, setDraftTaskFilter] = useState("all");
    const [draftExperimentSort, setDraftExperimentSort] = useState("newest");
    const [trainingMode, setTrainingMode] = useState("baseline");
    const [tuningResult, setTuningResult] = useState(null);
    const [isTuning, setIsTuning] = useState(false);
    const [tuningError, setTuningError] = useState("");
    const [tuningConfig, setTuningConfig] = useState({
        model_type: "logistic_regression",
        search_method: "randomized",
        param_grid: {
            model__C: [0.1, 1, 10],
        },
        cv: 5,
        n_iter: 20,
        scoring: "auto",
        random_state: 42,
    });
    const [experimentEvaluation, setExperimentEvaluation] = useState(null);
    const [isLoadingEvaluation, setIsLoadingEvaluation] = useState(false);
    const [evaluationError, setEvaluationError] = useState("");

    const analysisRef = useRef(null);
    const comparisonRef = useRef(null);
    const experimentRequestRef = useRef(0);
    const datasetRequestRef = useRef(0);

    useEffect(() => {
        const firstModel = TUNING_MODELS[taskType][0].value;

        setTuningConfig((current) => ({
            ...current,
            model_type: firstModel,
            param_grid: DEFAULT_PARAM_GRIDS[firstModel],
        }));

        setTuningResult(null);
        setTuningError("");
        setTrainingResult(null);
        setTrainingError("");
    }, [taskType]);

    const filteredExperiments = activeDatasetId
        ? experiments.filter((experiment) => {
              const matchesDataset = experiment.dataset_id === activeDatasetId;
              const matchesModel =
                  experimentModelFilter === "all" ||
                  experiment.model === experimentModelFilter;
              const matchesTarget =
                  experimentTargetFilter === "all" ||
                  experiment.target_column === experimentTargetFilter;
              const matchesTask =
                  experimentTaskFilter === "all" ||
                  experiment.task_type === experimentTaskFilter;
              return (
                  matchesDataset && matchesModel && matchesTarget && matchesTask
              );
          })
        : [];

    const sortedExperiments = [...filteredExperiments].sort((a, b) => {
        if (experimentSort === "newest") {
            return new Date(b.created_at) - new Date(a.created_at);
        }
        if (experimentSort === "oldest") {
            return new Date(a.created_at) - new Date(b.created_at);
        }
        if (experimentSort === "best") {
            const metric = a.task_type === "regression" ? "r2" : "f1_weighted";
            return (
                Number(b.metrics?.[metric] ?? -Infinity) -
                Number(a.metrics?.[metric] ?? -Infinity)
            );
        }
        return 0;
    });

    const selectedExperiments = experiments.filter(
        (experiment) =>
            experiment.dataset_id === activeDatasetId &&
            selectedExperimentIds.includes(experiment.experiment_id),
    );

    const availableExperimentModels = [
        ...new Set(
            filteredExperiments
                .map((experiment) => experiment.model)
                .filter(Boolean),
        ),
    ].sort();

    const availableExperimentTargets = [
        ...new Set(
            filteredExperiments
                .map((experiment) => experiment.target_column)
                .filter(Boolean),
        ),
    ].sort();

    const activeExperimentFilterCount = [
        experimentModelFilter !== "all",
        experimentTargetFilter !== "all",
        experimentTaskFilter !== "all",
    ].filter(Boolean).length;

    const availableComparisonMetrics = Object.keys(
        selectedExperiments[0]?.metrics || {},
    );

    const primaryMetric =
        selectedComparisonMetric === "auto"
            ? selectedExperiments[0]?.task_type === "regression"
                ? "r2"
                : "f1_weighted"
            : selectedComparisonMetric;

    const comparisonMetricValues = selectedExperiments
        .map((experiment) => Number(experiment.metrics?.[primaryMetric]))
        .filter(Number.isFinite);

    const bestMetricValue =
        selectedExperiments.length >= 2 && comparisonMetricValues.length > 0
            ? comparisonMetricValues.reduce((best, value) =>
                  isBetterMetric(primaryMetric, value, best) ? value : best,
              )
            : null;

    const bestExperiments = selectedExperiments.filter(
        (experiment) =>
            Number.isFinite(Number(experiment.metrics?.[primaryMetric])) &&
            Number(experiment.metrics?.[primaryMetric]) === bestMetricValue,
    );

    const comparisonChartData = selectedExperiments
        .map((experiment, index) => ({
            model: `${experiment.model} #${index + 1}`,
            score: Number(experiment.metrics?.[primaryMetric]),
        }))
        .filter((experiment) => Number.isFinite(experiment.score));

    const missingChartData = dataset
        ? Object.entries(dataset.missing_by_column)
              .filter(([, count]) => count > 0)
              .map(([column, count]) => ({
                  column,
                  missing: count,
              }))
        : [];

    const columnTypeData = dataset
        ? [
              { name: "Numeric", value: dataset.numeric_columns.length },
              {
                  name: "Non-numeric",
                  value: dataset.non_numeric_columns.length,
              },
          ]
        : [];

    const histogramColumns = dataset
        ? Object.keys(dataset.histograms || {}).filter(
              (column) => dataset.histograms[column].length > 0,
          )
        : [];

    const histogramData =
        dataset?.histograms?.[
            histogramColumns.includes(selectedHistogram)
                ? selectedHistogram
                : histogramColumns[0]
        ]?.map((bin) => ({
            range: `${bin.bin_start.toFixed(1)}-${bin.bin_end.toFixed(1)}`,
            count: bin.count,
        })) || [];

    const categoricalColumns = dataset
        ? Object.keys(dataset.categorical_distributions || {}).filter(
              (column) => dataset.categorical_distributions[column].length > 0,
          )
        : [];

    const categoricalData =
        dataset?.categorical_distributions?.[
            categoricalColumns.includes(selectedCategory)
                ? selectedCategory
                : categoricalColumns[0]
        ] || [];

    const effectiveSelectedHistogram = histogramColumns.includes(
        selectedHistogram,
    )
        ? selectedHistogram
        : histogramColumns[0] || "";
    const effectiveSelectedCategory = categoricalColumns.includes(
        selectedCategory,
    )
        ? selectedCategory
        : categoricalColumns[0] || "";

    const overviewCards = [
        {
            label: "Total rows",
            value: dataset ? dataset.rows.toLocaleString() : "—",
            note: "Rows in your dataset",
            color: "#dff3e4",
            icon: "▤",
        },
        {
            label: "Features",
            value: dataset ? dataset.columns.toLocaleString() : "—",
            note: "Columns in your data",
            color: "#e8eaff",
            icon: "◫",
        },
        {
            label: "Missing values",
            value: dataset ? dataset.total_missing.toLocaleString() : "—",
            note: "Missing cells detected",
            color: "#f6e7e5",
            icon: "◇",
        },
        {
            label: "Duplicate rows",
            value: dataset ? dataset.duplicate_rows.toLocaleString() : "—",
            note: "Duplicate rows detected",
            color: "#eeeaf2",
            icon: "⧉",
        },
    ];

    function handleUploadSuccess(data) {
        datasetRequestRef.current += 1;
        setLoadingDatasetId(null);
        experimentRequestRef.current += 1;
        setIsLoadingExperimentDetails(false);
        setIsLoadingEvaluation(false);
        setDataset(data);
        setActiveDatasetId(data.dataset_id);
        setSelectedExperimentIds([]);
        setExperimentSelectionError("");
        setIsComparisonActive(false);
        setSelectedExperiment(null);
        setExperimentEvaluation(null);
        setExperimentDetailsError("");
        setEvaluationError("");
        setTrainingResult(null);
        setTrainingError("");
        setTuningResult(null);
        setTuningError("");
        setTargetColumn("");
        fetchSavedDatasets();
        analysisRef.current?.scrollIntoView({
            behavior: "smooth",
            block: "start",
        });
    }

    async function handleLoadSavedDataset(datasetId) {
        const requestId = ++datasetRequestRef.current;
        setLoadingDatasetId(datasetId);
        setDatasetsError("");
        try {
            const data = await getDataset(getToken, datasetId);
            if (requestId !== datasetRequestRef.current) return;
            experimentRequestRef.current += 1;
            setIsLoadingExperimentDetails(false);
            setIsLoadingEvaluation(false);
            setDataset(data);
            setActiveDatasetId(data.dataset_id);
            setSelectedExperimentIds([]);
            setExperimentSelectionError("");
            setIsComparisonActive(false);
            setSelectedExperiment(null);
            setExperimentEvaluation(null);
            setExperimentDetailsError("");
            setEvaluationError("");
            setTrainingResult(null);
            setTrainingError("");
            setTuningResult(null);
            setTuningError("");
            setTargetColumn("");
            analysisRef.current?.scrollIntoView({
                behavior: "smooth",
                block: "start",
            });
        } catch (error) {
            if (requestId !== datasetRequestRef.current) return;
            setDatasetsError(error.message);
        } finally {
            if (requestId === datasetRequestRef.current) {
                setLoadingDatasetId(null);
            }
        }
    }

    async function handleTrainModel(event) {
        event.preventDefault();
        if (!activeDatasetId || !targetColumn || isTraining || isTuning) {
            return;
        }
        setIsTraining(true);
        setTrainingError("");
        setTrainingResult(null);
        setTuningResult(null);
        setTuningError("");
        try {
            const data = await trainModel(getToken, {
                dataset_id: activeDatasetId,
                target_column: targetColumn,
                task_type: taskType,
                test_size: testSize,
                preprocessing: JSON.stringify(preprocessingConfig),
            });
            setTrainingResult(data);
            await fetchExperiments();
        } catch (error) {
            setTrainingError(
                error instanceof Error
                    ? error.message
                    : "Something went wrong while training the model.",
            );
        } finally {
            setIsTraining(false);
        }
    }

    async function handleTuneModel() {
        if (!activeDatasetId || !targetColumn || isTuning || isTraining) {
            return;
        }
        setIsTuning(true);
        setTuningError("");
        setTuningResult(null);
        setTrainingResult(null);
        setTrainingError("");
        try {
            const data = await tuneModel(getToken, {
                dataset_id: activeDatasetId,
                target_column: targetColumn,
                task_type: taskType,
                test_size: testSize,
                preprocessing: JSON.stringify(preprocessingConfig),
                tuning: JSON.stringify(tuningConfig),
            });

            setTuningResult(data);
            await fetchExperiments();
        } catch (error) {
            setTuningError(
                error instanceof Error
                    ? error.message
                    : "Something went wrong while tuning the model.",
            );
        } finally {
            setIsTuning(false);
        }
    }

    const fetchSavedDatasets = useCallback(async () => {
        setIsLoadingDatasets(true);
        setDatasetsError("");
        try {
            setSavedDatasets(await listDatasets(getToken));
        } catch (error) {
            setDatasetsError(error.message);
        } finally {
            setIsLoadingDatasets(false);
        }
    }, [getToken]);

    const fetchExperiments = useCallback(async () => {
        setIsLoadingExperiments(true);
        setExperimentsError("");
        try {
            setExperiments(await listExperiments(getToken));
        } catch (error) {
            setExperimentsError(error.message);
        } finally {
            setIsLoadingExperiments(false);
        }
    }, [getToken]);

    async function fetchExperimentDetails(experimentId) {
        const requestId = ++experimentRequestRef.current;

        setIsLoadingExperimentDetails(true);
        setExperimentDetailsError("");
        setSelectedExperiment(null);
        setExperimentEvaluation(null);
        setIsLoadingEvaluation(true);
        setEvaluationError("");

        try {
            const experiment = await getExperiment(getToken, experimentId);
            if (requestId !== experimentRequestRef.current) return;
            setSelectedExperiment(experiment);
            try {
                const evaluation = await getExperimentEvaluation(
                    getToken,
                    experimentId,
                );
                if (requestId !== experimentRequestRef.current) return;
                setExperimentEvaluation(evaluation);
            } catch (error) {
                if (requestId !== experimentRequestRef.current) return;
                setEvaluationError(error.message);
            } finally {
                if (requestId === experimentRequestRef.current) {
                    setIsLoadingEvaluation(false);
                }
            }
        } catch (error) {
            if (requestId !== experimentRequestRef.current) return;
            setExperimentDetailsError(error.message);
            setIsLoadingEvaluation(false);
        } finally {
            if (requestId === experimentRequestRef.current) {
                setIsLoadingExperimentDetails(false);
            }
        }
    }

    function closeExperimentDetails() {
        experimentRequestRef.current += 1;
        setSelectedExperiment(null);
        setExperimentEvaluation(null);
        setExperimentDetailsError("");
        setEvaluationError("");
        setIsLoadingExperimentDetails(false);
        setIsLoadingEvaluation(false);
    }

    async function handleDeleteExperiment(experimentId) {
        const confirmed = window.confirm(
            "Are you sure you want to delete this experiment? This action cannot be undone.",
        );
        if (!confirmed) return;
        if (deletingExperimentId) return;
        setDeletingExperimentId(experimentId);
        setExperimentsError("");
        try {
            await deleteExperiment(getToken, experimentId);
            setExperiments((prev) =>
                prev.filter(
                    (experiment) => experiment.experiment_id !== experimentId,
                ),
            );
            if (selectedExperiment?.experiment_id === experimentId) {
                closeExperimentDetails();
            }
            setSelectedExperimentIds((prev) =>
                prev.filter((id) => id !== experimentId),
            );
        } catch (error) {
            setExperimentsError(error.message);
        } finally {
            setDeletingExperimentId(null);
        }
    }

    async function handleDeleteDataset(datasetId) {
        if (loadingDatasetId === datasetId) {
            datasetRequestRef.current += 1;
            setLoadingDatasetId(null);
        }
        experimentRequestRef.current += 1;
        setIsLoadingExperimentDetails(false);
        setIsLoadingEvaluation(false);
        if (deletingDatasetId) return;
        setDeletingDatasetId(datasetId);
        setDatasetsError("");
        try {
            await deleteDataset(getToken, datasetId);
            if (activeDatasetId === datasetId) {
                setDataset(null);
                setActiveDatasetId(null);
                setSelectedExperimentIds([]);
                setExperimentSelectionError("");
                setIsComparisonActive(false);
                setSelectedExperiment(null);
                setExperimentEvaluation(null);
                setExperimentDetailsError("");
                setEvaluationError("");
                setTrainingResult(null);
                setTrainingError("");
                setTargetColumn("");
                setTuningResult(null);
                setTuningError("");
            }
            await fetchSavedDatasets();
        } catch (error) {
            setDatasetsError(error.message);
        } finally {
            setDeletingDatasetId(null);
        }
    }

    function toggleExperimentSelection(experiment) {
        const isSelected = selectedExperimentIds.includes(
            experiment.experiment_id,
        );
        if (isSelected) {
            setSelectedExperimentIds((prev) =>
                prev.filter((id) => id !== experiment.experiment_id),
            );
            setExperimentSelectionError("");
            return;
        }
        if (selectedExperimentIds.length >= 4) {
            setExperimentSelectionError(
                "You can compare a maximum of 4 experiments.",
            );
            return;
        }
        if (
            selectedExperimentIds.length > 0 &&
            experiments.find(
                (item) => item.experiment_id === selectedExperimentIds[0],
            )?.task_type !== experiment.task_type
        ) {
            setExperimentSelectionError(
                "Please select experiments with the same task type.",
            );
            return;
        }
        setExperimentSelectionError("");
        setSelectedExperimentIds((prev) => [...prev, experiment.experiment_id]);
    }

    function isBetterMetric(metric, value, bestValue) {
        const lowerIsBetter = ["mae", "rmse", "mse", "log_loss"];
        return lowerIsBetter.includes(metric.toLowerCase())
            ? value < bestValue
            : value > bestValue;
    }

    function getMetricDirection(metric) {
        const lowerIsBetter = ["mae", "rmse", "mse", "log_loss"];
        return lowerIsBetter.includes(metric.toLowerCase())
            ? "↓ Lower is better"
            : "↑ Higher is better";
    }

    function getMetricImprovement(metric, currentValue, baselineValue) {
        if (
            !Number.isFinite(currentValue) ||
            !Number.isFinite(baselineValue) ||
            baselineValue === 0
        ) {
            return null;
        }
        const lowerIsBetter = ["mae", "rmse", "mse", "log_loss"];
        const improvement = lowerIsBetter.includes(metric.toLowerCase())
            ? baselineValue - currentValue
            : currentValue - baselineValue;
        return (improvement / Math.abs(baselineValue)) * 100;
    }

    function openFilterModal() {
        setDraftModelFilter(experimentModelFilter);
        setDraftTargetFilter(experimentTargetFilter);
        setDraftTaskFilter(experimentTaskFilter);
        setDraftExperimentSort(experimentSort);
        setIsFilterModalOpen(true);
    }

    function closeFilterModal() {
        setIsFilterModalOpen(false);
    }

    function applyExperimentFilters() {
        setExperimentModelFilter(draftModelFilter);
        setExperimentTargetFilter(draftTargetFilter);
        setExperimentTaskFilter(draftTaskFilter);
        setExperimentSort(draftExperimentSort);
        setIsFilterModalOpen(false);
    }

    function resetExperimentFilters() {
        setDraftModelFilter("all");
        setDraftTargetFilter("all");
        setDraftTaskFilter("all");
        setDraftExperimentSort("newest");
    }

    function resetAppliedExperimentFilters() {
        setExperimentModelFilter("all");
        setExperimentTargetFilter("all");
        setExperimentTaskFilter("all");
        setExperimentSort("newest");

        setDraftModelFilter("all");
        setDraftTargetFilter("all");
        setDraftTaskFilter("all");
        setDraftExperimentSort("newest");
    }

    useEffect(() => {
        if (!isLoaded || !isSignedIn) return;

        fetchSavedDatasets();
        fetchExperiments();
    }, [isLoaded, isSignedIn, fetchSavedDatasets, fetchExperiments]);

    useEffect(() => {
        if (!selectedExperiment) return;
        function handleKeyDown(event) {
            if (event.key === "Escape") {
                closeExperimentDetails();
            }
        }
        window.addEventListener("keydown", handleKeyDown);
        return () => {
            window.removeEventListener("keydown", handleKeyDown);
        };
    }, [selectedExperiment]);

    useEffect(() => {
        if (!isFilterModalOpen) return;
        const handleKeyDown = (event) => {
            if (event.key === "Escape") {
                setIsFilterModalOpen(false);
            }
        };
        const previousOverflow = document.body.style.overflow;
        document.body.style.overflow = "hidden";
        document.addEventListener("keydown", handleKeyDown);
        return () => {
            document.body.style.overflow = previousOverflow;
            document.removeEventListener("keydown", handleKeyDown);
        };
    }, [isFilterModalOpen]);

    return (
        <div className="min-h-screen md:h-screen md:overflow-hidden md:flex">
            <Sidebar />
            <main className="min-w-0 flex-1 md:overflow-y-auto px-5 py-7 sm:px-8 lg:px-10">
                <DashboardHeader />
                <section id="overview" className="mt-9">
                    <div className="mb-4">
                        <h2 className="text-lg font-semibold">
                            Dataset Overview
                        </h2>
                        <p className="mt-1 text-sm text-(--muted)">
                            Your dataset metrics will appear here after upload.
                        </p>
                    </div>
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                        {overviewCards.map((card) => (
                            <OverviewCard key={card.label} card={card} />
                        ))}
                    </div>
                </section>
                <section id="inspector" className="mt-8">
                    <div className="mb-4">
                        <h2 className="text-lg font-semibold">
                            Dataset Inspector
                        </h2>
                        <p className="mt-1 text-sm text-(--muted)">
                            Start with a CSV file to understand its quality and
                            structure.
                        </p>
                    </div>
                    <div className="rounded-2xl border border-(--border) bg-white p-6 sm:p-8">
                        <DatasetUploader
                            onUploadSuccess={handleUploadSuccess}
                            onFileSelected={() => setTrainingResult(null)}
                        />
                    </div>
                </section>
                <SavedDatasets
                    datasets={savedDatasets}
                    isLoading={isLoadingDatasets}
                    error={datasetsError}
                    loadingDatasetId={loadingDatasetId}
                    deletingDatasetId={deletingDatasetId}
                    onLoad={handleLoadSavedDataset}
                    onDelete={handleDeleteDataset}
                />
                <DatasetAnalysis
                    analysisRef={analysisRef}
                    dataset={dataset}
                    missingChartData={missingChartData}
                    columnTypeData={columnTypeData}
                    histogramColumns={histogramColumns}
                    histogramData={histogramData}
                    selectedHistogram={effectiveSelectedHistogram}
                    onSelectedHistogramChange={setSelectedHistogram}
                    categoricalColumns={categoricalColumns}
                    categoricalData={categoricalData}
                    selectedCategory={effectiveSelectedCategory}
                    onSelectedCategoryChange={setSelectedCategory}
                />
                <TrainingPanel
                    dataset={dataset}
                    activeDatasetId={activeDatasetId}
                    targetColumn={targetColumn}
                    taskType={taskType}
                    testSize={testSize}
                    preprocessingConfig={preprocessingConfig}
                    onPreprocessingConfigChange={(value) => {
                        setPreprocessingConfig(value);
                        setTrainingResult(null);
                        setTrainingError("");
                        setTuningResult(null);
                        setTuningError("");
                    }}
                    isTraining={isTraining}
                    trainingError={trainingError}
                    trainingResult={trainingResult}
                    onTargetColumnChange={(value) => {
                        setTargetColumn(value);
                        setTrainingResult(null);
                        setTrainingError("");
                        setTuningResult(null);
                        setTuningError("");
                    }}
                    onTaskTypeChange={setTaskType}
                    onTestSizeChange={(value) => {
                        setTestSize(value);
                        setTrainingResult(null);
                        setTrainingError("");
                        setTuningResult(null);
                        setTuningError("");
                    }}
                    onTrain={handleTrainModel}
                />
                {dataset && activeDatasetId && (
                    <TuningPanel
                        taskType={taskType}
                        tuningConfig={tuningConfig}
                        onTuningConfigChange={setTuningConfig}
                        isTuning={isTuning}
                        tuningError={tuningError}
                        tuningResult={tuningResult}
                        onTune={handleTuneModel}
                    />
                )}
                <ExperimentWorkspace
                    comparisonRef={comparisonRef}
                    state={{
                        filteredExperiments,
                        sortedExperiments,
                        experiments,
                        activeDatasetId,
                        isLoadingExperiments,
                        experimentsError,
                        experimentSelectionError,
                        isLoadingExperimentDetails,
                        experimentDetailsError,
                        deletingExperimentId,
                        selectedExperimentIds,
                        activeExperimentFilterCount,
                        isComparisonActive,
                        selectedExperiments,
                        availableComparisonMetrics,
                        selectedComparisonMetric,
                        primaryMetric,
                        comparisonChartData,
                        bestExperiments,
                        bestMetricValue,
                    }}
                    actions={{
                        openFilterModal,
                        resetAppliedExperimentFilters,
                        toggleExperimentSelection,
                        fetchExperimentDetails,
                        handleDeleteExperiment,
                        setSelectedExperimentIds,
                        setIsComparisonActive,
                        setSelectedComparisonMetric,
                        isBetterMetric,
                        getMetricDirection,
                        getMetricImprovement,
                    }}
                />
                <footer className="pb-4 pt-10 text-center text-xs text-(--muted)">
                    ModelForge · Build thoughtfully. Evaluate reliably.
                </footer>
                <DashboardModals
                    selectedExperiment={selectedExperiment}
                    experimentEvaluation={experimentEvaluation}
                    isLoadingEvaluation={isLoadingEvaluation}
                    evaluationError={evaluationError}
                    getToken={getToken}
                    isFilterModalOpen={isFilterModalOpen}
                    onCloseExperiment={closeExperimentDetails}
                    onCloseFilter={closeFilterModal}
                    draftFilters={{
                        draftModelFilter,
                        draftTargetFilter,
                        draftTaskFilter,
                        draftExperimentSort,
                    }}
                    onDraftFiltersChange={{
                        setDraftModelFilter,
                        setDraftTargetFilter,
                        setDraftTaskFilter,
                        setDraftExperimentSort,
                    }}
                    available={{
                        availableExperimentModels,
                        availableExperimentTargets,
                    }}
                    onResetDraft={resetExperimentFilters}
                    onApply={applyExperimentFilters}
                />
            </main>
        </div>
    );
}
