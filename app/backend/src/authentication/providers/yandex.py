from collections.abc import Mapping
from typing import Any, cast
from urllib.parse import quote

from authlib.integrations.base_client.errors import OAuthError
from authlib.integrations.requests_client import OAuth2Session
from django.conf import settings
from requests import RequestException

from authentication.providers.base import OAuthProfile, OAuthProviderError, OAuthProviderUnavailableError

AUTHORIZE_URL = 'https://oauth.yandex.ru/authorize'
TOKEN_URL = 'https://oauth.yandex.ru/token'
PROFILE_URL = 'https://login.yandex.ru/info'


def normalize_profile(data: Mapping[str, Any]) -> OAuthProfile:
    provider_user_id = str(data.get('id', '')).strip()
    if not provider_user_id:
        raise OAuthProviderError('Yandex profile has no stable identifier')
    avatar_url = ''
    avatar_id = str(data.get('default_avatar_id', '')).strip()
    if avatar_id and data.get('is_avatar_empty') is not True:
        avatar_url = f'https://avatars.yandex.net/get-yapic/{quote(avatar_id, safe="")}/islands-200'
    return OAuthProfile(provider_user_id=provider_user_id, avatar_url=avatar_url)


class YandexOAuthProvider:
    def __init__(self, redirect_uri: str | None = None) -> None:
        self.redirect_uri = redirect_uri or settings.YANDEX_OAUTH_REDIRECT_URI

    def _client(self) -> OAuth2Session:
        return OAuth2Session(
            client_id=settings.YANDEX_OAUTH_CLIENT_ID,
            client_secret=settings.YANDEX_OAUTH_CLIENT_SECRET,
            redirect_uri=self.redirect_uri,
            scope='login:avatar',
        )

    def authorization_url(self, state: str) -> str:
        url, _ = self._client().create_authorization_url(AUTHORIZE_URL, state=state)
        return cast(str, url)

    def fetch_profile(self, code: str) -> OAuthProfile:
        client = self._client()
        try:
            client.fetch_token(TOKEN_URL, code=code, timeout=(3.05, 10))
            response = client.get(PROFILE_URL, params={'format': 'json'}, timeout=(3.05, 10))
            response.raise_for_status()
            data = response.json()
        except RequestException as exc:
            raise OAuthProviderUnavailableError('Yandex OAuth is unavailable') from exc
        except OAuthError as exc:
            raise OAuthProviderError('Yandex OAuth rejected the authorization code') from exc
        except (ValueError, TypeError, KeyError) as exc:
            raise OAuthProviderError('Invalid Yandex OAuth response') from exc
        if not isinstance(data, dict):
            raise OAuthProviderError('Invalid Yandex profile response')
        return normalize_profile(data)
