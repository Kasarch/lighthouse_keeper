from typing import Any

from drf_spectacular.extensions import OpenApiAuthenticationExtension


class ActiveUserJWTAuthenticationScheme(OpenApiAuthenticationExtension):  # type: ignore[no-untyped-call]
    target_class = 'authentication.jwt.ActiveUserJWTAuthentication'
    name = 'jwtAuth'

    def get_security_definition(self, auto_schema: Any) -> dict[str, str]:
        return {'type': 'http', 'scheme': 'bearer', 'bearerFormat': 'JWT'}
