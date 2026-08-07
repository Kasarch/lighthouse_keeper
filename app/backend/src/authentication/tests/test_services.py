from datetime import timedelta
from unittest.mock import patch

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from authentication.models import AuthExchangeCode, OAuthAccount
from authentication.providers.base import OAuthProfile
from authentication.services.exchange import (
    InvalidExchangeCodeError,
    consume_exchange_code,
    create_exchange_code,
    digest_exchange_code,
)
from authentication.services.oauth import InactiveUserError, _find_or_create_user, complete_oauth_login
from users.models import User


@pytest.mark.django_db
def test_first_oauth_login_creates_user_identity_and_code() -> None:
    code = complete_oauth_login(OAuthProfile('yandex-1', 'https://avatars.yandex.net/avatar'))

    account = OAuthAccount.objects.select_related('user').get()
    assert account.provider_user_id == 'yandex-1'
    assert account.user.avatar_url == 'https://avatars.yandex.net/avatar'
    assert not account.user.has_usable_password()
    assert AuthExchangeCode.objects.get().digest == digest_exchange_code(code)
    assert AuthExchangeCode.objects.get().digest != code


@pytest.mark.django_db
def test_repeated_oauth_login_reuses_user_and_updates_avatar() -> None:
    complete_oauth_login(OAuthProfile('same-id', 'https://avatars.yandex.net/old'))
    original = OAuthAccount.objects.get().user

    complete_oauth_login(OAuthProfile('same-id', 'https://avatars.yandex.net/new'))

    original.refresh_from_db()
    assert User.objects.count() == 1
    assert OAuthAccount.objects.count() == 1
    assert AuthExchangeCode.objects.count() == 2
    assert original.avatar_url == 'https://avatars.yandex.net/new'


@pytest.mark.django_db
def test_inactive_user_cannot_complete_oauth_login() -> None:
    complete_oauth_login(OAuthProfile('blocked', ''))
    user = OAuthAccount.objects.get().user
    user.is_active = False
    user.save(update_fields=('is_active',))

    with pytest.raises(InactiveUserError):
        complete_oauth_login(OAuthProfile('blocked', ''))


@pytest.mark.django_db
def test_exchange_code_is_single_use_and_issues_distinct_jwt_types() -> None:
    user = User.objects.create_user()
    code = create_exchange_code(user)

    pair = consume_exchange_code(code)

    assert pair['access'] != pair['refresh']
    with pytest.raises(InvalidExchangeCodeError):
        consume_exchange_code(code)


@pytest.mark.django_db
def test_expired_unknown_and_inactive_exchange_codes_are_rejected() -> None:
    user = User.objects.create_user()
    expired = create_exchange_code(user)
    AuthExchangeCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    with pytest.raises(InvalidExchangeCodeError):
        consume_exchange_code(expired)
    with pytest.raises(InvalidExchangeCodeError):
        consume_exchange_code('unknown')

    active_code = create_exchange_code(user)
    user.is_active = False
    user.save(update_fields=('is_active',))
    with pytest.raises(InvalidExchangeCodeError):
        consume_exchange_code(active_code)


@pytest.mark.django_db
def test_oauth_identity_database_constraints_prevent_duplicates() -> None:
    first = User.objects.create_user()
    second = User.objects.create_user()
    OAuthAccount.objects.create(user=first, provider=OAuthAccount.Provider.YANDEX, provider_user_id='stable')

    with pytest.raises(IntegrityError), transaction.atomic():
        OAuthAccount.objects.create(user=second, provider=OAuthAccount.Provider.YANDEX, provider_user_id='stable')
    with pytest.raises(IntegrityError), transaction.atomic():
        OAuthAccount.objects.create(user=first, provider=OAuthAccount.Provider.YANDEX, provider_user_id='other')


@pytest.mark.django_db
def test_expected_concurrent_first_login_conflict_reuses_winning_user() -> None:
    winner = User.objects.create_user()
    OAuthAccount.objects.create(
        user=winner,
        provider=OAuthAccount.Provider.YANDEX,
        provider_user_id='race-id',
    )

    with (
        patch('django.db.models.query.QuerySet.first', return_value=None),
        patch('authentication.services.oauth.OAuthAccount.objects.create', side_effect=IntegrityError),
    ):
        resolved = _find_or_create_user(OAuthProfile('race-id', ''))

    assert resolved == winner
    assert User.objects.count() == 1
