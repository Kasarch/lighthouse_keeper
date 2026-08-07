import pytest
from rest_framework.test import APIClient

from authentication.services.exchange import create_exchange_code
from users.models import User


@pytest.mark.django_db
def test_current_user_requires_authentication() -> None:
    response = APIClient().get('/api/v1/users/me/')

    assert response.status_code == 401


@pytest.mark.django_db
def test_current_user_exposes_only_approved_fields() -> None:
    client = APIClient()
    user = User.objects.create_user(avatar_url='https://avatars.yandex.net/avatar')
    from authentication.services.exchange import consume_exchange_code

    access = consume_exchange_code(create_exchange_code(user))['access']
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')

    response = client.get('/api/v1/users/me/')

    assert response.status_code == 200
    assert set(response.json()) == {'id', 'role', 'avatar_url', 'is_staff', 'created_at'}
    assert response.json()['id'] == str(user.id)


@pytest.mark.django_db
def test_previously_issued_access_token_is_rejected_after_block() -> None:
    client = APIClient()
    user = User.objects.create_user()
    from authentication.services.exchange import consume_exchange_code

    access = consume_exchange_code(create_exchange_code(user))['access']
    user.is_active = False
    user.save(update_fields=('is_active',))
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')

    response = client.get('/api/v1/users/me/')

    assert response.status_code == 401
