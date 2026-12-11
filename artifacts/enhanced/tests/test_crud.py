"""
Unit tests for the enhanced AnimalShelter module.

They use an in-memory fake collection, so they run without a MongoDB server:
    python -m unittest discover -s tests -v
"""

import os
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from CRUD_Python_Module import (AnimalShelter, ValidationError, DatabaseConnectionError,  # noqa: E402
                                validate_filter, validate_update, validate_document)
from rescue_queries import rescue_filter  # noqa: E402


class FakeCursor(list):
    def sort(self, spec):
        self.sort_spec = spec
        return self

    def skip(self, n):
        self.skipped = n
        return FakeCursor(self[n:])

    def limit(self, n):
        return FakeCursor(self[:n])


def make_shelter(docs=None):
    collection = mock.MagicMock()
    collection.find.return_value = FakeCursor(docs or [])
    collection.insert_one.return_value = SimpleNamespace(inserted_id="new-id")
    collection.update_one.return_value = SimpleNamespace(modified_count=1)
    collection.update_many.return_value = SimpleNamespace(modified_count=3)
    collection.delete_one.return_value = SimpleNamespace(deleted_count=1)
    collection.delete_many.return_value = SimpleNamespace(deleted_count=2)
    collection.count_documents.return_value = 42
    collection.aggregate.return_value = iter([{"value": "Labrador Retriever Mix", "count": 5}])
    collection.create_index.side_effect = lambda keys, name: name
    client = mock.MagicMock()
    client.__getitem__.return_value.__getitem__.return_value = collection
    return AnimalShelter(client=client), collection


VALID_DOG = {"animal_id": "A123456", "animal_type": "Dog", "breed": "Newfoundland",
             "name": "Bear", "age_upon_outcome_in_weeks": 52.0, "location_lat": 30.5}


class TestCreate(unittest.TestCase):
    def test_valid_document_is_inserted(self):
        shelter, col = make_shelter()
        self.assertEqual(shelter.create(VALID_DOG), "new-id")
        col.insert_one.assert_called_once()

    def test_missing_required_field(self):
        shelter, col = make_shelter()
        with self.assertRaises(ValidationError):
            shelter.create({"animal_id": "A1", "animal_type": "Dog"})
        col.insert_one.assert_not_called()

    def test_unknown_field_rejected(self):
        with self.assertRaises(ValidationError):
            validate_document({**VALID_DOG, "is_admin": True})

    def test_operator_key_rejected(self):
        with self.assertRaises(ValidationError):
            validate_document({**VALID_DOG, "$where": "sleep(1000)"})

    def test_dotted_key_rejected(self):
        with self.assertRaises(ValidationError):
            validate_document({**VALID_DOG, "breed.name": "x"})

    def test_wrong_type_rejected(self):
        with self.assertRaises(ValidationError):
            validate_document({**VALID_DOG, "age_upon_outcome_in_weeks": "fifty"})

    def test_bool_is_not_a_number(self):
        with self.assertRaises(ValidationError):
            validate_document({**VALID_DOG, "location_lat": True})

    def test_client_cannot_set_id(self):
        with self.assertRaises(ValidationError):
            validate_document({**VALID_DOG, "_id": "forged"})


class TestRead(unittest.TestCase):
    def test_injection_operators_blocked(self):
        for bad in ({"$where": "this.breed == 'x'"},
                    {"name": {"$regex": "(a+)+$"}},
                    {"name": {"$function": {}}},
                    {"$expr": {"$eq": [1, 1]}},
                    {"name": {"$ne": {"$gt": ""}}}):
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                validate_filter(bad)

    def test_rescue_filters_are_valid(self):
        for rt in ("water", "mountain", "disaster", "reset"):
            validate_filter(rescue_filter(rt))

    def test_disaster_includes_truncated_doberman(self):
        self.assertIn("Doberman Pinsch", rescue_filter("disaster")["breed"]["$in"])

    def test_original_positional_constructor_still_works(self):
        # AnimalShelter(username, password) as used by the CS 340 notebook
        client = mock.MagicMock()
        AnimalShelter("aacuser", "pw", client=client)

    def test_unknown_rescue_type_rejected(self):
        with self.assertRaises(KeyError):
            rescue_filter("'; db.dropDatabase()")

    def test_pagination(self):
        shelter, col = make_shelter([{"n": i} for i in range(25)])
        page = shelter.read({}, page=3, page_size=10)
        self.assertEqual(page, [{"n": i} for i in range(20, 25)])

    def test_projection_hides_id(self):
        shelter, col = make_shelter()
        shelter.read({}, projection=["breed"])
        col.find.assert_called_with({}, {"breed": 1, "_id": 0})

    def test_page_size_capped(self):
        shelter, _ = make_shelter()
        with self.assertRaises(ValidationError):
            shelter.read({}, page_size=1_000_000)

    def test_bad_sort_rejected(self):
        shelter, _ = make_shelter()
        with self.assertRaises(ValidationError):
            shelter.read({}, sort=[("breed", 5)])

    def test_count(self):
        shelter, _ = make_shelter()
        self.assertEqual(shelter.count({"breed": "Newfoundland"}), 42)


class TestUpdateDelete(unittest.TestCase):
    def test_update_one(self):
        shelter, col = make_shelter()
        self.assertEqual(shelter.update({"animal_id": "A1"}, {"$set": {"name": "Max"}}), 1)
        col.update_one.assert_called_once()

    def test_update_many(self):
        shelter, _ = make_shelter()
        self.assertEqual(shelter.update({"breed": "Newfoundland"},
                                        {"$set": {"outcome_type": "Adoption"}}, many=True), 3)

    def test_update_empty_filter_refused(self):
        shelter, col = make_shelter()
        with self.assertRaises(ValidationError):
            shelter.update({}, {"$set": {"name": "x"}}, many=True)
        col.update_many.assert_not_called()

    def test_replacement_update_refused(self):
        with self.assertRaises(ValidationError):
            validate_update({"name": "replace whole document"})

    def test_rename_operator_refused(self):
        with self.assertRaises(ValidationError):
            validate_update({"$rename": {"name": "nickname"}})

    def test_inc_only_on_numbers(self):
        with self.assertRaises(ValidationError):
            validate_update({"$inc": {"name": 1}})

    def test_delete_empty_filter_refused(self):
        shelter, col = make_shelter()
        with self.assertRaises(ValidationError):
            shelter.delete({}, many=True)
        col.delete_many.assert_not_called()

    def test_delete(self):
        shelter, _ = make_shelter()
        self.assertEqual(shelter.delete({"animal_id": "A1"}), 1)
        self.assertEqual(shelter.delete({"breed": "Newfoundland"}, many=True), 2)


class TestIndexesAndAggregation(unittest.TestCase):
    def test_ensure_indexes(self):
        shelter, _ = make_shelter()
        self.assertIn("rescue_filter_idx", shelter.ensure_indexes())

    def test_count_by_field_pipeline(self):
        shelter, col = make_shelter()
        result = shelter.count_by_field("breed", rescue_filter("water"), top_n=5)
        self.assertEqual(result[0]["count"], 5)
        pipeline = col.aggregate.call_args[0][0]
        self.assertEqual(pipeline[1]["$group"]["_id"], "$breed")
        self.assertEqual(pipeline[3]["$limit"], 5)

    def test_count_by_unknown_field_rejected(self):
        shelter, _ = make_shelter()
        with self.assertRaises(ValidationError):
            shelter.count_by_field("$where")


class TestConnection(unittest.TestCase):
    def test_missing_credentials(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(DatabaseConnectionError):
                AnimalShelter()


if __name__ == "__main__":
    unittest.main()
