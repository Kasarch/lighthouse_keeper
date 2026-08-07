import pytest

from users.models import User


@pytest.mark.django_db
def test_oauth_user_has_unusable_password() -> None:
    user = User.objects.create_user()

    assert not user.has_usable_password()
    assert user.role == User.Role.PLAYER


@pytest.mark.django_db
def test_create_superuser_enforces_security_flags() -> None:
    superuser = User.objects.create_superuser()

    assert superuser.is_staff
    assert superuser.is_superuser
    assert superuser.is_active

    with pytest.raises(ValueError, match='is_staff'):
        User.objects.create_superuser(is_staff=False)
