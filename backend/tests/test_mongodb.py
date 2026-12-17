import pytest

from database import check_database_connection

pytestmark = pytest.mark.integration


def test_mongodb_connection():
    assert check_database_connection()