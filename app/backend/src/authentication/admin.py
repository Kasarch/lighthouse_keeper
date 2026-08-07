from django.contrib import admin

from authentication.models import AuthExchangeCode, OAuthAccount


@admin.register(OAuthAccount)
class OAuthAccountAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ('id', 'user', 'provider', 'provider_user_id', 'created_at')
    list_filter = ('provider',)
    search_fields = ('provider_user_id',)
    readonly_fields = ('id', 'created_at', 'updated_at')


@admin.register(AuthExchangeCode)
class AuthExchangeCodeAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ('id', 'user', 'expires_at', 'consumed_at', 'created_at')
    readonly_fields = ('id', 'user', 'digest', 'expires_at', 'consumed_at', 'created_at')
    exclude = ('digest',)

    def has_add_permission(self, request: object) -> bool:
        return False
