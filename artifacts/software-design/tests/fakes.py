"""A tiny in-memory stand-in for a MongoDB client, used only by the tests.

It supports the query features the dashboard uses: exact matches, $in, $gte
and $lte. It lets the tests run quickly without a database server.
"""

from __future__ import annotations

import copy
from types import SimpleNamespace

from pymongo.errors import PyMongoError


def _matches(document, query):
    for field, condition in query.items():
        value = document.get(field)
        if isinstance(condition, dict):
            for operator, operand in condition.items():
                if operator == "$in":
                    if value not in operand:
                        return False
                elif operator == "$gte":
                    if value is None or value < operand:
                        return False
                elif operator == "$lte":
                    if value is None or value > operand:
                        return False
                else:
                    raise NotImplementedError(operator)
        elif value != condition:
            return False
    return True


class FakeCollection:
    """Mimics the parts of a pymongo Collection that AnimalShelter uses."""

    def __init__(self, documents=None, fail=False):
        self.documents = [copy.deepcopy(d) for d in (documents or [])]
        self.fail = fail

    def _check(self):
        if self.fail:
            raise PyMongoError("simulated database failure")

    def find(self, query):
        self._check()
        return [copy.deepcopy(d) for d in self.documents if _matches(d, query)]

    def insert_one(self, data):
        self._check()
        self.documents.append(copy.deepcopy(data))
        return SimpleNamespace(acknowledged=True)

    def update_many(self, query, update):
        self._check()
        changed = 0
        for document in self.documents:
            if _matches(document, query):
                document.update(update["$set"])
                changed += 1
        return SimpleNamespace(modified_count=changed)

    def delete_many(self, query):
        self._check()
        kept = [d for d in self.documents if not _matches(d, query)]
        removed = len(self.documents) - len(kept)
        self.documents = kept
        return SimpleNamespace(deleted_count=removed)


class _FakeDatabase:
    def __init__(self, collection):
        self._collection = collection

    def __getitem__(self, _collection_name):
        return self._collection


class FakeClient:
    """Mimics a MongoClient: client[database][collection] returns the collection."""

    def __init__(self, collection):
        self.collection = collection
        self.closed = False

    def __getitem__(self, _database_name):
        return _FakeDatabase(self.collection)

    def close(self):
        self.closed = True


def sample_animals():
    """A few animals that exercise the rescue-type filters."""
    return [
        {"_id": 1, "animal_type": "Dog", "breed": "Labrador Retriever Mix",
         "sex_upon_outcome": "Intact Female", "age_upon_outcome_in_weeks": 52, "name": "Daisy"},
        {"_id": 2, "animal_type": "Dog", "breed": "Labrador Retriever Mix",
         "sex_upon_outcome": "Intact Female", "age_upon_outcome_in_weeks": 10, "name": "Pup"},
        {"_id": 3, "animal_type": "Dog", "breed": "German Shepherd",
         "sex_upon_outcome": "Intact Male", "age_upon_outcome_in_weeks": 100, "name": "Rex"},
        {"_id": 4, "animal_type": "Dog", "breed": "Bloodhound",
         "sex_upon_outcome": "Intact Male", "age_upon_outcome_in_weeks": 250, "name": "Scout"},
        {"_id": 5, "animal_type": "Cat", "breed": "Domestic Shorthair",
         "sex_upon_outcome": "Spayed Female", "age_upon_outcome_in_weeks": 60, "name": "Mittens"},
    ]
