"""
MongoDB database connection and dependency injection
"""
from motor.motor_asyncio import AsyncIOMotorClient
from typing import Optional
from app.core.config import settings


class Database:
    """Database connection manager"""
    
    client: Optional[AsyncIOMotorClient] = None
    database = None


db = Database()


async def connect_to_mongo():
    """Create database connection"""
    try:
        db.client = AsyncIOMotorClient(settings.MONGODB_URI)
        # Test connection
        await db.client.admin.command('ping')
        db.database = db.client[settings.MONGODB_DB_NAME]
        print(f"✓ Connected to MongoDB: {settings.MONGODB_URI}")
        print(f"✓ Using database: {settings.MONGODB_DB_NAME}")
    except Exception as e:
        print(f"✗ Failed to connect to MongoDB: {e}")
        print(f"  URI: {settings.MONGODB_URI}")
        print(f"  Database: {settings.MONGODB_DB_NAME}")
        raise


async def close_mongo_connection():
    """Close database connection"""
    if db.client:
        db.client.close()
        print("Disconnected from MongoDB")


def get_database():
    """Dependency to get database instance"""
    return db.database


def get_collection(collection_name: str):
    """Dependency factory to get a collection"""
    def _get_collection():
        return db.database[collection_name]
    return _get_collection

