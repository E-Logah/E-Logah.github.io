import unittest

from grazioso.animal_shelter import AnimalShelter
from grazioso.rescue_rules import RESCUE_QUERIES, RESCUE_TYPES, get_query

from tests.fakes import FakeClient, FakeCollection, sample_animals


def names_for(rescue_type):
    shelter = AnimalShelter(client=FakeClient(FakeCollection(sample_animals())))
    return sorted(d["name"] for d in shelter.read(get_query(rescue_type)))


class RescueRulesTests(unittest.TestCase):
    def test_all_four_rescue_types_exist(self):
        self.assertEqual(set(RESCUE_TYPES), {"water", "mountain", "disaster", "reset"})

    def test_get_query_returns_a_copy(self):
        query = get_query("water")
        query["breed"]["$in"].append("Poodle")
        self.assertNotIn("Poodle", RESCUE_QUERIES["water"]["breed"]["$in"])

    def test_unknown_type_raises_instead_of_returning_everything(self):
        with self.assertRaises(ValueError):
            get_query("flood")

    def test_water_rescue_selects_young_adult_intact_female_labs(self):
        # Daisy is 52 weeks; "Pup" is only 10 weeks, below the 26-week minimum.
        self.assertEqual(names_for("water"), ["Daisy"])

    def test_mountain_rescue_selects_intact_male_shepherd(self):
        self.assertEqual(names_for("mountain"), ["Rex"])

    def test_disaster_rescue_age_window_is_wider(self):
        # Scout is 250 weeks: inside disaster (20-300) but not mountain/water ranges.
        self.assertEqual(names_for("disaster"), ["Rex", "Scout"])

    def test_reset_returns_every_animal(self):
        self.assertEqual(len(names_for("reset")), 5)


if __name__ == "__main__":
    unittest.main()
