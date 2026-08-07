from io import StringIO
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import pytest
from django.contrib.auth import SESSION_KEY
from django.core import signing
from django.core.management import CommandError, call_command
from django.test import Client, override_settings

from authentication.models import AuthExchangeCode, OAuthAccount
from authentication.providers.base import OAuthProfile, OAuthProviderError
from authentication.services.admin_state import create_admin_oauth_state, verify_admin_oauth_state
from authentication.services.state import verify_oauth_state
from users.models import User

ADMIN_CALLBACK = 'http://localhost:8000/admin/login/yandex/callback/'
pytestmark = pytest.mark.django_db


@pytest.fixture
def client() -> Client:
    return Client()


def create_identity(*, provider_id: str = 'admin-id', is_staff: bool = True, is_active: bool = True) -> User:
    role = User.Role.ADMIN if is_staff else User.Role.PLAYER
    user = User.objects.create_user(role=role, is_active=is_active)
    OAuthAccount.objects.create(
        user=user,
        provider=OAuthAccount.Provider.YANDEX,
        provider_user_id=provider_id,
    )
    return user


def test_admin_login_page_contains_only_yandex_login(client: Client) -> None:
    response = client.get('/admin/login/', {'next': '/admin/places/place/'})

    assert response.status_code == 200
    assert 'Войти через Яндекс' in response.content.decode()
    assert '/admin/login/yandex/?next=/admin/places/place/' in response.content.decode()
    assert 'name="password"' not in response.content.decode()


def test_authenticated_staff_opening_login_is_redirected_to_admin(client: Client) -> None:
    user = User.objects.create_user(role=User.Role.ADMIN)
    client.force_login(user)

    response = client.get('/admin/login/')

    assert response.status_code == 302
    assert response.headers['Location'] == '/admin/'


@override_settings(YANDEX_ADMIN_OAUTH_REDIRECT_URI=ADMIN_CALLBACK)
def test_admin_oauth_start_redirects_to_yandex_with_state_and_admin_callback(client: Client) -> None:
    response = client.get('/admin/login/yandex/', {'next': '/admin/places/place/'})
    query = parse_qs(urlsplit(response.headers['Location']).query)

    assert response.status_code == 302
    assert query['redirect_uri'] == [ADMIN_CALLBACK]
    assert query['state']
    assert verify_admin_oauth_state(query['state'][0]) == '/admin/places/place/'
    with pytest.raises(signing.BadSignature):
        verify_oauth_state(query['state'][0])


@pytest.mark.parametrize('unsafe_next', ['https://evil.example/', '//evil.example/', 'admin/relative'])
def test_admin_oauth_start_rejects_unsafe_next(client: Client, unsafe_next: str) -> None:
    response = client.get('/admin/login/yandex/', {'next': unsafe_next})
    state = parse_qs(urlsplit(response.headers['Location']).query)['state'][0]

    assert verify_admin_oauth_state(state) == '/admin/'


@pytest.mark.parametrize('params', [{}, {'code': 'only'}, {'state': 'only'}, {'error': 'access_denied'}])
def test_admin_callback_handles_missing_parameters_and_provider_rejection(
    client: Client, params: dict[str, str]
) -> None:
    response = client.get('/admin/login/yandex/callback/', params)

    assert response.status_code == 302
    assert response.headers['Location'] == '/admin/login/'


def test_admin_callback_rejects_invalid_state_before_provider(client: Client) -> None:
    with patch('authentication.admin_views.YandexOAuthProvider.fetch_profile') as fetch:
        response = client.get('/admin/login/yandex/callback/', {'code': 'private-code', 'state': 'tampered'})

    assert response.status_code == 302
    fetch.assert_not_called()


def test_admin_callback_rejects_expired_state_before_provider(client: Client) -> None:
    with patch('django.core.signing.time.time', return_value=1000):
        state = create_admin_oauth_state('/admin/')
    with (
        patch('django.core.signing.time.time', return_value=2000),
        patch('authentication.admin_views.YandexOAuthProvider.fetch_profile') as fetch,
    ):
        response = client.get('/admin/login/yandex/callback/', {'code': 'private-code', 'state': state})

    assert response.status_code == 302
    fetch.assert_not_called()


def test_admin_callback_handles_provider_error(client: Client) -> None:
    with patch(
        'authentication.admin_views.YandexOAuthProvider.fetch_profile',
        side_effect=OAuthProviderError('private provider details'),
    ):
        response = client.get(
            '/admin/login/yandex/callback/',
            {'code': 'private-code', 'state': create_admin_oauth_state('/admin/')},
        )

    assert response.status_code == 302
    assert response.headers['Location'] == '/admin/login/'


@pytest.mark.django_db
@pytest.mark.parametrize('identity', ['unknown', 'not-staff', 'inactive'])
def test_admin_callback_denies_accounts_without_access(client: Client, identity: str) -> None:
    if identity == 'not-staff':
        create_identity(provider_id=identity, is_staff=False)
    elif identity == 'inactive':
        create_identity(provider_id=identity, is_active=False)
    counts_before = (User.objects.count(), OAuthAccount.objects.count())
    with patch('authentication.admin_views.YandexOAuthProvider.fetch_profile', return_value=OAuthProfile(identity, '')):
        response = client.get(
            '/admin/login/yandex/callback/',
            {'code': 'private-code', 'state': create_admin_oauth_state('/admin/')},
        )

    assert response.status_code == 302
    assert response.headers['Location'] == '/admin/login/'
    assert SESSION_KEY not in client.session
    assert (User.objects.count(), OAuthAccount.objects.count()) == counts_before
    login_page = client.get('/admin/login/')
    assert (
        'У этой учётной записи нет доступа к панели администратора.'  # noqa: RUF001
        in login_page.content.decode()
    )


@pytest.mark.django_db
def test_staff_user_gets_admin_session_without_jwt_or_exchange_code(client: Client) -> None:
    user = create_identity()
    with patch(
        'authentication.admin_views.YandexOAuthProvider.fetch_profile', return_value=OAuthProfile('admin-id', '')
    ):
        response = client.get(
            '/admin/login/yandex/callback/',
            {'code': 'private-code', 'state': create_admin_oauth_state('/admin/places/place/')},
        )

    assert response.status_code == 302
    assert response.headers['Location'] == '/admin/places/place/'
    assert client.session[SESSION_KEY] == str(user.pk)
    assert AuthExchangeCode.objects.count() == 0
    assert client.get('/admin/').status_code == 200

    logout = client.post('/admin/logout/')
    assert logout.status_code == 200
    assert SESSION_KEY not in client.session

    with patch(
        'authentication.admin_views.YandexOAuthProvider.fetch_profile', return_value=OAuthProfile('admin-id', '')
    ):
        repeat_login = client.get(
            '/admin/login/yandex/callback/',
            {'code': 'another-private-code', 'state': create_admin_oauth_state('/admin/')},
        )
    assert repeat_login.status_code == 302
    assert SESSION_KEY in client.session


@pytest.mark.django_db
def test_admin_callback_defaults_to_admin_index(client: Client) -> None:
    create_identity()
    with patch(
        'authentication.admin_views.YandexOAuthProvider.fetch_profile', return_value=OAuthProfile('admin-id', '')
    ):
        response = client.get(
            '/admin/login/yandex/callback/',
            {'code': 'private-code', 'state': create_admin_oauth_state('/admin/')},
        )

    assert response.headers['Location'] == '/admin/'


@pytest.mark.django_db
def test_grant_admin_sets_flags_and_is_idempotent() -> None:
    user = create_identity(is_staff=False, is_active=False)
    output = StringIO()

    call_command('grant_admin', 'admin-id', stdout=output)
    call_command('grant_admin', 'admin-id', stdout=output)

    user.refresh_from_db()
    assert user.is_staff and user.is_superuser and user.is_active
    assert user.role == User.Role.PLAYER
    assert output.getvalue().count('Administrator access granted.') == 2


@pytest.mark.django_db
def test_grant_admin_rejects_unknown_identity() -> None:
    with pytest.raises(CommandError, match='was not found'):
        call_command('grant_admin', 'missing')
