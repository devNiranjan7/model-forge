import io

import joblib


def serialize_artifact(data) -> bytes:
    buffer = io.BytesIO()
    joblib.dump(data, buffer)
    buffer.seek(0)
    return buffer.getvalue()


def deserialize_artifact(data: bytes):
    buffer = io.BytesIO(data)
    return joblib.load(buffer)
