import logging
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import certifi
from dotenv import load_dotenv
from pymongo import MongoClient, ReturnDocument

load_dotenv()

logger = logging.getLogger(__name__)
TRAINING_LEASE_DURATION = timedelta(minutes=15)

MONGODB_URI = os.getenv("MONGODB_URI")
MONGODB_DATABASE = os.getenv("MONGODB_DATABASE", "modelforge")

if not MONGODB_URI:
    raise ValueError("MONGODB_URI is missing from environment variables")

client = MongoClient(
    MONGODB_URI,
    serverSelectionTimeoutMS=5000,
    tlsCAFile=certifi.where(),
    tz_aware=True,
)

db = client[MONGODB_DATABASE]


def get_database():
    return db


def check_database_connection():
    try:
        client.admin.command("ping")
        return True
    except Exception:
        logger.exception("MongoDB connection check failed")
        return False


datasets_collection = db["datasets"]
experiments_collection = db["experiments"]

datasets_collection.create_index([("user_id", 1), ("created_at", -1)])
experiments_collection.create_index([("user_id", 1), ("created_at", -1)])


def save_dataset(dataset):
    datasets_collection.insert_one(dataset)
    return dataset


def get_user_datasets(user_id):
    return list(
        datasets_collection.find(
            {
                "user_id": user_id,
                "deletion_pending": {"$ne": True},
            },
            {
                "_id": 1,
                "filename": 1,
                "rows": 1,
                "columns": 1,
                "file_size": 1,
                "created_at": 1,
            },
        ).sort("created_at", -1)
    )


def get_user_dataset(dataset_id, user_id):
    return datasets_collection.find_one({"_id": dataset_id, "user_id": user_id})


def delete_user_dataset(dataset_id, user_id):
    return datasets_collection.delete_one({"_id": dataset_id, "user_id": user_id})


def mark_dataset_deletion_pending(dataset_id, user_id):
    now = datetime.now(UTC)

    return datasets_collection.find_one_and_update(
        {
            "_id": dataset_id,
            "user_id": user_id,
            "training_leases": {
                "$not": {
                    "$elemMatch": {
                        "expires_at": {"$gt": now},
                    }
                }
            },
        },
        {
            "$set": {"deletion_pending": True},
        },
        return_document=ReturnDocument.AFTER,
    )


def finalize_dataset_deletion(dataset_id, user_id):
    return datasets_collection.delete_one(
        {
            "_id": dataset_id,
            "user_id": user_id,
            "deletion_pending": True,
        }
    )


def save_experiment(experiment):
    experiments_collection.insert_one(experiment)
    return experiment


def get_user_experiments(user_id):
    return list(
        experiments_collection.find(
            {
                "user_id": user_id,
                "deletion_pending": {"$ne": True},
            }
        ).sort("created_at", -1)
    )


def get_user_dataset_experiments(dataset_id, user_id):
    return list(
        experiments_collection.find(
            {
                "dataset_id": dataset_id,
                "user_id": user_id,
            }
        )
    )


def get_user_experiment(experiment_id, user_id):
    return experiments_collection.find_one({"_id": experiment_id, "user_id": user_id})


def mark_experiment_deletion_pending(experiment_id, user_id):
    return experiments_collection.find_one_and_update(
        {
            "_id": experiment_id,
            "user_id": user_id,
        },
        {
            "$set": {"deletion_pending": True},
        },
        return_document=ReturnDocument.AFTER,
    )


def finalize_experiment_deletion(experiment_id, user_id):
    return experiments_collection.delete_one(
        {
            "_id": experiment_id,
            "user_id": user_id,
            "deletion_pending": True,
        }
    )


def delete_user_experiment(experiment_id, user_id):
    experiment = get_user_experiment(experiment_id, user_id)
    if not experiment:
        return None

    result = experiments_collection.delete_one(
        {"_id": experiment_id, "user_id": user_id}
    )
    if result.deleted_count == 0:
        return None

    return experiment


def begin_dataset_training(dataset_id, user_id):
    now = datetime.now(UTC)
    lease_id = str(uuid4())
    expires_at = now + TRAINING_LEASE_DURATION
    dataset = datasets_collection.find_one_and_update(
        {
            "_id": dataset_id,
            "user_id": user_id,
            "deletion_pending": {"$ne": True},
        },
        [
            {
                "$set": {
                    "training_leases": {
                        "$concatArrays": [
                            {
                                "$filter": {
                                    "input": {"$ifNull": ["$training_leases", []]},
                                    "as": "lease",
                                    "cond": {"$gt": ["$$lease.expires_at", now]},
                                }
                            },
                            [
                                {
                                    "lease_id": lease_id,
                                    "expires_at": expires_at,
                                }
                            ],
                        ]
                    }
                }
            }
        ],
        return_document=ReturnDocument.AFTER,
    )
    if not dataset:
        return None
    return {
        "dataset": dataset,
        "lease_id": lease_id,
    }


def renew_dataset_training(dataset_id, user_id, lease_id):
    now = datetime.now(UTC)
    return datasets_collection.update_one(
        {
            "_id": dataset_id,
            "user_id": user_id,
            "training_leases": {
                "$elemMatch": {
                    "lease_id": lease_id,
                    "expires_at": {"$gt": now},
                }
            },
        },
        [
            {
                "$set": {
                    "training_leases": {
                        "$map": {
                            "input": "$training_leases",
                            "as": "lease",
                            "in": {
                                "$cond": [
                                    {
                                        "$eq": [
                                            "$$lease.lease_id",
                                            lease_id,
                                        ]
                                    },
                                    {
                                        "lease_id": "$$lease.lease_id",
                                        "expires_at": (now + TRAINING_LEASE_DURATION),
                                    },
                                    "$$lease",
                                ]
                            },
                        }
                    }
                }
            }
        ],
    )


def end_dataset_training(dataset_id, user_id, lease_id):
    return datasets_collection.update_one(
        {
            "_id": dataset_id,
            "user_id": user_id,
        },
        {
            "$pull": {
                "training_leases": {"lease_id": lease_id},
            }
        },
    )
