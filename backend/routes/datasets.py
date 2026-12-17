import io
import logging
from datetime import UTC, datetime
from uuid import uuid4

import pandas as pd
from auth import require_auth
from database import (
    finalize_dataset_deletion,
    get_user_dataset,
    get_user_datasets,
    mark_dataset_deletion_pending,
    save_dataset,
)
from dataset_analysis import MAX_FILE_SIZE, inspect_dataframe, validate_csv
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from storage import delete_file, download_file, upload_file

router = APIRouter(prefix="/api/datasets", tags=["datasets"])

logger = logging.getLogger(__name__)


@router.post("/upload")
async def upload_dataset(
    file: UploadFile = File(...),  # noqa: B008
    user_id: str = Depends(require_auth),
):
    try:
        content = await file.read(MAX_FILE_SIZE + 1)
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413, detail="File size must not exceed 40 MB."
            )

        validate_csv(file.filename or "", content)
        try:
            df = pd.read_csv(io.BytesIO(content), encoding="utf-8-sig")
        except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError):
            raise HTTPException(
                status_code=400,
                detail="Unable to parse the CSV file. Please upload a valid CSV.",
            ) from None
        inspection = inspect_dataframe(df)
        dataset_id = str(uuid4())
        storage_key = f"users/{user_id}/dataset/{dataset_id}.csv"
        created_at = datetime.now(UTC)

        try:
            upload_file(content, storage_key, content_type="text/csv")
        except Exception:
            logger.exception("Failed to upload dataset %s to R2", dataset_id)
            raise HTTPException(
                status_code=500,
                detail="Unable to store dataset file.",
            ) from None

        dataset_metadata = {
            "_id": dataset_id,
            "user_id": user_id,
            "filename": file.filename or "dataset.csv",
            "rows": int(df.shape[0]),
            "columns": int(df.shape[1]),
            "file_size": len(content),
            "storage_key": storage_key,
            "created_at": created_at,
        }

        try:
            save_dataset(dataset_metadata)
        except Exception as error:
            logger.exception("Failed to save metadata for dataset %s", dataset_id)
            try:
                delete_file(storage_key)
            except Exception:
                logger.exception(
                    "Failed to clean up uploaded dataset %s after metadata save failure",
                    dataset_id,
                )
            raise HTTPException(
                status_code=500, detail="Unable to save dataset information."
            ) from error
    finally:
        await file.close()

    return {
        "message": "CSV file validated successfully.",
        "dataset_id": dataset_id,
        "created_at": created_at.isoformat(),
        "storage_key": storage_key,
        "filename": file.filename,
        "size_bytes": len(content),
        **inspection,
    }


@router.get("")
async def list_datasets(user_id: str = Depends(require_auth)):
    datasets = get_user_datasets(user_id)
    return {
        "datasets": [
            {
                "dataset_id": dataset["_id"],
                "filename": dataset["filename"],
                "rows": dataset["rows"],
                "columns": dataset["columns"],
                "file_size": dataset["file_size"],
                "created_at": (
                    dataset["created_at"].isoformat()
                    if dataset.get("created_at")
                    else None
                ),
            }
            for dataset in datasets
        ]
    }


@router.get("/{dataset_id}")
async def get_dataset(dataset_id: str, user_id: str = Depends(require_auth)):
    dataset = get_user_dataset(dataset_id, user_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    if dataset.get("deletion_pending"):
        raise HTTPException(
            status_code=409,
            detail="Dataset is being deleted. Please try again later.",
        )
    try:
        content = download_file(dataset["storage_key"])
    except Exception:
        logger.exception(
            "Failed to download dataset %s from R2",
            dataset_id,
        )
        raise HTTPException(
            status_code=502,
            detail="Unable to retrieve dataset file.",
        ) from None

    try:
        df = pd.read_csv(io.BytesIO(content), encoding="utf-8-sig")
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError):
        logger.exception(
            "Stored CSV for dataset %s is corrupted or unreadable",
            dataset_id,
        )
        raise HTTPException(
            status_code=500,
            detail="The stored dataset file is corrupted or unreadable.",
        ) from None

    inspection = inspect_dataframe(df)
    return {
        "dataset_id": dataset["_id"],
        "filename": dataset["filename"],
        "size_bytes": dataset["file_size"],
        "created_at": (
            dataset["created_at"].isoformat() if dataset.get("created_at") else None
        ),
        **inspection,
    }


@router.delete("/{dataset_id}")
async def delete_dataset(dataset_id: str, user_id: str = Depends(require_auth)):
    dataset = mark_dataset_deletion_pending(dataset_id, user_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found.")

    try:
        delete_file(dataset["storage_key"])
    except Exception:
        logger.exception(
            "Failed to delete storage file for dataset %s",
            dataset_id,
        )
        raise HTTPException(
            status_code=500,
            detail="Unable to delete dataset file. Please retry.",
        ) from None
    result = finalize_dataset_deletion(dataset_id, user_id)
    if result.deleted_count != 1:
        logger.error("Failed to finalize deletion for dataset %s", dataset_id)
        raise HTTPException(
            status_code=500,
            detail="Unable to delete dataset information. Please retry.",
        )
    return {"message": "Dataset deleted successfully.", "dataset_id": dataset_id}
