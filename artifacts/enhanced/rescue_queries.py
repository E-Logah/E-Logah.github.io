"""
rescue_queries.py - Rescue-type filters for the Grazioso Salvare dashboard.

CS 499 Enhancement Three: Databases - Ernest Kofi Logah

In the CS 340 notebook, RESCUE_QUERIES lived inside the dashboard notebook and
any unknown value silently fell back to {} (every document). The filters now
live in their own module so they can be unit-tested, unknown values raise an
error instead of returning the whole collection, and every filter is shaped
to use the compound index `rescue_filter_idx` (equality fields first, then
the age range).
"""

from typing import Any, Dict

RESCUE_TYPES: Dict[str, Dict[str, Any]] = {
    "water": {
        "label": "Water Rescue",
        "breeds": ["Labrador Retriever Mix", "Chesapeake Bay Retriever", "Newfoundland"],
        "sex": "Intact Female",
        "min_weeks": 26,
        "max_weeks": 156,
    },
    "mountain": {
        "label": "Mountain or Wilderness Rescue",
        "breeds": ["German Shepherd", "Alaskan Malamute", "Old English Sheepdog",
                   "Siberian Husky", "Rottweiler"],
        "sex": "Intact Male",
        "min_weeks": 26,
        "max_weeks": 156,
    },
    "disaster": {
        "label": "Disaster or Individual Tracking",
        # "Doberman Pinsch" is how the breed is stored (truncated) in the AAC data set
        "breeds": ["Doberman Pinscher", "Doberman Pinsch", "German Shepherd",
                   "Golden Retriever", "Bloodhound", "Rottweiler"],
        "sex": "Intact Male",
        "min_weeks": 20,
        "max_weeks": 300,
    },
}


def rescue_filter(rescue_type: str) -> Dict[str, Any]:
    """Return the MongoDB filter for a rescue type, or {} for 'reset'.

    Unknown values raise KeyError, so a tampered radio-button value sent from
    the browser cannot be turned into an arbitrary or unfiltered query.
    """
    if rescue_type == "reset":
        return {}
    spec = RESCUE_TYPES[rescue_type]
    return {
        "animal_type": "Dog",
        "sex_upon_outcome": spec["sex"],
        "breed": {"$in": spec["breeds"]},
        "age_upon_outcome_in_weeks": {"$gte": spec["min_weeks"], "$lte": spec["max_weeks"]},
    }
