from __future__ import annotations
from pydantic_settings import BaseSettings
from pydantic import Field


class Config(BaseSettings):
    """All settings loaded from .env with sane defaults."""

    nvidia_api_key: str = Field(default="", alias="NVIDIA_API_KEY")
    nvidia_vision_model: str = Field(default="meta/llama-3.2-90b-vision-instruct", alias="NVIDIA_VISION_MODEL")
    nvidia_text_model: str = Field(default="meta/llama-4-maverick-17b-128e-instruct", alias="NVIDIA_TEXT_MODEL")

    groq_api_key: str = Field(default="", alias="GROQ_API_KEY")
    groq_text_model: str = Field(default="llama-3.3-70b-versatile", alias="GROQ_TEXT_MODEL")

    max_steps: int = Field(default=15, alias="MAX_STEPS")
    llm_temperature: float = Field(default=0.1, alias="LLM_TEMPERATURE")

    model_config = {"env_file": ".env", "populate_by_name": True}


settings = Config()
