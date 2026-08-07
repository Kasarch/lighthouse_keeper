from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.urls.resolvers import URLPattern, URLResolver

from authentication.admin_views import admin_yandex_callback, admin_yandex_login

urlpatterns: list[URLPattern | URLResolver] = [
    path('admin/login/yandex/', admin_yandex_login, name='admin-yandex-login'),
    path('admin/login/yandex/callback/', admin_yandex_callback, name='admin-yandex-callback'),
    path('admin/', admin.site.urls),
    path('api/v1/', include('config.api_urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
