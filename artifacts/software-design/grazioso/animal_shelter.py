"""Data access layer: create, read, update and delete (CRUD) for the AAC animals.

This module only talks to MongoDB. It knows nothing about the dashboard or the
rescue-type rules, so it can be reused and tested on its own.

Error handling contract:
* Invalid arguments raise ValueError (a programming mistake by the caller).
* Database failures raise ShelterError (so a failure is never confused with
  "nothing matched", which is a normal empty result).
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from pymongo import MongoClient
from pymongo.errors import PyMongoError

from .config import Settings

logger = logging.getLogger(__name__)

Document = Dict[str, Any]


class ShelterError(Exception):
    """Raised when a database operation fails."""


class AnimalShelter:
    """CRUD access to the animals collection of the AAC MongoDB database."""

    def __init__(self, settings: Optional[Settings] = None, client: Any = None) -> None:
        """Connect using Settings, or use an already-built client (for tests).

        Args:
            settings: Connection settings, normally Settings.from_env().
            client: An existing MongoClient-like object. When given, no new
                connection is made, which lets unit tests use a fake database.
        """
        if client is None:
            if settings is None:
                raise ValueError("Either settings or client must be provided")
            client = MongoClient(
                host=settings.host,
                port=settings.port,
                username=settings.username,
                password=settings.password,
                authSource=settings.auth_source,
                tls=settings.tls,
            )

        database_name = settings.database if settings else "aac"
        collection_name = settings.collection if settings else "animals"

        self._client = client
        self._collection = client[database_name][collection_name]

    # ------------------------------------------------------------------ create
    def create(self, data: Document) -> bool:
        """Insert one document and return True when MongoDB acknowledged it."""
        if not isinstance(data, dict) or not data:
            raise ValueError("data must be a non-empty dictionary")

        try:
            result = self._collection.insert_one(data)
        except PyMongoError as error:
            logger.exception("Create failed")
            raise ShelterError("Could not create the document") from error

        logger.info("Created 1 document (acknowledged=%s)", result.acknowledged)
        return bool(result.acknowledged)

    # -------------------------------------------------------------------- read
    def read(self, query: Document) -> List[Document]:
        """Return every document that matches query (an empty list if none do).

        An empty query dictionary is allowed and returns all documents.
        """
        if not isinstance(query, dict):
            raise ValueError("query must be a dictionary")

        try:
            documents = list(self._collection.find(query))
        except PyMongoError as error:
            logger.exception("Read failed")
            raise ShelterError("Could not read documents") from error

        logger.info("Read %d document(s) for filter fields %s", len(documents), sorted(query))
        return documents

    # ------------------------------------------------------------------ update
    def update(self, query: Document, new_values: Document) -> int:
        """Set new_values on every document matching query; return how many changed.

        An empty filter is refused, because it would change every document in
        the collection.
        """
        if not isinstance(query, dict) or not query:
            raise ValueError("update requires a non-empty filter dictionary")
        if not isinstance(new_values, dict) or not new_values:
            raise ValueError("new_values must be a non-empty dictionary")

        try:
            result = self._collection.update_many(query, {"$set": new_values})
        except PyMongoError as error:
            logger.exception("Update failed")
            raise ShelterError("Could not update documents") from error

        logger.info("Updated %d document(s)", result.modified_count)
        return int(result.modified_count)

    # ------------------------------------------------------------------ delete
    def delete(self, query: Document) -> int:
        """Delete every document matching query; return how many were removed.

        An empty filter is refused, because it would delete everything.
        """
        if not isinstance(query, dict) or not query:
            raise ValueError("delete requires a non-empty filter dictionary")

        try:
            result = self._collection.delete_many(query)
        except PyMongoError as error:
            logger.exception("Delete failed")
            raise ShelterError("Could not delete documents") from error

        logger.info("Deleted %d document(s)", result.deleted_count)
        return int(result.deleted_count)

    # --------------------------------------------------------------- lifecycle
    def close(self) -> None:
        """Release the database connection."""
        self._client.close()

    def __enter__(self) -> "AnimalShelter":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
