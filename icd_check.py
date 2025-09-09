from pymongo import MongoClient
from typing import List, Any, Dict
import math
import os

# ------------------------
# MongoDB connection
# ------------------------
def get_collection():
    mongo_uri = os.getenv("MONGO_URI", "mongodb://192.168.35.50:27017")
    db_name = os.getenv("DB_NAME", "code-ez-dev")
    coll_name = os.getenv("COLL_NAME", "icd_codes")
    client = MongoClient(mongo_uri)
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
# Public API
# ------------------------
def is_CMS_ICD(code: str) -> bool:
    coll = get_collection()
    doc = coll.find_one({"$or": [{"code": code}, {"_id": code}]})
    return _doc_has_type(doc, "cms_hcc")

def is_RxHCC_ICD(code: str) -> bool:
    coll = get_collection()
    doc = coll.find_one({"$or": [{"code": code}, {"_id": code}]})
    return _doc_has_type(doc, "rxhcc")

def codes_to_labels(codes: List[str]) -> List[str]:
    """Return a list of labels for each code: 'C', 'R', 'C,R', or ''."""
    coll = get_collection()
    results = []
    for c in codes:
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
