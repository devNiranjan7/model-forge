
# ModelForge Exported Model

This package contains a trained machine learning pipeline exported from ModelForge.

## Package contents

- `model.joblib` — Trained scikit-learn pipeline.
- `preprocessing.py` — Custom preprocessing transformers required by the pipeline.
- `requirements.txt` — Compatible dependency versions.
- `README.md` — Loading and prediction instructions.

## Requirements

- Python 3.13
- Dependencies listed in `requirements.txt`

## Installation

Create and activate a virtual environment, then install the dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Loading the model

Keep `model.joblib` and `preprocessing.py` in the same directory.

```python
import joblib

model = joblib.load("model.joblib")
```

## Making predictions

Pass input data with the same feature names and structure expected by the model.

```python
import pandas as pd

input_data = pd.DataFrame(
    {
        "feature_1": [10],
        "feature_2": [20],
    }
)

predictions = model.predict(input_data)

print(predictions)
```

Replace the example feature names and values with the features expected by your model.

For classification models, you can also retrieve prediction probabilities:

```python
probabilities = model.predict_proba(input_data)

print(probabilities)
```

`predict_proba()` is available only for models that support probability predictions.

## Important notes

- Use compatible Python and dependency versions.
- Input features must match the training feature schema.
- The exported pipeline includes fitted preprocessing steps.
- Do not manually preprocess input data unless the model specifically requires it.
- Only load model files from trusted sources. Joblib uses Python pickle serialization and can execute arbitrary code during loading.
