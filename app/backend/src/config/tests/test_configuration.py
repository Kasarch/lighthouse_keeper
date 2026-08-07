from django.conf import settings
from django.urls import reverse


def test_postgresql_is_the_only_database_backend() -> None:
    assert settings.DATABASES['default']['ENGINE'] == 'django.db.backends.postgresql'


def test_openapi_routes_use_versioned_api_prefix() -> None:
    assert reverse('schema') == '/api/v1/schema/'
    assert reverse('swagger-ui') == '/api/v1/docs/'
    assert reverse('redoc') == '/api/v1/redoc/'
