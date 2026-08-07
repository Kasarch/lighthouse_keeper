# Lighthouse Keeper backend

The backend uses Python 3.13, Django, Poetry, and PostgreSQL. Run local commands from `app/backend/`.

Authentication is OAuth-only. Yandex proves the external identity; the backend creates its own user and issues
its own Simple JWT access/refresh pair. Password login, server sessions, JWT cookies, and a token blacklist are not
used.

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

## Yandex OAuth configuration

Create a Yandex OAuth application and register this exact callback URL for local development:

```text
http://localhost:8000/api/v1/auth/yandex/callback/
```

Set `YANDEX_OAUTH_CLIENT_ID`, `YANDEX_OAUTH_CLIENT_SECRET`, and `YANDEX_OAUTH_REDIRECT_URI` in the local `.env`.
The `.env.example` also documents the state, exchange-code, access, and refresh lifetimes. Production must provide all
OAuth credentials through its environment; secrets have no code fallbacks. Request only the Yandex ID portrait
permission (`login:avatar`); the stable Yandex ID is always available.

The browser flow is:

1. Request the authorization URL:

   ```bash
   curl http://localhost:8000/api/v1/auth/yandex/
   ```

2. Visit `authorization_url` in a browser. Yandex redirects to the backend callback. The backend validates the signed,
   short-lived `state`, creates or finds the OAuth-only user, and returns `access` and `refresh` as JSON. Provider
   tokens are never stored, and application JWTs are never placed in a URL.

3. Use the returned access token and refresh the pair when required:

   ```bash
   curl http://localhost:8000/api/v1/users/me/ -H 'Authorization: Bearer ACCESS_TOKEN'
   curl -X POST http://localhost:8000/api/v1/auth/refresh/ \
     -H 'Content-Type: application/json' \
     -d '{"refresh":"REFRESH_TOKEN"}'
   ```

Logout means deleting both tokens on the client. There is currently no server blacklist: an issued access token works
until expiry, except that setting `is_active=False` blocks access and refresh immediately because the current user is
loaded from PostgreSQL for every authenticated request.

The automated suite mocks Yandex completely; it does not validate real Yandex credentials.

## Роли, группы и permissions

Поддерживаются три роли. Роль является источником истины для одноимённой системной группы и `is_staff`:

| Роль | Группа | `is_staff` |
| --- | --- | ---: |
| `player` | `player` | `False` |
| `master` | `master` | `False` |
| `admin` | `admin` | `True` |

Суперпользователь всегда сохраняет `is_staff=True` независимо от роли. `is_superuser` не меняется при обычной смене
роли: обычный `admin` получает доступ к Django Admin, но его разрешения определяются группой, тогда как superuser
обходит стандартные проверки model permissions.

Data migration создаёт системные группы и синхронизирует существующих пользователей. Permissions этих групп
настраиваются вручную через Django Admin; приложение не создаёт и не перезаписывает их. После настройки их можно
зафиксировать в fixture:

```bash
poetry run python src/manage.py dumpdata auth.group \
  --natural-foreign \
  --natural-primary \
  --indent 2 \
  --output src/users/fixtures/groups.json
```

Загрузить подготовленную fixture можно командой:

```bash
poetry run python src/manage.py loaddata groups
```

Смена роли поддерживается через Django Admin или сервис `change_user_role`. Неролевые группы и индивидуальные
permissions сохраняются. Прямой `QuerySet.update(role=...)` не поддерживает синхронизацию и использоваться не должен.

## Вход в Django Admin через Яндекс

Добавьте в настройках приложения Яндекс OAuth отдельный callback URL:

```text
http://localhost:8000/admin/login/yandex/callback/
```

И настройте окружение:

```dotenv
YANDEX_ADMIN_OAUTH_REDIRECT_URI=http://localhost:8000/admin/login/yandex/callback/
```

Пользователь должен сначала пройти основной OAuth-вход, чтобы в базе появились `User` и связанный `OAuthAccount`.
Успешный вход через Яндекс сам по себе не выдаёт административных прав. Назначьте их существующей Yandex identity:

```bash
poetry run python src/manage.py grant_admin <yandex-id>
```

После этого откройте <http://localhost:8000/admin/> и нажмите «Войти через Яндекс». Admin-flow использует стандартную
Django session-cookie; публичный API использует JWT. Provider access/refresh tokens не сохраняются. Парольная форма
скрыта, поскольку пользователи проекта имеют unusable password. Автоматические тесты подменяют Яндекс и не являются
проверкой реальных OAuth credentials.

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
