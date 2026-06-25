from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, PyMongoError
from typing import List, Any, Dict, Optional
import logging
import math
import os

logger = logging.getLogger(__name__)


# ------------------------
# Custom exceptions
# ------------------------
class ICDCheckError(Exception):
    """Base exception for icd_check errors."""


class DatabaseConnectionError(ICDCheckError):
    """Raised when unable to connect to MongoDB."""


class DatabaseQueryError(ICDCheckError):
    """Raised when a database query fails."""


# ------------------------
# MongoDB connection
# ------------------------
def get_collection():
    """
    Return the MongoDB collection handle.

    Raises:
        DatabaseConnectionError: If the MongoDB URI is missing or connection
            cannot be established.
    """
    mongo_uri = os.getenv("MONGO_URI", "mongodb://192.168.35.50:27017")
    db_name = os.getenv("DB_NAME", "code-ez-dev")
    coll_name = os.getenv("COLL_NAME", "icd_codes")

    try:
        client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        # Force a connection check so failures surface here rather than on first query.
        client.admin.command("ping")
    except ConnectionFailure as exc:
        logger.error("Failed to connect to MongoDB at %s: %s", mongo_uri, exc)
        raise DatabaseConnectionError(
            f"Cannot connect to MongoDB at {mongo_uri}"
        ) from exc

    return client[db_name][coll_name]


# ------------------------
# Helpers
# ------------------------
def _value_is_present(v: Any) -> bool:
    """Interpret whether a value means 'present' (CMS/RxHCC applies)."""
    if v is None:
        return False

    # handle dict from BSON export like {"$numberDouble": "NaN"}
    if isinstance(v, dict):
        for k in v.values():
            return _value_is_present(k)
        return False

    # numeric
    if isinstance(v, (int, float)):
        if isinstance(v, float) and math.isnan(v):
            return False
        return v != 0

    # string
    s = str(v).strip().lower()
    if s in ("", "nan", "none", "null"):
        return False
    if s in ("yes", "true", "1", "y"):
        return True
    if s in ("no", "false", "0", "n"):
        return False

    return True


def _doc_has_type(doc: Optional[Dict], type_prefix: str) -> bool:
    """
    Check if icd10_mappings contains any key starting with type_prefix ("cms_hcc" or "rxhcc")
    and that value is present/True.
    """
    if not doc:
        return False

    mappings = doc.get("icd10_mappings", {}) or {}
    for k, v in mappings.items():
        if k.lower().startswith(type_prefix.lower()):
            if _value_is_present(v):
                return True
    return False


def _find_code(coll, code: str) -> Optional[Dict]:
    """
    Look up a single ICD code document by code or _id.

    Raises:
        DatabaseQueryError: If the query fails due to a database error.
    """
    try:
        return coll.find_one({"$or": [{"code": code}, {"_id": code}]})
    except PyMongoError as exc:
        logger.error("Query failed for code '%s': %s", code, exc)
        raise DatabaseQueryError(f"Database query failed for code '{code}'") from exc


# ------------------------
# Public API
# ------------------------
def is_CMS_ICD(code: str) -> bool:
    """
    Return True if the given ICD code maps to a CMS-HCC.

    Raises:
        DatabaseConnectionError: If MongoDB is unreachable.
        DatabaseQueryError: If the query fails.
    """
    coll = get_collection()
    doc = _find_code(coll, code)
    return _doc_has_type(doc, "cms_hcc")


def is_RxHCC_ICD(code: str) -> bool:
    """
    Return True if the given ICD code maps to an RxHCC.

    Raises:
        DatabaseConnectionError: If MongoDB is unreachable.
        DatabaseQueryError: If the query fails.
    """
    coll = get_collection()
    doc = _find_code(coll, code)
    return _doc_has_type(doc, "rxhcc")


def codes_to_labels(codes: List[str]) -> List[str]:
    """
    Return a list of labels for each code: 'C', 'R', 'C,R', or ''.

    If an individual code lookup fails, a warning is logged and the code
    receives an empty-string label rather than aborting the entire batch.

    Raises:
        DatabaseConnectionError: If MongoDB is unreachable.
    """
    coll = get_collection()
    results: List[str] = []
    for c in codes:
        try:
            doc = _find_code(coll, c)
        except DatabaseQueryError:
            logger.warning("Skipping code '%s' due to query error", c)
            results.append("")
            continue

        cms = _doc_has_type(doc, "cms_hcc")
        rx = _doc_has_type(doc, "rxhcc")
        if cms and rx:
            results.append("C,R")
        elif cms:
            results.append("C")
        elif rx:
            results.append("R")
        else:
            results.append("")
    return results


# ------------------------
# Example usage (interactive)
# ------------------------
if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s: %(message)s",
    )

    try:
        while True:
            raw_input = input(
                "\nEnter ICD code(s) (comma separated, or press Enter to quit): "
            ).strip()
            if not raw_input:
                print("Exiting...")
                break

            # support multiple codes separated by comma
            codes = [c.strip() for c in raw_input.split(",") if c.strip()]

            try:
                if len(codes) == 1:
                    code = codes[0]
                    cms = is_CMS_ICD(code)
                    rx = is_RxHCC_ICD(code)
                    print(f"Is CMS?   {cms}")
                    print(f"Is RxHCC? {rx}")
                else:
                    labels = codes_to_labels(codes)
                    for c, label in zip(codes, labels):
                        print(f"{c} → {label}")
            except DatabaseConnectionError as exc:
                print(f"Error: {exc}")
                logger.debug("Connection error details", exc_info=True)
            except DatabaseQueryError as exc:
                print(f"Error: {exc}")
                logger.debug("Query error details", exc_info=True)
    except KeyboardInterrupt:
        print("\nInterrupted. Exiting...")
