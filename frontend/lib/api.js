export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(
    /\/+$/,
    "",
);
const RETRYABLE_STATUS_CODES = new Set([408, 425, 429, 500, 502, 503, 504]);
const MAX_RETRIES = 3;
const RETRY_BASE_DELAY_MS = 1000;
const REQUEST_TIMEOUT_MS = 20000;

let activeRecoveries = 0;
let failedRecoveries = 0;

function setBackendStatus(status) {
    if (typeof window !== "undefined") {
        window.dispatchEvent(
            new CustomEvent("render-backend-status", { detail: status }),
        );
    }
}

function finishRecovery(succeeded) {
    if (activeRecoveries === 0) {
        return;
    }

    activeRecoveries -= 1;
    if (!succeeded) {
        failedRecoveries += 1;
    }
    if (activeRecoveries === 0) {
        setBackendStatus(failedRecoveries ? "unavailable" : "ready");
    }
}

export function subscribeToBackendStatus(listener) {
    const handleStatus = (event) => listener(event.detail);
    window.addEventListener("render-backend-status", handleStatus);
    return () =>
        window.removeEventListener("render-backend-status", handleStatus);
}

export async function fetchWithRetry(url, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const canRetry = method === "GET";
    let retryCount = 0;
    let recoveryTracked = false;

    while (true) {
        const controller = canRetry ? new AbortController() : null;
        const timeout =
            controller &&
            setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
        let response;

        try {
            response = await fetch(url, {
                ...options,
                ...(controller ? { signal: controller.signal } : {}),
            });
        } catch (error) {
            clearTimeout(timeout);
            if (canRetry && retryCount < MAX_RETRIES) {
                if (!recoveryTracked) {
                    if (activeRecoveries === 0) {
                        failedRecoveries = 0;
                    }
                    activeRecoveries += 1;
                    recoveryTracked = true;
                    setBackendStatus("waking");
                }
                await new Promise((resolve) =>
                    setTimeout(
                        resolve,
                        RETRY_BASE_DELAY_MS * 2 ** retryCount,
                    ),
                );
                retryCount += 1;
                continue;
            }

            if (recoveryTracked) {
                finishRecovery(false);
            }
            if (canRetry || !error.name?.includes("Abort")) {
                setBackendStatus("unavailable");
            }
            throw error;
        }
        clearTimeout(timeout);

        if (
            canRetry &&
            RETRYABLE_STATUS_CODES.has(response.status) &&
            retryCount < MAX_RETRIES
        ) {
            if (!recoveryTracked) {
                if (activeRecoveries === 0) {
                    failedRecoveries = 0;
                }
                activeRecoveries += 1;
                recoveryTracked = true;
                setBackendStatus("waking");
            }
            await new Promise((resolve) =>
                setTimeout(resolve, RETRY_BASE_DELAY_MS * 2 ** retryCount),
            );
            retryCount += 1;
            continue;
        }

        if (recoveryTracked) {
            finishRecovery(!RETRYABLE_STATUS_CODES.has(response.status));
        }
        if (RETRYABLE_STATUS_CODES.has(response.status)) {
            setBackendStatus("unavailable");
        }
        return response;
    }
}

export async function checkBackend() {
    if (!API_BASE_URL) {
        return false;
    }

    setBackendStatus("waking");
    try {
        const response = await fetchWithRetry(`${API_BASE_URL}/health`);
        if (!response.ok) {
            setBackendStatus("unavailable");
            return false;
        }
        setBackendStatus("ready");
        return true;
    } catch {
        setBackendStatus("unavailable");
        return false;
    }
}

function formatApiError(
    detail,
    fallback = "Request failed. Please try again.",
) {
    if (typeof detail === "string") {
        return detail;
    }
    if (Array.isArray(detail)) {
        const messages = detail
            .map((item) => {
                if (typeof item === "string") return item;
                if (item?.msg) return item.msg;
                return null;
            })
            .filter(Boolean);
        return messages.join(". ") || fallback;
    }
    if (detail && typeof detail === "object") {
        const messages = [];
        if (detail.missing_features?.length) {
            messages.push(
                `Missing features: ${detail.missing_features.join(", ")}`,
            );
        }
        if (detail.unexpected_features?.length) {
            messages.push(
                `Unexpected features: ${detail.unexpected_features.join(", ")}`,
            );
        }
        if (messages.length) {
            return messages.join(". ");
        }
        if (detail.msg) {
            return detail.msg;
        }
    }

    return fallback;
}

async function authorizedRequest(getToken, path, options = {}) {
    const token = await getToken();
    if (!token) {
        throw new Error("Authentication required. Please sign in again.");
    }
    const headers = new Headers(options.headers || {});
    headers.set("Authorization", `Bearer ${token}`);
    const response = await fetchWithRetry(`${API_BASE_URL}${path}`, {
        ...options,
        headers,
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        throw new Error(formatApiError(data.detail));
    }

    return data;
}

export async function listDatasets(getToken) {
    const data = await authorizedRequest(getToken, "/api/datasets");
    return data.datasets || [];
}

export function getDataset(getToken, datasetId) {
    return authorizedRequest(getToken, `/api/datasets/${datasetId}`);
}

export function deleteDataset(getToken, datasetId) {
    return authorizedRequest(getToken, `/api/datasets/${datasetId}`, {
        method: "DELETE",
    });
}

export async function listExperiments(getToken) {
    const data = await authorizedRequest(getToken, "/api/experiments");
    return data.experiments || [];
}

export function getExperiment(getToken, experimentId) {
    return authorizedRequest(getToken, `/api/experiments/${experimentId}`);
}

export function deleteExperiment(getToken, experimentId) {
    return authorizedRequest(getToken, `/api/experiments/${experimentId}`, {
        method: "DELETE",
    });
}

export function trainModel(getToken, fields) {
    const formData = new FormData();
    Object.entries(fields).forEach(([key, value]) => {
        formData.append(key, value);
    });

    return authorizedRequest(getToken, "/api/models/train", {
        method: "POST",
        body: formData,
    });
}

export function tuneModel(getToken, fields) {
    const formData = new FormData();

    Object.entries(fields).forEach(([key, value]) => {
        formData.append(key, value);
    });

    return authorizedRequest(getToken, "/api/models/tune", {
        method: "POST",
        body: formData,
    });
}

export async function getExperimentEvaluation(getToken, experimentId) {
    return authorizedRequest(
        getToken,
        `/api/experiments/${experimentId}/evaluation`,
    );
}

export async function exportExperimentModel(getToken, experimentId) {
    const token = await getToken();
    if (!token) {
        throw new Error("Authentication required. Please sign in again.");
    }
    const response = await fetchWithRetry(
        `${API_BASE_URL}/api/experiments/${experimentId}/export`,
        {
            headers: {
                Authorization: `Bearer ${token}`,
            },
        },
    );
    if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(
            formatApiError(
                data.detail,
                "Unable to export model. Please try again.",
            ),
        );
    }
    const blob = await response.blob();
    const disposition = response.headers.get("Content-Disposition");
    const filename =
        disposition?.match(/filename="([^"]+)"/)?.[1] || "model.zip";

    return { blob, filename };
}

export function predictExperiment(getToken, experimentId, features) {
    return authorizedRequest(
        getToken,
        `/api/experiments/${experimentId}/predict`,
        {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({ features }),
        },
    );
}

export async function predictExperimentBatch(getToken, experimentId, file) {
    const token = await getToken();
    if (!token) {
        throw new Error("Authentication required. Please sign in again.");
    }
    const formData = new FormData();
    formData.append("file", file);
    const response = await fetchWithRetry(
        `${API_BASE_URL}/api/experiments/${experimentId}/predict/batch`,
        {
            method: "POST",
            headers: {
                Authorization: `Bearer ${token}`,
            },
            body: formData,
        },
    );
    if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(
            formatApiError(
                data.detail,
                "Unable to generate batch predictions.",
            ),
        );
    }
    return response.blob();
}
