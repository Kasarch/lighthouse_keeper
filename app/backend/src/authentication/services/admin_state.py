from django.conf import settings
from django.core import signing

ADMIN_STATE_SALT = 'admin-yandex-oauth-state'
DEFAULT_ADMIN_NEXT = '/admin/'


def create_admin_oauth_state(next_url: str) -> str:
    return signing.dumps(
        {'purpose': 'admin-yandex-login', 'next': next_url},
        salt=ADMIN_STATE_SALT,
        compress=True,
    )


def verify_admin_oauth_state(state: str) -> str:
    payload = signing.loads(state, salt=ADMIN_STATE_SALT, max_age=settings.OAUTH_STATE_MAX_AGE_SECONDS)
    if not isinstance(payload, dict) or payload.get('purpose') != 'admin-yandex-login':
        raise signing.BadSignature('Invalid admin OAuth state purpose')
    next_url = payload.get('next')
    if not isinstance(next_url, str):
        raise signing.BadSignature('Invalid admin OAuth next URL')
    return next_url
