from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class OAuthProfile:
    provider_user_id: str
    avatar_url: str


class OAuthProvider(Protocol):
    def authorization_url(self, state: str) -> str: ...

    def fetch_profile(self, code: str) -> OAuthProfile: ...


class OAuthProviderError(Exception):
    pass


class OAuthProviderUnavailableError(OAuthProviderError):
    pass
