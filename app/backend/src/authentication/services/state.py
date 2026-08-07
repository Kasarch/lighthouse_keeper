from django.conf import settings
from django.core import signing

STATE_SALT = 'lighthouse-keeper.oauth-state.v1'


def create_oauth_state() -> str:
    return signing.dumps({'purpose': 'yandex-login'}, salt=STATE_SALT, compress=True)


def verify_oauth_state(state: str) -> None:
    payload = signing.loads(state, salt=STATE_SALT, max_age=settings.OAUTH_STATE_MAX_AGE_SECONDS)
    if payload != {'purpose': 'yandex-login'}:
        raise signing.BadSignature('Invalid OAuth state purpose')
