from urllib.parse import parse_qs, urlsplit

import pytest
from django.test import override_settings

from authentication.providers.base import OAuthProviderError
from authentication.providers.yandex import YandexOAuthProvider, normalize_profile


@override_settings(
    YANDEX_OAUTH_CLIENT_ID='test-client',
    YANDEX_OAUTH_CLIENT_SECRET='test-secret',
    YANDEX_OAUTH_REDIRECT_URI='http://localhost:8000/api/v1/auth/yandex/callback/',
)
def test_authorization_url_contains_exact_oauth_parameters() -> None:
    url = YandexOAuthProvider().authorization_url('signed-state')
    query = parse_qs(urlsplit(url).query)

    assert query['client_id'] == ['test-client']
    assert query['redirect_uri'] == ['http://localhost:8000/api/v1/auth/yandex/callback/']
    assert query['state'] == ['signed-state']
    assert query['scope'] == ['login:avatar']


def test_normalize_profile_uses_only_stable_id_and_avatar() -> None:
    profile = normalize_profile(
        {'id': 123, 'default_avatar_id': 'avatar/id', 'is_avatar_empty': False, 'email': 'ignored@example.com'}
    )

    assert profile.provider_user_id == '123'
    assert profile.avatar_url == 'https://avatars.yandex.net/get-yapic/avatar%2Fid/islands-200'


def test_normalize_profile_allows_missing_avatar() -> None:
    assert normalize_profile({'id': 'stable', 'is_avatar_empty': True}).avatar_url == ''


def test_normalize_profile_rejects_missing_stable_id() -> None:
    with pytest.raises(OAuthProviderError):
        normalize_profile({'default_avatar_id': 'avatar'})
