import unittest

from grazioso.animal_shelter import AnimalShelter, ShelterError

from tests.fakes import FakeClient, FakeCollection, sample_animals


def make_shelter(fail=False, documents=None):
    collection = FakeCollection(sample_animals() if documents is None else documents, fail=fail)
    client = FakeClient(collection)
    return AnimalShelter(client=client), collection, client


class CreateTests(unittest.TestCase):
    def test_create_inserts_and_returns_true(self):
        shelter, collection, _ = make_shelter(documents=[])
        self.assertTrue(shelter.create({"name": "Buddy"}))
        self.assertEqual(len(collection.documents), 1)

    def test_create_rejects_invalid_input(self):
        shelter, collection, _ = make_shelter(documents=[])
        for bad in (None, {}, "text", ["a"]):
            with self.subTest(data=bad):
                with self.assertRaises(ValueError):
                    shelter.create(bad)
        self.assertEqual(collection.documents, [])

    def test_create_database_failure_raises_shelter_error(self):
        shelter, _, _ = make_shelter(fail=True)
        with self.assertRaises(ShelterError):
            shelter.create({"name": "Buddy"})


class ReadTests(unittest.TestCase):
    def test_read_returns_matches(self):
        shelter, _, _ = make_shelter()
        found = shelter.read({"animal_type": "Cat"})
        self.assertEqual([d["name"] for d in found], ["Mittens"])

    def test_no_match_is_an_empty_list_not_an_error(self):
        shelter, _, _ = make_shelter()
        self.assertEqual(shelter.read({"animal_type": "Bird"}), [])

    def test_empty_filter_returns_everything(self):
        shelter, _, _ = make_shelter()
        self.assertEqual(len(shelter.read({})), 5)

    def test_database_failure_is_distinguishable_from_no_match(self):
        shelter, _, _ = make_shelter(fail=True)
        with self.assertRaises(ShelterError):
            shelter.read({"animal_type": "Cat"})

    def test_read_rejects_non_dictionary(self):
        shelter, _, _ = make_shelter()
        with self.assertRaises(ValueError):
            shelter.read("animal_type=Cat")


class UpdateTests(unittest.TestCase):
    def test_update_changes_only_matching_documents(self):
        shelter, collection, _ = make_shelter()
        changed = shelter.update({"animal_type": "Cat"}, {"name": "Whiskers"})
        self.assertEqual(changed, 1)
        names = {d["name"] for d in collection.documents}
        self.assertIn("Whiskers", names)
        self.assertIn("Rex", names)

    def test_update_refuses_empty_filter_and_changes_nothing(self):
        shelter, collection, _ = make_shelter()
        before = [dict(d) for d in collection.documents]
        with self.assertRaises(ValueError):
            shelter.update({}, {"name": "Everyone"})
        self.assertEqual(collection.documents, before)

    def test_update_rejects_empty_new_values(self):
        shelter, _, _ = make_shelter()
        with self.assertRaises(ValueError):
            shelter.update({"animal_type": "Cat"}, {})

    def test_update_database_failure_raises_shelter_error(self):
        shelter, _, _ = make_shelter(fail=True)
        with self.assertRaises(ShelterError):
            shelter.update({"animal_type": "Cat"}, {"name": "X"})


class DeleteTests(unittest.TestCase):
    def test_delete_removes_matches_and_returns_count(self):
        shelter, collection, _ = make_shelter()
        self.assertEqual(shelter.delete({"animal_type": "Dog"}), 4)
        self.assertEqual(len(collection.documents), 1)

    def test_delete_refuses_empty_filter(self):
        shelter, collection, _ = make_shelter()
        with self.assertRaises(ValueError):
            shelter.delete({})
        self.assertEqual(len(collection.documents), 5)

    def test_delete_database_failure_raises_shelter_error(self):
        shelter, _, _ = make_shelter(fail=True)
        with self.assertRaises(ShelterError):
            shelter.delete({"animal_type": "Cat"})


class LifecycleTests(unittest.TestCase):
    def test_requires_settings_or_client(self):
        with self.assertRaises(ValueError):
            AnimalShelter()

    def test_context_manager_closes_the_client(self):
        collection = FakeCollection([])
        client = FakeClient(collection)
        with AnimalShelter(client=client):
            self.assertFalse(client.closed)
        self.assertTrue(client.closed)


if __name__ == "__main__":
    unittest.main()
