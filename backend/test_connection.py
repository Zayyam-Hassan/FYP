"""
Test MongoDB connection and create a test document
"""
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from app.core.config import settings


async def test_connection():
    """Test MongoDB connection and create a test document"""
    try:
        print(f"Connecting to MongoDB: {settings.MONGODB_URI}")
        client = AsyncIOMotorClient(settings.MONGODB_URI)
        
        # Test connection
        await client.admin.command('ping')
        print("✓ MongoDB connection successful!")
        
        # Get database
        db = client[settings.MONGODB_DB_NAME]
        print(f"✓ Using database: {settings.MONGODB_DB_NAME}")
        
        # List existing collections
        collections = await db.list_collection_names()
        print(f"\nExisting collections: {collections if collections else 'None (empty database)'}")
        
        # Create a test document in users collection
        test_user = {
            "username": "test_user",
            "email": "test@example.com",
            "password_hash": "test_hash",
            "role": "admin"
        }
        
        # Check if test user exists
        existing = await db.users.find_one({"username": "test_user"})
        if existing:
            print("✓ Test user already exists")
        else:
            result = await db.users.insert_one(test_user)
            print(f"✓ Created test user with ID: {result.inserted_id}")
        
        # List collections again
        collections = await db.list_collection_names()
        print(f"\nCollections after test: {collections}")
        
        # Count documents in each collection
        print("\nDocument counts:")
        for collection_name in collections:
            count = await db[collection_name].count_documents({})
            print(f"  - {collection_name}: {count} documents")
        
        client.close()
        print("\n✓ Test completed successfully!")
        
    except Exception as e:
        print(f"✗ Error: {e}")
        print("\nTroubleshooting:")
        print("1. Make sure MongoDB is running: mongod")
        print("2. Check MongoDB URI in .env file")
        print("3. Verify MongoDB is accessible on the specified port")


if __name__ == "__main__":
    asyncio.run(test_connection())







