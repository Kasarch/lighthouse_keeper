from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from threading import Barrier

import pytest
from django.apps import apps
from django.contrib.auth.models import Group, Permission
from django.db import close_old_connections
from django.test import Client
from django.urls import reverse
from rest_framework.test import APIClient

from authentication.models import OAuthAccount
from authentication.providers.base import OAuthProfile
from authentication.services.oauth import complete_oauth_login
from users.models import User
from users.services.roles import ROLE_GROUP_NAMES, RoleGroupMissingError, change_user_role, sync_user_role_access


def role_group_names(user: User) -> set[str]:
    return set(user.groups.filter(name__in=ROLE_GROUP_NAMES).values_list('name', flat=True))


@pytest.mark.django_db
@pytest.mark.parametrize(
    ('role', 'expected_staff'),
    [(User.Role.PLAYER, False), (User.Role.MASTER, False), (User.Role.ADMIN, True)],
)
def test_create_user_assigns_role_group_and_staff(role: User.Role, expected_staff: bool) -> None:
    user = User.objects.create_user(role=role, is_staff=not expected_staff)

    assert role_group_names(user) == {role.value}
    assert user.is_staff is expected_staff


@pytest.mark.django_db
def test_role_changes_replace_only_role_group_and_preserve_permissions() -> None:
    user = User.objects.create_user()
    extra_group = Group.objects.create(name='event-organizers')
    permission = Permission.objects.first()
    assert permission is not None
    user.groups.add(extra_group, Group.objects.get(name='admin'))
    user.user_permissions.add(permission)
    role_permissions = {
        group.name: set(group.permissions.all()) for group in Group.objects.filter(name__in=ROLE_GROUP_NAMES)
    }

    change_user_role(user=user, role=User.Role.MASTER)
    user.refresh_from_db()

    assert user.role == User.Role.MASTER
    assert not user.is_staff
    assert role_group_names(user) == {'master'}
    assert user.groups.filter(pk=extra_group.pk).exists()
    assert user.user_permissions.filter(pk=permission.pk).exists()
    assert {
        group.name: set(group.permissions.all()) for group in Group.objects.filter(name__in=ROLE_GROUP_NAMES)
    } == role_permissions


@pytest.mark.django_db
def test_admin_role_grants_and_removing_it_revokes_staff() -> None:
    user = User.objects.create_user(role=User.Role.MASTER)

    change_user_role(user=user, role=User.Role.ADMIN)
    user.refresh_from_db()
    assert user.is_staff and role_group_names(user) == {'admin'}

    change_user_role(user=user, role=User.Role.PLAYER)
    user.refresh_from_db()
    assert not user.is_staff and role_group_names(user) == {'player'}


@pytest.mark.django_db
@pytest.mark.parametrize('role', list(User.Role))
def test_superuser_always_keeps_staff_without_changing_superuser(role: User.Role) -> None:
    user = User.objects.create_superuser(role=User.Role.ADMIN)

    change_user_role(user=user, role=role)
    user.refresh_from_db()

    assert user.is_superuser and user.is_staff
    assert role_group_names(user) == {role.value}


@pytest.mark.django_db
def test_missing_role_group_rolls_back_role_change() -> None:
    user = User.objects.create_user()
    Group.objects.get(name='master').delete()

    with pytest.raises(RoleGroupMissingError, match='master'):
        change_user_role(user=user, role=User.Role.MASTER)

    user.refresh_from_db()
    assert user.role == User.Role.PLAYER
    assert role_group_names(user) == {'player'}
    assert not user.is_staff


@pytest.mark.django_db
def test_sync_removes_manually_added_extra_role_groups() -> None:
    user = User.objects.create_user()
    user.groups.add(Group.objects.get(name='master'), Group.objects.get(name='admin'))

    sync_user_role_access(user=user)

    assert role_group_names(user) == {'player'}


@pytest.mark.django_db
def test_oauth_registration_is_always_player() -> None:
    complete_oauth_login(OAuthProfile('new-oauth-user', ''))
    user = OAuthAccount.objects.get(provider_user_id='new-oauth-user').user

    assert user.role == User.Role.PLAYER
    assert not user.is_staff
    assert role_group_names(user) == {'player'}


@pytest.mark.django_db
def test_current_user_api_does_not_allow_role_changes() -> None:
    user = User.objects.create_user()
    client = APIClient()
    client.force_authenticate(user)

    response = client.patch('/api/v1/users/me/', {'role': User.Role.ADMIN}, content_type='application/json')

    assert response.status_code == 405
    user.refresh_from_db()
    assert user.role == User.Role.PLAYER


@pytest.mark.django_db
def test_admin_form_normalizes_role_groups_after_saving_m2m() -> None:
    administrator = User.objects.create_superuser(role=User.Role.ADMIN)
    target = User.objects.create_user()
    extra_group = Group.objects.create(name='event-organizers')
    old_role_group = Group.objects.get(name='player')
    client = Client()
    client.force_login(administrator)

    response = client.post(
        reverse('admin:users_user_change', args=(target.pk,)),
        {
            'role': User.Role.MASTER,
            'avatar_url': '',
            'is_active': 'on',
            'groups': [str(old_role_group.pk), str(extra_group.pk)],
            'user_permissions': [],
            '_save': 'Save',
        },
    )

    assert response.status_code == 302
    target.refresh_from_db()
    assert target.role == User.Role.MASTER
    assert not target.is_staff
    assert role_group_names(target) == {'master'}
    assert target.groups.filter(pk=extra_group.pk).exists()


@pytest.mark.django_db
def test_data_migration_is_idempotent_and_preserves_group_permissions() -> None:
    migration = import_module('users.migrations.0003_create_role_groups')
    permission = Permission.objects.first()
    assert permission is not None
    admin_group = Group.objects.get(name='admin')
    admin_group.permissions.add(permission)
    user = User(role=User.Role.MASTER, is_staff=True)
    user.set_unusable_password()
    user.save()

    migration.create_role_groups_and_sync_users(apps, None)
    migration.create_role_groups_and_sync_users(apps, None)

    user.refresh_from_db()
    assert Group.objects.filter(name__in=ROLE_GROUP_NAMES).count() == 3
    assert role_group_names(user) == {'master'}
    assert not user.is_staff
    assert admin_group.permissions.filter(pk=permission.pk).exists()


@pytest.mark.django_db(transaction=True)
def test_concurrent_role_changes_leave_consistent_state() -> None:
    migration = import_module('users.migrations.0003_create_role_groups')
    migration.create_role_groups_and_sync_users(apps, None)
    user = User.objects.create_user()
    barrier = Barrier(2)

    def change(role: User.Role) -> None:
        close_old_connections()
        barrier.wait()
        try:
            change_user_role(user=User(pk=user.pk), role=role)
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        list(executor.map(change, (User.Role.MASTER, User.Role.ADMIN)))

    user.refresh_from_db()
    assert role_group_names(user) == {user.role}
    assert user.is_staff is (user.role == User.Role.ADMIN)
