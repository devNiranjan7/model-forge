from auth import require_auth
from fastapi.testclient import TestClient
from main import app

app.dependency_overrides[require_auth] = lambda: "test-user-id"
client = TestClient(app)
