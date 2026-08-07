from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.core import signing
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from authentication.models import OAuthAccount
from authentication.providers.base import OAuthProviderError
from authentication.providers.yandex import YandexOAuthProvider
from authentication.services.admin_state import DEFAULT_ADMIN_NEXT, create_admin_oauth_state, verify_admin_oauth_state

ACCESS_DENIED_MESSAGE = 'У этой учётной записи нет доступа к панели администратора.'  # noqa: RUF001
PROVIDER_ERROR_MESSAGE = 'Не удалось выполнить вход через Яндекс. Попробуйте ещё раз.'  # noqa: RUF001
MODEL_BACKEND = 'django.contrib.auth.backends.ModelBackend'


def safe_admin_next(request: HttpRequest, candidate: str | None) -> str:
    if not candidate or not candidate.startswith('/') or candidate.startswith('//'):
        return DEFAULT_ADMIN_NEXT
    if not url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return DEFAULT_ADMIN_NEXT
    return candidate


def admin_yandex_login(request: HttpRequest) -> HttpResponseRedirect:
    next_url = safe_admin_next(request, request.GET.get('next'))
    state = create_admin_oauth_state(next_url)
    provider = YandexOAuthProvider(settings.YANDEX_ADMIN_OAUTH_REDIRECT_URI)
    return redirect(provider.authorization_url(state))


def _login_error(request: HttpRequest, message: str) -> HttpResponseRedirect:
    messages.error(request, message)
    return redirect(reverse('admin:login'))


def admin_yandex_callback(request: HttpRequest) -> HttpResponse:
    if request.GET.get('error'):
        return _login_error(request, PROVIDER_ERROR_MESSAGE)
    code = request.GET.get('code')
    state = request.GET.get('state')
    if not code or not state:
        return _login_error(request, PROVIDER_ERROR_MESSAGE)
    try:
        next_url = safe_admin_next(request, verify_admin_oauth_state(state))
    except signing.BadSignature:
        return _login_error(request, PROVIDER_ERROR_MESSAGE)
    try:
        profile = YandexOAuthProvider(settings.YANDEX_ADMIN_OAUTH_REDIRECT_URI).fetch_profile(code)
    except OAuthProviderError:
        return _login_error(request, PROVIDER_ERROR_MESSAGE)
    account = (
        OAuthAccount.objects.select_related('user')
        .filter(provider=OAuthAccount.Provider.YANDEX, provider_user_id=profile.provider_user_id)
        .first()
    )
    if account is None or not account.user.is_active or not account.user.is_staff:
        return _login_error(request, ACCESS_DENIED_MESSAGE)
    auth_login(request, account.user, backend=MODEL_BACKEND)
    return redirect(next_url)
