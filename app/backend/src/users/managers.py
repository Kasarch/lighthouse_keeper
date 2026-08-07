from typing import TYPE_CHECKING, Any

from django.contrib.auth.base_user import BaseUserManager
from django.db import transaction

if TYPE_CHECKING:
    from users.models import User


class UserManager(BaseUserManager['User']):
    use_in_migrations = True

    def create_user(self, password: str | None = None, **extra_fields: Any) -> 'User':
        from users.services.roles import sync_user_role_access

        with transaction.atomic(using=self._db):
            user = self.model(**extra_fields)
            user.set_unusable_password()
            user.save(using=self._db)
            sync_user_role_access(user=user)
            return user

    def create_superuser(self, password: str | None = None, **extra_fields: Any) -> 'User':
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)
        for field in ('is_staff', 'is_superuser', 'is_active'):
            if extra_fields[field] is not True:
                raise ValueError(f'Superuser must have {field}=True.')
        return self.create_user(password=password, **extra_fields)
