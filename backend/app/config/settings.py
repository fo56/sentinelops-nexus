from pydantic_settings import BaseSettings
from pydantic import ConfigDict
from typing import Optional
import logging
import secrets

logger = logging.getLogger(__name__)

# Example values published in this repository, never safe to use
PLACEHOLDER_SECRET_KEYS = {
    "",
    "your-super-secret-key-change-this-in-production",
    "generate_a_secure_random_key_here",
}
PLACEHOLDER_ADMIN_PASSWORDS = {"", "AdminPassword123!", "change_this_immediately"}

class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", case_sensitive=True, extra="ignore")
    
    # App Settings
    APP_NAME: str = "SentinelOps Nexus"
    APP_VERSION: str = "1.1.0"
    DEBUG: bool = True
    
    # MongoDB Settings
    MONGODB_URL: str = "mongodb://127.0.0.1:27017"
    MONGODB_DB_NAME: str = "sentinelops_nexus"
    
    # AI Settings - Using Ollama
    AI_PROVIDER: str = "ollama"
    
    # Ollama Settings
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "llama3.2:1b"  # Much faster on CPU than 3b
    OLLAMA_EMBEDDING_MODEL: str = "nomic-embed-text"
    
    # File Storage Settings
    UPLOAD_DIR: str = "./uploads"
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_EXTENSIONS: list = [".pdf", ".jpg", ".jpeg", ".png", ".txt"]
        
    # CORS Settings
    FRONTEND_URL: str = "http://localhost:3000"
    CORS_ORIGINS: list = ["http://localhost:3000", "http://localhost:3001"]
    
    # JWT Authentication Settings
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    
    # Default Admin Credentials (for initial setup)
    DEFAULT_ADMIN_USERNAME: str = "red_ranger"
    DEFAULT_ADMIN_EMAIL: str = "admin@sentinelops.com"
    DEFAULT_ADMIN_PASSWORD: str = ""
    DEFAULT_ADMIN_FULLNAME: str = "Red Ranger - Team Leader"


settings = Settings()

if settings.SECRET_KEY in PLACEHOLDER_SECRET_KEYS:
    settings.SECRET_KEY = secrets.token_urlsafe(48)
    logger.warning(
        "SECRET_KEY is not set, so a temporary one was generated. "
        "Users must log in again after each restart. Set SECRET_KEY in .env to avoid this."
    )

if settings.DEFAULT_ADMIN_PASSWORD in PLACEHOLDER_ADMIN_PASSWORDS:
    # The admin creation scripts print the password they used
    settings.DEFAULT_ADMIN_PASSWORD = secrets.token_urlsafe(16)
