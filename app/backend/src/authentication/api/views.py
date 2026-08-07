from django.core import signing
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from authentication.api.serializers import (
    AuthorizationURLSerializer,
    ErrorSerializer,
    ExchangeCodeSerializer,
    RefreshRequestSerializer,
    TokenPairSerializer,
)
from authentication.providers.base import OAuthProviderError, OAuthProviderUnavailableError
from authentication.providers.yandex import YandexOAuthProvider
from authentication.services.exchange import InvalidExchangeCodeError, consume_exchange_code
from authentication.services.oauth import InactiveUserError, complete_oauth_login
from authentication.services.state import create_oauth_state, verify_oauth_state


def error_response(code: str, detail: str, http_status: int) -> Response:
    return Response({'code': code, 'detail': detail}, status=http_status)


class PublicAPIView(APIView):
    permission_classes = (AllowAny,)
    authentication_classes: tuple[()] = ()


class YandexLoginView(PublicAPIView):
    @extend_schema(tags=['auth'], responses={200: AuthorizationURLSerializer})
    def get(self, request: Request) -> Response:
        state = create_oauth_state()
        return Response({'authorization_url': YandexOAuthProvider().authorization_url(state)})


class YandexCallbackView(PublicAPIView):
    @extend_schema(
        tags=['auth'],
        parameters=[
            OpenApiParameter('code', OpenApiTypes.STR, OpenApiParameter.QUERY, required=False),
            OpenApiParameter('state', OpenApiTypes.STR, OpenApiParameter.QUERY, required=False),
            OpenApiParameter('error', OpenApiTypes.STR, OpenApiParameter.QUERY, required=False),
        ],
        responses={
            200: TokenPairSerializer,
            400: ErrorSerializer,
            403: ErrorSerializer,
            502: ErrorSerializer,
            503: ErrorSerializer,
        },
    )
    def get(self, request: Request) -> Response:
        if request.query_params.get('error'):
            return error_response('oauth_rejected', 'Yandex authorization was rejected.', status.HTTP_400_BAD_REQUEST)
        code = request.query_params.get('code')
        state_value = request.query_params.get('state')
        if not code or not state_value:
            return error_response('invalid_request', 'Both code and state are required.', status.HTTP_400_BAD_REQUEST)
        try:
            verify_oauth_state(state_value)
        except signing.BadSignature:
            return error_response('invalid_state', 'OAuth state is invalid or expired.', status.HTTP_400_BAD_REQUEST)
        try:
            profile = YandexOAuthProvider().fetch_profile(code)
            exchange_code = complete_oauth_login(profile)
            token_pair = consume_exchange_code(exchange_code)
        except InactiveUserError:
            return error_response('user_inactive', 'Authentication is not available.', status.HTTP_403_FORBIDDEN)
        except OAuthProviderUnavailableError:
            return error_response(
                'provider_unavailable', 'Yandex OAuth is temporarily unavailable.', status.HTTP_503_SERVICE_UNAVAILABLE
            )
        except OAuthProviderError:
            return error_response('provider_error', 'Yandex OAuth request failed.', status.HTTP_502_BAD_GATEWAY)
        return Response(token_pair)


class ExchangeCodeView(PublicAPIView):
    @extend_schema(
        tags=['auth'],
        request=ExchangeCodeSerializer,
        responses={200: TokenPairSerializer, 400: ErrorSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = ExchangeCodeSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response('invalid_request', 'A valid code is required.', status.HTTP_400_BAD_REQUEST)
        try:
            pair = consume_exchange_code(serializer.validated_data['code'])
        except InvalidExchangeCodeError:
            return error_response(
                'invalid_exchange_code', 'Exchange code is invalid or expired.', status.HTTP_400_BAD_REQUEST
            )
        return Response(pair)


class RefreshTokenView(PublicAPIView):
    @extend_schema(
        tags=['auth'], request=RefreshRequestSerializer, responses={200: TokenPairSerializer, 400: ErrorSerializer}
    )
    def post(self, request: Request) -> Response:
        serializer = RefreshRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return error_response(
                'invalid_refresh', 'Refresh token is invalid or expired.', status.HTTP_400_BAD_REQUEST
            )
        return Response(serializer.validated_data)
