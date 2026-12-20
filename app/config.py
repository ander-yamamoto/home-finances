from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Finanças Homelab"
    app_version: str = "0.3.3"
    environment: str = "development"
    database_url: str = (
        "postgresql+psycopg://financas:financas@localhost:5432/home_finances"
    )

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
