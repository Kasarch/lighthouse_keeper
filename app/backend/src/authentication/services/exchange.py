import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from authentication.models import AuthExchangeCode
from users.models import User

CODE_DOMAIN = b'lighthouse-keeper.auth-exchange.v1\0'


class InvalidExchangeCodeError(Exception):
    pass


def digest_exchange_code(code: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), CODE_DOMAIN + code.encode(), hashlib.sha256).hexdigest()


def create_exchange_code(user: User) -> str:
    code = secrets.token_urlsafe(32)
    AuthExchangeCode.objects.create(
        user=user,
        digest=digest_exchange_code(code),
        expires_at=timezone.now() + timedelta(seconds=settings.AUTH_EXCHANGE_CODE_MAX_AGE_SECONDS),
    )
    return code


@transaction.atomic
def consume_exchange_code(code: str) -> dict[str, str]:
    now = timezone.now()
    try:
        exchange = (
            AuthExchangeCode.objects.select_for_update().select_related('user').get(digest=digest_exchange_code(code))
        )
    except AuthExchangeCode.DoesNotExist as exc:
        raise InvalidExchangeCodeError from exc
    if exchange.consumed_at is not None or exchange.expires_at <= now or not exchange.user.is_active:
        raise InvalidExchangeCodeError
    exchange.consumed_at = now
    exchange.save(update_fields=('consumed_at',))
    refresh = RefreshToken.for_user(exchange.user)
    return {'access': str(refresh.access_token), 'refresh': str(refresh)}
