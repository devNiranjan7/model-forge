"use client";

import { useEffect, useState } from "react";
import {
    checkBackend,
    subscribeToBackendStatus,
} from "../../lib/api.js";

export default function BackendStatus() {
    const [status, setStatus] = useState("idle");

    useEffect(() => {
        const unsubscribe = subscribeToBackendStatus(setStatus);
        checkBackend();
        return unsubscribe;
    }, []);

    if (status !== "waking" && status !== "unavailable") {
        return null;
    }

    return (
        <div
            role="status"
            aria-live="polite"
            className="fixed inset-x-0 top-0 z-100 flex items-center justify-center gap-3 bg-amber-100 px-4 py-2 text-center text-sm text-amber-950 shadow-sm"
        >
            <span>
                {status === "waking"
                    ? "Waking up the server. This may take a moment..."
                    : "The server is taking longer than usual to respond."}
            </span>
            {status === "unavailable" && (
                <button
                    type="button"
                    onClick={() => checkBackend()}
                    className="font-semibold underline underline-offset-2"
                >
                    Retry connection
                </button>
            )}
        </div>
    );
}
