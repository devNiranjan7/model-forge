from uuid import uuid4

import pytest

from storage import (
    check_r2_connection,
    delete_file,
    download_file,
    upload_file,
)

pytestmark = pytest.mark.integration


def test_r2_storage():
    assert check_r2_connection()

    object_key = f"test/model-forge-test-{uuid4()}.csv"
    original_data = b"name,price\nHouse,500000\n"

    try:
        upload_file(original_data, object_key)
        assert download_file(object_key) == original_data
    finally:
        delete_file(object_key)
