import logging
import os

import boto3
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

R2_ACCOUNT_ID = os.getenv("R2_ACCOUNT_ID")
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY")
R2_BUCKET_NAME = os.getenv("R2_BUCKET_NAME")
R2_ENDPOINT_URL = os.getenv("R2_ENDPOINT_URL")

required_variables = {
    "R2_ACCOUNT_ID": R2_ACCOUNT_ID,
    "R2_ACCESS_KEY_ID": R2_ACCESS_KEY_ID,
    "R2_SECRET_ACCESS_KEY": R2_SECRET_ACCESS_KEY,
    "R2_BUCKET_NAME": R2_BUCKET_NAME,
    "R2_ENDPOINT_URL": R2_ENDPOINT_URL,
}

missing_variables = [name for name, value in required_variables.items() if not value]

if missing_variables:
    raise RuntimeError(
        f"Missing R2 environment variables: {', '.join(missing_variables)}"
    )

s3_client = boto3.client(
    "s3",
    endpoint_url=R2_ENDPOINT_URL,
    aws_access_key_id=R2_ACCESS_KEY_ID,
    aws_secret_access_key=R2_SECRET_ACCESS_KEY,
    region_name="auto",
)


def check_r2_connection():
    try:
        s3_client.head_bucket(Bucket=R2_BUCKET_NAME)
        return True
    except Exception:
        logger.exception("R2 connection check failed")
        return False


def upload_file(
    file_data: bytes, object_key: str, content_type: str = "application/octet-stream"
):
    s3_client.put_object(
        Bucket=R2_BUCKET_NAME,
        Key=object_key,
        Body=file_data,
        ContentType=content_type,
    )


def download_file(object_key: str):
    response = s3_client.get_object(
        Bucket=R2_BUCKET_NAME,
        Key=object_key,
    )
    try:
        return response["Body"].read()
    finally:
        response["Body"].close()


def delete_file(object_key: str):
    s3_client.delete_object(
        Bucket=R2_BUCKET_NAME,
        Key=object_key,
    )


def delete_files(object_keys: list[str]):
    failed_keys = []
    for object_key in object_keys:
        if not object_key:
            continue
        try:
            delete_file(object_key)
        except Exception:  # noqa: BLE001
            failed_keys.append(object_key)
    if failed_keys:
        raise RuntimeError(f"Failed to delete {len(failed_keys)} storage object(s).")
