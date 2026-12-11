
from pymongo import MongoClient
from pymongo.errors import PyMongoError


class AnimalShelter:
    """Provides create, read, update, and delete (CRUD) access to the AAC MongoDB database."""

    def __init__(self, username, password):
        """Connect to MongoDB using the supplied credentials."""

        self.client = MongoClient(
            host="localhost",
            port=27017,
            username=username,
            password=password,
            authSource="admin"
        )

        self.database = self.client["aac"]
        self.collection = self.database["animals"]

    def create(self, data):
        """Insert one document and return True when successful."""

        if not isinstance(data, dict) or not data:
            return False

        try:
            result = self.collection.insert_one(data)
            return result.acknowledged
        except PyMongoError as error:
            print(f"Create operation failed: {error}")
            return False

    def read(self, query):
        """Find documents matching query and return them as a list."""

        if not isinstance(query, dict):
            return []

        try:
            return list(self.collection.find(query))
        except PyMongoError as error:
            print(f"Read operation failed: {error}")
            return []
    def update(self, query, new_values):
        """Update documents matching query and return the number modified."""

        if not isinstance(query, dict) or not isinstance(new_values, dict):
            return 0

        try:
            result = self.collection.update_many(
                query,
                {"$set": new_values}
            )
            return result.modified_count
        except PyMongoError as error:
            print(f"Update operation failed: {error}")
            return 0

    def delete(self, query):
        """Delete documents matching query and return the number removed."""

        if not isinstance(query, dict) or not query:
            return 0

        try:
            result = self.collection.delete_many(query)
            return result.deleted_count
        except PyMongoError as error:
            print(f"Delete operation failed: {error}")
            return 0

