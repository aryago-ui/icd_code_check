from pymongo import MongoClient
from typing import List, Any, Dict
import math
import os
import re

from dotenv import load_dotenv

load_dotenv()

# Valid ICD-10 pattern: letter followed by digits, optional dot + more digits/chars
_ICD_CODE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]{1,6}(\.[A-Za-z0-9]{1,4})?$")

# ------------------------
# MongoDB connection (singleton)
# ------------------------
_client: MongoClient | None = None


def _get_client() -> MongoClient:
    global _client
    if _client is None:
        mongo_uri = os.getenv("MONGO_URI")
        if not mongo_uri:
            raise RuntimeError(
                "MONGO_URI environment variable is required "
                "(e.g. 'mongodb://user:pass@host:27017')"
            )
        _client = MongoClient(mongo_uri)
    return _client


def get_collection():
    db_name = os.getenv("DB_NAME", "code-ez-dev")
    coll_name = os.getenv("COLL_NAME", "icd_codes")
    return _get_client()[db_name][coll_name]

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


def _doc_has_type(doc: Dict, type_prefix: str) -> bool:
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

# ------------------------
# Input validation
# ------------------------
def _sanitize_code(code: str) -> str:
    """Validate and return a sanitised ICD code string.

    Raises ValueError for anything that does not look like a real ICD code.
    This also prevents NoSQL injection (e.g. passing a dict/operator).
    """
    if not isinstance(code, str):
        raise TypeError(f"ICD code must be a string, got {type(code).__name__}")
    code = code.strip()
    if not _ICD_CODE_RE.match(code):
        raise ValueError(f"Invalid ICD code format: {code!r}")
    return code


# ------------------------
# Public API
# ------------------------
def is_CMS_ICD(code: str) -> bool:
    code = _sanitize_code(code)
    coll = get_collection()
    doc = coll.find_one({"$or": [{"code": code}, {"_id": code}]})
    return _doc_has_type(doc, "cms_hcc")

def is_RxHCC_ICD(code: str) -> bool:
    code = _sanitize_code(code)
    coll = get_collection()
    doc = coll.find_one({"$or": [{"code": code}, {"_id": code}]})
    return _doc_has_type(doc, "rxhcc")

def codes_to_labels(codes: List[str]) -> List[str]:
    """Return a list of labels for each code: 'C', 'R', 'C,R', or ''."""
    coll = get_collection()
    results = []
    for c in codes:
        c = _sanitize_code(c)
        doc = coll.find_one({"$or": [{"code": c}, {"_id": c}]})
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
    while True:
        raw_input = input("\nEnter ICD code(s) (comma separated, or press Enter to quit): ").strip()
        if not raw_input:
            print("Exiting...")
            break

        # support multiple codes separated by comma
        codes = [c.strip() for c in raw_input.split(",") if c.strip()]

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
