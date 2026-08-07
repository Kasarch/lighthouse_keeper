from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import Token

from users.models import User


class ActiveUserJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token: Token) -> User:  # type: ignore[override]
        user = super().get_user(validated_token)
        if not user.is_active:
            raise AuthenticationFailed('User is inactive.', code='user_inactive')
        return user  # type: ignore[return-value]
