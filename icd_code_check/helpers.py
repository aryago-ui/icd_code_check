"""Shared helper utilities for interpreting ICD mapping values."""

import math
from typing import Any, Dict


def value_is_present(v: Any) -> bool:
    """Interpret whether a value means 'present' (CMS/RxHCC applies).

    Handles None, NaN, BSON numeric dicts, booleans, and common
    truthy/falsy string representations.
    """
    if v is None:
        return False

    # handle dict from BSON export like {"$numberDouble": "NaN"}
    if isinstance(v, dict):
        for k in v.values():
            return value_is_present(k)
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


def doc_has_mapping_type(doc: Dict, type_prefix: str) -> bool:
    """Check if icd10_mappings contains any key starting with *type_prefix*
    whose value is considered present/truthy.

    Args:
        doc: The MongoDB document (or None).
        type_prefix: Prefix to match against mapping keys (e.g. "cms_hcc", "rxhcc").

    Returns:
        True if at least one matching key has a truthy value.
    """
    if not doc:
        return False

    mappings = doc.get("icd10_mappings", {}) or {}
    prefix_lower = type_prefix.lower()
    return any(
        value_is_present(v)
        for k, v in mappings.items()
        if k.lower().startswith(prefix_lower)
    )
