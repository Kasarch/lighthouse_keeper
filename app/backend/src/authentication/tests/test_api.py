from datetime import timedelta
from unittest.mock import patch

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from authentication.models import AuthExchangeCode
from authentication.providers.base import OAuthProfile, OAuthProviderError
from authentication.services.exchange import create_exchange_code
from authentication.services.state import create_oauth_state
from users.models import User


@pytest.fixture
def client() -> APIClient:
    return APIClient()


def test_yandex_login_returns_authorization_url(client: APIClient) -> None:
    response = client.get('/api/v1/auth/yandex/')

    assert response.status_code == 200
    assert response.json()['authorization_url'].startswith('https://oauth.yandex.ru/authorize?')
    assert not response.cookies


@pytest.mark.django_db
def test_callback_returns_token_pair(client: APIClient) -> None:
    with patch(
        'authentication.api.views.YandexOAuthProvider.fetch_profile',
        return_value=OAuthProfile('callback-id', 'https://avatars.yandex.net/avatar'),
    ):
        response = client.get('/api/v1/auth/yandex/callback/', {'code': 'provider-code', 'state': create_oauth_state()})

    assert response.status_code == 200
    assert set(response.json()) == {'access', 'refresh'}
    assert AuthExchangeCode.objects.filter(consumed_at__isnull=False).count() == 1


@pytest.mark.parametrize('params', ({}, {'code': 'only'}, {'state': 'only'}))
def test_callback_requires_code_and_state(client: APIClient, params: dict[str, str]) -> None:
    response = client.get('/api/v1/auth/yandex/callback/', params)

    assert response.status_code == 400
    assert response.json()['code'] == 'invalid_request'


def test_callback_rejects_invalid_state_before_provider_call(client: APIClient) -> None:
    with patch('authentication.api.views.YandexOAuthProvider.fetch_profile') as fetch:
        response = client.get('/api/v1/auth/yandex/callback/', {'code': 'secret-code', 'state': 'invalid'})

    assert response.status_code == 400
    assert response.json()['code'] == 'invalid_state'
    fetch.assert_not_called()


def test_callback_rejects_expired_state_before_provider_call(client: APIClient) -> None:
    with patch('django.core.signing.time.time', return_value=1000):
        state = create_oauth_state()
    with (
        patch('django.core.signing.time.time', return_value=2000),
        patch('authentication.api.views.YandexOAuthProvider.fetch_profile') as fetch,
    ):
        response = client.get('/api/v1/auth/yandex/callback/', {'code': 'secret-code', 'state': state})

    assert response.status_code == 400
    assert response.json()['code'] == 'invalid_state'
    fetch.assert_not_called()


def test_callback_maps_provider_failure(client: APIClient) -> None:
    with patch('authentication.api.views.YandexOAuthProvider.fetch_profile', side_effect=OAuthProviderError('private')):
        response = client.get('/api/v1/auth/yandex/callback/', {'code': 'provider-code', 'state': create_oauth_state()})

    assert response.status_code == 502
    assert response.json() == {'code': 'provider_error', 'detail': 'Yandex OAuth request failed.'}


@pytest.mark.django_db
def test_exchange_code_success_and_replay_have_safe_contract(client: APIClient) -> None:
    code = create_exchange_code(User.objects.create_user())

    first = client.post('/api/v1/auth/exchange/', {'code': code}, format='json')
    second = client.post('/api/v1/auth/exchange/', {'code': code}, format='json')
    unknown = client.post('/api/v1/auth/exchange/', {'code': 'unknown'}, format='json')

    assert first.status_code == 200
    assert set(first.json()) == {'access', 'refresh'}
    assert second.status_code == unknown.status_code == 400
    assert second.json() == unknown.json()


@pytest.mark.django_db
def test_expired_exchange_code_has_same_external_error(client: APIClient) -> None:
    code = create_exchange_code(User.objects.create_user())
    AuthExchangeCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))

    response = client.post('/api/v1/auth/exchange/', {'code': code}, format='json')

    assert response.status_code == 400
    assert response.json()['code'] == 'invalid_exchange_code'


@pytest.mark.django_db
def test_refresh_accepts_refresh_and_rejects_access_token(client: APIClient) -> None:
    code = create_exchange_code(User.objects.create_user())
    pair = client.post('/api/v1/auth/exchange/', {'code': code}, format='json').json()

    refreshed = client.post('/api/v1/auth/refresh/', {'refresh': pair['refresh']}, format='json')
    rejected = client.post('/api/v1/auth/refresh/', {'refresh': pair['access']}, format='json')

    assert refreshed.status_code == 200
    assert set(refreshed.json()) == {'access', 'refresh'}
    assert rejected.status_code == 400


@pytest.mark.django_db
def test_inactive_user_cannot_refresh(client: APIClient) -> None:
    user = User.objects.create_user()
    pair = client.post('/api/v1/auth/exchange/', {'code': create_exchange_code(user)}, format='json').json()
    user.is_active = False
    user.save(update_fields=('is_active',))

    response = client.post('/api/v1/auth/refresh/', {'refresh': pair['refresh']}, format='json')

    assert response.status_code == 400


def test_password_login_endpoint_is_not_published(client: APIClient) -> None:
    assert client.post('/api/v1/auth/token/', {}, format='json').status_code == 404
