FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /code

# Copia apenas arquivos de dependência primeiro para aproveitar cache de layers
COPY pyproject.toml ./
RUN uv sync --no-dev --no-install-project

COPY app ./app

RUN useradd -m appuser && chown -R appuser:appuser /code
USER appuser

EXPOSE 8000

CMD ["uv", "run", "--no-dev", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]