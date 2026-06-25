"""Shared MongoDB connection management.

Provides a singleton MongoClient and a helper to retrieve the ICD codes
collection, eliminating repeated client creation across lookup functions.
"""

import os
from functools import lru_cache
from typing import Dict, Optional

from pymongo import MongoClient
from pymongo.collection import Collection


@lru_cache(maxsize=1)
def _get_client() -> MongoClient:
    """Return a cached MongoClient (created once per process)."""
    mongo_uri = os.getenv("MONGO_URI", "mongodb://192.168.35.50:27017")
    return MongoClient(mongo_uri)


def get_collection() -> Collection:
    """Return the ICD codes collection using shared client."""
    db_name = os.getenv("DB_NAME", "code-ez-dev")
    coll_name = os.getenv("COLL_NAME", "icd_codes")
    client = _get_client()
    return client[db_name][coll_name]


def find_code_document(code: str) -> Optional[Dict]:
    """Look up a single ICD code document by code or _id.

    This is the single shared query pattern used by all lookup functions,
    replacing the repeated ``coll.find_one({"$or": [...]})`` calls.
    """
    coll = get_collection()
    return coll.find_one({"$or": [{"code": code}, {"_id": code}]})
