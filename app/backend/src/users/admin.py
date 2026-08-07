from django.contrib import admin

from users.models import User
from users.services.roles import sync_user_role_access


@admin.register(User)
class UserAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ('id', 'role', 'is_active', 'is_staff', 'created_at')
    list_filter = ('role', 'is_active', 'is_staff')
    readonly_fields = ('id', 'is_staff', 'password', 'last_login', 'created_at', 'updated_at')
    fields = (
        'id',
        'role',
        'avatar_url',
        'is_active',
        'is_staff',
        'is_superuser',
        'groups',
        'user_permissions',
        'last_login',
        'created_at',
        'updated_at',
        'password',
    )
    ordering = ('-created_at',)

    def has_add_permission(self, request: object) -> bool:
        return False

    def save_related(self, request: object, form: object, formsets: list[object], change: bool) -> None:
        super().save_related(request, form, formsets, change)  # type: ignore[arg-type]
        sync_user_role_access(user=form.instance)  # type: ignore[attr-defined]
