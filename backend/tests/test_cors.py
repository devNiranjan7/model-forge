from fastapi.testclient import TestClient
from main import app


def test_cors_exposes_content_disposition():
    client = TestClient(app)

    response = client.get(
        "/api/experiments/test-experiment-id/export",
        headers={
            "Origin": "http://localhost:3000",
        },
    )

    assert response.headers["access-control-allow-origin"] == ("http://localhost:3000")
    assert response.headers["access-control-expose-headers"] == ("Content-Disposition")
