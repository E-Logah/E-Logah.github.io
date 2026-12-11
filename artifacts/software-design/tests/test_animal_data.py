import unittest

import pandas as pd

from grazioso.animal_data import breed_counts, query_animals, table_columns, to_dataframe
from grazioso.animal_shelter import AnimalShelter, ShelterError

from tests.fakes import FakeClient, FakeCollection, sample_animals


class DataFrameTests(unittest.TestCase):
    def test_to_dataframe_drops_object_id(self):
        frame = to_dataframe([{"_id": 1, "name": "Daisy"}])
        self.assertEqual(list(frame.columns), ["name"])

    def test_to_dataframe_handles_no_records(self):
        self.assertTrue(to_dataframe([]).empty)

    def test_table_columns_match_dataframe(self):
        columns = table_columns(pd.DataFrame({"name": ["a"], "breed": ["b"]}))
        self.assertEqual([c["id"] for c in columns], ["name", "breed"])

    def test_query_animals_uses_the_rescue_rules(self):
        shelter = AnimalShelter(client=FakeClient(FakeCollection(sample_animals())))
        frame = query_animals(shelter, "water")
        self.assertEqual(list(frame["name"]), ["Daisy"])
        self.assertNotIn("_id", frame.columns)

    def test_query_animals_propagates_database_failure(self):
        shelter = AnimalShelter(client=FakeClient(FakeCollection([], fail=True)))
        with self.assertRaises(ShelterError):
            query_animals(shelter, "reset")


class BreedCountTests(unittest.TestCase):
    def test_counts_each_breed(self):
        frame = pd.DataFrame({"breed": ["A", "A", "B"]})
        counts = breed_counts(frame)
        self.assertEqual(counts["A"], 2)
        self.assertEqual(counts["B"], 1)

    def test_small_breeds_are_grouped_into_other(self):
        frame = pd.DataFrame({"breed": [f"Breed{i}" for i in range(15)]})
        counts = breed_counts(frame, top_n=10)
        self.assertEqual(len(counts), 11)
        self.assertEqual(counts["Other"], 5)

    def test_empty_or_missing_breed_gives_empty_result(self):
        self.assertTrue(breed_counts(pd.DataFrame()).empty)
        self.assertTrue(breed_counts(pd.DataFrame({"name": ["x"]})).empty)


if __name__ == "__main__":
    unittest.main()
