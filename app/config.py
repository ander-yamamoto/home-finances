# app/config.py
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Finanças Homelab"
    app_version: str = "0.1.1"
    environment: str = "development"


settings = Settings()
