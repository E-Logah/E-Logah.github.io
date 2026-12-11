"""
CRUD_Python_Module.py - Enhanced CRUD module for the Austin Animal Center
("aac") MongoDB database used by the Grazioso Salvare dashboard.

CS 499 Enhancement Three: Databases
Author: Ernest Kofi Logah

Original artifact: CS 340 Client/Server Development, Project One
(original/CRUD_Python_Module.py). The public interface is kept compatible:
AnimalShelter(username, password) still works, and create/read/update/delete
keep the same names.

Enhancements over the CS 340 version
------------------------------------
1. Host, port, database, collection and credentials can come from
   environment variables (AAC_USER, AAC_PASS, ...), so the dashboard no
   longer needs a hard-coded password. The connection is verified with a
   ping and a timeout instead of failing later on the first query.
2. Every filter, document and update is validated before it reaches MongoDB:
     - only known field names are accepted (whitelist),
     - only approved query/update operators are accepted, so $where,
       $function, $expr and $regex cannot be passed in,
     - keys beginning with "$" or containing "." are rejected,
     - field values are type-checked against a schema.
   The original only checked that the input was a dict.
3. update() now refuses an empty filter (the original would run
   update_many({}) and change every document). delete() keeps the original
   empty-filter guard. Both default to a single document; many=True is an
   explicit opt-in instead of the original's always-update_many/delete_many.
4. read() supports projection, sorting and pagination (skip/limit) so the
   dashboard no longer pulls the entire collection into pandas.
5. ensure_indexes() creates a compound index that matches the rescue-type
   queries, turning full collection scans into index scans.
6. count_by_field() uses a server-side aggregation pipeline instead of
   counting breeds in pandas.
7. Errors are logged with the logging module and raised as specific
   exceptions instead of being printed and hidden behind False / [] / 0,
   which made "no results" and "database error" look the same.

Note: create() now returns the new document's _id (truthy) rather than True.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------
class AnimalShelterError(Exception):
    """Base class for errors raised by this module."""


class ValidationError(AnimalShelterError):
    """Raised when a document, filter, or update fails validation."""


class DatabaseConnectionError(AnimalShelterError):
    """Raised when the MongoDB server cannot be reached or authenticated."""


# ---------------------------------------------------------------------------
# Schema: the fields in the AAC outcomes data set and their allowed types.
# Anything not listed here is rejected.
# ---------------------------------------------------------------------------
NUMBER = (int, float)
TEXT = (str,)
DATE = (str, datetime)

FIELD_TYPES: Dict[str, Tuple[type, ...]] = {
    "_id": (object,),            # ObjectId; checked loosely, never user-supplied in creates
    "rec_num": NUMBER,
    "age_upon_outcome": TEXT,
    "animal_id": TEXT,
    "animal_type": TEXT,
    "breed": TEXT,
    "color": TEXT,
    "date_of_birth": DATE,
    "datetime": DATE,
    "monthyear": DATE,
    "name": TEXT,
    "outcome_subtype": TEXT,
    "outcome_type": TEXT,
    "sex_upon_outcome": TEXT,
    "location_lat": NUMBER,
    "location_long": NUMBER,
    "age_upon_outcome_in_weeks": NUMBER,
}

REQUIRED_ON_CREATE = ("animal_id", "animal_type", "breed")

# Operators allowed inside a read/update/delete filter.
QUERY_OPERATORS = {
    "$eq", "$ne", "$gt", "$gte", "$lt", "$lte", "$in", "$nin",
    "$and", "$or", "$exists",
}
# Operators allowed at the top level of an update document.
UPDATE_OPERATORS = {"$set", "$unset", "$inc"}

MAX_STRING_LENGTH = 256
MAX_PAGE_SIZE = 1000


# ---------------------------------------------------------------------------
# Validation helpers (pure functions, unit-tested without a database)
# ---------------------------------------------------------------------------
def _check_value_type(field: str, value: Any) -> None:
    allowed = FIELD_TYPES[field]
    if object in allowed or value is None:
        return
    # bool is a subclass of int; do not let True/False pass as a number.
    if isinstance(value, bool) or not isinstance(value, allowed):
        raise ValidationError(
            f"Field '{field}' expects {', '.join(t.__name__ for t in allowed)}, "
            f"got {type(value).__name__}"
        )
    if isinstance(value, str) and len(value) > MAX_STRING_LENGTH:
        raise ValidationError(f"Field '{field}' exceeds {MAX_STRING_LENGTH} characters")


def _check_field_name(field: Any) -> str:
    if not isinstance(field, str):
        raise ValidationError("Field names must be strings")
    if field.startswith("$") or "." in field or "\x00" in field:
        raise ValidationError(f"Illegal field name '{field}'")
    if field not in FIELD_TYPES:
        raise ValidationError(f"Unknown field '{field}'")
    return field


def validate_document(document: Any) -> Dict[str, Any]:
    """Validate a document for insertion. Returns a shallow copy."""
    if not isinstance(document, Mapping) or not document:
        raise ValidationError("Document must be a non-empty dictionary")
    clean: Dict[str, Any] = {}
    for field, value in document.items():
        _check_field_name(field)
        if field == "_id":
            raise ValidationError("'_id' is assigned by the database")
        if isinstance(value, Mapping):
            raise ValidationError(f"Nested objects are not allowed in '{field}'")
        _check_value_type(field, value)
        clean[field] = value
    missing = [f for f in REQUIRED_ON_CREATE if not clean.get(f)]
    if missing:
        raise ValidationError(f"Missing required field(s): {', '.join(missing)}")
    return clean


def _validate_condition(field: str, condition: Any) -> None:
    """Validate the right-hand side of {field: condition}."""
    if not isinstance(condition, Mapping):
        _check_value_type(field, condition)
        return
    if not condition:
        raise ValidationError(f"Empty condition for '{field}'")
    for op, operand in condition.items():
        if op not in QUERY_OPERATORS or op in ("$and", "$or"):
            raise ValidationError(f"Operator '{op}' is not allowed on '{field}'")
        if op in ("$in", "$nin"):
            if not isinstance(operand, (list, tuple)):
                raise ValidationError(f"'{op}' requires a list")
            for item in operand:
                _check_value_type(field, item)
        elif op == "$exists":
            if not isinstance(operand, bool):
                raise ValidationError("'$exists' requires true or false")
        else:
            if isinstance(operand, Mapping):
                raise ValidationError(f"Nested operator under '{op}' is not allowed")
            _check_value_type(field, operand)


def validate_filter(query: Any, allow_empty: bool = True, _depth: int = 0) -> Dict[str, Any]:
    """Validate a query filter. Rejects unknown fields and operators such as
    $where, $function, $expr and $regex that can run code or be abused for
    denial of service."""
    if query is None:
        query = {}
    if not isinstance(query, Mapping):
        raise ValidationError("Filter must be a dictionary")
    if _depth > 5:
        raise ValidationError("Filter is nested too deeply")
    if not query and not allow_empty:
        raise ValidationError("An empty filter is not allowed for this operation")
    for key, value in query.items():
        if key in ("$and", "$or"):
            if not isinstance(value, (list, tuple)) or not value:
                raise ValidationError(f"'{key}' requires a non-empty list")
            for sub in value:
                validate_filter(sub, allow_empty=False, _depth=_depth + 1)
        elif isinstance(key, str) and key.startswith("$"):
            raise ValidationError(f"Operator '{key}' is not allowed")
        else:
            _check_field_name(key)
            _validate_condition(key, value)
    return dict(query)


def validate_update(update: Any) -> Dict[str, Any]:
    """Validate an update document. Only $set, $unset and $inc are allowed,
    so a caller cannot replace a whole document or rename fields."""
    if not isinstance(update, Mapping) or not update:
        raise ValidationError("Update must be a non-empty dictionary")
    for op, changes in update.items():
        if op not in UPDATE_OPERATORS:
            raise ValidationError(f"Update operator '{op}' is not allowed")
        if not isinstance(changes, Mapping) or not changes:
            raise ValidationError(f"'{op}' requires a non-empty dictionary")
        for field, value in changes.items():
            _check_field_name(field)
            if field == "_id":
                raise ValidationError("'_id' cannot be changed")
            if op == "$inc":
                if isinstance(value, bool) or not isinstance(value, NUMBER):
                    raise ValidationError("'$inc' requires a number")
                if FIELD_TYPES[field] != NUMBER:
                    raise ValidationError(f"'$inc' cannot be used on '{field}'")
            elif op == "$set":
                if isinstance(value, Mapping):
                    raise ValidationError(f"Nested objects are not allowed in '{field}'")
                _check_value_type(field, value)
    return dict(update)


def validate_projection(projection: Optional[Iterable[str]]) -> Optional[Dict[str, int]]:
    if projection is None:
        return None
    fields = [_check_field_name(f) for f in projection]
    proj = {f: 1 for f in fields}
    if "_id" not in proj:
        proj["_id"] = 0
    return proj


def validate_sort(sort: Optional[Iterable[Tuple[str, int]]]) -> Optional[List[Tuple[str, int]]]:
    if not sort:
        return None
    clean = []
    for field, direction in sort:
        _check_field_name(field)
        if direction not in (1, -1):
            raise ValidationError("Sort direction must be 1 or -1")
        clean.append((field, direction))
    return clean


# ---------------------------------------------------------------------------
# Index definitions that match the dashboard's rescue-type queries
# ---------------------------------------------------------------------------
INDEXES = [
    # Equality fields first, range field (age) last: the ESR rule.
    ("rescue_filter_idx", [("animal_type", 1), ("sex_upon_outcome", 1),
                           ("breed", 1), ("age_upon_outcome_in_weeks", 1)]),
    ("animal_id_idx", [("animal_id", 1)]),
    ("breed_idx", [("breed", 1)]),
]


# ---------------------------------------------------------------------------
# The CRUD class
# ---------------------------------------------------------------------------
class AnimalShelter:
    """CRUD operations for the 'animals' collection in the 'aac' database."""

    def __init__(
        self,
        username: Optional[str] = None,
        password: Optional[str] = None,
        host: Optional[str] = None,
        port: Optional[int] = None,
        database: Optional[str] = None,
        collection: Optional[str] = None,
        *,
        client: Any = None,
        timeout_ms: int = 5000,
    ) -> None:
        """Connect to MongoDB.

        Settings fall back to environment variables so that no secret is
        stored in source code or committed to GitHub:
            AAC_USER, AAC_PASS, AAC_HOST, AAC_PORT, AAC_DB, AAC_COLLECTION

        `client` lets tests pass in a fake client without a live server.
        """
        db_name = database or os.getenv("AAC_DB", "aac")
        col_name = collection or os.getenv("AAC_COLLECTION", "animals")

        if client is None:
            username = username or os.getenv("AAC_USER")
            password = password or os.getenv("AAC_PASS")
            host = host or os.getenv("AAC_HOST", "localhost")
            port = int(port or os.getenv("AAC_PORT", "27017"))
            if not username or not password:
                raise DatabaseConnectionError(
                    "Database credentials are missing. Set AAC_USER and AAC_PASS."
                )
            try:
                from pymongo import MongoClient
                from pymongo.errors import PyMongoError
            except ImportError as exc:  # pragma: no cover
                raise DatabaseConnectionError("pymongo is not installed") from exc
            try:
                # Passing credentials as keyword arguments avoids building a
                # URI string, so special characters in the password are safe
                # and the password never appears in a logged URI.
                client = MongoClient(
                    host=host,
                    port=port,
                    username=username,
                    password=password,
                    authSource=os.getenv("AAC_AUTH_DB", "admin"),
                    serverSelectionTimeoutMS=timeout_ms,
                )
                client.admin.command("ping")
            except PyMongoError as exc:
                logger.error("Could not connect to MongoDB at %s:%s", host, port)
                raise DatabaseConnectionError("Could not connect to MongoDB") from exc
            logger.info("Connected to MongoDB at %s:%s as %s", host, port, username)

        self.client = client
        self.database = client[db_name]
        self.collection = self.database[col_name]

    # ----------------------------------------------------------------- C
    def create(self, data: Mapping[str, Any]) -> Any:
        """Insert one validated document. Returns the new document's _id."""
        document = validate_document(data)
        result = self.collection.insert_one(document)
        logger.info("Inserted animal_id=%s", document.get("animal_id"))
        return result.inserted_id

    # ----------------------------------------------------------------- R
    def read(
        self,
        query: Optional[Mapping[str, Any]] = None,
        *,
        projection: Optional[Iterable[str]] = None,
        sort: Optional[Iterable[Tuple[str, int]]] = None,
        page: int = 1,
        page_size: int = 100,
    ) -> List[Dict[str, Any]]:
        """Return a page of documents matching a validated filter."""
        flt = validate_filter(query)
        if not isinstance(page, int) or page < 1:
            raise ValidationError("page must be a positive integer")
        if not isinstance(page_size, int) or not 1 <= page_size <= MAX_PAGE_SIZE:
            raise ValidationError(f"page_size must be between 1 and {MAX_PAGE_SIZE}")

        cursor = self.collection.find(flt, validate_projection(projection))
        sort_spec = validate_sort(sort)
        if sort_spec:
            cursor = cursor.sort(sort_spec)
        cursor = cursor.skip((page - 1) * page_size).limit(page_size)
        return list(cursor)

    def count(self, query: Optional[Mapping[str, Any]] = None) -> int:
        """Count documents matching a validated filter."""
        return self.collection.count_documents(validate_filter(query))

    # ----------------------------------------------------------------- U
    def update(self, query: Mapping[str, Any], changes: Mapping[str, Any],
               *, many: bool = False) -> int:
        """Apply a validated update. Returns the number of modified documents.
        An empty filter is refused so the whole collection cannot be changed
        by accident."""
        flt = validate_filter(query, allow_empty=False)
        upd = validate_update(changes)
        if many:
            result = self.collection.update_many(flt, upd)
        else:
            result = self.collection.update_one(flt, upd)
        logger.info("Updated %s document(s)", result.modified_count)
        return result.modified_count

    # ----------------------------------------------------------------- D
    def delete(self, query: Mapping[str, Any], *, many: bool = False) -> int:
        """Delete documents matching a validated, non-empty filter.
        Returns the number of deleted documents."""
        flt = validate_filter(query, allow_empty=False)
        if many:
            result = self.collection.delete_many(flt)
        else:
            result = self.collection.delete_one(flt)
        logger.warning("Deleted %s document(s)", result.deleted_count)
        return result.deleted_count

    # ------------------------------------------------- indexes & analytics
    def ensure_indexes(self) -> List[str]:
        """Create the indexes used by the dashboard queries (idempotent)."""
        created = []
        for name, keys in INDEXES:
            created.append(self.collection.create_index(keys, name=name))
        logger.info("Indexes ensured: %s", ", ".join(created))
        return created

    def count_by_field(self, field: str, query: Optional[Mapping[str, Any]] = None,
                       top_n: int = 10) -> List[Dict[str, Any]]:
        """Group matching documents by `field` on the server and return the
        top_n groups as [{'value': ..., 'count': ...}], largest first."""
        _check_field_name(field)
        if not isinstance(top_n, int) or not 1 <= top_n <= 100:
            raise ValidationError("top_n must be between 1 and 100")
        pipeline = [
            {"$match": validate_filter(query)},
            {"$group": {"_id": f"${field}", "count": {"$sum": 1}}},
            {"$sort": {"count": -1, "_id": 1}},
            {"$limit": top_n},
            {"$project": {"_id": 0, "value": "$_id", "count": 1}},
        ]
        return list(self.collection.aggregate(pipeline))
