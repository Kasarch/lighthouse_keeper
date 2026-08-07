from django.contrib import admin

from places.models import Place


@admin.register(Place)
class PlacesAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = (
        'id',
        'name',
        'address',
        'is_active',
    )
    search_fields = ('name', 'address')
    list_filter = ('is_active', 'created_at', 'updated_at')
