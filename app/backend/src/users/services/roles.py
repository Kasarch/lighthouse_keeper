from django.contrib.auth.models import Group
from django.db import transaction

from users.models import User

ROLE_GROUP_NAMES = frozenset(choice.value for choice in User.Role)


class RoleGroupMissingError(Exception):
    pass


def _required_group(role: str) -> Group:
    try:
        return Group.objects.get(name=role)
    except Group.DoesNotExist as exc:
        raise RoleGroupMissingError(f'Required role group is missing: {role}') from exc


@transaction.atomic
def sync_user_role_access(*, user: User) -> None:
    role_group = _required_group(user.role)
    required_is_staff = user.role == User.Role.ADMIN or user.is_superuser
    if user.is_staff != required_is_staff:
        User.objects.filter(pk=user.pk).update(is_staff=required_is_staff)
        user.is_staff = required_is_staff
    user.groups.remove(*Group.objects.filter(name__in=ROLE_GROUP_NAMES).exclude(pk=role_group.pk))
    user.groups.add(role_group)


@transaction.atomic
def change_user_role(*, user: User, role: User.Role | str) -> User:
    normalized_role = User.Role(role).value
    locked_user = User.objects.select_for_update().get(pk=user.pk)
    _required_group(normalized_role)
    locked_user.role = normalized_role
    locked_user.save(update_fields=('role', 'updated_at'))
    sync_user_role_access(user=locked_user)
    user.role = locked_user.role
    user.is_staff = locked_user.is_staff
    return locked_user
