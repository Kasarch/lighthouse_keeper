from typing import Any

from django.db import migrations

ROLE_NAMES = ('player', 'master', 'admin')


def create_role_groups_and_sync_users(apps: Any, schema_editor: Any) -> None:
    Group = apps.get_model('auth', 'Group')
    User = apps.get_model('users', 'User')
    role_groups = {name: Group.objects.get_or_create(name=name)[0] for name in ROLE_NAMES}
    for user in User.objects.all().iterator():
        user.groups.remove(*role_groups.values())
        user.groups.add(role_groups[user.role])
        required_is_staff = user.role == 'admin' or user.is_superuser
        if user.is_staff != required_is_staff:
            user.is_staff = required_is_staff
            user.save(update_fields=('is_staff',))


def preserve_role_groups(apps: Any, schema_editor: Any) -> None:
    # Groups and their manually configured permissions may already be in use.
    return None


class Migration(migrations.Migration):
    dependencies = [
        ('users', '0002_alter_user_role'),
    ]

    operations = [
        migrations.RunPython(create_role_groups_and_sync_users, preserve_role_groups),
    ]
