"use client";

import dynamic from "next/dynamic";

const EvaluationPanel = dynamic(() => import("./EvaluationPanel.js"), {
    loading: () => (
        <p className="mt-6 text-sm text-gray-500">
            Loading evaluation charts...
        </p>
    ),
});

export default EvaluationPanel;
