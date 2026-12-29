import assert from "node:assert/strict";
import { afterEach, test } from "node:test";

import { fetchWithRetry } from "../lib/api.js";

const originalFetch = globalThis.fetch;

afterEach(() => {
    globalThis.fetch = originalFetch;
});

test("retries transient GET responses and returns once the backend is ready", async () => {
    let requestCount = 0;
    globalThis.fetch = async () => {
        requestCount += 1;
        return new Response(null, {
            status: requestCount < 3 ? 503 : 200,
        });
    };

    const response = await fetchWithRetry("https://backend.example/health");

    assert.equal(response.status, 200);
    assert.equal(requestCount, 3);
});

test("retries temporary network failures for GET requests", async () => {
    let requestCount = 0;
    globalThis.fetch = async () => {
        requestCount += 1;
        if (requestCount === 1) {
            throw new TypeError("Network unavailable");
        }
        return new Response(null, { status: 200 });
    };

    const response = await fetchWithRetry("https://backend.example/health");

    assert.equal(response.status, 200);
    assert.equal(requestCount, 2);
});

test("does not retry POST requests", async () => {
    let requestCount = 0;
    globalThis.fetch = async () => {
        requestCount += 1;
        return new Response(null, { status: 503 });
    };

    const response = await fetchWithRetry("https://backend.example/submit", {
        method: "POST",
    });

    assert.equal(response.status, 503);
    assert.equal(requestCount, 1);
});

test("does not retry non-recoverable GET responses", async () => {
    let requestCount = 0;
    globalThis.fetch = async () => {
        requestCount += 1;
        return new Response(null, { status: 404 });
    };

    const response = await fetchWithRetry("https://backend.example/missing");

    assert.equal(response.status, 404);
    assert.equal(requestCount, 1);
});
