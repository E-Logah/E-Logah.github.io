"""Turns database results into the tables and counts the dashboard displays.

Kept separate from the dashboard layout so this logic can be unit tested
without starting a web server.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List

import pandas as pd

from .animal_shelter import AnimalShelter
from .rescue_rules import get_query


def to_dataframe(records: Iterable[Dict[str, Any]]) -> pd.DataFrame:
    """Convert MongoDB documents to a DataFrame the data table can display.

    MongoDB's _id is an ObjectId that the table cannot serialize, so it is dropped.
    """
    frame = pd.DataFrame.from_records(list(records))
    if "_id" in frame.columns:
        frame = frame.drop(columns=["_id"])
    return frame


def query_animals(shelter: AnimalShelter, rescue_type: str) -> pd.DataFrame:
    """Read the animals for rescue_type and return them as a DataFrame.

    Raises ValueError for an unknown rescue type and ShelterError when the
    database cannot be read.
    """
    return to_dataframe(shelter.read(get_query(rescue_type)))


def breed_counts(frame: pd.DataFrame, top_n: int = 10) -> pd.Series:
    """Count animals per breed, grouping the smallest breeds into 'Other'.

    Keeps the pie chart readable when many breeds are present.
    """
    if frame.empty or "breed" not in frame.columns:
        return pd.Series(dtype="int64")

    counts = frame["breed"].value_counts()
    if len(counts) > top_n:
        other = counts.iloc[top_n:].sum()
        counts = pd.concat([counts.iloc[:top_n], pd.Series({"Other": other})])
    return counts


def table_columns(frame: pd.DataFrame) -> List[Dict[str, Any]]:
    """Describe the data table's columns from the DataFrame's column names."""
    return [
        {"name": name, "id": name, "deletable": False, "selectable": True}
        for name in frame.columns
    ]
