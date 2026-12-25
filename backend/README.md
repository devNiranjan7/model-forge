# ModelForge Backend

The ModelForge backend is a FastAPI service for dataset inspection and storage, model training and tuning, experiment tracking, model evaluation, export, and prediction.

## Requirements

- Python 3.13 (also used by the exported-model support package)
- MongoDB
- A Cloudflare R2 bucket and S3-compatible credentials
- A Clerk application for API authentication

## Setup

From this directory, create and activate a virtual environment and install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env` and set the service configuration:

```dotenv
CLERK_SECRET_KEY=your-clerk-secret-key
CLERK_AUTHORIZED_PARTIES=http://localhost:3000
FRONTEND_ORIGINS=http://localhost:3000
MONGODB_URI=your-mongodb-connection-string
MONGODB_DATABASE=modelforge
R2_ACCOUNT_ID=your-cloudflare-account-id
R2_ACCESS_KEY_ID=your-r2-access-key-id
R2_SECRET_ACCESS_KEY=your-r2-secret-access-key
R2_BUCKET_NAME=your-r2-bucket-name
R2_ENDPOINT_URL=https://your-cloudflare-account-id.r2.cloudflarestorage.com
```

`CLERK_JWT_KEY` is optional. For local development, the authorized party and frontend origin should match the frontend URL. Keep `.env` private and never commit credentials.

## Run locally

With the virtual environment active and `.env` configured:

```bash
uvicorn main:app --reload
```

The API is available at [http://127.0.0.1:8000](http://127.0.0.1:8000). FastAPI's interactive API documentation is at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## API overview

| Prefix | Purpose |
|---|---|
| `/api/health` | Health check |
| `/api/me` | Current authenticated user |
| `/api/datasets` | Upload, inspect, list, and delete datasets |
| `/api/models` | Train baseline models and tune hyperparameters |
| `/api/experiments` | Retrieve and delete experiments; inspect evaluations; export models; make single or batch predictions |

Except for `/api/health`, API routes require a valid Clerk session token. Dataset files and model artifacts are stored in Cloudflare R2; dataset and experiment metadata is stored in MongoDB.

## Tests

Run the backend test suite from this directory:

```bash
pytest
```

Tests that use real external services are marked as integration tests and are skipped unless `RUN_INTEGRATION_TESTS=1` is set.
