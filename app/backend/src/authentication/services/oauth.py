from django.db import IntegrityError, transaction

from authentication.models import OAuthAccount
from authentication.providers.base import OAuthProfile
from authentication.services.exchange import create_exchange_code
from users.models import User


class InactiveUserError(Exception):
    pass


def _find_or_create_user(profile: OAuthProfile) -> User:
    account = (
        OAuthAccount.objects.select_related('user')
        .filter(provider=OAuthAccount.Provider.YANDEX, provider_user_id=profile.provider_user_id)
        .first()
    )
    if account is not None:
        return account.user
    try:
        with transaction.atomic():
            user = User.objects.create_user(avatar_url=profile.avatar_url)
            OAuthAccount.objects.create(
                user=user,
                provider=OAuthAccount.Provider.YANDEX,
                provider_user_id=profile.provider_user_id,
            )
            return user
    except IntegrityError:
        return (
            OAuthAccount.objects.select_related('user')
            .get(provider=OAuthAccount.Provider.YANDEX, provider_user_id=profile.provider_user_id)
            .user
        )


@transaction.atomic
def complete_oauth_login(profile: OAuthProfile) -> str:
    user = _find_or_create_user(profile)
    if not user.is_active:
        raise InactiveUserError
    if user.avatar_url != profile.avatar_url:
        user.avatar_url = profile.avatar_url
        user.save(update_fields=('avatar_url', 'updated_at'))
    return create_exchange_code(user)
