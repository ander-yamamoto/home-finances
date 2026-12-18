FROM python:3.12-slim

# Copia o binário oficial do uv para a imagem
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /code

# Copia os arquivos de dependência
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

# Copia o código da aplicação e migrações do Alembic
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

# Cria usuário sem privilégios de root
RUN useradd -m appuser && chown -R appuser:appuser /code
USER appuser

EXPOSE 8000

CMD ["uv", "run", "--no-dev", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]