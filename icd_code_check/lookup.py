"""Public lookup API for ICD code classification.

All functions delegate to shared utilities in db.py and helpers.py,
eliminating the previously duplicated connection, query, and type-check logic.
"""

from typing import List

from icd_code_check.db import find_code_document
from icd_code_check.helpers import doc_has_mapping_type

# Mapping type prefixes used in icd10_mappings keys
_CMS_PREFIX = "cms_hcc"
_RXHCC_PREFIX = "rxhcc"


def _check_code_type(code: str, type_prefix: str) -> bool:
    """Shared implementation for single-code type checks."""
    doc = find_code_document(code)
    return doc_has_mapping_type(doc, type_prefix)


def is_CMS_ICD(code: str) -> bool:
    """Return True if the ICD code maps to any CMS-HCC category."""
    return _check_code_type(code, _CMS_PREFIX)


def is_RxHCC_ICD(code: str) -> bool:
    """Return True if the ICD code maps to any RxHCC category."""
    return _check_code_type(code, _RXHCC_PREFIX)


def codes_to_labels(codes: List[str]) -> List[str]:
    """Return a list of labels for each code: 'C', 'R', 'C,R', or ''.

    Uses the shared document lookup and type-check helpers to avoid
    duplicating query/type logic that was previously inlined.
    """
    results: List[str] = []
    for code in codes:
        doc = find_code_document(code)
        cms = doc_has_mapping_type(doc, _CMS_PREFIX)
        rx = doc_has_mapping_type(doc, _RXHCC_PREFIX)
        if cms and rx:
            results.append("C,R")
        elif cms:
            results.append("C")
        elif rx:
            results.append("R")
        else:
            results.append("")
    return results
