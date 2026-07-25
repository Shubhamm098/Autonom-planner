"""
Configuration settings for the Autonomous AI Agent.
Loads from environment variables / .env file.
"""
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    # LLM Configuration
    groq_api_key: str = Field(default="", env="GROQ_API_KEY")
    groq_model: str = Field("llama-3.3-70b-versatile", env="GROQ_MODEL")

    # Agent Configuration
    max_retries: int = Field(3, env="MAX_RETRIES")
    max_tasks: int = Field(10, env="MAX_TASKS")
    reflection_enabled: bool = Field(True, env="REFLECTION_ENABLED")

    # File Storage
    output_dir: str = Field("./outputs", env="OUTPUT_DIR")

    # Session Management
    session_ttl_minutes: int = Field(60, env="SESSION_TTL_MINUTES")

    # API
    app_title: str = "Autonomous AI Agent"
    app_version: str = "1.0.0"
    debug: bool = Field(False, env="DEBUG")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
