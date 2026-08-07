# Lighthouse Keeper backend

The backend uses Python 3.13, Django, Poetry, and PostgreSQL. Run local commands from `app/backend/`.

## Local setup

```bash
python3.13 -m venv venv
source venv/bin/activate
poetry install --with dev
cp .env.example .env
```

Poetry detects and uses the activated `venv`; project dependencies and tool settings are kept in `pyproject.toml`.

Start PostgreSQL and update `DATABASE_URL` in `.env` if its connection details differ. Then initialize and run Django:

```bash
poetry run python src/manage.py migrate
poetry run python src/manage.py runserver
```

Run the project checks with:

```bash
poetry run pytest
poetry run pytest --cov --cov-report=term-missing
poetry run ruff format --check src
poetry run ruff check src
poetry run mypy src
poetry run python src/manage.py check
poetry run python src/manage.py makemigrations --check --dry-run
poetry run python src/manage.py spectacular --validate --file schema.yml
```

## Docker Compose

Copy `.env.example` to `.env`, replace placeholder secrets, and run:

```bash
docker compose up --build
docker compose run --rm backend python src/manage.py migrate
```

Migrations are deliberately separate from image builds and server startup.

The API schema is available at <http://localhost:8000/api/v1/schema/>, Swagger UI at
<http://localhost:8000/api/v1/docs/>, and ReDoc at <http://localhost:8000/api/v1/redoc/>.
