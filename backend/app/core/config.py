"""
Application configuration using pydantic-settings
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # MongoDB settings
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "healthsage"
    
    # JWT settings
    JWT_SECRET: str = "some_super_secret_key_change_me"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRES_MIN: int = 60
    
    # CORS settings
    CORS_ORIGINS: list[str] = [
        "http://localhost:19006",
        "http://localhost:8081",
        "exp://*",
        "http://*",
    ]
    
    # API settings
    API_V1_PREFIX: str = "/api/v1"
    
    # Neo4j settings
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "password"
    NEO4J_DATABASE: str = "healthsage"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()







