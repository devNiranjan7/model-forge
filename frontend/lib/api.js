const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/+$/, "");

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
    const response = await fetch(`${API_BASE_URL}${path}`, {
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
    const response = await fetch(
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
    const response = await fetch(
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
