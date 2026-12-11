"""
CRUD_Python_Module.py
CRUD operations for the Austin Animal Center (AAC) "animals" collection in MongoDB.
Author: Ernest Kofi Logah
Enhanced for CS 499 Milestone Three: read() now supports projection, sorting and limits.
"""
from pymongo import MongoClient
from pymongo.errors import PyMongoError


class AnimalShelter(object):
    """CRUD operations for the animals collection in the aac database."""

    def __init__(self, username, password, host='localhost', port=27017,
                 db='aac', col='animals'):
        # Connect to MongoDB with the aacuser account, authenticating against the aac database
        self.client = MongoClient(f'mongodb://{username}:{password}@{host}:{port}/?authSource={db}')
        self.database = self.client[db]
        self.collection = self.database[col]

    def create(self, data):
        """Insert one document. Returns True on success, False otherwise."""
        if not data or not isinstance(data, dict):
            raise ValueError("Nothing to save: data must be a non-empty dictionary")
        try:
            result = self.collection.insert_one(data)
            return result.acknowledged
        except PyMongoError as e:
            print(f"Create failed: {e}")
            return False

    def read(self, query=None, projection=None, sort=None, limit=0):
        """
        Return a list of documents matching the query ({} returns every document).

        Milestone Three enhancement:
          projection - fields to return, e.g. {'_id': 0, 'name': 1}; returning only the
                       fields the dashboard needs moves less data from the database
          sort       - list of (field, direction) pairs, e.g. [('age_upon_outcome_in_weeks', 1)]
          limit      - maximum number of documents (0 means no limit)
        """
        if query is not None and not isinstance(query, dict):
            raise ValueError("query must be a dictionary")
        if not isinstance(limit, int) or limit < 0:
            raise ValueError("limit must be a non-negative integer")
        try:
            cursor = self.collection.find(query or {}, projection)
            if sort:
                cursor = cursor.sort(sort)
            if limit:
                cursor = cursor.limit(limit)
            return list(cursor)
        except PyMongoError as e:
            print(f"Read failed: {e}")
            return []

    def update(self, query, new_values):
        """Update every document matching the query. Returns the number modified."""
        if not query or not new_values:
            raise ValueError("Both a query and new values are required")
        try:
            result = self.collection.update_many(query, {"$set": new_values})
            return result.modified_count
        except PyMongoError as e:
            print(f"Update failed: {e}")
            return 0

    def delete(self, query):
        """Delete every document matching the query. Returns the number removed."""
        if not query:
            raise ValueError("A query is required to delete documents")
        try:
            result = self.collection.delete_many(query)
            return result.deleted_count
        except PyMongoError as e:
            print(f"Delete failed: {e}")
            return 0
