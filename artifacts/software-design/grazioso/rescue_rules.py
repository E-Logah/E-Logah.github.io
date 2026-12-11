"""Business rules: which animals suit each type of rescue training.

These filters come from the Rescue Type and Preferred Dog Breeds table in the
Grazioso Salvare Dashboard Specifications Document. Ages are in weeks (field
age_upon_outcome_in_weeks). The module has no database or user-interface code,
so the rules can be reviewed and tested by themselves.
"""

from __future__ import annotations

import copy
from typing import Any, Dict, Tuple

Query = Dict[str, Any]

RESCUE_QUERIES: Dict[str, Query] = {
    "water": {
        "animal_type": "Dog",
        "breed": {"$in": ["Labrador Retriever Mix", "Chesapeake Bay Retriever", "Newfoundland"]},
        "sex_upon_outcome": "Intact Female",
        "age_upon_outcome_in_weeks": {"$gte": 26, "$lte": 156},
    },
    "mountain": {
        "animal_type": "Dog",
        "breed": {
            "$in": [
                "German Shepherd",
                "Alaskan Malamute",
                "Old English Sheepdog",
                "Siberian Husky",
                "Rottweiler",
            ]
        },
        "sex_upon_outcome": "Intact Male",
        "age_upon_outcome_in_weeks": {"$gte": 26, "$lte": 156},
    },
    "disaster": {
        "animal_type": "Dog",
        # "Doberman Pinsch" is how the breed is stored (truncated) in the AAC data set.
        "breed": {
            "$in": [
                "Doberman Pinscher",
                "Doberman Pinsch",
                "German Shepherd",
                "Golden Retriever",
                "Bloodhound",
                "Rottweiler",
            ]
        },
        "sex_upon_outcome": "Intact Male",
        "age_upon_outcome_in_weeks": {"$gte": 20, "$lte": 300},
    },
    "reset": {},  # an empty filter means every animal (the unfiltered view)
}

RESCUE_TYPES: Tuple[str, ...] = tuple(RESCUE_QUERIES)


def get_query(rescue_type: str) -> Query:
    """Return a copy of the filter for rescue_type.

    A copy is returned so callers cannot change the shared rules by accident.
    An unknown type raises ValueError instead of silently returning every
    animal, which is what the original code's dictionary fallback did.
    """
    try:
        return copy.deepcopy(RESCUE_QUERIES[rescue_type])
    except KeyError:
        raise ValueError(
            f"Unknown rescue type {rescue_type!r}; expected one of {', '.join(RESCUE_TYPES)}"
        ) from None
