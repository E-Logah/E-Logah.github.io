"""
Unit tests for rescue_ranking.py (CS 499 Milestone Three).
Run with:  python -m unittest test_rescue_ranking.py
These tests use sample records, so they run without a MongoDB connection.
"""
import unittest

from rescue_ranking import (RESCUE_PROFILES, VALID_FILTERS, QueryCache, breed_counts,
                            haversine_km, nearest_animals, suitability_score,
                            top_candidates)

WATER = RESCUE_PROFILES['water']


def dog(name, breed='Newfoundland', sex='Intact Female', age=91.0,
        lat=30.27, lon=-97.74, animal_id=None):
    return {'animal_id': animal_id or name, 'name': name, 'breed': breed,
            'sex_upon_outcome': sex, 'age_upon_outcome_in_weeks': age,
            'location_lat': lat, 'location_long': lon}


class SuitabilityScoreTests(unittest.TestCase):
    def test_perfect_match_scores_100(self):
        # 91 weeks is the middle of the 26-156 week water rescue window
        self.assertEqual(suitability_score(dog('Max'), WATER), 100.0)

    def test_age_score_drops_toward_window_edge(self):
        middle = suitability_score(dog('A', age=91), WATER)
        edge = suitability_score(dog('B', age=150), WATER)
        self.assertGreater(middle, edge)

    def test_outside_age_window_gets_no_age_points(self):
        self.assertEqual(suitability_score(dog('Old', age=400), WATER), 60.0)

    def test_bad_records_do_not_crash(self):
        self.assertEqual(suitability_score(None, WATER), 0.0)
        self.assertEqual(suitability_score({'age_upon_outcome_in_weeks': 'abc'}, WATER), 0.0)


class TopCandidatesTests(unittest.TestCase):
    def test_returns_k_best_in_order(self):
        animals = [dog('Edge', age=150), dog('Best', age=91), dog('Wrong', breed='Poodle'),
                   dog('Good', age=80)]
        result = top_candidates(animals, WATER, k=2)
        self.assertEqual([a['name'] for a in result], ['Best', 'Good'])
        self.assertTrue(all('suitability_score' in a for a in result))

    def test_matches_full_sort(self):
        animals = [dog(f'Dog{i}', age=26 + i * 7) for i in range(20)]
        expected = sorted((suitability_score(a, WATER) for a in animals), reverse=True)[:5]
        result = [a['suitability_score'] for a in top_candidates(animals, WATER, k=5)]
        self.assertEqual(result, expected)

    def test_empty_and_zero_k(self):
        self.assertEqual(top_candidates([], WATER), [])
        self.assertEqual(top_candidates([dog('A')], WATER, k=0), [])


class DistanceTests(unittest.TestCase):
    def test_haversine_known_distance(self):
        # Austin, TX to Dallas, TX is about 293 km in a straight line
        self.assertAlmostEqual(haversine_km(30.2672, -97.7431, 32.7767, -96.7970), 293, delta=5)

    def test_nearest_order_and_skip_bad_coordinates(self):
        animals = [dog('Far', lat=30.50, lon=-97.70), dog('Near', lat=30.28, lon=-97.74),
                   dog('NoLocation', lat=None, lon=None), dog('BadLat', lat=999, lon=-97.7)]
        result = nearest_animals(animals, 30.27, -97.74, k=3)
        self.assertEqual([a['name'] for a in result], ['Near', 'Far'])

    def test_excludes_selected_animal(self):
        animals = [dog('Self', animal_id='A1'), dog('Other', lat=30.3, animal_id='A2')]
        result = nearest_animals(animals, 30.27, -97.74, k=5, exclude_id='A1')
        self.assertEqual([a['name'] for a in result], ['Other'])


class BreedCountTests(unittest.TestCase):
    def test_groups_small_breeds_into_other(self):
        animals = [dog('a', breed='X')] * 3 + [dog('b', breed='Y')] * 2 + [dog('c', breed='Z')]
        self.assertEqual(breed_counts(animals, top_n=2), [('X', 3), ('Y', 2), ('Other', 1)])


class QueryCacheTests(unittest.TestCase):
    def test_lru_eviction(self):
        cache = QueryCache(max_size=2)
        cache.put('water', 1)
        cache.put('mountain', 2)
        cache.get('water')            # water is now most recently used
        cache.put('disaster', 3)      # evicts mountain
        self.assertIsNone(cache.get('mountain'))
        self.assertEqual(cache.get('water'), 1)

    def test_expiry(self):
        now = [0.0]
        cache = QueryCache(ttl_seconds=10, clock=lambda: now[0])
        cache.put('water', 'data')
        now[0] = 11
        self.assertIsNone(cache.get('water'))


class WhitelistTests(unittest.TestCase):
    def test_only_known_filters_allowed(self):
        self.assertIn('water', VALID_FILTERS)
        self.assertNotIn('{"$where": "1"}', VALID_FILTERS)


if __name__ == '__main__':
    unittest.main()
