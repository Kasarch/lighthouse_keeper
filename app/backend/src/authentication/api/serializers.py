from typing import Any

from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken


class AuthorizationURLSerializer(serializers.Serializer):  # type: ignore[type-arg]
    authorization_url = serializers.URLField()


class ExchangeCodeSerializer(serializers.Serializer):  # type: ignore[type-arg]
    code = serializers.CharField(trim_whitespace=False, write_only=True, max_length=255)


class TokenPairSerializer(serializers.Serializer):  # type: ignore[type-arg]
    access = serializers.CharField(read_only=True)
    refresh = serializers.CharField(read_only=True)


class RefreshRequestSerializer(serializers.Serializer):  # type: ignore[type-arg]
    refresh = serializers.CharField(trim_whitespace=False, write_only=True)

    def validate(self, attrs: dict[str, Any]) -> dict[str, str]:
        try:
            refresh = RefreshToken(attrs['refresh'])
            user_id = refresh['user_id']
            user = get_user_model().objects.get(id=user_id)
        except (TokenError, KeyError, get_user_model().DoesNotExist) as exc:
            raise serializers.ValidationError({'refresh': 'Invalid or expired refresh token.'}) from exc
        if not user.is_active:
            raise serializers.ValidationError({'refresh': 'Invalid or expired refresh token.'})
        return {'access': str(refresh.access_token), 'refresh': str(refresh)}


class ErrorSerializer(serializers.Serializer):  # type: ignore[type-arg]
    code = serializers.CharField()
    detail = serializers.CharField()
