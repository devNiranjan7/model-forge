# ModelForge

A beginner-friendly machine learning experimentation platform that helps users explore datasets, prepare data, train machine learning models, evaluate performance, and track experiments — all in one place.

## Technology Stack

- **Frontend:** Next.js (App Router), JavaScript, Tailwind CSS, Recharts
- **Backend:** Python, FastAPI
- **Data Processing:** Pandas, NumPy
- **Machine Learning:** scikit-learn
- **Database:** MongoDB
- **Dataset Storage:** Cloudflare R2
- **Authentication:** Clerk
- **Testing:** Pytest

## Project Structure

```text
model-forge/
├── frontend/    # Next.js application
└── backend/     # FastAPI services and ML pipeline
```

## Features Implemented

### Phase 1: Dataset Inspector Backend

- CSV file validation and upload
- Dataset structure and data-quality analysis
- Missing-value and duplicate-row detection
- Column types and unique-value analysis
- Numerical summary statistics
- Dataset warnings and automated tests

### Phase 2: Dataset Inspector Frontend

- Interactive dataset dashboard
- Dataset overview cards
- Column overview table
- Missing-value and column-type charts
- Numerical and categorical feature distributions
- Numerical summary statistics
- Data-quality warnings

### Phase 3: ML Training & Persistent Dataset Management

- Train baseline classification and regression models
- Logistic Regression for classification
- Linear Regression for regression
- Numerical and categorical feature preprocessing
- Missing-value imputation
- Numerical feature scaling
- Categorical feature encoding
- Configurable train-test split
- Classification metrics: Accuracy, Precision, Recall, and F1-score
- Regression metrics: MAE, RMSE, and R²
- Frontend training form and evaluation-results dashboard
- Backend API tests
- Persistent dataset metadata using MongoDB
- Private dataset file storage using Cloudflare R2
- Upload and manage saved datasets
- Retrieve previously uploaded datasets
- User-specific dataset ownership

### Phase 4: Experiment Tracking, Model Comparison & App Entry

- Automatically save successful training experiments
- Persistent experiment history
- View detailed experiment results
- Delete individual experiments
- Compare multiple training experiments
- Model performance comparison charts
- Metric-based model comparison
- Identify the best-performing model
- Filter and sort experiments
- Track model performance improvements against a baseline
- User-specific experiment ownership
- Public ModelForge landing page
- Product overview and feature showcase
- Responsive navigation and layout
- Product preview and workflow sections
- Sign-in and sign-up integration using Clerk
- Protected dashboard access
- Redirect authenticated users to the dashboard

### Phase 5: Data Preprocessing & Feature Engineering

- Configure numeric and categorical missing-value imputation
- Optionally remove duplicate rows
- Choose one-hot or ordinal categorical encoding
- Choose standard scaling, min-max scaling, or no scaling
- Optionally clip numeric outliers using the IQR method
- Optionally select features using variance threshold or SelectKBest
- Apply preprocessing as part of the training pipeline
- Save preprocessing settings and duplicate-removal counts with experiments

### Phase 6: Hyperparameter Optimization

- Tune classification and regression models with Grid Search or Randomized Search
- Configure model parameters, cross-validation folds, scoring, and search iterations
- Validate model compatibility and search-space size
- Review the best parameters, cross-validation score, holdout metrics, and search duration
- Save tuned runs to experiment history for filtering and comparison with other runs

### Phase 7: Advanced Model Evaluation & Interpretation

- Classification metrics, confusion matrices, ROC curves, and precision-recall curves
- Regression metrics, actual-versus-predicted analysis, residual plots, and prediction errors
- Permutation-based feature importance
- Interactive evaluation visualizations in the experiment dashboard

### Phase 8: Model Export & Prediction

- Export trained model artifacts
- Generate predictions for individual feature records
- Upload CSV files for batch predictions
- Download batch prediction results as CSV
- Validate prediction input columns and values

### Phase 9: Product Polish (Complete)

- Improve user experience
- Responsive design improvements
- Performance and reliability improvements

## Development Status

| Phase | Description | Status |
|---|---|---|
| 1 | Dataset Inspector Backend | Complete |
| 2 | Dataset Inspector Frontend | Complete |
| 3 | ML Training & Persistent Dataset Management | Complete |
| 4 | Experiment Tracking, Model Comparison & App Entry | Complete |
| 5 | Data Preprocessing & Feature Engineering | Complete |
| 6 | Hyperparameter Optimization | Complete |
| 7 | Advanced Model Evaluation & Interpretation | Complete |
| 8 | Model Export & Prediction | Complete |
| 9 | Product Polish | Complete |

## Running Locally

### Backend

```bash
cd backend

python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

uvicorn main:app --reload
```

The backend API runs at:

`http://127.0.0.1:8000`

### Frontend

Open a separate terminal:

```bash
cd frontend

npm install
npm run dev
```

Open the application at:

`http://localhost:3000`

Configure the frontend environment in `frontend/.env.local`:

| Variable | Description |
|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | Backend base URL, such as `http://127.0.0.1:8000` |
| `NEXT_PUBLIC_CLERK_SIGN_IN_URL` | Clerk sign-in route |
| `NEXT_PUBLIC_CLERK_SIGN_UP_URL` | Clerk sign-up route |
| `NEXT_PUBLIC_CLERK_SIGN_IN_FALLBACK_REDIRECT_URL` | Default destination after sign-in |
| `NEXT_PUBLIC_CLERK_SIGN_UP_FALLBACK_REDIRECT_URL` | Default destination after sign-up |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | Clerk publishable key for the frontend |
| `CLERK_SECRET_KEY` | Clerk server-side secret key; never expose it with a `NEXT_PUBLIC_` prefix |

Configure the backend environment in `backend/.env`:

| Variable | Description |
|---|---|
| `CLERK_SECRET_KEY` | Clerk backend secret key |
| `CLERK_AUTHORIZED_PARTIES` | Comma-separated allowed frontend origins, such as `http://localhost:3000` |
| `CLERK_JWT_KEY` | Optional Clerk JWT verification key |
| `MONGODB_URI` | MongoDB connection URI |
| `MONGODB_DATABASE` | Database name; defaults to `modelforge` |
| `R2_ACCOUNT_ID` | Cloudflare account ID |
| `R2_ACCESS_KEY_ID` | Cloudflare R2 access key ID |
| `R2_SECRET_ACCESS_KEY` | Cloudflare R2 secret access key |
| `R2_BUCKET_NAME` | R2 bucket for uploaded datasets |
| `R2_ENDPOINT_URL` | Cloudflare R2 S3-compatible endpoint |
| `FRONTEND_ORIGINS` | Comma-separated frontend origins allowed by backend CORS |

Never commit environment files containing secrets.

## Render Free Cold Starts

The frontend checks the backend's `/health` endpoint when it starts. Safe GET requests retry transient network and server errors with bounded exponential backoff; uploads and other mutations are never retried automatically. If the backend is still unavailable, the frontend shows a status message and manual retry button. Existing `NEXT_PUBLIC_API_BASE_URL` settings are unchanged.

## Project Vision

ModelForge aims to make machine learning experimentation more accessible to beginners by providing an organized workspace to explore datasets, prepare features, train models, evaluate results, and compare experiments without having to build the entire workflow from scratch.
