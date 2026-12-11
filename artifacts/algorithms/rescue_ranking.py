"""
rescue_ranking.py
Algorithms and data structures for the Grazioso Salvare dashboard.

CS 499 Milestone Three enhancement (Category Two: Algorithms and Data Structures).
Author: Ernest Kofi Logah

What this module adds to the original CS 340 artifact:
  * RescueProfile: an immutable description of each rescue type. Preferred breeds
    are stored in a frozenset, so a breed check is an O(1) hash lookup instead of
    an O(n) list scan.
  * suitability_score(): a weighted scoring algorithm that rates how well a dog
    fits a rescue type (breed, sex and age closeness to the ideal training age).
  * top_candidates(): returns the k best-scoring dogs with a heap
    (heapq.nlargest), which runs in O(n log k) instead of sorting all n records
    in O(n log n).
  * haversine_km() and nearest_animals(): great-circle distance and a heap-based
    k-nearest search, so the map can show the closest candidates to a location.
  * breed_counts(): a single-pass Counter that groups small breeds into "Other"
    for the pie chart.
  * QueryCache: a small least-recently-used (LRU) cache with a time limit, built
    on OrderedDict, so repeated filter clicks do not hit MongoDB every time.

Every function validates its input and skips malformed records instead of
crashing, which closes the gaps that let bad data break the original dashboard.
"""
from collections import Counter, OrderedDict
from dataclasses import dataclass
import heapq
import math
import time

EARTH_RADIUS_KM = 6371.0


@dataclass(frozen=True)
class RescueProfile:
    """Training requirements for one rescue type (from the Dashboard Specifications Document)."""
    name: str
    breeds: frozenset
    sex: str
    min_age_weeks: float
    max_age_weeks: float

    @property
    def ideal_age_weeks(self):
        """The middle of the training-age window is treated as the ideal age."""
        return (self.min_age_weeks + self.max_age_weeks) / 2

    def to_mongo_query(self):
        """Build the MongoDB query used by the CRUD read() method."""
        return {
            'animal_type': 'Dog',
            'breed': {'$in': sorted(self.breeds)},
            'sex_upon_outcome': self.sex,
            'age_upon_outcome_in_weeks': {'$gte': self.min_age_weeks,
                                          '$lte': self.max_age_weeks},
        }


# Dictionary dispatch: O(1) lookup from the dashboard's radio-button value to its profile.
RESCUE_PROFILES = {
    'water': RescueProfile(
        'Water Rescue',
        frozenset({'Labrador Retriever Mix', 'Chesapeake Bay Retriever', 'Newfoundland'}),
        'Intact Female', 26, 156),
    'mountain': RescueProfile(
        'Mountain or Wilderness Rescue',
        frozenset({'German Shepherd', 'Alaskan Malamute', 'Old English Sheepdog',
                   'Siberian Husky', 'Rottweiler'}),
        'Intact Male', 26, 156),
    'disaster': RescueProfile(
        'Disaster or Individual Tracking',
        # "Doberman Pinsch" is how the breed is stored (truncated) in the AAC data set
        frozenset({'Doberman Pinscher', 'Doberman Pinsch', 'German Shepherd',
                   'Golden Retriever', 'Bloodhound', 'Rottweiler'}),
        'Intact Male', 20, 300),
}

# Whitelist of accepted filter values; anything else is rejected before a query is built.
VALID_FILTERS = frozenset(RESCUE_PROFILES) | {'reset'}

# Score weights (they add up to 100)
BREED_WEIGHT = 40
SEX_WEIGHT = 20
AGE_WEIGHT = 40


def _number(value):
    """Return value as a float, or None when it is missing or not a valid number."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) else number


def suitability_score(animal, profile):
    """
    Rate from 0 to 100 how well one animal fits a rescue profile.

    Breed match is worth 40 points and sex match 20 points. Age is worth up to 40
    points: full points at the ideal training age, dropping linearly to 0 at the
    edges of the training window, and 0 outside it. Runs in O(1) per animal.
    """
    if not isinstance(animal, dict):
        return 0.0
    score = 0.0
    if animal.get('breed') in profile.breeds:          # O(1) frozenset lookup
        score += BREED_WEIGHT
    if animal.get('sex_upon_outcome') == profile.sex:
        score += SEX_WEIGHT

    age = _number(animal.get('age_upon_outcome_in_weeks'))
    if age is not None and profile.min_age_weeks <= age <= profile.max_age_weeks:
        half_window = (profile.max_age_weeks - profile.min_age_weeks) / 2
        distance = abs(age - profile.ideal_age_weeks)
        score += AGE_WEIGHT * (1 - distance / half_window) if half_window else AGE_WEIGHT
    return round(score, 2)


def top_candidates(animals, profile, k=10):
    """
    Return the k best-scoring animals for a rescue profile, highest score first.

    heapq.nlargest keeps a heap of size k, so this runs in O(n log k) time and
    O(k) extra space, which is faster than sorting the whole list when k << n.
    Ties are broken by the youngest age, then by name, so results are stable.
    """
    if k <= 0:
        return []
    scored = []
    for animal in animals or []:
        score = suitability_score(animal, profile)
        if score > 0:
            entry = dict(animal)
            entry['suitability_score'] = score
            scored.append(entry)

    def sort_key(entry):
        age = _number(entry.get('age_upon_outcome_in_weeks'))
        return (entry['suitability_score'], -(age if age is not None else math.inf),
                str(entry.get('name', '')))

    return heapq.nlargest(k, scored, key=sort_key)


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in kilometers between two latitude/longitude points."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (math.sin(d_phi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def _valid_coordinates(lat, lon):
    return (lat is not None and lon is not None
            and -90 <= lat <= 90 and -180 <= lon <= 180)


def nearest_animals(animals, lat, lon, k=5, exclude_id=None):
    """
    Return the k animals closest to (lat, lon), nearest first, each with a distance_km field.

    Records with missing or out-of-range coordinates are skipped. Uses a size-k heap,
    so it runs in O(n log k).
    """
    lat, lon = _number(lat), _number(lon)
    if k <= 0 or not _valid_coordinates(lat, lon):
        return []
    located = []
    for animal in animals or []:
        if not isinstance(animal, dict) or (exclude_id and animal.get('animal_id') == exclude_id):
            continue
        a_lat = _number(animal.get('location_lat'))
        a_lon = _number(animal.get('location_long'))
        if not _valid_coordinates(a_lat, a_lon):
            continue
        entry = dict(animal)
        entry['distance_km'] = round(haversine_km(lat, lon, a_lat, a_lon), 2)
        located.append(entry)
    return heapq.nsmallest(k, located, key=lambda e: e['distance_km'])


def breed_counts(animals, top_n=10):
    """
    Count breeds in one pass (O(n)) and group everything past the top_n breeds into "Other".

    Returns a list of (breed, count) pairs, largest first, ready for the pie chart.
    """
    counts = Counter(a.get('breed') or 'Unknown' for a in animals or [] if isinstance(a, dict))
    top = counts.most_common(top_n)
    other = sum(counts.values()) - sum(count for _, count in top)
    if other > 0:
        top.append(('Other', other))
    return top


class QueryCache:
    """
    Least-recently-used cache with a time limit for query results.

    OrderedDict gives O(1) get, put and eviction. Entries expire after ttl_seconds
    so the dashboard still picks up new data from MongoDB.
    """

    def __init__(self, max_size=8, ttl_seconds=300, clock=time.monotonic):
        if max_size <= 0:
            raise ValueError("max_size must be positive")
        self.max_size = max_size
        self.ttl = ttl_seconds
        self._clock = clock
        self._data = OrderedDict()

    def get(self, key):
        """Return the cached value, or None if it is missing or expired."""
        item = self._data.get(key)
        if item is None:
            return None
        stored_at, value = item
        if self._clock() - stored_at > self.ttl:
            del self._data[key]
            return None
        self._data.move_to_end(key)          # mark as most recently used
        return value

    def put(self, key, value):
        """Store a value, evicting the least recently used entry when full."""
        self._data[key] = (self._clock(), value)
        self._data.move_to_end(key)
        if len(self._data) > self.max_size:
            self._data.popitem(last=False)

    def clear(self):
        self._data.clear()

    def __len__(self):
        return len(self._data)
