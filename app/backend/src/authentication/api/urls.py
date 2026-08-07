from django.urls import path

from authentication.api.views import ExchangeCodeView, RefreshTokenView, YandexCallbackView, YandexLoginView

urlpatterns = [
    path('yandex/', YandexLoginView.as_view(), name='yandex-login'),
    path('yandex/callback/', YandexCallbackView.as_view(), name='yandex-callback'),
    path('exchange/', ExchangeCodeView.as_view(), name='auth-exchange'),
    path('refresh/', RefreshTokenView.as_view(), name='auth-refresh'),
]
