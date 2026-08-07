from django.contrib import admin

from users.models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ('id', 'role', 'is_active', 'is_staff', 'created_at')
    list_filter = ('role', 'is_active', 'is_staff')
    readonly_fields = ('id', 'password', 'last_login', 'created_at', 'updated_at')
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
